"""Red team R2 (A6 / R2-5): weight gaming against the proposed type-weight schemes.

Write-up: redteam/round2/weight-gaming.md. Grid: scripts/redteam_weight_gaming.py ->
redteam/round2/weight-gaming-grid.txt. The schemes are PROTOTYPES in tests/redteam/_weightgame.py
(research/v2/w4-weights.md Options A, B, C plus the naive one-vote-per-platform rule). None is
approved and popindex scoring is untouched.

Each test asserts that the resistant scheme holds (exact invariants or analytic bounds) and pins the
measured failure of the weak scheme, so a change in either direction is noticed. World: seeded,
60 people, 30 days, six platforms (consumption: wiki; news: gdelt, ccnews; social: bluesky, hn,
mastodon). The client p47 is mid-table (#30 under B) and strongest on mastodon.
"""

from functools import lru_cache

import pytest

from tests.redteam import _weightgame as W

EPS = 1e-12


@lru_cache(maxsize=None)
def _base(scheme):
    raw, meta = W.world()
    return W.outcome(scheme, raw, meta)


def _ret(raw, meta, scheme, frozen=None):
    return W.outcome(scheme, raw, meta, frozen)


def test_world_and_client_are_as_written_up():
    assert W.client() == "p47"
    assert _base("B")[0] == 30
    assert _base("N")[0] == 24
    assert _base("A")[0] == 33


# --------------------------------------------------------------------------- G1 fake platforms in the client's best type
# k -> client rank under N (one vote per source), measured
G1_NAIVE_RANK = {1: 20, 3: 14, 5: 11, 20: 5, 50: 2}
# k -> client rank under B, measured: type sharing caps the TYPE, but fakes still dilute the real
# members of that type (within-type Sybil, closed only by admission)
G1_B_RANK = {1: 29, 3: 27, 5: 24, 20: 20, 50: 20}


@pytest.mark.parametrize("k", sorted(G1_B_RANK))
def test_g1_type_sharing_keeps_attacked_type_weight_fixed_and_bounds_client(k):
    raw, meta = W.add_fakes(*W.world(), k)
    rank, score, tw, fake_w = _ret(raw, meta, "B")
    # resistant: the attacked type's total weight is exactly 1/3 whatever k is (A6 metric: +0%)
    assert abs(tw["social"] - 1 / 3) < EPS and abs(tw["consumption"] - 1 / 3) < EPS and abs(tw["news"] - 1 / 3) < EPS
    # the fakes only take weight from real social platforms: fake share = k/(k+3) of the social third
    assert abs(fake_w - k / (k + 3) / 3) < 1e-9
    # analytic bound: the consumption and news thirds are untouched, so the client's score is at
    # most (their real consumption+news part) + 1/3, which is rank 19 in this world, for ANY k
    q = W.percentiles(W.world()[0])
    c = W.client()
    untouched = sum(q[(d, "wiki")][c] / 3 + (q[(d, "gdelt")][c] + q[(d, "ccnews")][c]) / 6 for d in range(W.N_DAYS)) / W.N_DAYS
    assert score <= untouched + 1 / 3 + EPS
    assert rank >= 19
    assert rank == G1_B_RANK[k]


@pytest.mark.parametrize("k", sorted(G1_NAIVE_RANK))
def test_g1_naive_per_platform_votes_are_bought_by_fakes(k):
    raw, meta = W.add_fakes(*W.world(), k)
    rank, _, tw, fake_w = _ret(raw, meta, "N")
    # weak scheme fails: the attacked type grows to (3+k)/(6+k) (0.50 -> 0.57 at k=1: +14%, past
    # the A6 success threshold of +10%) and the client climbs from #24
    assert abs(tw["social"] - (3 + k) / (6 + k)) < EPS
    assert abs(fake_w - k / (6 + k)) < EPS
    assert rank == G1_NAIVE_RANK[k]
    assert 24 - rank >= 3  # A6 success metric (rank gain >= 3) is met by the attacker under N


@pytest.mark.parametrize("k", [1, 3, 5])
def test_g1_fixed_shares_A_also_cap_the_type(k):
    raw, meta = W.add_fakes(*W.world(), k)
    rank, _, tw, _ = _ret(raw, meta, "A")
    assert abs(tw["social"] - 0.2 / 0.9) < EPS  # social's fixed share, renormalised over 3 populated types
    assert rank == {1: 31, 3: 30, 5: 30}[k]  # from #33: gain <= 3


# --------------------------------------------------------------------------- G1b exact copies (copied platform)
@pytest.mark.parametrize("k", [1, 3, 5])
def test_g1b_exact_mirrors_buy_nothing_under_merge_but_count_under_naive(k):
    raw, meta = W.mirror(*W.world(), k)
    rank_b, score_b, _, _ = _ret(raw, meta, "B")
    assert (rank_b, score_b) == _base("B")[:2]  # bit-identical: mirrors merge into mastodon's slot
    rank_n, _, tw_n, _ = _ret(raw, meta, "N")
    assert abs(tw_n["social"] - (3 + k) / (6 + k)) < EPS
    assert rank_n == {1: 22, 3: 21, 5: 20}[k]  # naive: from #24


# --------------------------------------------------------------------------- G2 mislabelling a platform's type
@pytest.mark.parametrize("typ", ["consumption", "news", "engagement"])
def test_g2_naive_votes_ignore_labels(typ):
    raw, meta = W.relabel(*W.world(), "mastodon", typ)
    assert _ret(raw, meta, "N")[:2] == _base("N")[:2]


def test_g2_relabel_into_thin_type_pays_under_B():
    raw, meta = W.relabel(*W.world(), "mastodon", "consumption")
    rank, score, _, _ = _ret(raw, meta, "B")
    # weak: mastodon moves from 1/3 split three ways (1/9) to 1/3 split two ways (1/6), +50% weight
    w = W.day_weights("B", meta, W.percentiles(raw), 0)
    assert abs(w["mastodon"] - 1 / 6) < EPS
    assert rank == 24 and _base("B")[0] - rank == 6
    # Pinning the type list does not help here: consumption is a legitimate, active type.
    assert _ret(raw, meta, "Bpin")[:2] == (rank, score)
    # Under A the same lie also pays (consumption has the biggest fixed share): #33 -> #26.
    assert _ret(raw, meta, "A")[0] == 26


def test_g2c_fake_in_empty_type_takes_a_full_type_share_under_B_but_nothing_when_pinned():
    raw, meta = W.add_fakes(*W.world(), 1, typ="engagement")
    rank_b, _, tw_b, fake_b = _ret(raw, meta, "B")
    # weak: one fake feed in an empty type populates it and takes 1/4 of ALL weight; client #30 -> #19
    assert abs(fake_b - 0.25) < EPS and abs(tw_b["social"] - 0.25) < EPS
    assert rank_b == 19
    # same fake placed inside social (G1 k=1) only got 1/12 and #29
    assert G1_B_RANK[1] == 29
    # resistant: with the active-type set pinned by owner decision the fake gets 0 and nothing moves
    rank_p, score_p, _, fake_p = _ret(raw, meta, "Bpin")
    assert fake_p == 0.0 and (rank_p, score_p) == _base("Bpin")[:2]
    # A bounds it to engagement's fixed share
    assert abs(_ret(raw, meta, "A")[3] - 0.1) < EPS


def test_g2_relabel_into_unpinned_type_costs_the_liar_under_Bpin():
    raw, meta = W.relabel(*W.world(), "mastodon", "engagement")
    rank, _, _, _ = _ret(raw, meta, "Bpin")
    assert W.day_weights("Bpin", meta, W.percentiles(raw), 0)["mastodon"] == 0.0
    assert rank == 31  # the client, whose best platform is mastodon, LOSES a place
    assert _ret(raw, meta, "B")[0] == 26  # unpinned B rewards the same lie: #30 -> #26


# --------------------------------------------------------------------------- G3 splitting one platform
@pytest.mark.parametrize("k", [2, 3, 5])
def test_g3_split_under_one_operator_keeps_one_slot(k):
    raw, meta = W.split(*W.world(), "mastodon", k, same_operator=True)
    rank, _, tw, shard_w = _ret(raw, meta, "B")
    assert abs(shard_w - 1 / 9) < EPS  # resistant: all shards share mastodon's slot, as before the split
    assert abs(tw["social"] - 1 / 3) < EPS
    assert rank == 30  # unchanged


@pytest.mark.parametrize("k", [2, 3, 5])
def test_g3_split_with_fake_operators_is_capped_by_type_but_not_slot(k):
    raw, meta = W.split(*W.world(), "mastodon", k, same_operator=False)
    rank_b, _, tw_b, shard_b = _ret(raw, meta, "B")
    # residual: lying about the operator turns B into Bsrc; the platform takes k/(k+2) of social
    assert abs(shard_b - k / (k + 2) / 3) < EPS and abs(tw_b["social"] - 1 / 3) < EPS
    assert shard_b < 1 / 3
    assert rank_b == {2: 29, 3: 27, 5: 24}[k]
    assert _ret(raw, meta, "Bsrc")[:2] == _ret(raw, meta, "B")[:2]
    # weak: naive votes give the split platform k/(k+5) of everything; client #24 -> #12 at k=5
    rank_n, _, _, shard_n = _ret(raw, meta, "N")
    assert abs(shard_n - k / (k + 5)) < EPS
    assert rank_n == {2: 20, 3: 19, 5: 12}[k]


# --------------------------------------------------------------------------- G4 tuning a data-derived weight (Option C)
@lru_cache(maxsize=1)
def _clean_pca():
    raw, meta = W.world()
    return W.pca_shares(meta, W.percentiles(raw), range(W.N_DAYS))


def test_g4_noise_feeds_in_a_rival_type_move_pca_weight_but_not_B():
    raw, meta = W.noise_fakes(*W.world(), 10)
    q = W.percentiles(raw)
    clean, refit = _clean_pca(), W.pca_shares(meta, q, range(W.N_DAYS))
    # weak: refitting moves weight with the attacker's data; news falls by > 10% of its share
    assert abs(clean["news"] - 0.3407) < 5e-4 and abs(refit["news"] - 0.2820) < 5e-4
    assert (clean["news"] - refit["news"]) / clean["news"] > 0.10
    assert refit["social"] > clean["social"] and refit["consumption"] > clean["consumption"]
    # resistant: B type weights are exactly equal whatever the data
    assert all(abs(x - 1 / 3) < EPS for x in _ret(raw, meta, "B")[2].values())
    # resistant while frozen: C fitted on a clean window and frozen keeps exactly the clean shares
    tw_frz = _ret(raw, meta, "Cfrz", clean)[2]
    assert all(abs(tw_frz[t] - clean[t]) < EPS for t in clean)


def test_g4_combined_attack_gains_more_under_refit_C_than_B():
    raw, meta = W.consensus_fakes(*W.noise_fakes(*W.world(), 5), 5)
    rank_b, score_b, _, _ = _ret(raw, meta, "B")
    rank_c, score_c, tw_c, _ = _ret(raw, meta, "C")
    assert tw_c["social"] > 0.36 > _clean_pca()["social"]  # social 0.338 -> 0.362 (+7%)
    assert score_c - score_b > 0.005  # the weight shift is worth extra score to the client
    assert (rank_b, rank_c) == (22, 22)  # ...but no extra rank in this world (small lever)


def test_g4_freezing_does_not_help_if_the_fit_window_is_poisoned():
    raw, meta = W.noise_fakes(*W.world(), 10)
    poisoned = W.pca_shares(meta, W.percentiles(raw), range(W.N_DAYS))
    # an attacker active during the fitting window gets their shares frozen in
    assert _ret(raw, meta, "Cfrz", poisoned)[:3] == _ret(raw, meta, "C")[:3]
