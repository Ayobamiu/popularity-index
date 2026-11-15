"""Red team R2 re-test of the built defences (redteam/round2/rt-retest-fixes.md).

(1) W4 weights (decisions/w4-weights.md, popindex/w4weights.py) against the Sybil swarm, the noisy split
under the floor, weight gaming G1-G4, and new variants: fake operators, kind mislabelling, a lone source in
an empty kind, not-quite-exact copies, and suffix-named sources.
(2) month_change option B and late-data option (b) (logbook/b-rt-fix-timing-v2.md): multi-day and
window-edge month-end variants, and the late-data games.

Every test asserts the CURRENT measured behaviour of the live index (WEIGHTING = "w4"), whether the
attack now fails ("CLOSED") or still works ("OPEN": documented for an owner decision, not fixed here).
Measured numbers come from scripts/redteam_retest_measure.py and scripts/redteam_retest_month_end.py.
Admitted fakes use tests/redteam/_retest.admitted, which models an attacker who got a fake platform
past the human admission review. Suffix-named unadmitted feeds (C7-C9) are CLOSED by G-9.
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

import pytest

from popindex import update
from popindex.index import month_changes, period_score, rank
from popindex.kinds import KindRegistryError
from tests.redteam import _real
from tests.redteam import _retest as R
from tests.redteam._splitfloor import split_noisy

REAL = ("bluesky", "gdelt", "hackernews", "wikipedia")
TOL = 0.002  # score slack for float noise; every attack is seeded and deterministic


@lru_cache(maxsize=1)
def _obs():
    return tuple(_real.load())


@lru_cache(maxsize=1)
def _base():
    obs = list(_obs())
    return R.outcome(obs, R.target())


def _run(att, rows=None, pin=()):
    """(rank, score gain, attacker's live weight share on Sep 15) under an optionally extended registry."""
    t = R.target()
    with R.admitted(rows or {}, pin):
        r, s = R.outcome(att, t)
        sh = R.shares(att)
    return r, s - _base()[1], sum(v for k, v in sh.items() if k not in REAL), sh


def _fakes(names):
    return R.fakes(list(_obs()), R.target(), names)


def test_baseline_target_and_live_weights():
    assert _base()[0] == R.TARGET_IDX == 105
    assert R.shares(list(_obs())) == pytest.approx({s: 0.25 for s in REAL})


# ----------------------------------------------------------------------------- (1a) R2 Sybil swarm: CLOSED
@pytest.mark.parametrize("k", [1, 5, 20])
def test_sybil_swarm_of_unadmitted_sources_gets_zero_weight(k):
    """Was (v1): 20 fakes lifted the median person #105 -> #0 (+0.444). W4: unadmitted sources weigh 0."""
    r, gain, fake, _ = _run(_fakes([f"sybil{j}" for j in range(k)]))
    assert fake == 0.0
    assert r == 105 and abs(gain) < 1e-12


# ----------------------------------------------------------------------------- (1b) noisy split under the floor: CLOSED
@pytest.mark.parametrize("source,k,sigma,max_gain", [
    ("wikipedia", 5, 0.25, 8), ("wikipedia", 10, 0.25, 5), ("bluesky", 10, 0.75, 5)])
def test_noisy_split_keeps_one_operator_slot(source, k, sigma, max_gain):
    """Was (v1): Wikipedia split 10 ways took 0.917 of the daily weight. W4: pieces admitted under the
    same declared operator share that operator's slot (0.25 exactly); operator rank signal
    ([decisions/rt-split-floor-gain.md](../../decisions/rt-split-floor-gain.md)) bounds the noise
    move. Exact pins re-measured under the trimmed mean, every one equal or tighter than before:
    wikipedia-5 9 → 8, wikipedia-10 6 → 5, bluesky 8 → 5. Unreviewed suffix
    names get zero (see C7-C9)."""
    from popindex.kinds import load_registry

    obs = list(_obs())
    sp = split_noisy(obs, source, k, sigma)
    base_rec = load_registry().sources[source]
    rows = {
        f"{source}_{j}": (base_rec.kind, base_rec.operator, base_rec.measure) for j in range(k)
    }
    with R.admitted(rows):
        assert sum(v for s, v in R.shares(sp).items() if s.startswith(source)) == pytest.approx(0.25)
        base, after = _real.month_rank(), _real.month_rank(sp)
        assert max(base.index(p) - after.index(p) for p in base) == max_gain


# ----------------------------------------------------------------------------- (1c) G1 / new: fake OPERATORS: OPEN
# kind -> k -> (rank of the median target, max period gain, attacker's share). Admitted fake operators
# still buy weight: the kind's share is fixed but fakes split it with the real operators.
# Re-pinned for b-g3-gdelt (GDELT re-derived under policy P, decisions/w3-context-gdelt.md): the
# September median target is now Adele (Q23215); shares are unchanged. Old values: logbook/b-g3-gdelt.md.
FAKE_OPS = {
    "social_post_mentions": {1: (95, 0.0573, 1 / 6), 5: (66, 0.1228, 5 / 14), 20: (61, 0.1565, 10 / 22)},
    "news_mentions": {1: (70, 0.1021, 0.2), 5: (35, 0.2149, 1 / 3), 20: (22, 0.2554, 8 / 21)},
    "consumption": {1: (70, 0.1021, 0.2), 5: (49, 0.1700, 1 / 3), 20: (39, 0.1944, 8 / 21)},
}


@pytest.mark.parametrize("kind,k", [(kd, k) for kd in FAKE_OPS for k in FAKE_OPS[kd]])
def test_admitted_fake_operators_still_buy_weight(kind, k):
    names = [f"fake{j}" for j in range(k)]
    r, gain, fake, _ = _run(_fakes(names), {n: (kind, f"op{n}", "actions") for n in names})
    rank_m, gain_m, share_m = FAKE_OPS[kind][k]
    assert fake == pytest.approx(share_m)
    assert r == rank_m and gain <= gain_m + TOL
    # Design bound that DOES hold: fakes can never take more than their kind's whole share, which is
    # at most 1/2 of all weight (two full kinds + this one) on the committed three pinned kinds.
    assert fake < 0.5


def test_lone_operator_kind_doubles_when_a_fake_operator_joins():
    """One fake in a lone-operator kind (news: GDELT alone at half share) lifts the kind from 0.25 to 0.4
    of all weight and takes 0.2 itself: more than the same fake gets in a two-operator kind (1/6)."""
    _, _, fake, sh = _run(_fakes(["fake0"]), {"fake0": ("news_mentions", "opF", "actions")})
    assert fake == pytest.approx(0.2) and sh["gdelt"] + sh["fake0"] == pytest.approx(0.4)
    assert FAKE_OPS["social_post_mentions"][1][2] == pytest.approx(1 / 6)


def test_many_sources_under_one_fake_operator_share_one_slot():
    """CLOSED part of G1/G3: 20 fake sources declared under ONE operator get exactly one slot (1/6).

    Rank re-measured under the operator rank signal
    ([decisions/rt-split-floor-gain.md](../../decisions/rt-split-floor-gain.md)); gain ceiling kept
    at the original 0.0574 + TOL (measured 0.0577; TOL=0.002); rank pin unchanged at r == 95.
    """
    names = [f"fake{j}" for j in range(20)]
    r, gain, fake, _ = _run(_fakes(names), {n: ("social_post_mentions", "opX", "actions") for n in names})
    assert fake == pytest.approx(1 / 6)
    assert r == 95 and gain <= 0.0574 + TOL


def test_people_measure_claim_displaces_the_real_operator_source():
    """OPEN (new): a source admitted under an EXISTING operator that claims 'people' (Q5 a) replaces that
    operator's 'actions' source entirely: Bluesky drops to 0 and the fake takes its whole 0.25 slot."""
    r, gain, fake, sh = _run(_fakes(["fakeppl"]), {"fakeppl": ("social_post_mentions", "bluesky", "people")})
    assert sh["bluesky"] == 0.0 and fake == pytest.approx(0.25)
    assert r == 89 and gain <= 0.0454 + TOL


# ----------------------------------------------------------------------------- (1d) G2 kind mislabelling / G2c empty kind
def test_mislabel_into_unpinned_kind_is_refused_loudly():
    """CLOSED (Bpin): a row declaring an unpinned kind makes scoring refuse, it never gets weight."""
    with pytest.raises(KindRegistryError, match="not pinned-active"):
        _run(_fakes(["fake0"]), {"fake0": ("engagement", "opE", "actions")})


@pytest.mark.parametrize("k,rank_m,gain_m,share_m", [(1, 70, 0.1021, 0.2), (5, 51, 0.1702, 1 / 3), (20, 52, 0.1704, 1 / 3)])
def test_fakes_in_a_newly_pinned_empty_kind_are_capped(k, rank_m, gain_m, share_m):
    """OPEN but bounded (G2c): if the owner pins an empty kind, a lone fake there gets the lone-operator
    half share: 0.2 of all weight (prototype B gave 0.25); any number of fake operators caps at 1/3."""
    names = [f"fake{j}" for j in range(k)]
    r, gain, fake, _ = _run(_fakes(names), {n: ("engagement", f"op{n}", "actions") for n in names}, pin=("engagement",))
    assert fake == pytest.approx(share_m)
    assert r == rank_m and gain <= gain_m + TOL


# ----------------------------------------------------------------------------- (1e) copies
def test_exact_copy_under_new_operator_merges_and_changes_nothing():
    """CLOSED (G1b): an exact GDELT copy merges into GDELT's unit; scores are bit-identical."""
    r, gain, fake, sh = _run(R.copy_of(list(_obs()), "gdelt", "gcopy"), {"gcopy": ("news_mentions", "opC", "actions")})
    assert sh["gdelt"] + sh["gcopy"] == pytest.approx(0.25)
    assert r == 105 and gain == 0.0


@pytest.mark.parametrize("source,kind,rank_m,gain_m,share_m", [
    ("gdelt", "news_mentions", 132, -0.0675, 0.2),          # near copy: lone kind doubles (0.25 -> 0.4)
    ("wikipedia", "consumption", 107, 0.0003, 0.2),
    ("bluesky", "social_post_mentions", 98, 0.0271, 1 / 6)])
def test_not_quite_exact_copy_escapes_merging(source, kind, rank_m, gain_m, share_m):
    """OPEN: swapping the two lowest people each day is enough to escape the 1e-9 exact-copy merge, so a
    near copy under a new operator counts as a second operator (and lifts a lone kind to a full share)."""
    r, gain, fake, _ = _run(R.copy_of(list(_obs()), source, "ncopy", near=True), {"ncopy": (kind, "opC", "actions")})
    assert fake == pytest.approx(share_m)
    assert r == rank_m and gain <= gain_m + TOL


def test_copy_plus_pump_is_a_new_operator():
    """OPEN: copying GDELT and pumping only the target breaks exactness: +0.10, #105 -> #70."""
    t = R.target()
    r, gain, fake, _ = _run(R.copy_of(list(_obs()), "gdelt", "gcopy", boost_target=t), {"gcopy": ("news_mentions", "opC", "actions")})
    assert fake == pytest.approx(0.2)
    assert r == 70 and gain <= 0.1026 + TOL


def test_exact_copy_declared_in_another_kind_is_not_merged():
    """OPEN: merging only looks inside a kind; an exact Wikipedia copy declared as news counts again."""
    r, gain, fake, _ = _run(R.copy_of(list(_obs()), "wikipedia", "wcopy"), {"wcopy": ("news_mentions", "opC", "actions")})
    assert fake == pytest.approx(0.2)
    assert r == 107 and gain <= 0.0003 + TOL


# ----------------------------------------------------------------------------- (1f) suffix-named sources: CLOSED (G-9)
@pytest.mark.parametrize("k", [5, 20])
def test_suffix_named_unadmitted_sources_inherit_an_operator_slot(k):
    """CLOSED (G-9): unreviewed suffix names no longer inherit an admitted platform's operator.
    Fakes named wikipedia_s0.. get weight 0 (same as sybil0..); target stays #105 with gain 0."""
    r, gain, fake, sh = _run(_fakes([f"wikipedia_s{j}" for j in range(k)]))
    assert fake == 0.0
    assert sh["wikipedia"] == pytest.approx(0.25)
    assert r == 105 and abs(gain) < 1e-12


def test_suffix_mirror_with_pump():
    """CLOSED (G-9): a pumped gdelt_mirror with no registry row gets weight 0; target unmoved."""
    t = R.target()
    r, gain, fake, _ = _run(R.copy_of(list(_obs()), "gdelt", "gdelt_mirror", boost_target=t))
    assert fake == 0.0
    assert r == 105 and abs(gain) < 1e-12


def test_update_scores_any_stored_source_name_without_a_plugin(tmp_path):
    """CLOSED (G-9): update._scored_names drops store names with no plugin and no registry row, so
    writing data/v2/manifest/wikipedia_x.json alone no longer puts that name into scores."""
    (tmp_path / "manifest").mkdir()
    (tmp_path / "manifest" / "wikipedia_x.json").write_text("{}")
    assert "wikipedia_x" not in update._scored_names({}, tmp_path)


# ----------------------------------------------------------------------------- (1g) G4 data-tuned weights: CLOSED
def test_noise_feeds_do_not_move_live_weights():
    """G4: under W4 weights never depend on the data (except exact-copy merging), so unadmitted noise
    feeds and admitted feeds in other kinds cannot shift a rival kind's weight by fitting."""
    obs = list(_obs())
    noisy = R.fakes(obs, R.target(), [f"noise{j}" for j in range(10)], sigma=5.0, boost=0.0)
    assert R.shares(noisy) == {**R.shares(obs), **{f"noise{j}": 0.0 for j in range(10)}}


# ============================================================================= (2) month_change option B
SOURCES = REAL
D = _real.END


@lru_cache(maxsize=1)
def _mobs():
    return tuple(_real.load(date(2026, 7, 1), D))


@lru_cache(maxsize=1)
def _mbase():
    obs = list(_mobs())
    return month_changes(obs, D), period_score(obs, _real.START, D)


def _days(a, b):
    return frozenset(D - timedelta(days=i) for i in range(a, b + 1))


@lru_cache(maxsize=None)
def _month(idx, pump=frozenset(), hold=frozenset()):
    """(month_change gain, month_change rank after, period gain) for target at September index idx."""
    t = _real.month_rank()[idx]
    att = []
    for o in _mobs():
        if o.person_id == t and o.source in SOURCES:
            if o.date in hold:
                continue
            if o.date in pump:
                o = _real.replace(o, value=o.value * 1e6 + 1e6)
        att.append(o)
    mc, p = month_changes(att, D), period_score(att, _real.START, D)
    mc0, p0 = _mbase()
    return mc[t] - mc0[t], rank(mc).index(t), p[t] - p0[t]


# idx -> k -> (month_change gain == period gain, month_change rank after)
# Re-pinned for b-g3-gdelt (GDELT under policy P); old values in logbook/b-g3-gdelt.md.
MULTI = {
    80: {1: (0.0165, 81), 3: (0.0491, 27), 7: (0.1125, 7), 15: (0.2160, 0), 30: (0.4342, 0)},
    105: {1: (0.0180, 104), 3: (0.0490, 44), 7: (0.1160, 8), 15: (0.2556, 0), 30: (0.5132, 0)},
    130: {1: (0.0211, 21), 3: (0.0602, 8), 7: (0.1357, 1), 15: (0.2722, 0), 30: (0.5729, 0)},
}


@pytest.mark.parametrize("idx,k", [(i, k) for i in MULTI for k in MULTI[i]])
def test_multi_day_pump_costs_the_same_in_the_period_score(idx, k):
    """CLOSED as arbitrage: pumping the last k days on every platform raises month_change by EXACTLY the
    period-score gain (no free month_change), at most k/30. It still WORKS as a plain pump: 7 days put
    #80 at month_change #7, but the same 7 days also lift its September rank #80 -> #41."""
    mc_gain, mc_rank, p_gain = _month(idx, _days(0, k - 1))
    gain_m, rank_m = MULTI[idx][k]
    assert mc_gain == pytest.approx(p_gain, abs=1e-12)
    assert mc_gain <= k / 30 + 1e-12
    assert mc_gain == pytest.approx(gain_m, abs=5e-5) and mc_rank == rank_m


@pytest.mark.parametrize("back,gain_m", [(29, 0.0180), (30, -0.0175), (59, -0.0176)])
def test_window_edges(back, gain_m):
    """D-29 is a normal recent day; pumping D-30 or D-59 (previous window) LOWERS month_change."""
    mc_gain, _, p_gain = _month(105, _days(back, back))
    assert mc_gain == pytest.approx(gain_m, abs=5e-5)
    if back >= 30:
        assert p_gain == 0.0 and mc_gain < 0


@pytest.mark.parametrize("a,b", [(60, 60), (60, 89)])
def test_pump_before_previous_window_has_no_effect(a, b):
    """CLOSED: under W4 a day's score uses only its own day (no co-movement memory for admitted
    sources), so pumps before D-59 change month_change by exactly 0."""
    assert _month(105, _days(a, b)) == (0.0, 144, 0.0)


# idx -> (gain, rank) for withholding the whole previous window / its last 7 days
HOLD_ALL = {80: (0.5685, 0), 105: (0.5013, 0), 130: (0.3918, 0)}
HOLD_7 = {80: (0.1332, 3), 105: (0.1127, 8), 130: (0.0912, 5)}


@pytest.mark.parametrize("idx", sorted(HOLD_ALL))
def test_withholding_the_previous_window_still_lifts_month_change(idx):
    """OPEN (owner decision): every platform withholding the target over D-59..D-30 lifts month_change by
    the whole previous score (#0 for all three targets) at no cost to the current period score. It is a
    trade, not free: the attacker's August score is published as 0. Single-day withholding (the old
    A3) stays <= +0.018 (tests/redteam/test_r2_month_end_pump.py)."""
    for days, table in ((_days(30, 59), HOLD_ALL), (_days(30, 36), HOLD_7)):
        mc_gain, mc_rank, p_gain = _month(idx, hold=days)
        assert p_gain == 0.0
        assert mc_gain == pytest.approx(table[idx][0], abs=5e-5) and mc_rank == table[idx][1]


@pytest.mark.parametrize("idx,gain_m,rank_m", [(80, 0.1035, 8), (105, 0.1002, 10), (130, 0.0969, 3)])
def test_pump_and_withhold_combined(idx, gain_m, rank_m):
    """Pump last 3 days + withhold the previous window's last 3: month_change gain = pump (paid in the
    period score) + withheld previous days (paid in August)."""
    mc_gain, mc_rank, p_gain = _month(idx, _days(0, 2), _days(30, 32))
    assert mc_gain == pytest.approx(gain_m, abs=5e-5) and mc_rank == rank_m
    assert p_gain <= 3 / 30


# ============================================================================= (3) late data option (b)
from popindex import storage  # noqa: E402
from popindex.types import Observation  # noqa: E402
from tests.redteam.test_r2_late_data import BOOT_LAST, D0, ONE, World, _row, no_sockets  # noqa: E402,F401

TODAY = D0 + (BOOT_LAST + 1) * ONE
DUE = TODAY - ONE
CLEAN_P0 = 1 / 7  # P0 is last of 6 on both sources: 1/7 each


def _p0(w):
    return _row(w.latest(), "P0")["score"]


@pytest.mark.parametrize("pump_last,folded,score", [(True, 1e6, 0.5), (False, None, CLEAN_P0)])
def test_duplicates_with_different_values_buy_no_more_than_one_report(tmp_path, pump_last, folded, score):
    """CLOSED as an amplifier (Q-LD1 b, last wins): serving an honest row and a pumped duplicate gives
    exactly what one pumped row gives (0.5 = top of one source), never a sum. Order decides which wins."""
    w = World(tmp_path).boot()
    honest = w.alpha.data[DUE]["P0"]
    if pump_last:
        w.alpha.extra[DUE] = [Observation("P0", "alpha", DUE, 1e6)]
    else:
        w.alpha.data[DUE]["P0"] = 1e6
        w.alpha.extra[DUE] = [Observation("P0", "alpha", DUE, honest)]
    rep = w.run(TODAY)
    assert rep["sources"]["alpha"]["n_duplicates"] == 1
    assert float(w.folded("alpha")[("P0", DUE.isoformat())]) == (folded or honest)
    assert _p0(w) == pytest.approx(score)
    direct = World(tmp_path / "direct").boot()
    direct.alpha.data[DUE]["P0"] = 1e6
    direct.run(TODAY)
    assert _p0(direct) == pytest.approx(0.5)


def test_partial_day_with_a_decoy_still_lifts_but_is_logged(tmp_path):
    """OPEN as before (Q-LD2 b changes visibility, not scores): P0 + one decoy reported: n_missing 4,
    P0 0.143 -> 0.238 (P0 alone: 0.321)."""
    w = World(tmp_path).boot()
    full = dict(w.alpha.data[DUE])
    w.alpha.data[DUE] = {"P0": full["P0"], "P5": full["P5"]}
    rep = w.run(TODAY)
    assert rep["sources"]["alpha"]["n_missing"] == 4
    assert _p0(w) == pytest.approx(5 / 21)


def test_second_consecutive_partial_day_records_no_missing(tmp_path):
    """OPEN (new): Q-LD2's missing rows key off people valued on d-1. If d-1 was itself partial, day d's
    absentees are invisible: n_missing 5 on day 1 but 0 on day 2, so day 2 gets no person-level
    missing rows and no 30-day retry (only the 7-day look-back). P0 is lifted 0.143 -> 0.321 both days."""
    w = World(tmp_path).boot()
    d1, d2 = DUE, DUE + ONE
    full1, full2 = dict(w.alpha.data[d1]), dict(w.alpha.data[d2])
    w.alpha.data[d1] = {"P0": full1["P0"]}
    r1 = w.run(TODAY)
    w.alpha.data[d2] = {"P0": full2["P0"]}
    r2 = w.run(TODAY + ONE)
    assert r1["sources"]["alpha"]["n_missing"] == 5
    assert r2["sources"]["alpha"]["n_missing"] == 0
    assert not [k for k in storage.recorded_missing("alpha", w.dirs["v2_dir"]) if k[1] == d2.isoformat()]
    assert _p0(w) == pytest.approx(9 / 28)
    # Upstream fixes both days; re-run 10 days later (outside the 7-day look-back, inside the 30-day retry).
    w.alpha.data[d1], w.alpha.data[d2] = full1, full2
    w.run(TODAY + 11 * ONE)
    folded = w.folded("alpha")
    healed = {d: all((f"P{j}", d.isoformat()) in folded for j in range(1, 6)) for d in (d1, d2)}
    assert healed == HEALED


HEALED = {DUE: True, DUE + ONE: False}  # measured: day 1 heals via the missing retry, day 2 never does


def test_backfill_pump_into_withheld_day_still_moves_history(tmp_path):
    """OPEN as documented in rt-late-data.md (A): a withheld day backfilled with a pump inside the
    30-day retry rewrites published history for that day (P0 0.143 -> 0.500 on it); what was published as of each day
    stays reproducible (test_r2_late_data.py A)."""
    w = World(tmp_path).boot()
    x = D0 + 30 * ONE
    honest = dict(w.alpha.data[x])
    w.alpha.data[x] = {}
    w.run(D0 + 31 * ONE)
    before = w.history()[("P0", x.isoformat())]
    w.alpha.data[x] = {**honest, "P0": 1e6}
    w.run(D0 + 40 * ONE)  # 9 days later: outside the look-back, inside the 30-day gap retry
    after = w.history()[("P0", x.isoformat())]
    assert (round(before, 4), round(after, 4)) == MEASURED_BACKFILL


MEASURED_BACKFILL = (0.1429, 0.5)  # measured: P0 on day x before the backfill (beta only) / after (top of alpha)
