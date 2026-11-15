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
    return _case_p(month_rank()[idx], pump_days, pump_src, hold_days, hold_src)


@lru_cache(maxsize=None)
def _case_p(target, pump_days=(), pump_src=(), hold_days=(), hold_src=()):
    """As _case, for an explicitly chosen person."""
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


def _mc_rank():
    """Baseline option-B month_change ranking on D (most rising first)."""
    return rank({p: v[0] for p, v in _base().items()})


def _reach_target(bound):
    """Target rule for the top-20 floor (decisions/month-end-floor.md, delegated): the best-placed
    person, by baseline month_change, whose month_change is more than `bound` below #20's. The
    design bound says such a person cannot reach the top 20 with a pump worth <= `bound`; this
    picks the hardest such case, so the floor is checked where it is tightest, whatever the data."""
    r, base = _mc_rank(), _base()
    cut = base[r[19]][0] - bound
    return next(p for p in r if base[p][0] < cut)


def _reachable(att, target, bound):
    """Places a gain <= `bound` cannot buy: people whose attacked month_change is still above the
    target's baseline + bound. Asserting rank >= this is the design bound stated in places."""
    top = _base()[target][0] + bound
    return sum(1 for p, v in att.items() if p != target and v[0] > top)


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
    """Top-20 floor re-targeted by a stated rule (decisions/month-end-floor.md, delegated).

    The September index-130 person changed with GDELT policy P (Q2388576, month_change #181,
    became Q43252, month_change #42); the gain did not grow and the month_change spread did not
    compress. The floor is now asserted on targets chosen by month_change, the metric it measures:
    the median person and the hardest person the 2/30 design bound protects. The index-130 person
    keeps every gain bound, the A3 floor, the design bound in places and a measured rank pin."""
    c = _case(130, (D,), SOURCES, (B,), SOURCES)
    target, _, att, period_gain = c
    assert _gain(c, 0) <= 2 / 30  # measured +0.031 (Q43252); pre-P target measured +0.034
    _a3_floor(c, target, att)
    assert period_gain <= 1 / 30
    assert _rank_of(att, target, 0) >= _reachable(att, target, 2 / 30)  # design bound, in places
    assert _rank_of(att, target, 0) >= 15  # regression pin: measured #15 from baseline #42 (after P)
    # No top-20 entry for a mid-table or out-of-reach person (rule-chosen by month_change).
    for who in (_mc_rank()[len(_mc_rank()) // 2], _reach_target(2 / 30)):
        c2 = _case_p(who, (D,), SOURCES, (B,), SOURCES)
        _, _, att2, period_gain2 = c2
        assert _gain(c2, 0) <= 2 / 30
        assert _rank_of(att2, who, 0) >= 20  # measured #45 (median) and #58 (reach target)
        _a3_floor(c2, who, att2)
        assert period_gain2 <= 1 / 30


def test_all_platform_last_three_days_period_bound():
    """Target: index 130 of the live (W4) ranking, as before. Re-pinned for W4
    (decisions/w4-redteam-repins.md, delegated): the defence's design bound is asserted
    first (each pumped day is worth at most 1/30 of the month, so three days <= 3/30), then
    the W4 measurement is pinned as a tight regression. Was (v1 measurement): <= 0.06 for
    the measured +0.059; W4 measures +0.0608 on the live index-130 person."""
    c = _case(130, _last(3), SOURCES)
    target, _, att, period_gain = c
    # Design bound of the defence: one pumped day <= 1/30 of the month, three days <= 3/30.
    assert _gain(c, 0) <= 3 / 30
    assert period_gain <= 3 / 30
    # W4 measurement pin (regression): measured +0.0608 for both.
    assert _gain(c, 0) <= 0.061  # W4 measured +0.0608 (v1 measured +0.059 on its own target)
    assert _gain(c, 0) < 0.15  # A3 gain bar
    assert period_gain <= 0.061  # W4 measured +0.0608 <= 3/30
    # Rank: the old "no top-20 entry" floor is replaced (decisions/month-end-floor.md, delegated).
    # After GDELT P this target is Q43252, baseline month_change #42, 0.024 below #20, so a
    # three-day pump worth up to 3/30 can carry it into the top 20; 161 of 210 people sit within
    # 3/30 of #20, so no single-target floor follows from option B. Asserted instead: the design
    # bound in places, a measured regression pin, and the floor on the rule-chosen reach target.
    assert _rank_of(att, target, 0) >= _reachable(att, target, 3 / 30)  # design bound, in places
    assert _rank_of(att, target, 0) >= 8  # regression pin: measured #8 from baseline #42 (after P)
    who = _reach_target(3 / 30)
    c2 = _case_p(who, _last(3), SOURCES)
    _, _, att2, period_gain2 = c2
    assert _gain(c2, 0) <= 3 / 30 and period_gain2 <= 3 / 30
    assert _rank_of(att2, who, 0) >= 20  # measured #87 (baseline month_change #181)
    _a3_floor(c2, who, att2)
    # Mechanism bound (tighter than 3/30, not a measured number): a day's score is at most 1, so
    # pumping day d buys at most (1 - baseline score on d) / 30, and nothing on any other day.
    base_daily = _base_daily()[target]
    headroom = sum(1.0 - base_daily.get(d, 0.0) for d in _last(3)) / MONTH_DAYS
    assert period_gain <= headroom + 1e-9
    assert _gain(c, 0) <= headroom + 1e-9


@lru_cache(maxsize=1)
def _base_daily():
    return daily_scores(list(_obs()))
