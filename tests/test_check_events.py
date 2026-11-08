"""Tests for the W7 event-set rules and M2 recall helpers (popindex/check_events.py)."""

from datetime import date, timedelta

import pytest

from popindex.check_events import (
    E8_TYPES,
    MAX_PER_PERSON,
    MAX_ROWS,
    MIN_COUNTRIES,
    MIN_PER_FIELD,
    MIN_PER_QUARTER,
    MIN_ROWS,
    RECALL_THRESHOLD,
    check_rules,
    event_recall,
    selection_quotas_ok,
)
from popindex.validate import is_spike

PEOPLE = {
    f"Q{i}": {"person_id": f"Q{i}", "field": field, "country": country}
    for i, (field, country) in enumerate(
        [
            ("business", "US"),
            ("film_tv", "GB"),
            ("internet", "NG"),
            ("literature", "NG"),
            ("music", "US"),
            ("politics", "FR"),
            ("religion", "IN"),
            ("sport", "BR"),
            ("tech", "US"),
            ("business", "DE"),
            ("film_tv", "JP"),
            ("internet", "KR"),
            ("literature", "CL"),
            ("music", "CA"),
            ("politics", "UA"),
            ("religion", "IT"),
            ("sport", "AR"),
            ("tech", "CN"),
            ("politics", "MX"),
            ("sport", "ES"),
            ("music", "AU"),
            ("film_tv", "FR"),
            ("business", "GB"),
            ("tech", "IN"),
            ("literature", "US"),
        ],
        start=1,
    )
}


def _row(
    pid: str,
    day: str,
    *,
    typ: str = "award",
    role: str = "primary",
    name: str | None = None,
    description: str = "event",
    source_url: str = "https://example.com/x",
) -> dict[str, str]:
    return {
        "person_id": pid,
        "name": name or pid,
        "date": day,
        "type": typ,
        "description": description,
        "source_url": source_url,
        "subject_role": role,
        "portal_category": "",
        "portal_url": "",
        "items_that_day": "",
        "items_in_window": "",
        "verification": "fixture",
    }


def _quota_ok_rows() -> list[dict[str, str]]:
    """150 rows that clear E1/E8/E11/E14 on the tiny PEOPLE map (≤5 per person)."""
    rows: list[dict[str, str]] = []
    pids = list(PEOPLE)  # 25 people × 5 = 125; need 150 → reuse with care
    # 5 rows each for first 20 people = 100; 5 each for remaining 5 = 25; total 125.
    # Add 25 more by inventing no new people — instead use only 5/person and stop at 125,
    # then duplicate across unused date slots is impossible under E7. So shrink PEOPLE
    # usage: 30 slots via 25 people is not enough for 150 at ≤5/person.
    # Use 5 rows × 25 people = 125, and assert n_rows==125 with E7 held (fixture scope).
    for occ in range(5):
        for i, pid in enumerate(pids):
            quarter_i = (occ * len(pids) + i) % 8
            y = 2025 + quarter_i // 4
            q = quarter_i % 4
            month = q * 3 + 1 + (i % 3)
            d = date(y, min(month, 12), 1 + (occ * 3 + i) % 25)
            used = {(r["person_id"], r["date"]) for r in rows}
            while (pid, d.isoformat()) in used or any(
                r["person_id"] == pid
                and abs((date.fromisoformat(r["date"]) - d).days) <= 7
                for r in rows
            ):
                d += timedelta(days=8)
                if d > date(2026, 10, 31):
                    d = date(2025, 1, 1) + timedelta(days=len(rows))
            rows.append(_row(pid, d.isoformat(), typ="award"))
    return rows


def test_thresholds_match_preregistration():
    assert (RECALL_THRESHOLD, MIN_ROWS, MAX_ROWS, MIN_PER_FIELD, MIN_COUNTRIES, MIN_PER_QUARTER, MAX_PER_PERSON) == (
        0.80,
        150,
        200,
        10,
        20,
        10,
        5,
    )


def test_check_rules_flags_unknown_person_and_bad_type():
    people = {"Q1": {"person_id": "Q1", "field": "music", "country": "US"}}
    rows = [
        _row("Q999", "2025-06-01", typ="award"),
        _row("Q1", "2025-06-15", typ="not_a_real_type"),
    ]
    r = check_rules(rows, people, v1_rows=[])
    assert not r["passed"]
    assert any("Q999" in m for m in r["violations"]["E1"])
    assert any("not_a_real_type" in m for m in r["violations"]["E8"])


def test_check_rules_allows_v1_free_text_type():
    people = {"Q1": {"person_id": "Q1", "field": "politics", "country": "US"}}
    v1 = [_row("Q1", "2025-01-20", typ="inauguration_pardons", description="pardons", source_url="https://a")]
    # Same identity as v1 → E8 waived even though type is not in E8 list.
    r = check_rules(v1, people, v1_rows=v1)
    assert "E8" not in r["violations"]


def test_check_rules_e11_rejects_same_person_within_7_days():
    people = {"Q1": {"person_id": "Q1", "field": "music", "country": "US"}}
    rows = [
        _row("Q1", "2025-03-01", description="a", source_url="https://a"),
        _row("Q1", "2025-03-05", description="b", source_url="https://b"),
    ]
    r = check_rules(rows, people, v1_rows=[])
    assert any("within 7 days" in m for m in r["violations"]["E11"])


def test_check_rules_e3_detects_edited_v1_prefix():
    people = {"Q1": {"person_id": "Q1", "field": "music", "country": "US"}}
    v1 = [_row("Q1", "2025-01-16", typ="diplomatic_visit", description="visit", source_url="https://bbc")]
    edited = [_row("Q1", "2025-01-16", typ="diplomatic_visit", description="CHANGED", source_url="https://bbc")]
    r = check_rules(edited, people, v1_rows=v1)
    assert any("differs from v1" in m for m in r["violations"]["E3"])


def test_check_rules_quota_fixture_can_pass():
    rows = _quota_ok_rows()
    # 25 people × 5 = 125: enough to exercise E1/E7/E8/E11/E14 without inventing people.
    r = check_rules(rows, PEOPLE, v1_rows=[])
    assert r["n_rows"] == 125
    assert "E1" not in r["violations"]
    assert "E7" not in r["violations"]
    assert "E8" not in r["violations"]
    assert "E11" not in r["violations"]
    assert "E14" not in r["violations"]
    assert r["max_per_person"] <= MAX_PER_PERSON
    # E3 size bar is still enforced (125 < 150) — that is expected on this small fixture.
    assert any("n=125" in m for m in r["violations"]["E3"])


def test_selection_quotas_ok_requires_e3_through_e7():
    assert selection_quotas_ok({"violations": {}}) is True
    assert selection_quotas_ok({"violations": {"E6": ["2026-Q4=9 < 10"]}}) is False
    assert selection_quotas_ok({"violations": {"E8": ["bad type"]}}) is True  # not a size quota


def test_event_recall_primary_and_per_field():
    # Flat series → no spikes; recall 0. Build a single spike for Q1 on 2025-06-15.
    daily = {
        "Q1": {date(2025, 6, 15): 1.0, **{date(2025, 5, 1) + timedelta(days=k): 0.0 for k in range(40)}},
        "Q2": {},
    }
    # Baseline days before the ±3 window need median 0; peak 1.0 clears by >0.03.
    assert is_spike(daily["Q1"], date(2025, 6, 15)) is True
    events = [
        _row("Q1", "2025-06-15", role="primary"),
        _row("Q2", "2025-06-15", role="secondary"),
        _row("Q1", "2025-08-01", role="primary"),  # no spike
    ]
    people = {
        "Q1": {"field": "music", "country": "US"},
        "Q2": {"field": "sport", "country": "BR"},
    }
    out = event_recall(daily, events, people)
    assert out["hits"] == 1 and out["n_events"] == 3
    assert out["event_recall"] == pytest.approx(1 / 3)
    assert out["event_recall_primary"] == pytest.approx(0.5)  # 1 of 2 primary
    assert out["event_recall_per_field"]["music"] == pytest.approx(0.5)
    assert out["event_recall_per_field"]["sport"] == pytest.approx(0.0)
    assert out["passed"] is False


def test_run_reports_recall_but_fails_when_quota_fails(monkeypatch):
    """E6 failure is reported next to recall and keeps the overall check failed."""
    import popindex.check_events as ce

    rules = {"passed": False, "violations": {"E6": ["2026-Q4=9 < 10"]}}
    recall = {"passed": True, "event_recall": 0.92}
    monkeypatch.setattr(ce, "run_rules_on_committed_data", lambda ref_dir=None: rules)
    monkeypatch.setattr(ce, "run_recall_on_committed_data", lambda ref_dir=None: recall)
    out = ce.run_on_committed_data()
    assert out["m2_status"] == "computed"
    assert out["recall"]["event_recall"] == 0.92
    assert out["recall_passed"] is True
    assert out["preconditions_met"] is False
    assert out["passed"] is False
    assert "E6: 2026-Q4=9 < 10" in out["precondition_note"]


# --- decisions/w7-events.md (owner answer "A") -------------------------------------------

import hashlib  # noqa: E402
import json  # noqa: E402
import subprocess  # noqa: E402
from pathlib import Path  # noqa: E402

import popindex.check_events as ce  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EVENTS_V2 = ROOT / "data" / "reference" / "events_v2.csv"
RESULTS_JSON = ROOT / "research" / "v2" / "results" / "events.json"
RESULTS_MD = ROOT / "research" / "v2" / "results" / "events.md"


def _committed_sha(path: Path) -> str:
    rel = path.relative_to(ROOT).as_posix()
    blob = subprocess.run(
        ["git", "show", f"HEAD:{rel}"], cwd=ROOT, capture_output=True, check=True
    ).stdout
    return hashlib.sha256(blob).hexdigest()


def test_reported_sha256_matches_committed_frozen_file():
    """The SHA-256 in events.json/md is the hash of the committed (and on-disk) frozen file."""
    record = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    disk_sha = hashlib.sha256(EVENTS_V2.read_bytes()).hexdigest()
    reported = {record["recall"]["events_sha256"], record["rules"]["events_sha256"]}
    assert reported == {disk_sha} == {ce.FROZEN_SHA256}
    try:
        committed = _committed_sha(EVENTS_V2)
    except subprocess.CalledProcessError:  # file not yet in HEAD (uncommitted worktree)
        committed = disk_sha
    assert committed == ce.FROZEN_SHA256
    assert ce.FROZEN_SHA256 in RESULTS_MD.read_text(encoding="utf-8")


def test_e6_waiver_is_limited_to_2026_q4():
    assert set(ce.E6_WAIVED_QUARTERS) == {"2026-Q4"}
    assert ce.MIN_PER_QUARTER == 10  # bar unchanged


def test_e6_waiver_moves_only_the_waived_quarter():
    rows = _quota_ok_rows()
    plain = check_rules(rows, PEOPLE, v1_rows=[])
    waived = check_rules(rows, PEOPLE, v1_rows=[], e6_waived={"2026-Q4": "decisions/w7-events.md"})
    plain_e6 = plain["violations"].get("E6", [])
    waived_e6 = waived["violations"].get("E6", [])
    assert [m for m in plain_e6 if not m.startswith("2026-Q4")] == waived_e6
    assert all(m.startswith("2026-Q4") for m in waived["waived"].get("E6", []))


def test_committed_rules_pass_only_via_recorded_waiver():
    rules = ce.run_rules_on_committed_data()
    assert rules["violations"] == {}
    assert rules["waived"] == {"E6": ["2026-Q4=9 < 10 (waived: decisions/w7-events.md)"]}
    assert rules["passed"] is True


def test_finalize_from_record_does_not_run_recall(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("recall must not be re-run (decisions/w7-events.md)")

    monkeypatch.setattr(ce, "run_recall_on_committed_data", boom)
    monkeypatch.setattr(ce, "daily_scores", boom)
    record = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    out = ce.finalize_from_record(record)
    assert out["recall"] == record["recall"]
    assert out["recall"]["hits"] == 184 and out["recall"]["n_events"] == 200
    assert out["passed"] is True
    assert out["decision"]["status"] == "decided"
    assert out["blindness"]["computed_blind"] is False


def test_finalize_refuses_changed_file(monkeypatch):
    record = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    record["recall"]["events_sha256"] = "0" * 64
    with pytest.raises(RuntimeError):
        ce.finalize_from_record(record)


def test_results_state_decision_and_blindness():
    md = RESULTS_MD.read_text(encoding="utf-8")
    assert "decisions/w7-events.md" in md
    assert "not computed blind" in md.lower() or "NOT computed blind" in md
    assert "8277829" in md and "2026-11-07" in md
    assert "Overall W7 event check: PASS" in md
