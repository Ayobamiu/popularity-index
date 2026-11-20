"""Owner-approved geo-spoofing fixes (decisions/W6-geo-fixes.md: "Q1 a, Q2 a, Q3 c").

Q1 (a): reader-signal gate (press-only refused; not-published rows dropped from mixed regions).
Q2 (a): n_people and a DP-noise rank interval beside each country rank.
Red-team counterparts: tests/redteam/test_geo_spoof_r2.py (G5, G6, G8).
"""

from __future__ import annotations

import json
from datetime import date

import pytest

from popindex import queries
from popindex.__main__ import main
from popindex.geo import (
    DP_TIERS,
    _dp_half_width,
    region_query_allowed,
    region_rank_table,
    region_reader_status,
    region_scores,
    scored_region,
)
from popindex.types_v2 import LocatedObservation

D = date(2026, 9, 15)


def _obs(person, source, value, country, day=D):
    return LocatedObservation(person, source, day, float(value), country)


def _world():
    rows = []
    for i in range(6):
        rows.append(_obs(f"p{i}", "wikipedia_geo", 100 + 50 * i, "FR"))
        rows.append(_obs(f"p{i}", "gdelt_geo", 1 + i, "FR"))
    rows.append(_obs("p0", "gdelt_geo", 1e6, "RU"))
    rows.append(_obs("p0", "gdelt_geo", 1e6, "LU"))
    return rows


def test_scored_region_drops_not_published():
    assert scored_region({"ru", "FR"}) == {"FR"}
    assert scored_region({"RU", "CN"}) == set()


def test_mixed_region_with_not_published_scores_like_published_part():
    obs = _world()
    assert region_scores(obs, {"RU", "FR"}, D, D) == region_scores(obs, {"FR"}, D, D)
    assert region_scores(obs, {"RU"}, D, D) == {}


def test_reader_status_labels():
    obs = _world()
    assert region_reader_status(obs, {"RU"}) == "not_published"
    assert region_reader_status(obs, {"DE"}) == "no_data"
    assert region_reader_status(obs, {"LU"}) == "press_only"
    assert region_reader_status(obs, {"FR"}) == "ok"
    assert region_reader_status(obs, {"FR"}, date(2026, 9, 16), date(2026, 9, 16)) == "no_data"
    assert region_scores(obs, {"LU"}, D, D) == {}
    assert not region_query_allowed({"LU"}, obs)
    assert region_query_allowed({"LU"})  # code list alone cannot see missing reader rows
    assert region_query_allowed({"FR"}, obs)


def test_gate_is_presence_based_not_a_threshold():
    """One reader row, however small, makes a country rankable (no tuned cutoff)."""
    obs = _world() + [_obs("p1", "wikipedia_geo", 1, "LU")]
    assert region_reader_status(obs, {"LU"}) == "ok"
    assert set(region_scores(obs, {"LU"}, D, D)) == {"p0", "p1"}


def test_rank_table_fields_and_interval_bounds():
    table = region_rank_table(_world(), {"FR"}, D, D)
    assert [r["rank"] for r in table] == list(range(1, 7))
    assert all(r["n_people"] == 6 for r in table)
    assert all(1 <= r["rank_lo"] <= r["rank"] <= r["rank_hi"] <= 6 for r in table)
    # Rows 50 apart under ±35.7 noise: some neighbours must be able to swap.
    assert any(r["rank_lo"] < r["rank_hi"] for r in table)
    assert table == region_rank_table(_world(), {"FR"}, D, D)


def test_rank_interval_is_a_point_without_dp_rows():
    obs = [_obs(f"p{i}", "press_syn", 10 + i, "FR") for i in range(4)]
    table = region_rank_table(obs, {"FR"}, D, D)
    assert [(r["rank_lo"], r["rank_hi"]) for r in table] == [(r["rank"], r["rank"]) for r in table]


def test_rank_table_empty_when_refused():
    assert region_rank_table(_world(), {"LU"}, D, D) == []
    assert region_rank_table(_world(), {"RU"}, D, D) == []


def test_dp_half_width_tier_from_smallest_released_row():
    obs = [
        _obs("a", "wikipedia_geo", 90, "FR"),
        _obs("b", "wikipedia_geo", 5000, "FR"),
        _obs("a", "wikipedia_geo", 600, "BD"),
        _obs("a", "wikipedia_geo", 1200, "EG"),
        _obs("a", "gdelt_geo", 1, "LU"),
    ]
    half = _dp_half_width(obs)
    assert half == {"FR": DP_TIERS[2][1], "BD": DP_TIERS[1][1], "EG": DP_TIERS[0][1]}


def test_cli_country_rank_publishes_people_count_and_interval(capsys):
    assert main(["rank", "--date", "2026-09-15", "--country", "FR", "--top", "5", "--format", "json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert len(rows) == 5
    n = rows[0]["n_people"]
    assert n > 5
    for r in rows:
        assert r["n_people"] == n
        assert r["rank_lo"] <= r["rank"] <= r["rank_hi"] <= n


def test_cli_country_rank_table_shows_interval(capsys):
    assert main(["rank", "--date", "2026-09-15", "--country", "PT", "--top", "3"]) == 0
    out = capsys.readouterr().out
    assert "DP rank range" in out and "of" in out


def test_cli_country_person_row_has_interval(capsys):
    assert main(["rank", "--date", "2026-09-15", "--country", "FR", "--person", "Q26876", "--format", "json"]) == 0
    (row,) = json.loads(capsys.readouterr().out)
    assert row["person_id"] == "Q26876" and "n_people" in row and "rank_lo" in row


def test_cli_press_only_country_refused_with_label(capsys):
    assert main(["rank", "--from", "2026-09-15", "--to", "2026-09-17", "--country", "LU"]) == 2
    assert "press only" in capsys.readouterr().err


def test_queries_press_only_refused_for_date_and_history():
    with pytest.raises(ValueError, match="press only"):
        queries.scores_for_date(D, region={"LU"})
    with pytest.raises(ValueError, match="press only"):
        queries.history_series("Q26876", D, D, region={"LU"})


def test_region_date_rank_matches_daily_scores():
    """The new rank path (period over one day) ranks like the daily path it replaced."""
    rows = queries.region_rank_rows({"FR"}, D, D, queries.load_people(), top=10_000)
    daily = queries.scores_for_date(D, region={"FR"})
    assert {r["person_id"]: r["score"] for r in rows} == pytest.approx(daily)
