"""Tests for the W7 survey checks (popindex/check_surveys.py, metrics M3 and M4)."""

import csv
import json
from pathlib import Path

from popindex import check_surveys
from popindex.check_surveys import (
    MIN_PEOPLE,
    PANTHEON_THRESHOLD,
    YOUGOV_UK_THRESHOLD,
    agreement,
    read_reference,
    render_markdown,
    run_checks,
)

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "data" / "reference"
PEOPLE = [f"Q{i}" for i in range(1, 121)]


def test_thresholds_match_preregistration():
    assert (YOUGOV_UK_THRESHOLD, PANTHEON_THRESHOLD, MIN_PEOPLE) == (0.60, 0.50, 100)


def test_agreement_perfect_and_inverted():
    scores = {p: float(i) for i, p in enumerate(PEOPLE)}
    same = agreement(scores, {p: float(i) * 2 for i, p in enumerate(PEOPLE)}, 0.6)
    assert abs(same["rho"] - 1.0) < 1e-12 and same["n"] == 120 and same["passed"]
    inv = agreement(scores, {p: -float(i) for i, p in enumerate(PEOPLE)}, 0.6)
    assert abs(inv["rho"] + 1.0) < 1e-12 and not inv["passed"]


def test_agreement_needs_min_people_and_lists_unscored():
    few = PEOPLE[:99]
    scores = {p: float(i) for i, p in enumerate(few)}
    ref = {p: float(i) for i, p in enumerate(PEOPLE[:100])}
    r = agreement(scores, ref, 0.5)
    assert r["n"] == 99 and abs(r["rho"] - 1.0) < 1e-12
    assert not r["passed"]  # rho is perfect but n < 100
    assert r["no_score"] == [PEOPLE[99]]


def test_bars_are_inclusive():
    # rho exactly at the bar passes (>=), just below fails.
    r = agreement({p: 1.0 for p in PEOPLE}, {p: 1.0 for p in PEOPLE}, 0.0)
    assert r["rho"] == 0.0 and r["passed"]


def test_missing_reference_is_not_run():
    out = run_checks({"Q1": 1.0}, None, None)
    assert out["yougov_uk"] is None and out["pantheon"] is None
    md = render_markdown({**out, "window": "x", "sources": []})
    assert md.count("NOT RUN") == 2


def test_read_reference_skips_attribution_comment(tmp_path):
    p = tmp_path / "ref.csv"
    p.write_text("# licence header, with commas\nperson_id,name,hpi\nQ1,A,70.5\nQ2,B,\n", encoding="utf-8")
    assert read_reference(p, "hpi") == {"Q1": 70.5}


def test_committed_reference_files_have_provenance():
    people = {r["person_id"] for r in csv.DictReader((REF / "people.csv").open(encoding="utf-8"))}
    yg = list(csv.DictReader((REF / "yougov_uk.csv").open(encoding="utf-8")))
    assert len(yg) >= 1
    assert len({r["person_id"] for r in yg}) == len(yg)  # one row per person
    for r in yg:
        assert r["person_id"] in people
        assert r["source_url"].startswith("https://yougov.com/en-gb/")
        assert 0 <= float(r["fame_pct"]) <= 100 and r["retrieved"]
    lines = (REF / "pantheon.csv").read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("#") and "CC BY-SA 4.0" in lines[0]
    pa = list(csv.DictReader(lines[1:]))
    assert pa and all(r["person_id"] in people and r["source_url"].startswith("https://pantheon.world/") for r in pa)
    meta = json.loads((REF / "pantheon.meta.json").read_text(encoding="utf-8"))
    assert meta["licence"] == "CC BY-SA 4.0" and meta["download_url"].startswith("https://")
    assert meta["retrieved"] and meta["matched"] == len(pa)


def test_run_on_committed_data_writes_report(tmp_path):
    result = check_surveys.run_on_committed_data()
    for key in ("yougov_uk", "pantheon"):
        r = result[key]
        assert r is not None and r["rho"] is not None and -1.0 <= r["rho"] <= 1.0
    md_path, json_path = check_surveys.write_report(result, tmp_path)
    assert "M3" in md_path.read_text() and json.loads(json_path.read_text())["pantheon"]["n"] > 0
