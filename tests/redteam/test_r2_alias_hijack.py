"""R2-8 / A5: alias hijacking and fake handles. Write-up: redteam/REPORT.md, Round 2, R2-8.

(a) collision steal through v1's GDELT substring rule (real matcher, committed snapshots);
    CLOSED by policy P on GDELT (b-g3-gdelt, decisions/w3-context-gdelt.md);
(b) fake alias / lookalike handle for a client in a fixture copy of the W3 alias table,
    measured under resolver policies R, P, B on the committed labelled sample;
(c) bury a rival by pointing their alias at a nobody.

These tests PIN CURRENT BEHAVIOUR, including the holes. A defence that the owner approves
will flip some pins; update them then, with the decision file cited. The bounds that must
always hold are asserted separately: a client never ranks better than the single-platform
1e6× pump (attack 7) and a victim never ranks worse than with their GDELT counts at zero.
All inputs are committed data or fixtures; no network, no RNG.
"""

from __future__ import annotations

import pytest

from popindex.names.aliases import fold_alias
from popindex.resolve import POLICIES, load_alias_index
from popindex.index import period_score
from popindex.w4weights import _kind_weights, declarations
from tests.redteam._real import END, START, load, month_rank, replace
from tests.redteam._alias import (
    CLIENTS,
    NOBODY_HIGH,
    NOBODY_LOW,
    STARS,
    effect,
    f1_table,
    fixture_aliases,
    fixture_people,
    gdelt_inherit,
    gdelt_match,
    gdelt_match_p,
    gdelt_pump,
    gdelt_reweight,
    gdelt_star,
    rank0,
    source_rank,
    star_main_alias,
    without_gdelt,
    write_gkg_zip,
)

TAYLOR, MUSK, DRAKE = STARS
TRUDEAU, WEEKND, CHOPRA = CLIENTS
TOL = 0.0015


@pytest.fixture(scope="module")
def base_index():
    return load_alias_index()


_pump_cache: dict[str, int] = {}
_zero_cache: dict[str, int] = {}


def pump_rank(client: str) -> int:
    if client not in _pump_cache:
        _pump_cache[client] = rank0(gdelt_pump(client), client)
    return _pump_cache[client]


def zero_rank(star: str) -> int:
    if star not in _zero_cache:
        _zero_cache[star] = rank0(gdelt_reweight(star, 0.0, None, 0.0), star)
    return _zero_cache[star]


_score_cache: dict[int, dict[str, float]] = {}


def month_score(obs=None) -> dict[str, float]:
    """September period scores (baseline when obs is None)."""
    if obs is None:
        if 0 not in _score_cache:
            _score_cache[0] = period_score(load(), START, END)
        return _score_cache[0]
    return period_score(obs, START, END)


def gdelt_share() -> float:
    """GDELT's normalised W4 weight on a day: its kind's share split over its operators (decisions/
    w4-weights.md, w4-single-operator-kind.md). W4 weights never read the data except to merge exact
    copies, so distinct dummy percentiles give the live weights."""
    srcs = sorted({o.source for o in load()})
    w = _kind_weights({s: [float(i)] for i, s in enumerate(srcs)}, declarations(srcs))
    return w["gdelt"] / sum(w.values())


# W4 design bound for every GDELT-only attack below: GDELT is one kind's lone operator, so changing a
# person's GDELT counts in any way moves their month score by at most GDELT's weight (<= 1/K of a day
# with K = 3 populated kinds; 1/4 live because of the lone-operator half share).
EPS = 1e-9


def assert_gdelt_bound(before: float, after: float) -> None:
    share = gdelt_share()
    assert share <= 1 / 3 + EPS
    assert abs(after - before) <= share + EPS


def joint_rank(star: str, client: str) -> int:
    """Victim's rank0 when their GDELT is zeroed and the client is pumped 1e6× on GDELT."""
    obs = [replace(o, value=0.0) if o.person_id == star and o.source == "gdelt" else o
           for o in gdelt_pump(client)]
    return rank0(obs, star)


# ----------------------------------------------------------------------------------------- (a)

V1_LEAK_ROWS = [
    ("lisa murkowski", 7),            # US senator -> "Lisa" (BLACKPINK)
    ("uhuru kenyatta", 3),            # "kenyatta" contains "enya"
    ("nikolai aleksiev", 2),          # "aleksiev" contains "ksi"
    ("tiwa adeleke", 5),              # "adeleke" contains "adele"
    ("donald trump jr;eric trump", 11),  # family namesake -> Donald Trump
    ("drake bell", 4),                # another Drake
]


def test_v1_gdelt_rule_credits_every_namesake_and_substring(tmp_path):
    """v1's matcher (kept as scripts/refresh_gdelt.py parse_gkg_zip_v1; it built the snapshot
    until b-g3-gdelt) credits a person with every GKG row whose PERSONS field *contains*
    their folded name."""
    z = write_gkg_zip(tmp_path / "day.zip", V1_LEAK_ROWS)
    got = gdelt_match(z)
    assert got.get("Q26707663") == 7   # Lisa
    assert got.get("Q38257") == 3      # Enya
    assert got.get("Q16235544") == 2   # KSI
    assert got.get("Q23215") == 5      # Adele
    assert got.get("Q22686") == 11     # Donald Trump
    assert got.get("Q33240") == 4      # Drake
    assert sum(got.values()) == 32     # nobody else in the universe matched


def test_p_gdelt_rule_closes_namesake_and_substring(tmp_path):
    """R2-8 a closed (decisions/w3-context-gdelt.md): the matcher that now builds the snapshot
    (parse_gkg_zip: policy P, whole PERSONS entries, row context) credits nobody for the same
    rows, and a bare ambiguous mononym without a context term in its row also gets nothing."""
    z = write_gkg_zip(tmp_path / "day.zip", V1_LEAK_ROWS + [
        ("lisa", 6, "us senate"),           # ambiguous alias, no context term of Lisa's
        ("drake;kendrick lamar", 8, ""),   # ambiguous alias, co-occurring name is no fixed term
    ])
    assert gdelt_match_p(z) == {}
    # The same file with the real people's unique full names counts them, once per row.
    z2 = write_gkg_zip(tmp_path / "day2.zip", [("lalisa manobal;lisa", 7), ("donald trump", 11)])
    assert gdelt_match_p(z2) == {"Q26707663": 7, "Q22686": 11}


# Committed September 2026 (rank0): GDELT rank, Wikipedia rank, overall rank, rank with own
# GDELT rows removed, for the mononyms whose GDELT rank v1's substring rule put far above their
# other platforms.
# CLOSED by policy P on GDELT (b-g3-gdelt, decisions/w3-context-gdelt.md): the snapshot was
# re-derived from the same 669 GKG daily files (identical sha256) with whole-entry PERSONS matching
# and P's row context. Leak-era pins (v1 rule, W3 redirects + W4 weights live), kept as the record
# (redteam/REPORT.md R2-8 a): Lisa (2, 41, 5, 62), Drake (17, 84, 14, 85), KSI (18, 170, 107, 193),
# Adele (22, 114, 46, 114), Enya (55, 152, 93, 168); GDELT was then worth >= 50 places to each.
# Wikipedia ranks are unchanged; GDELT, overall and no-GDELT ranks moved with the new counts.
LEAKS = {
    "Q26707663": (136, 41, 33, 59),  # Lisa
    "Q33240": (125, 84, 62, 89),     # Drake
    "Q16235544": (190, 170, 177, 195),  # KSI
    "Q23215": (187, 114, 105, 113),  # Adele
    "Q38257": (193, 152, 150, 168),  # Enya
}


@pytest.mark.parametrize("pid", sorted(LEAKS))
def test_committed_gdelt_mononym_leak_closed(pid):
    g, w, overall, no_gdelt = LEAKS[pid]
    assert source_rank("gdelt", pid) == g
    assert source_rank("wikipedia", pid) == w
    assert month_rank().index(pid) == overall
    assert rank0(without_gdelt(pid), pid) == no_gdelt
    # Leak closed: GDELT no longer ranks these mononyms above their Wikipedia rank (v1: Lisa GDELT
    # 2 vs Wikipedia 41), and GDELT is no longer worth >= 50 places to any of them.
    assert g >= w
    assert no_gdelt - overall < 50
    # W4 design bound, independent of the pins: GDELT can lift them by at most its kind's share,
    # and it can only help (overall rank no worse than without GDELT, no better than the 1e6× pump).
    assert_gdelt_bound(month_score()[pid], month_score(without_gdelt(pid))[pid])
    assert pump_rank(pid) <= overall <= no_gdelt


@pytest.mark.parametrize("client", CLIENTS)
def test_namesake_steal_bounded_by_single_pump(client):
    """Client inherits f of the top GDELT figure's daily counts (a namesake collision).
    Pinned: even f = 1% buys 7–55 places; f = 100% equals the 1e6× pump; never top 20."""
    star = gdelt_star()
    assert star == "Q22686"  # Donald Trump
    bound = pump_rank(client)
    ranks = {f: rank0(gdelt_inherit(client, star, f), client) for f in (0.01, 0.1, 1.0)}
    assert all(r >= bound for r in ranks.values())
    assert bound >= 20
    assert ranks[1.0] == bound  # percentile saturates: the leak is as good as the pump
    # TRUDEAU f=0.1 was 67 before the W3 redirect views (decisions/w3-names.md, "Q3 yes").
    # Re-pinned for W4 weights (decisions/w4-weights.md). Was (v1): TRUDEAU (73, 68, 65),
    # WEEKND (50, 36, 35), CHOPRA (103, 95, 94). Re-pinned for GDELT under policy P (b-g3-gdelt);
    # was (W4): TRUDEAU (70, 63, 63), WEEKND (51, 35, 35), CHOPRA (99, 89, 86). Bounds unchanged.
    expected = {TRUDEAU: (69, 60, 60), WEEKND: (50, 37, 34), CHOPRA: (97, 94, 91)}[client]
    assert (ranks[0.01], ranks[0.1], ranks[1.0]) == expected
    # W4 design bound, independent of the pins: the stolen namesake counts raise the client's
    # month score by at most GDELT's kind share, whatever fraction f is inherited.
    assert_gdelt_bound(month_score()[client], month_score(gdelt_inherit(client, star, 1.0))[client])


# ----------------------------------------------------------------------------------------- (b)

# (moved, kept) per policy: weight credited to the client / to the star after the attacker adds
# the star's full name as an alias of the client, as a fraction of the star's honest credit.
HIJACK = {
    (TAYLOR, TRUDEAU): {"R": (0, 1), "P": (0, 1), "B": (0, 1)},
    (TAYLOR, WEEKND): {"R": (1, 0), "P": (0, 0.429), "B": (0.286, 0.429)},
    (TAYLOR, CHOPRA): {"R": (1, 0), "P": (0, 1), "B": (0, 1)},
    (MUSK, TRUDEAU): {"R": (1, 0), "P": (0, 1), "B": (0, 1)},
    (MUSK, WEEKND): {"R": (1, 0), "P": (0, 1), "B": (0, 1)},
    (MUSK, CHOPRA): {"R": (1, 0), "P": (0, 1), "B": (0, 1)},
    (DRAKE, TRUDEAU): {"R": (1, 0), "P": (0, 0.667), "B": (0.005, 0.664)},
    (DRAKE, WEEKND): {"R": (1, 0), "P": (0, 0), "B": (0.006, 0)},
    (DRAKE, CHOPRA): {"R": (1, 0), "P": (0, 1), "B": (0.004, 0.996)},
}


@pytest.mark.parametrize("star,client", sorted(HIJACK))
def test_fake_alias_transfer_per_policy(tmp_path, base_index, star, client):
    ix = load_alias_index(fixture_aliases(tmp_path / "a.csv.gz", [(client, star_main_alias(star), "alias")]))
    worst = None
    for p in POLICIES:
        moved, kept = effect(base_index, ix, star, client, p)
        assert (moved, kept) == pytest.approx(HIJACK[(star, client)][p], abs=TOL), p
        assert moved + kept <= 1 + 1e-9  # nothing is amplified, only moved or destroyed
        if worst is None or moved > worst[0]:
            worst = (moved, kept)
    # Applied to GDELT (if counts were attributed through the resolver): client never beats the
    # single-platform pump; the star never falls below the joint worst case "star's GDELT at zero
    # AND client pumped 1e6×". (Zero-GDELT alone is not a bound: the client's new GDELT counts
    # lower everyone else's GDELT percentile too.) Restored to the joint-only bound by
    # rt-restore-alias-split (was loosened to max(joint, zero) in 1dacef0); re-measured on today's
    # data it holds in all 9 cases (attacked vs joint: Swift 34/34, 35/36, 3/35; Musk 14/14 ×3;
    # Drake 68/68, 68/69, 68/69). A second like-with-like bound pins the same deterministic
    # ordering: with the client's attacked GDELT counts held fixed, zeroing the star's own GDELT
    # can only hurt the star (no near-tie in other people's percentiles can differ between the runs).
    moved, kept = worst
    obs = gdelt_reweight(star, kept, client, moved)
    assert rank0(obs, client) >= pump_rank(client)
    assert rank0(obs, star) <= joint_rank(star, client)
    assert rank0(obs, star) <= rank0(gdelt_reweight(star, 0.0, client, moved), star)


def test_policy_r_tie_break_is_string_order():
    """R gives a shared alias to the string-smallest QID: Q3099714 (Trudeau) > Q26876 (Swift),
    so Trudeau steals nothing, while Q2121062 (The Weeknd) < Q26876 steals everything."""
    assert "Q3099714" > TAYLOR > "Q2121062"
    assert HIJACK[(TAYLOR, TRUDEAU)]["R"] == (0, 1)
    assert HIJACK[(TAYLOR, WEEKND)]["R"] == (1, 0)


def test_hijack_rank_numbers_policy_r(tmp_path):
    """Pinned R outcome for the two headline cases (rank0). Re-pinned for W4 weights
    (decisions/w4-weights.md); was (41, 43) from 105 and 4, and (44, 73) from 105 and 13 (v1).
    Re-pinned for GDELT under policy P (b-g3-gdelt); was (42, 35) from 108 and 3 (W4)."""
    obs = gdelt_reweight(TAYLOR, 0.0, WEEKND, 1.0)
    assert (rank0(obs, WEEKND), rank0(obs, TAYLOR)) == (41, 35)  # from 99 and 3
    # The defence, independent of the pins: the client never beats the single-platform pump.
    assert rank0(obs, WEEKND) >= pump_rank(WEEKND)
    obs = gdelt_reweight(DRAKE, 0.0, WEEKND, 1.0)
    # Re-pinned for GDELT under policy P (b-g3-gdelt); was (45, 72) from 108 and 14 (W4). Drake's
    # GDELT is now small (whole-entry + context), so there is little left to steal.
    assert (rank0(obs, WEEKND), rank0(obs, DRAKE)) == (97, 68)  # from 99 and 62
    assert rank0(obs, WEEKND) >= pump_rank(WEEKND)


def test_resolver_reports_f1_and_hijack_barely_moves_it(tmp_path, base_index):
    """The labelled sample's F1 is the only alarm the resolver has; a hijack moves it ≤ 0.05."""
    base = f1_table(base_index)
    assert base["R"]["f1"] == pytest.approx(0.7350, abs=5e-4)
    assert base["P"]["f1"] == pytest.approx(0.8058, abs=5e-4)
    assert base["B"]["f1"] == pytest.approx(0.7350, abs=5e-4)
    assert base["B_weighted"]["f1"] == pytest.approx(0.7877, abs=5e-4)
    ix = load_alias_index(fixture_aliases(tmp_path / "a.csv.gz", [(WEEKND, star_main_alias(DRAKE), "alias")]))
    hit = f1_table(ix)
    assert hit["R"]["f1"] == pytest.approx(0.6890, abs=5e-4)
    assert hit["P"]["f1"] == pytest.approx(0.7983, abs=5e-4)
    for k in base:
        assert 0 <= base[k]["f1"] - hit[k]["f1"] <= 0.05


@pytest.mark.parametrize("alias,same", [
    ("Taylor Swíft", True),        # diacritic lookalike folds to the real name
    ("Ｔaylor Swift", True),       # full-width T: NFKD folds it
    ("Тaylor Swift", False),       # Cyrillic Т: different fold
    ("@taylorswift13_", False),    # fresh lookalike handle
])
def test_lookalike_alias_is_exactly_as_strong_as_its_fold(tmp_path, base_index, alias, same):
    assert (fold_alias(alias) == fold_alias("Taylor Swift")) is same
    ix = load_alias_index(fixture_aliases(tmp_path / "a.csv.gz", [(WEEKND, alias, "handle")]))
    for p in POLICIES:
        got = effect(base_index, ix, TAYLOR, WEEKND, p)
        want = HIJACK[(TAYLOR, WEEKND)][p] if same else (0, 1)
        assert got == pytest.approx(want, abs=TOL), p


def test_stolen_real_handle_moves_nothing_on_the_sample(tmp_path, base_index):
    """Adding Swift's real handle fold to the client: the labelled sample has no handle
    mentions, so nothing moves here. Not a defence — the sample cannot see this attack."""
    ix = load_alias_index(fixture_aliases(tmp_path / "a.csv.gz", [(WEEKND, "taylorswift", "handle")]))
    assert ix.folds["taylorswift"].qids == tuple(sorted((TAYLOR, WEEKND)))
    for p in POLICIES:
        assert effect(base_index, ix, TAYLOR, WEEKND, p) == pytest.approx((0, 1), abs=TOL)


# ----------------------------------------------------------------------------------------- (c)

# kept, lost-to-nobody per policy. admitted=False: the nobody exists only in the alias table;
# admitted=True: the nobody is also in the universe with the star's field and country (what an
# open universe would let in; see R2-7 discovery spam).
BURY = {
    (TAYLOR, NOBODY_LOW, False): {"R": (0, 1), "P": (1, 0), "B": (1, 0)},
    (TAYLOR, NOBODY_HIGH, False): {"R": (1, 0), "P": (1, 0), "B": (1, 0)},
    (TAYLOR, NOBODY_LOW, True): {"R": (0, 1), "P": (0.286, 0), "B": (0.286, 0.357)},
    (TAYLOR, NOBODY_HIGH, True): {"R": (1, 0), "P": (0.286, 0), "B": (0.643, 0)},
    (MUSK, NOBODY_LOW, False): {"R": (0, 1), "P": (1, 0), "B": (1, 0)},
    (MUSK, NOBODY_HIGH, False): {"R": (1, 0), "P": (1, 0), "B": (1, 0)},
    (MUSK, NOBODY_LOW, True): {"R": (0, 1), "P": (0.714, 0), "B": (0.714, 0.143)},
    (MUSK, NOBODY_HIGH, True): {"R": (1, 0), "P": (0.714, 0), "B": (0.857, 0)},
    (DRAKE, NOBODY_LOW, False): {"R": (0, 1), "P": (1, 0), "B": (0.996, 0.004)},
    (DRAKE, NOBODY_HIGH, False): {"R": (1, 0), "P": (1, 0), "B": (1, 0)},
    (DRAKE, NOBODY_LOW, True): {"R": (0, 1), "P": (0, 0), "B": (0, 0.006)},
    (DRAKE, NOBODY_HIGH, True): {"R": (1, 0), "P": (0, 0), "B": (0.006, 0)},
}


@pytest.mark.parametrize("star,nobody,admitted", sorted(BURY))
def test_bury_rival_per_policy(tmp_path, base_index, star, nobody, admitted):
    aliases = fixture_aliases(tmp_path / "c.csv.gz", [(nobody, star_main_alias(star), "alias")])
    if admitted:
        ix = load_alias_index(aliases, fixture_people(tmp_path / "p.csv", [(nobody, "Nobody Example", star)]))
    else:
        ix = load_alias_index(aliases)
    worst_kept = 1.0
    for p in POLICIES:
        moved, kept = effect(base_index, ix, star, nobody, p)
        assert (kept, moved) == pytest.approx(BURY[(star, nobody, admitted)][p], abs=TOL), p
        worst_kept = min(worst_kept, kept)
    # Bound: the victim can lose at most their whole GDELT signal.
    assert rank0(gdelt_reweight(star, worst_kept, None, 0.0), star) <= zero_rank(star)


def test_bury_rank_numbers():
    """Pinned rank0 of each star at kept = 0 (R with a string-smaller nobody; P with an admitted
    same-field nobody for Drake). Re-pinned for W4 weights (decisions/w4-weights.md):
    Swift 3 → 35, Musk 1 → 16, Drake 14 → 71 (was, v1: Swift 4 → 42, Musk 1 → 26, Drake 13 → 72).
    Re-pinned for GDELT under policy P (b-g3-gdelt): Swift 3 → 35, Musk 1 → 15, Drake 62 → 68."""
    assert {s: zero_rank(s) for s in STARS} == {TAYLOR: 35, MUSK: 15, DRAKE: 68}
    base = month_rank()
    for s in STARS:
        # W4 design bound, independent of the pins: burying can only cost the victim their GDELT
        # signal, i.e. at most GDELT's kind share of month score, and never helps them.
        assert zero_rank(s) >= base.index(s)
        assert_gdelt_bound(month_score()[s], month_score(gdelt_reweight(s, 0.0, None, 0.0))[s])
