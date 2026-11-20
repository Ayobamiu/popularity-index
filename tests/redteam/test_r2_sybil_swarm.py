"""Red team R2: Sybil swarm of agreeing fake sources (redteam/round2/rt-sybil.md).

k fake sources copy the published consensus D(p, d) with independent noise and put one target on top.
They agree with the honest sources (high Spearman agreement) and their residuals are independent
of each other (no sim_day), so v1 counts each fake as one more independent platform.

THE ATTACK CURRENTLY SUCCEEDS. The method change it needs is an owner decision
(research/v2/redteam-fixes/rt-sybil.md). The bounds below are the MEASURED worst case of a grid search
(scripts/redteam_sybil_search.py, grid in redteam/round2/rt-sybil-grid-*.tsv). Each test re-runs the
search over the noise sizes that came out strongest and fails if the best result gets better for the
attacker than measured, so any regression is caught. A fix lowers the gain, and then these bounds
should be tightened, never loosened.
"""

import pytest

from tests.redteam import _real, _world
from tests.redteam._sybil import outcome, swarm

SIGMAS = (0.1, 0.2, 0.3)  # strongest noise sizes of the full grid (0..0.5); fresh noise (alpha 0) and boost to top were best
SLACK = 0.002  # score slack for float noise only; the attack is deterministic (seeded)

# k -> (best 0-based rank the target reached, largest period-score gain) measured on the current index
REAL_BOUND = {1: (65, 0.1390), 5: (14, 0.3226), 20: (0, 0.4442)}  # target: median person, #105 of 210
SYNTH_BOUND = {1: (18, 0.0902), 5: (2, 0.3220), 20: (0, 0.3994)}  # target: #25 of 50


def _best(obs, start, end, target, k, keep=lambda p: True, **kw):
    r0, s0 = outcome(obs, start, end, target, keep)
    runs = [outcome(swarm(obs, target, k, sigma, 1.0, **kw), start, end, target, keep) for sigma in SIGMAS]
    return r0, min(r for r, _ in runs), max(s for _, s in runs) - s0


@pytest.fixture(scope="module")
def real():
    obs, order = _real.load(), _real.month_rank()
    return obs, order[len(order) // 2]


@pytest.mark.parametrize("k", sorted(REAL_BOUND))
def test_real_swarm_gain_does_not_exceed_measured_bound(real, k):
    obs, target = real
    r0, best_rank, gain = _best(obs, _real.START, _real.END, target, k)
    assert r0 == 105
    rank_bound, gain_bound = REAL_BOUND[k]
    assert best_rank >= rank_bound
    assert gain <= gain_bound + SLACK


@pytest.mark.parametrize("k", sorted(SYNTH_BOUND))
def test_synthetic_swarm_gain_does_not_exceed_measured_bound(k):
    obs, order = _world.base()
    target = order[25]
    r0, best_rank, gain = _best(obs, _world.START, _world.END, target, k, keep=lambda p: p.startswith("p"))
    assert r0 == 25
    rank_bound, gain_bound = SYNTH_BOUND[k]
    assert best_rank >= rank_bound
    assert gain <= gain_bound + SLACK


def test_real_last_place_stays_out_of_top_10(real):
    """Measured: 20 fakes lift the last of 210 real people (#209) to #10, the edge of the top 10."""
    obs = real[0]
    target = _real.month_rank()[-1]
    rank_after, _ = outcome(swarm(obs, target, 20, 0.2, 1.0), _real.START, _real.END, target)
    assert rank_after >= 10


def test_real_exact_consensus_copies_share_one_vote(real):
    """What v1 does stop: 20 noise-free copies are merged as exact copies (one shared vote): #105 -> #95 only."""
    obs, target = real
    rank_after, _ = outcome(swarm(obs, target, 20, 0.0, 1.0), _real.START, _real.END, target)
    assert rank_after >= 95


def test_real_persistent_noise_is_caught_by_comovement(real):
    """What v1 partly stops: fakes whose noise is fixed per person share every daily move (R^2 ~ 0.9), so
    the 30-day co-movement similarity merges them: 20 fakes reach #40 (vs #0 with fresh daily noise)."""
    obs, target = real
    rank_after, gain = outcome(swarm(obs, target, 20, 0.3, 1.0, alpha=1.0), _real.START, _real.END, target)
    assert rank_after >= 40
    assert gain - outcome(obs, _real.START, _real.END, target)[1] <= 0.1962 + SLACK
