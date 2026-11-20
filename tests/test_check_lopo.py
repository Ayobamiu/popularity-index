"""Tests for the W7 leave-one-platform-out check (popindex/check_lopo.py).

Synthetic cells: sources that rank people the same way must score ~1 and pass;
an inverted source must score ~-1 and fail. One slow test runs the check on the
committed snapshots and asserts the report files are produced.
"""

from datetime import date, timedelta

from popindex import check_lopo
from popindex.check_lopo import (
    MAX_SKIPPED_FRAC,
    MEAN_THRESHOLD,
    MIN_PEOPLE,
    PER_SOURCE_FLOOR,
    calendar_months,
    cell_rho,
    monthly_totals,
    run_lopo,
)
from popindex.types import Observation

MARCH = [date(2025, 3, 1) + timedelta(days=k) for k in range(31)]
PEOPLE = [f"P{i:03d}" for i in range(60)]


def _obs(source: str, order: list[str], days: list[date] = MARCH) -> list[Observation]:
    """One observation per person per day; value = position in `order` (1-based)."""
    return [
        Observation(pid, source, day, float(rank + 1))
        for day in days
        for rank, pid in enumerate(order)
    ]


def test_thresholds_match_preregistration():
    assert (MEAN_THRESHOLD, PER_SOURCE_FLOOR, MIN_PEOPLE, MAX_SKIPPED_FRAC) == (0.60, 0.50, 50, 0.10)


def test_calendar_months_clip_to_window():
    months = calendar_months(date(2025, 1, 15), date(2025, 2, 10))
    assert months == [
        ("2025-01", date(2025, 1, 15), date(2025, 1, 31)),
        ("2025-02", date(2025, 2, 1), date(2025, 2, 10)),
    ]


def test_agreeing_source_scores_one():
    obs = _obs("a", PEOPLE) + _obs("b", PEOPLE)
    rho, n = cell_rho(obs, "b", date(2025, 3, 1), date(2025, 3, 31))
    assert n == 60
    assert rho == 1.0


def test_agreeing_sources_pass():
    obs = _obs("a", PEOPLE) + _obs("b", PEOPLE)
    result = run_lopo(obs, [("2025-03", date(2025, 3, 1), date(2025, 3, 31))])
    assert result["mean"] == 1.0
    assert result["per_source"] == {"a": 1.0, "b": 1.0}
    assert result["n_skipped"] == 0
    assert result["passed"] is True


def test_inverted_source_scores_minus_one():
    obs = _obs("a", PEOPLE) + _obs("c", PEOPLE[::-1])
    rho, n = cell_rho(obs, "c", date(2025, 3, 1), date(2025, 3, 31))
    assert n == 60
    assert rho == -1.0


def test_inverted_source_fails():
    obs = _obs("a", PEOPLE) + _obs("c", PEOPLE[::-1])
    result = run_lopo(obs, [("2025-03", date(2025, 3, 1), date(2025, 3, 31))])
    assert result["mean"] == -1.0
    assert result["passed"] is False


def test_small_cell_is_skipped():
    tiny = [f"Q{i:03d}" for i in range(10)]
    obs = _obs("a", tiny) + _obs("b", tiny)
    rho, n = cell_rho(obs, "b", date(2025, 3, 1), date(2025, 3, 31))
    assert (rho, n) == (None, 10)
    result = run_lopo(obs, [("2025-03", date(2025, 3, 1), date(2025, 3, 31))])
    assert result["n_skipped"] == 2
    assert result["mean"] is None
    assert result["passed"] is False


def test_union_covers_held_out_only_people():
    obs = _obs("a", PEOPLE[5:]) + _obs("b", PEOPLE)
    rho, n = cell_rho(obs, "b", date(2025, 3, 1), date(2025, 3, 31))
    assert n == 60  # union, with LOPO 0 for the 5 people source a lacks
    assert rho is not None and rho > 0.9


def test_monthly_totals_drops_bad_values():
    obs = [
        Observation("P001", "a", date(2025, 3, 5), 3.0),
        Observation("P001", "a", date(2025, 3, 6), float("nan")),
        Observation("P002", "a", date(2025, 3, 5), -1.0),
        Observation("P002", "a", date(2025, 3, 6), 2.0),
        Observation("P003", "b", date(2025, 3, 5), 9.0),
    ]
    assert monthly_totals(obs, "a", date(2025, 3, 1), date(2025, 3, 31)) == {"P001": 3.0, "P002": 2.0}


def test_committed_data_produces_report():
    import json

    assert check_lopo.main([]) == 0
    md_path = check_lopo.RESULTS_DIR / "lopo.md"
    json_path = check_lopo.RESULTS_DIR / "lopo.json"
    assert md_path.stat().st_size > 0
    assert json_path.stat().st_size > 0
    text = md_path.read_text()
    assert "LOPO" in text and ("PASS" in text or "FAIL" in text)
    result = json.loads(json_path.read_text())
    assert result["thresholds"] == {"mean": 0.60, "per_source_floor": 0.50, "min_people": 50, "max_skipped_frac": 0.10}
    assert result["n_cells"] == len(result["sources"]) * len(result["months"])
    assert set(result["per_source"]) == set(result["sources"])
