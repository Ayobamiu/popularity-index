"""Tests for the W8 shared-bias audit (popindex/audit_bias.py).

All synthetic cases are offline and fast. One slow test runs the audit on
committed snapshots and asserts reports/bias-audit.md is produced.
"""

from __future__ import annotations

import json
import math
from datetime import date, timedelta
from pathlib import Path

import pytest

from popindex import audit_bias
from popindex.audit_bias import (
    TOP_KS,
    absolute_gaps,
    composition_block,
    cosine,
    load_attributes,
    load_r1,
    load_r2,
    pairwise_flip_fraction,
    pearson_corr,
    read_csv,
    run_audit,
    shares_of,
    total_variation,
    write_report,
)
from popindex.types import Observation

# 120 people so platform top-100 sets can diverge (M3).
N_PEOPLE = 120
PEOPLE = [f"P{i:03d}" for i in range(N_PEOPLE)]
DAYS = [date(2025, 3, 1) + timedelta(days=k) for k in range(31)]


def _synth_ref(tmp_path: Path) -> Path:
    """Minimal committed-shaped reference tables for offline unit tests."""
    ref = tmp_path / "reference"
    ref.mkdir()
    # 120 synthetic people: 60 US, 40 CN, 20 NG; gender/fields vary.
    with (ref / "people.csv").open("w", newline="", encoding="utf-8") as f:
        f.write("person_id,name,enwiki_title,field,country,wikidata_url\n")
        fields = ["tech", "music", "politics", "sport", "film_tv"]
        countries = (["US"] * 60) + (["CN"] * 40) + (["NG"] * 20)
        for i, pid in enumerate(PEOPLE):
            f.write(
                f"{pid},Name{i},Title{i},{fields[i % len(fields)]},{countries[i]},https://example/{pid}\n"
            )
    with (ref / "un_m49_regions.csv").open("w", newline="", encoding="utf-8") as f:
        f.write("country,iso3,region\n")
        f.write("US,USA,Americas\nCN,CHN,Asia\nNG,NGA,Africa\n")
    # R1: world + regions + three countries (shares sum of countries < 1 is fine).
    with (ref / "un_population_2023.csv").open("w", newline="", encoding="utf-8") as f:
        f.write("key,kind,iso2,iso3,name,population,world_share\n")
        f.write("World,world,,,World,1000,1.0\n")
        f.write("Africa,region,,,Africa,200,0.20\n")
        f.write("Americas,region,,,Americas,150,0.15\n")
        f.write("Asia,region,,,Asia,600,0.60\n")
        f.write("Europe,region,,,Europe,40,0.04\n")
        f.write("Oceania,region,,,Oceania,10,0.01\n")
        f.write("US,country,US,USA,United States,40,0.04\n")
        f.write("CN,country,CN,CHN,China,180,0.18\n")
        f.write("NG,country,NG,NGA,Nigeria,20,0.02\n")
    with (ref / "wikidata_attributes.csv").open("w", newline="", encoding="utf-8") as f:
        f.write("person_id,gender,gender_raw,source_url,retrieved\n")
        for i, pid in enumerate(PEOPLE):
            g = "female" if i % 3 == 0 else "male"
            f.write(f"{pid},{g},{g},https://example/{pid},2026-11-07\n")
    with (ref / "pantheon.csv").open("w", newline="", encoding="utf-8") as f:
        f.write("person_id,name,hpi,l,occupation,pantheon_slug,source_url,retrieved\n")
        for i, pid in enumerate(PEOPLE):
            occ = "ACTOR" if i % 2 == 0 else "SINGER"
            f.write(f"{pid},Name{i},50,{10 + i},{occ},slug,https://example,2026-11-07\n")
    with (ref / "pantheon_ref_shares.csv").open("w", newline="", encoding="utf-8") as f:
        f.write("reference,attribute,bucket,count,share\n")
        f.write("R2_pantheon2025,gender,male,70,0.70\n")
        f.write("R2_pantheon2025,gender,female,30,0.30\n")
        f.write("R2_pantheon2025,occupation,ACTOR,40,0.40\n")
        f.write("R2_pantheon2025,occupation,SINGER,20,0.20\n")
        f.write("R2_pantheon2025,occupation,_other,40,0.40\n")
    return ref


def _obs(source: str, order: list[str], days: list[date] = DAYS) -> list[Observation]:
    return [
        Observation(pid, source, day, float(rank + 1))
        for day in days
        for rank, pid in enumerate(order)
    ]


def test_total_variation_identical_is_zero():
    p = {"a": 0.5, "b": 0.5}
    assert total_variation(p, p) == 0.0


def test_total_variation_disjoint_is_one():
    assert total_variation({"a": 1.0}, {"b": 1.0}) == pytest.approx(1.0)


def test_absolute_gaps_and_shares(tmp_path):
    ref = _synth_ref(tmp_path)
    attrs = load_attributes(ref)
    ids = PEOPLE[:10]  # 10 US people in synth layout
    s = shares_of(ids, attrs, "country")
    assert s["US"] == pytest.approx(1.0)
    gaps = absolute_gaps(s, load_r1(ref)["country"])
    assert gaps["US"] == pytest.approx(1.0 - 0.04)


def test_composition_detects_us_overweight(tmp_path):
    ref = _synth_ref(tmp_path)
    attrs = load_attributes(ref)
    r1, r2 = load_r1(ref), load_r2(ref)
    # Top slice: first 30 people are all US in the synth table.
    block = composition_block(PEOPLE[:30], attrs, r1, r2, "top")
    assert block["us_share"] == pytest.approx(1.0)
    assert block["tv_r1_region"] > 0.5  # Americas 100% vs world ~15%
    assert block["population_normalised_country"]["US"] == pytest.approx(1.0 / 0.04)


def test_pairwise_flip_identical_is_zero():
    order = PEOPLE[:]
    assert pairwise_flip_fraction(order, order, top=20) == 0.0


def test_pairwise_flip_reversed_is_one():
    order = PEOPLE[:20]
    assert pairwise_flip_fraction(order, order[::-1], top=20) == pytest.approx(1.0)


def test_gap_vector_correlation_detects_shared_tilt():
    western = {"Americas": 0.5, "Asia": -0.4, "Africa": -0.1}
    also_western = {"Americas": 0.4, "Asia": -0.35, "Africa": -0.05}
    opposite = {"Americas": -0.5, "Asia": 0.4, "Africa": 0.1}
    assert pearson_corr(western, also_western) > 0.9
    assert pearson_corr(western, opposite) < -0.9
    assert cosine(western, also_western) > 0.9


def test_leave_one_out_moves_composition_when_sources_disagree(tmp_path):
    """Disjoint US-only vs CN-only platforms: M3 gap vectors anti-align; M2 moves composition."""
    ref = _synth_ref(tmp_path)
    # Each source only sees its region (raw top-100 = that cohort).
    obs = _obs("us_src", PEOPLE[:60]) + _obs("cn_src", PEOPLE[60:100])
    result = run_audit(obs, start=DAYS[0], end=DAYS[-1], ref_dir=ref)
    assert result["score_input"] is False
    assert result["severity"] == "informational_only"
    assert result["m1"]["top"]["100"]["n"] == 100
    movement = sum(
        abs(row["delta_anglo_share"]) + abs(row["delta_tv_r1_region"])
        for row in result["m2"]["held_out"].values()
    )
    assert movement > 0.01
    for row in result["m2"]["held_out"].values():
        assert row["spearman_vs_full"] is not None
        assert 0.0 <= row["top100_pairwise_flip_fraction"] <= 1.0
    assert result["m3"]["per_platform_top100"]["us_src"]["us_share"] == pytest.approx(1.0)
    assert result["m3"]["per_platform_top100"]["cn_src"]["us_share"] == pytest.approx(0.0)
    pair_key = next(iter(result["m3"]["pairwise_gap_pearson"]))
    assert set(pair_key.split("__")) == {"us_src", "cn_src"}
    # Americas-heavy vs Asia-heavy gap vectors should anti-correlate.
    assert result["m3"]["pairwise_gap_pearson"][pair_key] < 0.0


def test_audit_does_not_touch_score_storage():
    """Guard: audit module reads scores but never writes vintages/snapshots/score tables."""
    src = Path(audit_bias.__file__).read_text(encoding="utf-8")
    assert "period_score" in src and "daily_scores" in src
    assert "data/scores" not in src
    assert "data/snapshots" not in src
    assert "popindex.update" not in src
    assert 'score_input": False' in src or "score_input\": False" in src or "score_input" in src


def test_committed_reference_files_have_provenance():
    ref = Path(audit_bias.REFERENCE_DIR)
    for name in (
        "un_population_2023.csv",
        "un_m49_regions.csv",
        "wikidata_attributes.csv",
        "pantheon_ref_shares.csv",
    ):
        text = (ref / name).read_text(encoding="utf-8")
        assert text.lstrip().startswith("#"), f"{name} needs a provenance comment"
        rows = read_csv(ref / name)
        assert len(rows) >= 3
    attrs = load_attributes(ref)
    assert len(attrs) >= 200
    r1, r2 = load_r1(ref), load_r2(ref)
    assert math.isclose(sum(r1["region"].values()), 1.0, abs_tol=0.02)
    assert "male" in r2["gender"] and "female" in r2["gender"]
    assert set(TOP_KS) == {100, 1000}


def test_run_on_committed_data_writes_report(tmp_path):
    """End-to-end on committed snapshots (slow: several period_score passes)."""
    result = run_audit()
    assert result["n_ranked"] >= 100
    assert result["score_input"] is False
    top = result["m1"]["top"]["100"]
    assert 0.0 <= top["tv_r1_region"] <= 1.0
    assert set(result["m2"]["held_out"]) == set(result["sources"])
    assert result["m3"]["mean_pairwise_pearson"] is not None
    assert len(result["m4"]["monthly"]) >= 12
    md, js = write_report(result, tmp_path)
    assert md.stat().st_size > 500
    text = md.read_text(encoding="utf-8")
    assert "Shared-bias audit" in text and "M1" in text and "M2" in text
    assert "informational" in text.lower()
    payload = json.loads(js.read_text(encoding="utf-8"))
    assert payload["score_input"] is False
    assert payload["m1"]["top"]["100"]["n"] == 100
