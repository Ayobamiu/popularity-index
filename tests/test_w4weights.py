"""W4 scoring weights (popindex/w4weights.py; decisions/w4-weights.md, decisions/w4-single-operator-kind.md)."""

from datetime import date

import pytest

import popindex.index as index
from popindex.index import _day_scores
from popindex.kinds import load_registry
from popindex.types import Observation
from popindex.w4weights import _LONE_OPERATOR_SHARE, _declared, _kind_weights

PEOPLE = [f"p{i}" for i in range(10)]


def _q(seed):
    return [((i * 7 + seed) % 10 + 1) / 11 for i in range(10)]


def _norm(w):
    t = sum(w.values())
    return {s: x / t for s, x in w.items()}


def test_equal_share_per_populated_kind_and_per_operator():
    decl = {"a1": ("k1", "A", "actions"), "a2": ("k1", "A", "actions"), "a3": ("k1", "A", "actions"),
            "b": ("k1", "B", "actions"), "c": ("k2", "C", "actions"), "d": ("k2", "D", "actions")}
    w = _norm(_kind_weights({s: _q(i) for i, s in enumerate(decl)}, decl))
    assert sum(w[s] for s in ("a1", "a2", "a3", "b")) == pytest.approx(0.5)
    assert w["c"] + w["d"] == pytest.approx(0.5)
    assert w["a1"] + w["a2"] + w["a3"] == pytest.approx(w["b"])  # equal per operator, not per source


def test_lone_operator_kind_gets_reduced_share():
    decl = {"x": ("k1", "X", "actions"), "y": ("k2", "Y", "actions"), "z": ("k2", "Z", "actions")}
    w = _norm(_kind_weights({s: _q(i) for i, s in enumerate(decl)}, decl))
    assert w["x"] / (w["y"] + w["z"]) == pytest.approx(_LONE_OPERATOR_SHARE)


def test_no_kind_ever_exceeds_its_equal_share():
    """Adding sources or operators to one kind can never lift it above 1/(number of kinds)."""
    for n_ops in range(1, 6):
        for n_src in range(1, 4):
            decl = {f"k1_{o}_{j}": ("k1", f"O{o}", "actions") for o in range(n_ops) for j in range(n_src)}
            decl |= {"y": ("k2", "Y", "actions"), "z": ("k2", "Z", "actions")}
            w = _norm(_kind_weights({s: _q(i) for i, s in enumerate(decl)}, decl))
            assert sum(v for s, v in w.items() if s.startswith("k1_")) <= 0.5 + 1e-12


def test_exact_copy_under_new_operator_is_merged():
    q = {"g": _q(1), "w": _q(2), "b": _q(3), "h": _q(4)}
    decl = {"g": ("news", "G", "actions"), "w": ("cons", "W", "actions"),
            "b": ("social", "B", "actions"), "h": ("social", "H", "actions")}
    base = _norm(_kind_weights(q, decl))
    copied = _norm(_kind_weights(q | {"g2": list(q["g"])}, decl | {"g2": ("news", "FAKE", "actions")}))
    assert copied["g"] + copied["g2"] == pytest.approx(base["g"])


def test_people_counts_preferred_over_actions_within_operator():
    q = {"posts": _q(1), "accounts": _q(2), "w": _q(3)}
    decl = {"posts": ("social", "M", "actions"), "accounts": ("social", "M", "people"), "w": ("cons", "W", "actions")}
    w = _kind_weights(q, decl)
    assert w["posts"] == 0 and w["accounts"] > 0


def test_never_admitted_source_gets_no_say_next_to_admitted_ones():
    q = {"gdelt": _q(1), "sybil0": _q(2)}
    w = _kind_weights(q, {"gdelt": ("news_mentions", "gdelt", "actions"), "sybil0": None})
    assert w["sybil0"] == 0 and w["gdelt"] > 0


def test_unreviewed_suffix_names_get_no_declaration():
    """Admission is per exact source name: a suffix does not inherit an admitted platform's slot."""
    reg = load_registry()
    assert _declared("gdelt_mirror3", reg) is None
    assert _declared("wikipedia_0", reg) is None
    assert _declared("sybil0", reg) is None
    assert _declared("gdelt", reg) == ("news_mentions", "gdelt", "actions")
    assert _declared("wikipedia", reg)[1] == "wikimedia"


def test_operator_median_collapses_multi_source_percentiles():
    """Same-operator sources collapse to one rank signal (decisions/rt-split-floor-gain.md):
    trimmed mean dropping n // 3 per end (n=3: median; n=2: mean of the pair; n=6: mean of the
    middle two); a lone source is unchanged."""
    from popindex.w4weights import collapse_operator_percentiles

    q = {"a0": [0.1, 0.9, 0.5], "a1": [0.3, 0.1, 0.7], "a2": [0.5, 0.5, 0.1], "b": [0.2, 0.2, 0.2],
         "c0": [0.1, 0.8], "c1": [0.4, 0.2]}
    decl = {"a0": ("k", "A", "actions"), "a1": ("k", "A", "actions"), "a2": ("k", "A", "actions"),
            "b": ("k", "B", "actions"),
            "c0": ("k", "C", "actions"), "c1": ("k", "C", "actions")}
    out = collapse_operator_percentiles(q, decl)
    assert out["a0"] == out["a1"] == out["a2"] == [0.3, 0.5, 0.5]  # n=3: trimmed mean = median
    assert out["c0"] == out["c1"] == [0.25, 0.5]  # mean of pair, not min
    assert out["b"] == q["b"]
    six = {f"d{j}": [j / 10, 1 - j / 10] for j in range(6)}
    out6 = collapse_operator_percentiles(six, {s: ("k", "D", "actions") for s in six})
    assert out6["d0"] == pytest.approx([0.25, 0.75])  # n=6: drop 2 per end, mean of 0.2 and 0.3
    alone = collapse_operator_percentiles({"b": q["b"]}, {"b": decl["b"]})
    assert alone["b"] == q["b"]


@pytest.mark.parametrize("k", [1, 2, 5, 20])
def test_sybil_swarm_under_one_operator_gains_nothing(k):
    """k fake sources declared under gdelt's operator all put the target first: the target's daily
    score equals what ONE pumped gdelt source gives (the operator's slot is shared, not multiplied)."""
    reg = load_registry()
    honest = {s: {p: float((i * (j + 3)) % 10 + 1) for i, p in enumerate(PEOPLE)} for j, s in
              enumerate(["wikipedia", "gdelt", "bluesky", "hackernews"])}
    decl = {s: _declared(s, reg) for s in honest}
    gdelt_decl = _declared("gdelt", reg)
    target = "p0"
    one = {s: dict(v) for s, v in honest.items()}
    one["gdelt"][target] = 1e9
    alone = _day_scores(one, None, decl)[target]
    swarm = {s: dict(v) for s, v in honest.items()}
    swarm["gdelt"][target] = 1e9
    for i in range(k):
        name = f"gdelt_fake{i}"
        swarm[name] = {p: float(10 - j) for j, p in enumerate(PEOPLE)}
        swarm[name][target] = 1e9
        decl[name] = gdelt_decl  # same declared operator as gdelt (not name-prefix inheritance)
    assert _day_scores(swarm, None, decl)[target] <= alone + 1e-12


def test_w4_switch_scores_through_daily_scores(monkeypatch):
    """With WEIGHTING = "w4", daily_scores (hence period_score, update, queries, checks) uses W4."""
    d = date(2026, 9, 1)
    obs = [Observation(p, s, d, float((i * (j + 3)) % 10 + 1))
           for j, s in enumerate(["wikipedia", "gdelt", "bluesky", "hackernews"]) for i, p in enumerate(PEOPLE)]
    monkeypatch.setattr(index, "WEIGHTING", "w4")
    got = index.daily_scores(obs)
    decl = {s: _declared(s, load_registry()) for s in {o.source for o in obs}}
    by = {}
    for o in obs:
        by.setdefault(o.source, {})[o.person_id] = o.value
    assert {p: v[d] for p, v in got.items()} == pytest.approx(_day_scores(by, None, decl))


def test_w4_is_the_live_weighting():
    """W4 is live (owner decision decisions/w4-weights.md; YouGov 0.598 < 0.6 accepted by the owner,
    "1 a", decisions/w4-yougov.md): the default daily_scores uses W4 on registry-admitted sources."""
    from popindex import index

    assert index.WEIGHTING == "w4"
    d = date(2026, 9, 1)
    obs = [Observation(p, s, d, float((i * (j + 3)) % 10 + 1))
           for j, s in enumerate(["wikipedia", "gdelt", "bluesky", "hackernews"]) for i, p in enumerate(PEOPLE)]
    decl = {s: _declared(s, load_registry()) for s in {o.source for o in obs}}
    by = {}
    for o in obs:
        by.setdefault(o.source, {})[o.person_id] = o.value
    got = index.daily_scores(obs)
    assert {p: v[d] for p, v in got.items()} == pytest.approx(_day_scores(by, None, decl))
