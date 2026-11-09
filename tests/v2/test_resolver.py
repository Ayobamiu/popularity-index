"""Tests for the W3 research resolver (popindex/resolve.py).

Unit cases use a tiny in-memory alias index. The eval reproduction test reads
the committed labelled sample and checks research/v2/results/w3-resolver-eval.json.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from popindex.resolve import (
    AliasIndex,
    FoldInfo,
    PersonInfo,
    build_context_folds,
    bootstrap_ratio_intervals,
    evaluate_policy,
    load_alias_index,
    load_mentions,
    parameters_sha256,
    policy_parameters,
    resolve,
    run_eval,
    wilson_interval,
)

ROOT = Path(__file__).resolve().parents[2]
RESULTS_JSON = ROOT / "research" / "v2" / "results" / "w3-resolver-eval.json"


def _person(qid: str, name: str, field: str, country: str, title: str) -> PersonInfo:
    return PersonInfo(
        qid=qid,
        name=name,
        name_fold=name.lower(),
        field=field,
        country=country,
        enwiki_title=title,
        context_folds=build_context_folds(name, field, country, title),
    )


def _tiny_index() -> AliasIndex:
    """Synthetic table: unique full name, ambiguous mononym, multi-QID fold."""
    people = {
        "Q1": _person("Q1", "Ada Unique", "tech", "US", "Ada Unique"),
        "Q2": _person("Q2", "Drake", "music", "CA", "Drake (musician)"),
        "Q3": _person("Q3", "Mike A", "sport", "US", "Mike A (athlete)"),
        "Q4": _person("Q4", "Mike B", "film_tv", "GB", "Mike B (actor)"),
    }
    folds = {
        "ada unique": FoldInfo(("Q1",), ambiguity_global=1, enwiki_disambiguation=False),
        "drake": FoldInfo(("Q2",), ambiguity_global=772, enwiki_disambiguation=True),
        "mike": FoldInfo(("Q3", "Q4"), ambiguity_global=100, enwiki_disambiguation=True),
        "neymar": FoldInfo(("Q99",), ambiguity_global=None, enwiki_disambiguation=False),
    }
    # Q99 missing from people on purpose: context cannot fire for it.
    return AliasIndex(folds=folds, people=people)


def test_wilson_interval_known_values():
    cell = wilson_interval(8, 10)
    assert cell["n"] == 10 and cell["k"] == 8
    assert cell["p"] == pytest.approx(0.8)
    assert cell["low"] < 0.8 < cell["high"]
    empty = wilson_interval(0, 0)
    assert empty["p"] is None


def test_policy_r_recall_first():
    idx = _tiny_index()
    # Unique or single-QID ambiguous still returns the QID (no context needed).
    hit = resolve("Drake", "totally unrelated text about ships", "R", idx)
    assert hit.qid == "Q2" and hit.route == "recall" and hit.weight == 1.0
    hit = resolve("Ada Unique", "hello", "R", idx)
    assert hit.qid == "Q1"
    # Multi-QID fold: any alias counts; R gives it to the fixed-prior pick.
    hit = resolve("Mike", "Mike scored twice", "R", idx)
    assert hit.qid == "Q3" and hit.route == "recall_prior_pick" and hit.weight == 1.0
    # Unknown alias.
    assert resolve("Nobody", "x", "R", idx).qid is None


def test_policy_p_precision_first():
    idx = _tiny_index()
    # Table-unique with global≤1 and no disambiguation → match without context.
    hit = resolve("Ada Unique", "no extra cues", "P", idx)
    assert hit.qid == "Q1" and hit.route == "unique"

    # Ambiguous (global + disambiguation): needs context.
    hit = resolve("Drake", "no cues here", "P", idx)
    assert hit.qid is None and hit.route == "none"
    hit = resolve("Drake", "the Canadian musician Drake released an album", "P", idx)
    assert hit.qid == "Q2" and hit.route == "context"

    # Multi-QID: context for exactly one person.
    hit = resolve("Mike", "Mike the athlete won gold", "P", idx)
    assert hit.qid == "Q3" and hit.route == "context"
    hit = resolve("Mike", "Mike the actor starred in a film", "P", idx)
    assert hit.qid == "Q4" and hit.route == "context"
    # Context that hits both → no match under P.
    hit = resolve("Mike", "Mike the athlete and actor", "P", idx)
    assert hit.qid is None


def test_policy_b_prior_fractional():
    idx = _tiny_index()
    # Same as P when unique / context works.
    assert resolve("Ada Unique", "x", "B", idx).route == "unique"
    assert resolve("Drake", "Canadian musician Drake", "B", idx).route == "context"

    # Ambiguous with no context → prior QID at fractional weight.
    hit = resolve("Drake", "Drake scored again", "B", idx)
    assert hit.qid == "Q2" and hit.route == "prior"
    assert 0 < hit.weight < 1
    assert hit.weight == pytest.approx(1 / 772)

    # Multi-QID: lex-smallest QID is the prior pick.
    hit = resolve("Mike", "Mike was there", "B", idx)
    assert hit.qid == "Q3" and hit.route == "prior"


def test_is_unique_uses_table_fields():
    idx = _tiny_index()
    assert idx.is_unique("Ada Unique")
    assert not idx.is_unique("Drake")
    assert not idx.is_unique("Mike")
    # Missing global + not disambiguation + one QID → unique.
    assert idx.is_unique("Neymar")


def test_evaluate_reports_cant_tell_separately():
    idx = _tiny_index()
    rows = [
        {
            "mention_id": "m1",
            "alias": "Ada Unique",
            "mention_text": "Ada Unique spoke",
            "label_qid": "Q1",
            "status": "single",
            "ambiguity_stratum": "unambiguous",
            "source": "wikipedia",
        },
        {
            "mention_id": "m2",
            "alias": "Drake",
            "mention_text": "unclear Drake line",
            "label_qid": "CANT_TELL",
            "status": "single",
            "ambiguity_stratum": "ambiguous",
            "source": "hackernews",
        },
        {
            "mention_id": "m3",
            "alias": "Drake",
            "mention_text": "disputed row",
            "label_qid": "Q2",
            "status": "disputed",
            "ambiguity_stratum": "ambiguous",
            "source": "hackernews",
        },
    ]
    out = evaluate_policy(rows, "R", idx)
    assert out["held_out"]["cant_tell"] == 1
    assert out["held_out"]["disputed"] == 1
    assert out["n_usable"] == 1
    assert out["held_out"]["cant_tell_ids"] == ["m2"]
    assert out["held_out"]["disputed_ids"] == ["m3"]


def test_committed_eval_json_reproducible():
    """Re-run eval; must match the committed JSON (acceptance artifact)."""
    assert RESULTS_JSON.is_file() and RESULTS_JSON.stat().st_size > 0
    committed = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    fresh = run_eval()
    assert fresh["parameters_fixed_before_labels_verified"] is False
    assert fresh["parameters_sha256"] == committed["parameters_sha256"]
    assert fresh["parameters"] == committed["parameters"]
    assert fresh["scoring_untouched"] is True
    assert committed["scoring_untouched"] is True
    assert fresh["n_mentions"] == committed["n_mentions"] == len(load_mentions())
    for policy in ("R", "P", "B", "B_weighted"):
        a = fresh["policies"][policy]["overall"]
        b = committed["policies"][policy]["overall"]
        assert a["predictions"] == b["predictions"]
        assert a["gold_qid_mentions"] == b["gold_qid_mentions"]
        assert a["tp"] == b["tp"]
        assert a["tp_recall"] == b["tp_recall"]
        assert a["routes"] == b["routes"]
        for metric in ("precision", "relative_recall"):
            pa, pb = a[metric], b[metric]
            if pa.get("p") is None:
                assert pb.get("p") is None
            else:
                assert math.isclose(pa["p"], pb["p"], rel_tol=0, abs_tol=1e-12)
                if pa.get("low") is not None:
                    assert math.isclose(pa["low"], pb["low"], rel_tol=0, abs_tol=1e-12)
                    assert math.isclose(pa["high"], pb["high"], rel_tol=0, abs_tol=1e-12)
    # Held-out honesty: CANT_TELL / disputed counted, not dropped silently.
    held = fresh["policies"]["P"]["held_out"]
    assert held["cant_tell"] == committed["policies"]["P"]["held_out"]["cant_tell"]
    assert held["disputed"] == committed["policies"]["P"]["held_out"]["disputed"]


def test_resolver_does_not_import_scoring():
    """Guard: resolve module must stay off the production scoring path."""
    import popindex.resolve as R
    import popindex.index as I

    src = Path(R.__file__).read_text(encoding="utf-8")
    assert "from popindex.index" not in src
    assert "import popindex.index" not in src
    assert "period_score" not in src
    assert "daily_scores" not in src
    # Scoring core must not pull in the research resolver either.
    index_src = Path(I.__file__).read_text(encoding="utf-8")
    assert "popindex.resolve" not in index_src
    assert "resolve-eval" not in index_src


def test_resolver_not_wired_into_scoring():
    """The resolver is a research tool: no scoring module may import it.

    (The git-level guarantee that this task leaves popindex/index.py unchanged
    is enforced by the task's acceptance check, not by a test, so that later
    approved tasks can still change index.py.)
    """
    import re
    from pathlib import Path

    pkg = Path(__file__).resolve().parents[2] / "popindex"
    pat = re.compile(r"(from\s+popindex(\.|\s+import\s+)resolve\b|from\s+\.\s*import\s+resolve\b|from\s+\.resolve\b|import\s+popindex\.resolve\b)")
    # W3 owner approval (decisions/w3-names.md, "Q1 P ... Q3 yes"): the single
    # approved-policy module may import the resolver; it exposes policy P only
    # (tests/v2/test_w3_policy.py). Every other module stays off it.
    allowed = {"resolve.py", "__main__.py", "names/policy.py"}
    offenders = [
        str(f.relative_to(pkg))
        for f in pkg.rglob("*.py")
        if f.relative_to(pkg).as_posix() not in allowed and pat.search(f.read_text())
    ]
    assert offenders == [], offenders


# Pinned hash of the policy parameter block (context word lists, prior,
# uniqueness rule, R rule, interval methods). Changing any parameter after the
# results were seen must fail here and be justified in the logbook.
EXPECTED_PARAMETERS_SHA256 = "08f55cd3a0a03ad2fc90eb2cdf3697a7423215e6dcf4bf64ac67c011cf495f37"


def test_parameters_hash_pinned():
    assert parameters_sha256(policy_parameters()) == EXPECTED_PARAMETERS_SHA256
    committed = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    assert committed["parameters_sha256"] == EXPECTED_PARAMETERS_SHA256


def test_parameter_provenance_is_honest():
    committed = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    assert committed["parameters_fixed_before_labels_verified"] is False
    prov = committed["parameter_provenance"]
    assert prov["order_verified"] is False
    assert "6da4b92" in prov["labels_first_committed"]
    assert "afae9db" in prov["resolver_first_committed"]
    assert prov["builder_choices_not_in_research_doc"]
    # Held-out honesty present for every policy block.
    for key, block in committed["policies"].items():
        assert "held_out" in block, key
        assert "cant_tell" in block["held_out"]
        assert "disputed" in block["held_out"]
        assert isinstance(block["held_out"]["cant_tell_ids"], list)
        assert isinstance(block["held_out"]["disputed_ids"], list)


def test_real_alias_table_loads():
    idx = load_alias_index()
    assert idx.is_unique("Taylor Swift")
    assert not idx.is_unique("Drake")  # high ambiguity_global / disambiguation
    hit = resolve("Taylor Swift", "Taylor Swift won", "P", idx)
    assert hit.qid == "Q26876"


def test_weighted_cells_have_intervals():
    committed = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    block = committed["policies"]["B_weighted"]
    cells = [block["overall"], *block["by_stratum"].values(), *block["by_source"].values()]
    for cell in cells:
        for metric in ("precision", "relative_recall"):
            m = cell[metric]
            if m["p"] is None:
                continue
            assert m["low"] is not None and m["high"] is not None
            assert m["low"] <= m["p"] + 1e-9 and m["p"] - 1e-9 <= m["high"]
            assert "bootstrap" in m["interval"]


def test_bootstrap_deterministic_and_bounds():
    contrib = [(1.0, 1.0, 1.0, 1.0)] * 8 + [(0.5, 0.0, 1.0, 0.0)] * 2
    a = bootstrap_ratio_intervals(contrib, resamples=200)
    b = bootstrap_ratio_intervals(contrib, resamples=200)
    assert a == b
    lo, hi = a["precision"]
    assert 0.0 <= lo <= 8 / 9 <= hi <= 1.0
    assert bootstrap_ratio_intervals([]) == {"precision": (None, None), "recall": (None, None)}
