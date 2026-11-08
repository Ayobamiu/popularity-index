"""GDELT TimelineSourceCountry parser (recorded fixture) + empty snapshot."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from popindex.geo import fips_to_iso, geo_registry, name_to_iso
from popindex.sources_geo.gdelt_geo import parse_timelinesourcecountry_json

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "tests" / "fixtures" / "geo" / "timelinesourcecountry_sample.json"


def test_parse_recorded_timelinesourcecountry_json():
    payload = json.loads(SAMPLE.read_text(encoding="utf-8"))
    obs = parse_timelinesourcecountry_json(payload, "Q76")
    assert {(o.location, o.date.isoformat()) for o in obs} >= {
        ("ES", "2017-12-12"),
        ("FR", "2017-12-12"),
        ("GM", "2017-12-12"),
    }
    spain = [o for o in obs if o.location == "ES" and o.date == date(2017, 12, 12)]
    assert len(spain) == 1
    assert spain[0].value == 0.462  # recorded gist value, not invented for the test


def test_fips_and_name_crosswalk():
    assert fips_to_iso("UK") == "GB"
    assert fips_to_iso("JA") == "JP"
    assert fips_to_iso("SP") == "ES"
    assert name_to_iso("United States") == "US"
    assert name_to_iso("Spain") == "ES"


def test_geo_registry_exposes_gdelt_geo():
    reg = geo_registry()
    assert "gdelt_geo" in reg
    # Header-only snapshot until DOC API refresh succeeds.
    assert reg["gdelt_geo"].fetch(None, date(2026, 9, 15), date(2026, 9, 17)) == []
