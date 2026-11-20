"""Leave-one-platform-out check (ROADMAP-v2.md W7, metric M1).

For each registered source, rebuild the index from all other sources and ask
whether it predicts the held-out source's ranking. Metric definition and pass
thresholds are fixed by research/v2/W7-preregistration.md and must not change:

* one cell per (source, calendar month): LOPO scores are
  ``period_score`` over the month computed on all observations *except* the
  held-out source's (weights recomputed without it); the held-out side is the
  source's monthly raw totals per person (0 where absent);
* people set: union of both sides' keys (0 where a side lacks the person);
  cells with fewer than 50 people are skipped and reported;
* rho(s, m) is Spearman (``popindex.validate.spearman``) over the union;
* PASS iff mean rho over non-skipped cells >= 0.60 AND every source's monthly
  mean >= 0.50; more than 10% skipped cells fails the check.

Entry: ``python -m popindex.check_lopo`` writes
``research/v2/results/lopo.md`` (+ ``lopo.json``). Exits 0 whether the check
passes or fails; a failure is reported honestly, never tuned away.
"""

from __future__ import annotations

import calendar
import json
import math
import sys
from datetime import date
from pathlib import Path
from typing import Iterable

from popindex.index import period_score
from popindex.sources import registry
from popindex.types import Observation
from popindex.validate import END as WINDOW_END
from popindex.validate import START as WINDOW_START
from popindex.validate import spearman

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "research" / "v2" / "results"

# Pre-registered thresholds (research/v2/W7-preregistration.md M1). Do not change.
MEAN_THRESHOLD = 0.60
PER_SOURCE_FLOOR = 0.50
MIN_PEOPLE = 50
MAX_SKIPPED_FRAC = 0.10


def calendar_months(start: date, end: date) -> list[tuple[str, date, date]]:
    """(label, month_start, month_end) for every calendar month touching [start, end]."""
    months = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        first = date(y, m, 1)
        last = date(y, m, calendar.monthrange(y, m)[1])
        months.append((f"{y:04d}-{m:02d}", max(first, start), min(last, end)))
        if m == 12:
            y, m = y + 1, 1
        else:
            m += 1
    return months


def monthly_totals(
    observations: Iterable[Observation], source: str, start: date, end: date
) -> dict[str, float]:
    """Held-out side: raw values summed per person over [start, end] for one source.

    Non-finite or negative values are dropped, matching the core scorer's cell
    rule (``popindex/index.py``), so a broken feed can't poison the target.
    """
    totals: dict[str, float] = {}
    for o in observations:
        if o.source != source or not (start <= o.date <= end):
            continue
        v = float(o.value)
        if not math.isfinite(v) or v < 0:
            continue
        totals[o.person_id] = totals.get(o.person_id, 0.0) + v
    return totals


def cell_rho(
    observations: list[Observation], held_out: str, start: date, end: date
) -> tuple[float | None, int]:
    """Spearman rho for one (source, month) cell; None when skipped (< 50 people).

    LOPO scores come from ``period_score`` on all observations except the
    held-out source's (weights recomputed without it, via the unchanged core).
    The people set is the union of both sides' keys, 0 where a side lacks
    the person. Returns (rho_or_None, n_people).
    """
    rest = [o for o in observations if o.source != held_out]
    lopo = period_score(rest, start, end)
    held = monthly_totals(observations, held_out, start, end)
    people = sorted(set(lopo) | set(held))
    if len(people) < MIN_PEOPLE:
        return None, len(people)
    rho = spearman([lopo.get(p, 0.0) for p in people], [held.get(p, 0.0) for p in people])
    return rho, len(people)


def run_lopo(
    observations: list[Observation],
    months: list[tuple[str, date, date]],
    sources: list[str] | None = None,
) -> dict:
    """Run every (source, month) cell; returns metrics, per-cell rhos, and pass/fail."""
    if sources is None:
        sources = sorted({o.source for o in observations})
    cells: dict[str, dict[str, float | None]] = {}
    sizes: dict[str, dict[str, int]] = {}
    for s in sources:
        cells[s], sizes[s] = {}, {}
        for label, start, end in months:
            rho, n = cell_rho(observations, s, start, end)
            cells[s][label] = rho
            sizes[s][label] = n
    rhos = [r for s in sources for r in cells[s].values() if r is not None]
    n_cells = len(sources) * len(months)
    n_skipped = n_cells - len(rhos)
    skipped_frac = n_skipped / n_cells if n_cells else 0.0
    per_source = {
        s: (sum(r for r in cells[s].values() if r is not None) / sum(1 for r in cells[s].values() if r is not None))
        if any(r is not None for r in cells[s].values())
        else None
        for s in sources
    }
    mean = sum(rhos) / len(rhos) if rhos else None
    passed = (
        mean is not None
        and mean >= MEAN_THRESHOLD
        and all(v is not None and v >= PER_SOURCE_FLOOR for v in per_source.values())
        and skipped_frac <= MAX_SKIPPED_FRAC
    )
    return {
        "sources": sources,
        "months": [label for label, _, _ in months],
        "thresholds": {
            "mean": MEAN_THRESHOLD,
            "per_source_floor": PER_SOURCE_FLOOR,
            "min_people": MIN_PEOPLE,
            "max_skipped_frac": MAX_SKIPPED_FRAC,
        },
        "cells": cells,
        "cell_sizes": sizes,
        "n_cells": n_cells,
        "n_skipped": n_skipped,
        "skipped_frac": skipped_frac,
        "skipped": sorted(f"{s}/{m}" for s in sources for m, r in cells[s].items() if r is None),
        "mean": mean,
        "per_source": per_source,
        "passed": passed,
    }


def run_on_committed_data() -> dict:
    """LOPO over the registry snapshots and the reference window (offline)."""
    sources = registry()
    obs: list[Observation] = []
    for name in sorted(sources):
        obs.extend(sources[name].fetch(None, WINDOW_START, WINDOW_END))
    months = calendar_months(WINDOW_START, WINDOW_END)
    # Only sources with data in the window can be held out (a live-only source such as mastodon,
    # whose history starts after the window, has no monthly totals here and would read as rho 0).
    present = sorted({o.source for o in obs})
    result = run_lopo(obs, months, present)
    result["window"] = f"{WINDOW_START.isoformat()}..{WINDOW_END.isoformat()}"
    result["n_observations"] = len(obs)
    return result


def _fmt(x: float | None) -> str:
    return f"{x:.3f}" if x is not None else "n/a"


def render_markdown(result: dict) -> str:
    """Human-readable report of the LOPO run (thresholds quoted, verdict honest)."""
    lines = [
        "# Leave-one-platform-out (LOPO) results",
        "",
        "W7 check M1 per `research/v2/W7-preregistration.md` (thresholds fixed before",
        "measuring; this report never moves them). For each source and each calendar",
        "month, the index is rebuilt from all other sources (`period_score`, weights",
        "recomputed without the held-out source) and Spearman-correlated against the",
        "held-out source's monthly raw totals, over the union of both sides' people",
        "(0 where a side lacks the person). Cells under 50 people are skipped.",
        "",
        f"Window: {result.get('window', '?')} ({len(result['months'])} months);",
        f"sources: {', '.join(result['sources'])};",
        f"observations: {result.get('n_observations', '?')}.",
        "",
        "## Verdict",
        "",
        f"**{'PASS' if result['passed'] else 'FAIL'}** — mean rho {_fmt(result['mean'])} "
        f"(bar {MEAN_THRESHOLD:.2f}); "
        f"skipped {result['n_skipped']}/{result['n_cells']} "
        f"(max share {MAX_SKIPPED_FRAC:.2f}).",
        "",
        "## Per-source means (floor 0.50)",
        "",
        "| source | mean rho | months | verdict |",
        "|---|---|---|---|",
    ]
    for s in result["sources"]:
        v = result["per_source"][s]
        kept = sum(1 for r in result["cells"][s].values() if r is not None)
        verdict = "pass" if v is not None and v >= PER_SOURCE_FLOOR else "FAIL"
        lines.append(f"| {s} | {_fmt(v)} | {kept}/{len(result['months'])} | {verdict} |")
    lines += [
        "",
        "## Per-cell rho",
        "",
        "| month | " + " | ".join(result["sources"]) + " |",
        "|---|" + "---|" * len(result["sources"]),
    ]
    for m in result["months"]:
        row = " | ".join(
            _fmt(result["cells"][s][m]) if result["cells"][s][m] is not None
            else f"skip(n={result['cell_sizes'][s][m]})"
            for s in result["sources"]
        )
        lines.append(f"| {m} | {row} |")
    if result["skipped"]:
        lines += ["", "Skipped cells: " + ", ".join(result["skipped"]) + "."]
    lines.append("")
    return "\n".join(lines)


def write_report(result: dict, out_dir: Path = RESULTS_DIR) -> tuple[Path, Path]:
    """Write lopo.md + lopo.json; returns both paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path, json_path = out_dir / "lopo.md", out_dir / "lopo.json"
    md_path.write_text(render_markdown(result))
    json_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return md_path, json_path


def main(argv: list[str] | None = None) -> int:
    out_dir = Path(argv[0]) if argv else RESULTS_DIR
    result = run_on_committed_data()
    md_path, json_path = write_report(result, out_dir)
    for s in result["sources"]:
        print(f"{s}: mean rho {_fmt(result['per_source'][s])}")
    print(
        f"LOPO {'PASS' if result['passed'] else 'FAIL'}: "
        f"mean {_fmt(result['mean'])} over "
        f"{result['n_cells'] - result['n_skipped']}/{result['n_cells']} cells"
    )
    print(f"wrote {md_path} and {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
