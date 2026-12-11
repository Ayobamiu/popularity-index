"""Check the latest daily run against each source's written budget.

    uv run python scripts/check_run.py            # exit 1 on any violation

Budgets (per source, per day; docs/daily-update.md "Budgets") were set from
measured runs on 2026-11-30 with roughly 2x headroom. Freshness: the
published index (data/scores/latest.json) must be at most MAX_STALE_DAYS
behind today, and every scored source's newest extract at most its lag + 2.
Reads only local caches and data; makes no network calls.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".popindex-cache"
MAX_STALE_DAYS = 1

# source: (cache dir, lag days, {metric: max})
BUDGETS = {
    "wikipedia": ("wikipedia-extract", 1, {"bytes": 700_000_000, "scan_seconds": 450}),
    "gdelt": ("gdelt-extract", 1, {"bytes": 60_000_000, "scan_seconds": 60}),
    "hackernews": ("hackernews-extract", 1, {"requests": 120, "seconds": 300}),
    "bluesky": ("bluesky-live", 1, {"requests": 1_000, "seconds": 1_200}),
}


# Sources whose daily evidence is committed (data/v2/evidence/<source>/), with lag days.
# Bluesky is absent on purpose: its value is the count Bluesky search reports, with
# nothing behind it that could be committed or checked (METHOD.md "Sources").
EVIDENCE = {"wikipedia": 1, "gdelt": 1, "hackernews": 1, "ccnews": 1, "mastodon": 1}
V2 = ROOT / "data" / "v2"


def evidence_problems(today: date) -> list[str]:
    """Every linked evidence file exists with its sha256; each source's newest is fresh."""
    problems = []
    for src, lag in EVIDENCE.items():
        manifest = json.loads((V2 / "manifest" / f"{src}.json").read_text())
        n = 0
        for entry in manifest.get("vintages", []):
            for r in entry.get("raw") or []:
                path = V2 / r["evidence"]
                n += 1
                if not path.exists():
                    problems.append(f"{src}: evidence {r['evidence']} missing")
                elif hashlib.sha256(path.read_bytes()).hexdigest() != r["sha256"]:
                    problems.append(f"{src}: evidence {r['evidence']} changed since it was linked")
        days = sorted(f.name[:10] for f in (V2 / "evidence" / src).rglob("????-??-??*.json"))
        if not days:
            problems.append(f"{src}: no evidence committed yet")
        elif (today - date.fromisoformat(days[-1])).days > lag + 2:
            problems.append(f"{src}: newest evidence {days[-1]} is more than {lag + 2} days old")
        print(f"evidence    {src:11} newest {days[-1] if days else '-'}  linked {n}")
    return problems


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
    problems += evidence_problems(today)
    # The updater keeps going when one source's fetch fails; surface it here.
    run = V2 / "runs" / f"{today.isoformat()}.json"
    if run.exists():
        for src, entry in sorted(json.loads(run.read_text())["sources"].items()):
            if entry.get("status") == "fetch-failed":
                problems.append(f"{src}: fetch failed ({entry.get('error')})")
    print(f"published   {pub}")
    for p in problems:
        print("BUDGET/FRESHNESS FAIL:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
