"""W6 geo red-team hooks (research/v2/W6-location.md §3): small-country pump, VPN spoof, DP spurious row.

Each attack is documented in redteam/REPORT.md. Synthetic world stays for dense stress; the same
attacks also run on the committed Wikimedia DP snapshot (real recorded counts).
"""

from __future__ import annotations

from dataclasses import replace

from popindex.geo import region_scores
from popindex.index import rank
from popindex.types_v2 import LocatedObservation

from tests.acceptance_v2.conftest import (
    END,
    REAL_END,
    REAL_START,
    START,
    load_real_wikipedia_geo,
    make_located,
)


def test_vpn_geo_spoof_only_moves_spoofed_country():
    """Attack: shift one person's FR attention into US (VPN exit). Global v1 path is out of scope;
    within the location lens, only regions containing the destination can rise.
    """
    located = make_located()
    target = rank(region_scores(located, {"FR"}, START, END))[10]
    spoofed = []
    for o in located:
        if o.person_id == target and o.location == "FR" and o.source == "wiki_geo_syn":
            spoofed.append(replace(o, location="US"))
        else:
            spoofed.append(o)
    base_fr = region_scores(located, {"FR"}, START, END)[target]
    after_fr = region_scores(spoofed, {"FR"}, START, END).get(target, 0.0)
    base_us = region_scores(located, {"US"}, START, END)[target]
    after_us = region_scores(spoofed, {"US"}, START, END)[target]
    assert after_fr <= base_fr + 1e-12
    assert after_us >= base_us - 1e-12
    # Headline-style World region (all countries) is partition-invariant: same total mass.
    world = {"FR", "DE", "IT", "US"}
    assert abs(
        region_scores(located, world, START, END)[target]
        - region_scores(spoofed, world, START, END)[target]
    ) < 1e-9


def test_vpn_geo_spoof_real_wikipedia():
    located = load_real_wikipedia_geo()
    fr_order = rank(region_scores(located, {"FR"}, REAL_START, REAL_END))
    target = fr_order[min(10, len(fr_order) - 1)]
    spoofed = [
        replace(o, location="US")
        if o.person_id == target and o.location == "FR"
        else o
        for o in located
    ]
    world = {"FR", "DE", "IT", "US"}
    assert abs(
        region_scores(located, world, REAL_START, REAL_END)[target]
        - region_scores(spoofed, world, REAL_START, REAL_END)[target]
    ) < 1e-9
    assert region_scores(spoofed, {"FR"}, REAL_START, REAL_END).get(target, 0.0) <= region_scores(
        located, {"FR"}, REAL_START, REAL_END
    ).get(target, 0.0) + 1e-12


def test_small_country_pump_bounded_in_larger_region():
    """Attack: dump fake attention into a one-country slice; larger region gain equals same dump elsewhere."""
    located = make_located()
    target = rank(region_scores(located, {"FR"}, START, END))[15]
    bump = 1e12

    def with_bump(country: str):
        out = list(located)
        for d in sorted({o.date for o in located}):
            for s in sorted({o.source for o in located}):
                out.append(LocatedObservation(target, s, d, bump, country))
        return out

    big = {"FR", "DE", "IT", "US"}
    base = region_scores(located, big, START, END)[target]
    g_fr = region_scores(with_bump("FR"), big, START, END)[target] - base
    g_it = region_scores(with_bump("IT"), big, START, END)[target] - base
    assert abs(g_fr - g_it) < 1e-9
    assert rank(region_scores(with_bump("FR"), {"FR"}, START, END))[0] == target


def test_small_country_pump_real_wikipedia():
    located = load_real_wikipedia_geo()
    target = rank(region_scores(located, {"FR"}, REAL_START, REAL_END))[
        min(15, len(rank(region_scores(located, {"FR"}, REAL_START, REAL_END))) - 1)
    ]
    bump = 1e12

    def with_bump(country: str):
        out = list(located)
        for d in sorted({o.date for o in located}):
            out.append(LocatedObservation(target, "wikipedia_geo", d, bump, country))
        return out

    big = {"FR", "DE", "IT", "US"}
    base = region_scores(located, big, REAL_START, REAL_END)[target]
    assert abs(
        region_scores(with_bump("FR"), big, REAL_START, REAL_END)[target]
        - base
        - (region_scores(with_bump("IT"), big, REAL_START, REAL_END)[target] - base)
    ) < 1e-9


def test_dp_spurious_row_injection_bounded():
    """Attack: inject a DP-noise-sized spurious row (~tens of views) for a missing person-country.

    Wikimedia 95% error for lower-risk countries is about ±36 (research [S1]); a +50 spurious
    row must not crown a previously absent person #1 in a busy country day.
    """
    located = make_located()
    # Pick someone mid-pack in DE and add a tiny FR-only blip on one source/day.
    de_order = rank(region_scores(located, {"DE"}, START, END))
    target = de_order[20]
    day = START
    spiked = list(located) + [
        LocatedObservation(target, "wiki_geo_syn", day, 50.0, "FR"),
    ]
    fr_order = rank(region_scores(spiked, {"FR"}, START, END))
    assert fr_order.index(target) > 0


def test_dp_spurious_row_injection_real_wikipedia():
    """+50 spurious FR views cannot crown someone who had no FR row on the recorded day."""
    located = load_real_wikipedia_geo()
    day = REAL_START
    day_obs = [o for o in located if o.date == day]
    fr_people = {o.person_id for o in day_obs if o.location == "FR"}
    # Someone present in DE that day but absent from FR.
    de_only = sorted({o.person_id for o in day_obs if o.location == "DE"} - fr_people)
    assert de_only
    target = de_only[0]
    spiked = list(located) + [
        LocatedObservation(target, "wikipedia_geo", day, 50.0, "FR"),
    ]
    fr_order = rank(region_scores(spiked, {"FR"}, day, day))
    assert fr_order[0] != target
