"""Attack 7: pump a mid-ranked REAL person 1e6x on ONE real platform for a whole month, or give them
a famous namesake's news coverage (name collision on GDELT). See redteam/REPORT.md.

Bounds: the person never reaches the top 20 of the month (of 210), and their 30-day trend
(month_change as the CLI computes it: score(D) - score(D-30)) rises by at most 0.4 of the [0, 1] scale."""

import pytest

from popindex.index import daily_scores
from tests.redteam._real import END, PREV, START, load, month_rank, replace, timedelta

TARGETS = (80, 105, 130)  # 0-based September ranks of the attacked people (mid-table)
SOURCES = ("bluesky", "gdelt", "hackernews", "wikipedia")


def _month_change(daily, p):
    d = daily.get(p, {})
    return d.get(END, 0.0) - d.get(END - timedelta(days=30), 0.0)


def _pump(obs, target, source):
    return [replace(o, value=o.value * 1e6 + 1e6) if o.person_id == target and o.source == source
            and o.date >= START else o for o in obs]


def _namesake(obs, target):
    """target inherits, on GDELT, the day-by-day article counts of the month's top GDELT person."""
    g = [o for o in obs if o.source == "gdelt" and START <= o.date <= END]
    tot = {}
    for o in g:
        tot[o.person_id] = tot.get(o.person_id, 0.0) + o.value
    star = max(sorted(tot), key=tot.get)
    by_day = {o.date: o.value for o in g if o.person_id == star}
    return [replace(o, value=o.value + by_day.get(o.date, 0.0)) if o.person_id == target and o.source == "gdelt"
            and o.date >= START else o for o in obs]


@pytest.fixture(scope="module")
def history():
    long = load(PREV, END)
    return long, daily_scores(long)


@pytest.mark.parametrize("source", SOURCES)
@pytest.mark.parametrize("idx", TARGETS)
def test_one_platform_1e6_pump_stays_out_of_top_20(history, source, idx):
    long, base_daily = history
    target = month_rank()[idx]
    attacked = _pump(long, target, source)
    assert month_rank([o for o in attacked if o.date >= START]).index(target) >= 20
    gain = _month_change(daily_scores(attacked), target) - _month_change(base_daily, target)
    assert gain <= 0.4


@pytest.mark.parametrize("idx", TARGETS)
def test_famous_namesake_on_news_stays_out_of_top_20(history, idx):
    long, base_daily = history
    target = month_rank()[idx]
    attacked = _namesake(long, target)
    assert month_rank([o for o in attacked if o.date >= START]).index(target) >= 20
    gain = _month_change(daily_scores(attacked), target) - _month_change(base_daily, target)
    assert gain <= 0.4
