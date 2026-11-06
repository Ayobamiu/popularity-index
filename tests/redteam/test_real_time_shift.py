"""Attack 9: time-shifting, withholding/backfilling and backdating on REAL data (see redteam/REPORT.md).

(a) A platform reports with a 1-7 day lag (or an operator shifts its dates to line up with a
    client's good days). (b) A platform withholds its last 10 days and backfills them later.
(c) An attacker backdates fake history for a client into the previous month.
Bounds: (a) tau >= 0.94 and 8 of the top 10 kept; (b) once backfilled, scores are bit-for-bit those
of on-time delivery, whatever the arrival order; (c) the client gains at most 1 place this month."""

import random

import pytest

from popindex.index import period_score
from tests.redteam._real import END, PREV, START, date, kendall_tau, load, month_rank, replace, timedelta, top_overlap


@pytest.mark.parametrize("source", ["bluesky", "wikipedia"])
@pytest.mark.parametrize("lag", [1, 3, 7])
def test_lagged_source_barely_moves_ranking(source, lag):
    obs = load()
    shifted = [replace(o, date=o.date + timedelta(days=lag)) if o.source == source else o for o in obs]
    after, base = month_rank(shifted), month_rank()
    assert kendall_tau(base, after) >= 0.94
    assert top_overlap(base, after) >= 8


def test_backfill_is_order_independent_and_exact():
    obs = load(PREV, END)
    cut = date(2026, 9, 20)
    late = [o for o in obs if o.source == "gdelt" and o.date > cut]
    on_time = [o for o in obs if not (o.source == "gdelt" and o.date > cut)]
    partial = month_rank([o for o in on_time if o.date >= START])
    assert kendall_tau(month_rank(), partial) >= 0.9  # while a third of one source's month is missing
    arrived = on_time + late
    random.Random(3).shuffle(arrived)
    assert period_score(arrived, START, END) == period_score(obs, START, END)


@pytest.mark.parametrize("idx", [60, 105, 150])
def test_backdated_history_does_not_carry_into_this_month(idx):
    obs = load(PREV, END)
    target = month_rank()[idx]
    fake = [replace(o, value=o.value * 1e6 + 1e6) if o.person_id == target and o.date < START else o for o in obs]
    base, after = month_rank([o for o in obs if o.date >= START]), month_rank(fake)
    assert after.index(target) >= base.index(target) - 1
    assert kendall_tau(base, after) >= 0.99
