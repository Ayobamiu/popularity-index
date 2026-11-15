"""R2-7 follow-up: discovery spam against the built ``popindex/universe/`` (rule D + pool A).

Earlier R2-7 attacked only the research ``popindex.discovery`` prototype. This file
attacks the built W1 path: ``run_w1_daily`` / ``entry.admit`` / reference-pool
refresh. Offline fixtures only (rule-D snapshot fixture + injected wiki-top /
GDELT / observations). No scoring code is changed.
"""

from __future__ import annotations

import json
import socket
from datetime import date, timedelta
from pathlib import Path

import pytest

from popindex.index import daily_scores
from popindex.types import Observation
from popindex.universe import entry, pool, run_w1_daily
from popindex.universe.pool import use_reference_pool_dir
from popindex.universe.snapshot import SnapshotRow

ROOT = Path(__file__).resolve().parents[2]
RULE_D = ROOT / "tests" / "fixtures" / "universe" / "rule-d-snapshot.csv"
TODAY = date(2026, 11, 7)
SPAM = [(f"Q8{i:08d}", f"Spam Person {i}") for i in range(200)]


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    def guard(*a, **k):
        raise AssertionError("network access in an offline red-team test")

    monkeypatch.setattr(socket.socket, "connect", guard)


def _world(tmp: Path):
    v2 = tmp / "v2"
    scores = tmp / "scores"
    scores.mkdir(parents=True)
    (scores / "latest.json").write_text(
        json.dumps({"date": "2026-11-06", "rows": [{"person_id": "Q1", "score": 0.9}]}),
        encoding="utf-8",
    )
    people = tmp / "people.csv"
    people.write_text(
        "person_id,name,enwiki_title,field,country,wikidata_url\n"
        "Q1,Ada,Ada,tech,US,x\n",
        encoding="utf-8",
    )
    return v2, scores, people


def test_wiki_top_spam_flood_is_admitted_to_the_built_universe(tmp_path):
    """200 synthetic wiki-top humans are all admitted (admitted_via=wiki-top)."""
    v2, scores, people = _world(tmp_path)
    r = run_w1_daily(
        TODAY,
        v2_dir=v2,
        scores_dir=scores,
        people_path=people,
        offline=True,
        snapshot_path=RULE_D,
        surfaced_humans=SPAM,
        gdelt_names=[],
        observations=[],
    )
    members = entry.load_members(v2)
    assert r["n_admitted"] == 200
    assert all(q in members and members[q].admitted_via == "wiki-top" for q, _ in SPAM)
    assert r["entry_rule"] == "D"


def test_gdelt_name_spam_does_not_enter_the_universe(tmp_path):
    """GDELT strings feed the miss audit only; rule D never admits a name without a QID."""
    v2, scores, people = _world(tmp_path)
    r = run_w1_daily(
        TODAY,
        v2_dir=v2,
        scores_dir=scores,
        people_path=people,
        offline=True,
        snapshot_path=RULE_D,
        surfaced_humans=[],
        gdelt_names=[("zzx spamson iii", 5), ("los angeles", 3)],
        observations=[],
    )
    members = entry.load_members(v2)
    assert r["n_admitted"] == 0
    assert not any("spam" in m.name.lower() for m in members.values())
    assert r["miss_audit"]["n_open"] >= 1  # unmatched GDELT names stay open


def test_cheap_sitelink_stub_in_snapshot_is_admitted(tmp_path):
    """A 1-sitelink-shaped stub row in the rule-D snapshot is ingested; built path
    does not re-check sitelink counts (callers must already satisfy D)."""
    v2, scores, people = _world(tmp_path)
    base = [
        SnapshotRow(qid=f"Q{i}", name=f"Person {i}", region="US", field="tech")
        for i in range(1, 21)
    ]
    stub = SnapshotRow(qid="Q999999001", name="Zzx Spamson", region="unknown", field="unknown")
    r = run_w1_daily(
        TODAY,
        v2_dir=v2,
        scores_dir=scores,
        people_path=people,
        offline=True,
        snapshot_rows=base + [stub],
        surfaced_humans=[],
        gdelt_names=[],
        observations=[],
    )
    members = entry.load_members(v2)
    assert members["Q999999001"].admitted_via == "sparql-snapshot"
    assert r["n_via_snapshot"] == 21


def test_spam_observations_enter_the_reference_pool_tops(tmp_path):
    """Spam QIDs with huge prior-quarter attention join the pool via top-N-per-source."""
    v2, scores, people = _world(tmp_path)
    obs = [("wikipedia", q, 1e9) for q, _ in SPAM[:50]] + [
        ("wikipedia", "Q1", 10.0),
        ("gdelt", "Q1", 5.0),
    ]
    r = run_w1_daily(
        TODAY,
        v2_dir=v2,
        scores_dir=scores,
        people_path=people,
        offline=True,
        snapshot_path=RULE_D,
        surfaced_humans=SPAM[:50],
        observations=obs,
    )
    assert r["pool_refreshed"] is True
    pq = set(pool.load_pool_qids(v2))
    spam_in = {q for q, _ in SPAM[:50] if q in pq}
    assert len(spam_in) == 50  # all 50 spam tops land in the pool


def test_joiners_outside_pool_do_not_shift_scores_but_pool_spam_does(tmp_path):
    """Fixed-pool defence: outsiders move nobody; spam that enters the pool can shift others."""
    start = date(2026, 9, 1)
    real = {f"Q{i}": float(10 * i) for i in range(1, 11)}
    obs = [
        Observation(p, "wikipedia", start + timedelta(days=i), v * (1 + i % 3))
        for i in range(5)
        for p, v in real.items()
    ]
    spam_obs = [
        Observation(f"SPAM{j}", "wikipedia", start + timedelta(days=i), 1e9)
        for i in range(5)
        for j in range(20)
    ]
    # Pool = real people only: joiners move nobody.
    pdir = tmp_path / "pool_real"
    pdir.mkdir()
    (pdir / "2026-Q3.csv").write_text("qid\n" + "".join(f"{p}\n" for p in real), encoding="utf-8")
    with use_reference_pool_dir(pdir):
        base = daily_scores(obs)
        joined = daily_scores(obs + spam_obs)
    for p in real:
        assert joined[p] == base[p]

    # Pool = real ∪ spam: spam at 1e9 sits at the top of the pool and shifts real percentiles.
    pdir2 = tmp_path / "pool_spam"
    pdir2.mkdir()
    members = list(real) + [f"SPAM{j}" for j in range(20)]
    (pdir2 / "2026-Q3.csv").write_text("qid\n" + "".join(f"{m}\n" for m in members), encoding="utf-8")
    with use_reference_pool_dir(pdir2):
        clean = daily_scores(obs)
        dirty = daily_scores(obs + spam_obs)
    moved = [p for p in real if dirty[p] != clean[p]]
    assert moved, "spam inside the pool must be able to move someone"
    # Measured: every real person's wikipedia percentile falls (spam saturates the top).
    assert all(dirty[p][start] < clean[p][start] for p in real)
