"""Offline tests for the owner-approved W1 open-universe pipeline.

Covers entry rule D (mandatory SPARQL/dump snapshot), fixed reference pool
(C / A-quarterly), mechanical shortlist, miss audit, and the daily-update
hook. No network. ``entry_rule=D`` is only asserted when membership is
dominated by ``admitted_via=sparql-snapshot``.
"""

from __future__ import annotations

import csv
import json
import os
import socket
from datetime import date
from pathlib import Path

import pytest

from popindex import update
from popindex.universe import (
    UniverseError,
    entry,
    miss_audit,
    pool,
    run_w1_daily,
    shortlist,
    snapshot,
)
from popindex.universe import params

ROOT = Path(__file__).resolve().parents[1]
PEOPLE = ROOT / "data" / "reference" / "people.csv"
RULE_D_FIXTURE = ROOT / "tests" / "fixtures" / "universe" / "rule-d-snapshot.csv"


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    def guard(*a, **k):
        raise AssertionError("network access in an offline W1 test")

    monkeypatch.setattr(socket.socket, "connect", guard)


def test_params_match_research_examples():
    assert params.TOP_N_PER_SOURCE == 500
    assert params.STRATIFIED_SAMPLE_SIZE == 500
    assert params.SHORTLIST_SURFACED_DAYS == 30
    assert params.YESTERDAY_TOP_K == 100
    assert params.POOL_REFRESH == "quarterly"
    assert params.SNAPSHOT_PAGE_SIZE == 10_000
    assert params.SNAPSHOT_REFRESH_DAYS == 7


def test_quarter_helpers():
    assert pool.quarter_id(date(2026, 11, 7)) == "2026-Q4"
    assert pool.quarter_id(date(2026, 1, 1)) == "2026-Q1"
    start, end, qid = pool.prior_quarter_bounds(date(2026, 11, 7))
    assert qid == "2026-Q3"
    assert start == date(2026, 7, 1) and end == date(2026, 9, 30)
    start, end, qid = pool.prior_quarter_bounds(date(2026, 2, 1))
    assert qid == "2025-Q4"
    assert start == date(2025, 10, 1) and end == date(2025, 12, 31)


def test_entry_seeds_and_admits_without_duplicates(tmp_path):
    today = date(2026, 11, 7)
    members = entry.seed_from_people_csv(tmp_path, PEOPLE, today)
    assert len(members) == 210
    assert all(m.admitted_via == "seed-v1" for m in members.values())
    members2, n_new = entry.admit(
        tmp_path,
        [("Q1", "Ada"), ("Q26876", "Taylor Swift"), ("Q1", "Ada")],
        today=today,
        admitted_via="wiki-top",
    )
    assert n_new == 1
    assert members2["Q1"].name == "Ada" and members2["Q1"].admitted_via == "wiki-top"
    assert len(members2) == 211
    _, n2 = entry.admit(tmp_path, [("Q1", "Ada")], today=today, admitted_via="wiki-top")
    assert n2 == 0
    pop = entry.write_population(tmp_path, today=today, count=4_848_635, source="sparql-count")
    assert pop["count"] == 4_848_635
    assert entry.load_population(tmp_path)["rule"] == "wikidata-human-with-wikipedia"


def test_pool_top_n_and_stratified_sample_are_deterministic():
    obs = [
        ("wikipedia", "Qa", 10),
        ("wikipedia", "Qb", 30),
        ("wikipedia", "Qc", 20),
        ("gdelt", "Qb", 5),
        ("gdelt", "Qd", 50),
        ("gdelt", "Qa", 40),
    ]
    tops = pool.top_n_per_source(obs, n=2)
    assert tops["wikipedia"] == ["Qb", "Qc"]
    assert tops["gdelt"] == ["Qd", "Qa"]
    attrs = {
        "Qa": ("US", "music"),
        "Qb": ("US", "tech"),
        "Qc": ("GB", "music"),
        "Qd": ("NG", "politics"),
        "Qe": ("NG", "music"),
    }
    s1 = pool.stratified_sample(attrs, size=3)
    s2 = pool.stratified_sample(attrs, size=3)
    assert s1 == s2 and len(s1) == 3
    members = pool.build_pool_members(per_source_tops=tops, sample=s1)
    assert members[0] in {"Qb", "Qc", "Qd", "Qa"}
    assert len(members) == len(set(members))


def test_pool_quarterly_refresh_and_versioning(tmp_path):
    people = tmp_path / "people.csv"
    people.write_text(
        "person_id,name,enwiki_title,field,country,wikidata_url\n"
        "Q1,Ada,Ada,tech,US,https://www.wikidata.org/wiki/Q1\n"
        "Q2,Bob,Bob,music,GB,https://www.wikidata.org/wiki/Q2\n",
        encoding="utf-8",
    )
    entry.seed_from_people_csv(tmp_path, people, date(2026, 11, 7))
    assert pool.needs_refresh(tmp_path, date(2026, 11, 7))
    attrs = pool.attrs_from_people_csv(people)
    sample = pool.stratified_sample(attrs, size=2)
    start, end, bq = pool.prior_quarter_bounds(date(2026, 11, 7))
    payload = pool.write_pool(
        tmp_path,
        today=date(2026, 11, 7),
        members=sample,
        base_start=start,
        base_end=end,
        base_quarter=bq,
        per_source_tops={},
        stratified=sample,
    )
    assert payload["version"] == "2026-Q4"
    assert payload["refresh"] == "quarterly"
    assert not pool.needs_refresh(tmp_path, date(2026, 12, 1))
    assert pool.needs_refresh(tmp_path, date(2027, 1, 1))
    assert pool.load_pool_qids(tmp_path) == sample


def test_run_w1_pool_is_tops_union_sample_not_people_csv_superset(tmp_path, monkeypatch):
    """Owner-approved A: pool = tops ∪ stratified sample only (no people.csv dump)."""
    import popindex.universe as uni

    monkeypatch.setattr(uni, "TOP_N_PER_SOURCE", 2)
    monkeypatch.setattr(uni, "STRATIFIED_SAMPLE_SIZE", 2)

    people = tmp_path / "people.csv"
    people.write_text(
        "person_id,name,enwiki_title,field,country,wikidata_url\n"
        "Q1,Ada,Ada,tech,US,x\n"
        "Q2,Bob,Bob,music,GB,x\n"
        "Q3,Cid,Cid,sport,NG,x\n"
        "Q4,Dan,Dan,politics,BR,x\n"
        "Q5,Eve,Eve,literature,FR,x\n",
        encoding="utf-8",
    )
    today = date(2026, 11, 7)
    observations = [
        ("wikipedia", "Q9", 100.0),
        ("wikipedia", "Q8", 90.0),
        ("wikipedia", "Q1", 10.0),
        ("gdelt", "Q9", 50.0),
        ("gdelt", "Q7", 40.0),
        ("gdelt", "Q2", 5.0),
    ]
    v2 = tmp_path / "v2"
    report = run_w1_daily(
        today,
        v2_dir=v2,
        people_path=people,
        offline=True,
        snapshot_path=RULE_D_FIXTURE,
        surfaced_humans=[],
        gdelt_names=[],
        observations=observations,
    )
    assert report["pool_refreshed"] is True
    got = set(pool.load_pool_qids(v2))
    tops = pool.top_n_per_source(observations, n=2)
    top_ids = {q for qs in tops.values() for q in qs}
    attrs = dict(snapshot.attrs_from_rows(snapshot.parse_snapshot_file(RULE_D_FIXTURE)))
    for q, pair in pool.attrs_from_people_csv(people).items():
        attrs[q] = pair
    for q in entry.load_members(v2):
        attrs.setdefault(q, ("unknown", "unknown"))
    sample = pool.stratified_sample(attrs, size=2, seed_key=pool.quarter_id(today))
    expected = set(pool.build_pool_members(per_source_tops=tops, sample=sample))
    assert got == expected
    assert got == top_ids | set(sample)
    people_ids = {"Q1", "Q2", "Q3", "Q4", "Q5"}
    assert people_ids - got, "pool must not be a forced people.csv superset"
    assert "Q9" in got  # from tops
    assert not people_ids <= got


def test_shortlist_unions_pool_surfaced_and_top_k(tmp_path):
    shortlist.record_surfaced(tmp_path, date(2026, 11, 5), ["Qs1", "Qs2"])
    shortlist.record_surfaced(tmp_path, date(2026, 11, 7), ["Qs2", "Qs3"])
    surfaced = shortlist.load_surfaced_window(tmp_path, date(2026, 11, 7), window_days=3)
    assert surfaced == {"Qs1", "Qs2", "Qs3"}
    scores = tmp_path / "scores"
    scores.mkdir()
    (scores / "latest.json").write_text(
        json.dumps(
            {
                "date": "2026-11-06",
                "rows": [
                    {"person_id": "Qt1", "score": 0.9},
                    {"person_id": "Qt2", "score": 0.8},
                ],
            }
        ),
        encoding="utf-8",
    )
    # Without today=, falls back to latest.json order.
    assert shortlist.yesterday_top_k(scores, k=1) == ["Qt1"]
    sl = shortlist.build_shortlist(pool_qids=["Qp"], surfaced=surfaced, top_k=["Qt1"])
    assert sl[0] == "Qp" and "Qs1" in sl and "Qt1" in sl


def test_miss_audit_opens_and_resolves(tmp_path):
    members = {
        "Q100": entry.Member("Q100", "Known Star", "2026-11-01", "sparql-snapshot"),
    }
    s1 = miss_audit.update_from_gdelt_names(
        tmp_path,
        today=date(2026, 11, 1),
        names=[("mystery influencer", 20), ("known star", 50), ("noise", 2)],
        members=members,
    )
    assert s1["n_open"] == 1
    assert s1["n_resolved"] == 0
    assert (tmp_path / "universe" / "miss-audit" / "latest.md").exists()
    # Later the mystery person gets a Wikipedia article / enters the universe.
    members["Q999"] = entry.Member("Q999", "Mystery Influencer", "2026-11-10", "sparql-snapshot")
    s2 = miss_audit.update_from_gdelt_names(
        tmp_path,
        today=date(2026, 11, 10),
        names=[("mystery influencer", 8)],
        members=members,
    )
    assert s2["n_open"] == 0
    assert s2["n_resolved"] == 1
    assert s2["recent_resolved"][0]["days_to_entry"] == "9"
    assert s2["recent_resolved"][0]["qid"] == "Q999"


def test_run_w1_daily_requires_snapshot_fails_loudly(tmp_path, monkeypatch):
    """No snapshot → refuse entry_rule D; do not seed people.csv as the universe."""
    monkeypatch.delenv("POPINDEX_W1_SNAPSHOT", raising=False)
    people = tmp_path / "people.csv"
    people.write_text(
        "person_id,name,enwiki_title,field,country,wikidata_url\n"
        "Q1,Ada,Ada,tech,US,x\n",
        encoding="utf-8",
    )
    v2 = tmp_path / "v2"
    with pytest.raises(UniverseError, match="snapshot required"):
        run_w1_daily(
            date(2026, 11, 7),
            v2_dir=v2,
            people_path=people,
            offline=True,
            surfaced_humans=[("Q999001", "Top Only")],
            gdelt_names=[],
            cache_dir=tmp_path / "cache",
        )
    assert not entry.members_path(v2).exists()


def test_live_sparql_soft_fail_does_not_claim_d(tmp_path, monkeypatch):
    """A live SPARQL exception must raise, never fall through to seed+tops as D."""
    monkeypatch.delenv("POPINDEX_W1_SNAPSHOT", raising=False)
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)  # allow live path
    monkeypatch.setenv("POPINDEX_W1_SNAPSHOT_FETCH", "1")

    def boom(*a, **k):
        raise RuntimeError("qlever down")

    with pytest.raises(UniverseError, match="SPARQL snapshot fetch failed"):
        run_w1_daily(
            date(2026, 11, 7),
            v2_dir=tmp_path / "v2",
            people_path=None,
            offline=False,
            cache_dir=tmp_path / "cache",
            fetcher=boom,
            surfaced_humans=[("Q1", "Ada")],
        )
    assert not entry.members_path(tmp_path / "v2").exists()


def test_run_w1_daily_offline_grows_from_snapshot_and_is_idempotent(tmp_path):
    """entry_rule=D requires sparql-snapshot membership well beyond the seed."""
    v2 = tmp_path / "v2"
    scores = tmp_path / "scores"
    scores.mkdir()
    (scores / "latest.json").write_text(
        json.dumps({"date": "2026-11-06", "rows": [{"person_id": "Q22686", "score": 0.99}]}),
        encoding="utf-8",
    )
    people = tmp_path / "people.csv"
    # Tiny seed — overlays only; universe comes from the snapshot fixture.
    people.write_text(
        "person_id,name,enwiki_title,field,country,wikidata_url\n"
        "Q1,Ada,Ada,tech,US,x\n"
        "Q2,Bob,Bob,music,GB,x\n",
        encoding="utf-8",
    )
    today = date(2026, 11, 7)
    r1 = run_w1_daily(
        today,
        v2_dir=v2,
        scores_dir=scores,
        people_path=people,
        offline=True,
        snapshot_path=RULE_D_FIXTURE,
        surfaced_humans=[("Q999001", "New Person"), ("Q1", "Ada")],
        gdelt_names=[("mystery influencer", 20), ("ok", 1)],
        observations=[
            ("wikipedia", "Q900005", 100.0),
            ("wikipedia", "Q1", 80.0),
            ("gdelt", "Q900005", 50.0),
        ],
    )
    members = entry.load_members(v2)
    assert r1["entry_rule"] == "D"
    assert r1["comparability"] == "C"
    assert r1["pool_rule"] == "A"
    assert r1["scoring_unchanged"] is True
    assert r1["snapshot"]["admitted_via"] == "sparql-snapshot"
    assert r1["n_via_snapshot"] >= 28
    assert r1["n_snapshot_rows"] >= 30
    assert r1["n_members"] >= 30  # ≫ seed(2)
    assert r1["n_members"] > r1["n_seeded"] + r1["n_admitted"]
    assert members["Q900001"].admitted_via == "sparql-snapshot"
    assert members["Q999001"].admitted_via == "wiki-top"
    assert r1["pool_refreshed"] is True
    assert r1["pool_version"] == "2026-Q4"
    assert r1["miss_audit"]["n_open"] == 1
    assert entry.members_path(v2).exists()

    before = update.tree_bytes([v2])
    r2 = run_w1_daily(
        today,
        v2_dir=v2,
        scores_dir=scores,
        people_path=people,
        offline=True,
        snapshot_path=RULE_D_FIXTURE,
        surfaced_humans=[("Q999001", "New Person"), ("Q1", "Ada")],
        gdelt_names=[("mystery influencer", 20), ("ok", 1)],
        observations=[
            ("wikipedia", "Q900005", 100.0),
            ("wikipedia", "Q1", 80.0),
            ("gdelt", "Q900005", 50.0),
        ],
    )
    assert r2["n_snapshot_new"] == 0
    assert r2["n_admitted"] == 0
    assert r2["pool_refreshed"] is False
    assert update.tree_bytes([v2]) == before


def test_update_run_includes_w1_offline_with_snapshot(tmp_path, monkeypatch):
    """Daily update wires W1 with no human input; D needs snapshot membership ≫ seed."""
    from datetime import date as d
    from popindex.types import Observation

    monkeypatch.delenv("POPINDEX_W1_SNAPSHOT", raising=False)

    class Demo:
        name = "demo-a"
        lag_days = 0

        def fetch_latest(self, person_ids, start, end):
            return [
                Observation("Q26876", self.name, start, 10.0),
                Observation("Q36153", self.name, start, 5.0),
            ]

        def latest_available(self):
            return d(2026, 11, 7)

    dirs = {
        "v2_dir": tmp_path / "v2",
        "derived_dir": tmp_path / "derived",
        "scores_dir": tmp_path / "scores",
        "cache_dir": tmp_path / "cache",
    }
    people = tmp_path / "people.csv"
    people.write_text(
        "person_id,name,enwiki_title,field,country,wikidata_url\n"
        "Q26876,Taylor Swift,Taylor Swift,music,US,x\n"
        "Q36153,Beyoncé,Beyoncé,music,US,x\n",
        encoding="utf-8",
    )
    snap_dir = dirs["v2_dir"] / "universe" / "snapshots"
    snap_dir.mkdir(parents=True)
    (snap_dir / "latest.csv").write_text(RULE_D_FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    cache_day = dirs["cache_dir"] / "demo-a"
    cache_day.mkdir(parents=True)
    (cache_day / "2026-11-07.json").write_text(
        json.dumps(
            {
                "source": "demo-a",
                "date": "2026-11-07",
                "retrieved": "2026-11-07",
                "values": {"Q26876": "10.0", "Q36153": "5.0"},
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    report = update.run(
        d(2026, 11, 7),
        sources={"demo-a": Demo()},
        offline=True,
        people_path=people,
        **dirs,
    )
    assert "w1" in report
    assert report["w1"]["entry_rule"] == "D"
    assert report["w1"]["n_via_snapshot"] >= 28
    assert report["w1"]["n_members"] >= 30
    assert report["w1"]["n_members"] > 2  # ≫ seed
    members = entry.load_members(dirs["v2_dir"])
    assert members["Q900001"].admitted_via == "sparql-snapshot"
    assert (dirs["v2_dir"] / "universe" / "miss-audit" / "latest.md").exists()
    before = update.tree_bytes([dirs["v2_dir"], dirs["derived_dir"], dirs["scores_dir"]])
    report2 = update.run(
        d(2026, 11, 7),
        sources={"demo-a": Demo()},
        offline=True,
        people_path=people,
        **dirs,
    )
    assert report2["w1"]["pool_refreshed"] is False
    assert update.tree_bytes([dirs["v2_dir"], dirs["derived_dir"], dirs["scores_dir"]]) == before


def test_update_run_fails_without_rule_d_snapshot(tmp_path, monkeypatch):
    """Missing snapshot fails the update step; no false-D membership file."""
    from datetime import date as d
    from popindex.types import Observation

    monkeypatch.delenv("POPINDEX_W1_SNAPSHOT", raising=False)

    class Demo:
        name = "demo-a"
        lag_days = 0

        def fetch_latest(self, person_ids, start, end):
            return [Observation("Q1", self.name, start, 1.0)]

        def latest_available(self):
            return d(2026, 11, 7)

    dirs = {
        "v2_dir": tmp_path / "v2",
        "derived_dir": tmp_path / "derived",
        "scores_dir": tmp_path / "scores",
        "cache_dir": tmp_path / "cache",
    }
    people = tmp_path / "people.csv"
    people.write_text(
        "person_id,name,enwiki_title,field,country,wikidata_url\n"
        "Q1,Ada,Ada,tech,US,x\n",
        encoding="utf-8",
    )
    cache_day = dirs["cache_dir"] / "demo-a"
    cache_day.mkdir(parents=True)
    (cache_day / "2026-11-07.json").write_text(
        json.dumps(
            {
                "source": "demo-a",
                "date": "2026-11-07",
                "retrieved": "2026-11-07",
                "values": {"Q1": "1.0"},
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(update.UpdateError, match="snapshot required"):
        update.run(
            d(2026, 11, 7),
            sources={"demo-a": Demo()},
            offline=True,
            people_path=people,
            **dirs,
        )
    assert not entry.members_path(dirs["v2_dir"]).exists()


def test_update_run_loads_prior_quarter_obs_into_pool_tops(tmp_path, monkeypatch):
    """Production update must pass stored prior-quarter observations so rule A tops run."""
    from datetime import date as d
    from popindex import storage
    from popindex.types import Observation
    import popindex.universe as uni

    monkeypatch.setattr(uni, "TOP_N_PER_SOURCE", 1)
    monkeypatch.setattr(uni, "STRATIFIED_SAMPLE_SIZE", 1)
    monkeypatch.delenv("POPINDEX_W1_SNAPSHOT", raising=False)

    class Demo:
        name = "demo-a"
        lag_days = 0

        def fetch_latest(self, person_ids, start, end):
            return [Observation("Q1", self.name, start, 1.0)]

        def latest_available(self):
            return d(2026, 11, 7)

    dirs = {
        "v2_dir": tmp_path / "v2",
        "derived_dir": tmp_path / "derived",
        "scores_dir": tmp_path / "scores",
        "cache_dir": tmp_path / "cache",
    }
    people = tmp_path / "people.csv"
    people.write_text(
        "person_id,name,enwiki_title,field,country,wikidata_url\n"
        "Q1,Ada,Ada,tech,US,x\n"
        "Q2,Bob,Bob,music,GB,x\n"
        "Q3,Cid,Cid,sport,NG,x\n",
        encoding="utf-8",
    )
    snap_dir = dirs["v2_dir"] / "universe" / "snapshots"
    snap_dir.mkdir(parents=True)
    (snap_dir / "latest.csv").write_text(RULE_D_FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    storage.write_vintage(
        "demo-a",
        d(2026, 9, 15),
        [
            storage.VintageRow("Q9", "2026-08-01", "100", "", "new"),
            storage.VintageRow("Q2", "2026-08-01", "10", "", "new"),
        ],
        v2_dir=dirs["v2_dir"],
    )
    storage.rebuild_derived("demo-a", dirs["v2_dir"], dirs["derived_dir"])
    cache_day = dirs["cache_dir"] / "demo-a"
    cache_day.mkdir(parents=True)
    (cache_day / "2026-11-07.json").write_text(
        json.dumps(
            {
                "source": "demo-a",
                "date": "2026-11-07",
                "retrieved": "2026-11-07",
                "values": {"Q1": "1.0"},
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    report = update.run(
        d(2026, 11, 7),
        sources={"demo-a": Demo()},
        offline=True,
        people_path=people,
        **dirs,
    )
    assert report["w1"]["entry_rule"] == "D"
    assert report["w1"]["n_via_snapshot"] >= 28
    assert report["w1"]["pool_refreshed"] is True
    got = set(pool.load_pool_qids(dirs["v2_dir"]))
    assert "Q9" in got  # top-1 from prior-quarter stored obs
    assert not {"Q1", "Q2", "Q3"} <= got
    cur = pool.load_current(dirs["v2_dir"])
    assert cur is not None
    assert cur["n_from_tops"] >= 1


def test_universe_package_avoids_research_lister_import():
    """Production W1 path must not import the research-only candidate lister."""
    import ast

    uni = ROOT / "popindex" / "universe"
    for p in uni.rglob("*.py"):
        tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert "discovery" not in alias.name, p
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                assert "discovery" not in mod, p
    update_src = (ROOT / "popindex" / "update.py").read_text(encoding="utf-8")
    assert "discovery" not in update_src


def test_rule_d_fixture_parses_and_ingests_as_sparql_snapshot(tmp_path):
    """Owner D: SPARQL/dump rows land in members with admitted_via=sparql-snapshot."""
    assert RULE_D_FIXTURE.exists()
    rows = snapshot.parse_snapshot_file(RULE_D_FIXTURE)
    assert len(rows) >= 30
    assert any(r.qid == "Q900001" for r in rows)
    today = date(2026, 11, 7)
    members, n_new = snapshot.ingest_snapshot(tmp_path, rows, today=today)
    assert n_new == len(rows)
    assert all(m.admitted_via == "sparql-snapshot" for m in members.values())
    assert members["Q900001"].name.startswith("Snapshot Only")
    _, n2 = snapshot.ingest_snapshot(tmp_path, rows, today=today)
    assert n2 == 0


def test_fetch_sparql_snapshot_paginates_with_injected_fetcher():
    """Live path pages keyset SPARQL; offline tests inject the JSON bindings."""
    pages = {
        None: [
            {"p": {"value": "http://www.wikidata.org/entity/Q10"}, "label": {"value": "Ten"}},
            {"p": {"value": "http://www.wikidata.org/entity/Q20"}, "label": {"value": "Twenty"}},
        ],
        "Q20": [
            {"p": {"value": "http://www.wikidata.org/entity/Q30"}, "label": {"value": "Thirty"}},
        ],
        "Q30": [],
    }

    def fake(url, data=None, accept="application/json"):
        from urllib.parse import parse_qs, unquote_plus

        q = parse_qs(data.decode())["query"][0] if data else ""
        q = unquote_plus(q)
        assert "wdt:P31 wd:Q5" in q
        assert 'wikibase:wikiGroup "wikipedia"' in q
        after = None
        if 'STRAFTER(STR(?p), "/entity/") > "' in q:
            after = q.split('STRAFTER(STR(?p), "/entity/") > "')[1].split('"')[0]
        bindings = pages.get(after, [])
        return json.dumps({"results": {"bindings": bindings}}).encode()

    got = snapshot.fetch_sparql_snapshot(fake, page_size=2)
    assert [r.qid for r in got] == ["Q10", "Q20", "Q30"]
    assert got[0].name == "Ten"


def test_live_success_caches_full_materialization(tmp_path, monkeypatch):
    """On live SPARQL success, always write cache + v2 snapshots/latest.csv.gz."""
    monkeypatch.delenv("POPINDEX_W1_SNAPSHOT", raising=False)
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setenv("POPINDEX_W1_SNAPSHOT_FETCH", "1")

    rows_payload = [
        {"p": {"value": "http://www.wikidata.org/entity/Q900001"}, "label": {"value": "Alpha"}},
        {"p": {"value": "http://www.wikidata.org/entity/Q900002"}, "label": {"value": "Beta"}},
        {"p": {"value": "http://www.wikidata.org/entity/Q900003"}, "label": {"value": "Gamma"}},
    ]

    def fake(url, data=None, accept="application/json"):
        return json.dumps({"results": {"bindings": rows_payload}}).encode()

    v2 = tmp_path / "v2"
    cache = tmp_path / "cache"
    report = run_w1_daily(
        date(2026, 11, 7),
        v2_dir=v2,
        cache_dir=cache,
        people_path=None,
        offline=False,
        fetcher=fake,
        surfaced_humans=[],
        gdelt_names=[],
        population=3,  # skip live surface; only test snapshot materialization
    )
    assert report["entry_rule"] == "D"
    assert report["n_via_snapshot"] == 3
    assert snapshot.latest_cache_path(cache).exists()
    assert (v2 / "universe" / "snapshots" / "latest.csv.gz").exists()
    cached = snapshot.parse_snapshot_file(snapshot.latest_cache_path(cache))
    assert {r.qid for r in cached} == {"Q900001", "Q900002", "Q900003"}

    # Later offline run needs no human dump: cache/v2 materialization suffices.
    monkeypatch.setenv("PYTEST_CURRENT_TEST", "1")  # block live
    v2b = tmp_path / "v2b"
    report2 = run_w1_daily(
        date(2026, 11, 8),
        v2_dir=v2b,
        cache_dir=cache,
        people_path=None,
        offline=True,
        surfaced_humans=[],
        gdelt_names=[],
    )
    assert report2["entry_rule"] == "D"
    assert report2["n_via_snapshot"] == 3


def test_run_w1_daily_membership_is_rule_d_snapshot_not_seed_plus_tops(tmp_path, monkeypatch):
    """Daily path must load rule-D QIDs into members; sample draws from that set."""
    import popindex.universe as uni

    monkeypatch.setattr(uni, "TOP_N_PER_SOURCE", 1)
    monkeypatch.setattr(uni, "STRATIFIED_SAMPLE_SIZE", 8)

    people = tmp_path / "people.csv"
    people.write_text(
        "person_id,name,enwiki_title,field,country,wikidata_url\n"
        "Q1,Ada,Ada,tech,US,x\n"
        "Q2,Bob,Bob,music,GB,x\n",
        encoding="utf-8",
    )
    v2 = tmp_path / "v2"
    today = date(2026, 11, 7)
    report = run_w1_daily(
        today,
        v2_dir=v2,
        people_path=people,
        offline=True,
        snapshot_path=RULE_D_FIXTURE,
        surfaced_humans=[("Q900001", "Snapshot Only Alpha"), ("Q999999", "Top Only Person")],
        gdelt_names=[("no wiki celeb", 12)],
        observations=[("wikipedia", "Q900005", 50.0), ("wikipedia", "Q1", 5.0)],
    )
    members = entry.load_members(v2)
    assert report["entry_rule"] == "D"
    assert report["snapshot"] is not None
    assert report["snapshot"]["admitted_via"] == "sparql-snapshot"
    assert report["n_via_snapshot"] >= 28
    assert "Q900001" in members
    assert members["Q900001"].admitted_via == "sparql-snapshot"
    assert "Q999999" in members
    assert members["Q999999"].admitted_via == "wiki-top"
    assert len(members) >= 30  # open universe ≫ seed(2)
    via_snapshot = sum(1 for m in members.values() if m.admitted_via == "sparql-snapshot")
    via_seed = sum(1 for m in members.values() if m.admitted_via == "seed-v1")
    assert via_snapshot > via_seed
    assert report["population"]["source"] == "sparql-snapshot"
    assert report["population"]["count"] >= 30

    pool_qids = set(pool.load_pool_qids(v2))
    snapshot_only = {q for q in members if q.startswith("Q900")}
    assert pool_qids & snapshot_only, "stratified sample must draw from rule-D membership"
    assert not {"Q1", "Q2"} == pool_qids
    assert report["miss_audit"]["n_open"] == 1
    assert report["scoring_unchanged"] is True
