"""Committed provenance evidence: append-only files, linked by sha256, built from caches."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
from datetime import date, datetime, timezone

from popindex import storage
from popindex import update as upd
from popindex.sources import ccnews
from popindex.sources import hackernews as hn
from popindex.sources import mastodon
from popindex.sources.gdelt import GdeltSource
from tests.test_sources_ccnews import _record, _warc
from tests.v2.test_live_fetchers import _fake_dump, _titles
from popindex.sources import wikipedia as wp

DAY = date(2026, 11, 28)


def test_write_evidence_is_append_only_and_idempotent(tmp_path):
    rel, sha = storage.write_evidence("hackernews", DAY, {"items": {"Q1": ["1"]}}, tmp_path)
    assert rel == "evidence/hackernews/2026-11/2026-11-28.json"
    assert sha == hashlib.sha256((tmp_path / rel).read_bytes()).hexdigest()
    first = (tmp_path / rel).read_bytes()
    assert storage.write_evidence("hackernews", DAY, {"items": {"Q1": ["1"]}}, tmp_path) == (rel, sha)
    rel2, _ = storage.write_evidence("hackernews", DAY, {"items": {"Q1": ["1", "2"]}}, tmp_path)
    assert rel2 == "evidence/hackernews/2026-11/2026-11-28.2.json"
    assert (tmp_path / rel).read_bytes() == first  # the earlier record is kept
    # Going back to the first content reuses the first file, writes nothing new.
    assert storage.write_evidence("hackernews", DAY, {"items": {"Q1": ["1"]}}, tmp_path)[0] == rel
    assert len(list((tmp_path / "evidence").rglob("*.json"))) == 2


def test_updater_links_evidence_in_manifest_and_detects_tampering(tmp_path):
    class Src:
        name = "hackernews"

        def evidence(self, day):
            return None if day.day == 29 else {"day": day.isoformat(), "items": {}}

    raw = upd._write_evidence(Src(), [DAY, date(2026, 11, 29)], tmp_path)
    assert [r["day"] for r in raw] == ["2026-11-28"]  # no evidence = nothing linked
    rows = [storage.VintageRow("Q1", "2026-11-28", "1", "", "new")]
    storage.write_vintage("hackernews", DAY, rows, raw, v2_dir=tmp_path)
    assert storage.verify_evidence("hackernews", tmp_path) == []
    (tmp_path / raw[0]["evidence"]).write_text("{}")
    assert storage.verify_evidence("hackernews", tmp_path) == [
        "hackernews: evidence evidence/hackernews/2026-11/2026-11-28.json sha256 mismatch"]
    assert upd._write_evidence(object.__new__(type("NoEv", (), {"name": "bluesky"})), [DAY], tmp_path) == []


def test_wikipedia_evidence_pins_the_dump(tmp_path):
    src = wp.WikipediaSource(cache_dir=tmp_path, titles_path=_titles(tmp_path),
                             today=lambda: date(2026, 11, 30), fetch_dump=_fake_dump,
                             directory=tmp_path, use_v2=False)
    assert src.evidence(DAY) is None  # nothing fetched yet
    src.fetch_latest(None, DAY, DAY)
    ev = src.evidence(DAY)
    dump = next((tmp_path / "wikipedia-dumps").glob("*.bz2"))
    assert ev["file"] == {"url": wp.dump_url(DAY), "bytes": dump.stat().st_size,
                          "sha256": hashlib.sha256(dump.read_bytes()).hexdigest()}
    assert "views" not in ev  # the public file is the record, not our extract


def test_gdelt_evidence_pins_the_day_file(tmp_path):
    src = GdeltSource(cache_dir=tmp_path, directory=tmp_path, use_v2=False,
                      today=lambda: date(2026, 11, 30))
    d = tmp_path / "gdelt-extract"
    d.mkdir()
    (d / f"{DAY}.json").write_text(json.dumps({
        "url": "https://data.gdeltproject.org/gkg/20261128.gkg.csv.zip", "bytes": 3,
        "sha256": "ab", "n_rows": 2, "stamp": {"policy": "P"}, "counts": {"Q1": 2}}))
    ev = src.evidence(DAY)
    assert ev["file"]["url"].endswith("20261128.gkg.csv.zip") and ev["matcher"] == {"policy": "P"}
    assert "counts" not in ev


def test_hackernews_evidence_lists_counted_item_ids(tmp_path):
    src = hn.HackerNewsSource(cache_dir=tmp_path, directory=tmp_path, use_v2=False,
                              today=lambda: date(2026, 11, 30))
    src.cache.mkdir(parents=True)
    (src.cache / f"{DAY}.json").write_text(json.dumps({
        "matcher": hn.LIVE_MATCHER_ID, "n_items": 9, "hits": {"Q1": ["50692137", "50692138"]}}))
    ev = src.evidence(DAY)
    assert ev["items"] == {"Q1": ["50692137", "50692138"]} and ev["n_items_read"] == 9


def test_mastodon_evidence_keeps_nonzero_server_counts(tmp_path):
    retrieved = date(2026, 11, 30)
    midnight = int(datetime(2026, 11, 28, tzinfo=timezone.utc).timestamp())
    day_dir = tmp_path / retrieved.isoformat()
    day_dir.mkdir()
    for pid, uses in (("Q1", 3), ("Q2", 0)):
        (day_dir / f"{pid}.json").write_text(json.dumps({
            "request": f"https://mastodon.social/api/v1/tags/{pid.lower()}", "retrieved": "2026-11-30",
            "response": {"history": [{"day": str(midnight), "accounts": str(uses), "uses": str(uses)},
                                     {"day": str(midnight + 86400), "accounts": "7", "uses": "7"}]}}))
    src = mastodon.MastodonSource(cache_dir=tmp_path, directory=tmp_path, use_v2=False,
                                  today=lambda: retrieved, min_interval=0.0)
    ev = src.evidence(DAY)
    assert ev["n_tags_requested"] == 2
    assert ev["tags"] == {"Q1": {"request": "https://mastodon.social/api/v1/tags/q1",
                                 "accounts": 3, "uses": 3}}
    assert src.evidence(date(2026, 11, 1)) is None  # outside the ~7-day history served
    assert src.evidence(retrieved) is None  # the retrieval day is still filling up


def test_ccnews_records_warc_sha256_and_day_files(tmp_path):
    files = {
        "crawl-data/CC-NEWS/2026/11/CC-NEWS-20261104233717-00103.warc.gz":
            _warc(_record("https://n/1", "2026-11-05T00:10:00Z", "Beyoncé")),
        "crawl-data/CC-NEWS/2026/11/CC-NEWS-20261105024846-00104.warc.gz":
            _warc(_record("https://n/2", "2026-11-05T03:00:00Z", "Beyoncé, Ye")),
        "crawl-data/CC-NEWS/2026/11/CC-NEWS-20261106024415-00116.warc.gz": _warc(),
    }
    listing = gzip.compress("\n".join(files).encode())

    def opener(url):
        if url.endswith("2026/11/warc.paths.gz"):
            return io.BytesIO(listing)
        if url.endswith("warc.paths.gz"):
            raise FileNotFoundError(url)
        return io.BytesIO(files[url.removeprefix(ccnews.BASE)])

    day = date(2026, 11, 5)
    src = ccnews.CCNewsSource(cache_dir=tmp_path, opener=opener, directory=tmp_path, use_v2=False,
                              today=lambda: date(2026, 11, 7))
    src.fetch_latest(None, day, day)
    ev = src.evidence(day)
    want = list(files)[:2]
    assert [f["url"] for f in ev["files"]] == [ccnews.BASE + p for p in want]
    for f, p in zip(ev["files"], want):
        assert f["sha256"] == hashlib.sha256(files[p]).hexdigest() and f["bytes"] == len(files[p])
    assert ev["html_pages_on_day"] == 2
    assert src.evidence(date(2026, 11, 6)) is None  # no file of that day was scanned
