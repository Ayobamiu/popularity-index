"""Offline tests for the key-gated Naver DataLab source (W2 B2).

No network: a socket guard fails any real connection. API payloads are the
synthetic fixtures under ``tests/fixtures/sources/naver/`` (clearly labelled;
shaped like the official DataLab response).
"""

from __future__ import annotations

import io
import json
import socket
import sys
from datetime import date
from pathlib import Path

import pytest

from popindex import update
from popindex.sources import naver, registry
from popindex.sources._keyed import is_opt_in, is_scored

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "sources" / "naver" / "sample_response.json"
PEOPLE = {"Q1": "Alice Example", "Q2": "Bob Example"}


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def guard(*a, **k):
        raise AssertionError("network access attempted in an offline test")

    monkeypatch.setattr(socket, "create_connection", guard)
    monkeypatch.setattr(socket.socket, "connect", guard)


@pytest.fixture(autouse=True)
def _clear_naver_keys(monkeypatch):
    monkeypatch.delenv("POPINDEX_NAVER_CLIENT_ID", raising=False)
    monkeypatch.delenv("POPINDEX_NAVER_CLIENT_SECRET", raising=False)


def test_registered_opt_in_unscored():
    src = registry()["naver"]
    assert src is naver.SOURCE and src.name == "naver"
    assert is_opt_in(src) and not is_scored(src)
    assert src.opt_in is True and src.scored is False


def test_not_in_default_update_set():
    assert "naver" not in update._default_sources(registry())
    assert "naver" in registry()


def test_keyword_rule_is_uniform():
    assert naver.keyword("Taylor Swift") == "Taylor Swift"
    assert naver.keyword("  Beyoncé  ") == "Beyoncé"
    assert naver.keyword("A  B") == "A B"


def test_parse_synthetic_fixture():
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    obs = naver.parse_results(payload, {"Q1": "Q1", "Q2": "Q2"})
    assert [(o.person_id, o.date, o.value) for o in obs] == [
        ("Q1", date(2026, 11, 5), 42.5),
        ("Q2", date(2026, 11, 5), 10.0),
        ("Q1", date(2026, 11, 6), 100.0),
        ("Q2", date(2026, 11, 6), 55.25),
    ]
    assert all(o.source == "naver" for o in obs)


def test_missing_key_credentials_not_ready():
    assert naver.SOURCE.credentials_ready() is False
    assert "POPINDEX_NAVER_CLIENT_ID" in naver.SOURCE.credentials_hint()


def test_missing_key_fetch_latest_is_empty(tmp_path):
    src = naver.NaverSource(cache_dir=tmp_path, today=lambda: date(2026, 11, 7))
    assert src.fetch_latest(None, date(2026, 11, 6), date(2026, 11, 6)) == []


def test_missing_key_update_skips_cleanly(tmp_path, monkeypatch, capsys):
    """``--sources naver`` without keys: skip log line, exit 0, no vintages."""
    from popindex.__main__ import main

    monkeypatch.setenv("POPINDEX_V2_DIR", str(tmp_path / "v2"))
    monkeypatch.setenv("POPINDEX_DERIVED_DIR", str(tmp_path / "derived"))
    monkeypatch.setenv("POPINDEX_SCORES_DIR", str(tmp_path / "scores"))
    monkeypatch.setenv("POPINDEX_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    assert main(["update", "--date", "2026-11-07", "--sources", "naver"]) == 0
    out = capsys.readouterr().out
    assert "naver: skipped (missing API credentials" in out
    assert "POPINDEX_NAVER_CLIENT_ID" in out
    assert not (tmp_path / "v2" / "manifest" / "naver.json").exists()


def test_update_idempotent_with_fixture_post(tmp_path, monkeypatch):
    """With keys set and a fixture ``post``, two updates are byte-identical."""
    monkeypatch.setenv("POPINDEX_NAVER_CLIENT_ID", "fixture-id")
    monkeypatch.setenv("POPINDEX_NAVER_CLIENT_SECRET", "fixture-secret")
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    calls: list[dict] = []

    def post(url, body, headers):
        calls.append(body)
        assert url == naver.API_URL
        assert "X-Naver-Client-Id" in headers
        titles = [g["groupName"] for g in body["keywordGroups"]]
        return {
            "startDate": body["startDate"],
            "endDate": body["endDate"],
            "timeUnit": "date",
            "results": [next(r for r in payload["results"] if r["title"] == t) for t in titles],
        }

    src = naver.NaverSource(
        cache_dir=tmp_path / "naver-raw",
        post=post,
        today=lambda: date(2026, 11, 7),
        min_interval=0.0,
        people=PEOPLE,
    )
    dirs = {
        "v2_dir": tmp_path / "v2",
        "derived_dir": tmp_path / "derived",
        "scores_dir": tmp_path / "scores",
        "cache_dir": tmp_path / "cache",
    }
    report1 = update.run(date(2026, 11, 7), sources={"naver": src}, offline=False, **dirs)
    assert report1["sources"]["naver"]["status"] in ("updated", "noop")
    assert report1["sources"]["naver"]["n_new"] >= 1
    latest = json.loads((dirs["scores_dir"] / "latest.json").read_text())
    assert "naver" not in latest.get("sources", [])
    before = update.tree_bytes([dirs["v2_dir"], dirs["derived_dir"], dirs["scores_dir"]])
    n_calls = len(calls)
    report2 = update.run(date(2026, 11, 7), sources={"naver": src}, offline=False, **dirs)
    assert report2["sources"]["naver"]["status"] in ("noop", "up-to-date", "updated")
    assert update.tree_bytes([dirs["v2_dir"], dirs["derived_dir"], dirs["scores_dir"]]) == before
    assert len(calls) == n_calls
