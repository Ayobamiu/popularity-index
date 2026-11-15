"""Research queries over committed snapshots (ROADMAP-v2 W6).

Read-only views on top of the core scoring: rank by day, period or month,
single-person lookup, a person's daily history series, CSV/JSON export, and
(with ``--country`` / ``--region``) the location lens from :mod:`popindex.geo`.

Global scores come from ``period_score`` / ``daily_scores`` / ``rank`` in
:mod:`popindex.index`. Country/region scores sum located counts then call the
same functions (sum-then-rank; research/v2/W6-location.md §3). Every query
fetches a little leading context (see ``_LEAD_DAYS``) so a day scores exactly
as it would inside a full-window computation.
"""

from __future__ import annotations

import calendar
import csv
import io
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

from popindex.geo import (
    NOT_PUBLISHED,
    load_located_observations,
    region_daily_scores,
    region_query_allowed,
    region_rank_table,
    region_reader_status,
    region_scores,
    to_iso3166,
)
from popindex.index import daily_scores, month_changes, period_score, rank
from popindex.sources import registry
from popindex.validate import END as WINDOW_END
from popindex.validate import START as WINDOW_START

ROOT = Path(__file__).resolve().parents[1]

# Leading context fetched alongside any query window. A day's score uses only
# its own trailing 30 days of data, so 30 extra days make every queried day
# (including its day-to-day moves) score exactly as in a full-window run.
_LEAD_DAYS = 30

RANK_FIELDS = ["person", "person_id", "score", "rank"]
HISTORY_FIELDS = ["person", "person_id", "date", "score"]


def load_people() -> dict[str, str]:
    """person_id -> display name from the committed reference universe."""
    with (ROOT / "data" / "reference" / "people.csv").open(newline="", encoding="utf-8") as f:
        return {r["person_id"]: r["name"] for r in csv.DictReader(f)}


def resolve_person(query: str, people: dict[str, str] | None = None) -> str:
    """Resolve a QID or a name to a person_id.

    Exact person_id wins, then case-insensitive exact name, then a unique
    case-insensitive substring match. Raises ValueError when unknown or
    ambiguous.
    """
    people = people if people is not None else load_people()
    if query in people:
        return query
    q = query.strip().lower()
    exact = [pid for pid, name in people.items() if name.lower() == q]
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        return exact[0]
    subs = [pid for pid, name in people.items() if q and q in name.lower()]
    if len(subs) == 1:
        return subs[0]
    if not subs:
        raise ValueError(f"unknown person {query!r}")
    sample = ", ".join(sorted(people[p] for p in subs[:8]))
    raise ValueError(f"ambiguous person {query!r}: matches {sample}...")


def parse_date(s: str) -> date:
    """Parse an ISO YYYY-MM-DD date, raising ValueError with context."""
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise ValueError(f"bad date {s!r}: want YYYY-MM-DD") from None


def parse_month(s: str) -> tuple[date, date]:
    """Parse YYYY-MM into its (first day, last day)."""
    if not re.fullmatch(r"\d{4}-\d{2}", s or ""):
        raise ValueError(f"bad month {s!r}: want YYYY-MM")
    year, month = int(s[:4]), int(s[5:7])
    if not 1 <= month <= 12:
        raise ValueError(f"bad month {s!r}: want YYYY-MM")
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def load_observations(start: date, end: date) -> list:
    """All committed observations over [start, end], plus leading context days."""
    fetch_start = start - timedelta(days=_LEAD_DAYS)
    sources = registry()
    obs = []
    for name in sorted(sources):
        obs.extend(sources[name].fetch(None, fetch_start, end))
    return obs


def parse_region(spec: str) -> set[str]:
    """Parse ``FR`` or ``FR,DE,IT`` into a set of ISO 3166-1 alpha-2 codes."""
    if not (spec or "").strip():
        raise ValueError("empty country/region")
    codes: set[str] = set()
    for part in spec.split(","):
        token = part.strip()
        if not token:
            continue
        iso = to_iso3166(token)
        if iso is None or len(iso) != 2:
            raise ValueError(f"unknown country/region token {token!r}")
        codes.add(iso)
    if not codes:
        raise ValueError("empty country/region")
    return codes


def load_located(start: date, end: date):
    """Located observations over [start, end] plus leading context days."""
    fetch_start = start - timedelta(days=_LEAD_DAYS)
    return load_located_observations(fetch_start, end)


def _check_region(region: set[str]) -> None:
    """Refuse a region made only of Wikimedia not-published countries (§3 no imputation)."""
    if not region_query_allowed(region):
        raise ValueError(
            f"no located reader data for {sorted(region)} "
            f"(not-published countries: {sorted(region & NOT_PUBLISHED)})"
        )


def _check_reader(located, region: set[str], start: date, end: date) -> None:
    """Refuse press-only regions, labelled as such (decisions/W6-geo-fixes.md Q1 a)."""
    status = region_reader_status(located, region, start, end)
    if status == "press_only":
        raise ValueError(
            f"press only: no Wikimedia reader rows for {sorted(region - NOT_PUBLISHED)} "
            f"in {start}..{end}; a press-only country ranking is not published"
        )
    # "no_data" falls through: the query returns no rows, as before the fix.


def region_rank_rows(
    region: set[str],
    start: date,
    end: date,
    people: dict[str, str],
    top: int = 20,
    person_id: str | None = None,
) -> list[dict]:
    """Country/region rank rows with ``n_people`` and a DP-noise rank interval.

    decisions/W6-geo-fixes.md Q2 (a): every published country rank carries the
    number of people ranked and ``rank_lo``..``rank_hi`` from re-drawn DP noise.
    """
    _check_region(region)
    located = load_located(start, end)
    _check_reader(located, region, start, end)
    table = region_rank_table(located, region, start, end)
    rows = [
        {
            "person": people.get(r["person_id"], r["person_id"]),
            "person_id": r["person_id"],
            "score": r["score"],
            "rank": r["rank"],
            "n_people": r["n_people"],
            "rank_lo": r["rank_lo"],
            "rank_hi": r["rank_hi"],
        }
        for r in table
    ]
    if person_id is not None:
        hit = [r for r in rows if r["person_id"] == person_id]
        if hit:
            return hit
        return [
            {
                "person": people.get(person_id, person_id),
                "person_id": person_id,
                "score": 0.0,
                "rank": None,
                "n_people": len(rows),
                "rank_lo": None,
                "rank_hi": None,
            }
        ]
    return rows[: max(0, top)]


def scores_for_date(day: date, region: set[str] | None = None) -> dict[str, float]:
    """Daily score on ``day`` for everyone observed that day (cf. daily_scores)."""
    if region is not None:
        _check_region(region)
        located = load_located(day, day)
        _check_reader(located, region, day, day)
        daily = region_daily_scores(located, region)
        return {p: days[day] for p, days in daily.items() if day in days}
    daily = daily_scores(load_observations(day, day))
    return {p: days[day] for p, days in daily.items() if day in days}


def scores_for_period(start: date, end: date, region: set[str] | None = None) -> dict[str, float]:
    """Mean daily score over every calendar day in [start, end]."""
    if end < start:
        raise ValueError(f"empty period: {start} is after {end}")
    if region is not None:
        _check_region(region)
        located = load_located(start, end)
        _check_reader(located, region, start, end)
        return region_scores(located, region, start, end)
    return period_score(load_observations(start, end), start, end)


def scores_for_month(month: str, region: set[str] | None = None) -> dict[str, float]:
    """Period score over one calendar month given as YYYY-MM."""
    start, end = parse_month(month)
    return scores_for_period(start, end, region=region)


def ranked_rows(scores: dict[str, float], people: dict[str, str], top: int = 20) -> list[dict]:
    """Rank rows (1-based ``rank``) for the top-``top`` scores, best first."""
    rows = [
        {"person": people.get(p, p), "person_id": p, "score": scores[p], "rank": i + 1}
        for i, p in enumerate(rank(scores))
    ]
    return rows[: max(0, top)]


def day_trend_rows(
    observations: list,
    people: dict[str, str],
    top: int = 20,
) -> list[dict]:
    """Latest-day rank rows with ``day_change`` and option-B ``month_change``.

    ``month_change`` is ``period_score(D−29…D) − period_score(D−59…D−30)`` via
    :func:`popindex.index.month_changes` (decisions/redteam-fixes.md). A missing
    day still counts as 0 inside each window mean. Rows are sorted by score.
    """
    if not observations:
        return []
    latest = max(o.date for o in observations)
    prev_day = latest - timedelta(days=1)
    daily = daily_scores(observations)
    changes = month_changes(observations, latest)
    scored = {p: days.get(latest, 0.0) for p, days in daily.items()}
    rows = [
        {
            "person": people.get(p, p),
            "person_id": p,
            "score": scored[p],
            "day_change": scored[p] - daily[p].get(prev_day, 0.0),
            "month_change": changes.get(p, 0.0),
        }
        for p in rank(scored)[: max(0, top)]
    ]
    return rows


def person_row(scores: dict[str, float], person_id: str, people: dict[str, str]) -> dict:
    """One person's rank and score; absent from the window means score 0, rank None."""
    ordered = rank(scores)
    if person_id in scores:
        return {
            "person": people.get(person_id, person_id),
            "person_id": person_id,
            "score": scores[person_id],
            "rank": ordered.index(person_id) + 1,
        }
    return {
        "person": people.get(person_id, person_id),
        "person_id": person_id,
        "score": 0.0,
        "rank": None,
    }


def history_series(
    person_id: str,
    start: date,
    end: date,
    people: dict[str, str] | None = None,
    region: set[str] | None = None,
) -> list[dict]:
    """One row per calendar day in [start, end]; days with no data score 0."""
    if end < start:
        raise ValueError(f"empty period: {start} is after {end}")
    people = people if people is not None else load_people()
    if region is not None:
        _check_region(region)
        located = load_located(start, end)
        _check_reader(located, region, start, end)
        days = region_daily_scores(located, region).get(person_id, {})
    else:
        days = daily_scores(load_observations(start, end)).get(person_id, {})
    name = people.get(person_id, person_id)
    rows = []
    day = start
    while day <= end:
        rows.append({"person": name, "person_id": person_id, "date": day.isoformat(), "score": days.get(day, 0.0)})
        day += timedelta(days=1)
    return rows


def to_json(rows: list[dict]) -> str:
    """Rows as a JSON list (parseable back with json.loads)."""
    return json.dumps(rows, indent=2)


def to_csv(rows: list[dict], fieldnames: list[str] | None = None) -> str:
    """Rows as CSV text with a header row (parseable back with csv.DictReader)."""
    if fieldnames is None:
        if not rows:
            return ""
        fieldnames = list(rows[0])
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def _fmt(v) -> str:
    return "-" if v is None else str(v)


def format_table(rows: list[dict]) -> str:
    """Rows as a small human-readable text table."""
    if not rows:
        return "(no rows)\n"
    if "date" in rows[0]:
        lines = ["date        score"]
        lines += [f"{r['date']}  {r['score']:.4f}" for r in rows]
    elif "day_change" in rows[0]:
        width = max([len(r["person"]) for r in rows] + [6])
        lines = [f"{'person':<{width}} {'score':>7} {'day':>7} {'month':>7}"]
        lines += [
            f"{r['person']:<{width}} {r['score']:>7.4f} {r['day_change']:>+7.4f} {r['month_change']:>+7.4f}"
            for r in rows
        ]
    elif "n_people" in rows[0]:
        width = max([len(r["person"]) for r in rows] + [6])
        lines = [f"{'rank':>4}  {'person':<{width}} {'score':>7}  {'DP rank range':>13}  {'of':>4}"]
        lines += [
            f"{_fmt(r['rank']):>4}  {r['person']:<{width}} {r['score']:>7.4f}  "
            f"{_fmt(r['rank_lo']) + '-' + _fmt(r['rank_hi']):>13}  {r['n_people']:>4}"
            for r in rows
        ]
    else:
        width = max([len(r["person"]) for r in rows] + [6])
        lines = [f"{'rank':>4}  {'person':<{width}} {'score':>7}"]
        lines += [f"{r['rank']:>4}  {r['person']:<{width}} {r['score']:>7.4f}" for r in rows]
    return "\n".join(lines) + "\n"


def _emit(rows: list[dict], args) -> int:
    """Write rows as JSON/CSV/table to stdout or --out. Returns exit code."""
    fmt = getattr(args, "format", None) or ("json" if getattr(args, "json", False) else None)
    out = getattr(args, "out", None)
    if out:
        fmt = fmt or ("csv" if out.lower().endswith(".csv") else "json")
        payload = to_csv(rows) if fmt == "csv" else to_json(rows) + "\n"
        Path(out).write_text(payload, encoding="utf-8")
        return 0
    if fmt == "csv":
        sys.stdout.write(to_csv(rows))
    elif fmt == "json":
        sys.stdout.write(to_json(rows) + "\n")
    else:
        sys.stdout.write(format_table(rows))
    return 0


def _region_from_args(args) -> set[str] | None:
    """Resolve ``--country`` / ``--region`` (mutually exclusive) to an ISO set."""
    country = getattr(args, "country", None)
    region = getattr(args, "region", None)
    if country and region:
        raise ValueError("choose only one of --country, --region")
    if country:
        return parse_region(country)
    if region:
        return parse_region(region)
    return None


def _select_window(args) -> tuple[date, date]:
    """(start, end) for the date/period selector on rank args (raises ValueError)."""
    selectors = [bool(args.date), bool(args.month), bool(args.from_ or args.to)]
    if sum(selectors) > 1:
        raise ValueError("choose only one of --date, --month, --from/--to")
    if (args.from_ is None) != (args.to is None):
        raise ValueError("--from and --to must be given together")
    if args.date:
        day = parse_date(args.date)
        return day, day
    if args.month:
        return parse_month(args.month)
    start, end = parse_date(args.from_), parse_date(args.to)
    if end < start:
        raise ValueError(f"empty period: {start} is after {end}")
    return start, end


def _select_period_scores(args, region: set[str] | None = None) -> dict[str, float]:
    """Scores for the date/period selector on rank args (raises ValueError)."""
    selectors = [bool(args.date), bool(args.month), bool(args.from_ or args.to)]
    if sum(selectors) > 1:
        raise ValueError("choose only one of --date, --month, --from/--to")
    if (args.from_ is None) != (args.to is None):
        raise ValueError("--from and --to must be given together")
    if args.date:
        return scores_for_date(parse_date(args.date), region=region)
    if args.month:
        return scores_for_month(args.month, region=region)
    start, end = parse_date(args.from_), parse_date(args.to)
    return scores_for_period(start, end, region=region)


def run_rank(args, latest_rows) -> int:
    """Implement `rank` with any W6 option; `latest_rows(top)` is the legacy path."""
    try:
        people = load_people()
        person_id = resolve_person(args.person, people) if args.person else None
        region = _region_from_args(args)
        if region is not None and (args.date or args.month or args.from_ or args.to):
            start, end = _select_window(args)
            rows = region_rank_rows(region, start, end, people, args.top, person_id)
        elif args.date or args.month or args.from_ or args.to:
            scores = _select_period_scores(args, region=region)
            rows = [person_row(scores, person_id, people)] if person_id else ranked_rows(scores, people, args.top)
        elif region is not None:
            # Location lens without an explicit window: use the located snapshot span.
            located = load_located_observations(WINDOW_START, WINDOW_END)
            if not located:
                raise ValueError("no located observations in the committed snapshots")
            latest = max(o.date for o in located)
            rows = region_rank_rows(region, latest, latest, people, args.top, person_id)
        elif person_id:
            latest = max(o.date for o in load_observations(WINDOW_END, WINDOW_END))
            scores = scores_for_date(latest)
            rows = [person_row(scores, person_id, people)]
        else:
            rows = latest_rows(args.top)
    except ValueError as e:
        print(f"popindex rank: error: {e}", file=sys.stderr)
        return 2
    return _emit(rows, args)


def run_history(args) -> int:
    """Implement `history --person P [--from A] [--to B] [--country CC]`."""
    try:
        people = load_people()
        person_id = resolve_person(args.person, people)
        start = parse_date(args.from_) if args.from_ else WINDOW_START
        end = parse_date(args.to) if args.to else WINDOW_END
        region = _region_from_args(args)
        rows = history_series(person_id, start, end, people, region=region)
    except ValueError as e:
        print(f"popindex history: error: {e}", file=sys.stderr)
        return 2
    return _emit(rows, args)
