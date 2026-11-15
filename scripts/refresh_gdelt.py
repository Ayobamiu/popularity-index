"""Fetch daily global news-mention volume from GDELT.

Two routes produce the same quantity (daily article counts per person):

* ``--route bulk`` (default; produced the committed snapshot): downloads the
  daily GDELT 1.0 GKG files (``https://data.gdeltproject.org/gkg/YYYYMMDD.gkg.csv.zip``,
  one row per article) and counts, per person per day, the articles whose
  PERSONS list names them. Match rule since b-g3-gdelt (owner-approved W3
  policy P, decisions/w3-names.md; GDELT details in
  decisions/w3-context-gdelt.md): an alias from the committed W3 alias table
  must equal a **whole entry** of the folded PERSONS list, and
  ``popindex.names.policy.attribute_document`` decides who it counts for
  (unique alias: directly; ambiguous alias: only when exactly one candidate's
  fixed context term is in the row's PERSONS + ORGANIZATIONS). Each row counts
  once per person; the day's value is the sum of NUMARTS over counted rows.
  The v1 rule (folded full name as a *substring* of the PERSONS field) is kept
  as ``parse_gkg_zip_v1`` for the red-team record (R2-8 a) only.
* ``--route doc``: the GDELT DOC 2.0 API (``mode=timelinevolraw``), one
  quoted-name query per person per chunk. Kept for when the API recovers;
  as of 2026-11-06 it 429s ~everything from our network (~1 success/hour),
  which is why the snapshot uses the bulk route instead. Same corpus
  family (GDELT news), same quantity (daily matching-article counts).

Usage:
    uv run python scripts/refresh_gdelt.py [--route bulk] [--rebuild-only]

Both routes are resumable: bulk day-caches live under data/raw/gdelt/bulk/
(one JSON per day, committed for reproducibility) and DOC chunks under
data/raw/gdelt/; valid caches are never re-requested. Bulk caches are
stamped with the matcher id, P's parameters_sha256 and the alias table's
sha256; a cache made under another matcher is not reused.

``--workers N`` downloads N days in parallel (bulk route). Days GDELT itself
lacks (HTTP 404 on bulk; gaps in DOC timelines) yield no rows.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import sys
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from popindex import resolve  # noqa: E402
from popindex.sources import gdelt_gkg  # noqa: E402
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
EMPTY_RETRIES = 5

BULK_URL_TEMPLATE = "https://data.gdeltproject.org/gkg/{YYYYMMDD}.gkg.csv.zip"
BULK_DIR = RAW_DIR / "bulk-p"  # v1 substring-rule caches lived in data/raw/gdelt/bulk/
BULK_INTERVAL_S = 1.0
BULK_RETRIES = 5
BULK_BACKOFF_S = 30.0

# Letters with no NFKD decomposition that GDELT's ASCII-leaning PERSONS
# extraction folds anyway (applied before NFKD stripping, both sides).
_EXTRA_FOLD = str.maketrans({
    "ı": "i", "ł": "l", "ø": "o", "ð": "d", "þ": "th", "đ": "d",
    "ß": "ss", "æ": "ae", "œ": "oe", "ŋ": "n", "ħ": "h",
})


def fold(s: str) -> str:
    """Lowercase + strip diacritics, matching GDELT PERSONS normalisation."""
    s = s.lower().translate(_EXTRA_FOLD)
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))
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
            body = None
            for attempt in range(1, EMPTY_RETRIES + 1):
                try:
                    body = fetch_chunk(url, state, min_interval, backoff, max_backoffs)
                    break
                except EmptyBody:
                    # GDELT returns 200 with an empty/non-JSON body when
                    # overloaded; a genuine no-coverage person still returns
                    # a timeline object. Back off and retry the same chunk.
                    print(f"  [empty body] backoff {backoff/60:.1f} min, "
                          f"retry {attempt}/{EMPTY_RETRIES}", flush=True)
                    time.sleep(backoff)
                except RuntimeError as e:
                    print(f"ABORT (resumable): {e}", flush=True)
                    sys.exit(2)
            if body is None:
                print(f"  [empty body persists] ABORT (resumable) at {pid} {start}..{end}",
                      flush=True)
                sys.exit(2)
            save_chunk(pid, name, start, end, url, body)
    dt = time.time() - t0
    print(f"fetch complete in {dt/60:.1f} min")


class MissingDay(Exception):
    pass


def bulk_day_url(day: str) -> str:
    return BULK_URL_TEMPLATE.format(YYYYMMDD=day.replace("-", ""))


def bulk_cache_path(day: str) -> Path:
    return BULK_DIR / f"{day}.json"


def load_bulk_day(day: str, stamp: dict | None = None) -> dict | None:
    path = bulk_cache_path(day)
    if not path.exists():
        return None
    try:
        doc = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError):
        return None
    if doc.get("day") != day or doc.get("status") not in ("ok", "missing"):
        return None
    if doc["status"] == "ok" and not isinstance(doc.get("counts"), dict):
        return None
    if doc["status"] == "ok" and stamp is not None and doc.get("stamp") != stamp:
        return None
    return doc


def matcher_stamp() -> dict:
    """What the bulk counts were derived with; caches must match it to be reused."""
    h = hashlib.sha256(resolve.DEFAULT_ALIASES.read_bytes()).hexdigest()
    return {
        "matcher": gdelt_gkg.MATCHER_ID,
        "policy": "P",
        "parameters_sha256": resolve.parameters_sha256(resolve.policy_parameters()),
        "aliases_sha256": h,
        "context_fields": list(gdelt_gkg.CONTEXT_FIELDS),
    }


def parse_gkg_zip(path: Path, index: resolve.AliasIndex) -> tuple[dict[str, int], int]:
    """(person_id -> summed NUMARTS, n_rows) under policy P (whole PERSONS entries)."""
    return gdelt_gkg.parse_gkg_zip(path, index)


def parse_gkg_zip_v1(path: Path, folded: list[tuple[str, str]]) -> tuple[dict[str, int], int]:
    """v1 rule, NOT used for the snapshot since b-g3-gdelt: folded full name as a
    substring of the folded PERSONS field (the R2-8 a leak). Kept so the red-team
    record can still exercise it. ``folded`` is (person_id, folded name)."""
    counts: dict[str, int] = {}
    n_rows = 0
    with zipfile.ZipFile(path) as z:
        with z.open(z.namelist()[0]) as f:
            header = f.readline().decode("utf-8", "replace").rstrip("\n").split("\t")
            pi, ni = header.index("PERSONS"), header.index("NUMARTS")
            for line in f:
                parts = line.decode("utf-8", "replace").rstrip("\n").split("\t")
                if len(parts) <= pi:
                    continue
                n_rows += 1
                persons = parts[pi]
                if not persons:
                    continue
                try:
                    numarts = int(parts[ni])
                except ValueError:
                    numarts = 1
                pl = fold(persons)
                for pid, name in folded:
                    if name in pl:
                        counts[pid] = counts.get(pid, 0) + numarts
    return counts, n_rows


def fetch_bulk_day(day: str, index: resolve.AliasIndex, stamp: dict) -> dict:
    """Download + parse one GKG day. Raises MissingDay on HTTP 404."""
    url = bulk_day_url(day)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last_err: str = ""
    for attempt in range(1, BULK_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                if resp.status == 404:
                    raise MissingDay(day)
                if resp.status != 200:
                    raise OSError(f"HTTP {resp.status}")
                h = hashlib.sha256()
                with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
                    tmp_path = Path(tmp.name)
                    while True:
                        chunk = resp.read(1 << 20)
                        if not chunk:
                            break
                        h.update(chunk)
                        tmp.write(chunk)
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise MissingDay(day)
            last_err = f"HTTP {e.code}"
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last_err = str(e)[:120]
        if attempt < BULK_RETRIES:
            time.sleep(BULK_BACKOFF_S)
    else:
        raise RuntimeError(f"{day}: {BULK_RETRIES} failed attempts ({last_err})")
    try:
        counts, n_rows = parse_gkg_zip(tmp_path, index)
    finally:
        tmp_path.unlink(missing_ok=True)
    return {
        "day": day,
        "status": "ok",
        "url": url,
        "retrieved": datetime.now(timezone.utc).isoformat(),
        "sha256": h.hexdigest(),
        "n_rows": n_rows,
        "stamp": stamp,
        "counts": counts,
    }


def run_bulk(people: list[dict], days: list[str] | None, workers: int = 1) -> None:
    BULK_DIR.mkdir(parents=True, exist_ok=True)
    index = resolve.load_alias_index()
    stamp = matcher_stamp()
    if days is None:
        days = []
        d = date.fromisoformat(WINDOW_START)
        end = date.fromisoformat(WINDOW_END)
        while d <= end:
            days.append(d.isoformat())
            d += timedelta(days=1)
    t0 = time.time()
    todo = [d for d in days if not load_bulk_day(d, stamp)]
    done = len(days) - len(todo)

    def one(item: tuple[int, str]) -> None:
        i, day = item
        if BULK_INTERVAL_S:
            time.sleep(BULK_INTERVAL_S)
        try:
            doc = fetch_bulk_day(day, index, stamp)
        except MissingDay:
            doc = {"day": day, "status": "missing", "url": bulk_day_url(day),
                   "retrieved": datetime.now(timezone.utc).isoformat()}
            print(f"[{i+1}/{len(todo)}] {day} MISSING (404, no GDELT data)", flush=True)
        except RuntimeError as e:
            print(f"[{i+1}/{len(todo)}] {day} FAILED (resumable): {e}", flush=True)
            return
        else:
            print(f"[{i+1}/{len(todo)}] {day} rows={doc['n_rows']} "
                  f"matched={len(doc['counts'])}", flush=True)
        tmp = bulk_cache_path(day).with_suffix(".tmp")
        tmp.write_text(json.dumps(doc))
        tmp.replace(bulk_cache_path(day))

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        list(pool.map(one, enumerate(todo)))
    done = sum(1 for d in days if load_bulk_day(d, stamp))
    dt = time.time() - t0
    print(f"bulk fetch complete: {done}/{len(days)} days in {dt/60:.1f} min")


def rebuild_snapshot_bulk() -> tuple[int, int, int]:
    """Dense snapshot: every person x every ok day (zeros explicit)."""
    with PEOPLE_CSV.open(newline="", encoding="utf-8-sig") as f:
        pids = [r["person_id"] for r in csv.DictReader(f)]
    stamp = matcher_stamp()
    ok_days: list[str] = []
    counts: dict[tuple[str, str], int] = {}
    for path in sorted(BULK_DIR.glob("*.json")):
        doc = load_bulk_day(path.stem, stamp)
        if doc is None or doc["status"] != "ok":
            continue
        ok_days.append(doc["day"])
        for pid, value in doc["counts"].items():
            counts[(pid, doc["day"])] = value
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    out = SNAP_DIR / "gdelt.csv.gz"
    with gzip.open(out, "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["person_id", "date", "value"])
        for day in sorted(ok_days):
            for pid in sorted(pids):
                w.writerow([pid, day, counts.get((pid, day), 0)])
    meta = {
        "source_url_template": BULK_URL_TEMPLATE,
        "retrieved": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "window": f"{WINDOW_START}..{WINDOW_END}",
        "notes": (
            "Daily article counts from GDELT 1.0 GKG daily files (one row per "
            "article). Day value = sum of NUMARTS over rows counted for the "
            "person under owner-approved W3 policy P (decisions/w3-names.md, "
            "decisions/w3-context-gdelt.md): an alias from data/v2/aliases.csv.gz "
            "equals a whole entry of the folded PERSONS list (no substring "
            "match); unique aliases count directly, ambiguous aliases only when "
            "exactly one candidate's fixed context term is in the row's PERSONS "
            "+ ORGANIZATIONS; each row counts once per person. Uniform rule for "
            "all people with no per-person tuning. Zero rows are explicit; "
            "days GDELT lacks (HTTP 404) have no rows. Route rationale: the "
            "GDELT DOC 2.0 API (mode=timelinevolraw, quoted-name queries) is "
            "the preferred recipe but 429-throttled to ~1 success/hour from "
            "our network as of 2026-11-06, so the snapshot uses GDELT's bulk "
            "files measuring the same corpus family and quantity; see "
            "--route doc and logbook/2026-11-05-build-source-gdelt.md."
        ),
    }
    meta["matcher"] = stamp
    (SNAP_DIR / "gdelt.meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    return len(pids), len(ok_days), len(ok_days) * len(pids)


def crosscheck() -> None:
    """Compare DOC API chunks against bulk day-caches on overlapping days."""
    import math
    import random
    bulk: dict[tuple[str, str], float] = {}
    for path in sorted(BULK_DIR.glob("*.json")):
        doc = load_bulk_day(path.stem)
        if doc is None or doc.get("status") != "ok":
            continue
        for pid, v in doc["counts"].items():
            bulk[(pid, doc["day"])] = float(v)
    ok_days = {p.stem for p in BULK_DIR.glob("*.json")
               if (load_bulk_day(p.stem) or {}).get("status") == "ok"}
    pairs: list[tuple[float, float]] = []
    for path in sorted(RAW_DIR.glob("Q*.json")):
        doc = load_cached(path)
        if doc is None:
            continue
        for day, value in parse_timeline(doc["body"]).items():
            if day in ok_days:
                pairs.append((float(value), bulk.get((doc["person_id"], day), 0.0)))
    print(f"overlapping person-days: {len(pairs)}")
    if len(pairs) < 3:
        print("not enough overlap for correlation")
        return
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    cov = sum((x - mx) * (y - my) for x, y in pairs)
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    r = cov / math.sqrt(vx * vy) if vx and vy else float("nan")
    print(f"DOC-vs-bulk Pearson r = {r:.3f} over {len(pairs)} person-days")
    random.seed(7)
    print("sample (doc, bulk):", random.sample(pairs, min(8, len(pairs))))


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
    ap.add_argument("--route", choices=["bulk", "doc"], default="bulk",
                    help="bulk daily GKG files (default) or DOC 2.0 API")
    ap.add_argument("--limit", type=int, default=None, help="fetch only first N people (testing, doc route)")
    ap.add_argument("--days", default=None,
                    help="comma-separated YYYY-MM-DD list (testing, bulk route)")
    ap.add_argument("--rebuild-only", action="store_true", help="rebuild snapshot from cache, no network")
    ap.add_argument("--crosscheck", action="store_true",
                    help="compare DOC chunks vs bulk caches, then exit")
    ap.add_argument("--layout", choices=["full", "half"], default="full",
                    help="one full-window request per person (default) or two half-window ones")
    ap.add_argument("--workers", type=int, default=1, help="parallel day downloads (bulk route)")
    ap.add_argument("--min-interval", type=float, default=MIN_INTERVAL_S)
    ap.add_argument("--backoff", type=float, default=BACKOFF_S)
    ap.add_argument("--max-backoffs", type=int, default=MAX_BACKOFFS)
    args = ap.parse_args()
    if args.crosscheck:
        crosscheck()
        return
    with PEOPLE_CSV.open(newline="", encoding="utf-8-sig") as f:
        people = list(csv.DictReader(f))
    print(f"{len(people)} people in {PEOPLE_CSV}")
    if args.route == "bulk":
        days = args.days.split(",") if args.days else None
        if not args.rebuild_only:
            run_bulk(people, days, args.workers)
        n_people, n_days, n_rows = rebuild_snapshot_bulk()
        print(f"snapshot: {n_people} people x {n_days} days, {n_rows} rows -> "
              f"{SNAP_DIR / 'gdelt.csv.gz'}")
    else:
        if not args.rebuild_only:
            fetch_all(people, args.limit, args.layout, args.min_interval,
                      args.backoff, args.max_backoffs)
        n_people, n_rows = rebuild_snapshot()
        print(f"snapshot: {n_people} people, {n_rows} rows -> {SNAP_DIR / 'gdelt.csv.gz'}")


if __name__ == "__main__":
    main()
