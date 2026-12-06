"""Tests for the Common Crawl News source. Offline: tiny in-memory WARCs + fixture real pull.

The recorded per-file summaries in tests/fixtures/raw/ccnews/ come from streaming the real
CC-NEWS WARC files (scripts/refresh_ccnews.py); the snapshot must be exactly what those
summaries imply. (data/raw/ is gitignored; see decisions/w5-update.md Q2 / G-5.)
The live path is exercised with an injected opener, so no socket is ever opened.
"""

import csv
import gzip
import io
import json
import socket
from datetime import date
from pathlib import Path

import pytest

from popindex.sources import ccnews, registry

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "data" / "snapshots"
RAW = ROOT / "tests" / "fixtures" / "raw" / "ccnews"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def guard(*a, **k):
        raise AssertionError("network access attempted in an offline test")

    monkeypatch.setattr(socket, "create_connection", guard)
    monkeypatch.setattr(socket.socket, "connect", guard)


def _record(url: str, when: str, html: str, status: int = 200, ctype: str = "text/html",
            wtype: str = "response") -> bytes:
    body = html.encode("utf-8")
    http = (f"HTTP/1.1 {status} OK\r\nContent-Type: {ctype}\r\n\r\n").encode() + body
    head = (f"WARC/1.0\r\nWARC-Type: {wtype}\r\nWARC-Target-URI: {url}\r\nWARC-Date: {when}\r\n"
            f"Content-Length: {len(http)}\r\n\r\n").encode()
    return head + http + b"\r\n\r\n"


def _warc(*records: bytes) -> bytes:
    return b"".join(gzip.compress(r, mtime=0) for r in records)  # one gzip member per record


PEOPLE = {"Q1": "Taylor Swift", "Q2": "Beyoncé", "Q3": "Ye"}


def test_registered():
    src = registry()["ccnews"]
    assert src is ccnews.SOURCE and src.name == "ccnews" and src.lag_days == 1


def test_name_rule_is_uniform_whole_phrase():
    m = ccnews.Matcher(PEOPLE)
    assert m.find("<p>TAYLOR SWIFT met Beyoncé</p>") == {"Q1", "Q2"}
    assert m.find("taylor swiftie") == set()  # no letter right after
    assert m.find("xbeyoncé") == set()  # no letter right before
    assert m.find("ye said; eye; yes") == {"Q3"}
    assert ccnews.phrase("  Taylor   Swift ") == "taylor swift"


def test_scan_counts_distinct_html_200_urls_per_day():
    warc = _warc(
        _record("https://a/1", "2026-11-05T23:59:59Z", "Taylor Swift"),
        _record("https://a/2", "2026-11-06T00:00:01Z", "taylor swift and Ye"),
        _record("https://a/3", "2026-11-06T01:00:00Z", "Taylor Swift", status=404),
        _record("https://a/4", "2026-11-06T01:00:00Z", "Taylor Swift", ctype="application/pdf"),
        _record("https://a/5", "2026-11-06T01:00:00Z", "Taylor Swift", wtype="request"),
    )
    # Structural WARC/day test uses fake QIDs; skip P (see test_text_sources_policy_p.py).
    s = ccnews.scan(io.BufferedReader(gzip.GzipFile(fileobj=io.BytesIO(warc))),
                    ccnews.Matcher(PEOPLE), use_policy=False)
    assert s["days"]["2026-11-05"]["html"] == 1
    assert s["days"]["2026-11-06"]["html"] == 1  # 404, pdf and request records ignored
    assert s["days"]["2026-11-06"]["hits"] == {
        "Q1": [ccnews.url_hash("https://a/2")], "Q3": [ccnews.url_hash("https://a/2")]}
    # Same URL in two files counts once; people never seen get 0, not missing.
    obs = ccnews.day_counts([s, s], date(2026, 11, 6), PEOPLE)
    assert {o.person_id: o.value for o in obs} == {"Q1": 1.0, "Q2": 0.0, "Q3": 1.0}
    assert ccnews.day_counts([s], date(2026, 11, 7), PEOPLE) == []  # no data != zero


def test_files_for_day_includes_spill_file_and_waits_for_completion():
    paths = ["crawl-data/CC-NEWS/2026/11/CC-NEWS-20261104233717-00103.warc.gz",
             "crawl-data/CC-NEWS/2026/11/CC-NEWS-20261105024846-00104.warc.gz",
             "crawl-data/CC-NEWS/2026/11/CC-NEWS-20261106024415-00116.warc.gz"]
    assert ccnews.files_for_day(paths, date(2026, 11, 5)) == paths[:2]
    assert ccnews.files_for_day(paths, date(2026, 11, 6)) is None


def test_live_path_resumes_from_cache(tmp_path):
    day = date(2026, 11, 5)
    files = {
        "crawl-data/CC-NEWS/2026/11/CC-NEWS-20261104233717-00103.warc.gz":
            _warc(_record("https://n/1", "2026-11-05T00:10:00Z", "Beyoncé")),
        "crawl-data/CC-NEWS/2026/11/CC-NEWS-20261105024846-00104.warc.gz":
            _warc(_record("https://n/2", "2026-11-05T03:00:00Z", "Beyoncé, Ye")),
        "crawl-data/CC-NEWS/2026/11/CC-NEWS-20261106024415-00116.warc.gz": _warc(),
    }
    listing = gzip.compress("\n".join(files).encode())
    calls = []

    def opener(url):
        calls.append(url)
        if url.endswith("2026/11/warc.paths.gz"):
            return io.BytesIO(listing)
        if url.endswith("warc.paths.gz"):
            raise FileNotFoundError(url)
        return io.BytesIO(files[url.removeprefix(ccnews.BASE)])

    src = ccnews.CCNewsSource(cache_dir=tmp_path, opener=opener, directory=tmp_path,
                              today=lambda: date(2026, 11, 7))
    first = src.fetch_latest(None, day, day)
    warcs = [c for c in calls if c.endswith(".warc.gz")]
    assert len(warcs) == 2  # only the two files holding 2026-11-05
    calls.clear()
    second = src.fetch_latest(None, day, day)
    assert second == first
    assert not [c for c in calls if c.endswith(".warc.gz")]  # served from the cache
    assert all(o.source == "ccnews" and o.date == day for o in first)
    assert {o.person_id for o in first} == set(ccnews.load_people())


# --------------------------------------------------------------------------- committed real data
def _rows():
    with gzip.open(SNAP / "ccnews.csv.gz", "rt", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_snapshot_covers_universe_counts_only():
    rows = _rows()
    assert set(rows[0]) == {"person_id", "date", "value"}
    people = ccnews.load_people()
    days = sorted({r["date"] for r in rows})
    assert len(rows) == len(people) * len(days)
    assert {r["person_id"] for r in rows} == set(people)
    assert all(r["value"].isdigit() for r in rows)
    assert sum(int(r["value"]) > 0 for r in rows) > len(rows) // 4  # real news mentions
    meta = json.loads((SNAP / "ccnews.meta.json").read_text())
    assert meta["window"] == f"{days[0]}..{days[-1]}"
    assert (SNAP / "ccnews.csv.gz").stat().st_size < 50 * 2**20


def test_snapshot_equals_committed_raw_summaries():
    meta = json.loads((SNAP / "ccnews.meta.json").read_text())
    summaries = [json.loads(ccnews.summary_path(RAW, p).read_text()) for p in meta["files"]]
    for s in summaries:  # counts and URL hashes only, never article text
        assert set(s) == {"file", "retrieved", "days"}
        for slot in s["days"].values():
            assert set(slot) == {"html", "hits"}
            assert all(len(h) == 16 for hs in slot["hits"].values() for h in hs)
    people = ccnews.load_people()
    rows = _rows()
    for d in sorted({r["date"] for r in rows}):
        want = {o.person_id: o.value for o in ccnews.day_counts(summaries, date.fromisoformat(d),
                                                                 people)}
        got = {r["person_id"]: float(r["value"]) for r in rows if r["date"] == d}
        assert got == want


def test_fetch_reads_snapshot_offline():
    rows = _rows()
    d = date.fromisoformat(rows[0]["date"])
    obs = ccnews.SOURCE.fetch(None, d, d)
    assert len(obs) == len(ccnews.load_people())
    assert all(o.source == "ccnews" for o in obs)
