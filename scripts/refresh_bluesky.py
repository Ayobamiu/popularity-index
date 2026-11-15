"""Fetch daily per-person post counts from Bluesky's public AppView.

Quantity: for each person and day, post counts from one
``app.bsky.feed.searchPosts`` range query (quoted full 'name' from
people.csv, ``since``/``until`` bounding that UTC day), attributed under
policy P (decisions/w3-context-sources.md, ``popindex.sources.bluesky``).
Unique names keep ``hitsTotal`` (``limit=1``). Ambiguous names take one
``sort=latest`` request with ``limit=SAMPLE_N``, apply P to each post's text,
and scale ``hitsTotal`` by the passing share (marked estimate). Only the
count is kept; post content is never stored.

Verified against the live API on 2026-11-06 (see logbook/2026-11-05-build-source-third.md):
* host must be ``api.bsky.app`` (``public.api.bsky.app`` 403s); kept configurable.
* ``hitsTotal`` is stable across repeats and additive over adjacent ranges
  (week == sum of halves), i.e. an exact count, not a sampling estimate.
* ``hitsTotal`` is capped at exactly 10000 per query. Any day returning 10000
  is split recursively (halving the range down to 5-minute granularity) and
  summed; sub-ranges are stored in the raw cache for audit. Capped days are
  real (e.g. Dolly Parton 2026-08-25, one hour alone capped at 10000).
* paging through posts undercounts (28 paged vs hitsTotal 31 for one sparse
  month: deleted/labeled posts stay in the index but are not returned), so
  paging is NOT used for counts anywhere.
* occasional transient HTTP 403s occur even at low rates; 403/429/5xx and
  network errors are all retried with backoff.

Strategy: one month-range probe per person-month (documents the query works;
a 0 month means all its days are 0 without further requests), then one query
per day of every nonzero month. ~145k requests total; resumable per
person-month under data/raw/bluesky/ (committed for reproducibility).

Usage:
    uv run python scripts/refresh_bluesky.py [--limit N] [--months MM ...]
    uv run python scripts/refresh_bluesky.py --rebuild-only   # snapshot from cache, no network

Query rule, uniform for all people, decided up-front with no per-person
tuning: the quoted full ``name`` from data/reference/people.csv. Mononyms
(e.g. "Drake", "Rihanna") may include non-person noise, exactly the same
ambiguity class as the GDELT quoted query; the rule is identical for
everyone, so it cannot be tuned to hit validation.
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
from popindex.sources import bluesky as bsky  # noqa: E402

PEOPLE_CSV = ROOT / "data" / "reference" / "people.csv"
RAW_DIR = ROOT / "data" / "raw" / "bluesky"
SNAP_DIR = ROOT / "data" / "snapshots"

HOST = "api.bsky.app"  # public.api.bsky.app 403s searchPosts; keep configurable
API_PATH = "/xrpc/app.bsky.feed.searchPosts"
USER_AGENT = "popindex/0.1"
WINDOW_START = "2025-01-01"
WINDOW_END = "2026-10-31"
CAP = 10000  # hitsTotal saturates exactly here; capped days are split hourly
MATCHER_ID = bsky.MATCHER_ID
SAMPLE_N = bsky.SAMPLE_N
SORT = bsky.SORT

START_INTERVAL_S = 0.25  # ~4 req/s to begin with
MAX_INTERVAL_S = 0.10  # AIMD ceiling: ~10 req/s (cited budget 3000/5min)
MIN_INTERVAL_S = 2.0  # AIMD floor after backoffs
BACKOFF_429_S = 60.0
BACKOFF_403_S = 120.0
BACKOFF_5XX_S = 30.0
MAX_BACKOFFS = 200  # ~unattended run; abort only after persistent failure


def build_url(
    query: str,
    since: str,
    until: str,
    host: str = HOST,
    limit: int = 1,
    sort: str | None = None,
) -> str:
    params: dict[str, str] = {
        "q": query, "since": since, "until": until, "limit": str(limit),
    }
    if sort:
        params["sort"] = sort
    return f"https://{host}{API_PATH}?{urllib.parse.urlencode(params)}"


SOURCE_URL_TEMPLATE = (
    f"https://{HOST}{API_PATH}"
    "?q=%22{NAME}%22&since={DAY}T00:00:00Z&until={NEXT}T00:00:00Z&limit=1"
)

ATTEMPT_LOG = RAW_DIR / "_attempts.log"


def log_attempt(msg: str) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with ATTEMPT_LOG.open("a", encoding="utf-8") as f:
        f.write(f"{ts} {msg}\n")


class FetchError(Exception):
    pass


def fetch_search(url: str, state: dict) -> dict:
    """GET one searchPosts URL, return the JSON body. Paces (AIMD) + backoff."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    backoffs = 0
    while True:
        wait = state["interval"] - (time.monotonic() - state["last_start"])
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
                body = json.loads(raw)
                hits = body.get("hitsTotal", 0)
                if not isinstance(hits, int):
                    raise ValueError(f"bad hitsTotal {hits!r}")
            except (json.JSONDecodeError, ValueError):
                status = -1  # malformed body: treat as transient
            else:
                state["interval"] = max(state["floor"], state["interval"] * 0.999)
                state["requests"] += 1
                return body
        backoffs += 1
        if backoffs > MAX_BACKOFFS:
            raise FetchError(f"too many failures (last HTTP {status}) for {url}")
        if status == 429:
            sleep = BACKOFF_429_S
        elif status == 403:
            sleep = BACKOFF_403_S
        else:
            sleep = BACKOFF_5XX_S
        state["interval"] = min(MIN_INTERVAL_S, state["interval"] * 2.0)
        print(f"  [HTTP {status}] backoff {sleep:.0f}s (#{backoffs})", flush=True)
        time.sleep(sleep)


def fetch_hits(url: str, state: dict) -> int:
    """GET one searchPosts URL, return hitsTotal."""
    return int(fetch_search(url, state).get("hitsTotal", 0))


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


MIN_SPLIT_SECONDS = 300  # 5 minutes: recursion floor (a capped 5-min range
# would mean >120k posts/hour; accepted as-is and flagged if ever seen).


def _parse_ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _fmt_ts(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_range_split(query: str, since: str, until: str,
                      state: dict) -> tuple[int, list, bool]:
    """(total, parts, censored) for [since, until), splitting capped ranges in
    half recursively down to MIN_SPLIT_SECONDS. ``parts`` holds
    [since, until, value] triples for audit."""
    url = build_url(query, since, until)
    value = fetch_hits(url, state)
    span = (_parse_ts(until) - _parse_ts(since)).total_seconds()
    if value < CAP or span <= MIN_SPLIT_SECONDS:
        return value, [[since, until, value]], value >= CAP
    mid = _parse_ts(since) + timedelta(seconds=span // 2)
    # Align to whole seconds.
    mid = mid.replace(microsecond=0)
    m = _fmt_ts(mid)
    t1, p1, c1 = fetch_range_split(query, since, m, state)
    t2, p2, c2 = fetch_range_split(query, m, until, state)
    return t1 + t2, p1 + p2, c1 or c2


def fetch_day_unique(query: str, day: str, state: dict) -> tuple[int, dict]:
    """(value, day_record) for one UTC day (unique name), splitting if capped."""
    nxt = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
    url = build_url(query, f"{day}T00:00:00Z", f"{nxt}T00:00:00Z")
    value = fetch_hits(url, state)
    if value < CAP:
        return value, {"value": value, "url": url, "estimate": False, "method": "unique"}
    total, parts, censored = fetch_range_split(
        query, f"{day}T00:00:00Z", f"{nxt}T00:00:00Z", state)
    print(f"    [capped day {day}: split sum = {total} "
          f"({len(parts)} parts, censored={censored})]", flush=True)
    return total, {"value": total, "url": url, "capped": True,
                   "censored": censored, "parts": parts,
                   "estimate": False, "method": "unique"}


def fetch_day_ambiguous(
    query: str,
    name: str,
    person_id: str,
    day: str,
    state: dict,
    index: policy.AliasIndex,
) -> dict:
    """One UTC day for an ambiguous name: hitsTotal + first-N sample under P."""
    nxt = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
    since, until = f"{day}T00:00:00Z", f"{nxt}T00:00:00Z"
    # Cap split first so hitsTotal is exact, then one sample request.
    url_count = build_url(query, since, until, limit=1)
    hits_total = fetch_hits(url_count, state)
    if hits_total >= CAP:
        hits_total, parts, censored = fetch_range_split(query, since, until, state)
        capped = True
    else:
        parts, censored, capped = None, False, False
    if hits_total == 0:
        return {"value": 0, "url": url_count, "estimate": False, "method": "ambiguous-zero"}
    url_sample = build_url(query, since, until, limit=SAMPLE_N, sort=SORT)
    body = fetch_search(url_sample, state)
    posts = body.get("posts") or []
    value, meta = bsky.day_value_under_p(name, person_id, hits_total, posts, index)
    rec = {"value": int(value), "url": url_sample, **meta}
    if capped:
        rec.update({"capped": True, "censored": censored, "parts": parts})
    return rec


def fetch_month(
    person_id: str,
    name: str,
    year: int,
    month: int,
    state: dict,
    index: policy.AliasIndex,
) -> dict:
    query = f'"{name}"'
    first, last = month_range(year, month)
    lo = max(first, WINDOW_START)
    hi = min(last, WINDOW_END)
    m0 = date.fromisoformat(lo)
    m1 = date.fromisoformat(hi) + timedelta(days=1)
    month_url = build_url(query, f"{m0.isoformat()}T00:00:00Z", f"{m1.isoformat()}T00:00:00Z")
    month_hits = fetch_hits(month_url, state)
    unique = index.is_unique(name)
    days: dict[str, dict] = {}
    if month_hits == 0:
        d = m0
        while d < m1:
            days[d.isoformat()] = {"value": 0, "url": month_url, "from_zero_month": True}
            d += timedelta(days=1)
    elif unique:
        d = m0
        while d < m1:
            iso = d.isoformat()
            value, rec = fetch_day_unique(query, iso, state)
            days[iso] = rec
            d += timedelta(days=1)
    else:
        d = m0
        while d < m1:
            days[d.isoformat()] = fetch_day_ambiguous(
                query, name, person_id, d.isoformat(), state, index)
            d += timedelta(days=1)
    return {
        "person_id": person_id,
        "name": name,
        "query": query,
        "host": HOST,
        "month": f"{year:04d}-{month:02d}",
        "month_url": month_url,
        "month_hits": month_hits,
        "matcher_id": MATCHER_ID,
        "unique_under_p": unique,
        "sample_n": SAMPLE_N,
        "sort": SORT,
        "retrieved": datetime.now(timezone.utc).isoformat(),
        "complete": True,
        "days": days,
    }


def fetch_all(
    people: list[dict],
    limit: int | None = None,
    months: set[str] | None = None,
    start_interval: float = START_INTERVAL_S,
    floor: float = MAX_INTERVAL_S,
    shard: int = 0,
    num_shards: int = 1,
) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    state = {"last_start": 0.0, "interval": start_interval, "requests": 0,
             "floor": floor}
    index = policy.load_index()
    if limit:
        people = people[:limit]
    if num_shards > 1:
        people = [p for i, p in enumerate(people) if i % num_shards == shard]
    ms = window_months()
    if months:
        ms = [(y, m) for (y, m) in ms if f"{y:04d}-{m:02d}" in months]
    total = len(people) * len(ms)
    done = 0
    t0 = time.time()
    for i, person in enumerate(people):
        pid, name = person["person_id"], person["name"]
        for (y, m) in ms:
            tag = f"{y:04d}-{m:02d}"
            path = cache_path(pid, y, m)
            cached = load_cached(path)
            if cached is not None and cached.get("matcher_id") == MATCHER_ID:
                done += 1
                continue
            if cached is not None and index.is_unique(name):
                cached = {**cached, "matcher_id": MATCHER_ID, "unique_under_p": True}
                path.write_text(json.dumps(cached))
                done += 1
                continue
            print(f"[{done + 1}/{total}] {pid} {name} {tag} "
                  f"(pace {state['interval'] * 1000:.0f}ms)", flush=True)
            try:
                doc = fetch_month(pid, name, y, m, state, index)
            except FetchError as e:
                print(f"ABORT (resumable): {e}", flush=True)
                sys.exit(2)
            path.write_text(json.dumps(doc))
            done += 1
    dt = time.time() - t0
    print(f"fetch complete: {done}/{total} person-months, "
          f"{state['requests']} requests in {dt / 60:.1f} min")


def rebuild_snapshot() -> tuple[int, int, int]:
    """Dense snapshot: every person x every cached day (zeros explicit)."""
    with PEOPLE_CSV.open(newline="", encoding="utf-8-sig") as f:
        pids = [r["person_id"] for r in csv.DictReader(f)]
    rows: dict[tuple[str, str], int] = {}
    capped = 0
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
                if rec.get("capped"):
                    capped += 1
    n_months = len(window_months())
    complete = sum(1 for pid in pids if months_per_person.get(pid, 0) >= n_months)
    # Fill any person-day missing from cache with... nothing: only cached days
    # are written. Completeness is reported instead of silently zero-filled.
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    out = SNAP_DIR / "bluesky.csv.gz"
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
            "Daily post counts from Bluesky's public AppView search "
            "(app.bsky.feed.searchPosts) on host api.bsky.app, attributed "
            f"under policy P ({MATCHER_ID}; decisions/w3-context-sources.md). "
            "Unique names keep hitsTotal; ambiguous names take one "
            f"sort={SORT} sample of up to {SAMPLE_N} posts and scale "
            "hitsTotal by the P-passing share (marked estimate). "
            f"hitsTotal saturates at 10000 per query; {capped} person-days "
            "hit the cap and were split recursively. Only post counts were "
            "kept; no post content was stored. "
            f"Coverage at build: {months_cached}/{len(pids) * n_months} "
            f"person-months cached, {complete}/{len(pids)} people complete "
            f"over {WINDOW_START}..{WINDOW_END}."
        ),
        "matcher_id": MATCHER_ID,
        "sample_n": SAMPLE_N,
        "sort": SORT,
    }
    (SNAP_DIR / "bluesky.meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    people = {p for (p, _) in rows}
    return len(people), len(rows), capped


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None,
                    help="fetch only first N people (testing)")
    ap.add_argument("--months", nargs="*", default=None,
                    help="only these YYYY-MM months (testing)")
    ap.add_argument("--rebuild-only", action="store_true",
                    help="rebuild snapshot from cache, no network")
    ap.add_argument("--start-interval", type=float, default=START_INTERVAL_S)
    ap.add_argument("--floor", type=float, default=MAX_INTERVAL_S,
                    help="AIMD interval floor in seconds (raise when sharding)")
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--no-rebuild", action="store_true",
                    help="skip snapshot rebuild (use when sharding; rebuild once at the end)")
    args = ap.parse_args()
    if not args.rebuild_only:
        with PEOPLE_CSV.open(newline="", encoding="utf-8-sig") as f:
            people = list(csv.DictReader(f))
        print(f"{len(people)} people in {PEOPLE_CSV}")
        fetch_all(people, args.limit,
                  set(args.months) if args.months else None,
                  args.start_interval, args.floor, args.shard, args.num_shards)
    if args.no_rebuild:
        return
    n_people, n_rows, capped = rebuild_snapshot()
    print(f"snapshot: {n_people} people, {n_rows} rows, {capped} capped days "
          f"-> {SNAP_DIR / 'bluesky.csv.gz'}")


if __name__ == "__main__":
    main()
