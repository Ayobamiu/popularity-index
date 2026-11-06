"""Frozen contract (tag contract-v1). Outside validation on real, committed data (offline, deterministic)."""

import csv
import json
import subprocess
import sys
from pathlib import Path

from popindex.validate import run

ROOT = Path(__file__).resolve().parents[2]


def test_reference_data_is_sourced():
    for name in ("yougov.csv", "events.csv"):
        rows = list(csv.DictReader((ROOT / "data" / "reference" / name).open()))
        assert rows, f"{name} is empty"
        assert all((r.get("source_url") or "").startswith("http") for r in rows), f"{name}: every row needs source_url"


def test_agrees_with_surveys_and_catches_known_events():
    r = run(offline=True)
    assert r["n_people"] >= 100
    assert r["yougov_spearman"] >= 0.6
    assert r["n_events"] >= 20
    assert r["event_recall"] >= 0.8


def test_cli_ranks_with_trends():
    out = subprocess.run(
        [sys.executable, "-m", "popindex", "rank", "--top", "10", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=600, check=True,
    )
    rows = json.loads(out.stdout)
    assert len(rows) == 10
    for row in rows:
        assert {"person", "score", "day_change", "month_change"} <= set(row)
    scores = [row["score"] for row in rows]
    assert scores == sorted(scores, reverse=True)
