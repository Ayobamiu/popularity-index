"""Attack 10: route arbitrage on REAL data (see redteam/REPORT.md).

If "score the month" and "add up the month's days" (what the CLI trends use) could disagree, or a
month were not the day-weighted mean of its halves, one could pick whichever route ranks a client
higher, or have the scores depend on the query window. Bound: all routes agree to 1e-12."""

from popindex.index import daily_scores, period_score, rank
from tests.redteam._real import END, PREV, START, date, load


def test_month_equals_mean_of_its_days_on_real_data():
    obs = load(PREV, END)
    daily = daily_scores(obs)
    direct = period_score(obs, START, END)
    n = (END - START).days + 1
    via_daily = {p: sum(v for d, v in days.items() if START <= d <= END) / n for p, days in daily.items()}
    via_daily = {p: v for p, v in via_daily.items() if p in direct}
    assert direct.keys() == via_daily.keys()
    assert max(abs(direct[p] - via_daily[p]) for p in direct) < 1e-12
    assert rank(direct) == rank(via_daily)


def test_month_is_day_weighted_mean_of_its_halves():
    obs = load(PREV, END)
    mid = date(2026, 9, 15)
    whole = period_score(obs, START, END)
    a, b = period_score(obs, START, mid), period_score(obs, mid.replace(day=16), END)
    for p in whole:
        assert abs(30 * whole[p] - (15 * a.get(p, 0.0) + 15 * b.get(p, 0.0))) < 1e-9


def test_extra_history_or_future_data_does_not_change_a_day():
    """A day's score is the same whether queried from a long or a short window."""
    long, short = load(PREV, END), [o for o in load(PREV, END) if o.date >= date(2026, 8, 20)]
    d = date(2026, 9, 18)
    dl, ds = daily_scores(long), daily_scores([o for o in short if o.date <= d])
    for p, days in dl.items():
        if d in days:
            assert abs(days[d] - ds[p][d]) < 1e-12
