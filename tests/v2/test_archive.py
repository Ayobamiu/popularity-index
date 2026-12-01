"""Ranking archive: frozen originals, added revisions, tamper check."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from popindex import archive

NAMES = {"Q1": "Ann", "Q2": "Bob", "Q3": "Cy"}
T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
T1 = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)


def _run(root, history, through, now=T0, status="published", reason=None):
    return archive.update(status=status, now=now, root=root, history=history,
                          published_through=through, names=NAMES, commit="abc",
                          fingerprints={"wikipedia": []}, reason=reason)


def test_archives_published_days_only_with_ranks_and_exact_scores(tmp_path):
    hist = {"2026-11-28": {"Q1": "0.5", "Q2": "0.9", "Q3": "0.5"},
            "2026-11-29": {"Q1": "0.1", "Q2": "0.2", "Q3": "0.3"}}
    done = _run(tmp_path, hist, "2026-11-28")
    assert done == {"new": ["2026-11-28"], "revised": []}
    assert not (tmp_path / "2026" / "11" / "29.csv").exists()  # not published yet
    text = (tmp_path / "2026" / "11" / "28.csv").read_text()
    # ties broken by person_id; score strings kept byte-for-byte
    assert text == "rank,person_id,person,score\n1,Q2,Bob,0.9\n2,Q1,Ann,0.5\n3,Q3,Cy,0.5\n"
    rec = json.loads((tmp_path / "2026" / "11" / "28.json").read_text())
    assert rec["status"] == "published" and rec["code_commit"] == "abc"
    assert rec["csv_sha256"] == archive.sha256(text.encode())


def test_rerun_writes_nothing(tmp_path):
    hist = {"2026-11-28": {"Q1": "0.5", "Q2": "0.9"}}
    _run(tmp_path, hist, "2026-11-28")
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    assert _run(tmp_path, hist, "2026-11-28", now=T1) == {"new": [], "revised": []}
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before


def test_changed_day_adds_revision_and_keeps_original(tmp_path):
    _run(tmp_path, {"2026-11-28": {"Q1": "0.5", "Q2": "0.9"}}, "2026-11-28")
    orig = (tmp_path / "2026" / "11" / "28.csv").read_bytes()
    done = _run(tmp_path, {"2026-11-28": {"Q1": "0.95", "Q2": "0.9"}}, "2026-11-28",
                now=T1, reason="test reason")
    assert done == {"new": [], "revised": ["2026-11-28"]}
    assert (tmp_path / "2026" / "11" / "28.csv").read_bytes() == orig
    rev = json.loads((tmp_path / "2026" / "11" / "28.rev1.json").read_text())
    assert rev["status"] == "revised" and rev["revises"] == "28.csv"
    assert rev["reason"] == "test reason"
    assert (tmp_path / "2026" / "11" / "28.rev1.csv").read_text().splitlines()[1].startswith("1,Q1,")
    # a third change becomes rev2, revising rev1
    _run(tmp_path, {"2026-11-28": {"Q1": "0.1", "Q2": "0.9"}}, "2026-11-28", now=T1)
    assert json.loads((tmp_path / "2026" / "11" / "28.rev2.json").read_text())["revises"] == "28.rev1.csv"
    idx = json.loads((tmp_path / "index.json").read_text())
    assert [v["file"] for v in idx["days"][0]["versions"]] == [
        "2026/11/28.csv", "2026/11/28.rev1.csv", "2026/11/28.rev2.csv"]


def test_tampered_file_fails_loudly(tmp_path):
    _run(tmp_path, {"2026-11-28": {"Q1": "0.5"}}, "2026-11-28")
    f = tmp_path / "2026" / "11" / "28.csv"
    f.write_text(f.read_text().replace("0.5", "0.6"))
    assert archive.verify(tmp_path) == ["2026/11/28.csv: changed since it was recorded"]
    with pytest.raises(archive.ArchiveError, match="integrity"):
        _run(tmp_path, {"2026-11-28": {"Q1": "0.5"}}, "2026-11-28", now=T1)


def test_retrospective_status_for_backfill(tmp_path):
    _run(tmp_path, {"2025-01-01": {"Q1": "0.5"}}, "2025-01-01", status="retrospective")
    assert json.loads((tmp_path / "2025" / "01" / "01.json").read_text())["status"] == "retrospective"
    assert "retrospective" in (tmp_path / "index.html").read_text()
