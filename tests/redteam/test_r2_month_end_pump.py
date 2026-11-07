"""Red team R2 / A3: last-day-of-month pump on month_change. See redteam/round2/rt-month-end.md.

The CLI trend is a two-point difference: month_change = score(D) - score(D-30), a missing day counting
as 0 (popindex/__main__.py::rank_rows). On committed real data (Aug-Sep 2026, D = Sep 30, D-30 = Aug 31,
210 people, 4 platforms) we pump a mid-table person 1e6x on day D only (one or all platforms, last 1-3
days), or withhold them on day D-30, and record the measured worst case. These are MEASURED bounds of
the current method, not a claim that it is safe: one platform-day already buys a month_change gain of
+0.30 (well over the A3 success threshold 0.15) and a top-10 month_change rank. Each assertion fails
if the attack gets stronger. The defense column (30-day window means, = period_score of the last 30
days minus the previous 30) is measured too, so a future fix can be checked against it.
"""

from datetime import date
from functools import lru_cache

import pytest

import popindex.__main__ as cli
from popindex.index import daily_scores, period_score, rank
from tests.redteam._real import END, START, load, month_rank, replace, timedelta

TARGETS = (80, 105, 130)  # 0-based September ranks of the attacked people (mid-table)
SOURCES = ("bluesky", "gdelt", "hackernews", "wikipedia")
D = END
B = END - timedelta(days=cli.MONTH_DAYS)  # Aug 31: the month_change baseline day
FIRST = date(2026, 7, 1)  # enough history for the defense's previous 30-day window and its 30-day memory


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


def _mean(days, a, b):
    n = (b - a).days + 1
    return sum(days.get(a + timedelta(days=i), 0.0) for i in range(n)) / n


def _metrics(obs):
    """person -> (month_change as the CLI computes it, daily score on D, 30-day-mean change)."""
    daily = daily_scores(obs)
    w = timedelta(days=cli.MONTH_DAYS - 1)
    return {p: (d.get(D, 0.0) - d.get(B, 0.0), d.get(D, 0.0), _mean(d, D - w, D) - _mean(d, B - w, B))
            for p, d in daily.items()}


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


def test_month_change_formula_matches_cli():
    assert cli.MONTH_DAYS == 30 and B == date(2026, 8, 31) and D == date(2026, 9, 30)


@pytest.mark.parametrize("source", SOURCES)
@pytest.mark.parametrize("idx", TARGETS)
def test_one_platform_day_d_pump(idx, source):
    c = _case(idx, (D,), (source,))
    target, _, att, period_gain = c
    assert _gain(c, 0) <= 0.30  # measured max +0.297 (#130, bluesky): month_change #175 -> #8
    assert _rank_of(att, target, 1) >= 20  # daily rank on D stays out of the top 20 (best: #27)
    assert period_gain <= 1 / 90  # one platform-day is < 1/3 of 1/30 of the month (max +0.0099)
    assert _gain(c, 2) <= 0.011  # defense: 30-day-mean change moves by <= 0.010
    assert _rank_of(att, target, 2) >= 20


@pytest.mark.parametrize("source", SOURCES)
def test_pumping_last_three_days_buys_no_more_month_change(source):
    one, three = _case(130, (D,), (source,)), _case(130, _last(3), (source,))
    assert abs(_gain(three, 0) - _gain(one, 0)) < 1e-9  # only day D enters month_change
    assert three[3] <= 3 / 90  # ... but the period score pays for every day


@pytest.mark.parametrize("source", SOURCES)
@pytest.mark.parametrize("idx", TARGETS)
def test_one_platform_withholding_on_baseline_day(idx, source):
    c = _case(idx, (), (), (B,), (source,))
    target, base, att, period_gain = c
    assert _gain(c, 0) <= 0.23  # measured max +0.221 (#80, gdelt): month_change #107 -> #7
    assert abs(period_gain) < 1e-12  # Aug 31 is outside September: the period score cannot see it
    assert abs(att[target][1] - base[target][1]) < 1e-12  # nor can the daily score of D
    assert _gain(c, 2) <= 0.008  # defense: 30-day-mean change moves by <= 0.007


@pytest.mark.parametrize("idx", TARGETS)
def test_all_platform_day_d_pump(idx):
    c = _case(idx, (D,), SOURCES)
    assert _gain(c, 0) <= 0.62  # measured max +0.619: month_change #0, daily #0 (looks like real news)
    assert c[3] <= 1 / 30  # one day is worth at most 1/30 of the month (max +0.021)
    assert _gain(c, 2) <= 1 / 30  # defense: max +0.021


@pytest.mark.parametrize("idx", TARGETS)
def test_all_platform_withholding_on_baseline_day(idx):
    c = _case(idx, (), (), (B,), SOURCES)
    assert _gain(c, 0) <= 0.54  # measured max +0.530: month_change #107 -> #0 with no pump at all
    assert abs(c[3]) < 1e-12
    assert _gain(c, 2) <= 1 / 30  # defense: max +0.018


def test_pump_d_and_withhold_baseline_all_platforms():
    c = _case(130, (D,), SOURCES, (B,), SOURCES)
    target, _, att, period_gain = c
    assert _gain(c, 0) <= 1.1  # measured +1.093: month_change -0.098 -> +0.995, near the scale's maximum
    assert att[target][0] <= 1.0
    assert period_gain <= 1 / 30
    assert _gain(c, 2) <= 2 / 30  # defense: two days of 30 (max +0.036); the 30-day-mean rank stays #179


def test_all_platform_last_three_days_period_bound():
    c = _case(130, _last(3), SOURCES)
    assert _gain(c, 0) <= 0.62
    assert c[3] <= 0.06  # measured +0.059 <= 3/30: September rank #130 -> #108
    assert _gain(c, 2) <= 0.06
