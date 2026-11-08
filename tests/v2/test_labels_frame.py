"""Offline checks for the W3 unlabelled mention frame (data/v2/labels/)."""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LABELS = ROOT / "data" / "v2" / "labels"
FRAME = LABELS / "frame.csv"
BATCHES = LABELS / "batches"
COLS = [
    "mention_id",
    "alias",
    "alias_fold",
    "ambiguity_stratum",
    "mention_text",
    "source",
    "source_url",
]
FORBIDDEN = {"label_qid", "rationale", "labelled_date", "label", "qid"}


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_frame_columns_and_min_rows():
    rows = _read(FRAME)
    assert len(rows) >= 300
    assert list(rows[0].keys()) == COLS
    for row in rows:
        assert set(row.keys()) == set(COLS)
        assert row["mention_id"]
        assert row["mention_text"]
        assert row["source"] in {"gdelt", "hackernews", "wikipedia"}
        assert row["source_url"].startswith("http")
        assert row["ambiguity_stratum"] in {"ambiguous", "unambiguous"}


def test_mention_ids_unique():
    ids = [r["mention_id"] for r in _read(FRAME)]
    assert len(ids) == len(set(ids))


def test_frame_has_no_label_columns():
    with FRAME.open(encoding="utf-8", newline="") as f:
        header = next(csv.reader(f))
    assert header == COLS
    assert not (set(header) & FORBIDDEN)
    # Labels live in mentions.csv / batch files, never back in frame.csv.
    # Rule-based build_labels.py must stay gone (merge is join-only).
    assert not (ROOT / "scripts" / "build_labels.py").exists()


def test_batches_cover_frame_exactly_once():
    frame_ids = [r["mention_id"] for r in _read(FRAME)]
    batch_ids: list[str] = []
    for i in range(1, 5):
        path = BATCHES / f"frame-{i}.csv"
        rows = _read(path)
        assert list(rows[0].keys()) == COLS
        assert 70 <= len(rows) <= 90  # about 80 each
        batch_ids.extend(r["mention_id"] for r in rows)
    assert sorted(batch_ids) == sorted(frame_ids)
    assert len(batch_ids) == len(set(batch_ids))


def test_overlap_is_subset_of_frame_size_80():
    frame_ids = {r["mention_id"] for r in _read(FRAME)}
    overlap = _read(BATCHES / "overlap.csv")
    assert list(overlap[0].keys()) == COLS
    assert len(overlap) == 80
    oids = [r["mention_id"] for r in overlap]
    assert len(oids) == len(set(oids))
    assert set(oids) <= frame_ids
    # 20 from each batch
    by_batch = []
    for i in range(1, 5):
        bids = {r["mention_id"] for r in _read(BATCHES / f"frame-{i}.csv")}
        by_batch.append(sum(1 for oid in oids if oid in bids))
    assert by_batch == [20, 20, 20, 20]
    strata = {r["ambiguity_stratum"] for r in overlap}
    assert strata == {"ambiguous", "unambiguous"}


def test_guideline_exists_and_forbids_rule_labels():
    text = (LABELS / "guideline.md").read_text(encoding="utf-8")
    assert "OTHER_PERSON" in text
    assert "NOT_PERSON" in text
    assert "CANT_TELL" in text
    assert "Drake" in text and "Lisa" in text and "Mona Lisa" in text
    lower = text.casefold()
    assert "no script" in lower or "forbidden" in lower
    assert "mention_text" in lower
