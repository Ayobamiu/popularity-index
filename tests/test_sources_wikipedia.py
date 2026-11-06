"""Tests for the Wikipedia pageviews source (offline, from committed snapshot)."""

from datetime import date

from popindex.sources import registry
from popindex.sources.wikipedia import SOURCE

WINDOW_START = date(2025, 1, 1)
WINDOW_END = date(2026, 10, 31)


def test_registered():
    assert registry()["wikipedia"] is SOURCE
    assert SOURCE.name == "wikipedia"


def test_snapshot_loads_offline_and_covers_window():
    obs = SOURCE.fetch(None, WINDOW_START, WINDOW_END)
    assert len(obs) > 0, "snapshot is empty"
    people = {o.person_id for o in obs}
    assert len(people) >= 100, f"only {len(people)} people covered"
    for o in obs:
        assert WINDOW_START <= o.date <= WINDOW_END, f"date out of window: {o.date}"
        assert o.value >= 0, f"negative value: {o!r}"
    assert o.source == "wikipedia" if (o := obs[0]) else True


def test_every_person_has_full_window():
    obs = SOURCE.fetch(None, WINDOW_START, WINDOW_END)
    by_person: dict[str, set] = {}
    for o in obs:
        by_person.setdefault(o.person_id, set()).add(o.date)
    expected_days = (WINDOW_END - WINDOW_START).days + 1
    assert expected_days == 669
    for pid, days in by_person.items():
        assert len(days) == expected_days, f"{pid}: {len(days)} days, expected {expected_days}"


def test_meta_present():
    meta = SOURCE.meta()
    assert meta["window"] == "2025-01-01..2026-10-31"
    assert "wikimedia.org" in meta["source_url_template"]
    assert meta["retrieved"]  # non-empty retrieval timestamp
    assert meta["notes"]


def test_fetch_filters_people_and_dates():
    obs = SOURCE.fetch(["Q26876"], date(2025, 1, 1), date(2025, 1, 31))
    assert obs, "expected January 2025 observations for Taylor Swift"
    assert {o.person_id for o in obs} == {"Q26876"}
    assert all(date(2025, 1, 1) <= o.date <= date(2025, 1, 31) for o in obs)
    assert sum(o.value for o in obs) > 0, "Taylor Swift should have nonzero January views"
