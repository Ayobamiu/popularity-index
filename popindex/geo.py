"""Per-country / region scoring lens (ROADMAP W6; research/v2/W6-location.md §3).

Sum-then-rank: for region R, ``v(s, d, p, R) = Σ_{c∈R} v(s, d, p, c)``, then the
unchanged v1 pipeline (``period_score`` / ``daily_scores``). Global v1 scores
are untouched — located sources live only in :func:`geo_registry`.

Wikimedia does not publish reader data for 16 countries on the Country and
Territory Protection List
(https://foundation.wikimedia.org/wiki/Legal:Country_and_Territory_Protection_List);
queries for those codes return empty rather than a GDELT-only ranking
(research §3 acceptance: *no imputation*).

Owner-approved geo-spoofing fixes (decisions/W6-geo-fixes.md, "Q1 a, Q2 a, Q3 c"):

* **Q1 (a) reader-signal gate.** Not-published countries' rows are dropped from
  mixed regions (``RU,FR`` scores exactly like ``FR``), and a region whose rows
  are all press (no reader rows) is refused as *press only* rather than ranked.
  The gate is presence-based (a source is there or not), never a tuned count.
* **Q2 (a) thin-country uncertainty.** :func:`region_rank_table` publishes the
  number of people ranked and a DP-noise rank interval beside every rank.
* **Q3 (c)** press-geo hardening is deferred: ``gdelt_geo`` still counts articles.
"""

from __future__ import annotations

import csv
import importlib
import math
import pkgutil
import random
from collections import defaultdict
from datetime import date
from pathlib import Path

from popindex.index import daily_scores, period_score, rank
from popindex.types import Observation
from popindex.types_v2 import LocatedObservation, LocatedSource

ROOT = Path(__file__).resolve().parents[1]
_FIPS_PATH = ROOT / "data" / "reference" / "fips_to_iso3166.csv"
_NAME_PATH = ROOT / "data" / "reference" / "country_name_to_iso3166.csv"

# ISO 3166-1 alpha-2 codes with no Wikimedia DP reader rows ("not published").
# Source: https://foundation.wikimedia.org/wiki/Legal:Country_and_Territory_Protection_List
# (research/v2/W6-location.md [S6]).
NOT_PUBLISHED: frozenset[str] = frozenset(
    {
        "AF",  # Afghanistan
        "BY",  # Belarus
        "CN",  # China
        "CU",  # Cuba
        "ER",  # Eritrea
        "HK",  # Hong Kong
        "IR",  # Iran
        "MO",  # Macao
        "MM",  # Myanmar
        "KP",  # North Korea
        "RU",  # Russia
        "SA",  # Saudi Arabia
        "SY",  # Syria
        "TM",  # Turkmenistan
        "VN",  # Vietnam
        "VE",  # Venezuela
    }
)

# Located sources that measure *press* (outlet country), not readers. A region whose
# only rows come from these is "press only" and is refused (decisions/W6-geo-fixes.md
# Q1 a). Every other located source (Wikimedia reader rows, or test sources) counts
# as reader signal.
PRESS_SOURCES: frozenset[str] = frozenset({"gdelt_geo"})

# Located sources whose counts carry Wikimedia's differential-privacy noise
# (decisions/W6-geo-fixes.md Q2 a).
DP_SOURCES: frozenset[str] = frozenset({"wikipedia_geo"})

# Wikimedia DP release floors and approximate 95% error half-widths by country risk tier
# (https://analytics.wikimedia.org/published/datasets/country_project_page/00_README.html;
# research/v2/W6-location.md [S1]): (release floor, 95% half-width).
DP_TIERS: tuple[tuple[float, float], ...] = (
    (1000.0, 352.5),  # higher risk
    (550.0, 176.5),  # medium risk
    (90.0, 35.7),  # lower risk
)

# Monte Carlo re-draws of DP noise for the published rank interval. These fix the
# precision of the interval estimate, not a scoring rule; the seed makes output reproducible.
INTERVAL_DRAWS = 50
INTERVAL_SEED = 0

_FIPS_TO_ISO: dict[str, str] | None = None
_NAME_TO_ISO: dict[str, str] | None = None


def _load_crosswalk() -> tuple[dict[str, str], dict[str, str]]:
    """Load FIPS→ISO and English-name→ISO tables (two committed files).

    ``fips_to_iso3166.csv`` holds only real FIPS 10-4 codes. Name aliases for
    TimelineSourceCountry series labels live in ``country_name_to_iso3166.csv``
    so the FIPS column is never stuffed with invented keys.
    """
    global _FIPS_TO_ISO, _NAME_TO_ISO
    if _FIPS_TO_ISO is not None and _NAME_TO_ISO is not None:
        return _FIPS_TO_ISO, _NAME_TO_ISO
    fips: dict[str, str] = {}
    names: dict[str, str] = {}
    with _FIPS_PATH.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            iso = row["iso3166"].strip().upper()
            code = row["fips"].strip().upper()
            name = row.get("name", "").strip()
            if len(code) == 2 and code.isalpha() and iso:
                fips[code] = iso
            if name and iso:
                names[_norm_name(name)] = iso
    with _NAME_PATH.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            iso = row["iso3166"].strip().upper()
            name = row["name"].strip()
            if name and iso:
                names[_norm_name(name)] = iso
    _FIPS_TO_ISO, _NAME_TO_ISO = fips, names
    return fips, names


def _norm_name(name: str) -> str:
    return "".join(ch for ch in name.casefold() if ch.isalnum())


def fips_to_iso(fips: str) -> str | None:
    """Map a GDELT FIPS 10-4 country code to ISO 3166-1 alpha-2.

    GDELT DOC ``sourcecountry:`` accepts FIPS codes
    (https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/). FIPS and ISO
    collide on some letters (FIPS ``GB`` = Gabon, ISO ``GB`` = United Kingdom),
    so callers must use this only for values known to be FIPS.
    """
    code = (fips or "").strip().upper()
    if len(code) != 2 or not code.isalpha():
        return None
    fips_map, _ = _load_crosswalk()
    return fips_map.get(code)


def name_to_iso(name: str) -> str | None:
    """Map an English country name (GDELT TimelineSourceCountry series label) to ISO."""
    raw = (name or "").strip()
    if not raw:
        return None
    _, names = _load_crosswalk()
    return names.get(_norm_name(raw))


def to_iso3166(code_or_name: str) -> str | None:
    """Resolve a user-facing country token to ISO 3166-1 alpha-2.

    Two-letter tokens are treated as **ISO** (CLI ``--country GB`` means the UK).
    Longer tokens are treated as English names. GDELT FIPS bytes must go through
    :func:`fips_to_iso` instead.
    """
    raw = (code_or_name or "").strip()
    if not raw:
        return None
    upper = raw.upper()
    if len(upper) == 2 and upper.isalpha():
        return upper
    return name_to_iso(raw)


def geo_registry() -> dict[str, LocatedSource]:
    """name → LocatedSource for every plugin under ``popindex.sources_geo``."""
    import popindex.sources_geo as pkg

    found: dict[str, LocatedSource] = {}
    for info in sorted(pkgutil.iter_modules(pkg.__path__), key=lambda m: m.name):
        if info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{pkg.__name__}.{info.name}")
        src = getattr(module, "SOURCE", None)
        if src is None or not callable(getattr(src, "fetch", None)) or not getattr(src, "name", None):
            continue
        if getattr(src, "location_scheme", None) != "ISO3166-1":
            raise ValueError(f"located source {src.name!r} must set location_scheme='ISO3166-1'")
        if src.name in found:
            raise ValueError(f"duplicate located source name {src.name!r}")
        found[src.name] = src
    return found


def scored_region(region: set[str]) -> set[str]:
    """Codes whose rows are actually summed for ``region``.

    Not-published countries are dropped (decisions/W6-geo-fixes.md Q1 a), so their
    press rows can never enter a mixed region: ``{RU, FR}`` scores exactly like ``{FR}``.
    """
    return {c.strip().upper() for c in region} - NOT_PUBLISHED


def sum_to_region(observations: list[LocatedObservation], region: set[str]) -> list[Observation]:
    """Sum located counts over ``region`` into ordinary v1 Observations (one per person/source/day).

    Raw summation over exactly the given codes (no gate); scoring goes through
    :func:`scored_region` and :func:`region_reader_status` first.
    """
    wanted = {c.strip().upper() for c in region}
    totals: dict[tuple[str, str, date], float] = defaultdict(float)
    for o in observations:
        if o.location not in wanted:
            continue
        totals[(o.person_id, o.source, o.date)] += float(o.value)
    out = [
        Observation(pid, source, day, value)
        for (pid, source, day), value in totals.items()
    ]
    out.sort(key=lambda o: (o.date, o.source, o.person_id))
    return out


def region_query_allowed(region: set[str], observations: list[LocatedObservation] | None = None) -> bool:
    """Whether a country/region query should return scores (else empty / 'no located data').

    Implements §3 *no imputation*: a region whose every member is on Wikimedia's
    not-published list returns empty rather than a GDELT-only ranking. Mixed
    regions that include at least one published country are allowed (their
    not-published members are dropped, see :func:`scored_region`). When
    ``observations`` are given, a region with no reader rows (press only) is also
    refused (decisions/W6-geo-fixes.md Q1 a).
    """
    codes = {c.strip().upper() for c in region}
    if not codes or not scored_region(codes):
        return False
    if observations is None:
        return True
    return region_reader_status(observations, codes) == "ok"


def region_reader_status(
    observations: list[LocatedObservation],
    region: set[str],
    start: date | None = None,
    end: date | None = None,
) -> str:
    """Label a region query (decisions/W6-geo-fixes.md Q1 a). Presence-based, no thresholds.

    * ``"not_published"``: every code is on Wikimedia's not-published list.
    * ``"no_data"``: no located rows at all for the scored codes in the window.
    * ``"press_only"``: rows exist but all come from press sources (``PRESS_SOURCES``);
      no Wikimedia reader rows, so the query is refused rather than ranked.
    * ``"ok"``: at least one reader row is present.
    """
    codes = scored_region(region)
    if not codes:
        return "not_published"
    sources = {
        o.source
        for o in observations
        if o.location in codes and (start is None or o.date >= start) and (end is None or o.date <= end)
    }
    if not sources:
        return "no_data"
    if sources <= PRESS_SOURCES:
        return "press_only"
    return "ok"


def region_daily_scores(
    observations: list[LocatedObservation],
    region: set[str],
    start: date | None = None,
    end: date | None = None,
) -> dict[str, dict[date, float]]:
    """Daily scores for ``region`` via sum-then-rank (v1 ``daily_scores`` on summed counts)."""
    if region_reader_status(observations, region, start, end) != "ok":
        return {}
    v1 = sum_to_region(observations, scored_region(region))
    if start is not None and end is not None:
        v1 = [o for o in v1 if start <= o.date <= end]
    return daily_scores(v1)


def region_scores(
    observations: list[LocatedObservation],
    region: set[str],
    start: date,
    end: date,
) -> dict[str, float]:
    """Period scores for ``region`` = v1 ``period_score`` on region-summed counts.

    Empty when the region is not published or press only (decisions/W6-geo-fixes.md Q1 a).
    """
    if region_reader_status(observations, region, start, end) != "ok":
        return {}
    v1 = sum_to_region(observations, scored_region(region))
    return period_score(v1, start, end)


def _dp_half_width(observations: list[LocatedObservation]) -> dict[str, float]:
    """Per-country 95% DP half-width, tier read off the smallest released DP row.

    Wikimedia releases a row only above its tier's floor, so a country whose smallest
    row is ≥ 1000 (≥ 550) is treated as higher (medium) risk. A lower-risk country
    with only large rows gets the wider half-width: the interval errs wide, never narrow.
    """
    smallest: dict[str, float] = {}
    for o in observations:
        if o.source in DP_SOURCES:
            smallest[o.location] = min(smallest.get(o.location, math.inf), float(o.value))
    out: dict[str, float] = {}
    for country, low in smallest.items():
        out[country] = DP_TIERS[-1][1]
        for floor, half in DP_TIERS:
            if low >= floor:
                out[country] = half
                break
    return out


def region_rank_intervals(
    observations: list[LocatedObservation],
    region: set[str],
    start: date,
    end: date,
    draws: int = INTERVAL_DRAWS,
    seed: int = INTERVAL_SEED,
) -> dict[str, tuple[int, int]]:
    """person_id → (best, worst) rank under re-drawn Wikimedia DP noise (decisions/W6-geo-fixes.md Q2 a).

    Each draw adds Gaussian noise with the README's 95% half-width for the row's
    country tier (σ = half-width / 1.96) to every DP-noised reader row (clipped at 0),
    then re-ranks the region. The interval is the central 95% of a person's ranks
    over the draws, widened to include the published rank. Press rows are not DP
    and stay fixed. Ranks are 1-based.
    """

    base = region_scores(observations, region, start, end)
    if not base:
        return {}
    base_rank = {p: i + 1 for i, p in enumerate(rank(base))}
    codes = scored_region(region)
    in_region = [o for o in observations if o.location in codes]
    half = _dp_half_width(in_region)
    rng = random.Random(seed)
    seen: dict[str, list[int]] = defaultdict(list)
    worst = len(base)
    for _ in range(max(0, draws)):
        noisy = [
            LocatedObservation(
                o.person_id,
                o.source,
                o.date,
                max(0.0, o.value + rng.gauss(0.0, half[o.location] / 1.96)),
                o.location,
            )
            if o.source in DP_SOURCES
            else o
            for o in in_region
        ]
        scores = region_scores(noisy, codes, start, end)
        order = rank(scores)
        worst = max(worst, len(order))
        pos = {p: i + 1 for i, p in enumerate(order)}
        for p in base_rank:
            seen[p].append(pos.get(p, len(order) + 1))
    out: dict[str, tuple[int, int]] = {}
    for p, r in base_rank.items():
        ranks = sorted(seen[p])
        if ranks:
            lo = ranks[int(math.floor(0.025 * (len(ranks) - 1)))]
            hi = ranks[int(math.ceil(0.975 * (len(ranks) - 1)))]
        else:
            lo = hi = r
        out[p] = (min(lo, r), max(hi, r))
    return out


def region_rank_table(
    observations: list[LocatedObservation],
    region: set[str],
    start: date,
    end: date,
    draws: int = INTERVAL_DRAWS,
    seed: int = INTERVAL_SEED,
) -> list[dict]:
    """Published per-country ranking (decisions/W6-geo-fixes.md Q2 a).

    One row per ranked person, best first: ``person_id``, ``score``, ``rank``,
    ``n_people`` (number of people ranked in the region) and ``rank_lo`` /
    ``rank_hi`` (DP-noise rank interval, see :func:`region_rank_intervals`).
    Empty when the region is refused (not published / press only).
    """

    scores = region_scores(observations, region, start, end)
    if not scores:
        return []
    intervals = region_rank_intervals(observations, region, start, end, draws, seed)
    n = len(scores)
    return [
        {
            "person_id": p,
            "score": scores[p],
            "rank": i + 1,
            "n_people": n,
            "rank_lo": intervals[p][0],
            "rank_hi": intervals[p][1],
        }
        for i, p in enumerate(rank(scores))
    ]


def load_located_observations(start: date, end: date, person_ids: list[str] | None = None) -> list[LocatedObservation]:
    """All geo_registry snapshots over ``[start, end]`` (no leading context)."""
    obs: list[LocatedObservation] = []
    for name in sorted(geo_registry()):
        obs.extend(geo_registry()[name].fetch(person_ids, start, end))
    return obs
