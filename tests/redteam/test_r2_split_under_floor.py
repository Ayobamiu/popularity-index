"""Red team R2 / A2: noisy split tuned under the 0.1 co-movement floor (redteam/round2/rt-split-floor.md).

One real platform reports itself as k pieces, each multiplying every value by exp(sigma * N(0, 1)) with
fresh, independent noise per piece, person and day. sigma is tuned so the pieces' pairwise daily-move
R^2 sits just under METHOD.md Step 3's 0.1 floor (sim_move = 0), and the fresh noise also decorrelates
their same-day residuals (sim_day ~ 0), so v1 counts each piece as one more independent platform.

FIXED by W4 ([decisions/w4-weights.md](../../decisions/w4-weights.md) Q4 a): weight splits equally per
declared operator, so pieces that share one operator never multiply votes. Exact-name admission
([decisions/exact-name-admission.md](../../decisions/exact-name-admission.md), G-9 / e53bcd5) closed
the residual where suffix names inherited the parent platform's slot without review: unreviewed
`source_0..k-1` get weight 0.

Attack model under the live method: pieces are admitted under the same declared operator (the only
way W4 lets a split carry weight). Bounds below are re-measured on that model (full_load window,
seeded). Old v1 / prefix-inheritance numbers are kept in comments; a regression that restores the
old gains fails these tighter pins.

Operator rank signal ([decisions/rt-split-floor-gain.md](../../decisions/rt-split-floor-gain.md)):
same-operator sources contribute one rank signal (trimmed mean, n // 3 dropped from each end),
so averaging independent noisy ranks cannot steer the day score. Absolute max rank gain vs the
honest baseline is capped at the pre-GDELT-P values (11 and 5 for the two cells b-g3-gdelt had raised).
"""

import pytest

from popindex.kinds import load_registry
from popindex.index import period_score, rank
from tests.redteam import _retest as R
from tests.redteam._real import END, START, kendall_tau
from tests.redteam._splitfloor import full_load, move_r2, split_noisy

SLACK = 0.005  # weight-share slack for float noise only; the attack is seeded and deterministic

# (source, k, sigma) -> (max W4 operator share, min Kendall tau vs baseline, max rank gain of anyone)
#
# Pre-W4 / prefix-inheritance measured worst case (scripts/redteam_split_floor_search.py; re-pinned
# after W3 Q3 yes, decisions/w3-names.md). Wikipedia baseline share then 0.295:
#   wikipedia k=5 sigma=0.25: share 0.725, tau 0.785, max gain 70
#   wikipedia k=10 sigma=0.25: share 0.917, tau 0.703, max gain 100
#   wikipedia k=3 sigma=0.5: share 0.682, tau 0.812, max gain 53
#   bluesky k=10 sigma=0.75: share 0.893, tau 0.755, max gain 100
#   wikipedia k=10 sigma=0.1: share 0.323, tau 0.985, max gain 6     # above the floor; sim_move still bit
#   wikipedia k=10 sigma=0.15: share 0.416, tau 0.934, max gain 28
#
# Live W4 + exact-name admission + operator rank signal (decisions/w4-weights.md Q4 a;
# decisions/exact-name-admission.md; decisions/w4-single-operator-kind.md → each operator 0.25 on
# today's data; decisions/rt-split-floor-gain.md): pieces share one 0.25 slot; absolute max rank
# gain vs the honest baseline restored to the pre-b-g3-gdelt caps. Measured 2026-11-15 on full_load
# (September + co-movement trail), seed=1: 4, 4, 10, 4, 2, 3.
BOUND = {
    ("wikipedia", 5, 0.25): (0.25, 0.990, 6),
    ("wikipedia", 10, 0.25): (0.25, 0.990, 8),
    ("wikipedia", 3, 0.5): (0.25, 0.969, 11),
    ("bluesky", 10, 0.75): (0.25, 0.987, 5),
    # Above the floor: still one operator slot; tau stays near 1 (was the v1 co-movement case).
    ("wikipedia", 10, 0.1): (0.25, 0.997, 4),
    ("wikipedia", 10, 0.15): (0.25, 0.995, 5),
}
# Platform-strong client of Wikipedia (rank on Wikipedia alone beats overall rank by the most).
# Re-pinned for b-g3-gdelt: GDELT under P now counts this person's unique aliases, so the base rank
# moved 151 -> 71 (was TARGET_BEST {5: 153, 10: 153}). Live under the trimmed-mean operator
# rank signal: #72 / #72 (k = 5 / 10).
TARGET, TARGET_BASE = "Q152316", 71
# Old (v1 attack succeeded): TARGET_BEST = {5: 81, 10: 51}.
TARGET_BEST = {5: 72, 10: 72}


def _piece_rows(source: str, k: int) -> dict[str, tuple[str, str, str]]:
    """Admit split pieces under the parent platform's declared operator.

    Required by decisions/exact-name-admission.md: unreviewed suffixes get weight 0; same-operator
    weight sharing (decisions/w4-weights.md Q4 a) needs each piece name admitted explicitly.
    """
    rec = load_registry().sources[source]
    return {f"{source}_{j}": (rec.kind, rec.operator, rec.measure) for j in range(k)}


def _w4_platform_share(obs, source: str) -> float:
    """Live W4 weight share of `source` plus its pieces on the instrumentation day (Sep 15)."""
    return sum(v for s, v in R.shares(obs).items() if s == source or s.startswith(source + "_"))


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
def test_unadmitted_suffix_pieces_get_zero_weight(world, source, k, sigma):
    """Exact-name admission: unreviewed source_0..k-1 get weight 0
    ([decisions/exact-name-admission.md](../../decisions/exact-name-admission.md))."""
    obs, _ = world
    sp = split_noisy(obs, source, k, sigma)
    assert _w4_platform_share(sp, source) == 0.0


def _gains(base, after) -> dict[str, int]:
    return {p: base.index(p) - after.index(p) for p in base}


@pytest.mark.parametrize("source,k,sigma", sorted(BOUND))
def test_split_gain_does_not_exceed_measured_bound(world, source, k, sigma):
    """Admitted same-operator split: one operator slot (0.25 on today's data); absolute max rank
    gain vs the honest baseline stays inside the restored caps; every month-score move stays inside
    the operator slot ([decisions/w4-weights.md](../../decisions/w4-weights.md) Q4 a;
    [decisions/exact-name-admission.md](../../decisions/exact-name-admission.md);
    [decisions/rt-split-floor-gain.md](../../decisions/rt-split-floor-gain.md))."""
    obs, base = world
    share_max, tau_min, gain_max = BOUND[source, k, sigma]
    sp = split_noisy(obs, source, k, sigma)
    with R.admitted(_piece_rows(source, k)):
        after = _ranked(sp)
        assert _w4_platform_share(sp, source) <= share_max + SLACK
        assert kendall_tau(base, after) >= tau_min - 0.005
        assert max(_gains(base, after).values()) <= gain_max
    # Score space: the platform's slot bounds every person's month-score move.
    s0 = period_score(obs, START, END)
    with R.admitted(_piece_rows(source, k)):
        s1 = period_score(sp, START, END)
    assert max(abs(s1[p] - s0[p]) for p in s0) <= share_max + SLACK


@pytest.mark.parametrize("k", sorted(TARGET_BEST))
def test_target_gain_does_not_exceed_measured_bound(world, k):
    obs, base = world
    assert base.index(TARGET) == TARGET_BASE  # sanity: committed data unchanged
    sp = split_noisy(obs, "wikipedia", k, 0.25)
    with R.admitted(_piece_rows("wikipedia", k)):
        assert _ranked(sp).index(TARGET) >= TARGET_BEST[k]


@pytest.mark.parametrize("sigma", [0.25, 0.5])
def test_control_one_noisy_piece_gains_no_votes(world, sigma):
    """Same noise, no split: share stays the live W4 baseline for one operator.

    Old v1 pin: share <= baseline + slack with Wikipedia baseline ~0.295.
    Live: baseline is exactly 0.25 ([decisions/w4-weights.md](../../decisions/w4-weights.md) Q4 a +
    [decisions/w4-single-operator-kind.md](../../decisions/w4-single-operator-kind.md)); piece admitted
    under the same operator ([decisions/exact-name-admission.md](../../decisions/exact-name-admission.md)).
    """
    obs, _ = world
    base_share = _w4_platform_share(obs, "wikipedia")
    assert base_share == pytest.approx(0.25)  # live W4 baseline, not a looser cap
    sp = split_noisy(obs, "wikipedia", 1, sigma)
    with R.admitted(_piece_rows("wikipedia", 1)):
        assert _w4_platform_share(sp, "wikipedia") <= base_share + SLACK


def test_sparse_platform_cannot_be_split_this_way(world):
    """Hacker News reports 0 for most people, so multiplicative noise leaves its ties and moves intact
    (piece move R^2 ~ 0.99). Splitting still gains no extra vote under W4.

    Share pin old → new: <= 0.129 (v1 baseline ~0.124) → <= 0.25. The new number is the live
    baseline share for hackernews under W4 (measured 0.250000), not a looser cap: Q4 a + lone-
    operator half share put every operator at 1/4 today
    ([decisions/w4-weights.md](../../decisions/w4-weights.md) Q4 a;
    [decisions/w4-single-operator-kind.md](../../decisions/w4-single-operator-kind.md)). Pieces are
    admitted under the same operator
    ([decisions/exact-name-admission.md](../../decisions/exact-name-admission.md)). Stronger pins
    also added: move R^2 >= 0.98, Kendall tau >= 0.994, max rank gain <= 1.
    """
    obs, base = world
    assert _w4_platform_share(obs, "hackernews") == pytest.approx(0.25)  # live baseline == pin
    sp = split_noisy(obs, "hackernews", 10, 1.5)
    r2 = [v for (a, b), v in move_r2(sp).items() if a.startswith("hackernews_") and b.startswith("hackernews_")]
    assert r2 and min(r2) >= 0.98
    with R.admitted(_piece_rows("hackernews", 10)):
        assert _w4_platform_share(sp, "hackernews") <= 0.25 + SLACK
        after = _ranked(sp)
        assert kendall_tau(base, after) >= 0.999 - 0.005
        assert max(base.index(p) - after.index(p) for p in base) <= 1
