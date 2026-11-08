"""Expanded event-set rules and event recall (ROADMAP-v2.md W7, metric M2).

Selection rules and the M2 threshold are fixed by
``research/v2/W7-preregistration.md`` and must not change:

* E1–E8, E11, E14 check the merged file ``data/reference/events_v2.csv``.
* M2 event recall uses the unchanged v1 ``is_spike`` rule and the v1 index
  (``popindex.index.daily_scores``); PASS iff hits/rows >= 0.80.
* Diagnostics (no thresholds): recall on ``primary`` rows only; recall per field.

Owner decision ``decisions/w7-events.md`` (answer "A"): E6 is waived for the
truncated 2026-Q4 only, and the single attempt-3 M2 measurement is the one of
record. Entry: ``python -m popindex.check_events`` re-renders
``research/v2/results/events.md`` (+ ``events.json``) from that recorded
measurement without running recall again. Exits 0 whether the check passes
or fails; a failure is reported honestly, never tuned away.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from popindex.index import daily_scores
from popindex.sources import registry
from popindex.types import Observation
from popindex.validate import END as WINDOW_END
from popindex.validate import REFERENCE_DIR
from popindex.validate import START as WINDOW_START
from popindex.validate import is_spike

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "research" / "v2" / "results"

# Pre-registered thresholds / quotas (research/v2/W7-preregistration.md). Do not change.
RECALL_THRESHOLD = 0.80
MIN_ROWS = 150
MAX_ROWS = 200
MIN_PER_FIELD = 10
MIN_COUNTRIES = 20
MIN_PER_QUARTER = 10
MAX_PER_PERSON = 5

# Owner decisions that waive a selection rule for a named scope. Only what a
# decision in ``decisions/`` allows may appear here. A waived shortfall is
# still reported (under ``waived``) but no longer blocks ``passed``.
DECISION_FILE = "decisions/w7-events.md"
E6_WAIVED_QUARTERS: dict[str, str] = {
    # Owner answer "A" (decisions/w7-events.md): waive E6 for the truncated
    # 2026-Q4 only (window ends 2026-10-31, so the quarter is October alone).
    "2026-Q4": DECISION_FILE,
}

# Provenance of the one M2 measurement of record (decisions/w7-events.md).
FROZEN_SHA256 = "d13c32ca8b08890eec4c7feb9898ce5d116a865568f1b1ddf0f497303245495b"
FREEZE_COMMIT_CLEAN = "ce46d64"  # attempt 2: freeze only, no metrics
MEASUREMENT_COMMIT = "2117ed8"  # attempt 3: M2 measured once on the frozen file
FIRST_SEEN_COMMIT = "8277829"  # attempt 1: recall computed in the same commit as the first freeze
FIRST_SEEN_AT = "2026-11-07T18:10:55-08:00"

E14_COLUMNS = [
    "person_id",
    "name",
    "date",
    "type",
    "description",
    "source_url",
    "subject_role",
    "portal_category",
    "portal_url",
    "items_that_day",
    "items_in_window",
    "verification",
]

E8_TYPES = frozenset(
    {
        "election_or_appointment",
        "award",
        "release",
        "sports_result",
        "scandal_or_crime",
        "death",
        "relationship",
        "health",
        "retirement_or_departure",
        "announcement",
        "diplomatic_or_state",
        "attack_or_incident",
        "protest_or_movement",
        "milestone",
    }
)

QUARTERS = [f"{y}-Q{q}" for y in (2025, 2026) for q in range(1, 5)]


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _quarter(d: date) -> str:
    return f"{d.year}-Q{(d.month - 1) // 3 + 1}"


def _v1_identity_keys(v1_rows: list[dict[str, str]]) -> set[tuple[str, ...]]:
    """E3 identity: person_id, date, description, source_url (values never edited)."""
    return {
        (r["person_id"], r["date"], r.get("description", ""), r.get("source_url", ""))
        for r in v1_rows
    }


def check_rules(
    rows: list[dict[str, str]],
    people: dict[str, dict[str, str]],
    *,
    v1_rows: list[dict[str, str]] | None = None,
    window: tuple[date, date] = (WINDOW_START, WINDOW_END),
    e6_waived: dict[str, str] | None = None,
) -> dict:
    """Evaluate E1–E8, E11 and E14 on ``rows``. Returns a structured report.

    ``e6_waived`` maps quarter -> decision file. An E6 shortfall in a waived
    quarter goes to ``waived`` instead of ``violations``; every other quarter
    and every other rule is checked exactly as pre-registered.
    """
    e6_waived = e6_waived or {}
    waived: dict[str, list[str]] = {}
    start, end = window
    fields_present = sorted({p["field"] for p in people.values()})
    v1_keys = _v1_identity_keys(v1_rows or [])

    violations: dict[str, list[str]] = {k: [] for k in (
        "E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "E11", "E14"
    )}

    # E14 — required columns present (extras allowed).
    if rows:
        missing_cols = [c for c in E14_COLUMNS if c not in rows[0]]
        if missing_cols:
            violations["E14"].append(f"missing columns: {missing_cols}")
    else:
        violations["E14"].append("file has no data rows")

    # E3 — size, and v1 prefix identity when v1_rows provided.
    n = len(rows)
    if n < MIN_ROWS:
        violations["E3"].append(f"n={n} < {MIN_ROWS}")
    if n > MAX_ROWS:
        violations["E3"].append(f"n={n} > {MAX_ROWS}")
    if v1_rows is not None:
        if n < len(v1_rows):
            violations["E3"].append(f"fewer rows ({n}) than v1 ({len(v1_rows)})")
        else:
            for i, v1 in enumerate(v1_rows):
                for col in ("person_id", "date", "description", "source_url"):
                    if rows[i].get(col, "") != v1.get(col, ""):
                        violations["E3"].append(
                            f"row {i} {col} differs from v1 events.csv"
                        )
                        break

    field_counts: Counter[str] = Counter()
    country_set: set[str] = set()
    quarter_counts: Counter[str] = Counter()
    person_counts: Counter[str] = Counter()
    pair_counts: Counter[tuple[str, str]] = Counter()

    for i, r in enumerate(rows):
        pid = (r.get("person_id") or "").strip()
        # E1
        if pid not in people:
            violations["E1"].append(f"row {i}: unknown person_id {pid!r}")
            continue
        person = people[pid]
        field_counts[person["field"]] += 1
        country_set.add(person["country"])
        person_counts[pid] += 1

        # E2
        try:
            d = date.fromisoformat((r.get("date") or "").strip())
        except ValueError:
            violations["E2"].append(f"row {i}: bad date {r.get('date')!r}")
            continue
        if not (start <= d <= end):
            violations["E2"].append(f"row {i}: date {d.isoformat()} outside window")
        quarter_counts[_quarter(d)] += 1
        pair_counts[(pid, d.isoformat())] += 1

        # E8 — new rows must use the closed list; v1 free-text types stay.
        typ = (r.get("type") or "").strip()
        ident = (pid, r.get("date", ""), r.get("description", ""), r.get("source_url", ""))
        is_v1 = ident in v1_keys
        if not is_v1 and typ not in E8_TYPES:
            violations["E8"].append(f"row {i}: type {typ!r} not in E8 list")

        # E14 — non-empty required identity fields.
        for col in ("person_id", "name", "date", "type", "description", "source_url", "subject_role"):
            if not (r.get(col) or "").strip():
                violations["E14"].append(f"row {i}: empty required field {col}")

        role = (r.get("subject_role") or "").strip()
        if role and role not in ("primary", "secondary"):
            violations["E14"].append(f"row {i}: subject_role {role!r}")

    # E4 field quota
    for f in fields_present:
        if field_counts[f] < MIN_PER_FIELD:
            violations["E4"].append(f"{f}={field_counts[f]} < {MIN_PER_FIELD}")

    # E5 country quota
    if len(country_set) < MIN_COUNTRIES:
        violations["E5"].append(f"countries={len(country_set)} < {MIN_COUNTRIES}")

    # E6 temporal spread
    for q in QUARTERS:
        if quarter_counts[q] < MIN_PER_QUARTER:
            msg = f"{q}={quarter_counts[q]} < {MIN_PER_QUARTER}"
            if q in e6_waived:
                waived.setdefault("E6", []).append(f"{msg} (waived: {e6_waived[q]})")
            else:
                violations["E6"].append(msg)

    # E7 per-person cap
    for pid, c in sorted(person_counts.items()):
        if c > MAX_PER_PERSON:
            violations["E7"].append(f"{pid}={c} > {MAX_PER_PERSON}")

    # E11 — unique (person_id, date); no two rows for same person within 7 days
    for (pid, d), c in sorted(pair_counts.items()):
        if c > 1:
            violations["E11"].append(f"duplicate ({pid}, {d}) x{c}")

    by_person: dict[str, list[date]] = {}
    for r in rows:
        pid = (r.get("person_id") or "").strip()
        try:
            d = date.fromisoformat((r.get("date") or "").strip())
        except ValueError:
            continue
        by_person.setdefault(pid, []).append(d)
    for pid, dates in sorted(by_person.items()):
        dates = sorted(dates)
        for a, b in zip(dates, dates[1:]):
            if (b - a).days <= 7:
                violations["E11"].append(
                    f"{pid}: {a.isoformat()} and {b.isoformat()} within 7 days"
                )

    passed = not any(violations[k] for k in violations)
    return {
        "passed": passed,
        "n_rows": n,
        "field_counts": dict(sorted(field_counts.items())),
        "n_countries": len(country_set),
        "quarter_counts": {q: quarter_counts[q] for q in QUARTERS},
        "max_per_person": max(person_counts.values()) if person_counts else 0,
        "violations": {k: v for k, v in violations.items() if v},
        "waived": waived,
        "quotas": {
            "min_rows": MIN_ROWS,
            "max_rows": MAX_ROWS,
            "min_per_field": MIN_PER_FIELD,
            "min_countries": MIN_COUNTRIES,
            "min_per_quarter": MIN_PER_QUARTER,
            "max_per_person": MAX_PER_PERSON,
        },
    }


def event_recall(
    daily: dict[str, dict[date, float]],
    events: list[dict[str, str]],
    people: dict[str, dict[str, str]],
) -> dict:
    """M2 recall with the v1 ``is_spike`` rule. Overall + primary + per-field."""
    hits = 0
    primary_hits = 0
    primary_n = 0
    per_field_hits: Counter[str] = Counter()
    per_field_n: Counter[str] = Counter()
    miss_rows: list[dict[str, str]] = []

    for e in events:
        pid = e["person_id"]
        d = date.fromisoformat(e["date"])
        hit = is_spike(daily.get(pid, {}), d)
        field = people.get(pid, {}).get("field", "unknown")
        per_field_n[field] += 1
        if hit:
            hits += 1
            per_field_hits[field] += 1
        else:
            miss_rows.append(
                {
                    "person_id": pid,
                    "name": e.get("name", ""),
                    "date": e["date"],
                    "field": field,
                    "subject_role": e.get("subject_role", ""),
                }
            )
        if (e.get("subject_role") or "").strip() == "primary":
            primary_n += 1
            if hit:
                primary_hits += 1

    n = len(events)
    recall = hits / n if n else 0.0
    per_field = {
        f: (per_field_hits[f] / per_field_n[f] if per_field_n[f] else 0.0)
        for f in sorted(per_field_n)
    }
    return {
        "n_events": n,
        "hits": hits,
        "event_recall": recall,
        "passed": recall >= RECALL_THRESHOLD,
        "threshold": RECALL_THRESHOLD,
        "event_recall_primary": (primary_hits / primary_n) if primary_n else 0.0,
        "n_primary": primary_n,
        "primary_hits": primary_hits,
        "event_recall_per_field": per_field,
        "per_field_n": dict(sorted(per_field_n.items())),
        "per_field_hits": dict(sorted(per_field_hits.items())),
        "misses": miss_rows,
    }


def run_rules_on_committed_data(ref_dir: Path = REFERENCE_DIR) -> dict:
    events_path = ref_dir / "events_v2.csv"
    rows = _read_csv(events_path)
    people = {r["person_id"]: r for r in _read_csv(ref_dir / "people.csv")}
    v1_rows = _read_csv(ref_dir / "events.csv")
    result = check_rules(rows, people, v1_rows=v1_rows, e6_waived=E6_WAIVED_QUARTERS)
    result["events_file"] = "data/reference/events_v2.csv"
    result["events_sha256"] = hashlib.sha256(events_path.read_bytes()).hexdigest()
    result["window"] = f"{WINDOW_START.isoformat()}..{WINDOW_END.isoformat()}"
    return result


def run_recall_on_committed_data(ref_dir: Path = REFERENCE_DIR) -> dict:
    """Compute M2 once on the frozen events_v2 file with the v1 index."""
    events_path = ref_dir / "events_v2.csv"
    rows = _read_csv(events_path)
    people = {r["person_id"]: r for r in _read_csv(ref_dir / "people.csv")}
    sources = registry()
    obs: list[Observation] = []
    for name in sorted(sources):
        obs.extend(sources[name].fetch(None, WINDOW_START, WINDOW_END))
    daily = daily_scores(obs)
    recall = event_recall(daily, rows, people)
    recall["window"] = f"{WINDOW_START.isoformat()}..{WINDOW_END.isoformat()}"
    recall["n_observations"] = len(obs)
    recall["sources"] = sorted(sources)
    recall["events_file"] = "data/reference/events_v2.csv"
    recall["events_sha256"] = hashlib.sha256(events_path.read_bytes()).hexdigest()
    recall["events_rows"] = len(rows)
    return recall


def selection_quotas_ok(rules: dict) -> bool:
    """E3–E7 must hold before M2 may run (task + preregistration §1 / failure rule)."""
    for key in ("E3", "E4", "E5", "E6", "E7"):
        if rules.get("violations", {}).get(key):
            return False
    return True


def _decision_block() -> dict:
    return {
        "file": DECISION_FILE,
        "owner_answer": "A",
        "status": "decided",
        "e6_waived_quarters": sorted(E6_WAIVED_QUARTERS),
        "summary": (
            "Owner answer 'A' (decisions/w7-events.md): waive E6 for the truncated "
            "2026-Q4 only; keep the frozen 200-row file unchanged; accept the single "
            "attempt-3 M2 measurement as the measurement of record without re-running it. "
            "The mapping of 'A' to this option is the recorder's reading, flagged as "
            "unverified in the decision file."
        ),
    }


def _blindness_block() -> dict:
    return {
        "computed_blind": False,
        "first_seen_commit": FIRST_SEEN_COMMIT,
        "first_seen_at": FIRST_SEEN_AT,
        "clean_freeze_commit": FREEZE_COMMIT_CLEAN,
        "measurement_of_record_commit": MEASUREMENT_COMMIT,
        "statement": (
            "Recall was NOT computed blind. It was first seen on 2026-11-07 at "
            f"18:10:55 -08:00 in commit {FIRST_SEEN_COMMIT} (attempt 1), which computed "
            "M2 in the same commit as the first freeze, contrary to preregistration "
            f"section 0.1. Commit {FREEZE_COMMIT_CLEAN} (attempt 2) then froze the same "
            "bytes with no metrics, and commit "
            f"{MEASUREMENT_COMMIT} (attempt 3) measured M2 once on that file with the "
            "same result (0.92, 184/200). The file is byte-identical across all three "
            "commits, so no row was tuned after recall was seen; the owner accepted "
            "this measurement as the one of record."
        ),
    }


def run_on_committed_data(ref_dir: Path = REFERENCE_DIR) -> dict:
    """Rules check, then M2 once on the frozen file (the original measurement path).

    Recorded owner waivers (``E6_WAIVED_QUARTERS``) are applied by
    ``check_rules``; any other E3-E7 failure keeps ``passed`` False. Under
    decisions/w7-events.md this path must not be re-run on the frozen file:
    use :func:`finalize_from_record` instead.
    """
    rules = run_rules_on_committed_data(ref_dir)
    quotas_ok = selection_quotas_ok(rules)
    recall = run_recall_on_committed_data(ref_dir)
    out = {
        "rules": rules,
        "recall": recall,
        "m2_status": "computed",
        "preconditions_met": quotas_ok,
        "recall_passed": bool(recall["passed"]),
        "passed": bool(rules["passed"] and recall["passed"]),
    }
    if not quotas_ok:
        out["precondition_note"] = (
            "Selection quota(s) failed on the frozen file: "
            + "; ".join(
                f"{k}: {m}"
                for k, msgs in sorted(rules["violations"].items())
                if k in {"E3", "E4", "E5", "E6", "E7"}
                for m in msgs
            )
            + ". No rows were invented. Validation stays failed until the owner decides."
        )
    return out


def finalize_from_record(record: dict, ref_dir: Path = REFERENCE_DIR) -> dict:
    """Apply decisions/w7-events.md to the recorded M2 measurement. No recall is run.

    ``record`` is the previously written ``events.json``. Its recall section is
    copied unchanged. The selection rules (not a metric) are re-checked on the
    frozen file with the recorded 2026-Q4 waiver. Raises if the frozen file, the
    recorded hash and ``FROZEN_SHA256`` disagree.
    """
    events_path = ref_dir / "events_v2.csv"
    current_sha = hashlib.sha256(events_path.read_bytes()).hexdigest()
    recall = record["recall"]
    if not (current_sha == recall.get("events_sha256") == FROZEN_SHA256):
        raise RuntimeError(
            "events_v2.csv does not match the frozen file the recorded measurement used "
            f"(current {current_sha}, recorded {recall.get('events_sha256')}, "
            f"frozen {FROZEN_SHA256}); refusing to report."
        )
    rules = run_rules_on_committed_data(ref_dir)
    quotas_ok = selection_quotas_ok(rules)
    return {
        "rules": rules,
        "recall": recall,
        "m2_status": "recorded (measured once in commit "
        f"{MEASUREMENT_COMMIT}; not re-run per {DECISION_FILE})",
        "preconditions_met": quotas_ok,
        "recall_passed": bool(recall["passed"]),
        "passed": bool(rules["passed"] and recall["passed"]),
        "decision": _decision_block(),
        "blindness": _blindness_block(),
    }


def _fmt(x: float | None, nd: int = 4) -> str:
    return f"{x:.{nd}f}" if x is not None else "n/a"


def render_markdown(result: dict) -> str:
    rules = result["rules"]
    recall = result.get("recall")
    meta = recall if recall is not None else rules
    decision = result.get("decision")
    blind = result.get("blindness")
    lines = [
        "# Event set + event recall (W7 M2)",
        "",
        f"**Overall W7 event check: {'PASS' if result.get('passed') else 'FAIL'}**",
        "",
    ]
    if decision:
        lines += [
            f"Status: **{decision['status']}** — see [`{decision['file']}`](../../../{decision['file']})"
            f" (owner answer: `{decision['owner_answer']}`). {decision['summary']}",
            "",
        ]
    if blind:
        lines += [
            f"**Blindness:** {blind['statement']}",
            "",
        ]
    lines += [
        "Check per `research/v2/W7-preregistration.md` (rules and thresholds fixed before",
        "measuring; this report never moves them). Spike rule: unchanged v1 `is_spike`",
        "(±3-day max clears trailing-30-day median by more than 0.03; missing days = 0).",
        "Index: unchanged v1 `popindex.index.daily_scores`.",
        "",
        f"Window: {meta.get('window', '?')}.",
    ]
    if recall is not None:
        lines.append(
            f"Sources: {', '.join(recall.get('sources', []))};"
            f" observations: {recall.get('n_observations', '?')}."
        )
    lines += [
        f"Events file: `{meta.get('events_file', '?')}`"
        f" ({meta.get('events_rows', rules.get('n_rows', '?'))} rows,"
        f" SHA-256 `{meta.get('events_sha256', '?')}`).",
        "",
        "## Selection rules (E1–E8, E11, E14)",
        "",
        f"**{'PASS' if rules['passed'] else 'FAIL'}**"
        f"{' (with recorded waiver)' if rules.get('waived') else ''} — n={rules['n_rows']}"
        f" (bar {rules['quotas']['min_rows']}–{rules['quotas']['max_rows']});"
        f" countries={rules['n_countries']} (bar ≥{rules['quotas']['min_countries']});"
        f" max per person={rules['max_per_person']}"
        f" (bar ≤{rules['quotas']['max_per_person']}).",
        "",
        "Field counts: "
        + ", ".join(f"{f}={n}" for f, n in rules["field_counts"].items())
        + f" (bar ≥{rules['quotas']['min_per_field']} each).",
        "",
        "Quarter counts: "
        + ", ".join(f"{q}={rules['quarter_counts'][q]}" for q in QUARTERS)
        + f" (bar ≥{rules['quotas']['min_per_quarter']} each, unchanged).",
        "",
    ]
    if rules.get("waived"):
        lines.append("Waived by owner decision (still a shortfall; reported, not hidden):")
        for rule, msgs in rules["waived"].items():
            for m in msgs:
                lines.append(f"* {rule}: {m}")
        lines.append("")
    if rules["violations"]:
        lines.append("Violations:")
        for rule, msgs in rules["violations"].items():
            for m in msgs:
                lines.append(f"* {rule}: {m}")
        lines.append("")

    lines += ["## M2 event recall", ""]
    if recall is None:
        lines += [f"**NOT COMPUTED** — {result.get('m2_reason', 'selection quotas failed')}.", ""]
        return "\n".join(lines)

    lines += [f"M2 status: {result.get('m2_status', 'computed')}.", ""]
    if not result.get("preconditions_met", True):
        lines += [
            "**Precondition not met:** " + result.get("precondition_note", "E3–E7 failed"),
            "",
        ]
    lines += [
        f"Recall vs bar: **{'PASS' if recall['passed'] else 'FAIL'}** — "
        f"recall {_fmt(recall['event_recall'])} "
        f"({recall['hits']}/{recall['n_events']}; bar ≥{recall['threshold']:.2f}, unchanged).",
        "",
        "### Diagnostics (no thresholds)",
        "",
        f"* Primary-only recall: {_fmt(recall['event_recall_primary'])} "
        f"({recall['primary_hits']}/{recall['n_primary']}).",
        "* Per-field recall: "
        + ", ".join(
            f"{f}={_fmt(recall['event_recall_per_field'][f])} "
            f"({recall['per_field_hits'].get(f, 0)}/{recall['per_field_n'].get(f, 0)})"
            for f in recall["event_recall_per_field"]
        )
        + ".",
        "",
    ]
    if recall.get("misses"):
        lines += [
            "Misses:",
            "",
            "| person_id | name | date | field | role |",
            "|---|---|---|---|---|",
        ]
        for m in recall["misses"]:
            lines.append(
                f"| {m['person_id']} | {m['name']} | {m['date']} | {m['field']} | {m['subject_role']} |"
            )
        lines.append("")
    return "\n".join(lines)


def write_report(result: dict, out_dir: Path = RESULTS_DIR, notes: str = "") -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path, json_path = out_dir / "events.md", out_dir / "events.json"
    md_path.write_text(render_markdown(result) + notes, encoding="utf-8")
    json_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return md_path, json_path


def main(argv: list[str] | None = None) -> int:
    """Re-render the results from the recorded measurement (no recall is run).

    decisions/w7-events.md forbids measuring M2 again on the frozen file, so the
    only entry point reads ``events.json``, applies the recorded decision, and
    rewrites ``events.md``/``events.json``.
    """
    del argv
    json_path = RESULTS_DIR / "events.json"
    record = json.loads(json_path.read_text(encoding="utf-8"))
    result = finalize_from_record(record)
    notes_path = RESULTS_DIR / "events_notes.md"
    notes = "\n" + notes_path.read_text(encoding="utf-8") if notes_path.exists() else ""
    md_path, json_path = write_report(result, notes=notes)
    print(render_markdown(result))
    print(f"wrote {md_path} and {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
