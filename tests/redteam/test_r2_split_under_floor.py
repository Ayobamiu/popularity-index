"""Red team R2 / A2: noisy split tuned under the 0.1 co-movement floor (redteam/round2/rt-split-floor.md).

One real platform reports itself as k pieces, each multiplying every value by exp(sigma * N(0, 1)) with
fresh, independent noise per piece, person and day. sigma is tuned so the pieces' pairwise daily-move
R^2 sits just under METHOD.md Step 3's 0.1 floor (sim_move = 0), and the fresh noise also decorrelates
their same-day residuals (sim_day ~ 0), so v1 counts each piece as one more independent platform.

THE ATTACK CURRENTLY SUCCEEDS (Wikipedia: 29.5% of the daily weight -> 72% at k = 5, 92% at k = 10).
The method change it needs is an owner decision (research/v2/redteam-fixes/rt-split-floor.md).
The bounds below are the MEASURED worst case of the grid search (scripts/redteam_split_floor_search.py,
redteam/round2/rt-split-floor-grid.tsv). Each test fails if the attack gets stronger than measured, so
any regression is caught; a fix lowers these numbers, and the bounds should then be tightened, never loosened.
"""

import pytest

from popindex.index import period_score, rank
from tests.redteam._real import END, START, kendall_tau
from tests.redteam._splitfloor import full_load, move_r2, platform_share, split_noisy

SLACK = 0.005  # weight-share slack for float noise only; the attack is seeded and deterministic

# (source, k, sigma) -> (max split weight share, min Kendall tau vs baseline, max rank gain of anyone)
# measured on the current index. Wikipedia baseline share 0.295; Bluesky 0.318; GDELT 0.263.
# Re-measured (not a weakened defence) after the owner-approved W3 data change, decisions/w3-names.md
# "Q3 yes": Wikipedia values now include C2-unique redirect views. Before it: wikipedia-5-0.25 was
# (0.722, 0.786, 69), wikipedia-10-0.25 (0.917, 0.704, 96), TARGET_BEST {5: 82, 10: 55}.
BOUND = {
    ("wikipedia", 5, 0.25): (0.725, 0.785, 70),   # pieces' move R^2 0.067: just under the floor
    ("wikipedia", 10, 0.25): (0.917, 0.703, 100),  # strongest Wikipedia cell of the grid
    ("wikipedia", 3, 0.5): (0.682, 0.812, 53),
    ("bluesky", 10, 0.75): (0.893, 0.755, 100),
    # Above the floor, where sim_move still bites: these cells catch a weakened floor or redundancy step.
    ("wikipedia", 10, 0.1): (0.323, 0.985, 6),    # move R^2 0.47, sim_move 0.35
    ("wikipedia", 10, 0.15): (0.416, 0.934, 28),  # move R^2 0.25, sim_move 0.12
}
# Platform-strong client of Wikipedia (rank on Wikipedia alone beats overall rank by the most).
TARGET, TARGET_BASE = "Q152316", 151
TARGET_BEST = {5: 81, 10: 51}  # best 0-based rank it reached at sigma 0.25


@pytest.fixture(scope="module")
def world():
    obs = full_load()
    return obs, rank(period_score(obs, START, END))


def _ranked(obs):
    return rank(period_score(obs, START, END))


def test_attack_is_tuned_under_the_floor(world):
    """The k = 5 attack really sits in the band the threat model specified: move R^2 in [0.05, 0.1)."""
    obs, _ = world
    sp = split_noisy(obs, "wikipedia", 5, 0.25)
    r2 = [v for (a, b), v in move_r2(sp).items() if a.startswith("wikipedia_") and b.startswith("wikipedia_")]
    assert len(r2) == 10
    assert all(0.05 <= v < 0.1 for v in r2), r2


@pytest.mark.parametrize("source,k,sigma", sorted(BOUND))
def test_split_gain_does_not_exceed_measured_bound(world, source, k, sigma):
    obs, base = world
    share_max, tau_min, gain_max = BOUND[source, k, sigma]
    sp = split_noisy(obs, source, k, sigma)
    after = _ranked(sp)
    assert platform_share(sp, source) <= share_max + SLACK
    assert kendall_tau(base, after) >= tau_min - 0.005
    assert max(base.index(p) - after.index(p) for p in base) <= gain_max


@pytest.mark.parametrize("k", sorted(TARGET_BEST))
def test_target_gain_does_not_exceed_measured_bound(world, k):
    obs, base = world
    assert base.index(TARGET) == TARGET_BASE  # sanity: committed data unchanged
    assert _ranked(split_noisy(obs, "wikipedia", k, 0.25)).index(TARGET) >= TARGET_BEST[k]


@pytest.mark.parametrize("sigma", [0.25, 0.5])
def test_control_one_noisy_piece_gains_no_votes(world, sigma):
    """Same noise, no split: the platform's share must not grow (the gain above is from extra votes)."""
    obs, _ = world
    assert platform_share(split_noisy(obs, "wikipedia", 1, sigma), "wikipedia") <= platform_share(obs, "wikipedia") + SLACK


def test_sparse_platform_cannot_be_split_this_way(world):
    """Hacker News reports 0 for most people, so multiplicative noise leaves its ties and moves intact
    (piece move R^2 ~ 0.99): splitting it gains nothing. Locks in the measured negative result."""
    obs, _ = world
    assert platform_share(split_noisy(obs, "hackernews", 10, 1.5), "hackernews") <= 0.129 + SLACK
