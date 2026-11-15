"""Command line: `python -m popindex rank --top N --json`, `history`, `validate`, research CLIs (e.g. `resolve-eval`)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from popindex.index import MONTH_DAYS
from popindex.queries import day_trend_rows, load_people, run_history, run_rank
from popindex.sources import registry
from popindex.validate import END, START, run

ROOT = Path(__file__).resolve().parents[1]


def rank_rows(top: int) -> list[dict]:
    """Top-`top` rank rows from committed data (see METHOD.md "CLI trends").

    score is the daily score on the latest committed day D; day_change is
    score(D) - score(D-1) and month_change is period_score(D-29..D) -
    period_score(D-59..D-30) (option B; decisions/redteam-fixes.md), with a
    missing day counting as 0 inside each window. Rows are sorted by score
    descending. Built via :func:`popindex.queries.day_trend_rows`.
    """
    sources = registry()
    obs = []
    for name in sorted(sources):
        obs.extend(sources[name].fetch(None, START, END))
    return day_trend_rows(obs, load_people(), top)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="popindex", description="Popularity Index CLI (offline, committed data).")
    sub = ap.add_subparsers(dest="command", required=True)
    r = sub.add_parser("rank", help="rank people by the latest daily score, with trends")
    r.add_argument("--top", type=int, default=20, help="how many rows to print (default 20)")
    r.add_argument("--json", action="store_true", help="print a JSON list of rows")
    r.add_argument("--date", default=None, help="rank by the daily score on date D (YYYY-MM-DD)")
    r.add_argument("--from", dest="from_", default=None, help="period start A (YYYY-MM-DD; with --to)")
    r.add_argument("--to", default=None, help="period end B (YYYY-MM-DD; with --from)")
    r.add_argument("--month", default=None, help="rank by the period score over month YYYY-MM")
    r.add_argument("--person", default=None, help="show one person's rank and score (QID or name)")
    r.add_argument(
        "--country",
        default=None,
        help="location lens: ISO 3166-1 alpha-2 country (e.g. FR); uses located sources only",
    )
    r.add_argument(
        "--region",
        default=None,
        help="location lens: comma-separated ISO countries (e.g. FR,DE,IT); sum-then-rank",
    )
    r.add_argument("--format", choices=("json", "csv"), default=None, help="output format (default: table)")
    r.add_argument("--out", default=None, help="write output to FILE instead of stdout")
    h = sub.add_parser("history", help="one person's daily score series")
    h.add_argument("--person", required=True, help="person QID or name")
    h.add_argument("--from", dest="from_", default=None, help="series start (YYYY-MM-DD; default: window start)")
    h.add_argument("--to", default=None, help="series end (YYYY-MM-DD; default: window end)")
    h.add_argument(
        "--country",
        default=None,
        help="location lens: ISO 3166-1 alpha-2 country (e.g. FR)",
    )
    h.add_argument(
        "--region",
        default=None,
        help="location lens: comma-separated ISO countries (e.g. FR,DE,IT)",
    )
    h.add_argument("--format", choices=("json", "csv"), default=None, help="output format (default: table)")
    h.add_argument("--out", default=None, help="write output to FILE instead of stdout")
    sub.add_parser("validate", help="print outside-validation metrics as JSON")
    ab = sub.add_parser(
        "audit-bias",
        help="W8 shared-bias audit report (read-only; writes reports/bias-audit.md)",
    )
    ab.add_argument(
        "--out-dir",
        default=str(ROOT / "reports"),
        help="directory for bias-audit.md + bias-audit.json (default: reports/)",
    )
    u = sub.add_parser("update", help="fetch latest days, append vintages, recompute scores")
    u.add_argument("--date", default=None, help="today D (YYYY-MM-DD; default: current UTC date)")
    u.add_argument("--offline", action="store_true", help="use cached data only; never hit the network")
    u.add_argument(
        "--sources",
        default=None,
        help="comma-separated source names (default: registered non-opt-in sources)",
    )
    u.add_argument("--as-of", default=None, help="print the index as known on day X (YYYY-MM-DD); read-only")
    u.add_argument("--gaps", action="store_true", help="print outstanding gaps per source; read-only")
    dv = sub.add_parser("discover", help="W1 research: list candidate people per entry rule (research data only)")
    dv.add_argument("--rule", required=True, help="wiki-top, gdelt-persons, wikidata-humans, or all")
    dv.add_argument("--date", required=True, help="day D (YYYY-MM-DD)")
    dv.add_argument("--out-dir", default=str(ROOT / "research" / "v2" / "data"), help="CSV output directory")
    re_ = sub.add_parser(
        "resolve-eval",
        help="W3 research: evaluate name-resolver policies R/P/B on labelled mentions (no score changes)",
    )
    re_.add_argument("--aliases", default=None, help="aliases.csv.gz path (default: data/v2/aliases.csv.gz)")
    re_.add_argument("--people", default=None, help="people.csv path")
    re_.add_argument("--mentions", default=None, help="mentions.csv path")
    re_.add_argument("--out-json", default=None, help="results JSON path")
    re_.add_argument("--out-md", default=None, help="results Markdown path")
    args = ap.parse_args(argv)
    if args.command == "resolve-eval":
        from popindex import resolve

        return resolve.main(
            [
                "--aliases", args.aliases or str(resolve.DEFAULT_ALIASES),
                "--people", args.people or str(resolve.DEFAULT_PEOPLE),
                "--mentions", args.mentions or str(resolve.DEFAULT_MENTIONS),
                "--out-json", args.out_json or str(resolve.DEFAULT_RESULTS_JSON),
                "--out-md", args.out_md or str(resolve.DEFAULT_RESULTS_MD),
            ]
        )
    if args.command == "discover":
        from popindex.discovery import run_cli as run_discover

        return run_discover(args.rule, args.date, Path(args.out_dir))
    if args.command == "audit-bias":
        from popindex.audit_bias import main as run_audit_bias

        return run_audit_bias([args.out_dir])
    if args.command == "update":
        from popindex.update import run_cli_args

        return run_cli_args(args.date, args.offline, args.sources, args.as_of, args.gaps)
    if args.command == "rank":
        if (
            args.date
            or args.from_
            or args.to
            or args.month
            or args.person
            or args.format
            or args.out
            or args.country
            or args.region
        ):
            return run_rank(args, latest_rows=rank_rows)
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
    if args.command == "history":
        return run_history(args)
    json.dump(run(offline=True), sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
