"""Fetch daily global news-mention volume from the GDELT DOC 2.0 API.

For every person in data/reference/people.csv, requests
``mode=timelinevolraw`` (raw daily article counts) over 2025-01-01..2026-10-31
and builds the committed snapshot ``data/snapshots/gdelt.csv.gz`` plus
``data/snapshots/gdelt.meta.json``.

Query rule (decided up-front, applied uniformly, no per-person tuning):
the quoted full ``name`` from people.csv, e.g. ``"Taylor Swift"`` or
``"Drake"``. Mononyms may therefore catch non-person noise and some
mentions under variant names are missed; the noise/miss pattern is the
same rule for everyone, so it cannot be tuned to hit validation.

Usage:
    uv run python scripts/refresh_gdelt.py [--limit N] [--rebuild-only]

The fetch is resumable: raw responses are cached under data/raw/gdelt/
and valid cached chunks are never re-requested. Pace is one request at a
time, >=7 s apart; on HTTP 429 (or an empty body, which GDELT returns
instead of an error when overloaded) the job backs off for 6 minutes and
retries the same request.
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
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PEOPLE_CSV = ROOT / "data" / "reference" / "people.csv"
RAW_DIR = ROOT / "data" / "raw" / "gdelt"
SNAP_DIR = ROOT / "data" / "snapshots"

API = "https://api.gdeltproject.org/api/v2/doc/doc"
USER_AGENT = "popindex/0.1"
WINDOW_START = "2025-01-01"
WINDOW_END = "2026-10-31"

# Chunk layouts. "half": two <=12-month chunks (a 10-month window is proven to
# work; a 22-month window once returned an empty body, possibly limiter noise).
# "full": one request per person over the whole window (fewest requests; falls
# back to halves for a person if the full-window body comes back empty).
CHUNKS_HALF = [
    ("2025-01-01", "2025-12-31"),
    ("2026-01-01", "2026-10-31"),
]
CHUNKS_FULL = [(WINDOW_START, WINDOW_END)]

MIN_INTERVAL_S = 7.0
BACKOFF_S = 360.0
MAX_BACKOFFS = 60
ATTEMPT_LOG = RAW_DIR / "_attempts.log"


def build_url(name: str, start: str, end: str) -> str:
    q = urllib.parse.quote(f'"{name}"')
    s = start.replace("-", "") + "000000"
    e = end.replace("-", "") + "235959"
    return f"{API}?query={q}&mode=timelinevolraw&format=json&startdatetime={s}&enddatetime={e}"


SOURCE_URL_TEMPLATE = (
    API + "?query=%22{NAME}%22&mode=timelinevolraw&format=json"
    "&startdatetime={START}000000&enddatetime={END}235959"
)


def cache_path(person_id: str, start: str, end: str) -> Path:
    safe = person_id.replace("/", "_")
    return RAW_DIR / f"{safe}__{start}_{end}.json"


def load_cached(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        doc = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError):
        return None
    body = doc.get("body")
    if not isinstance(body, dict) or "timeline" not in body:
        return None
    return doc


def parse_timeline(body: dict) -> dict[str, int]:
    """day ISO -> article count, summing sub-day buckets if the API returns them."""
    out: dict[str, int] = {}
    for series in body.get("timeline", []):
        for pt in series.get("data", []):
            day = pt["date"][:8]  # "20250101T000000Z" (or 15-min stamps)
            iso = f"{day[:4]}-{day[4:6]}-{day[6:8]}"
            out[iso] = out.get(iso, 0) + int(pt["value"])
    return out


class EmptyBody(Exception):
    pass


def log_attempt(msg: str) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with ATTEMPT_LOG.open("a", encoding="utf-8") as f:
        f.write(f"{ts} {msg}\n")


def fetch_chunk(url: str, state: dict, min_interval: float, backoff: float,
                max_backoffs: int) -> dict:
    """GET url with pacing + backoff. Returns parsed body. Raises EmptyBody on
    a 200 with an empty/non-timeline body (caller may split the window);
    raises RuntimeError after max_backoffs 429s/errors."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    backoffs = 0
    while True:
        wait = min_interval - (time.monotonic() - state["last_start"])
        if wait > 0:
            time.sleep(wait)
        state["last_start"] = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                raw = resp.read()
                status = resp.status
        except urllib.error.HTTPError as e:
            try:
                raw = e.read()
            except Exception:
                raw = b""
            status = e.code
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            status, raw = 0, str(e).encode()
        log_attempt(f"status={status} bytes={len(raw)} {url}")
        if status == 429 or status == 0 or (status != 200):
            backoffs += 1
            if backoffs > max_backoffs:
                raise RuntimeError(f"too many failures ({status}) for {url}")
            print(f"  [HTTP {status}] backoff {backoff/60:.1f} min (#{backoffs})", flush=True)
            time.sleep(backoff)
            continue
        if not raw.strip():
            raise EmptyBody(url)
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            raise EmptyBody(url)
        if "timeline" not in body:
            raise EmptyBody(url)
        return body


def save_chunk(pid: str, name: str, start: str, end: str, url: str, body: dict) -> None:
    doc = {
        "person_id": pid,
        "name": name,
        "url": url,
        "retrieved": datetime.now(timezone.utc).isoformat(),
        "body": body,
    }
    cache_path(pid, start, end).write_text(json.dumps(doc))


def person_done(pid: str) -> bool:
    full = cache_path(pid, *CHUNKS_FULL[0])
    if load_cached(full):
        return True
    return all(load_cached(cache_path(pid, s, e)) for s, e in CHUNKS_HALF)


def fetch_all(people: list[dict], limit: int | None, layout: str,
              min_interval: float, backoff: float, max_backoffs: int) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    state = {"last_start": 0.0}
    if limit:
        people = people[:limit]
    t0 = time.time()
    for i, person in enumerate(people):
        pid, name = person["person_id"], person["name"]
        if person_done(pid):
            continue
        chunks = [CHUNKS_FULL[0]] if layout == "full" else list(CHUNKS_HALF)
        if layout == "full" and any(load_cached(cache_path(pid, s, e)) for s, e in CHUNKS_HALF):
            # Halves already started for this person: complete them instead.
            chunks = [c for c in CHUNKS_HALF if not load_cached(cache_path(pid, *c))]
        if layout == "full" and chunks == [CHUNKS_FULL[0]]:
            fstart, fend = CHUNKS_FULL[0]
            url = build_url(name, fstart, fend)
            print(f"[{i+1}/{len(people)}] {pid} {name} {fstart}..{fend}", flush=True)
            try:
                body = fetch_chunk(url, state, min_interval, backoff, max_backoffs)
            except EmptyBody:
                print("  [empty full-window body] falling back to halves", flush=True)
                chunks = [c for c in CHUNKS_HALF if not load_cached(cache_path(pid, *c))]
            except RuntimeError as e:
                print(f"ABORT (resumable): {e}", flush=True)
                sys.exit(2)
            else:
                save_chunk(pid, name, fstart, fend, url, body)
                continue
        for start, end in chunks:
            path = cache_path(pid, start, end)
            if load_cached(path):
                continue
            url = build_url(name, start, end)
            print(f"[{i+1}/{len(people)}] {pid} {name} {start}..{end}", flush=True)
            try:
                body = fetch_chunk(url, state, min_interval, backoff, max_backoffs)
            except EmptyBody:
                print(f"  [empty body] ABORT (resumable) at {pid} {start}..{end}", flush=True)
                sys.exit(2)
            except RuntimeError as e:
                print(f"ABORT (resumable): {e}", flush=True)
                sys.exit(2)
            save_chunk(pid, name, start, end, url, body)
    dt = time.time() - t0
    print(f"fetch complete in {dt/60:.1f} min")


def rebuild_snapshot() -> tuple[int, int]:
    rows: dict[tuple[str, str], int] = {}
    docs: dict[str, list[tuple[str, dict]]] = {}
    for path in sorted(RAW_DIR.glob("Q*.json")):
        doc = load_cached(path)
        if doc is None:
            print(f"WARNING: ignoring invalid cache file {path.name}")
            continue
        docs.setdefault(doc["person_id"], []).append((path.name, doc))
    for pid, entries in docs.items():
        # Prefer the full-window chunk when present to avoid double counting.
        full = [d for n, d in entries if f"__{WINDOW_START}_{WINDOW_END}." in n]
        chosen = full if full else [d for _, d in entries]
        for doc in chosen:
            for day, value in parse_timeline(doc["body"]).items():
                if WINDOW_START <= day <= WINDOW_END:
                    rows[(pid, day)] = rows.get((pid, day), 0) + value
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    out = SNAP_DIR / "gdelt.csv.gz"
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
            "Daily article counts from GDELT DOC 2.0 mode=timelinevolraw "
            "('value': raw matching articles per day; sub-day buckets summed "
            "to days when present). Values exactly as returned; no "
            "normalisation by 'norm'. Query rule, uniform for all people, "
            "decided up-front with no per-person tuning: the quoted full "
            "'name' from data/reference/people.csv. Mononyms (e.g. \"Drake\") "
            "may include non-person noise; variant/stage names not in "
            "people.csv are not queried. One full-window request per person "
            "(falling back to <=12-month chunks when the full-window body "
            "comes back empty); raw responses cached under data/raw/gdelt/."
        ),
    }
    (SNAP_DIR / "gdelt.meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    people = {p for (p, _) in rows}
    return len(people), len(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="fetch only first N people (testing)")
    ap.add_argument("--rebuild-only", action="store_true", help="rebuild snapshot from cache, no network")
    ap.add_argument("--layout", choices=["full", "half"], default="full",
                    help="one full-window request per person (default) or two half-window ones")
    ap.add_argument("--min-interval", type=float, default=MIN_INTERVAL_S)
    ap.add_argument("--backoff", type=float, default=BACKOFF_S)
    ap.add_argument("--max-backoffs", type=int, default=MAX_BACKOFFS)
    args = ap.parse_args()
    with PEOPLE_CSV.open(newline="", encoding="utf-8") as f:
        people = list(csv.DictReader(f))
    print(f"{len(people)} people in {PEOPLE_CSV}")
    if not args.rebuild_only:
        fetch_all(people, args.limit, args.layout, args.min_interval, args.backoff, args.max_backoffs)
    n_people, n_rows = rebuild_snapshot()
    print(f"snapshot: {n_people} people, {n_rows} rows -> {SNAP_DIR / 'gdelt.csv.gz'}")


if __name__ == "__main__":
    main()
