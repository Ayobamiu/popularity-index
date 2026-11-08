"""Build ``data/snapshots/gdelt_geo.csv.gz`` (press attention by source country).

Two routes:

* ``--route bulk`` (default; produced the committed snapshot): daily GDELT 1.0
  GKG files (``https://data.gdeltproject.org/gkg/YYYYMMDD.gkg.csv.zip``). Same
  PERSONS fold/substring match as ``scripts/refresh_gdelt.py``. Each matching
  row's ``NUMARTS`` is split across ``SOURCES`` domains resolved through the
  GDELT geographic domain→FIPS lookup
  (https://blog.gdeltproject.org/mapping-the-media-a-geographic-lookup-of-gdelts-sources-2015-2021/
  CSV at wp-content/uploads/2021-news-outlets-by-countrycode-2015-2021.csv),
  then FIPS→ISO via ``data/reference/fips_to_iso3166.csv``.
* ``--route doc``: DOC 2.0 ``mode=timelinesourcecountry`` (preferred when the
  API accepts traffic). One request per person; ~one every 5 seconds. As of
  2026-11-08 this network still gets HTTP 429, same as v1 gdelt DOC.

Usage:
    uv run python scripts/refresh_gdelt_geo.py [--route bulk|doc] [--start YYYY-MM-DD] [--end YYYY-MM-DD] [--limit N]
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from popindex.geo import fips_to_iso  # noqa: E402
from popindex.sources_geo.gdelt_geo import parse_timelinesourcecountry_json  # noqa: E402

PEOPLE = ROOT / "data" / "reference" / "people.csv"
SNAP = ROOT / "data" / "snapshots" / "gdelt_geo.csv.gz"
META = ROOT / "data" / "snapshots" / "gdelt_geo.meta.json"
CACHE = ROOT / "data" / "raw" / "gdelt_geo"
LOOKUP_URL = (
    "https://blog.gdeltproject.org/wp-content/uploads/"
    "2021-news-outlets-by-countrycode-2015-2021.csv"
)
LOOKUP_PATH = CACHE / "news_outlets_by_countrycode_2015-2021.csv"
BULK_URL = "https://data.gdeltproject.org/gkg/{YYYYMMDD}.gkg.csv.zip"
API = "https://api.gdeltproject.org/api/v2/doc/doc"
UA = "popindex/0.1"
MIN_INTERVAL_S = 7.0

_EXTRA_FOLD = str.maketrans(
    {
        "ı": "i",
        "ł": "l",
        "ø": "o",
        "ð": "d",
        "þ": "th",
        "đ": "d",
        "ß": "ss",
        "æ": "ae",
        "œ": "oe",
        "ŋ": "n",
        "ħ": "h",
    }
)


def fold(s: str) -> str:
    s = s.lower().translate(_EXTRA_FOLD)
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def _people() -> list[tuple[str, str, str]]:
    with PEOPLE.open(newline="", encoding="utf-8") as f:
        return [(r["person_id"], r["name"], fold(r["name"])) for r in csv.DictReader(f)]


def _fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return resp.read()


def _ensure_lookup() -> dict[str, str]:
    CACHE.mkdir(parents=True, exist_ok=True)
    if not LOOKUP_PATH.exists():
        print(f"download lookup {LOOKUP_URL}", flush=True)
        LOOKUP_PATH.write_bytes(_fetch(LOOKUP_URL))
    domain_fips: dict[str, str] = {}
    with LOOKUP_PATH.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            d = row["domain"].strip().lower()
            if d and d not in domain_fips:
                domain_fips[d] = row["countrycode"].strip().upper()
    return domain_fips


def _resolve_domain(domain: str, domain_fips: dict[str, str]) -> tuple[str, str] | None:
    """Return (matched_domain, fips) for domain or a parent suffix."""
    d = domain.strip().lower()
    if not d:
        return None
    if d in domain_fips:
        return d, domain_fips[d]
    parts = d.split(".")
    for i in range(1, max(1, len(parts) - 1)):
        cand = ".".join(parts[i:])
        if cand in domain_fips:
            return cand, domain_fips[cand]
    return None


def _bulk_day(day: date, people: list[tuple[str, str, str]], domain_fips: dict[str, str]):
    ymd = day.strftime("%Y%m%d")
    url = BULK_URL.format(**{"YYYYMMDD": ymd})
    print(f"download {url}", flush=True)
    raw = _fetch(url)
    people_by_len = sorted(people, key=lambda x: -len(x[2]))
    totals: dict[tuple[str, str], float] = defaultdict(float)
    domains_hit: dict[str, str] = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        name = zf.namelist()[0]
        with zf.open(name) as fh:
            text = io.TextIOWrapper(fh, encoding="utf-8", errors="replace", newline="")
            reader = csv.reader(text, delimiter="\t")
            header = next(reader)
            h = {c: i for i, c in enumerate(header)}
            i_persons, i_numarts, i_sources = h["PERSONS"], h["NUMARTS"], h["SOURCES"]
            for row in reader:
                if len(row) <= max(i_persons, i_numarts, i_sources):
                    continue
                persons = fold(row[i_persons] or "")
                if not persons:
                    continue
                matched = [pid for pid, _n, fname in people_by_len if fname and fname in persons]
                if not matched:
                    continue
                try:
                    numarts = float(row[i_numarts])
                except ValueError:
                    continue
                if numarts <= 0:
                    continue
                sources = [s.strip().lower() for s in (row[i_sources] or "").split(";") if s.strip()]
                countries: list[str] = []
                for dom in sources:
                    resolved = _resolve_domain(dom, domain_fips)
                    if not resolved:
                        continue
                    matched_dom, fips = resolved
                    iso = fips_to_iso(fips)
                    if not iso:
                        continue
                    countries.append(iso)
                    domains_hit[matched_dom] = fips
                if not countries:
                    continue
                share = numarts / len(countries)
                for pid in matched:
                    for iso in countries:
                        totals[(pid, iso)] += share
    rows = [(pid, day.isoformat(), iso, val) for (pid, iso), val in totals.items()]
    return rows, domains_hit


def _write_snapshot(rows: list[tuple[str, str, str, float]], meta: dict) -> None:
    rows = sorted(rows, key=lambda r: (r[1], r[2], r[0]))
    with gzip.open(SNAP, "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["person_id", "date", "location", "value"])
        for pid, day, iso, val in rows:
            w.writerow([pid, day, iso, f"{val:g}"])
    META.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {SNAP} ({len(rows)} rows)")


def main_bulk(start: date, end: date, limit: int) -> int:
    people = _people()
    if limit:
        people = people[:limit]
    domain_fips = _ensure_lookup()
    all_rows: list[tuple[str, str, str, float]] = []
    all_domains: dict[str, str] = {}
    day = start
    while day <= end:
        rows, domains = _bulk_day(day, people, domain_fips)
        all_rows.extend(rows)
        all_domains.update(domains)
        day += timedelta(days=1)
    used = CACHE / f"domains_used_{start}_{end}.csv"
    with used.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["domain", "fips", "iso3166"])
        for dom in sorted(all_domains):
            fips = all_domains[dom]
            w.writerow([dom, fips, fips_to_iso(fips) or ""])
    meta = {
        "source_url_template": BULK_URL,
        "docs": "https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/",
        "domain_country_lookup": LOOKUP_URL,
        "domain_country_lookup_blog": (
            "https://blog.gdeltproject.org/mapping-the-media-a-geographic-lookup-"
            "of-gdelts-sources-2015-2021/"
        ),
        "retrieved": datetime.now(timezone.utc).date().isoformat(),
        "window": f"{start.isoformat()}..{end.isoformat()}",
        "route": "bulk",
        "notes": (
            "Press attention by outlet source country, GKG-derived. PERSONS match "
            "matches scripts/refresh_gdelt.py; SOURCES→FIPS via geographic lookup; "
            "FIPS→ISO via data/reference/fips_to_iso3166.csv. DOC timelinesourcecountry "
            "remains available via --route doc when the API is not 429-throttled."
        ),
    }
    _write_snapshot(all_rows, meta)
    return 0


def main_doc(start: date, end: date, limit: int) -> int:
    CACHE.mkdir(parents=True, exist_ok=True)
    people = [(pid, name) for pid, name, _ in _people()]
    if limit:
        people = people[:limit]
    rows: list[tuple[str, str, str, float]] = []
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
                body = _fetch(url).decode("utf-8", errors="replace")
            except Exception as e:  # noqa: BLE001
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
                rows.append((o.person_id, o.date.isoformat(), o.location, o.value))
    meta = {
        "source_url_template": (
            API
            + "?query={quoted_name}&mode=timelinesourcecountry"
            + "&startdatetime={start}&enddatetime={end}&format=json"
        ),
        "docs": "https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/",
        "retrieved": datetime.now(timezone.utc).date().isoformat(),
        "window": f"{start.isoformat()}..{end.isoformat()}",
        "route": "doc",
        "notes": "DOC TimelineSourceCountry JSON parsed to ISO via name/FIPS crosswalks.",
    }
    _write_snapshot(rows, meta)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--route", choices=("bulk", "doc"), default="bulk")
    ap.add_argument("--start", default="2026-09-15")
    ap.add_argument("--end", default="2026-09-17")
    ap.add_argument("--limit", type=int, default=0, help="max people (0 = all)")
    args = ap.parse_args(argv)
    start, end = date.fromisoformat(args.start), date.fromisoformat(args.end)
    if args.route == "bulk":
        return main_bulk(start, end, args.limit)
    return main_doc(start, end, args.limit)


if __name__ == "__main__":
    raise SystemExit(main())
