"""Survey / long-run-fame agreement checks (ROADMAP-v2.md W7, metrics M3 and M4).

Metric definitions and pass thresholds are fixed by
``research/v2/W7-preregistration.md`` and must not change:

* M3 YouGov UK: Spearman (``popindex.validate.spearman``) between full-window
  ``period_score`` and ``fame_pct`` from ``data/reference/yougov_uk.csv``.
  PASS iff rho >= 0.60 over >= 100 covered people.
* M4 Pantheon HPI: Spearman between full-window ``period_score`` and ``hpi`` from
  ``data/reference/pantheon.csv`` (matched by Wikidata QID). PASS iff rho >= 0.50
  over >= 100 matched people.

People are compared exactly as the v1 US check (``validate.run``) does: everyone
in the reference file who has a period score. Reference people without a period
score are listed in the report, never silently dropped.

Entry: ``python -m popindex.check_surveys`` writes ``research/v2/results/surveys.md``
(+ ``surveys.json``). Exits 0 whether the checks pass or fail; failures are
reported honestly, never tuned away. A missing reference file is reported as
"not run" (dataset inaccessible) rather than fabricated.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from popindex.index import period_score
from popindex.sources import registry
from popindex.types import Observation
from popindex.validate import END as WINDOW_END
from popindex.validate import REFERENCE_DIR
from popindex.validate import START as WINDOW_START
from popindex.validate import spearman

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "research" / "v2" / "results"

# Pre-registered thresholds (research/v2/W7-preregistration.md M3, M4). Do not change.
YOUGOV_UK_THRESHOLD = 0.60
PANTHEON_THRESHOLD = 0.50
MIN_PEOPLE = 100


def read_reference(path: Path, column: str) -> dict[str, float]:
    """person_id -> float(column); skips ``#`` comment lines (attribution headers)."""
    with path.open(newline="", encoding="utf-8") as f:
        lines = [ln for ln in f if not ln.startswith("#")]
    out: dict[str, float] = {}
    for row in csv.DictReader(lines):
        val = (row.get(column) or "").strip()
        if val:
            out[row["person_id"]] = float(val)
    return out


def agreement(scores: dict[str, float], reference: dict[str, float], threshold: float) -> dict:
    """Spearman of index scores vs a reference measure over people present in both."""
    common = sorted(p for p in reference if p in scores)
    rho = spearman([scores[p] for p in common], [reference[p] for p in common]) if len(common) >= 2 else None
    return {
        "rho": rho,
        "n": len(common),
        "n_reference": len(reference),
        "no_score": sorted(p for p in reference if p not in scores),
        "threshold": threshold,
        "min_people": MIN_PEOPLE,
        "passed": rho is not None and len(common) >= MIN_PEOPLE and rho >= threshold,
    }


def run_checks(scores: dict[str, float], yougov_uk: dict[str, float] | None, pantheon: dict[str, float] | None) -> dict:
    out: dict = {}
    out["yougov_uk"] = agreement(scores, yougov_uk, YOUGOV_UK_THRESHOLD) if yougov_uk is not None else None
    out["pantheon"] = agreement(scores, pantheon, PANTHEON_THRESHOLD) if pantheon is not None else None
    return out


def run_on_committed_data(ref_dir: Path = REFERENCE_DIR) -> dict:
    """Both checks on the registry snapshots and the reference window (offline)."""
    sources = registry()
    obs: list[Observation] = []
    for name in sorted(sources):
        obs.extend(sources[name].fetch(None, WINDOW_START, WINDOW_END))
    scores = period_score(obs, WINDOW_START, WINDOW_END)
    yg = ref_dir / "yougov_uk.csv"
    pa = ref_dir / "pantheon.csv"
    result = run_checks(
        scores,
        read_reference(yg, "fame_pct") if yg.exists() else None,
        read_reference(pa, "hpi") if pa.exists() else None,
    )
    result["window"] = f"{WINDOW_START.isoformat()}..{WINDOW_END.isoformat()}"
    result["n_observations"] = len(obs)
    result["n_scored"] = len(scores)
    result["sources"] = sorted(sources)
    return result


def _fmt(x: float | None) -> str:
    return f"{x:.3f}" if x is not None else "n/a"


def _section(title: str, r: dict | None, ref_file: str, column: str) -> list[str]:
    lines = [f"## {title}", ""]
    if r is None:
        return lines + [f"**NOT RUN** — `{ref_file}` is absent (see data-access notes below).", ""]
    verdict = "PASS" if r["passed"] else "FAIL"
    lines += [
        f"**{verdict}** — Spearman rho = {_fmt(r['rho'])} over n = {r['n']} people "
        f"(bar: rho ≥ {r['threshold']:.2f} over ≥ {r['min_people']} people).",
        "",
        f"Reference: `{ref_file}` column `{column}` ({r['n_reference']} people);"
        f" {len(r['no_score'])} without a period score"
        + (f": {', '.join(r['no_score'])}." if r["no_score"] else "."),
        "",
    ]
    return lines


def render_markdown(result: dict) -> str:
    lines = [
        "# Survey and long-run-fame agreement (W7 M3, M4)",
        "",
        "Checks per `research/v2/W7-preregistration.md` (thresholds fixed before measuring;",
        "this report never moves them). Index side: `period_score` over the full window from",
        "every registered source's committed snapshot. Correlation: `popindex.validate.spearman`.",
        "",
        f"Window: {result.get('window', '?')}; sources: {', '.join(result.get('sources', []))};"
        f" observations: {result.get('n_observations', '?')}; people scored: {result.get('n_scored', '?')}.",
        "",
    ]
    lines += _section("M3 — YouGov UK fame %", result["yougov_uk"], "data/reference/yougov_uk.csv", "fame_pct")
    lines += _section("M4 — Pantheon HPI", result["pantheon"], "data/reference/pantheon.csv", "hpi")
    return "\n".join(lines) + "\n"


def write_report(result: dict, out_dir: Path = RESULTS_DIR, notes: str = "") -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path, json_path = out_dir / "surveys.md", out_dir / "surveys.json"
    md_path.write_text(render_markdown(result) + notes, encoding="utf-8")
    json_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return md_path, json_path


def main(argv: list[str] | None = None) -> int:
    del argv
    result = run_on_committed_data()
    notes_path = RESULTS_DIR / "surveys_notes.md"
    notes = "\n" + notes_path.read_text(encoding="utf-8") if notes_path.exists() else ""
    md_path, _ = write_report(result, notes=notes)
    print(render_markdown(result))
    print(f"wrote {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
