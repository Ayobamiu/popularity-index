"""W4 kind registry: committed sources.toml, pinned kinds, scoring refusal."""

from __future__ import annotations

import math
from datetime import date
from pathlib import Path

import pytest

from popindex import kinds
from popindex.index import daily_scores
from popindex.kinds import (
    KindRegistryError,
    count_table,
    extract_count_table_block,
    follower_daily_change,
    load_registry,
    platform_counts,
    render_count_table_markdown,
    require_scorable,
    scorable_sources,
    validate_registry,
)
from popindex.types import Observation

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data" / "v2" / "sources.toml"
ADMISSION = ROOT / "docs" / "admission.md"

# Taxonomy (b) + decisions/w4-weights.md expectations for current plugins.
EXPECTED = {
    "wikipedia": ("consumption", "wikimedia", "actions"),
    "gdelt": ("news_mentions", "gdelt", "actions"),
    "ccnews": ("news_mentions", "commoncrawl", "actions"),
    "bluesky": ("social_post_mentions", "bluesky", "actions"),
    "hackernews": ("social_post_mentions", "ycombinator", "actions"),
    "mastodon": ("social_post_mentions", "mastodon", "people"),
    "naver": ("consumption", "naver", "actions"),
    "yandex": ("consumption", "yandex", "actions"),
}
PINNED = frozenset(
    {"consumption", "news_mentions", "social_post_mentions"}
)
D0 = date(2026, 1, 1)


@pytest.fixture(autouse=True)
def _clear_cache():
    kinds.clear_registry_cache()
    yield
    kinds.clear_registry_cache()


def test_committed_registry_exists_and_loads():
    assert REGISTRY.is_file()
    reg = load_registry()
    assert reg.path == REGISTRY
    assert reg.taxonomy == kinds.TAXONOMY
    assert reg.pinned_kinds == PINNED


def test_every_plugin_is_registered_with_expected_kind_operator_measure():
    validate_registry()
    reg = load_registry()
    assert set(reg.sources) == set(EXPECTED)
    for name, (kind, operator, measure) in EXPECTED.items():
        row = reg.sources[name]
        assert row.kind == kind
        assert row.operator == operator
        assert row.measure == measure


def test_validate_registry_ok_on_committed_file():
    validate_registry(load_registry())


def test_refuse_unregistered_source():
    with pytest.raises(KindRegistryError, match="unregistered"):
        require_scorable("not_a_real_platform_sybil")


def test_refuse_unpinned_kind(tmp_path: Path):
    path = tmp_path / "sources.toml"
    path.write_text(
        """
taxonomy = ["consumption", "news_mentions", "social_post_mentions",
            "engagement", "creation", "following"]
pinned_kinds = ["consumption"]

[sources.fake_eng]
kind = "engagement"
operator = "attacker"
measure = "actions"
""",
        encoding="utf-8",
    )
    kinds.clear_registry_cache()
    reg = load_registry(path)
    with pytest.raises(KindRegistryError, match="not pinned-active"):
        require_scorable("fake_eng", reg)


def test_scorable_sources_accepts_registered_pinned(tmp_path: Path):
    # Minimal registry that mirrors two real plugins so validate is not required here.
    path = tmp_path / "sources.toml"
    path.write_text(
        """
taxonomy = ["consumption", "news_mentions", "social_post_mentions",
            "engagement", "creation", "following"]
pinned_kinds = ["consumption", "news_mentions"]

[sources.wikipedia]
kind = "consumption"
operator = "wikimedia"
measure = "actions"

[sources.gdelt]
kind = "news_mentions"
operator = "gdelt"
measure = "actions"
""",
        encoding="utf-8",
    )
    kinds.clear_registry_cache()
    reg = load_registry(path)
    assert require_scorable("wikipedia", reg).operator == "wikimedia"
    assert scorable_sources(["gdelt", "wikipedia"], reg) == ["gdelt", "wikipedia"]
    with pytest.raises(KindRegistryError, match="unregistered"):
        scorable_sources(["wikipedia", "ghost"], reg)


def test_validate_detects_plugin_missing_from_registry(tmp_path: Path):
    path = tmp_path / "sources.toml"
    # Only one of the live plugins — validate must fail.
    path.write_text(
        """
taxonomy = ["consumption", "news_mentions", "social_post_mentions",
            "engagement", "creation", "following"]
pinned_kinds = ["consumption"]

[sources.wikipedia]
kind = "consumption"
operator = "wikimedia"
measure = "actions"
""",
        encoding="utf-8",
    )
    kinds.clear_registry_cache()
    reg = load_registry(path)
    with pytest.raises(KindRegistryError, match="missing from kind registry"):
        validate_registry(reg)


def test_count_table_and_platform_counts_match_registry():
    reg = load_registry()
    table = count_table(reg)
    assert [r["kind"] for r in table] == list(kinds.TAXONOMY)
    by_kind = {r["kind"]: r for r in table}
    assert by_kind["consumption"]["sources"] == 3
    assert by_kind["news_mentions"]["sources"] == 2
    assert by_kind["social_post_mentions"]["sources"] == 3
    assert by_kind["engagement"]["sources"] == 0
    assert by_kind["creation"]["sources"] == 0
    assert by_kind["following"]["sources"] == 0
    counts = platform_counts(reg)
    assert counts == {
        "platforms": 8,
        "operators": 8,
        "taxonomy_kinds": 6,
        "pinned_kinds": 3,
        "populated_kinds": 3,
    }


def test_admission_doc_count_table_matches_generator():
    text = ADMISSION.read_text(encoding="utf-8")
    assert "never inside a daily update" in text
    assert "human" in text.lower()
    assert "decisions/admission/" in text
    assert "pinned" in text.lower()
    expected = render_count_table_markdown()
    assert extract_count_table_block(text) == expected
    # Per-row operators and source names must appear (not just kind labels).
    for row in count_table():
        assert f"| {row['kind']} |" in expected
        for name in row["source_names"]:
            assert name in expected
        for op in row["operator_names"]:
            assert op in expected


def test_follower_daily_change_helper_q2b():
    stock = {
        date(2026, 1, 1): 100.0,
        date(2026, 1, 2): 105.0,
        date(2026, 1, 3): 104.0,
        date(2026, 1, 5): 110.0,  # gap day omitted from keys → step from 1-3
    }
    flows = follower_daily_change(stock)
    assert date(2026, 1, 1) not in flows
    assert flows[date(2026, 1, 2)] == 5.0
    assert flows[date(2026, 1, 3)] == -1.0
    assert flows[date(2026, 1, 5)] == 6.0
    assert follower_daily_change({}) == {}


def test_scoring_refuses_unregistered_plugin_source(monkeypatch: pytest.MonkeyPatch):
    """Gate runs on daily_scores, not only on require_scorable directly."""
    real_plugins = kinds.plugin_source_names()

    def plugins_with_ghost() -> set[str]:
        return set(real_plugins) | {"ghost_sybil_platform"}

    monkeypatch.setattr(kinds, "plugin_source_names", plugins_with_ghost)
    obs = [
        Observation("p0", "ghost_sybil_platform", D0, 10.0),
        Observation("p1", "ghost_sybil_platform", D0, 1.0),
    ]
    with pytest.raises(KindRegistryError, match="missing from kind registry|unregistered"):
        daily_scores(obs)


def test_scoring_refuses_unpinned_kind_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    path = tmp_path / "sources.toml"
    # Full plugin coverage so validate_registry can pass; engagement left unpinned.
    rows = "\n".join(
        f'[sources.{name}]\nkind = "{kind}"\noperator = "{op}"\nmeasure = "{meas}"\n'
        for name, (kind, op, meas) in EXPECTED.items()
    )
    path.write_text(
        f"""
taxonomy = ["consumption", "news_mentions", "social_post_mentions",
            "engagement", "creation", "following"]
pinned_kinds = ["consumption", "news_mentions", "social_post_mentions"]

{rows}
[sources.fake_eng]
kind = "engagement"
operator = "attacker"
measure = "actions"
""",
        encoding="utf-8",
    )
    kinds.clear_registry_cache()
    reg = load_registry(path)
    monkeypatch.setattr(kinds, "load_registry", lambda path=None: reg)
    monkeypatch.setattr(
        kinds,
        "plugin_source_names",
        lambda: set(EXPECTED) | {"fake_eng"},
    )
    obs = [
        Observation("p0", "fake_eng", D0, 10.0),
        Observation("p1", "fake_eng", D0, 1.0),
    ]
    with pytest.raises(KindRegistryError, match="not pinned-active"):
        daily_scores(obs)


def test_scoring_registered_pinned_sources_unchanged_vs_synthetic_names():
    """Kind gate is a no-op for admitted sources: same scores as synthetic aliases."""
    synthetic = [
        Observation("a", "x", D0, 10.0),
        Observation("b", "x", D0, 1.0),
        Observation("a", "y", D0, 1.0),
        Observation("b", "y", D0, 5.0),
        Observation("c", "y", D0, 7.0),
    ]
    admitted = [
        Observation("a", "wikipedia", D0, 10.0),
        Observation("b", "wikipedia", D0, 1.0),
        Observation("a", "gdelt", D0, 1.0),
        Observation("b", "gdelt", D0, 5.0),
        Observation("c", "gdelt", D0, 7.0),
    ]
    d_syn = daily_scores(synthetic)
    d_adm = daily_scores(admitted)
    for person in ("a", "b", "c"):
        assert math.isclose(d_syn[person][D0], d_adm[person][D0])
