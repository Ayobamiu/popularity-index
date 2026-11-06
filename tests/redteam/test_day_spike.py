"""Attack (b) ONE-DAY BOT SPIKE: 1e6x fake attention for one person, one platform, one day.

Bound and why: on that day the platform's vote is one of m=4 roughly equal votes and can lift the
daily score by at most its weight share times (1 - q), so the median person must stay out of that
day's top 10; and a single day is 1/59 of the period, so the period score may rise by at most
1/(2*59) (weight share < 1/2) and the period rank by at most 1 place. A spike on ALL platforms on one
day is indistinguishable from real news (daily #1 is legitimate) but still worth at most 1/59 of the period.
"""

from popindex.index import daily_scores, period_score, rank

from ._world import DAYS, END, START, base, replace


def _spike(obs, person, sources):
    return [replace(o, value=o.value * 1e6) if (o.person_id == person and o.source in sources and o.date == START) else o for o in obs]


def test_one_platform_one_day_spike_is_bounded():
    obs, order = base()
    target = order[25]
    spiked = _spike(obs, target, {"alpha"})
    day = {p: v[START] for p, v in daily_scores(spiked).items()}
    assert rank(day).index(target) >= 10
    before, after = period_score(obs, START, END), period_score(spiked, START, END)
    assert after[target] - before[target] <= 1 / (2 * DAYS)
    assert rank(after).index(target) >= order.index(target) - 1


def test_all_platform_one_day_spike_moves_period_by_at_most_one_day():
    obs, order = base()
    target = order[25]
    spiked = _spike(obs, target, {"alpha", "beta", "gamma", "delta"})
    before, after = period_score(obs, START, END), period_score(spiked, START, END)
    assert after[target] - before[target] <= 1 / DAYS
    assert rank(after).index(target) >= order.index(target) - 2
