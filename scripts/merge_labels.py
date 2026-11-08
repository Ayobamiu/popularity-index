#!/usr/bin/env python3
"""Merge W3 hand labels into mentions.csv (join only; never invents labels).

Joins ``data/v2/labels/frame.csv`` with ``batches/labels-a-{1..4}.csv`` on
``mention_id``. Label values (``label_qid``, ``rationale``, ``labeller``) are
copied verbatim from the batch files — this script never computes or changes a
label.

If ``batches/labels-b-overlap.csv`` exists, also writes agreement metrics and
disagreement rows from a join against labeller A on the overlap mention ids.
Writes a fixed-seed 10% audit sample of non-overlap rows for owner checking.

Usage:
  uv run python scripts/merge_labels.py
"""

from __future__ import annotations

import csv
import json
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = ROOT / "data" / "v2" / "labels"
BATCHES = LABELS / "batches"
FRAME = LABELS / "frame.csv"
MENTIONS = LABELS / "mentions.csv"
AGREEMENT = LABELS / "agreement.json"
DISAGREEMENTS = LABELS / "disagreements.csv"
AUDIT = LABELS / "audit.csv"

FRAME_COLS = [
    "mention_id",
    "alias",
    "alias_fold",
    "ambiguity_stratum",
    "mention_text",
    "source",
    "source_url",
]
LABEL_COLS = ["label_qid", "rationale", "labeller"]
MENTION_COLS = FRAME_COLS + LABEL_COLS + ["status"]
DISAGREE_COLS = [
    "mention_id",
    "mention_text",
    "alias",
    "label_qid_a",
    "rationale_a",
    "label_qid_b",
    "rationale_b",
]
AUDIT_COLS = ["mention_id", "mention_text", "alias", "label_qid", "rationale"]
AUDIT_SEED = 20261107
AUDIT_FRACTION = 0.10


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fieldnames})


def load_labels_a() -> dict[str, dict[str, str]]:
    """Join-only load of labeller-A batch files keyed by mention_id."""
    out: dict[str, dict[str, str]] = {}
    for i in range(1, 5):
        path = BATCHES / f"labels-a-{i}.csv"
        for row in _read_csv(path):
            mid = row["mention_id"]
            if mid in out:
                raise SystemExit(f"duplicate mention_id in labels-a batches: {mid}")
            out[mid] = {c: row[c] for c in LABEL_COLS}
    return out


def cohens_kappa(labels_a: list[str], labels_b: list[str]) -> float:
    """Cohen's κ for two equal-length categorical label lists (stdlib)."""
    if len(labels_a) != len(labels_b):
        raise ValueError("label lists must be the same length")
    n = len(labels_a)
    if n == 0:
        return 0.0
    cats = sorted(set(labels_a) | set(labels_b))
    # Confusion counts
    pair_counts: Counter[tuple[str, str]] = Counter(zip(labels_a, labels_b, strict=True))
    n_a = Counter(labels_a)
    n_b = Counter(labels_b)
    po = sum(pair_counts[(c, c)] for c in cats) / n
    pe = sum((n_a[c] / n) * (n_b[c] / n) for c in cats)
    if pe == 1.0:
        return 1.0 if po == 1.0 else 0.0
    return (po - pe) / (1.0 - pe)


def merge_mentions(
    frame: list[dict[str, str]],
    labels_a: dict[str, dict[str, str]],
    labels_b: dict[str, dict[str, str]] | None,
    overlap_ids: set[str],
) -> list[dict[str, str]]:
    """Pure join of frame rows with labeller-A labels; status from B overlap."""
    rows: list[dict[str, str]] = []
    for fr in frame:
        mid = fr["mention_id"]
        if mid not in labels_a:
            raise SystemExit(f"frame row {mid} has no labeller-A label")
        lab = labels_a[mid]
        if mid in overlap_ids and labels_b is not None:
            if mid not in labels_b:
                raise SystemExit(f"overlap row {mid} missing from labels-b-overlap.csv")
            status = (
                "agreed"
                if labels_b[mid]["label_qid"] == lab["label_qid"]
                else "disputed"
            )
        else:
            status = "single"
        row = {c: fr[c] for c in FRAME_COLS}
        row.update(lab)
        row["status"] = status
        rows.append(row)
    return rows


def write_agreement(
    frame_by_id: dict[str, dict[str, str]],
    labels_a: dict[str, dict[str, str]],
    labels_b: dict[str, dict[str, str]],
    overlap_ids: list[str],
) -> dict:
    a_labs = [labels_a[m]["label_qid"] for m in overlap_ids]
    b_labs = [labels_b[m]["label_qid"] for m in overlap_ids]
    n = len(overlap_ids)
    n_agree = sum(1 for a, b in zip(a_labs, b_labs, strict=True) if a == b)
    exact = n_agree / n if n else 0.0
    kappa = cohens_kappa(a_labs, b_labs)
    labellers_a = sorted({labels_a[m]["labeller"] for m in overlap_ids})
    labellers_b = sorted({labels_b[m]["labeller"] for m in overlap_ids})
    payload = {
        "n_overlap": n,
        "n_agree": n_agree,
        "n_disagree": n - n_agree,
        "exact_agreement": exact,
        "cohens_kappa": kappa,
        "labeller_a_values": labellers_a,
        "labeller_b_values": labellers_b,
    }
    # Preserve owner-adjudication / audit-error fields written by the
    # adjudication recorder (never invent owner labels here).
    if AGREEMENT.exists():
        try:
            prior = json.loads(AGREEMENT.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            prior = {}
        for key in (
            "owner_adjudication",
            "audit_rows_checked",
            "audit_rows_wrong",
            "audit_error_rate",
        ):
            if key in prior:
                payload[key] = prior[key]
    AGREEMENT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    disagree_rows: list[dict[str, str]] = []
    for mid in overlap_ids:
        if labels_a[mid]["label_qid"] == labels_b[mid]["label_qid"]:
            continue
        fr = frame_by_id[mid]
        disagree_rows.append(
            {
                "mention_id": mid,
                "mention_text": fr["mention_text"],
                "alias": fr["alias"],
                "label_qid_a": labels_a[mid]["label_qid"],
                "rationale_a": labels_a[mid]["rationale"],
                "label_qid_b": labels_b[mid]["label_qid"],
                "rationale_b": labels_b[mid]["rationale"],
            }
        )
    _write_csv(DISAGREEMENTS, disagree_rows, DISAGREE_COLS)
    return payload


def write_audit(mentions: list[dict[str, str]], overlap_ids: set[str]) -> int:
    non_overlap = [r for r in mentions if r["mention_id"] not in overlap_ids]
    rng = random.Random(AUDIT_SEED)
    k = max(1, round(len(non_overlap) * AUDIT_FRACTION)) if non_overlap else 0
    sample = rng.sample(non_overlap, k) if k else []
    # Stable order by mention_id for readable diffs
    sample.sort(key=lambda r: r["mention_id"])
    _write_csv(AUDIT, sample, AUDIT_COLS)
    return len(sample)


def main() -> None:
    frame = _read_csv(FRAME)
    labels_a = load_labels_a()
    if len(labels_a) != len(frame):
        raise SystemExit(
            f"labels-a cover {len(labels_a)} ids but frame has {len(frame)} rows"
        )

    overlap_path = BATCHES / "overlap.csv"
    overlap_rows = _read_csv(overlap_path) if overlap_path.exists() else []
    overlap_ids_list = [r["mention_id"] for r in overlap_rows]
    overlap_ids = set(overlap_ids_list)

    b_path = BATCHES / "labels-b-overlap.csv"
    labels_b: dict[str, dict[str, str]] | None = None
    if b_path.exists():
        labels_b = {}
        for row in _read_csv(b_path):
            labels_b[row["mention_id"]] = {c: row[c] for c in LABEL_COLS}

    mentions = merge_mentions(frame, labels_a, labels_b, overlap_ids)
    _write_csv(MENTIONS, mentions, MENTION_COLS)

    if labels_b is not None:
        if set(labels_b) != overlap_ids:
            raise SystemExit(
                "labels-b-overlap.csv mention_ids must equal overlap.csv exactly"
            )
        frame_by_id = {r["mention_id"]: r for r in frame}
        payload = write_agreement(frame_by_id, labels_a, labels_b, overlap_ids_list)
        print(
            f"agreement: kappa={payload['cohens_kappa']:.4f} "
            f"exact={payload['exact_agreement']:.4f} "
            f"disagree={payload['n_disagree']}/{payload['n_overlap']}"
        )
    else:
        print("labels-b-overlap.csv absent; skipped agreement artefacts")

    n_audit = write_audit(mentions, overlap_ids)
    print(f"wrote {MENTIONS.relative_to(ROOT)} ({len(mentions)} rows)")
    print(f"wrote {AUDIT.relative_to(ROOT)} ({n_audit} rows, seed={AUDIT_SEED})")


if __name__ == "__main__":
    main()
