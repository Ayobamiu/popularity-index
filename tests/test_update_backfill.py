"""Offline tests for late data, backfills, gaps and as-of rebuilds (W5 backfill).

Every test runs without network access (a socket guard fails any real
connection). Fixture helpers mirror ``tests/test_update.py`` (same recorded
style files under ``tests/fixtures/update/``) so this file stays standalone.

Covered: revisions land in a NEW vintage while committed bytes stay untouched;
the revision log says what changed and when it was first seen; the index "as
known on date X" reproduces the published scores exactly; gaps are reported
per source (explicit markers and silent seed-era days alike) and clear when a
backfill arrives; backfilled scores don't depend on arrival order; v1 scoring
from a fixed set of observations is unchanged; the ``--as-of``/``--gaps``
CLI paths are read-only.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import socket
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from popindex import storage, update
from popindex.index import daily_scores
from popindex.types import Observation

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "update"
PEOPLE = ("Q1", "Q2", "Q3")
SEED_RETRIEVED = date(2026, 11, 1)


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    """Fail any real network access: these tests are offline by construction."""

    def _blocked(*args, **kwargs):
        raise AssertionError("network access attempted in offline backfill test")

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


def _seed(name: str, start: date, end: date, v2: Path,
          retrieved: date = SEED_RETRIEVED, skip: set[str] | None = None):
    """Seed v2 for `name` from fixtures over [start, end], skipping `skip` days."""
    rows = []
    day = start
    while day <= end:
        if skip and day.isoformat() in skip:
            day += timedelta(days=1)
            continue
        body = json.loads((FIXTURES / name / f"{day.isoformat()}.json").read_text())
        for pid, value in body["values"].items():
            rows.append(storage.VintageRow(pid, day.isoformat(), str(value), "", "new"))
        day += timedelta(days=1)
    return storage.write_vintage(name, retrieved, rows, v2_dir=v2)


def _tree(d: dict) -> dict[str, str]:
    return update.tree_bytes([d["v2_dir"], d["derived_dir"], d["scores_dir"]])


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _run(tmp_path, fixtures_root, today, pre_hook=None):
    """Seed demo-a (10-25..10-31), run the updater for `today`, return report+dirs."""
    d = _dirs(tmp_path)
    _seed("demo-a", date(2026, 10, 25), date(2026, 10, 31), d["v2_dir"])
    if pre_hook is not None:
        pre_hook(fixtures_root)
    sources = {"demo-a": FakeSource("demo-a", FixtureTransport(fixtures_root), lag_days=1)}
    return update.run(today, sources=sources, **d), d, sources


def test_revision_appends_new_vintage_and_leaves_old_bytes_untouched(tmp_path):
    fixture_copy = tmp_path / "fixtures"
    shutil.copytree(FIXTURES, fixture_copy)
    report, d, _ = _run(tmp_path, fixture_copy, date(2026, 11, 2))
    assert report["sources"]["demo-a"]["status"] == "updated"
    before = {p: _sha(p) for p in storage.list_vintages("demo-a", d["v2_dir"])}

    day_file = fixture_copy / "demo-a" / "2026-10-30.json"
    body = json.loads(day_file.read_text())
    body["values"]["Q1"] += 50
    day_file.write_text(json.dumps(body), encoding="utf-8")

    sources = {"demo-a": FakeSource("demo-a", FixtureTransport(fixture_copy), lag_days=1)}
    report = update.run(date(2026, 11, 3), sources=sources, **d)
    assert report["sources"]["demo-a"]["n_revised"] == 1

    after = storage.list_vintages("demo-a", d["v2_dir"])
    assert len(after) == len(before) + 1  # a new file, never an edit
    for path, digest in before.items():
        assert _sha(path) == digest
    assert storage.verify_vintages("demo-a", d["v2_dir"]) == []


def test_revision_log_shows_what_changed_and_first_seen(tmp_path):
    fixture_copy = tmp_path / "fixtures"
    shutil.copytree(FIXTURES, fixture_copy)
    assert not (fixture_copy / "demo-gap" / "2026-10-30.json").exists()
    d = _dirs(tmp_path)
    _seed("demo-gap", date(2026, 10, 25), date(2026, 10, 29), d["v2_dir"])
    sources = {"demo-gap": FakeSource("demo-gap", FixtureTransport(fixture_copy), lag_days=1)}
    update.run(date(2026, 11, 1), sources=sources, **d)
    assert storage.revision_log("demo-gap", d["v2_dir"]) == []  # gaps aren't revisions

    (fixture_copy / "demo-gap" / "2026-10-30.json").write_text(
        json.dumps({"values": {"Q1": 255, "Q2": 271, "Q3": 288}}), encoding="utf-8"
    )
    update.run(date(2026, 11, 3), sources=sources, **d)
    log = storage.revision_log("demo-gap", d["v2_dir"])
    assert len(log) == 3  # the late backfill, one entry per person
    assert all(e["status"] == "new" and e["first_seen"] == "2026-11-03" for e in log)
    assert {e["person_id"] for e in log} == set(PEOPLE)
    assert all(e["date"] == "2026-10-30" and e["vintage"].endswith(".csv.gz") for e in log)
    # Ordinary on-time rows are not revisions: only the 3 late rows are logged.
    assert len(storage.fold_vintages("demo-gap", d["v2_dir"])) > 3


def test_revision_log_records_revised_values_with_prev(tmp_path):
    fixture_copy = tmp_path / "fixtures"
    shutil.copytree(FIXTURES, fixture_copy)
    _, d, _ = _run(tmp_path, fixture_copy, date(2026, 11, 2))
    day_file = fixture_copy / "demo-a" / "2026-10-30.json"
    body = json.loads(day_file.read_text())
    old, new = body["values"]["Q1"], body["values"]["Q1"] + 50
    body["values"]["Q1"] = new
    day_file.write_text(json.dumps(body), encoding="utf-8")

    sources = {"demo-a": FakeSource("demo-a", FixtureTransport(fixture_copy), lag_days=1)}
    update.run(date(2026, 11, 3), sources=sources, **d)
    (entry,) = storage.revision_log("demo-a", d["v2_dir"])
    assert entry["person_id"] == "Q1" and entry["date"] == "2026-10-30"
    assert entry["status"] == "revised"
    assert (entry["value"], entry["prev_value"]) == (f"{float(new)}", str(old))
    assert entry["first_seen"] == "2026-11-03"
    assert "2026-11-03" in entry["vintage"]


def test_as_of_scores_reproduce_published_index_exactly(tmp_path):
    fixture_copy = tmp_path / "fixtures"
    shutil.copytree(FIXTURES, fixture_copy)
    _, d, _ = _run(tmp_path, fixture_copy, date(2026, 11, 2))
    published = json.loads((d["scores_dir"] / "latest.json").read_text())
    assert published["date"] == "2026-11-01"

    # The source corrects 2026-10-31 (the day behind latest, so day_change moves).
    day_file = fixture_copy / "demo-a" / "2026-10-31.json"
    body = json.loads(day_file.read_text())
    body["values"]["Q1"] += 5000
    day_file.write_text(json.dumps(body), encoding="utf-8")

    capped = {"demo-a": FakeSource("demo-a", FixtureTransport(fixture_copy),
                                   lag_days=1, latest=date(2026, 11, 1))}
    report = update.run(date(2026, 11, 3), sources=capped, **d)
    assert report["sources"]["demo-a"]["n_revised"] == 1
    now = json.loads((d["scores_dir"] / "latest.json").read_text())
    assert now["date"] == "2026-11-01"  # no new day: only the revision landed...
    assert now["rows"] != published["rows"]  # ...and it moved the index...

    rebuilt = update.scores_as_of(
        date(2026, 11, 2), sources=capped,
        v2_dir=d["v2_dir"], derived_dir=d["derived_dir"],
    )
    assert rebuilt["as_of"] == "2026-11-02"
    assert rebuilt["rows"] == published["rows"]  # ...but history rebuilds exactly
    assert rebuilt["date"] == published["date"]
    assert rebuilt["window"] == published["window"]


def test_as_of_before_genesis_is_empty_and_writes_nothing(tmp_path):
    _, d, sources = _run(tmp_path, FIXTURES, date(2026, 11, 2))
    before = _tree(d)
    rebuilt = update.scores_as_of(
        date(2026, 10, 1), sources=sources,
        v2_dir=d["v2_dir"], derived_dir=d["derived_dir"],
    )
    assert rebuilt["rows"] == [] and rebuilt["date"] is None and rebuilt["window"] is None
    assert _tree(d) == before  # as-of is read-only


def test_gaps_listed_per_source_and_cleared_by_backfill(tmp_path):
    fixture_copy = tmp_path / "fixtures"
    shutil.copytree(FIXTURES, fixture_copy)
    d = _dirs(tmp_path)
    _seed("demo-gap", date(2026, 10, 25), date(2026, 10, 29), d["v2_dir"])
    sources = {"demo-gap": FakeSource("demo-gap", FixtureTransport(fixture_copy), lag_days=1)}

    report = update.run(date(2026, 11, 1), sources=sources, **d)
    assert "2026-10-30" in report["sources"]["demo-gap"]["gaps"]
    assert storage.gaps("demo-gap", d["v2_dir"]) == ["2026-10-30"]

    (fixture_copy / "demo-gap" / "2026-10-30.json").write_text(
        json.dumps({"values": {"Q1": 255, "Q2": 271, "Q3": 288}}), encoding="utf-8"
    )
    report = update.run(date(2026, 11, 3), sources=sources, **d)
    assert report["sources"]["demo-gap"]["gaps"] == []
    assert storage.gaps("demo-gap", d["v2_dir"]) == []


def test_silent_seed_era_gap_is_reported(tmp_path):
    """A day with no rows at all (v1 GDELT style) is a gap, not a zero."""
    d = _dirs(tmp_path)
    _seed("demo-a", date(2026, 10, 25), date(2026, 10, 31), d["v2_dir"],
          skip={"2026-10-28"})
    assert storage.gaps("demo-a", d["v2_dir"]) == ["2026-10-28"]
    folded = storage.fold_vintages("demo-a", d["v2_dir"])
    assert "2026-10-28" not in {day for _, day in folded}
    assert storage.revision_log("demo-a", d["v2_dir"]) == []


def test_run_report_carries_gaps_and_largest_revision(tmp_path):
    fixture_copy = tmp_path / "fixtures"
    shutil.copytree(FIXTURES, fixture_copy)
    _, d, _ = _run(tmp_path, fixture_copy, date(2026, 11, 2))
    day_file = fixture_copy / "demo-a" / "2026-10-30.json"
    body = json.loads(day_file.read_text())
    old = body["values"]["Q1"]
    body["values"]["Q1"] = old + 50
    day_file.write_text(json.dumps(body), encoding="utf-8")

    sources = {"demo-a": FakeSource("demo-a", FixtureTransport(fixture_copy), lag_days=1)}
    report = update.run(date(2026, 11, 3), sources=sources, **d)
    entry = report["sources"]["demo-a"]
    assert entry["gaps"] == []
    top = entry["largest_revision"]
    assert (top["person_id"], top["date"]) == ("Q1", "2026-10-30")
    assert (top["prev_value"], top["value"]) == (str(old), f"{float(old + 50)}")
    assert top["rel_change"] == pytest.approx(50 / old)
    # The run log on disk carries the same details.
    logged = json.loads((d["v2_dir"] / "runs" / "2026-11-03.json").read_text())
    assert logged["sources"]["demo-a"]["largest_revision"] == top


def test_backfill_result_does_not_depend_on_arrival_order(tmp_path):
    """Same vintages created in a different order fold and score identically."""
    d0, d1 = "2026-10-30", "2026-10-31"
    vals = {
        day: json.loads((FIXTURES / "demo-a" / f"{day}.json").read_text())["values"]
        for day in (d0, d1)
    }

    def _new(day):
        return [storage.VintageRow(pid, day, str(v), "", "new")
                for pid, v in vals[day].items()]

    def _rev(day, delta):
        return [storage.VintageRow(pid, day, str(v + delta), str(v), "revised")
                for pid, v in vals[day].items()]

    v2a, v2b = tmp_path / "a", tmp_path / "b"
    storage.write_vintage("demo", SEED_RETRIEVED, _new(d0) + _new(d1), v2_dir=v2a)
    storage.write_vintage("demo", date(2026, 11, 3), _rev(d0, 50), v2_dir=v2a)
    # Same logical history, but the day-1 seed file is created last on disk.
    storage.write_vintage("demo", SEED_RETRIEVED, _new(d0), v2_dir=v2b)
    storage.write_vintage("demo", date(2026, 11, 3), _rev(d0, 50), v2_dir=v2b)
    storage.write_vintage("demo", SEED_RETRIEVED, _new(d1), v2_dir=v2b)
    assert storage.fold_vintages("demo", v2a) == storage.fold_vintages("demo", v2b)

    obs_a = [Observation(pid, "demo", date.fromisoformat(day), float(v))
             for (pid, day), v in sorted(storage.fold_vintages("demo", v2a).items())]
    obs_b = [Observation(pid, "demo", date.fromisoformat(day), float(v))
             for (pid, day), v in sorted(storage.fold_vintages("demo", v2b).items())]
    assert daily_scores(obs_a) == daily_scores(obs_b)


def test_v1_scoring_from_observations_is_unchanged(tmp_path):
    """The as-of path only selects observations; scoring itself is v1's."""
    _, d, _ = _run(tmp_path, FIXTURES, date(2026, 11, 2))
    start, end = date(2026, 10, 25), date(2026, 11, 1)
    via_v2 = storage.load_observations("demo-a", start, end, None,
                                       d["v2_dir"], d["derived_dir"],
                                       as_of=date(2026, 11, 2))
    direct = []
    day = start
    while day <= end:
        body = json.loads((FIXTURES / "demo-a" / f"{day.isoformat()}.json").read_text())
        for pid in sorted(body["values"]):
            direct.append(Observation(pid, "demo-a", day, float(body["values"][pid])))
        day += timedelta(days=1)
    direct.sort(key=lambda o: (o.date, o.person_id))
    assert via_v2 == direct
    assert daily_scores(via_v2) == daily_scores(direct)


def test_cli_as_of_and_gaps_are_read_only(tmp_path, monkeypatch, capsys):
    import io

    d = _dirs(tmp_path)
    v2 = d["v2_dir"]
    _seed("demo-gap", date(2026, 10, 25), date(2026, 10, 29), v2, skip={"2026-10-28"})
    for key, env in (("v2_dir", "POPINDEX_V2_DIR"), ("derived_dir", "POPINDEX_DERIVED_DIR"),
                     ("scores_dir", "POPINDEX_SCORES_DIR"), ("cache_dir", "POPINDEX_CACHE")):
        monkeypatch.setenv(env, str(d[key]))
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))  # EOF: any input() call fails
    # Harness source must be in the run's sources map: _scored_names drops store-only
    # names with no plugin and no registry row (G-9 / R2-10 C7-C9).
    fake = FakeSource("demo-gap", FixtureTransport(FIXTURES), lag_days=1)
    monkeypatch.setattr(update, "_select_cli_sources", lambda _arg: {"demo-gap": fake})
    before = _tree(d)

    assert update.cli(["--as-of", "2026-11-01"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["as_of"] == "2026-11-01" and payload["rows"]
    assert all(set(r) == {"person", "person_id", "score", "day_change", "month_change"}
               for r in payload["rows"])

    assert update.cli(["--gaps", "--date", "2026-11-01"]) == 0
    out = capsys.readouterr().out
    assert "demo-gap" in out and "2026-10-28" in out  # gaps listed per source
    assert _tree(d) == before  # both commands wrote nothing

    assert update.cli(["--as-of", "not-a-date"]) == 2
    assert update.cli(["--as-of", "2026-11-01", "--gaps"]) == 2
