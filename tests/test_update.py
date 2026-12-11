"""Offline tests for the daily update (`python -m popindex update`).

Every test runs without network access (a socket guard fails any real
connection): fake sources fetch through a `FixtureTransport` that serves
recorded-style files from `tests/fixtures/update/<source>/<day>.json`, where
a missing file is a recorded 404. All v2 state, caches and scores live in
`tmp_path`.

Covered: a normal day (new rows only, look-back causes no spurious
revisions), idempotency (a repeat run is a byte-identical no-op), resume
after a simulated crash mid-run (final bytes equal an uninterrupted run, for
crashes at several positions), per-source publication lag, gap days (explicit
`missing` rows, never 0, backfilled later), late revisions (`prev_value` +
`--as-of` semantics), fresh sources, offline mode, and the real CLI end to
end with stdin closed (no human input possible).
"""

from __future__ import annotations

import io
import json
import re
import shutil
import socket
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from popindex import storage, update
from popindex.types import Observation

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "update"
PEOPLE = ("Q1", "Q2", "Q3")
SEED_RETRIEVED = date(2026, 11, 1)


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    """Fail any real network access: these tests are offline by construction."""

    def _blocked(*args, **kwargs):
        raise AssertionError("network access attempted in offline update test")

    monkeypatch.setattr(socket, "socket", _blocked)


class FixtureTransport:
    """Fake network: `GET https://data.test/<source>/<day>.json` from files."""

    def __init__(self, root: Path | str = FIXTURES):
        self.root = Path(root)
        self.calls: list[str] = []

    def get(self, url: str) -> tuple[int, dict | None]:
        self.calls.append(url)
        m = re.fullmatch(r"https://data\.test/([^/]+)/(\d{4}-\d{2}-\d{2})\.json", url)
        assert m, f"unexpected url {url}"
        path = self.root / m.group(1) / f"{m.group(2)}.json"
        if not path.exists():
            return 404, None
        return 200, json.loads(path.read_text(encoding="utf-8"))


class FakeSource:
    """A source plugin backed by the fake network, with lag and a coverage cap."""

    def __init__(self, name, transport, lag_days=1, latest=None):
        self.name = name
        self.transport = transport
        self.lag_days = lag_days
        self._latest = latest

    def fetch(self, person_ids, start, end):
        return self.fetch_latest(person_ids, start, end)

    def fetch_latest(self, person_ids, start, end):
        wanted = None if person_ids is None else set(person_ids)
        out: list[Observation] = []
        day = start
        while day <= end:
            status, body = self.transport.get(
                f"https://data.test/{self.name}/{day.isoformat()}.json"
            )
            if status == 200:
                for pid, value in body["values"].items():
                    if wanted is None or pid in wanted:
                        out.append(Observation(pid, self.name, day, float(value)))
            day += timedelta(days=1)
        return out

    def latest_available(self):
        return self._latest


def _dirs(tmp_path: Path) -> dict:
    return {
        "v2_dir": tmp_path / "v2",
        "derived_dir": tmp_path / "derived",
        "scores_dir": tmp_path / "scores",
        "cache_dir": tmp_path / "cache",
    }


def _seed(name: str, start: date, end: date, v2: Path, retrieved: date = SEED_RETRIEVED):
    """Seed v2 for `name` from fixtures over [start, end] (int strings on purpose:
    the updater must compare numerically, not textually)."""
    rows = []
    day = start
    while day <= end:
        body = json.loads((FIXTURES / name / f"{day.isoformat()}.json").read_text())
        for pid, value in body["values"].items():
            rows.append(storage.VintageRow(pid, day.isoformat(), str(value), "", "new"))
        day += timedelta(days=1)
    return storage.write_vintage(name, retrieved, rows, v2_dir=v2)


def _max_stored_day(name: str, v2: Path) -> str:
    return max(day for _, day in storage.fold_vintages(name, v2))


def _tree(d: dict) -> dict[str, str]:
    return update.tree_bytes([d["v2_dir"], d["derived_dir"], d["scores_dir"]])


def test_normal_day_appends_only_new_rows_and_scores(tmp_path):
    v2 = tmp_path / "v2"
    _seed("demo-a", date(2026, 10, 25), date(2026, 10, 31), v2)
    transport = FixtureTransport()
    sources = {"demo-a": FakeSource("demo-a", transport, lag_days=1, latest=date(2026, 11, 6))}

    report = update.run(date(2026, 11, 2), sources=sources, **_dirs(tmp_path))
    entry = report["sources"]["demo-a"]
    assert entry["status"] == "updated"
    assert (entry["n_new"], entry["n_revised"], entry["n_missing"]) == (3, 0, 0)

    vintage = v2 / entry["vintage"]
    rows = storage.read_csv_gz(vintage)
    assert {r["date"] for r in rows} == {"2026-11-01"}  # due day only; the
    assert all(r["status"] == "new" for r in rows)  # 7-day look-back found no changes
    assert {r["person_id"] for r in rows} == set(PEOPLE)

    manifest = storage.load_manifest("demo-a", v2)
    assert len(manifest["vintages"]) == 2
    assert storage.verify_vintages("demo-a", v2) == []

    folded = storage.fold_vintages("demo-a", v2)
    assert len(folded) == 8 * 3  # 2026-10-25..2026-11-01

    latest = json.loads((tmp_path / "scores" / "latest.json").read_text())
    assert latest["date"] == "2026-11-01"
    assert latest["window"] == ["2026-10-25", "2026-11-01"]
    assert len(latest["rows"]) == 3
    scores = [r["score"] for r in latest["rows"]]
    assert scores == sorted(scores, reverse=True)
    for row in latest["rows"]:
        assert set(row) == {"person", "person_id", "score", "day_change", "month_change"}
    history = storage.read_csv_gz(tmp_path / "scores" / "history.csv.gz")
    assert {(r["person_id"], r["date"]) for r in history} == {
        (pid, day) for pid in PEOPLE for day in sorted({d for _, d in folded})
    }


def test_repeat_run_is_a_byte_identical_noop(tmp_path):
    v2 = tmp_path / "v2"
    _seed("demo-a", date(2026, 10, 25), date(2026, 10, 31), v2)
    d = _dirs(tmp_path)
    sources = {"demo-a": FakeSource("demo-a", FixtureTransport(), lag_days=1)}

    first = update.run(date(2026, 11, 2), sources=sources, **d)
    assert first["sources"]["demo-a"]["status"] == "updated"
    before = _tree(d)

    second = update.run(date(2026, 11, 2), sources=sources, **d)
    assert second["sources"]["demo-a"]["status"] == "noop"
    assert _tree(d) == before  # every committed byte identical (runs/ excluded)

    # Idempotency must not depend on the cache: wipe it and re-run.
    shutil.rmtree(d["cache_dir"])
    third = update.run(date(2026, 11, 2), sources=sources, **d)
    assert third["sources"]["demo-a"]["status"] == "noop"
    assert _tree(d) == before


@pytest.mark.parametrize("crash_after", [1, 5, 11])
def test_killed_run_resumes_to_identical_bytes(tmp_path, crash_after):
    """Crash at several positions; the resumed run equals an uninterrupted one."""
    refs, resumeds = _dirs(tmp_path / "ref"), _dirs(tmp_path / "work")
    for v2 in (refs["v2_dir"], resumeds["v2_dir"]):
        _seed("demo-a", date(2026, 10, 25), date(2026, 10, 29), v2)
        _seed("demo-b", date(2026, 10, 25), date(2026, 10, 29), v2)

    ref_transport = FixtureTransport()
    ref_sources = {
        "demo-a": FakeSource("demo-a", ref_transport, lag_days=1),
        "demo-b": FakeSource("demo-b", ref_transport, lag_days=3),
    }
    update.run(date(2026, 11, 1), sources=ref_sources, **refs)

    transport = FixtureTransport()
    sources = {
        "demo-a": FakeSource("demo-a", transport, lag_days=1),
        "demo-b": FakeSource("demo-b", transport, lag_days=3),
    }
    with pytest.raises(update.SimulatedCrash):
        update.run(date(2026, 11, 1), sources=sources, crash_after=crash_after, **resumeds)

    # Progress was recorded, and only fully-fetched sources committed: demo-a
    # needs 7 units (10-25..10-31), so a crash before unit 8 leaves no vintage.
    progress = resumeds["v2_dir"] / "runs" / "2026-11-01.progress.json"
    assert progress.exists()
    n_vintages = len(storage.list_vintages("demo-a", resumeds["v2_dir"]))
    assert n_vintages == (2 if crash_after >= 7 else 1)  # seed + maybe the run's

    update.run(date(2026, 11, 1), sources=sources, **resumeds)  # resume
    assert not progress.exists()  # progress cleaned up on success
    assert _tree(resumeds) == _tree(refs)
    # Resumed units were served from cache, not re-fetched over the network.
    assert sorted(transport.calls) == sorted(ref_transport.calls)


def test_per_source_lag_and_coverage_cap(tmp_path):
    v2 = tmp_path / "v2"
    _seed("demo-a", date(2026, 10, 25), date(2026, 10, 31), v2)
    _seed("demo-b", date(2026, 10, 25), date(2026, 10, 31), v2)
    d = _dirs(tmp_path)
    sources = {
        "demo-a": FakeSource("demo-a", FixtureTransport(), lag_days=1, latest=None),
        "demo-b": FakeSource("demo-b", FixtureTransport(), lag_days=3, latest=date(2026, 11, 2)),
    }
    for today in (date(2026, 11, 5), date(2026, 11, 6), date(2026, 11, 7)):
        update.run(today, sources=sources, **d)
        assert _max_stored_day("demo-a", v2) == (today - timedelta(days=1)).isoformat()
        # demo-b is capped by latest_available, not by its lag.
        assert _max_stored_day("demo-b", v2) == "2026-11-02"
    # demo-b's last run had nothing to do (no targets beyond its cap's window).
    report = update.run(date(2026, 11, 7), sources=sources, **d)
    assert report["sources"]["demo-b"]["status"] == "noop"


def test_one_source_fetch_failure_does_not_sink_the_run(tmp_path):
    """A network error in one source keeps its fetched days, stores nothing for
    the failed day (no missing marker: retried next run), and lets the others
    update and the scores recompute."""
    v2 = tmp_path / "v2"
    _seed("demo-a", date(2026, 10, 25), date(2026, 10, 31), v2)
    _seed("demo-b", date(2026, 10, 25), date(2026, 10, 31), v2)
    d = _dirs(tmp_path)

    class _FailsOn(FixtureTransport):
        def __init__(self, bad_day):
            super().__init__()
            self.bad_day = bad_day

        def get(self, url):
            if url.endswith(f"/{self.bad_day}.json"):
                raise TimeoutError("The read operation timed out")
            return super().get(url)

    sources = {
        "demo-a": FakeSource("demo-a", FixtureTransport(), lag_days=1),
        "demo-b": FakeSource("demo-b", _FailsOn("2026-11-02"), lag_days=1),
    }
    report = update.run(date(2026, 11, 3), sources=sources, **d)
    assert report["sources"]["demo-a"]["status"] == "updated"
    assert _max_stored_day("demo-a", v2) == "2026-11-02"
    b = report["sources"]["demo-b"]
    assert b["status"] == "fetch-failed"
    assert b["error"].startswith("2026-11-02: TimeoutError")
    assert _max_stored_day("demo-b", v2) == "2026-11-01"  # day before the failure kept
    rows = storage.fold_vintages("demo-b", v2, policy="latest")
    assert not any(day == "2026-11-02" for _, day in rows)  # not marked missing
    latest = json.loads((tmp_path / "scores" / "latest.json").read_text())
    assert latest["date"] == "2026-11-01"  # headline waits for demo-b (W5 Q4 (a))

    # Next run the network is back: the failed day is fetched and the headline moves.
    sources["demo-b"] = FakeSource("demo-b", FixtureTransport(), lag_days=1)
    report = update.run(date(2026, 11, 3), sources=sources, **d)
    assert report["sources"]["demo-b"]["status"] == "updated"
    assert _max_stored_day("demo-b", v2) == "2026-11-02"
    latest = json.loads((tmp_path / "scores" / "latest.json").read_text())
    assert latest["date"] == "2026-11-02"


def test_gap_day_is_missing_not_zero_then_backfills(tmp_path):
    fixture_copy = tmp_path / "fixtures"
    shutil.copytree(FIXTURES, fixture_copy)
    assert not (fixture_copy / "demo-gap" / "2026-10-30.json").exists()  # recorded 404
    v2 = tmp_path / "v2"
    _seed("demo-gap", date(2026, 10, 25), date(2026, 10, 29), v2)
    d = _dirs(tmp_path)
    sources = {"demo-gap": FakeSource("demo-gap", FixtureTransport(fixture_copy), lag_days=1)}

    update.run(date(2026, 11, 1), sources=sources, **d)
    vintage = storage.list_vintages("demo-gap", v2)[-1]
    rows = storage.read_csv_gz(vintage)
    gap = [r for r in rows if r["date"] == "2026-10-30"]
    assert len(gap) == 3
    assert all(r["status"] == "missing" and r["value"] == "" for r in gap)
    assert all(float(r["value"]) != 0 for r in rows if r["value"] != "")
    assert "2026-10-30" not in {day for _, day in storage.fold_vintages("demo-gap", v2)}

    # The next day still sees the gap but does not re-record it.
    report = update.run(date(2026, 11, 2), sources=sources, **d)
    assert report["sources"]["demo-gap"]["n_missing"] == 0
    assert [
        r
        for p in storage.list_vintages("demo-gap", v2)
        for r in storage.read_csv_gz(p)
        if r["date"] == "2026-10-30"
    ] == gap

    # The gap day arrives late and backfills as ordinary new values.
    (fixture_copy / "demo-gap" / "2026-10-30.json").write_text(
        json.dumps({"values": {"Q1": 255, "Q2": 271, "Q3": 288}}), encoding="utf-8"
    )
    report = update.run(date(2026, 11, 3), sources=sources, **d)
    assert report["sources"]["demo-gap"]["n_missing"] == 0
    folded = storage.fold_vintages("demo-gap", v2)
    assert folded[("Q1", "2026-10-30")] == "255.0"
    assert folded[("Q3", "2026-10-30")] == "288.0"


def test_late_revision_records_prev_value_and_as_of_rebuilds(tmp_path):
    fixture_copy = tmp_path / "fixtures"
    shutil.copytree(FIXTURES, fixture_copy)
    v2 = tmp_path / "v2"
    _seed("demo-a", date(2026, 10, 25), date(2026, 10, 31), v2)
    d = _dirs(tmp_path)
    sources = {"demo-a": FakeSource("demo-a", FixtureTransport(fixture_copy), lag_days=1)}
    update.run(date(2026, 11, 2), sources=sources, **d)

    # The source corrects 2026-10-30 for Q1 after the fact.
    day_file = fixture_copy / "demo-a" / "2026-10-30.json"
    body = json.loads(day_file.read_text())
    old, new = body["values"]["Q1"], body["values"]["Q1"] + 50
    body["values"]["Q1"] = new
    day_file.write_text(json.dumps(body), encoding="utf-8")

    report = update.run(date(2026, 11, 3), sources=sources, **d)
    assert report["sources"]["demo-a"]["n_revised"] == 1
    vintage = v2 / report["sources"]["demo-a"]["vintage"]
    (rev,) = [r for r in storage.read_csv_gz(vintage) if r["status"] == "revised"]
    assert (rev["person_id"], rev["date"]) == ("Q1", "2026-10-30")
    assert (rev["value"], rev["prev_value"]) == (f"{float(new)}", str(old))  # prev verbatim
    # The past index rebuilds exactly as published.
    assert storage.fold_vintages("demo-a", v2, as_of=date(2026, 11, 2))[("Q1", "2026-10-30")] == str(old)
    assert storage.fold_vintages("demo-a", v2)[("Q1", "2026-10-30")] == f"{float(new)}"


def test_fresh_source_starts_from_the_lookback_window(tmp_path):
    d = _dirs(tmp_path)
    sources = {"demo-a": FakeSource("demo-a", FixtureTransport(), lag_days=1)}
    report = update.run(date(2026, 11, 2), sources=sources, **d)
    entry = report["sources"]["demo-a"]
    assert entry["status"] == "updated"
    assert (entry["n_new"], entry["n_revised"], entry["n_missing"]) == (7 * 3, 0, 0)
    folded = storage.fold_vintages("demo-a", d["v2_dir"])
    assert min(day for _, day in folded) == "2026-10-26"
    assert max(day for _, day in folded) == "2026-11-01"  # D - lag


def test_offline_mode_never_fetches(tmp_path):
    v2 = tmp_path / "v2"
    _seed("demo-a", date(2026, 10, 25), date(2026, 10, 31), v2)
    d = _dirs(tmp_path)
    online = {"demo-a": FakeSource("demo-a", FixtureTransport(), lag_days=1)}
    update.run(date(2026, 11, 2), sources=online, **d)

    class _ExplodingTransport(FixtureTransport):
        def get(self, url):
            raise AssertionError(f"offline run fetched {url}")

    offline = {"demo-a": FakeSource("demo-a", _ExplodingTransport(), lag_days=1)}
    # Same date: everything is served from cache, a byte-identical no-op.
    before = _tree(d)
    report = update.run(date(2026, 11, 2), sources=offline, offline=True, **d)
    assert report["sources"]["demo-a"]["status"] == "noop"
    assert _tree(d) == before
    # A later date needs uncached days: the source is skipped, scores still written.
    report = update.run(date(2026, 11, 3), sources=offline, offline=True, **d)
    assert report["sources"]["demo-a"]["status"] == "skipped-offline"
    latest = json.loads((d["scores_dir"] / "latest.json").read_text())
    assert latest["date"] == "2026-11-01"


def test_headline_waits_for_every_source_then_advances(tmp_path):
    """W5 Q4 (a) / G-6: headline stays on the earlier day while one source lags."""
    v2 = tmp_path / "v2"
    _seed("demo-a", date(2026, 10, 25), date(2026, 10, 31), v2)
    _seed("demo-b", date(2026, 10, 25), date(2026, 10, 31), v2)
    d = _dirs(tmp_path)
    # demo-b is capped one day behind demo-a's due day on 2026-11-03.
    sources = {
        "demo-a": FakeSource("demo-a", FixtureTransport(), lag_days=1, latest=None),
        "demo-b": FakeSource(
            "demo-b", FixtureTransport(), lag_days=1, latest=date(2026, 11, 1)
        ),
    }
    update.run(date(2026, 11, 3), sources=sources, **d)
    assert _max_stored_day("demo-a", v2) == "2026-11-02"
    assert _max_stored_day("demo-b", v2) == "2026-11-01"
    latest = json.loads((d["scores_dir"] / "latest.json").read_text())
    assert latest["date"] == "2026-11-01"  # waits for demo-b; does not publish 11-02
    history_days = {r["date"] for r in storage.read_csv_gz(d["scores_dir"] / "history.csv.gz")}
    assert "2026-11-02" in history_days  # history still has the incomplete day

    # Catch-up: lift demo-b's cap so it can deliver 2026-11-02.
    sources["demo-b"] = FakeSource("demo-b", FixtureTransport(), lag_days=1, latest=None)
    update.run(date(2026, 11, 3), sources=sources, **d)
    assert _max_stored_day("demo-b", v2) == "2026-11-02"
    latest = json.loads((d["scores_dir"] / "latest.json").read_text())
    assert latest["date"] == "2026-11-02"


def test_cli_update_end_to_end_with_no_human_input(tmp_path, monkeypatch, capsys):
    """The real CLI on the real registry: exit 0, scores written, repeat identical."""
    from popindex.__main__ import main

    monkeypatch.setenv("POPINDEX_V2_DIR", str(tmp_path / "v2"))
    monkeypatch.setenv("POPINDEX_DERIVED_DIR", str(tmp_path / "derived"))
    monkeypatch.setenv("POPINDEX_SCORES_DIR", str(tmp_path / "scores"))
    monkeypatch.setenv("POPINDEX_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))  # EOF: any input() call fails

    assert main(["update", "--date", "2026-11-07", "--offline"]) == 0
    latest = json.loads((tmp_path / "scores" / "latest.json").read_text())
    # W5 Q4 (a): headline is the latest day every scored source that covers it
    # has delivered. V1 snapshots end 2026-10-31; mastodon/ccnews start later
    # so they do not block 2026-10-31, and days after it wait for the v1 sources.
    assert latest["date"] == "2026-10-31"
    assert len(latest["rows"]) == 210
    scores = [r["score"] for r in latest["rows"]]
    assert scores == sorted(scores, reverse=True)
    assert (tmp_path / "scores" / "history.csv.gz").exists()
    assert (tmp_path / "v2" / "runs" / "2026-11-07.json").exists()
    before = update.tree_bytes([tmp_path / "v2", tmp_path / "derived", tmp_path / "scores"])

    assert main(["update", "--date", "2026-11-07", "--offline"]) == 0
    assert update.tree_bytes([tmp_path / "v2", tmp_path / "derived", tmp_path / "scores"]) == before

    capsys.readouterr()
    assert main(["update", "--sources", "no-such-source"]) == 2
    assert "unknown source" in capsys.readouterr().out
    assert main(["update", "--date", "not-a-date"]) == 2


def test_empty_same_day_fetch_is_retried_not_reused(tmp_path):
    """A run just after UTC midnight finds nothing for yesterday (not published yet).

    A later run the same UTC day must fetch again instead of reusing that empty
    answer (2026-12-06: a 02:31 UTC rerun hid Dec 5 from the 12:30 UTC run).
    A non-empty same-day answer is still reused without a request.
    """
    day, today = date(2026, 12, 5), date(2026, 12, 6)
    net = tmp_path / "net"
    transport = FixtureTransport(net)
    src = FakeSource("wikipedia", transport)
    cache = tmp_path / "cache"

    values, _ = update._fetch_day(src, day, cache, today, offline=False)
    assert values == {}  # not published yet

    (net / "wikipedia").mkdir(parents=True)
    (net / "wikipedia" / "2026-12-05.json").write_text(json.dumps({"values": {"Q1": 7}}))
    values, _ = update._fetch_day(src, day, cache, today, offline=False)
    assert values == {"Q1": 7.0}
    assert len(transport.calls) == 2

    values, _ = update._fetch_day(src, day, cache, today, offline=False)
    assert values == {"Q1": 7.0}
    assert len(transport.calls) == 2  # served from the same-day cache
