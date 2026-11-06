"""Frozen contract (tag contract-v1). Criterion 3: nobody can game it."""

from dataclasses import replace
from datetime import date

from popindex.index import daily_scores, period_score, rank

from .conftest import END, START, kendall_tau


def test_unit_change_cannot_reorder_anyone(obs):
    """A platform reporting in different units (views vs thousands of views) is the same reality."""
    base = rank(period_score(obs, START, END))
    scaled = [replace(o, value=o.value * 1000) if o.source == "beta" else o for o in obs]
    assert rank(period_score(scaled, START, END)) == base


def _median_person(obs):
    order = rank(period_score(obs, START, END))
    return order[len(order) // 2]


def _inflate(obs, person, source, k):
    return [replace(o, value=o.value * k) if (o.person_id == person and o.source == source) else o for o in obs]


def test_single_platform_pump_saturates(obs):
    """Buying 1000x fake attention on one platform must already be the max effect; 1,000,000x buys nothing more."""
    target = _median_person(obs)
    s3 = period_score(_inflate(obs, target, "alpha", 1e3), START, END)[target]
    s6 = period_score(_inflate(obs, target, "alpha", 1e6), START, END)[target]
    assert s6 <= s3 * 1.01 + 1e-9


def test_single_platform_pump_cannot_reach_the_top(obs):
    """A median person who dominates one platform via bots still isn't #1 overall."""
    target = _median_person(obs)
    pumped = rank(period_score(_inflate(obs, target, "alpha", 1e6), START, END))
    assert pumped.index(target) >= 3


def test_splitting_a_platform_does_not_change_ranks(obs):
    """Counting one platform as five sub-platforms (another measurement route) must not reshuffle the list."""
    base = rank(period_score(obs, START, END))
    split = []
    for o in obs:
        if o.source == "gamma":
            split += [replace(o, source=f"gamma_{i}", value=o.value / 5) for i in range(5)]
        else:
            split.append(o)
    assert kendall_tau(base, rank(period_score(split, START, END))) >= 0.95


def test_monthly_from_daily_matches_monthly_direct(obs):
    """Two routes to a monthly score (aggregate daily scores vs score the month) must agree."""
    jan_start, jan_end = date(2026, 1, 1), date(2026, 1, 31)
    direct = rank(period_score(obs, jan_start, jan_end))
    daily = daily_scores(obs)
    via_daily = {p: sum(v for d, v in days.items() if jan_start <= d <= jan_end) for p, days in daily.items()}
    assert kendall_tau(direct, rank(via_daily)) >= 0.95


def test_absent_from_a_platform_still_scored(obs):
    top = rank(period_score(obs, START, END))[0]
    missing = [o for o in obs if not (o.person_id == top and o.source == "delta")]
    scores = period_score(missing, START, END)
    assert top in scores and scores[top] == scores[top]  # present and not NaN
