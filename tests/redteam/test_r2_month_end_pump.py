"""Red team R2 / A3: last-day-of-month pump on month_change. See redteam/round2/rt-month-end.md.

Changed (b-rt-fix-timing-v2): month_change is now option B
(period_score(D−29…D) − period_score(D−59…D−30); decisions/redteam-fixes.md), not the
two-point score(D) − score(D−30). These tests previously asserted that the two-point
attack still worked (metric 0) while recording option-B defence bounds as metric 2.
They now assert the defence on the live month_change field: the measured option-B
caps and ranks that used to sit on metric 2 are the primary assertions; A3's
gain < 0.15 and not-top-10 are only a floor on top of those tighter bounds. The
legacy two-point difference is still computed as metric 2 for comparison, not as
the pass/fail bar.
"""

from datetime import date
from functools import lru_cache

import pytest

import popindex.__main__ as cli
from popindex.index import MONTH_DAYS, daily_scores, month_change_windows, month_changes, period_score, rank
from tests.redteam._real import END, START, load, month_rank, replace, timedelta

TARGETS = (80, 105, 130)  # 0-based September ranks of the attacked people (mid-table)
SOURCES = ("bluesky", "gdelt", "hackernews", "wikipedia")
D = END
B = END - timedelta(days=MONTH_DAYS)  # Aug 31: the old two-point baseline day
FIRST = date(2026, 7, 1)  # enough history for option B's previous 30-day window and its memory


def _attack(obs, target, pump_days=(), pump_src=(), hold_days=(), hold_src=()):
    out = []
    for o in obs:
        if o.person_id == target:
            if o.date in hold_days and o.source in hold_src:
                continue  # withheld: the platform does not report the person that day
            if o.date in pump_days and o.source in pump_src:
                o = replace(o, value=o.value * 1e6 + 1e6)
        out.append(o)
    return out


def _metrics(obs):
    """person -> (option-B month_change, daily score on D, legacy point score(D)-score(D-30))."""
    daily = daily_scores(obs)
    changes = month_changes(obs, D)
    people = set(daily) | set(changes)
    return {
        p: (
            changes.get(p, 0.0),
            daily.get(p, {}).get(D, 0.0),
            daily.get(p, {}).get(D, 0.0) - daily.get(p, {}).get(B, 0.0),
        )
        for p in people
    }


@lru_cache(maxsize=1)
def _obs():
    return tuple(load(FIRST, END))


@lru_cache(maxsize=None)
def _case(idx, pump_days=(), pump_src=(), hold_days=(), hold_src=()):
    """(target, base metrics, attacked metrics, September period-score gain of the target)."""
    target = month_rank()[idx]
    obs = list(_obs())
    att = _attack(obs, target, set(pump_days), set(pump_src), set(hold_days), set(hold_src))
    sep = [o for o in obs if o.date >= START - timedelta(days=29)]
    sep_att = [o for o in att if o.date >= START - timedelta(days=29)]
    p0, p1 = period_score(sep, START, END), period_score(sep_att, START, END)
    return target, _base(), _metrics(att), p1[target] - p0[target]


@lru_cache(maxsize=1)
def _base():
    return _metrics(list(_obs()))


def _gain(case, i):
    target, base, att, _ = case
    return att[target][i] - base[target][i]


def _rank_of(m, target, i):
    return rank({p: v[i] for p, v in m.items()}).index(target)


def _last(k):
    return tuple(D - timedelta(days=i) for i in range(k))


def _a3_floor(case, target, att):
    """A3 success bar as a floor only — tighter measured option-B caps are primary."""
    assert _gain(case, 0) < 0.15
    assert _rank_of(att, target, 0) >= 10


def test_month_change_formula_matches_cli():
    assert cli.MONTH_DAYS == MONTH_DAYS == 30
    assert B == date(2026, 8, 31) and D == date(2026, 9, 30)
    recent_start, recent_end, prev_start, prev_end = month_change_windows(D)
    assert (recent_start, recent_end) == (date(2026, 9, 1), D)
    assert (prev_start, prev_end) == (date(2026, 8, 2), B)


@pytest.mark.parametrize("source", SOURCES)
@pytest.mark.parametrize("idx", TARGETS)
def test_one_platform_day_d_pump(idx, source):
    c = _case(idx, (D,), (source,))
    target, _, att, period_gain = c
    # Primary: measured option-B defence (was metric 2 before the fix).
    assert _gain(c, 0) <= 0.011  # measured max +0.010
    assert _rank_of(att, target, 0) >= 20  # measured stays ≥ #161; no top-20 entry
    _a3_floor(c, target, att)
    assert _rank_of(att, target, 1) >= 20  # daily rank on D stays out of the top 20 (best: #27)
    assert period_gain <= 1 / 90  # one platform-day is < 1/3 of 1/30 of the month (max +0.0099)


@pytest.mark.parametrize("source", SOURCES)
def test_pumping_last_three_days_stays_inside_option_b_bound(source):
    """Was: three days bought the same two-point month_change as day D only.

    Under option B every pumped day enters the recent window, so three days can
    raise month_change more than one — but still only by ~3/30 of a day, inside
    the measured defence cap (and well under the A3 floor).
    """
    one, three = _case(130, (D,), (source,)), _case(130, _last(3), (source,))
    assert _gain(three, 0) <= 0.033  # ≤ 3 × measured one-platform-day option-B gain
    assert _gain(three, 0) < 0.15
    assert three[3] <= 3 / 90  # period score pays for every day
    assert _gain(one, 0) <= 0.011


@pytest.mark.parametrize("source", SOURCES)
@pytest.mark.parametrize("idx", TARGETS)
def test_one_platform_withholding_on_baseline_day(idx, source):
    c = _case(idx, (), (), (B,), (source,))
    target, base, att, period_gain = c
    assert _gain(c, 0) <= 0.008  # measured option-B max +0.007
    assert _rank_of(att, target, 0) >= 20
    _a3_floor(c, target, att)
    assert abs(period_gain) < 1e-12  # Aug 31 is outside September: the period score cannot see it
    assert abs(att[target][1] - base[target][1]) < 1e-12  # nor can the daily score of D


@pytest.mark.parametrize("idx", TARGETS)
def test_all_platform_day_d_pump(idx):
    c = _case(idx, (D,), SOURCES)
    target, _, att, period_gain = c
    assert _gain(c, 0) <= 1 / 30  # measured option-B max +0.021
    assert _rank_of(att, target, 0) >= 20
    _a3_floor(c, target, att)
    assert period_gain <= 1 / 30  # one day is worth at most 1/30 of the month (max +0.021)


@pytest.mark.parametrize("idx", TARGETS)
def test_all_platform_withholding_on_baseline_day(idx):
    c = _case(idx, (), (), (B,), SOURCES)
    target, _, att, _ = c
    assert _gain(c, 0) <= 1 / 30  # measured option-B max +0.018
    assert _rank_of(att, target, 0) >= 20
    _a3_floor(c, target, att)
    assert abs(c[3]) < 1e-12


def test_pump_d_and_withhold_baseline_all_platforms():
    c = _case(130, (D,), SOURCES, (B,), SOURCES)
    target, _, att, period_gain = c
    assert _gain(c, 0) <= 2 / 30  # measured option-B max +0.036; rank stayed #179
    assert _rank_of(att, target, 0) >= 20
    _a3_floor(c, target, att)
    assert period_gain <= 1 / 30


def test_all_platform_last_three_days_period_bound():
    c = _case(130, _last(3), SOURCES)
    target, _, att, period_gain = c
    assert _gain(c, 0) <= 0.06  # measured option-B max +0.059
    assert _rank_of(att, target, 0) >= 20
    _a3_floor(c, target, att)
    assert period_gain <= 0.06  # measured +0.059 ≤ 3/30: September rank #130 -> #108
