"""Tests for the Mastodon hashtag-history source. Offline: committed snapshot + fixture raw pull.

The live path (``fetch_latest``) is exercised with an injected ``get`` that serves the recorded
raw responses from tests/fixtures/raw/mastodon/2026-11-07/, so no socket is ever opened.
(data/raw/ is gitignored; see decisions/w5-update.md Q2 / G-5.)
"""

import csv
import gzip
import json
import socket
from datetime import date
from pathlib import Path
from urllib.parse import quote

import pytest

from popindex.sources import mastodon, registry

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "data" / "snapshots"
RAW = ROOT / "tests" / "fixtures" / "raw" / "mastodon" / "2026-11-07"
RETRIEVED = date(2026, 11, 7)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def guard(*a, **k):
        raise AssertionError("network access attempted in an offline test")

    monkeypatch.setattr(socket, "create_connection", guard)
    monkeypatch.setattr(socket.socket, "connect", guard)


def _rows():
    with gzip.open(SNAP / "mastodon.csv.gz", "rt", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _people():
    with (ROOT / "data" / "reference" / "people.csv").open(newline="", encoding="utf-8") as f:
        return {r["person_id"]: r["name"] for r in csv.DictReader(f)}


def test_registered():
    src = registry()["mastodon"]
    assert src is mastodon.SOURCE and src.name == "mastodon" and src.lag_days == 1


def test_hashtag_rule_is_uniform():
    assert mastodon.hashtag("Taylor Swift") == "taylorswift"
    assert mastodon.hashtag("Beyoncé") == "beyoncé"
    assert mastodon.hashtag("Beyoncé") == "beyoncé"  # NFC
    assert mastodon.hashtag("Martin Luther King Jr.") == "martinlutherkingjr"
    assert mastodon.hashtag("A$AP Rocky") == "aaprocky"


def test_snapshot_covers_whole_universe_with_complete_days_only():
    rows = _rows()
    assert set(rows[0]) == {"person_id", "date", "value"}
    people = _people()
    assert {r["person_id"] for r in rows} == set(people)
    days = {date.fromisoformat(r["date"]) for r in rows}
    assert days == {date(2026, 11, d) for d in range(1, 7)}  # retrieval day 11-07 excluded
    assert len(rows) == len(people) * len(days)
    assert all(float(r["value"]) >= 0 for r in rows)
    assert sum(float(r["value"]) > 0 for r in rows) > 100


def test_snapshot_matches_committed_raw_responses():
    """Every snapshot value is the raw `accounts` count after policy P route (a)."""
    from popindex.names import policy

    people = _people()
    index = policy.load_index()
    by_key = {(r["person_id"], r["date"]): float(r["value"]) for r in _rows()}
    for pid, name in people.items():
        payload = json.loads((RAW / f"{pid}.json").read_text(encoding="utf-8"))
        assert payload["request"] == mastodon.TAG_URL.format(tag=quote(mastodon.hashtag(name)))
        for day, value in mastodon.parse_history(payload["response"], RETRIEVED).items():
            assert by_key[(pid, day.isoformat())] == mastodon.hashtag_counts_under_p(
                name, value, index
            )


def test_raw_stores_counts_only():
    for path in RAW.glob("*.json"):
        resp = json.loads(path.read_text(encoding="utf-8"))["response"]
        assert set(resp) <= {"id", "name", "url", "history", "following", "featuring"}
        for h in resp["history"]:
            assert set(h) == {"day", "uses", "accounts"}


def test_fetch_reads_snapshot_offline():
    src = registry()["mastodon"]
    got = src.fetch(["Q26876"], date(2026, 11, 1), date(2026, 11, 6))
    assert [o.date for o in got] == [date(2026, 11, d) for d in range(1, 7)]
    assert all(o.source == "mastodon" and o.person_id == "Q26876" for o in got)
    # No backfill: nothing inside the v1 window, so v1 scores are unchanged.
    assert src.fetch(None, date(2025, 1, 1), date(2026, 10, 31)) == []


def test_meta_documents_provenance():
    meta = json.loads((SNAP / "mastodon.meta.json").read_text())
    assert meta["source_url_template"] == "https://mastodon.social/api/v1/tags/{HASHTAG}"
    assert meta["retrieved"] == "2026-11-07" and meta["first_day"] == "2026-11-01"
    assert meta["terms_url"] == "https://mastodon.social/terms"


def _replay_get(calls):
    """A `get` that serves committed raw responses by request URL (no network)."""
    by_url = {}
    for path in RAW.glob("*.json"):
        payload = json.loads(path.read_text(encoding="utf-8"))
        by_url[payload["request"]] = payload["response"]

    def get(url):
        calls.append(url)
        return by_url[url]

    return get


def test_fetch_latest_live_path_caches_and_resumes(tmp_path):
    calls = []
    get = _replay_get(calls)
    src = mastodon.MastodonSource(cache_dir=tmp_path, get=get, today=lambda: RETRIEVED, min_interval=0.0)
    assert src.latest_available() == date(2026, 11, 6)
    # Simulate a killed run: half the people already cached.
    people = _people()
    half = dict(sorted(people.items())[: len(people) // 2])
    mastodon.pull(RETRIEVED, tmp_path, half, get=get, min_interval=0.0)
    assert len(calls) == len(half)
    calls.clear()
    day = src.fetch_latest(None, date(2026, 11, 3), date(2026, 11, 3))
    assert len(calls) == len(people) - len(half)  # resumed: only the rest fetched
    calls.clear()
    again = src.fetch_latest(None, date(2026, 11, 4), date(2026, 11, 4))
    assert calls == []  # one pull per retrieval day serves every history day
    snap = registry()["mastodon"].fetch(None, date(2026, 11, 3), date(2026, 11, 4))
    assert {(o.person_id, o.date): o.value for o in day + again} == {
        (o.person_id, o.date): o.value for o in snap
    }
    # Days the API no longer serves fall back to committed data, never to a request.
    assert src.fetch_latest(None, date(2026, 10, 1), date(2026, 10, 2)) == []
    assert calls == []


def test_retrieval_day_is_excluded_as_incomplete():
    payload = {"history": [{"day": "1794009600", "accounts": "9", "uses": "12"},
                           {"day": "1793923200", "accounts": "13", "uses": "15"}]}
    assert mastodon.parse_history(payload, RETRIEVED) == {date(2026, 11, 6): 13.0}
