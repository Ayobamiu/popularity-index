#!/usr/bin/env python3
"""W3 (owner-approved Q3): Wikipedia redirect pageviews for redirects that pass P's uniqueness rule.

Owner answer recorded in decisions/w3-names.md: "Q3 yes" — add views of
Wikipedia redirects to a person's Wikipedia count, *only* for redirects that
pass the uniqueness rule (research C2, ``popindex.resolve.AliasIndex.is_unique``,
pinned by ``parameters_sha256``). Redirects that fail it (shared names,
disambiguation, relatives that collide) are not counted.

Recipe:
  1. Redirect rows come from the committed alias table ``data/v2/aliases.csv.gz``
     (kind=redirect; main namespace, no section fragment; v1's top-10 language
     editions; built by scripts/build_aliases.py).
  2. Keep a row only if ``popindex.names.policy.redirect_counts(row)`` is true
     (C2 uniqueness on the redirect title's fold, same QID as the row).
  3. Fetch daily pageviews (agent=user, all-access) over the v1 Wikipedia window
     2025-01-01..2026-10-31, one request per redirect title, same endpoint as
     scripts/refresh_wikipedia.py (404 = no views = 0).
  4. Day value per person = sum over that person's counted redirects.

Outputs:
  data/snapshots/wikipedia.csv.gz              rewritten: main-article views (rebuilt
        offline from the committed raw cache by scripts/refresh_wikipedia.py helpers)
        + the redirect views below; this is the file the index scores
  data/snapshots/wikipedia_redirects.csv.gz    person_id,date,value (nonzero days only)
  data/snapshots/wikipedia_redirects.meta.json provenance
  data/raw/wikipedia/redirects/<QID>.json.gz    compact raw cache:
        {"<lang>:<title>": {"YYYY-MM-DD": views, ...}}   (nonzero days, API values verbatim)

Main-article views alone = wikipedia.csv.gz minus wikipedia_redirects.csv.gz
(exact integers), and ``scripts/refresh_wikipedia.py --offline`` reproduces the
combined file. Stdlib only; honours Retry-After on 429.

Usage:
  uv run python scripts/refresh_wikipedia_redirects.py            # full refresh (resumes from cache)
  uv run python scripts/refresh_wikipedia_redirects.py --people 3 # smoke test
  uv run python scripts/refresh_wikipedia_redirects.py --offline  # rebuild snapshot from cache
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from popindex.names import policy  # noqa: E402

RAW_DIR = ROOT / "data" / "raw" / "wikipedia" / "redirects"
SNAPSHOT = ROOT / "data" / "snapshots" / "wikipedia_redirects.csv.gz"
META = ROOT / "data" / "snapshots" / "wikipedia_redirects.meta.json"

USER_AGENT = "popindex/0.2 (+https://github.com/ayobamiu; W3 redirect pageviews)"
API_START, API_END = "20250101", "20261031"
TEMPLATE = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
    "{project}/all-access/user/{title}/daily/" + API_START + "/" + API_END
)
WORKERS = 4


def _get(url: str) -> tuple[int, bytes]:
    backoff = 20.0
    for attempt in range(8):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return 404, b""
            if e.code == 429 or 500 <= e.code < 600:
                try:
                    wait = float(e.headers.get("Retry-After", backoff))
                except (TypeError, ValueError):
                    wait = backoff
                wait = min(max(wait, backoff), 600.0)
                print(f"  HTTP {e.code}; backing off {wait:.0f}s (attempt {attempt + 1})", flush=True)
                time.sleep(wait)
                backoff = min(backoff * 2, 600.0)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            print(f"  network error {e}; backing off {backoff:.0f}s", flush=True)
            time.sleep(backoff)
            backoff = min(backoff * 2, 600.0)
    raise RuntimeError(f"gave up: {url[:120]}")


def fetch_title(lang: str, title: str) -> dict[str, int]:
    """Nonzero daily views {YYYY-MM-DD: views} for one redirect title."""
    project = f"{lang}.wikipedia.org"
    url = TEMPLATE.format(project=project, title=urllib.parse.quote(title, safe=""))
    status, body = _get(url)
    if status == 404:
        return {}
    out: dict[str, int] = {}
    for item in json.loads(body).get("items", []):
        v = int(item["views"])
        if v:
            ts = item["timestamp"]
            out[f"{ts[0:4]}-{ts[4:6]}-{ts[6:8]}"] = v
    return out


def _cache_path(qid: str) -> Path:
    return RAW_DIR / f"{qid}.json.gz"


def _load_cache(qid: str) -> dict[str, dict[str, int]] | None:
    p = _cache_path(qid)
    if not p.exists():
        return None
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return json.load(f)


def _save_cache(qid: str, data: dict[str, dict[str, int]]) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    with gzip.GzipFile(_cache_path(qid), "wb", mtime=0) as gz:
        gz.write(json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8"))


def combine(totals: dict[tuple[str, str], int]) -> int:
    """Rewrite wikipedia.csv.gz = main-article views (raw cache) + redirect views.

    Main-article views are rebuilt offline from data/raw/wikipedia/ with the
    v1 recipe's own helpers, so re-running never double-counts. Returns the
    number of person-days that changed.
    """
    sys.path.insert(0, str(ROOT / "scripts"))
    import refresh_wikipedia as rw  # noqa: PLC0415

    people = rw.load_people()
    sitelinks = rw.fetch_sitelinks([p["person_id"] for p in people])
    missing = [p["person_id"] for p in people if not rw._is_complete(p, sitelinks)]  # noqa: SLF001
    if missing:
        raise SystemExit(f"main-article raw cache incomplete for {missing}; run refresh_wikipedia.py")
    changed = 0
    snap = ROOT / "data" / "snapshots" / "wikipedia.csv.gz"
    with gzip.open(snap, "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["person_id", "date", "value"])
        for person in people:
            pid = person["person_id"]
            per_day: dict[str, int] = {}
            for lang, title in rw.choose_languages(sitelinks.get(pid, {}), person["enwiki_title"]):
                for item in rw.fetch_pageviews(lang, title).get("items", []):
                    ts = item["timestamp"]
                    day = f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}"
                    per_day[day] = per_day.get(day, 0) + int(item["views"])
            for d in rw.all_dates():
                key = d.isoformat()
                extra = totals.get((pid, key), 0)
                changed += bool(extra)
                w.writerow([pid, key, per_day.get(key, 0) + extra])
    meta_path = ROOT / "data" / "snapshots" / "wikipedia.meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["notes"] = meta["notes"].split(" W3 redirects:")[0] + (
        " W3 redirects: value = main-article views + views of Wikipedia redirects that pass the "
        "W3 uniqueness rule C2 (owner answer Q3 'yes', decisions/w3-names.md); the redirect part "
        "is data/snapshots/wikipedia_redirects.csv.gz (see its meta.json), so main-article views "
        "alone = this file minus that one."
    )
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return changed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--people", type=int, default=None, help="limit to first N people (smoke)")
    ap.add_argument("--offline", action="store_true", help="rebuild snapshot from cache only")
    args = ap.parse_args(argv)

    counted, stats = policy.counted_redirects()
    qids = sorted(counted)
    if args.people:
        qids = qids[: args.people]

    totals: dict[tuple[str, str], int] = {}
    missing_people: list[str] = []
    for i, qid in enumerate(qids, 1):
        titles = counted[qid]
        cache = _load_cache(qid)
        want = {f"{lang}:{title}" for lang, title in titles}
        if cache is None or set(cache) != want:
            if args.offline:
                missing_people.append(qid)
                continue
            cache = {k: v for k, v in (cache or {}).items() if k in want}
            todo = sorted(want - set(cache))
            with ThreadPoolExecutor(WORKERS) as ex:
                results = ex.map(lambda k: (k, fetch_title(*k.split(":", 1))), todo)
                for k, days in results:
                    cache[k] = days
            _save_cache(qid, cache)
            print(f"[{i}/{len(qids)}] {qid}: {len(todo)} redirect titles fetched", flush=True)
        for days in cache.values():
            for d, v in days.items():
                totals[(qid, d)] = totals.get((qid, d), 0) + v

    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    with gzip.GzipFile(SNAPSHOT, "wb", mtime=0) as gz:
        lines = ["person_id,date,value"] + [
            f"{q},{d},{v}" for (q, d), v in sorted(totals.items())
        ]
        gz.write(("\n".join(lines) + "\n").encode("utf-8"))
    meta = {
        "source_url_template": TEMPLATE,
        "retrieved": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window": "2025-01-01..2026-10-31",
        "decision": "decisions/w3-names.md (owner answer Q3: yes)",
        "selection": stats,
        "people": len(qids),
        "people_missing_from_cache": missing_people,
        "notes": (
            "Daily pageviews (agent=user, all-access) of Wikipedia redirects whose title passes "
            "the W3 uniqueness rule C2 (popindex.resolve.AliasIndex.is_unique, parameters pinned), "
            "summed per person; only nonzero days are written (absent = 0). Redirect list = "
            "kind=redirect rows of data/v2/aliases.csv.gz (main namespace, no fragment, v1 top-10 "
            "languages). Values are exactly what the API returned. Added to the main-article "
            "Wikipedia snapshot by popindex/sources/wikipedia.py. User-Agent: " + USER_AGENT
        ),
    }
    META.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {SNAPSHOT.relative_to(ROOT)}: {len(totals)} nonzero person-days; "
          f"missing={len(missing_people)}")
    if missing_people or args.people:
        print("not combining into wikipedia.csv.gz (smoke run or incomplete cache)")
        return 1 if missing_people else 0
    print(f"wikipedia.csv.gz rewritten; {combine(totals)} person-days gained redirect views")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
