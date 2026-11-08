"""GDELT DOC 2.0 press attention by source country (outlet location).

Upstream: ``mode=timelinesourcecountry`` on the DOC 2.0 API, documented at
https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/ :

    TimelineSourceCountry … breaks coverage volume down by source country

Series labels are English country names (sometimes FIPS via ``sourcecountry:``
filters). We map names through ``popindex.geo.name_to_iso`` / ``fips_to_iso``
into ISO 3166-1 alpha-2. Values are volume intensity (share of monitored
coverage); within one country-day, ranking people by share matches ranking by
raw article count because the global denominator is shared.

Committed snapshot: ``data/snapshots/gdelt_geo.csv.gz`` (filled by
``scripts/refresh_gdelt_geo.py`` when the DOC API is reachable).
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any

from popindex.geo import fips_to_iso, name_to_iso
from popindex.sources_geo._snapshot import LocatedSnapshotSource
from popindex.types_v2 import LocatedObservation

SOURCE = LocatedSnapshotSource("gdelt_geo")


def _parse_gdelt_day(raw: str) -> date:
    """GDELT timeline timestamps look like ``20260915T000000Z``."""
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1]
    if "T" in text:
        return datetime.strptime(text[:15], "%Y%m%dT%H%M%S").date()
    return date.fromisoformat(text[:10])


def _series_to_iso(label: str) -> str | None:
    label = (label or "").strip()
    # Strip the " Volume Intensity" suffix some Timeline* modes append.
    for suffix in (" Volume Intensity", " Volume", " Article Count"):
        if label.endswith(suffix):
            label = label[: -len(suffix)].strip()
    iso = name_to_iso(label)
    if iso:
        return iso
    if len(label) == 2 and label.isalpha():
        return fips_to_iso(label.upper()) or label.upper()
    return None


def parse_timelinesourcecountry_json(
    payload: str | dict[str, Any],
    person_id: str,
    source_name: str = "gdelt_geo",
) -> list[LocatedObservation]:
    """Parse a DOC ``timelinesourcecountry`` JSON body into located observations.

    Supports both shapes seen in the wild:

    * list of ``{series, data:[{date,value}, …]}`` under ``timeline`` (DOC default);
    * parallel ``timeline.series`` / ``timeline.data`` arrays (gist parsers).

    Docs: https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/ (TimelineSourceCountry).
    """
    data = json.loads(payload) if isinstance(payload, str) else payload
    timeline = data.get("timeline", data)
    out: list[LocatedObservation] = []

    if isinstance(timeline, dict) and "series" in timeline and "data" in timeline:
        series_list = timeline["series"]
        data_list = timeline["data"]
        for series_label, points in zip(series_list, data_list):
            iso = _series_to_iso(str(series_label))
            if not iso:
                continue
            for pt in points:
                try:
                    value = float(pt["value"])
                except (KeyError, TypeError, ValueError):
                    continue
                if value < 0:
                    continue
                out.append(
                    LocatedObservation(person_id, source_name, _parse_gdelt_day(pt["date"]), value, iso)
                )
        out.sort(key=lambda o: (o.date, o.location))
        return out

    if isinstance(timeline, list):
        for block in timeline:
            if not isinstance(block, dict):
                continue
            iso = _series_to_iso(str(block.get("series", "")))
            if not iso:
                continue
            for pt in block.get("data") or []:
                try:
                    value = float(pt["value"])
                except (KeyError, TypeError, ValueError):
                    continue
                if value < 0:
                    continue
                out.append(
                    LocatedObservation(person_id, source_name, _parse_gdelt_day(pt["date"]), value, iso)
                )
        out.sort(key=lambda o: (o.date, o.location))
        return out

    return out
