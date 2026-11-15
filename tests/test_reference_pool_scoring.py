"""G-1: the fixed W1 reference pool (decisions/w1-pool.md) is used by popindex/index.py Step 2."""

from __future__ import annotations

import csv
import json
from datetime import date, timedelta
from pathlib import Path

import popindex.index as ix
from popindex.index import _cell_percentiles, daily_scores
from popindex.types import Observation
from popindex.universe import params, pool
from popindex.universe.pool import pool_percentiles as _pool_percentiles, use_reference_pool_dir

ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data" / "v2" / "universe" / "pool"


def test_locked_parameters_match_decision_record():
    text = (ROOT / "decisions" / "w1-pool.md").read_text(encoding="utf-8")
    assert "Delegated decision (owner standing rule 2026-11-09)" in text
    assert params.TOP_N_PER_SOURCE == 500
    assert params.STRATIFIED_SAMPLE_SIZE == 500
    assert params.YESTERDAY_TOP_K == 100
    assert params.SHORTLIST_SURFACED_DAYS == 30
    assert params.POOL_REFRESH == "quarterly"
    assert ix.REFERENCE_POOL is True


def test_committed_pool_versions_cover_every_scored_quarter():
    versions = pool.load_versions(POOL_DIR)
    want = {f"{y}-Q{q}" for y in (2025, 2026) for q in (1, 2, 3, 4)}
    assert want <= set(versions)
    for v in want:
        meta = json.loads((POOL_DIR / f"{v}.meta.json").read_text(encoding="utf-8"))
        assert meta["version"] == v and meta["rule"] == "A" and meta["refresh"] == "quarterly"
        assert meta["top_n_per_source"] == params.TOP_N_PER_SOURCE
        assert len(versions[v]) == meta["n_members"] > 0
    cur = json.loads((POOL_DIR / "current.json").read_text(encoding="utf-8"))
    assert cur["version"] == max(want)


def test_version_for_day_uses_the_quarter_in_force():
    versions = {"2025-Q1": frozenset({"a"}), "2025-Q3": frozenset({"c"})}
    assert pool.version_for_day(versions, date(2024, 12, 31)) is None
    assert pool.version_for_day(versions, date(2025, 2, 1)) == {"a"}
    assert pool.version_for_day(versions, date(2025, 5, 1)) == {"a"}  # not refreshed: stays in force
    assert pool.version_for_day(versions, date(2025, 9, 30)) == {"c"}
    assert pool.version_for_day(versions, date(2027, 1, 1)) == {"c"}


def test_pool_percentile_equals_v1_inside_the_pool_and_ignores_outsiders():
    vals = {"a": 1.0, "b": 2.0, "c": 2.0, "d": 3.0}
    assert _pool_percentiles(vals, frozenset(vals)) == _cell_percentiles(vals)
    ref = frozenset({"a", "b", "d"})
    with_out = dict(vals, x=1e12, y=2.0, z=0.0)
    got = _pool_percentiles(with_out, ref)
    for p in ref:
        assert got[p] == _pool_percentiles({k: vals[k] for k in ref}, ref)[p]
    assert 0 < got["z"] < got["a"] < got["y"] <= got["b"] < got["d"] < got["x"] < 1
    assert got["x"] == (3 + 0.5) / 4  # past the pool's top member: saturates


def _world(tmp_path: Path, members: list[str]) -> Path:
    d = tmp_path / "universe" / "pool"
    d.mkdir(parents=True)
    (d / "2026-Q3.csv").write_text("qid\n" + "".join(m + "\n" for m in members), encoding="utf-8")
    return d


def _obs(people: dict[str, float], source: str, start: date, days: int) -> list[Observation]:
    return [
        Observation(person_id=p, source=source, date=start + timedelta(days=i), value=v * (1 + i % 3))
        for i in range(days)
        for p, v in people.items()
    ]


def test_joiners_outside_the_pool_move_nobody(tmp_path):
    start = date(2026, 7, 1)
    real = {f"Q{i}": float(10 * i) for i in range(1, 21)}
    obs = _obs(real, "wikipedia", start, 5) + _obs({k: v / 3 for k, v in real.items()}, "gdelt", start, 5)
    spam = _obs({f"SPAM{i}": 1e9 for i in range(50)}, "wikipedia", start, 5)
    pdir = _world(tmp_path, sorted(real))
    with use_reference_pool_dir(pdir):
        base = daily_scores(obs)
        joined = daily_scores(obs + spam)
    for p in real:
        assert joined[p] == base[p]
    # Same world, v1 live-cell percentile (the pre-G-1 Step 2): the joiners do move people.
    with use_reference_pool_dir(tmp_path / "no-pool"):
        live_base = daily_scores(obs)
        live_joined = daily_scores(obs + spam)
    assert any(live_joined[p] != live_base[p] for p in real)
    assert live_base == base  # everyone reported is a pool member: identical to v1


def test_pool_dir_override_is_used_by_the_daily_update_recompute():
    src = (ROOT / "popindex" / "update.py").read_text(encoding="utf-8")
    assert src.count("use_reference_pool_dir(_pool_dir(v2))") == 2
    assert 'w1_report.get("pool_refreshed")' in src


def test_committed_pool_is_rule_a_from_committed_data():
    """Rebuilding tops from committed data reproduces the committed member files (no human step)."""
    from popindex.sources import registry
    from popindex.validate import END, START

    rows = []
    for _, s in sorted(registry().items()):
        rows.extend(s.fetch(None, START, END))
    start, end, _ = pool.prior_quarter_bounds(date(2026, 10, 1))
    tops = pool.top_n_per_source(
        [(o.source, o.person_id, float(o.value)) for o in rows if start <= o.date <= end],
        n=params.TOP_N_PER_SOURCE,
    )
    want = {q for qs in tops.values() for q in qs}
    with (POOL_DIR / "2026-Q4.csv").open(newline="", encoding="utf-8") as f:
        got = {r["qid"] for r in csv.DictReader(f)}
    assert want <= got


def test_committed_scores_unchanged_when_every_scored_person_is_in_the_pool(monkeypatch):
    """Measured effect of G-1 on committed data (logbook/b-g1-pool.md): none, because every one of
    the 210 committed people is a member of every quarter's pool; only joiners are affected."""
    from popindex.sources import registry
    from popindex.validate import END, START

    obs = []
    for _, s in sorted(registry().items()):
        obs.extend(s.fetch(None, START, END))
    window = [o for o in obs if date(2026, 9, 1) <= o.date <= END]
    monkeypatch.setattr(ix, "REFERENCE_POOL", True)
    with_pool = daily_scores(window)
    monkeypatch.setattr(ix, "REFERENCE_POOL", False)
    without = daily_scores(window)
    assert with_pool == without
