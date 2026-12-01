"""Check the latest daily run against each source's written budget.

    uv run python scripts/check_run.py            # exit 1 on any violation

Budgets (per source, per day; docs/daily-update.md "Budgets") were set from
measured runs on 2026-11-30 with roughly 2x headroom. Freshness: the
published index (data/scores/latest.json) must be at most MAX_STALE_DAYS
behind today, and every scored source's newest extract at most its lag + 2.
Reads only local caches and data; makes no network calls.
"""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".popindex-cache"
MAX_STALE_DAYS = 4

# source: (cache dir, lag days, {metric: max})
BUDGETS = {
    "wikipedia": ("wikipedia-extract", 1, {"bytes": 700_000_000, "scan_seconds": 180}),
    "gdelt": ("gdelt-extract", 1, {"bytes": 60_000_000, "scan_seconds": 60}),
    "hackernews": ("hackernews-extract", 1, {"requests": 120, "seconds": 300}),
    "bluesky": ("bluesky-live", 1, {"requests": 1_000, "seconds": 1_200}),
}


def newest(dirname: str) -> tuple[date, dict] | None:
    files = sorted((CACHE / dirname).glob("????-??-??.json"))
    if not files:
        return None
    f = files[-1]
    return date.fromisoformat(f.stem), json.loads(f.read_text())


def main() -> int:
    today = datetime.now(timezone.utc).date()
    problems: list[str] = []
    latest = json.loads((ROOT / "data" / "scores" / "latest.json").read_text())
    pub = date.fromisoformat(latest["date"])
    if (today - pub).days > MAX_STALE_DAYS:
        problems.append(f"index is stale: published day {pub}, today {today}")
    for src, (dirname, lag, limits) in BUDGETS.items():
        got = newest(dirname)
        if got is None:
            problems.append(f"{src}: no live extract yet")
            continue
        day, doc = got
        if (today - day).days > lag + 2:
            problems.append(f"{src}: newest day {day} is more than {lag + 2} days old")
        for metric, cap in limits.items():
            if metric not in doc:  # a budget that is not recorded cannot pass
                problems.append(f"{src} {day}: {metric} not recorded")
            elif doc[metric] > cap:
                problems.append(f"{src} {day}: {metric}={doc[metric]} over budget {cap}")
        print(f"{src:11} {day}  " + "  ".join(f"{m}={doc.get(m)}" for m in limits))
    ccnews = sorted((CACHE / "ccnews-raw").rglob("CC-NEWS-*.json"))
    if ccnews:
        stamp = ccnews[-1].name[8:16]
        newest_cc = date(int(stamp[:4]), int(stamp[4:6]), int(stamp[6:8]))
        print(f"ccnews      newest file {newest_cc}")
        if (today - newest_cc).days > 4:
            problems.append(f"ccnews: newest scanned file {newest_cc} is more than 4 days old")
    print(f"published   {pub}")
    for p in problems:
        print("BUDGET/FRESHNESS FAIL:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
