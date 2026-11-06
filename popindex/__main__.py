"""Command line: `python -m popindex rank --top N --json` and `python -m popindex validate`."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import timedelta
from pathlib import Path

from popindex.index import daily_scores, rank
from popindex.sources import registry
from popindex.validate import END, START, run

ROOT = Path(__file__).resolve().parents[1]

MONTH_DAYS = 30  # month_change compares the latest score with the score 30 days earlier


def _names() -> dict[str, str]:
    with (ROOT / "data" / "reference" / "people.csv").open(newline="", encoding="utf-8") as f:
        return {r["person_id"]: r["name"] for r in csv.DictReader(f)}


def rank_rows(top: int) -> list[dict]:
    """Top-`top` rank rows from committed data (see METHOD.md "CLI trends").

    score is the daily score on the latest committed day D; day_change is
    score(D) - score(D-1) and month_change is score(D) - score(D-30), with a
    missing day counting as 0. Rows are sorted by score descending.
    """
    sources = registry()
    obs = []
    for name in sorted(sources):
        obs.extend(sources[name].fetch(None, START, END))
    if not obs:
        return []
    latest = max(o.date for o in obs)
    prev_day, prev_month = latest - timedelta(days=1), latest - timedelta(days=MONTH_DAYS)
    daily = daily_scores(obs)
    names = _names()
    scored = {p: days.get(latest, 0.0) for p, days in daily.items()}
    rows = [
        {
            "person": names.get(p, p),
            "person_id": p,
            "score": scored[p],
            "day_change": scored[p] - daily[p].get(prev_day, 0.0),
            "month_change": scored[p] - daily[p].get(prev_month, 0.0),
        }
        for p in rank(scored)[: max(0, top)]
    ]
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="popindex", description="Popularity Index CLI (offline, committed data).")
    sub = ap.add_subparsers(dest="command", required=True)
    r = sub.add_parser("rank", help="rank people by the latest daily score, with trends")
    r.add_argument("--top", type=int, default=20, help="how many rows to print (default 20)")
    r.add_argument("--json", action="store_true", help="print a JSON list of rows")
    sub.add_parser("validate", help="print outside-validation metrics as JSON")
    args = ap.parse_args(argv)
    if args.command == "rank":
        rows = rank_rows(args.top)
        if args.json:
            json.dump(rows, sys.stdout, indent=2)
            sys.stdout.write("\n")
        else:
            width = max([len(row["person"]) for row in rows] + [6])
            print(f"{'person':<{width}} {'score':>7} {'day':>7} {'month':>7}")
            for row in rows:
                print(f"{row['person']:<{width}} {row['score']:>7.4f} {row['day_change']:>+7.4f} {row['month_change']:>+7.4f}")
        return 0
    json.dump(run(offline=True), sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
