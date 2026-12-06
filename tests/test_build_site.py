"""Freshness line and rank movement on the public page (scripts/build_site.py)."""

import importlib.util
from datetime import datetime, timezone
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "build_site", Path(__file__).resolve().parents[1] / "scripts" / "build_site.py")
bs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bs)


def run(day, start, end, scores_for):
    return {"date": day, "started_at": start, "finished_at": end, "offline": False,
            "scores": {"date": scores_for}}


RUNS = [
    run("2026-12-04", "2026-12-04T12:30:00+00:00", "2026-12-04T13:58:29+00:00", "2026-12-02"),
    run("2026-12-05", "2026-12-05T12:30:00+00:00", "2026-12-05T13:44:19+00:00", "2026-12-03"),
]


def test_first_published_is_the_first_run_that_output_the_day():
    runs = RUNS + [run("2026-12-06", "2026-12-06T12:30:00+00:00", "2026-12-06T12:50:00+00:00", "2026-12-03")]
    assert bs.first_published(runs, "2026-12-03") == datetime(2026, 12, 5, 13, 44, 19, tzinfo=timezone.utc)
    assert bs.first_published(runs, "2026-12-09") is None


def test_next_update_uses_next_scheduled_start_plus_slowest_recent_run():
    # Winter: 04:30 Pacific = 12:30 UTC; slowest run 1h28m29s -> 13:58:29, rounded up to 14:00.
    after = datetime(2026, 12, 5, 13, 44, tzinfo=timezone.utc)
    assert bs.next_update(after, RUNS) == datetime(2026, 12, 6, 14, 0, tzinfo=timezone.utc)
    # Before the day's start time, the same day's run is next.
    early = datetime(2026, 12, 5, 9, 0, tzinfo=timezone.utc)
    assert bs.next_update(early, RUNS) == datetime(2026, 12, 5, 14, 0, tzinfo=timezone.utc)


def test_next_update_follows_daylight_saving_time():
    # Summer: 04:30 Pacific = 11:30 UTC.
    after = datetime(2026, 7, 1, 20, 0, tzinfo=timezone.utc)
    assert bs.next_update(after, RUNS) == datetime(2026, 7, 2, 13, 0, tzinfo=timezone.utc)


def test_move_labels():
    assert bs.move(3, 5) == "&#9650;&thinsp;2"
    assert bs.move(5, 3) == "&#9660;&thinsp;2"
    assert bs.move(4, 4) == "&ndash;"
    assert bs.move(4, None) == "new"
