"""Build data/snapshots/ccnews.csv.gz from Common Crawl News WARC files (keyless).

    PYTHONPATH=. uv run python scripts/refresh_ccnews.py --start 2026-11-05 --end 2026-11-05 [--workers 2]

Each WARC (about 1 GB) is streamed, never stored; its per-file summary (per UTC day: HTML
response count and, per person, the 16-hex SHA-1 prefixes of matching article URLs) is cached
under data/raw/ccnews/<YYYY>/<MM>/<file>.json. A killed run resumes at the next unscanned file.
``--workers`` caps concurrent HTTP streams (default 2). See popindex/sources/ccnews.py for route,
terms and the uniform name rule.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from popindex.sources import ccnews

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "ccnews"
SNAP = ROOT / "data" / "snapshots"


def _scan(path: str) -> str:
    ccnews.scan_file(path, RAW, ccnews.Matcher(ccnews.load_people()))
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args(argv)
    start, end = date.fromisoformat(args.start), date.fromisoformat(args.end)
    people = ccnews.load_people()
    paths: list[str] = []
    for y, m in ccnews._months(start - timedelta(days=1), end + timedelta(days=1)):
        paths += ccnews.list_paths(y, m)
    needed: list[str] = []
    day = start
    while day <= end:
        files = ccnews.files_for_day(paths, day)
        if files is None:
            raise SystemExit(f"{day} is not complete yet")
        needed += [p for p in files if p not in needed]
        day += timedelta(days=1)
    todo = [p for p in needed if not ccnews.summary_path(RAW, p).exists()]
    print(f"{len(needed)} files, {len(todo)} to scan", flush=True)
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as pool:
        for done in pool.map(_scan, todo):
            print("scanned", done, flush=True)
    obs = ccnews.pull_days(start, end, RAW, people)  # all summaries cached now: no network
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["person_id", "date", "value"])
    for o in obs:
        w.writerow([o.person_id, o.date.isoformat(), int(o.value)])
    with gzip.GzipFile(SNAP / "ccnews.csv.gz", "wb", mtime=0) as f:
        f.write(buf.getvalue().encode("utf-8"))
    days = sorted({o.date for o in obs})
    meta = {
        "source_url_template": ccnews.BASE + "crawl-data/CC-NEWS/{YYYY}/{MM}/warc.paths.gz",
        "retrieved": datetime.now(timezone.utc).date().isoformat(),
        "window": f"{days[0].isoformat()}..{days[-1].isoformat()}",
        "terms_url": "https://commoncrawl.org/terms-of-use",
        "files": needed,
        "notes": (
            "Distinct article URLs per person per UTC day (by WARC-Date) among HTTP-200 HTML "
            "responses in Common Crawl News whose page contains the person's full name as a whole "
            "phrase (people.csv name, NFC, lower-cased; uniform rule). Only counts and URL hashes "
            "stored, never article text. Per-file summaries: data/raw/ccnews/. "
            f"People: {len(people)}."
        ),
    }
    (SNAP / "ccnews.meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(obs)} rows, days {days[0]}..{days[-1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
