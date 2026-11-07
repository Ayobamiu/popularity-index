"""Tests for the W7 rank-stability check (popindex/check_stability.py, metric M5)."""

import json
from datetime import date, timedelta

from popindex import check_stability
from popindex.check_stability import (
    EVENT_RADIUS_DAYS,
    JITTER_THRESHOLD,
    JUMP_RATE_THRESHOLD,
    JUMP_SIZE,
    daily_ranks,
    stability,
)

START = date(2025, 3, 1)
DAYS = [START + timedelta(days=k) for k in range(30)]
END = DAYS[-1]
PEOPLE = [f"P{i:03d}" for i in range(50)]


def _static() -> dict:
    return {p: {d: 1.0 - i / 100 for d in DAYS} for i, p in enumerate(PEOPLE)}


def test_thresholds_match_preregistration():
    assert (JITTER_THRESHOLD, JUMP_SIZE, EVENT_RADIUS_DAYS, JUMP_RATE_THRESHOLD) == (5, 20, 7, 0.02)


def test_ranks_missing_is_zero_and_ties_by_person_id():
    daily = {"B": {START: 0.5}, "A": {}, "C": {START: 0.5}}
    r = daily_ranks(daily, ["A", "B", "C", "D"], [START])[START]
    assert r == {"B": 1, "C": 2, "A": 3, "D": 4}


def test_static_ranking_passes():
    r = stability(_static(), PEOPLE, [], START, END)
    assert r["jitter_median"] == 0 and r["jump_rate"] == 0 and r["passed"]
    assert r["n_person_days"] == len(PEOPLE) * (len(DAYS) - 1)


def test_jump_is_explained_only_near_an_event():
    daily = _static()
    spike_day = DAYS[15]
    daily["P049"][spike_day] = 2.0  # rank 50 -> 1 -> 50: two jumps of 49
    bare = stability(daily, PEOPLE, [], START, END)
    assert bare["n_jumps"] == 2 and bare["n_unexplained_jumps"] == 2
    near = stability(daily, PEOPLE, [("P049", spike_day - timedelta(days=EVENT_RADIUS_DAYS))], START, END)
    assert near["n_unexplained_jumps"] == 1  # day after the spike is 8 days from the event
    far = stability(daily, PEOPLE, [("P049", spike_day - timedelta(days=EVENT_RADIUS_DAYS + 2))], START, END)
    assert far["n_unexplained_jumps"] == 2
    other = stability(daily, PEOPLE, [("P000", spike_day)], START, END)
    assert other["n_unexplained_jumps"] == 2  # someone else's event explains nothing


def test_shuffled_daily_order_fails_jitter():
    import random

    rng = random.Random(0)
    daily = {p: {} for p in PEOPLE}
    for d in DAYS:
        vals = [rng.random() for _ in PEOPLE]
        for p, v in zip(PEOPLE, vals):
            daily[p][d] = v
    r = stability(daily, PEOPLE, [], START, END)
    assert r["jitter_median"] > JITTER_THRESHOLD and not r["s1_passed"] and not r["passed"]
    assert r["jump_rate"] > JUMP_RATE_THRESHOLD and not r["s2_passed"]


def test_run_on_committed_data_writes_report(tmp_path):
    result = check_stability.run_on_committed_data()
    assert result["n_people"] == 210 and result["n_days"] == 669
    assert result["n_person_days"] == 210 * 668
    assert result["jitter_median"] is not None and 0.0 <= result["jump_rate"] <= 1.0
    md_path, json_path = check_stability.write_report(result, tmp_path)
    assert "S1" in md_path.read_text() and json.loads(json_path.read_text())["events_rows"] >= 41
