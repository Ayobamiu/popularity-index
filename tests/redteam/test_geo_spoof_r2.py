"""Red team R2-9 (A8): geo spoofing against the built per-country lens (popindex/geo.py).

All attacks run on the committed real snapshots ``wikipedia_geo`` (Wikimedia DP reader
country) and ``gdelt_geo`` (GKG-derived outlet country), 2026-09-15..17, through the
same ``region_scores`` code path ``popindex.queries`` uses for ``--country``/``--region``.
Write-ups: redteam/REPORT.md, section "Round 2: geo spoofing (R2-9 / A8)" (G4–G9).

Several assertions *record a successful attack* (the bound is "the attack works"); these
are labelled MEASURED-SUCCESS so a later fix flips them deliberately, not silently.

Owner decision decisions/W6-geo-fixes.md ("Q1 a, Q2 a, Q3 c"), built in b-geo-approved:
* Q1 (a) FIXED: the G8 tests now assert the attack is blocked (press-only countries refused,
  not-published press dropped from mixed regions). The attack itself is still replayed on the
  raw sum (``sum_to_region`` without the gate) so the record of what it did stays checked.
* Q2 (a) LABELLED: G5/G6 thin-country attacks still win the rank, but the published row now
  carries ``n_people`` and a DP-noise rank interval; tests assert those labels.
* Q3 (c) DEFERRED: G7 stays MEASURED-SUCCESS.
"""

from __future__ import annotations

import random
from datetime import date

import pytest

from popindex import queries
from popindex.geo import (
    NOT_PUBLISHED,
    geo_registry,
    region_query_allowed,
    region_rank_table,
    region_reader_status,
    region_scores,
    sum_to_region,
)
from popindex.index import period_score, rank
from popindex.types_v2 import LocatedObservation

S, E = date(2026, 9, 15), date(2026, 9, 17)
DAYS = [S, date(2026, 9, 16), E]
# Wikimedia DP release threshold observed in the committed snapshot (min published gbc).
RELEASE_FLOOR = 90.0
# Approx. 95% error half-width for lower-risk countries (research/v2/W6-location.md [S1]).
DP_HALF_WIDTH = 36.0


@pytest.fixture(scope="module")
def real():
    reg = geo_registry()
    wiki = reg["wikipedia_geo"].fetch(None, S, E)
    gd = reg["gdelt_geo"].fetch(None, S, E)
    assert wiki and gd, "committed geo snapshots must cover 2026-09-15..17"
    allo = wiki + gd
    world = {o.location for o in allo}
    # Targets are picked from the World order *as measured in R2-9* (raw sum over every
    # located country, before the Q1 (a) fix dropped not-published press from mixed
    # regions), so each attack keeps hitting the same person it was measured on.
    world_order = rank(period_score(sum_to_region(allo, world), S, E))
    return {"wiki": wiki, "gd": gd, "all": allo, "world": world, "world_order": world_order}


def _pos(obs, region, person):
    order = rank(region_scores(obs, region, S, E))
    return order.index(person) + 1 if person in order else None


def _row(obs, region, person):
    """The published (Q2 a) rank row for ``person`` in ``region``, or None."""
    return next((r for r in region_rank_table(obs, region, S, E) if r["person_id"] == person), None)


def _raw_pos(obs, region, person):
    """Rank on the raw region sum with no gate: what the attack achieved before Q1 (a)."""
    order = rank(period_score(sum_to_region(obs, region), S, E))
    return order.index(person) + 1 if person in order else None


def _rows(person, source, value, country):
    return [LocatedObservation(person, source, d, float(value), country) for d in DAYS]


# --- G4: VPN bot pump at share s of the target's own Wikipedia views --------------------


def test_geo_vpn_share_pump_world_gain_is_location_independent(real):
    """Adding s·views into US or into Iceland gives the *same* World-region score:
    routing traffic through a small country buys nothing outside that country."""
    allo, world = real["all"], real["world"]
    target = real["world_order"][50]
    total = sum(o.value for o in real["wiki"] if o.person_id == target)
    base_world = _pos(allo, world, target)
    gains = {}
    for s in (0.01, 0.05, 0.20):
        per_day = s * total / len(DAYS)
        via_us = allo + _rows(target, "wikipedia_geo", per_day, "US")
        via_is = allo + _rows(target, "wikipedia_geo", per_day, "IS")
        sc_us = region_scores(via_us, world, S, E)[target]
        sc_is = region_scores(via_is, world, S, E)[target]
        assert abs(sc_us - sc_is) < 1e-9
        gains[s] = base_world - _pos(via_us, world, target)
    # Measured on real data: +1 / +3 / +10 ranks (world #51). R2-9 bound: <= 3 at s <= 5%.
    assert gains[0.01] <= 1 and gains[0.05] <= 3
    assert gains[0.20] <= 12


def test_geo_vpn_pump_wikipedia_only_capped_by_press_in_big_countries(real):
    """A Wikipedia-only VPN pump of 100k views/day cannot buy the top of a large country:
    the country's GDELT press still counts (v1 per-source percentile combine)."""
    allo = real["all"]
    target = real["world_order"][150]
    pumped = {c: allo + _rows(target, "wikipedia_geo", 1e5, c) for c in ("US", "GB", "PL", "IS")}
    assert _pos(pumped["US"], {"US"}, target) > 50  # measured 58 (from 123)
    assert _pos(pumped["GB"], {"GB"}, target) > 40  # measured 47 (from 126)
    # MEASURED-SUCCESS: in thin countries the same pump takes #1.
    assert _pos(pumped["PL"], {"PL"}, target) == 1  # 71 people ranked
    assert _pos(pumped["IS"], {"IS"}, target) == 1  # 1 person ranked
    # Q2 (a) label: the published row says how thin the captured ranking is.
    assert _row(pumped["IS"], {"IS"}, target)["n_people"] == 2
    assert _row(pumped["PL"], {"PL"}, target)["n_people"] == 72
    us_row = _row(pumped["US"], {"US"}, target)
    assert us_row["n_people"] == 210 and us_row["rank_lo"] <= us_row["rank"] <= us_row["rank_hi"]
    # Combined with 10 spoofed press articles/day the US cap mostly disappears.
    both = pumped["US"] + _rows(target, "gdelt_geo", 10, "US")
    assert _pos(both, {"US"}, target) <= 25  # measured 20


# --- G5: DP release threshold / noise in small countries --------------------------------


def test_geo_release_floor_buys_number_one_in_tiny_country(real):
    """MEASURED-SUCCESS: just clearing Wikimedia's release floor (~90 views/day) for 3 days
    makes an unknown person #1 in Iceland, whose ranking otherwise holds one person."""
    wiki, allo = real["wiki"], real["all"]
    assert min(o.value for o in wiki) >= RELEASE_FLOOR
    target = real["world_order"][150]
    assert _pos(allo, {"IS"}, target) is None
    assert len(region_scores(allo, {"IS"}, S, E)) == 1
    assert _pos(allo + _rows(target, "wikipedia_geo", RELEASE_FLOOR, "IS"), {"IS"}, target) == 1
    # Q2 (a) label: the published #1 is "#1 of 2 people", not a bare #1.
    is_row = _row(allo + _rows(target, "wikipedia_geo", RELEASE_FLOOR, "IS"), {"IS"}, target)
    assert is_row["rank"] == 1 and is_row["n_people"] == 2
    # Same spend in the US moves the person only a few places.
    us_before = _pos(allo, {"US"}, target)
    us_after = _pos(allo + _rows(target, "wikipedia_geo", RELEASE_FLOOR, "US"), {"US"}, target)
    assert us_before - us_after <= 10  # measured 5


def test_geo_dp_noise_dominates_small_country_order(real):
    """Re-drawing DP-sized noise (±36) changes small-country rankings far more than large ones:
    a spoofer only needs to beat the noise there. Measures, does not defend."""
    wiki, gd = real["wiki"], real["gd"]
    rng = random.Random(7)
    noisy = [
        LocatedObservation(o.person_id, o.source, o.date, max(0.0, o.value + rng.uniform(-DP_HALF_WIDTH, DP_HALF_WIDTH)), o.location)
        for o in wiki
    ] + gd

    def tau(a, b):
        pa = {p: i for i, p in enumerate(a)}
        pb = {p: i for i, p in enumerate(b)}
        common = [p for p in a if p in pb]
        c = d = 0
        for i in range(len(common)):
            for j in range(i + 1, len(common)):
                s = (pa[common[i]] - pa[common[j]]) * (pb[common[i]] - pb[common[j]])
                c += s > 0
                d += s < 0
        return (c - d) / max(1, c + d)

    t = {
        c: tau(rank(region_scores(real["all"], {c}, S, E)), rank(region_scores(noisy, {c}, S, E)))
        for c in ("US", "PT")
    }
    assert t["US"] >= 0.98  # measured 0.994 (210 people)
    assert t["PT"] < 0.8  # measured 0.515 (17 people): order is mostly noise


def test_geo_dp_rank_interval_labels_noise_dominated_countries(real):
    """Q2 (a) LABELLED: the published DP-noise rank interval is wide where G6 showed the order
    is mostly noise (PT) and tight where it is not (US), and it covers the ranks an
    independent ±36 noise re-draw produces."""
    wiki, gd = real["wiki"], real["gd"]
    rng = random.Random(7)
    noisy = [
        LocatedObservation(o.person_id, o.source, o.date, max(0.0, o.value + rng.uniform(-DP_HALF_WIDTH, DP_HALF_WIDTH)), o.location)
        for o in wiki
    ] + gd
    stats = {}
    for c in ("US", "PT"):
        table = region_rank_table(real["all"], {c}, S, E)
        assert table and all(r["n_people"] == len(table) for r in table)
        assert all(r["rank_lo"] <= r["rank"] <= r["rank_hi"] for r in table)
        redraw = {p: i + 1 for i, p in enumerate(rank(region_scores(noisy, {c}, S, E)))}
        covered = sum(r["rank_lo"] <= redraw[r["person_id"]] <= r["rank_hi"] for r in table) / len(table)
        rel_width = sum(r["rank_hi"] - r["rank_lo"] for r in table) / len(table) / len(table)
        stats[c] = (covered, rel_width)
    assert stats["US"][0] >= 0.95  # measured 0.986
    assert stats["PT"][0] >= 0.75  # measured 0.82 (17 people)
    assert stats["PT"][1] > 10 * stats["US"][1]  # measured 0.33 vs 0.010 of the table
    # Deterministic: same inputs, same published intervals.
    assert region_rank_table(real["all"], {"PT"}, S, E) == region_rank_table(real["all"], {"PT"}, S, E)


# --- G6: GDELT source-country spoofing by a few outlets ---------------------------------


def test_geo_gdelt_outlet_spoof_moves_country_rank(real):
    """MEASURED-SUCCESS: a handful of articles/day from outlets geolocated to a country
    (GKG domain→country lookup) moves a mid-table person far up that country's ranking;
    gain saturates because Wikipedia readers still count."""
    allo = real["all"]
    target = real["world_order"][100]
    base = _pos(allo, {"US"}, target)
    pos = {n: _pos(allo + _rows(target, "gdelt_geo", n, "US"), {"US"}, target) for n in (3, 10, 100)}
    assert base >= 75  # measured 82
    assert pos[3] <= 65 and pos[10] <= 40  # measured 58 / 34
    assert pos[100] >= 12  # measured 19: one-source cap, not #1


def test_geo_gdelt_only_country_refused_as_press_only(real):
    """FIXED by decisions/W6-geo-fixes.md Q1 (a). R2-9 measured: countries with GDELT rows but
    no Wikimedia reader rows passed the code-list gate, so their ranking was GDELT-only and
    3 articles/day made an unknown person #1 in Luxembourg. Now such a country is refused and
    labelled "press only"."""
    wiki_c = {o.location for o in real["wiki"]}
    gd_only = {o.location for o in real["gd"]} - wiki_c
    surface = gd_only - NOT_PUBLISHED
    # The attack surface still exists in the data, and the code-list gate alone would pass it.
    assert "LU" in surface and len(surface) >= 30  # measured 34 countries
    assert all(region_query_allowed({c}) for c in surface)
    allo = real["all"]
    target = real["world_order"][200]
    poisoned = allo + _rows(target, "gdelt_geo", 3, "LU")
    assert _raw_pos(poisoned, {"LU"}, target) == 1  # the R2-9 attack, replayed without the gate
    # Defense: every press-only country is refused, poisoned or not.
    for c in surface:
        assert region_reader_status(allo, {c}, S, E) == "press_only"
        assert region_scores(allo, {c}, S, E) == {}
    assert region_reader_status(poisoned, {"LU"}, S, E) == "press_only"
    assert not region_query_allowed({"LU"}, poisoned)
    assert region_scores(poisoned, {"LU"}, S, E) == {}
    assert region_rank_table(poisoned, {"LU"}, S, E) == []
    assert _pos(poisoned, {"LU"}, target) is None
    # The query layer refuses with a "press only" label instead of a ranking.
    with pytest.raises(ValueError, match="press only"):
        queries.scores_for_period(S, E, region={"LU"})
    # A published country with reader rows is unaffected by the gate.
    assert region_reader_status(allo, {"FR"}, S, E) == "ok"


def test_geo_not_published_country_press_dropped_from_mixed_region(real):
    """FIXED by decisions/W6-geo-fixes.md Q1 (a). R2-9 measured: {RU} alone was refused but
    {RU, FR} was allowed and summed RU outlet rows, so 10 spoofed 'Russian press'
    articles/day lifted FR #101 to #5 in the region. Now not-published countries' rows are
    dropped from mixed regions: {RU, FR} scores exactly like {FR}."""
    allo = real["all"]
    assert "RU" in NOT_PUBLISHED and not region_query_allowed({"RU"})
    assert region_query_allowed({"RU", "FR"})  # mixed region still answered
    target = rank(region_scores(allo, {"FR"}, S, E))[100]
    poisoned = allo + _rows(target, "gdelt_geo", 10, "RU")
    # The R2-9 attack, replayed on the raw sum without the fix: #102 -> #5.
    assert _raw_pos(allo, {"RU", "FR"}, target) > 90
    assert _raw_pos(poisoned, {"RU", "FR"}, target) <= 10
    # Defense: RU rows never enter; the mixed region equals FR alone, poisoned or not.
    fr = region_scores(allo, {"FR"}, S, E)
    assert region_scores(allo, {"RU", "FR"}, S, E) == fr
    assert region_scores(poisoned, {"RU", "FR"}, S, E) == fr
    assert _pos(poisoned, {"RU", "FR"}, target) == _pos(allo, {"FR"}, target) == 101
    assert queries.scores_for_period(S, E, region={"RU", "FR"}) == queries.scores_for_period(S, E, region={"FR"})


def test_geo_press_only_country_press_still_counts_in_mixed_published_region(real):
    """MEASURED-SUCCESS, residual (not covered by decisions/W6-geo-fixes.md Q1 a, which drops
    rows only for *not-published* countries and refuses only whole press-only queries): {LU}
    is refused as press only, but {LU, FR} is answered and LU outlet rows are summed into it,
    so 10 spoofed LU articles/day lift FR #101 to #4. Closing this needs a new owner decision."""
    allo = real["all"]
    target = rank(region_scores(allo, {"FR"}, S, E))[100]
    poisoned = allo + _rows(target, "gdelt_geo", 10, "LU")
    assert region_scores(poisoned, {"LU"}, S, E) == {}  # Q1 (a) holds for LU alone
    assert _pos(allo, {"LU", "FR"}, target) > 90  # measured 101
    assert _pos(poisoned, {"LU", "FR"}, target) <= 10  # measured 4


# --- G7: country pump leaking into the global (headline) index --------------------------


def test_geo_poisoned_located_sources_do_not_touch_global_index(real, monkeypatch):
    """Defense holds: the global index reads only popindex.sources; massive poisoning of both
    located sources changes country answers but leaves global scores bit-identical."""
    target = real["world_order"][150]
    clean_global = queries.scores_for_period(S, E)
    reg = geo_registry()
    for name in ("wikipedia_geo", "gdelt_geo"):
        src = reg[name]
        orig = src.fetch

        def poisoned(person_ids, start, end, _orig=orig, _name=name):
            extra = [
                LocatedObservation(target, _name, d, 1e7, c)
                for d in DAYS
                if start <= d <= end
                for c in ("US", "IS", "LU")
            ]
            return _orig(person_ids, start, end) + extra

        monkeypatch.setattr(src, "fetch", poisoned)
    assert rank(queries.scores_for_period(S, E, region={"US"}))[0] == target  # poison is live
    assert queries.scores_for_period(S, E) == clean_global
