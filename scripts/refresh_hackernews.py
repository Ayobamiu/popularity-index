"""Fetch daily per-person mention counts from Hacker News (Algolia API).

Quantity: for each person and UTC day, the number of HN stories+comments
matching the quoted full name that day, attributed under policy P
(decisions/w3-context-sources.md, ``popindex.sources.hackernews``).

Unique names (C2): same as v1 — ``nbHits`` / paged day buckets.
Ambiguous names: page hits and keep only those whose
``title + story_text + comment_text`` policy P attributes to the person; days
too large to page take the first ``SAMPLE_N`` hits and scale ``nbHits`` by the
passing share (marked estimate). Only counts are stored, never item text.

HN is sparse (most person-months are 0), so the strategy is: one month-range
probe per person-month; 0 → all days 0; small months (<= 2000 hits) → page
and attribute; huge months → per-day probe + first-N sample for ambiguous
names. Pace (~2/s) stays under the documented 10,000 requests/hour/IP budget
(https://hn.algolia.com/api).

Usage:
    uv run python scripts/refresh_hackernews.py [--limit N] [--months MM ...]
    uv run python scripts/refresh_hackernews.py --rebuild-only

Resumable per person-month under data/raw/hackernews/ (committed for
reproducibility); caches stamped with matcher id are never reused across
matcher changes.

Query rule, uniform for all people, decided up-front with no per-person
tuning: the quoted full ``name`` from data/reference/people.csv.
"""

from __future__ import annotations

import argparse
import calendar
import csv
import gzip
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from popindex.names import policy  # noqa: E402
from popindex.sources import hackernews as hn  # noqa: E402

PEOPLE_CSV = ROOT / "data" / "reference" / "people.csv"
RAW_DIR = ROOT / "data" / "raw" / "hackernews"
SNAP_DIR = ROOT / "data" / "snapshots"

API = "https://hn.algolia.com/api/v1/search_by_date"
USER_AGENT = "popindex/0.1"
WINDOW_START = "2025-01-01"
WINDOW_END = "2026-10-31"
TAGS = "(story,comment)"
PAGE_SIZE = 100
PAGE_THRESHOLD = 2000  # months above this use daily nbHits queries instead
INTERVAL_S = 0.45  # ~2.2 req/s -> ~8k/hour, under the 10k/hour budget
BACKOFF_S = 60.0
MAX_BACKOFFS = 200
MATCHER_ID = hn.MATCHER_ID
SAMPLE_N = hn.SAMPLE_N


def day_bounds(day: str) -> tuple[int, int]:
    t0 = int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp())
    return t0, t0 + 86400


def build_count_url(name: str, t0: int, t1: int) -> str:
    params = urllib.parse.urlencode({
        "query": f'"{name}"',
        "tags": TAGS,
        "numericFilters": f"created_at_i>={t0},created_at_i<{t1}",
        "hitsPerPage": "0",
    })
    return f"{API}?{params}"


def build_page_url(name: str, t0: int, t1: int, page: int) -> str:
    params = urllib.parse.urlencode({
        "query": f'"{name}"',
        "tags": TAGS,
        "numericFilters": f"created_at_i>={t0},created_at_i<{t1}",
        "hitsPerPage": str(PAGE_SIZE),
        "page": str(page),
    })
    return f"{API}?{params}"


SOURCE_URL_TEMPLATE = (
    API + "?query=%22{NAME}%22&tags=%28story,comment%29"
    "&numericFilters=created_at_i%3E%3D{T0},created_at_i%3C{T1}&hitsPerPage=0"
)

ATTEMPT_LOG = RAW_DIR / "_attempts.log"


def log_attempt(msg: str) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with ATTEMPT_LOG.open("a", encoding="utf-8") as f:
        f.write(f"{ts} {msg}\n")


class FetchError(Exception):
    pass


def fetch_json(url: str, state: dict) -> dict:
    """GET url with pacing + backoff; returns parsed JSON body."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    backoffs = 0
    while True:
        wait = INTERVAL_S - (time.monotonic() - state["last_start"])
        if wait > 0:
            time.sleep(wait)
        state["last_start"] = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                raw = resp.read()
                status = resp.status
        except urllib.error.HTTPError as e:
            try:
                raw = e.read()
            except Exception:
                raw = b""
            status = e.code
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            status, raw = 0, str(e).encode()[:200]
        log_attempt(f"status={status} bytes={len(raw)} {url}")
        if status == 200:
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                status = -1
        backoffs += 1
        if backoffs > MAX_BACKOFFS:
            raise FetchError(f"too many failures (last HTTP {status}) for {url}")
        print(f"  [HTTP {status}] backoff {BACKOFF_S:.0f}s (#{backoffs})", flush=True)
        time.sleep(BACKOFF_S)


def month_range(year: int, month: int) -> tuple[str, str]:
    first = date(year, month, 1)
    last = date(year, month, calendar.monthrange(year, month)[1])
    return first.isoformat(), last.isoformat()


def window_months() -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    y, m = 2025, 1
    while (y, m) <= (2026, 10):
        out.append((y, m))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def cache_path(person_id: str, year: int, month: int) -> Path:
    safe = person_id.replace("/", "_")
    return RAW_DIR / f"{safe}__{year:04d}-{month:02d}.json"


def load_cached(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        doc = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError):
        return None
    if not doc.get("complete") or not isinstance(doc.get("days"), dict):
        return None
    return doc


def zero_days(m0: date, m1: date, url: str) -> dict[str, dict]:
    days: dict[str, dict] = {}
    d = m0
    while d < m1:
        days[d.isoformat()] = {"value": 0, "url": url, "from_zero_month": True}
        d += timedelta(days=1)
    return days


def fetch_daily_unique(name: str, m0: date, m1: date, state: dict) -> dict[str, dict]:
    days: dict[str, dict] = {}
    d = m0
    while d < m1:
        t0, t1 = day_bounds(d.isoformat())
        url = build_count_url(name, t0, t1)
        body = fetch_json(url, state)
        days[d.isoformat()] = {"value": int(body.get("nbHits", 0)), "url": url}
        d += timedelta(days=1)
    return days


def fetch_paged_unique(name: str, t0: int, t1: int, expect: int,
                       state: dict) -> dict[str, int] | None:
    """Bucket a month's hits by UTC day; None if the total disagrees."""
    dist: dict[str, int] = {}
    page, total = 0, 0
    while True:
        body = fetch_json(build_page_url(name, t0, t1, page), state)
        for h in body.get("hits", []):
            d = datetime.fromtimestamp(h["created_at_i"],
                                       tz=timezone.utc).date().isoformat()
            dist[d] = dist.get(d, 0) + 1
            total += 1
        page += 1
        if page >= body.get("nbPages", 0):
            break
    if total != expect:
        return None
    return dist


def fetch_paged_ambiguous(
    name: str,
    person_id: str,
    t0: int,
    t1: int,
    expect: int,
    state: dict,
    index: policy.AliasIndex,
) -> dict[str, dict] | None:
    """Page a month's hits, attribute under P, bucket by day; None if total disagrees."""
    dist: dict[str, dict] = {}
    page, total = 0, 0
    while True:
        body = fetch_json(build_page_url(name, t0, t1, page), state)
        for h in body.get("hits", []):
            d = datetime.fromtimestamp(h["created_at_i"],
                                       tz=timezone.utc).date().isoformat()
            slot = dist.setdefault(d, {"raw": 0, "passing": 0})
            slot["raw"] += 1
            total += 1
            if policy.attribute(name, hn.hit_text(h), index) == person_id:
                slot["passing"] += 1
        page += 1
        if page >= body.get("nbPages", 0):
            break
    if total != expect:
        return None
    return dist


def fetch_day_ambiguous(
    name: str,
    person_id: str,
    day: date,
    state: dict,
    index: policy.AliasIndex,
) -> dict:
    """One UTC day for an ambiguous name: count + first-N sample under P."""
    t0, t1 = day_bounds(day.isoformat())
    url = build_count_url(name, t0, t1)
    nb = int(fetch_json(url, state).get("nbHits", 0))
    if nb == 0:
        return {"value": 0, "url": url, "estimate": False, "method": "ambiguous-zero"}
    hits: list[dict] = []
    page = 0
    while len(hits) < SAMPLE_N:
        body = fetch_json(build_page_url(name, t0, t1, page), state)
        batch = body.get("hits") or []
        if not batch:
            break
        hits.extend(batch)
        page += 1
        if page >= body.get("nbPages", 0):
            break
    value, meta = hn.day_value_under_p(name, person_id, nb, hits, index)
    return {"value": int(value), "url": url, **meta}


def fetch_month(person_id: str, name: str, year: int, month: int,
                state: dict, index: policy.AliasIndex) -> dict:
    first, last = month_range(year, month)
    m0 = date.fromisoformat(max(first, WINDOW_START))
    m1 = date.fromisoformat(min(last, WINDOW_END)) + timedelta(days=1)
    mt0 = int(datetime(m0.year, m0.month, m0.day,
                       tzinfo=timezone.utc).timestamp())
    mt1 = int(datetime(m1.year, m1.month, m1.day,
                       tzinfo=timezone.utc).timestamp())
    month_url = build_count_url(name, mt0, mt1)
    month_hits = int(fetch_json(month_url, state).get("nbHits", 0))
    unique = index.is_unique(name)
    method = "zero-month"
    if month_hits == 0:
        days = zero_days(m0, m1, month_url)
    elif unique:
        if month_hits <= PAGE_THRESHOLD:
            dist = fetch_paged_unique(name, mt0, mt1, month_hits, state)
            if dist is None:
                print(f"    [paged total != nbHits for {person_id} "
                      f"{year:04d}-{month:02d}; daily fallback]", flush=True)
                days = fetch_daily_unique(name, m0, m1, state)
                method = "daily-fallback"
            else:
                days = {d.isoformat(): {"value": dist.get(d.isoformat(), 0),
                                        "url": month_url, "from_paging": True}
                        for d in (m0 + timedelta(days=i)
                                  for i in range((m1 - m0).days))}
                method = "paged-unique"
        else:
            days = fetch_daily_unique(name, m0, m1, state)
            method = "daily-unique"
    elif month_hits <= PAGE_THRESHOLD:
        dist = fetch_paged_ambiguous(name, person_id, mt0, mt1, month_hits, state, index)
        if dist is None:
            print(f"    [paged total != nbHits for {person_id} "
                  f"{year:04d}-{month:02d}; daily sample fallback]", flush=True)
            days = {d.isoformat(): fetch_day_ambiguous(name, person_id, d, state, index)
                    for d in (m0 + timedelta(days=i) for i in range((m1 - m0).days))}
            method = "daily-ambiguous-fallback"
        else:
            days = {}
            for i in range((m1 - m0).days):
                d = (m0 + timedelta(days=i)).isoformat()
                slot = dist.get(d, {"raw": 0, "passing": 0})
                days[d] = {
                    "value": int(slot["passing"]),
                    "url": month_url,
                    "from_paging": True,
                    "estimate": False,
                    "raw": slot["raw"],
                    "method": "ambiguous-paged",
                }
            method = "paged-ambiguous"
    else:
        days = {d.isoformat(): fetch_day_ambiguous(name, person_id, d, state, index)
                for d in (m0 + timedelta(days=i) for i in range((m1 - m0).days))}
        method = "daily-ambiguous-sample"
    return {
        "person_id": person_id,
        "name": name,
        "query": f'"{name}"',
        "month": f"{year:04d}-{month:02d}",
        "month_url": month_url,
        "month_hits": month_hits,
        "method": method,
        "matcher_id": MATCHER_ID,
        "unique_under_p": unique,
        "sample_n": SAMPLE_N,
        "retrieved": datetime.now(timezone.utc).isoformat(),
        "complete": True,
        "days": days,
    }


def fetch_all(people: list[dict], limit: int | None = None,
              months: set[str] | None = None) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    state = {"last_start": 0.0}
    index = policy.load_index()
    if limit:
        people = people[:limit]
    ms = window_months()
    if months:
        ms = [(y, m) for (y, m) in ms if f"{y:04d}-{m:02d}" in months]
    total = len(people) * len(ms)
    done = sum(1 for p in people for (y, m) in ms
               if load_cached(cache_path(p["person_id"], y, m)))
    t0 = time.time()
    for person in people:
        pid, name = person["person_id"], person["name"]
        for (y, m) in ms:
            path = cache_path(pid, y, m)
            cached = load_cached(path)
            if cached is not None and cached.get("matcher_id") == MATCHER_ID:
                continue
            if cached is not None and index.is_unique(name):
                # Pre-P unique cache: P agrees without hit text; stamp and keep.
                cached = {**cached, "matcher_id": MATCHER_ID, "unique_under_p": True}
                path.write_text(json.dumps(cached))
                continue
            # Missing, or ambiguous pre-P cache (no hit text): fetch under P.
            print(f"[{done + 1}/{total}] {pid} {name} {y:04d}-{m:02d}",
                  flush=True)
            try:
                doc = fetch_month(pid, name, y, m, state, index)
            except FetchError as e:
                print(f"ABORT (resumable): {e}", flush=True)
                sys.exit(2)
            path.write_text(json.dumps(doc))
            done += 1
    dt = time.time() - t0
    print(f"fetch complete: {done}/{total} person-months in {dt / 60:.1f} min")


def rebuild_snapshot() -> tuple[int, int]:
    with PEOPLE_CSV.open(newline="", encoding="utf-8-sig") as f:
        pids = [r["person_id"] for r in csv.DictReader(f)]
    rows: dict[tuple[str, str], int] = {}
    months_cached = 0
    months_per_person: dict[str, int] = {}
    for path in sorted(RAW_DIR.glob("*.json")):
        if path.name.startswith("_"):
            continue
        doc = load_cached(path)
        if doc is None:
            continue
        months_cached += 1
        months_per_person[doc["person_id"]] = months_per_person.get(doc["person_id"], 0) + 1
        for day, rec in doc["days"].items():
            if WINDOW_START <= day <= WINDOW_END:
                rows[(doc["person_id"], day)] = int(rec["value"])
    n_months = len(window_months())
    complete = sum(1 for pid in pids if months_per_person.get(pid, 0) >= n_months)
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    out = SNAP_DIR / "hackernews.csv.gz"
    with gzip.open(out, "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["person_id", "date", "value"])
        for (pid, day) in sorted(rows):
            w.writerow([pid, day, rows[(pid, day)]])
    meta = {
        "source_url_template": SOURCE_URL_TEMPLATE,
        "retrieved": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "window": f"{WINDOW_START}..{WINDOW_END}",
        "notes": (
            "Daily mention counts from Hacker News (stories+comments) via "
            "the Algolia HN API, quoted full 'name' from "
            "data/reference/people.csv, attributed under policy P "
            f"({MATCHER_ID}; decisions/w3-context-sources.md). Unique names "
            "use nbHits / paged day buckets; ambiguous names page hits and "
            f"keep only P-passing title+story_text+comment_text (first "
            f"{SAMPLE_N} hits scaled when a day is too large, marked "
            "estimate). Only counts stored; no item text. "
            f"Coverage at build: {months_cached}/{len(pids) * n_months} "
            f"person-months cached, {complete}/{len(pids)} people complete "
            f"over {WINDOW_START}..{WINDOW_END}."
        ),
        "matcher_id": MATCHER_ID,
        "sample_n": SAMPLE_N,
    }
    (SNAP_DIR / "hackernews.meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    people = {p for (p, _) in rows}
    return len(people), len(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None,
                    help="fetch only first N people (testing)")
    ap.add_argument("--months", nargs="*", default=None,
                    help="only these YYYY-MM months (testing)")
    ap.add_argument("--rebuild-only", action="store_true",
                    help="rebuild snapshot from cache, no network")
    args = ap.parse_args()
    if not args.rebuild_only:
        with PEOPLE_CSV.open(newline="", encoding="utf-8-sig") as f:
            people = list(csv.DictReader(f))
        print(f"{len(people)} people in {PEOPLE_CSV}")
        fetch_all(people, args.limit,
                  set(args.months) if args.months else None)
    n_people, n_rows = rebuild_snapshot()
    print(f"snapshot: {n_people} people, {n_rows} rows "
          f"-> {SNAP_DIR / 'hackernews.csv.gz'}")


if __name__ == "__main__":
    main()
