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


def _mc_rank():
    """Baseline option-B month_change ranking on D (most rising first)."""
    return rank({p: v[0] for p, v in _base().items()})


def _mid_table():
    """Target rule for the pump-D + withhold top-20 floor (decisions/month-end-floor.md): the
    median person by baseline option-B month_change. Before GDELT policy P, index 130 of the
    September period-score ranking sat at month_change #181; after P a near-tie swapped it to
    #42, so "index 130" no longer meant mid-table. Used only where the bottom-half sweep still
    supports rank >= 20 (pump-D + withhold); the three-day test also asserts its floors on this
    person, next to the design-bound rule _beyond_three_day_reach()."""
    r = _mc_rank()
    return r[len(r) // 2]


def _bottom_half():
    r = _mc_rank()
    return r[len(r) // 2 :]


PUMP_D_HOLD_B = ((D,), SOURCES, (B,), SOURCES)


def test_pump_d_and_withhold_baseline_all_platforms():
    # The original floor on the rule-chosen mid-table target: unchanged bounds, rank >= 20, A3.
    c = _case_p(_mid_table(), *PUMP_D_HOLD_B)
    target, _, att, period_gain = c
    assert _gain(c, 0) <= 2 / 30  # measured option-B max +0.036
    assert _rank_of(att, target, 0) >= 20  # no top-20 entry from mid-table
    _a3_floor(c, target, att)
    assert period_gain <= 1 / 30
    # The index-130 person (September period rank) keeps every gain bound and the A3 floor.
    c = _case(130, *PUMP_D_HOLD_B)
    target, _, att, period_gain = c
    assert _gain(c, 0) <= 2 / 30
    _a3_floor(c, target, att)
    assert period_gain <= 1 / 30


def test_pump_d_and_withhold_baseline_bottom_half_sweep():
    """Every person in the bottom half by month_change is attacked in turn: none enters the top 20."""
    for who in _bottom_half():
        c = _case_p(who, *PUMP_D_HOLD_B)
        _, _, att, period_gain = c
        assert _gain(c, 0) <= 2 / 30, who
        assert _rank_of(att, who, 0) >= 20, who
        _a3_floor(c, who, att)
        assert period_gain <= 1 / 30, who


def _three_day_bounds(c):
    """Gain bounds of the three-day pump (unchanged; decisions/w4-redteam-repins.md)."""
    target, _, att, period_gain = c
    # Design bound of the defence: one pumped day <= 1/30 of the month, three days <= 3/30.
    assert _gain(c, 0) <= 3 / 30
    assert period_gain <= 3 / 30
    # W4 measurement pin (regression): measured +0.0608 for both on the index-130 person.
    assert _gain(c, 0) <= 0.061  # W4 measured +0.0608 (v1 measured +0.059 on its own target)
    assert _gain(c, 0) < 0.15  # A3 gain bar
    assert period_gain <= 0.061  # W4 measured +0.0608 <= 3/30
    # Mechanism bound (tighter than 3/30, not a measured number): a day's score is at most 1, so
    # pumping day d buys at most (1 - baseline score on d) / 30, and nothing on any other day.
    base_daily = _base_daily()[target]
    headroom = sum(1.0 - base_daily.get(d, 0.0) for d in _last(3)) / MONTH_DAYS
    assert period_gain <= headroom + 1e-9
    assert _gain(c, 0) <= headroom + 1e-9


def _beyond_three_day_reach():
    """Population rule for the three-day top-20 floor (decisions/month-end-floor.md, delegated):
    everyone whose baseline option-B month_change is more than the defence's design bound (3/30,
    asserted in _three_day_bounds) below the #20 person's. Option B caps a three-day pump at
    3/30, so none of them can pass #20 whatever the data; the measured best of the band is #46."""
    r = _mc_rank()
    mc = {p: v[0] for p, v in _base().items()}
    cut = mc[r[19]] - 3 / MONTH_DAYS
    return [p for p in r[20:] if mc[p] < cut]


def test_all_platform_last_three_days_period_bound():
    """Re-pinned for W4 (decisions/w4-redteam-repins.md). Top-20 and A3 floors restored
    (rt-restore-month-end, decisions/month-end-floor.md) on targets chosen by stated rules on the
    metric under attack, never by a fixed period-score index:
    (1) the median person by baseline option-B month_change (_mid_table(); measured #22), and
    (2) the hardest person of the design-bound band: the highest-ranked person whose baseline
        month_change is more than 3/30 below #20 (_beyond_three_day_reach()[0]; measured #87).
    Both carry rank >= 20 and the A3 floor plus every _three_day_bounds. The index-130 person
    (September period-score rank, month_change #42 after P) keeps every _three_day_bounds."""
    band = _beyond_three_day_reach()
    assert band, "no one lies beyond the 3/30 design bound below #20"
    for who in (_mid_table(), band[0]):
        c = _case_p(who, _last(3), SOURCES)
        _, _, att, _ = c
        _three_day_bounds(c)
        assert _rank_of(att, who, 0) >= 20, who  # no top-20 entry
        _a3_floor(c, who, att)  # A3: gain < 0.15 and not top 10
    _three_day_bounds(_case(130, _last(3), SOURCES))


def test_all_platform_last_three_days_index130_rank_regression():
    """Measured regression pin (not a floor) on the index-130 person after GDELT P: baseline
    month_change #42, three-day all-platform pump measured rank0 #8. Kept so the attack on this
    person cannot quietly get stronger; the floors live in the test above and the sweep below."""
    c = _case(130, _last(3), SOURCES)
    target, _, att, _ = c
    assert _rank_of(att, target, 0) >= 8  # measured #8 after P; never exact equality


def test_all_platform_last_three_days_bottom_half_sweep():
    """Every person in the bottom half by month_change is attacked in turn: none reaches the top 10
    (the A3 bar), and every one beyond the 3/30 design bound below #20 stays out of the top 20.
    Disclosed: 11 of 105 bottom-half people inside that bound reach #11-#19 under option B
    (redteam/REPORT.md R2-3; decisions/month-end-floor.md)."""
    beyond = set(_beyond_three_day_reach())
    for who in _bottom_half():
        c = _case_p(who, _last(3), SOURCES)
        _, _, att, period_gain = c
        assert _gain(c, 0) <= 3 / 30 and period_gain <= 3 / 30, who
        _a3_floor(c, who, att)
        if who in beyond:
            assert _rank_of(att, who, 0) >= 20, who


@lru_cache(maxsize=1)
def _base_daily():
    return daily_scores(list(_obs()))
