"""Attack (c) COORDINATED MODERATE PUMP: multiply one person's attention by k on EVERY platform.

There is no saturation threshold to hide under (scores are ranks, the only cap is being #1), so the
attack buys exactly what k x real attention would. The meaningful bound is dominance: a k x pump can
never lift you above anyone who has more than k x your attention on every platform on every day.
Before and after the fix the median person goes #25 -> #18 / #14 / #11 for k = 1.5 / 2 / 3, never
passing a dominating person; the test pins that property and that k=3 cannot reach the top 10.
"""

from collections import defaultdict

import pytest

from popindex.index import period_score, rank

from ._world import END, START, base, replace


@pytest.mark.parametrize("k", [1.5, 2.0, 3.0])
def test_pump_cannot_pass_anyone_it_does_not_outbuy(k):
    obs, order = base()
    target = order[25]
    pumped = [replace(o, value=o.value * k) if o.person_id == target else o for o in obs]
    after = rank(period_score(pumped, START, END))
    cell = defaultdict(dict)
    for o in pumped:
        cell[(o.source, o.date)][o.person_id] = o.value
    dominators = [p for p in order if p != target and all(c[p] > c[target] for c in cell.values())]
    assert dominators, "test needs people the pump cannot out-buy"
    assert all(after.index(p) < after.index(target) for p in dominators)
    assert after.index(target) >= 10
