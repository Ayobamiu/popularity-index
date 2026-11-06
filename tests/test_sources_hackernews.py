"""Tests for the Hacker News discussion-volume source (offline, from committed snapshot)."""

import csv
import gzip
import json
from datetime import date
from pathlib import Path

from popindex.sources import registry

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "data" / "snapshots"
START = date(2025, 1, 1)
END = date(2026, 10, 31)


def _snapshot_rows():
    plain, gz = SNAP / "hackernews.csv", SNAP / "hackernews.csv.gz"
    assert plain.exists() or gz.exists(), "no hackernews snapshot committed"
    path = plain if plain.exists() else gz
    if path.suffix == ".gz":
        with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
            yield from csv.DictReader(f)
    else:
        with path.open(newline="", encoding="utf-8") as f:
            yield from csv.DictReader(f)


def test_hackernews_registered():
    sources = registry()
    assert "hackernews" in sources
    assert sources["hackernews"].name == "hackernews"


def test_snapshot_covers_window_and_enough_people():
    rows = list(_snapshot_rows())
    assert rows, "hackernews snapshot is empty"
    assert set(rows[0]) == {"person_id", "date", "value"}
    people = {r["person_id"] for r in rows}
    assert len(people) >= 100, f"only {len(people)} people in hackernews snapshot"
    for r in rows:
        d = date.fromisoformat(r["date"])
        assert START <= d <= END, f"date {d} outside window"
        assert float(r["value"]) >= 0


def test_fetch_loads_offline_and_filters():
    src = registry()["hackernews"]
    one = src.fetch(["Q26876"], date(2025, 1, 1), date(2025, 1, 31))
    assert one, "expected January 2025 observations for Q26876"
    assert all(o.person_id == "Q26876" and o.source == "hackernews" for o in one)
    assert all(date(2025, 1, 1) <= o.date <= date(2025, 1, 31) for o in one)
    assert all(o.value >= 0 for o in one)
    assert src.fetch(["Q26876"], date(2024, 1, 1), date(2024, 1, 31)) == []


def test_meta_documents_provenance():
    meta = json.loads((SNAP / "hackernews.meta.json").read_text())
    assert {"source_url_template", "retrieved", "window", "notes"} <= set(meta)
    assert "algolia" in meta["source_url_template"]
    assert meta["window"] == "2025-01-01..2026-10-31"
