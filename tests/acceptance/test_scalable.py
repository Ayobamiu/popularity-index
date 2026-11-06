"""Frozen contract (tag contract-v1). Criterion 2: any platform, including future ones."""

from dataclasses import replace
from pathlib import Path

from popindex.index import period_score, rank
from popindex.sources import registry

from .conftest import END, START

ROOT = Path(__file__).resolve().parents[2]


def test_at_least_three_real_platforms():
    sources = registry()
    assert len(sources) >= 3
    for name, s in sources.items():
        assert s.name == name and callable(s.fetch)


def test_core_has_no_platform_specific_code():
    core = (ROOT / "popindex" / "index.py").read_text().lower()
    for name in registry():
        assert name.lower() not in core, f"index.py mentions source '{name}'"


def test_platform_invented_tomorrow_just_works(obs):
    """A brand-new source name flows through scoring with no code changes, and it counts."""
    renamed = [replace(o, source="platform_from_2031") if o.source == "delta" else o for o in obs]
    base = period_score(renamed, START, END)
    assert set(base) == {o.person_id for o in obs}
    boosted = [replace(o, value=o.value * 50) if (o.source == "platform_from_2031" and o.person_id == "p01") else o for o in renamed]
    # A large real (not bot-scale) gain on the new platform must register.
    assert period_score(boosted, START, END)["p01"] > base["p01"]
    assert rank(base)
