"""Unit tests for popindex/index.py, popindex/sources registry and the snapshot helper."""

import gzip
import json
import math
from datetime import date, timedelta

from popindex.index import _cell_percentiles, daily_scores, period_score, rank
from popindex.sources import registry
from popindex.sources._snapshot import SnapshotSource
from popindex.types import Observation

D0 = date(2026, 1, 1)


def O(p, s, v, d=D0):
    return Observation(p, s, d, v)


def test_percentiles_are_fair_ranks():
    assert _cell_percentiles({"a": 5}) == {"a": 0.5}
    assert _cell_percentiles({"a": 1, "b": 9}) == {"a": 1 / 3, "b": 2 / 3}
    q = _cell_percentiles({"a": 1, "b": 2, "c": 2, "d": 3})
    assert q["b"] == q["c"] == 2.5 / 5 and q["a"] == 1 / 5 and q["d"] == 4 / 5


def test_small_cells_stay_near_middle():
    top3 = max(_cell_percentiles({"a": 1, "b": 2, "c": 1e9}).values())
    top100 = max(_cell_percentiles({f"p{i}": i for i in range(100)}).values())
    assert top3 == 0.75 and top100 > 0.99


def test_daily_score_is_weighted_mean_and_absence_scores_zero():
    # Red team (tests/redteam/test_missing_data.py): absence from a platform now scores 0 there, so
    # deleting yourself from a weak platform can't raise your average. Too few shared people to
    # judge agreement, so both sources keep equal weight here.
    obs = [O("a", "x", 10), O("b", "x", 1), O("a", "y", 1), O("b", "y", 5), O("c", "y", 7)]
    d = daily_scores(obs)
    assert math.isclose(d["a"][D0], (2 / 3 + 1 / 4) / 2)
    assert math.isclose(d["c"][D0], (0 + 3 / 4) / 2)  # absent from x counts as 0 there


def test_identical_sources_share_one_vote():
    base = [O("a", "x", 10), O("b", "x", 1), O("a", "y", 1), O("b", "y", 5)]
    split = base + [O("a", "x2", 2), O("b", "x2", 0.2)]  # same order as x
    assert daily_scores(split) == daily_scores(base)


def test_bad_values_ignored_and_duplicates_summed():
    obs = [O("a", "x", float("nan")), O("a", "x", -3), O("a", "x", 2), O("a", "x", 2), O("b", "x", 3)]
    d = daily_scores(obs)
    assert d["a"][D0] > d["b"][D0]  # a's two rows sum to 4 > 3


def test_period_score_is_sum_of_daily_over_days_and_absent_days_count_zero():
    obs = [O("a", "x", 5, D0), O("b", "x", 1, D0), O("b", "x", 1, D0 + timedelta(1))]
    p = period_score(obs, D0, D0 + timedelta(1))
    d = daily_scores(obs)
    assert math.isclose(p["a"], d["a"][D0] / 2)
    assert math.isclose(p["b"], (d["b"][D0] + d["b"][D0 + timedelta(1)]) / 2)
    assert period_score(obs, D0 + timedelta(5), D0 + timedelta(6)) == {}


def test_monotone_rescale_is_exactly_invariant():
    obs = [O(p, s, v) for p, v in zip("abcd", (1, 30, 7, 400)) for s in ("x", "y")]
    logged = [O(o.person_id, o.source, math.log1p(o.value)) if o.source == "y" else o for o in obs]
    assert period_score(obs, D0, D0) == period_score(logged, D0, D0)


def test_rank_is_deterministic():
    assert rank({"b": 1.0, "a": 1.0, "c": 2.0, "n": float("nan")}) == ["c", "a", "b", "n"]


def test_snapshot_source_reads_csv_and_gz(tmp_path):
    (tmp_path / "plain.csv").write_text("person_id,date,value\nQ1,2026-01-01,5\nQ2,2026-01-02,7\nQ1,2027-01-01,9\n")
    with gzip.open(tmp_path / "packed.csv.gz", "wt") as f:
        f.write("person_id,date,value\nQ1,2026-01-01,3\n")
    (tmp_path / "plain.meta.json").write_text(json.dumps({"source_url_template": "https://x/{id}", "retrieved": "2026-11-05", "window": "2025-01-01..2026-10-31"}))
    plain = SnapshotSource("plain", tmp_path)
    got = plain.fetch(["Q1", "Q2"], date(2026, 1, 1), date(2026, 12, 31))
    assert got == [O("Q1", "plain", 5.0, date(2026, 1, 1)), O("Q2", "plain", 7.0, date(2026, 1, 2))]
    assert plain.fetch(["Q2"], date(2026, 1, 1), date(2026, 1, 1)) == []
    assert plain.meta()["retrieved"] == "2026-11-05"
    assert SnapshotSource("packed", tmp_path).fetch(None, D0, D0)[0].value == 3.0
    assert SnapshotSource("missing", tmp_path).fetch(["Q1"], D0, D0) == []


def test_registry_returns_named_sources():
    for name, src in registry().items():
        assert src.name == name and callable(src.fetch)
