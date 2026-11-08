"""Checks for merged W3 labels (mentions.csv is a pure join; κ from batch files)."""

from __future__ import annotations

import csv
import json
import random
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LABELS = ROOT / "data" / "v2" / "labels"
BATCHES = LABELS / "batches"
FRAME = LABELS / "frame.csv"
MENTIONS = LABELS / "mentions.csv"
AGREEMENT = LABELS / "agreement.json"
DISAGREEMENTS = LABELS / "disagreements.csv"
AUDIT = LABELS / "audit.csv"
OWNER_ADJUDICATION_CSV = LABELS / "owner_adjudication.csv"
DECISION_ADJUDICATION = ROOT / "decisions" / "w3-label-adjudication.md"

FRAME_COLS = [
    "mention_id",
    "alias",
    "alias_fold",
    "ambiguity_stratum",
    "mention_text",
    "source",
    "source_url",
]
MENTION_COLS = FRAME_COLS + ["label_qid", "rationale", "labeller", "status"]
VALID_STATUS = {"agreed", "disputed", "single"}
VALID_SPECIAL = {"NOT_PERSON", "OTHER_PERSON", "CANT_TELL"}


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _labels_a() -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for i in range(1, 5):
        for row in _read(BATCHES / f"labels-a-{i}.csv"):
            out[row["mention_id"]] = row
    return out


def _cohens_kappa(labels_a: list[str], labels_b: list[str]) -> float:
    n = len(labels_a)
    cats = sorted(set(labels_a) | set(labels_b))
    pairs = Counter(zip(labels_a, labels_b, strict=True))
    n_a = Counter(labels_a)
    n_b = Counter(labels_b)
    po = sum(pairs[(c, c)] for c in cats) / n
    pe = sum((n_a[c] / n) * (n_b[c] / n) for c in cats)
    if pe == 1.0:
        return 1.0 if po == 1.0 else 0.0
    return (po - pe) / (1.0 - pe)


def test_mentions_structure_and_every_row_labelled():
    frame = _read(FRAME)
    mentions = _read(MENTIONS)
    assert len(mentions) == len(frame) == 320
    assert list(mentions[0].keys()) == MENTION_COLS
    assert [r["mention_id"] for r in mentions] == [r["mention_id"] for r in frame]
    for row in mentions:
        assert row["label_qid"], f"missing label for {row['mention_id']}"
        assert row["rationale"], f"missing rationale for {row['mention_id']}"
        assert row["labeller"], f"missing labeller for {row['mention_id']}"
        assert row["status"] in VALID_STATUS
        q = row["label_qid"]
        assert q in VALID_SPECIAL or (q.startswith("Q") and q[1:].isdigit())


def test_mentions_is_pure_join_of_batch_files():
    """Every label field in mentions.csv equals the A-batch row (no alteration)."""
    labels_a = _labels_a()
    frame_by_id = {r["mention_id"]: r for r in _read(FRAME)}
    overlap_ids = {r["mention_id"] for r in _read(BATCHES / "overlap.csv")}
    labels_b = {r["mention_id"]: r for r in _read(BATCHES / "labels-b-overlap.csv")}

    for row in _read(MENTIONS):
        mid = row["mention_id"]
        a = labels_a[mid]
        fr = frame_by_id[mid]
        for c in FRAME_COLS:
            assert row[c] == fr[c]
        assert row["label_qid"] == a["label_qid"]
        assert row["rationale"] == a["rationale"]
        assert row["labeller"] == a["labeller"]
        if mid in overlap_ids:
            expected = (
                "agreed"
                if labels_b[mid]["label_qid"] == a["label_qid"]
                else "disputed"
            )
            assert row["status"] == expected
        else:
            assert row["status"] == "single"

    assert not (ROOT / "scripts" / "build_labels.py").exists()


def test_kappa_from_batch_files_matches_agreement_json():
    overlap_ids = [r["mention_id"] for r in _read(BATCHES / "overlap.csv")]
    labels_a = _labels_a()
    labels_b = {r["mention_id"]: r for r in _read(BATCHES / "labels-b-overlap.csv")}
    a_labs = [labels_a[m]["label_qid"] for m in overlap_ids]
    b_labs = [labels_b[m]["label_qid"] for m in overlap_ids]
    n_agree = sum(1 for a, b in zip(a_labs, b_labs, strict=True) if a == b)
    expected_exact = n_agree / len(overlap_ids)
    expected_kappa = _cohens_kappa(a_labs, b_labs)

    payload = json.loads(AGREEMENT.read_text(encoding="utf-8"))
    assert payload["n_overlap"] == len(overlap_ids) == 80
    assert payload["n_agree"] == n_agree
    assert payload["n_disagree"] == len(overlap_ids) - n_agree
    assert payload["exact_agreement"] == expected_exact
    assert abs(payload["cohens_kappa"] - expected_kappa) < 1e-12

    disagree = _read(DISAGREEMENTS)
    assert len(disagree) == payload["n_disagree"]
    for row in disagree:
        mid = row["mention_id"]
        assert labels_a[mid]["label_qid"] != labels_b[mid]["label_qid"]
        assert row["label_qid_a"] == labels_a[mid]["label_qid"]
        assert row["label_qid_b"] == labels_b[mid]["label_qid"]
        assert row["rationale_a"] == labels_a[mid]["rationale"]
        assert row["rationale_b"] == labels_b[mid]["rationale"]


def test_owner_adjudication_not_needed_is_recorded_verbatim():
    """Owner said 'not needed': no invented owner labels; disputed stay disputed."""
    text = DECISION_ADJUDICATION.read_text(encoding="utf-8")
    # Verbatim owner answer appears in a blockquote (allow leading '> ').
    assert re.search(r"(?m)^>\s*not needed\s*$", text), (
        "decisions/w3-label-adjudication.md must quote the owner answer verbatim"
    )

    assert not OWNER_ADJUDICATION_CSV.exists(), (
        "owner_adjudication.csv must not be invented when the owner said not needed"
    )

    payload = json.loads(AGREEMENT.read_text(encoding="utf-8"))
    assert payload["owner_adjudication"] == "not needed"
    assert payload["audit_rows_checked"] == 0
    assert payload["audit_rows_wrong"] == 0
    assert payload["audit_error_rate"] is None

    labels_a = _labels_a()
    overlap_ids = {r["mention_id"] for r in _read(BATCHES / "overlap.csv")}
    labels_b = {r["mention_id"]: r for r in _read(BATCHES / "labels-b-overlap.csv")}

    for row in _read(MENTIONS):
        assert row["labeller"] != "owner"
        assert row["status"] != "adjudicated"
        mid = row["mention_id"]
        if mid in overlap_ids and labels_b[mid]["label_qid"] != labels_a[mid]["label_qid"]:
            assert row["status"] == "disputed"


def test_audit_is_fixed_seed_ten_percent_of_non_overlap():
    overlap_ids = {r["mention_id"] for r in _read(BATCHES / "overlap.csv")}
    mentions = _read(MENTIONS)
    non_overlap = [r for r in mentions if r["mention_id"] not in overlap_ids]
    assert len(non_overlap) == 240
    rng = random.Random(20261107)
    expected_ids = sorted(
        r["mention_id"] for r in rng.sample(non_overlap, round(240 * 0.10))
    )
    audit = _read(AUDIT)
    assert [r["mention_id"] for r in audit] == expected_ids
    assert list(audit[0].keys()) == [
        "mention_id",
        "mention_text",
        "alias",
        "label_qid",
        "rationale",
    ]
    by_id = {r["mention_id"]: r for r in mentions}
    for row in audit:
        src = by_id[row["mention_id"]]
        assert row["mention_id"] not in overlap_ids
        assert row["mention_text"] == src["mention_text"]
        assert row["alias"] == src["alias"]
        assert row["label_qid"] == src["label_qid"]
        assert row["rationale"] == src["rationale"]
