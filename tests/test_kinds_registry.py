"""W4 kind registry: committed sources.toml, pinned kinds, scoring refusal."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from popindex import kinds
from popindex.kinds import (
    KindRegistryError,
    count_table,
    follower_daily_change,
    load_registry,
    platform_counts,
    require_scorable,
    scorable_sources,
    validate_registry,
)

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


def test_admission_doc_exists_and_states_human_only_not_daily():
    text = ADMISSION.read_text(encoding="utf-8")
    assert "never inside a daily update" in text
    assert "human" in text.lower()
    assert "**8** registered source plugins" in text
    assert "pinned" in text.lower()
    assert "decisions/admission/" in text
    # Count table rows stay in sync with the registry helper.
    for row in count_table():
        assert row["kind"] in text
        assert f"| {row['kind']} |" in text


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


def test_index_scoring_module_untouched_by_kinds_import():
    """This task must not change score formulas; kinds is a data-layer only."""
    import popindex.index as index
    import inspect

    src = inspect.getsource(index._source_weights)
    assert "agreement" in src
    assert "kinds" not in src
    assert "pinned" not in src
