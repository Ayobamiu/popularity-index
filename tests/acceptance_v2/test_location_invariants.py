"""Frozen contract-v2: location scoring invariants (research/v2/W6-location.md §3).

Synthetic dense world (``located``) stress-tests split/relabel/pump. The same
invariants also run on the committed Wikimedia DP snapshot (``located_real``)
so the contract is not only exercised on fabricated numbers.
"""

from __future__ import annotations

import random
from dataclasses import replace
from datetime import date, timedelta

from popindex.geo import NOT_PUBLISHED, geo_registry, region_daily_scores, region_scores, sum_to_region
from popindex.index import period_score, rank
from popindex.sources import registry
from popindex.types_v2 import LocatedObservation
from popindex.validate import END as V1_END
from popindex.validate import START as V1_START

from .conftest import COUNTRIES, END, REAL_COUNTRIES, REAL_END, REAL_START, START


def _split_country(
    obs: list[LocatedObservation],
    country: str,
    left: str,
    right: str,
    seed: int,
) -> list[LocatedObservation]:
    """Rewrite ``country`` into ``left``/``right`` with an exact count partition.

    Uses ``part + (value - part)`` so the two halves sum to ``value`` bit-exactly
    (``value * share + value * (1 - share)`` is not always exact in float).
    """
    rng = random.Random(seed)
    out: list[LocatedObservation] = []
    for o in obs:
        if o.location != country:
            out.append(o)
            continue
        part = o.value * rng.random()
        out.append(replace(o, location=left, value=part))
        out.append(replace(o, location=right, value=o.value - part))
    return out


def test_split_invariance(located):
    """Rewriting country XX into two codes with a random split of each count leaves the region score identical."""
    region = {"FR", "DE"}
    base = region_scores(located, region, START, END)
    split = _split_country(located, "FR", "XA", "XB", seed=0)
    after = region_scores(split, {"XA", "XB", "DE"}, START, END)
    assert after == base


def test_split_invariance_real_wikipedia(located_real):
    """Same split invariant on recorded Wikimedia DP per-country rows."""
    region = {"FR", "DE"}
    base = region_scores(located_real, region, REAL_START, REAL_END)
    assert base
    split = _split_country(located_real, "FR", "XA", "XB", seed=1)
    assert region_scores(split, {"XA", "XB", "DE"}, REAL_START, REAL_END) == base


def test_relabel_invariance(located):
    """A consistent permutation of country codes leaves every region score unchanged."""
    perm = {"FR": "AA", "DE": "BB", "IT": "CC", "US": "DD"}
    relabelled = [replace(o, location=perm[o.location]) for o in located]
    for codes in (("FR", "DE"), ("IT",), ("FR", "DE", "IT", "US")):
        region = set(codes)
        mapped = {perm[c] for c in region}
        assert region_scores(located, region, START, END) == region_scores(
            relabelled, mapped, START, END
        )


def test_relabel_invariance_real_wikipedia(located_real):
    # Two-letter alpha codes only (LocatedObservation ISO contract); avoid real ISO codes.
    fake = [f"Z{chr(ord('A') + i)}" for i in range(len(REAL_COUNTRIES))]
    perm = {c: fake[i] for i, c in enumerate(REAL_COUNTRIES)}
    assert not (set(perm) & set(perm.values()))
    scoped = [o for o in located_real if o.location in perm]
    relabelled = [replace(o, location=perm[o.location]) for o in scoped]
    for codes in (("FR", "DE"), ("US",), tuple(REAL_COUNTRIES)):
        region = set(codes)
        mapped = {perm[c] for c in region}
        assert region_scores(scoped, region, REAL_START, REAL_END) == region_scores(
            relabelled, mapped, REAL_START, REAL_END
        )


def test_consistent_aggregate(located):
    """World from countries equals World from a precomputed sum (exact)."""
    world = set(COUNTRIES)
    via_countries = region_scores(located, world, START, END)
    collapsed = [replace(o, location="ZZ") for o in located]
    via_sum = region_scores(collapsed, {"ZZ"}, START, END)
    assert via_countries == via_sum


def test_consistent_aggregate_real_wikipedia(located_real):
    world = set(REAL_COUNTRIES)
    scoped = [o for o in located_real if o.location in world]
    via_countries = region_scores(scoped, world, REAL_START, REAL_END)
    collapsed = [replace(o, location="ZZ") for o in scoped]
    via_sum = region_scores(collapsed, {"ZZ"}, REAL_START, REAL_END)
    assert via_countries == via_sum
    assert via_countries


def test_v1_untouched_by_located_sources():
    """Located sources must not appear in the v1 registry; global scoring path unchanged."""
    names = set(registry())
    assert "wikipedia_geo" not in names
    assert "gdelt_geo" not in names
    obs = []
    for name in sorted(registry()):
        obs.extend(registry()[name].fetch(None, V1_START, V1_END))
    scores = period_score(obs, date(2026, 9, 1), date(2026, 9, 30))
    assert len(scores) > 100


def test_small_country_pump(located):
    """A huge pump in one country tops that slice; the same absolute fake counts elsewhere move a larger region no less."""
    fr_order = rank(region_scores(located, {"FR"}, START, END))
    target = fr_order[len(fr_order) // 2]
    bump = 1e12

    def add_bump(obs, country: str):
        out = list(obs)
        # One extra row per source per day so the absolute fake mass is identical across countries.
        days = sorted({o.date for o in obs})
        sources = sorted({o.source for o in obs})
        for d in days:
            for s in sources:
                out.append(LocatedObservation(target, s, d, bump, country))
        return out

    pumped_fr = add_bump(located, "FR")
    assert rank(region_scores(pumped_fr, {"FR"}, START, END))[0] == target

    big = {"FR", "DE", "IT", "US"}
    base_big = region_scores(located, big, START, END)[target]
    gain_fr = region_scores(pumped_fr, big, START, END)[target] - base_big
    gain_de = region_scores(add_bump(located, "DE"), big, START, END)[target] - base_big
    # Same absolute fake counts: region gains must match (no rotten-borough amplification).
    assert abs(gain_fr - gain_de) < 1e-9


def test_small_country_pump_real_wikipedia(located_real):
    fr_order = rank(region_scores(located_real, {"FR"}, REAL_START, REAL_END))
    assert len(fr_order) >= 3
    target = fr_order[len(fr_order) // 2]
    bump = 1e12

    def add_bump(country: str):
        out = list(located_real)
        for d in sorted({o.date for o in located_real}):
            out.append(LocatedObservation(target, "wikipedia_geo", d, bump, country))
        return out

    assert rank(region_scores(add_bump("FR"), {"FR"}, REAL_START, REAL_END))[0] == target
    big = {"FR", "DE", "IT", "US"}
    base = region_scores(located_real, big, REAL_START, REAL_END)[target]
    g_fr = region_scores(add_bump("FR"), big, REAL_START, REAL_END)[target] - base
    g_de = region_scores(add_bump("DE"), big, REAL_START, REAL_END)[target] - base
    assert abs(g_fr - g_de) < 1e-9


def test_unit_free_per_capita(located):
    """Per-capita scaling of one country changes nothing in that country's ranking."""
    base = rank(region_scores(located, {"FR"}, START, END))
    scaled = [replace(o, value=o.value / 67.0) if o.location == "FR" else o for o in located]
    assert rank(region_scores(scaled, {"FR"}, START, END)) == base


def test_unit_free_per_capita_real_wikipedia(located_real):
    base = rank(region_scores(located_real, {"FR"}, REAL_START, REAL_END))
    scaled = [
        replace(o, value=o.value / 67.0) if o.location == "FR" else o for o in located_real
    ]
    assert rank(region_scores(scaled, {"FR"}, REAL_START, REAL_END)) == base


def test_monthly_from_daily_for_regions(located):
    """Monthly-from-daily equals monthly-direct for every region."""
    region = {"FR", "DE"}
    direct = region_scores(located, region, START, END)
    daily = region_daily_scores(located, region)
    n = (END - START).days + 1
    via = {
        p: sum(days.get(START + timedelta(days=i), 0.0) for i in range(n)) / n
        for p, days in daily.items()
    }
    assert via == direct


def test_period_from_daily_real_wikipedia(located_real):
    """Period-from-daily equals period-direct on the recorded 3-day window."""
    region = {"FR", "DE"}
    direct = region_scores(located_real, region, REAL_START, REAL_END)
    daily = region_daily_scores(located_real, region, REAL_START, REAL_END)
    n = (REAL_END - REAL_START).days + 1
    via = {
        p: sum(days.get(REAL_START + timedelta(days=i), 0.0) for i in range(n)) / n
        for p, days in daily.items()
    }
    assert via == direct


def test_no_imputation_not_published(located):
    """A not-published country returns empty, not a GDELT-only ranking."""
    cn = next(iter(NOT_PUBLISHED))
    planted = located + [
        LocatedObservation("p00", "press_geo_syn", START, 1e9, cn),
        LocatedObservation("p01", "press_geo_syn", START, 1e6, cn),
    ]
    assert region_scores(planted, {cn}, START, END) == {}
    assert sum_to_region(planted, {cn})  # raw rows still sum; scoring gate refuses
    assert region_scores(planted, {"FR"}, START, END)


def test_no_imputation_not_published_real_sources(located_real):
    """Planted GDELT-geo + wiki rows for a not-published country still yield empty scores."""
    cn = "CN"
    assert cn in NOT_PUBLISHED
    gdelt = geo_registry()["gdelt_geo"].fetch(None, REAL_START, REAL_END)
    planted = list(located_real) + list(gdelt) + [
        LocatedObservation("Q26876", "gdelt_geo", REAL_START, 1e9, cn),
        LocatedObservation("Q615", "wikipedia_geo", REAL_START, 1e6, cn),
    ]
    assert region_scores(planted, {cn}, REAL_START, REAL_END) == {}
    assert sum_to_region(planted, {cn})
    assert region_scores(planted, {"FR"}, REAL_START, REAL_END)
