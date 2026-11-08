"""W6 geo red-team hooks (research/v2/W6-location.md §3): small-country pump, VPN spoof, DP spurious row.

Each attack is documented in redteam/REPORT.md. Tests use the synthetic located world so they
stay offline and fast.
"""

from __future__ import annotations

from dataclasses import replace

from popindex.geo import region_scores
from popindex.index import rank
from popindex.types_v2 import LocatedObservation

from tests.acceptance_v2.conftest import END, START, make_located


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
