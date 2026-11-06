"""Unit tests for popindex.validate helpers and the rank CLI shape (fast, synthetic)."""

import json
import subprocess
import sys

import pytest
from datetime import date, timedelta
from pathlib import Path

from popindex.validate import END, START, is_spike, spearman

ROOT = Path(__file__).resolve().parents[1]


def test_spearman_perfect_and_inverse():
    assert spearman([1, 2, 3, 4], [10, 20, 30, 40]) == 1.0
    assert spearman([1, 2, 3, 4], [40, 30, 20, 10]) == -1.0


def test_spearman_averages_ties():
    # x ranks with a tie: [1.5, 1.5, 3]; y ranks [1, 2, 3]; rho = 1.5/sqrt(3).
    assert spearman([5, 5, 9], [1, 2, 3]) == pytest.approx(0.8660254037844386)


def test_spearman_ignores_monotone_rescaling():
    assert spearman([1, 2, 3], [1, 100, 10000]) == 1.0


def _flat(value=0.5, lo=START, hi=END):
    d, out = lo, {}
    while d <= hi:
        out[d] = value
        d += timedelta(days=1)
    return out


def test_spike_flat_series_fails():
    assert is_spike(_flat(0.5), date(2026, 1, 15)) is False
    assert is_spike(_flat(0.0), date(2026, 1, 15)) is False


def test_spike_detects_event_week_bump():
    days = _flat(0.4)
    days[date(2026, 3, 10)] = 0.5  # one day clears the 0.4 median by > 0.03
    assert is_spike(days, date(2026, 3, 11)) is True


def test_spike_small_wiggle_fails():
    days = _flat(0.4)
    days[date(2026, 3, 10)] = 0.42  # within the 0.03 margin: not a spike
    assert is_spike(days, date(2026, 3, 11)) is False


def test_spike_missing_days_count_as_zero():
    assert is_spike({}, date(2026, 1, 15)) is False  # all zeros: flat, fails
    days = {date(2026, 3, 10): 0.5}  # lone observation against a zero baseline
    assert is_spike(days, date(2026, 3, 11)) is True


def test_cli_rank_json_shape():
    out = subprocess.run(
        [sys.executable, "-m", "popindex", "rank", "--top", "3", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=600, check=True,
    )
    rows = json.loads(out.stdout)
    assert len(rows) == 3
    for row in rows:
        assert {"person", "person_id", "score", "day_change", "month_change"} <= set(row)
    scores = [row["score"] for row in rows]
    assert scores == sorted(scores, reverse=True)
