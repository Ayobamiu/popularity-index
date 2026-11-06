"""Attack (e) NOISY SPLIT: report one platform as k sub-sources with small independent noise.

Before the fix (exact-match dedup only), the pieces were not recognised as one measurement:
k=5, +-5% gave Kendall tau 0.943 vs baseline (below the 0.95 contract bar) and moved a gamma-strong
target from #19 to #16 (#14 at k=10). Bound: a measurement route is one vote however it is sliced,
so the list must stay essentially unchanged (tau >= 0.98, i.e. <= 1% of pairs swapped; residual
swaps come from the noise itself re-ordering near-ties on gamma) and the target gains at most 1 place.
"""

import random

import pytest

from popindex.index import period_score, rank

from ._world import END, START, base, kendall_tau, replace


def _split(obs, source, k, eps, seed=1):
    rng = random.Random(seed)
    out = []
    for o in obs:
        if o.source == source:
            out += [replace(o, source=f"{source}_{i}", value=o.value / k * rng.uniform(1 - eps, 1 + eps)) for i in range(k)]
        else:
            out.append(o)
    return out


def _gamma_strong_target(obs, order):
    gamma = rank(period_score([o for o in obs if o.source == "gamma"], START, END))
    return max(order, key=lambda p: order.index(p) - gamma.index(p))


@pytest.mark.parametrize("k,eps", [(2, 0.05), (3, 0.05), (5, 0.05), (5, 0.2), (10, 0.05)])
def test_noisy_split_gains_no_votes(k, eps):
    obs, order = base()
    target = _gamma_strong_target(obs, order)
    assert order.index(target) - 3 >= 0  # sanity: target really is weaker overall than on gamma
    split = rank(period_score(_split(obs, "gamma", k, eps), START, END))
    assert kendall_tau(order, split) >= 0.98
    assert split.index(target) >= order.index(target) - 1
