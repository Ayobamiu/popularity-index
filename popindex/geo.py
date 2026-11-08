"""Per-country / region scoring lens (ROADMAP W6; research/v2/W6-location.md §3).

Sum-then-rank: for region R, ``v(s, d, p, R) = Σ_{c∈R} v(s, d, p, c)``, then the
unchanged v1 pipeline (``period_score`` / ``daily_scores``). Global v1 scores
are untouched — located sources live only in :func:`geo_registry`.

Wikimedia does not publish reader data for 16 countries on the Country and
Territory Protection List
(https://foundation.wikimedia.org/wiki/Legal:Country_and_Territory_Protection_List);
queries for those codes return empty rather than a GDELT-only ranking
(research §3 acceptance: *no imputation*).
"""

from __future__ import annotations

import csv
import importlib
import pkgutil
from collections import defaultdict
from datetime import date
from pathlib import Path

from popindex.index import daily_scores, period_score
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


def sum_to_region(observations: list[LocatedObservation], region: set[str]) -> list[Observation]:
    """Sum located counts over ``region`` into ordinary v1 Observations (one per person/source/day)."""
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
    regions that include at least one published country are allowed.
    ``observations`` is accepted for call-site symmetry and ignored.
    """
    del observations  # gate is by code list, not by which rows happen to be loaded
    codes = {c.strip().upper() for c in region}
    if not codes:
        return False
    return bool(codes - NOT_PUBLISHED)


def region_daily_scores(
    observations: list[LocatedObservation],
    region: set[str],
    start: date | None = None,
    end: date | None = None,
) -> dict[str, dict[date, float]]:
    """Daily scores for ``region`` via sum-then-rank (v1 ``daily_scores`` on summed counts)."""
    if not region_query_allowed(region, observations):
        return {}
    v1 = sum_to_region(observations, region)
    if start is not None and end is not None:
        v1 = [o for o in v1 if start <= o.date <= end]
    return daily_scores(v1)


def region_scores(
    observations: list[LocatedObservation],
    region: set[str],
    start: date,
    end: date,
) -> dict[str, float]:
    """Period scores for ``region`` = v1 ``period_score`` on region-summed counts."""
    if not region_query_allowed(region, observations):
        return {}
    v1 = sum_to_region(observations, region)
    return period_score(v1, start, end)


def load_located_observations(start: date, end: date, person_ids: list[str] | None = None) -> list[LocatedObservation]:
    """All geo_registry snapshots over ``[start, end]`` (no leading context)."""
    obs: list[LocatedObservation] = []
    for name in sorted(geo_registry()):
        obs.extend(geo_registry()[name].fetch(person_ids, start, end))
    return obs
