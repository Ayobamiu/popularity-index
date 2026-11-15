"""GDELT geo: synthetic parser-shape fixture + real GKG-derived snapshot.

DOC ``timelinesourcecountry`` could not be recorded here (HTTP 429). Real
press-by-country values come from the GKG bulk route documented in
``data/snapshots/gdelt_geo.meta.json``.
"""

from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

from popindex.geo import fips_to_iso, geo_registry, name_to_iso, region_scores
from popindex.sources_geo.gdelt_geo import parse_timelinesourcecountry_json

ROOT = Path(__file__).resolve().parents[1]
SHAPE = ROOT / "tests" / "fixtures" / "geo" / "timelinesourcecountry_sample.json"
GKG_SAMPLE = ROOT / "tests" / "fixtures" / "geo" / "gkg_sourcecountry_2026-09-15_sample.csv"


def test_parse_timelinesourcecountry_shape_fixture_is_labeled_synthetic():
    """Parser shape only — fixture provenance must not claim a live DOC recording."""
    payload = json.loads(SHAPE.read_text(encoding="utf-8"))
    prov = payload.get("_provenance") or {}
    assert prov.get("kind") == "synthetic_parser_shape"
    obs = parse_timelinesourcecountry_json(payload, "Q26876")
    assert {(o.location, o.date.isoformat()) for o in obs} >= {
        ("ES", "2026-09-15"),
        ("FR", "2026-09-15"),
        ("US", "2026-09-15"),
    }
    spain = [o for o in obs if o.location == "ES" and o.date == date(2026, 9, 15)]
    assert len(spain) == 1
    assert spain[0].value == 0.11  # value from the synthetic fixture, not a live recording


def test_fips_and_name_crosswalk_separate_tables():
    assert fips_to_iso("UK") == "GB"
    assert fips_to_iso("JA") == "JP"
    assert fips_to_iso("SP") == "ES"
    assert name_to_iso("United States") == "US"
    assert name_to_iso("Spain") == "ES"
    assert name_to_iso("United States of America") == "US"
    # Invented N### keys must not exist as FIPS codes.
    assert fips_to_iso("N166") is None


def test_geo_registry_gdelt_geo_uses_real_gkg_derived_snapshot():
    """Committed gdelt_geo snapshot is non-empty GKG-derived press-by-country data."""
    reg = geo_registry()
    assert "gdelt_geo" in reg
    day = date(2026, 9, 15)
    obs = reg["gdelt_geo"].fetch(None, day, day)
    assert len(obs) > 100
    assert all(o.source == "gdelt_geo" for o in obs)
    assert all(len(o.location) == 2 for o in obs)
    # Fixture sample rows must appear in the snapshot (recorded derivation, not typed for the test).
    with GKG_SAMPLE.open(newline="", encoding="utf-8") as f:
        sample = list(csv.DictReader(f))
    assert sample
    top = sample[0]
    match = [
        o
        for o in obs
        if o.person_id == top["person_id"]
        and o.location == top["location"]
        and abs(o.value - float(top["value"])) < 1e-9
    ]
    assert match, f"snapshot missing fixture row {top}"


def test_gkg_derived_us_ranking_uses_real_counts():
    src = geo_registry()["gdelt_geo"]
    day = date(2026, 9, 15)
    obs = src.fetch(None, day, day)
    # decisions/W6-geo-fixes.md Q1 (a): GDELT rows alone are "press only" and are refused...
    assert region_scores(obs, {"US"}, day, day) == {}
    # ...so the real GKG counts are scored together with the US reader rows, and they matter.
    wiki = geo_registry()["wikipedia_geo"].fetch(None, day, day)
    scores = region_scores(wiki + obs, {"US"}, day, day)
    assert scores
    assert scores != region_scores(wiki, {"US"}, day, day)
    top = max(scores, key=scores.get)
    assert any(o.person_id == top and o.location == "US" for o in obs)
