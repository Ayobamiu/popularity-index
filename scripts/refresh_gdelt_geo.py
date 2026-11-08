"""Build ``data/snapshots/gdelt_geo.csv.gz`` from GDELT DOC TimelineSourceCountry.

One request per person (DOC rate limit: about one every 5 seconds). Parses JSON
via :func:`popindex.sources_geo.gdelt_geo.parse_timelinesourcecountry_json`.

Usage:
    uv run python scripts/refresh_gdelt_geo.py [--start YYYY-MM-DD] [--end YYYY-MM-DD] [--limit N]

Resumable: successful per-person JSON bodies are cached under
``data/raw/gdelt_geo/``.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from popindex.sources_geo.gdelt_geo import parse_timelinesourcecountry_json  # noqa: E402

PEOPLE = ROOT / "data" / "reference" / "people.csv"
SNAP = ROOT / "data" / "snapshots" / "gdelt_geo.csv.gz"
CACHE = ROOT / "data" / "raw" / "gdelt_geo"
API = "https://api.gdeltproject.org/api/v2/doc/doc"
UA = "popindex/0.1"
MIN_INTERVAL_S = 7.0


def _people() -> list[tuple[str, str]]:
    with PEOPLE.open(newline="", encoding="utf-8") as f:
        return [(r["person_id"], r["name"]) for r in csv.DictReader(f)]


def _fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read().decode("utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", default="2026-09-15")
    ap.add_argument("--end", default="2026-09-17")
    ap.add_argument("--limit", type=int, default=0, help="max people (0 = all)")
    args = ap.parse_args(argv)
    start, end = date.fromisoformat(args.start), date.fromisoformat(args.end)
    CACHE.mkdir(parents=True, exist_ok=True)
    people = _people()
    if args.limit:
        people = people[: args.limit]
    rows: list[tuple[str, str, str, str]] = []
    last = 0.0
    for pid, name in people:
        cache_path = CACHE / f"{pid}_{start}_{end}.json"
        if cache_path.exists():
            body = cache_path.read_text(encoding="utf-8")
        else:
            wait = MIN_INTERVAL_S - (time.monotonic() - last)
            if wait > 0:
                time.sleep(wait)
            params = {
                "query": f'"{name}"',
                "mode": "timelinesourcecountry",
                "format": "json",
                "startdatetime": start.strftime("%Y%m%d000000"),
                "enddatetime": end.strftime("%Y%m%d235959"),
            }
            url = API + "?" + urllib.parse.urlencode(params)
            print(f"fetch {pid} {name}", flush=True)
            try:
                body = _fetch(url)
            except Exception as e:  # noqa: BLE001 — resume next person
                print(f"  error: {e}", flush=True)
                continue
            last = time.monotonic()
            if body.lstrip().startswith("Please limit requests"):
                print("  throttled; stop", flush=True)
                break
            cache_path.write_text(
                json.dumps(
                    {
                        "person_id": pid,
                        "name": name,
                        "url": url,
                        "retrieved": datetime.now(timezone.utc).isoformat(),
                        "body": json.loads(body) if body.lstrip().startswith("{") else body,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            if not body.lstrip().startswith("{"):
                print(f"  non-JSON body ({body[:80]!r})", flush=True)
                continue
        try:
            payload = json.loads(body)
            if isinstance(payload, dict) and "body" in payload:
                payload = payload["body"]
            if isinstance(payload, str):
                payload = json.loads(payload)
        except json.JSONDecodeError:
            print(f"  bad JSON for {pid}", flush=True)
            continue
        for o in parse_timelinesourcecountry_json(payload, pid):
            if start <= o.date <= end:
                rows.append((o.person_id, o.date.isoformat(), o.location, f"{o.value:g}"))
    rows.sort()
    with gzip.open(SNAP, "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["person_id", "date", "location", "value"])
        w.writerows(rows)
    print(f"wrote {SNAP} ({len(rows)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
