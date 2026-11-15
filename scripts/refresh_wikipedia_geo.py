"""Build ``data/snapshots/wikipedia_geo.csv.gz`` from Wikimedia DP country TSVs.

Downloads daily files from
https://analytics.wikimedia.org/published/datasets/country_project_page/
(fields documented in ``00_README.html``), keeps only universe QIDs, and sums
``gbc`` per (person, country, day).

Usage:
    uv run python scripts/refresh_wikipedia_geo.py [--start YYYY-MM-DD] [--end YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import csv
import gzip
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from popindex.sources_geo.wikipedia_geo import parse_country_project_page_tsv  # noqa: E402

PEOPLE = ROOT / "data" / "reference" / "people.csv"
SNAP = ROOT / "data" / "snapshots" / "wikipedia_geo.csv.gz"
URL = "https://analytics.wikimedia.org/published/datasets/country_project_page/{day}.tsv"
UA = "popindex/0.1 (wikipedia_geo refresh; research use)"


def _people() -> set[str]:
    with PEOPLE.open(newline="", encoding="utf-8") as f:
        return {r["person_id"] for r in csv.DictReader(f)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", default="2026-09-15")
    ap.add_argument("--end", default="2026-09-17")
    args = ap.parse_args(argv)
    start, end = date.fromisoformat(args.start), date.fromisoformat(args.end)
    wanted = _people()
    rows: list[tuple[str, str, str, str]] = []
    day = start
    while day <= end:
        url = URL.format(day=day.isoformat())
        print(f"fetch {url}", flush=True)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as resp:
            text = resp.read().decode("utf-8")
        for o in parse_country_project_page_tsv(text, day, wanted):
            rows.append((o.person_id, o.date.isoformat(), o.location, f"{o.value:g}"))
        day += timedelta(days=1)
    rows.sort()
    SNAP.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(SNAP, "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["person_id", "date", "location", "value"])
        w.writerows(rows)
    print(f"wrote {SNAP} ({len(rows)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
