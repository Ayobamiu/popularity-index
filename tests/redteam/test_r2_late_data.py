"""Red team R2 (A7): late-data and backfill games against the daily update.

Write-up: ``redteam/round2/rt-late-data.md``. Every test is offline: a
scripted in-memory source stands in for the network, and each test owns a
fresh ``tmp_path`` store. The assertions pin the MEASURED behaviour of
``popindex.update`` / ``popindex.storage`` (both the holes that remain open
pending an owner decision and the three update/storage-layer fixes this task
made), so any later change to that behaviour is a deliberate, visible edit.

Attacks (letters match the write-up):
  A  withhold a day, then backfill a pump into it
  B  revise past days after scores were published (inside / outside look-back)
  C  serve future-dated and duplicated rows
  D  return a partial day (only the attacker's row)
  E  kill the update mid-run (E1 before manifest, E2 before derived rebuild)
  F  replay an old vintage (F1 upstream re-serves stale values, F2 backdated run)
"""

from __future__ import annotations

import json
import shutil
import socket
from datetime import date, timedelta
from pathlib import Path

import pytest

from popindex import storage, update
from popindex.types import Observation

D0 = date(2026, 10, 1)
ONE = timedelta(days=1)
PEOPLE = [f"P{j}" for j in range(6)]  # P0 is the attacker: always the smallest
BOOT_FIRST, BOOT_LAST = 8, 29  # bootstrap runs on D0+8 .. D0+29


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    def _blocked(*a, **k):
        raise AssertionError("network access attempted in offline red-team test")

    monkeypatch.setattr(socket, "socket", _blocked)


class ScriptSource:
    """A source whose upstream is a mutable ``{day: {person: value}}`` dict."""

    def __init__(self, name: str, seed: int, lag_days: int = 1):
        self.name = name
        self.lag_days = lag_days
        self.data = {
            D0 + i * ONE: {p: 100.0 + 10 * j + ((i * 7 + j * 3 + seed) % 5) for j, p in enumerate(PEOPLE)}
            for i in range(60)
        }
        self.extra: dict[date, list[Observation]] = {}  # extra rows served when day is asked

    def fetch(self, person_ids, start, end):
        return self.fetch_latest(person_ids, start, end)

    def fetch_latest(self, person_ids, start, end):
        out: list[Observation] = []
        d = start
        while d <= end:
            out.extend(Observation(p, self.name, d, v) for p, v in self.data.get(d, {}).items())
            out.extend(self.extra.get(d, []))
            d += ONE
        return out


class World:
    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.alpha = ScriptSource("alpha", 0)
        self.beta = ScriptSource("beta", 1)
        self.dirs = dict(
            v2_dir=tmp / "v2",
            derived_dir=tmp / "derived",
            scores_dir=tmp / "scores",
            cache_dir=tmp / "cache",
            people_path=None,
        )

    @property
    def sources(self):
        return {"alpha": self.alpha, "beta": self.beta}

    def run(self, today: date, **kw):
        return update.run(today, sources=self.sources, **self.dirs, **kw)

    def boot(self):
        for i in range(BOOT_FIRST, BOOT_LAST + 1):
            self.run(D0 + i * ONE)
        return self

    def latest(self) -> dict:
        return json.loads((self.dirs["scores_dir"] / "latest.json").read_text())

    def history(self) -> dict[tuple[str, str], float]:
        rows = storage.read_csv_gz(self.dirs["scores_dir"] / "history.csv.gz")
        return {(r["person_id"], r["date"]): float(r["score"]) for r in rows}

    def as_of(self, day: date) -> dict:
        return update.scores_as_of(
            day, sources=self.sources, v2_dir=self.dirs["v2_dir"], derived_dir=self.dirs["derived_dir"],
            people_path=None,
        )

    def folded(self, name: str) -> dict:
        return storage.fold_vintages(name, self.dirs["v2_dir"])


def _strip(payload: dict) -> dict:
    return {k: v for k, v in payload.items() if k != "as_of"}


def _row(payload: dict, pid: str) -> dict:
    return {r["person_id"]: r for r in payload["rows"]}[pid]


# --- A: withhold, then backfill a pump --------------------------------------


def test_a_withhold_then_backfill_pump_rewrites_history_not_as_of(tmp_path):
    w = World(tmp_path).boot()
    x = D0 + 30 * ONE  # due on D0+31 (lag 1)
    honest = dict(w.alpha.data[x])
    w.alpha.data[x] = {}  # withhold
    w.run(D0 + 31 * ONE)
    published_31 = w.latest()
    assert ("P0", x.isoformat()) not in w.folded("alpha")
    assert storage.gaps("alpha", w.dirs["v2_dir"]) == [x.isoformat()]  # recorded as gap, never 0
    p0_withheld = w.history()[("P0", x.isoformat())]

    # Backfill 5 days later with the attacker pumped to 1000x on that day.
    w.alpha.data[x] = {**honest, "P0": 1e6}
    for i in range(32, 37):
        w.run(D0 + i * ONE)
    p0_after = w.history()[("P0", x.isoformat())]
    assert p0_after > p0_withheld  # the published history for day x moved
    assert storage.gaps("alpha", w.dirs["v2_dir"]) == []
    log = [e for e in storage.revision_log("alpha", w.dirs["v2_dir"]) if e["person_id"] == "P0"]
    assert log == [
        {"person_id": "P0", "date": x.isoformat(), "status": "new", "value": "1000000.0", "prev_value": "",
         "first_seen": (D0 + 32 * ONE).isoformat(), "vintage": "vintages/alpha/2026-11/2026-11-02.csv.gz"}
    ]
    # The pump arrived on the very first re-check (the day is inside the look-back).
    # Reproducibility holds: the index as known on D0+31 is what was published.
    assert _strip(w.as_of(D0 + 31 * ONE)) == published_31
    # A rank-based score caps the pump: P0 is #1 on alpha that day, no more.
    assert p0_after <= 1.0


def test_a_backfill_past_retry_window_is_never_fetched(tmp_path):
    w = World(tmp_path).boot()
    x = D0 + 30 * ONE
    w.alpha.data[x] = {}
    for i in range(31, 31 + update.MISSING_RETRY_DAYS + 1):
        w.run(D0 + i * ONE)
    # Backfill only after the retry window has closed: ignored for good.
    w.alpha.data[x] = {p: 1e6 if p == "P0" else 1.0 for p in PEOPLE}
    w.run(D0 + (31 + update.MISSING_RETRY_DAYS + 1) * ONE)
    assert ("P0", x.isoformat()) not in w.folded("alpha")
    assert x.isoformat() in storage.gaps("alpha", w.dirs["v2_dir"])


# --- B: revise past days after publication ----------------------------------


def test_b_revision_inside_lookback_lands_as_new_vintage(tmp_path):
    w = World(tmp_path).boot()
    published = w.latest()
    old_files = {p: p.read_bytes() for p in storage.list_vintages("alpha", w.dirs["v2_dir"])}
    target = D0 + (BOOT_LAST - 3) * ONE  # 3 days back: inside the 7-day look-back
    hist_before = w.history()[("P0", target.isoformat())]
    w.alpha.data[target]["P0"] = 1e6
    report = w.run(D0 + (BOOT_LAST + 1) * ONE)
    assert w.folded("alpha")[("P0", target.isoformat())] == "1000000.0"
    assert report["sources"]["alpha"]["largest_revision"]["person_id"] == "P0"
    assert w.history()[("P0", target.isoformat())] > hist_before
    for p, b in old_files.items():  # committed vintages untouched
        assert p.read_bytes() == b
    assert _strip(w.as_of(D0 + BOOT_LAST * ONE)) == published


def test_b_revision_outside_lookback_is_ignored(tmp_path):
    w = World(tmp_path).boot()
    target = D0 + (BOOT_LAST - 1 - update.LOOKBACK_DAYS - 2) * ONE  # 9 days before due
    before = w.folded("alpha")[("P0", target.isoformat())]
    w.alpha.data[target]["P0"] = 1e6
    w.run(D0 + (BOOT_LAST + 1) * ONE)
    assert w.folded("alpha")[("P0", target.isoformat())] == before


# --- C: future-dated and duplicated rows ------------------------------------


def test_c_future_dated_rows_are_dropped(tmp_path):
    w = World(tmp_path).boot()
    today = D0 + (BOOT_LAST + 1) * ONE
    future = today + 5 * ONE
    due = today - ONE
    w.alpha.extra[due] = [Observation("P0", "alpha", future, 1e6)]
    w.run(today)
    assert not [k for k in w.folded("alpha") if k[1] > due.isoformat()]
    assert w.latest()["date"] == due.isoformat()


def test_c_duplicated_rows_keep_one_and_log_n_duplicates(tmp_path):
    """CLOSED (Q-LD1 option b): one row per person-day; repeats logged as n_duplicates.

    Was: a row served k times was summed (10× lifted P0's score). The owner approved
    last-wins + n_duplicates (decisions/redteam-fixes.md); this test now asserts the
    defence, not the open hole.
    """
    w = World(tmp_path).boot()
    today = D0 + (BOOT_LAST + 1) * ONE
    due = today - ONE
    v = w.alpha.data[due]["P0"]
    w.alpha.extra[due] = [Observation("P0", "alpha", due, v) for _ in range(9)]  # 10 copies total
    report = w.run(today)
    assert float(w.folded("alpha")[("P0", due.isoformat())]) == pytest.approx(v)
    assert report["sources"]["alpha"]["n_duplicates"] == 9
    clean = World(tmp_path / "clean").boot()
    clean.run(today)
    assert _row(w.latest(), "P0")["score"] == pytest.approx(_row(clean.latest(), "P0")["score"])


# --- D: partial days ---------------------------------------------------------


def test_d_partial_day_writes_missing_and_retries_30_days(tmp_path):
    """CLOSED (Q-LD2 option b): missing rows for absent people + 30-day retry; no score change.

    Was: a partial day was invisible (not a gap) and healed only inside the 7-day
    look-back. The owner approved explicit missing rows plus a 30-day retry with
    scores unchanged (decisions/redteam-fixes.md).
    """
    w = World(tmp_path).boot()
    today = D0 + (BOOT_LAST + 1) * ONE
    due = today - ONE
    full = dict(w.alpha.data[due])
    w.alpha.data[due] = {"P0": full["P0"]}  # only the attacker's row
    report = w.run(today)
    partial = w.latest()
    assert storage.gaps("alpha", w.dirs["v2_dir"]) == []  # valued day is still not a full gap
    assert report["sources"]["alpha"]["n_missing"] == 5  # P1..P5 expected from d-1
    missing_keys = storage.recorded_missing("alpha", w.dirs["v2_dir"])
    assert {(f"P{j}", due.isoformat()) for j in range(1, 6)} <= missing_keys
    assert not [k for k in w.folded("alpha") if k[1] == due.isoformat() and k[0] != "P0"]
    clean = World(tmp_path / "clean").boot()
    clean.run(today)
    # Q-LD2: scores stay unchanged by the missing markers themselves; P0 is still
    # alone on alpha that day, so the lift from the partial report remains (visibility
    # + retry only — no scoring-side coverage cutoff).
    assert _row(partial, "P0")["score"] > _row(clean.latest(), "P0")["score"]
    # Outside the 7-day look-back but inside the 30-day missing retry: heal.
    later = today + 10 * ONE
    w.alpha.data[due] = full
    w.run(later)
    clean.run(later)
    assert w.history()[("P0", due.isoformat())] == clean.history()[("P0", due.isoformat())]
    for j in range(1, 6):
        assert (f"P{j}", due.isoformat()) in w.folded("alpha")
    # ...but what was published on `today` stays reproducible.
    assert _strip(w.as_of(today)) == partial


# --- E: kill the update mid-run ---------------------------------------------


def test_e0_crash_during_fetch_resumes_byte_identical(tmp_path):
    w = World(tmp_path).boot()
    ref = World(tmp_path / "ref").boot()
    today = D0 + (BOOT_LAST + 1) * ONE
    with pytest.raises(update.SimulatedCrash):
        w.run(today, crash_after=3)
    w.run(today)
    ref.run(today)
    assert update.tree_bytes([w.dirs["v2_dir"], w.dirs["derived_dir"], w.dirs["scores_dir"]]) \
        == update.tree_bytes([ref.dirs["v2_dir"], ref.dirs["derived_dir"], ref.dirs["scores_dir"]])


def test_e1_kill_between_vintage_and_manifest_is_repaired(tmp_path, monkeypatch):
    """FIXED: the orphan vintage is recorded on the next run (was: never)."""
    w = World(tmp_path).boot()
    today = D0 + (BOOT_LAST + 1) * ONE
    real = storage._ensure_manifest_entry

    def die(*a, **k):
        raise KeyboardInterrupt("killed")

    monkeypatch.setattr(storage, "_ensure_manifest_entry", die)
    with pytest.raises(KeyboardInterrupt):
        w.run(today)
    monkeypatch.setattr(storage, "_ensure_manifest_entry", real)
    assert storage.verify_vintages("alpha", w.dirs["v2_dir"])  # orphan: not in manifest
    report = w.run(today)
    assert report["sources"]["alpha"]["repaired_manifest"] == ["vintages/alpha/2026-10/2026-10-31.csv.gz"]
    assert storage.verify_vintages("alpha", w.dirs["v2_dir"]) == []
    assert storage.verify_vintages("beta", w.dirs["v2_dir"]) == []
    ref = World(tmp_path / "ref").boot()
    ref.run(today)
    assert w.latest() == ref.latest()


def test_e2_kill_between_vintage_and_derived_rebuild_is_healed(tmp_path, monkeypatch):
    """FIXED: stale derived partitions are rebuilt (was: stale scores published)."""
    w = World(tmp_path).boot()
    today = D0 + (BOOT_LAST + 1) * ONE
    due = today - ONE
    w.alpha.data[due]["P0"] = 1e6  # makes stale vs fresh derived state visible

    def die(*a, **k):
        raise KeyboardInterrupt("killed")

    real = storage.rebuild_derived
    monkeypatch.setattr(storage, "rebuild_derived", die)
    with pytest.raises(KeyboardInterrupt):
        w.run(today)
    monkeypatch.setattr(storage, "rebuild_derived", real)
    assert not storage.derived_fresh("alpha", w.dirs["v2_dir"], w.dirs["derived_dir"])
    w.run(today)  # resume: the diff is empty (vintage already committed)
    assert storage.derived_fresh("alpha", w.dirs["v2_dir"], w.dirs["derived_dir"])
    ref = World(tmp_path / "ref").boot()
    ref.alpha.data[due]["P0"] = 1e6
    ref.run(today)
    assert w.latest() == ref.latest()
    assert w.history() == ref.history()
    assert _strip(w.as_of(today)) == w.latest()


# --- F: replay an old vintage -----------------------------------------------


def test_f1_replayed_stale_values_flip_back_and_are_logged(tmp_path):
    w = World(tmp_path).boot()
    target = D0 + (BOOT_LAST - 2) * ONE
    honest = w.alpha.data[target]["P0"]
    w.alpha.data[target]["P0"] = honest * 3  # genuine revision
    w.run(D0 + (BOOT_LAST + 1) * ONE)
    revised = w.latest()
    w.alpha.data[target]["P0"] = honest  # upstream replays the old vintage
    w.run(D0 + (BOOT_LAST + 2) * ONE)
    assert w.folded("alpha")[("P0", target.isoformat())] == update.fmt(honest)
    flips = [e for e in storage.revision_log("alpha", w.dirs["v2_dir"]) if e["person_id"] == "P0"]
    assert [(e["status"], e["first_seen"]) for e in flips] == [
        ("revised", (D0 + (BOOT_LAST + 1) * ONE).isoformat()),
        ("revised", (D0 + (BOOT_LAST + 2) * ONE).isoformat()),
    ]
    assert _strip(w.as_of(D0 + (BOOT_LAST + 1) * ONE)) == revised


def test_f2_backdated_run_is_refused(tmp_path):
    """FIXED: a run dated before the newest vintage would rewrite as-of history."""
    w = World(tmp_path).boot()
    published = w.as_of(D0 + 20 * ONE)
    before = update.tree_bytes([w.dirs["v2_dir"], w.dirs["derived_dir"], w.dirs["scores_dir"]])
    w.alpha.data[D0 + 18 * ONE]["P0"] = 1e6
    with pytest.raises(update.UpdateError, match="backdated"):
        w.run(D0 + 20 * ONE)
    assert update.tree_bytes([w.dirs["v2_dir"], w.dirs["derived_dir"], w.dirs["scores_dir"]]) == before
    assert w.as_of(D0 + 20 * ONE) == published
    w.run(D0 + BOOT_LAST * ONE)  # same-day re-run stays allowed (idempotent)


def test_f3_hand_copied_vintage_is_caught_by_verify(tmp_path):
    w = World(tmp_path).boot()
    v2 = w.dirs["v2_dir"]
    old = storage.list_vintages("alpha", v2)[0]
    copy = old.parent.parent / "2026-10" / "2026-10-30.2.csv.gz"
    shutil.copy(old, copy)
    assert any("not recorded in manifest" in e for e in storage.verify_vintages("alpha", v2))
