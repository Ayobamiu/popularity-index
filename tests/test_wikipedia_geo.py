"""Wikimedia DP per-country parser + snapshot (recorded fixtures)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from popindex.geo import geo_registry, region_scores
from popindex.sources_geo.wikipedia_geo import parse_country_project_page_tsv

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "tests" / "fixtures" / "geo" / "wikipedia_country_project_page_2026-09-15_sample.tsv"


def test_parse_recorded_tsv_sample():
    """Sample is a real slice of the 2026-09-15 country_project_page release."""
    text = SAMPLE.read_text(encoding="utf-8")
    assert "\t" in text.splitlines()[0]
    obs = parse_country_project_page_tsv(text, date(2026, 9, 15))
    assert obs
    assert all(o.source == "wikipedia_geo" for o in obs)
    assert all(len(o.location) == 2 for o in obs)
    # Known row from the live file (research probe shape): Q26876 appears.
    taylor = [o for o in obs if o.person_id == "Q26876"]
    assert taylor
    # Counts are positive DP releases (release floor ≥ 90 for lower-risk countries).
    assert all(o.value >= 90 for o in taylor)


def test_geo_registry_exposes_wikipedia_geo():
    reg = geo_registry()
    assert "wikipedia_geo" in reg
    assert reg["wikipedia_geo"].location_scheme == "ISO3166-1"


def test_committed_snapshot_france_ranking_uses_real_counts():
    """Offline FR ranking from the committed wikipedia_geo snapshot (real DP sums)."""
    src = geo_registry()["wikipedia_geo"]
    day = date(2026, 9, 15)
    obs = src.fetch(None, day, day)
    assert len(obs) > 100
    fr = [o for o in obs if o.location == "FR"]
    assert fr
    scores = region_scores(obs, {"FR"}, day, day)
    assert scores
    # Top FR reader-attention person that day must be someone with an FR row.
    top = max(scores, key=scores.get)
    assert any(o.person_id == top and o.location == "FR" for o in obs)
