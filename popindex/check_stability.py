"""Rank-stability check (ROADMAP-v2.md W7, metric M5).

Definitions and thresholds are fixed by ``research/v2/W7-preregistration.md`` and
must not change:

* Daily ranks: all universe people (``data/reference/people.csv``) every day of
  the window, ordered by daily score descending with missing days counting as 0,
  ties (and NaN, last) broken by ascending ``person_id`` — ``popindex.index.rank``.
* Person-day deltas: |rank(d) - rank(d-1)| for every person and every day after
  the window's first.
* S1 jitter: PASS iff the median delta <= 5.
* S2 unexplained jumps: PASS iff the fraction of person-days with delta > 20 AND
  no event row (``data/reference/events.csv``) for that person within +-7 days
  is <= 0.02.
* Both must pass.

Entry: ``python -m popindex.check_stability`` writes
``research/v2/results/stability.md`` (+ ``stability.json``). Exits 0 whether the
check passes or fails; a failure is reported honestly, never tuned away.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from datetime import date, timedelta
from pathlib import Path
from statistics import median

from popindex.index import daily_scores, dates_between, rank
from popindex.sources import registry
from popindex.types import Observation
from popindex.validate import END as WINDOW_END
from popindex.validate import REFERENCE_DIR
from popindex.validate import START as WINDOW_START

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "research" / "v2" / "results"

# Pre-registered thresholds (research/v2/W7-preregistration.md M5). Do not change.
JITTER_THRESHOLD = 5  # median |rank change| per person-day, in ranks
JUMP_SIZE = 20  # a jump is |rank change| > 20 ranks
EVENT_RADIUS_DAYS = 7  # a jump within +-7 days of the person's event is explained
JUMP_RATE_THRESHOLD = 0.02  # max share of person-days with an unexplained jump


def daily_ranks(
    daily: dict[str, dict[date, float]], people: list[str], days: list[date]
) -> dict[date, dict[str, int]]:
    """day -> person -> 1-based rank among ``people`` (missing days score 0)."""
    out: dict[date, dict[str, int]] = {}
    for d in days:
        order = rank({p: daily.get(p, {}).get(d, 0.0) for p in people})
        out[d] = {p: i + 1 for i, p in enumerate(order)}
    return out


def stability(
    daily: dict[str, dict[date, float]],
    people: list[str],
    events: list[tuple[str, date]],
    start: date,
    end: date,
) -> dict:
    """Compute S1 and S2 over [start, end]; returns metrics and pass/fail."""
    days = dates_between(start, end)
    ranks = daily_ranks(daily, people, days)
    event_days: dict[str, set[date]] = {}
    for pid, d in events:
        event_days.setdefault(pid, set()).add(d)

    def explained(pid: str, d: date) -> bool:
        evs = event_days.get(pid)
        return bool(evs) and any(d + timedelta(days=k) in evs for k in range(-EVENT_RADIUS_DAYS, EVENT_RADIUS_DAYS + 1))

    deltas: list[int] = []
    jumps = 0
    unexplained: list[dict] = []
    for prev, d in zip(days, days[1:]):
        for p in people:
            delta = abs(ranks[d][p] - ranks[prev][p])
            deltas.append(delta)
            if delta > JUMP_SIZE:
                jumps += 1
                if not explained(p, d):
                    unexplained.append({"person_id": p, "date": d.isoformat(), "delta": delta,
                                        "rank_prev": ranks[prev][p], "rank": ranks[d][p]})
    n = len(deltas)
    jitter = median(deltas) if deltas else None
    rate = len(unexplained) / n if n else None
    s1 = jitter is not None and jitter <= JITTER_THRESHOLD
    s2 = rate is not None and rate <= JUMP_RATE_THRESHOLD
    mean_delta = sum(deltas) / n if n else None
    hist = {
        "0": sum(1 for x in deltas if x == 0),
        "1-5": sum(1 for x in deltas if 1 <= x <= 5),
        "6-20": sum(1 for x in deltas if 6 <= x <= 20),
        ">20": sum(1 for x in deltas if x > 20),
    }
    per_person: dict[str, int] = {}
    for u in unexplained:
        per_person[u["person_id"]] = per_person.get(u["person_id"], 0) + 1
    return {
        "n_people": len(people),
        "n_days": len(days),
        "n_person_days": n,
        "jitter_median": jitter,
        "mean_abs_delta": mean_delta,
        "delta_histogram": hist,
        "n_jumps": jumps,
        "n_unexplained_jumps": len(unexplained),
        "jump_rate": rate,
        "explained_jumps": jumps - len(unexplained),
        "top_unexplained_people": sorted(per_person.items(), key=lambda kv: (-kv[1], kv[0]))[:15],
        "unexplained_sample": sorted(unexplained, key=lambda u: (-u["delta"], u["date"], u["person_id"]))[:20],
        "thresholds": {
            "jitter": JITTER_THRESHOLD,
            "jump_size": JUMP_SIZE,
            "event_radius_days": EVENT_RADIUS_DAYS,
            "jump_rate": JUMP_RATE_THRESHOLD,
        },
        "s1_passed": s1,
        "s2_passed": s2,
        "passed": s1 and s2,
    }


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def run_on_committed_data(ref_dir: Path = REFERENCE_DIR) -> dict:
    sources = registry()
    obs: list[Observation] = []
    for name in sorted(sources):
        obs.extend(sources[name].fetch(None, WINDOW_START, WINDOW_END))
    people = sorted(r["person_id"] for r in _read_csv(ref_dir / "people.csv"))
    ev_path = ref_dir / "events.csv"
    events = [(r["person_id"], date.fromisoformat(r["date"])) for r in _read_csv(ev_path)]
    result = stability(daily_scores(obs), people, events, WINDOW_START, WINDOW_END)
    result["window"] = f"{WINDOW_START.isoformat()}..{WINDOW_END.isoformat()}"
    result["n_observations"] = len(obs)
    result["sources"] = sorted(sources)
    result["events_file"] = "data/reference/events.csv"
    result["events_rows"] = len(events)
    result["events_sha256"] = hashlib.sha256(ev_path.read_bytes()).hexdigest()
    return result


def _fmt(x: float | None, nd: int = 4) -> str:
    return f"{x:.{nd}f}" if x is not None else "n/a"


def render_markdown(r: dict) -> str:
    t = r["thresholds"]
    lines = [
        "# Rank stability (W7 M5)",
        "",
        "Check per `research/v2/W7-preregistration.md` (thresholds fixed before measuring;",
        "this report never moves them). Daily ranks of all universe people (missing days = 0,",
        "ties by ascending `person_id`, `popindex.index.rank`); person-day delta =",
        "|rank(d) − rank(d−1)| for every day after the window's first.",
        "",
        f"Window: {r.get('window', '?')} ({r['n_days']} days); people: {r['n_people']};"
        f" person-days: {r['n_person_days']}; sources: {', '.join(r.get('sources', []))};"
        f" observations: {r.get('n_observations', '?')}.",
        f"Events file: `{r.get('events_file', '?')}` ({r.get('events_rows', '?')} rows,"
        f" SHA-256 `{r.get('events_sha256', '?')}`).",
        "",
        "## Verdict",
        "",
        f"**{'PASS' if r['passed'] else 'FAIL'}** (both S1 and S2 must pass).",
        "",
        "| check | measured | bar | verdict |",
        "|---|---|---|---|",
        f"| S1 jitter: median person-day abs(Δrank) | {r['jitter_median']} | ≤ {t['jitter']} |"
        f" {'PASS' if r['s1_passed'] else 'FAIL'} |",
        f"| S2 unexplained jumps: share of person-days with abs(Δrank) > {t['jump_size']} and no event"
        f" within ±{t['event_radius_days']} d | {_fmt(r['jump_rate'])} ({r['n_unexplained_jumps']}/{r['n_person_days']})"
        f" | ≤ {t['jump_rate']} | {'PASS' if r['s2_passed'] else 'FAIL'} |",
        "",
        "## Diagnostics (no thresholds)",
        "",
        f"* Mean |Δrank|: {_fmt(r['mean_abs_delta'], 3)}.",
        f"* |Δrank| histogram: " + ", ".join(f"{k}: {v}" for k, v in r["delta_histogram"].items()) + ".",
        f"* Jumps > {t['jump_size']}: {r['n_jumps']} total, {r['explained_jumps']} within ±{t['event_radius_days']} d"
        f" of an event row, {r['n_unexplained_jumps']} unexplained.",
        "* People with the most unexplained jumps: "
        + (", ".join(f"{p} ({n})" for p, n in r["top_unexplained_people"]) or "none") + ".",
        "",
    ]
    if r["unexplained_sample"]:
        lines += ["Largest unexplained jumps:", "", "| person_id | date | rank d−1 → d | Δ |", "|---|---|---|---|"]
        lines += [f"| {u['person_id']} | {u['date']} | {u['rank_prev']} → {u['rank']} | {u['delta']} |"
                  for u in r["unexplained_sample"]]
        lines.append("")
    return "\n".join(lines) + "\n"


def write_report(result: dict, out_dir: Path = RESULTS_DIR, notes: str = "") -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path, json_path = out_dir / "stability.md", out_dir / "stability.json"
    md_path.write_text(render_markdown(result) + notes, encoding="utf-8")
    json_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return md_path, json_path


def main(argv: list[str] | None = None) -> int:
    del argv
    result = run_on_committed_data()
    notes_path = RESULTS_DIR / "stability_notes.md"
    notes = "\n" + notes_path.read_text(encoding="utf-8") if notes_path.exists() else ""
    md_path, _ = write_report(result, notes=notes)
    print(render_markdown(result))
    print(f"wrote {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
