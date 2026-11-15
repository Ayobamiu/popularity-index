"""Wikimedia differentially-private per-country pageviews (reader location).

Upstream daily TSV columns (tab-separated), documented at
https://analytics.wikimedia.org/published/datasets/country_project_page/00_README.html :

    country, country_code, project, page_id, page_title, item_id, gbc

``item_id`` is the Wikidata QID; ``gbc`` is the DP pageview count; ``country_code``
is ISO 3166-1 alpha-2. Rows for the 16 "not published" countries are absent from
the release (Country and Territory Protection List).

A person's count in country B on day D is the sum of ``gbc`` over all projects
for their QID. No name resolution is needed. Committed snapshot:
``data/snapshots/wikipedia_geo.csv.gz``.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from pathlib import Path

from popindex.sources_geo._snapshot import LocatedSnapshotSource
from popindex.types_v2 import LocatedObservation

SOURCE = LocatedSnapshotSource("wikipedia_geo")

# Column layout from the README cited above (0-based).
_COL_COUNTRY_CODE = 1
_COL_ITEM_ID = 5
_COL_GBC = 6


def parse_country_project_page_tsv(
    text: str,
    day: date,
    person_ids: set[str] | None = None,
    source_name: str = "wikipedia_geo",
) -> list[LocatedObservation]:
    """Parse one day's ``country_project_page`` TSV into located observations.

    Sums ``gbc`` across projects per (person_id, country). Skips rows without a
    QID or with a non-finite count. Cite: README fields list at
    https://analytics.wikimedia.org/published/datasets/country_project_page/00_README.html
    """
    totals: dict[tuple[str, str], float] = defaultdict(float)
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) <= _COL_GBC:
            continue
        cc = parts[_COL_COUNTRY_CODE].strip().upper()
        qid = parts[_COL_ITEM_ID].strip()
        if len(cc) != 2 or not cc.isalpha():
            continue
        if not qid.startswith("Q"):
            continue
        if person_ids is not None and qid not in person_ids:
            continue
        try:
            value = float(parts[_COL_GBC])
        except ValueError:
            continue
        if value < 0:
            continue
        totals[(qid, cc)] += value
    out = [
        LocatedObservation(pid, source_name, day, value, cc)
        for (pid, cc), value in totals.items()
    ]
    out.sort(key=lambda o: (o.location, o.person_id))
    return out


def parse_country_project_page_file(
    path: Path,
    day: date,
    person_ids: set[str] | None = None,
) -> list[LocatedObservation]:
    """Stream-parse a downloaded daily TSV file."""
    return parse_country_project_page_tsv(path.read_text(encoding="utf-8"), day, person_ids)
