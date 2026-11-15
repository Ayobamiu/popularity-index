"""W6 research queries on committed snapshots (offline, deterministic)."""

import csv
import io
import json
from datetime import date

import pytest

from popindex import queries
from popindex.__main__ import main
from popindex.index import daily_scores, period_score, rank


def test_month_query_equals_from_to_over_the_month():
    via_month = queries.scores_for_month("2026-09")
    via_range = queries.scores_for_period(date(2026, 9, 1), date(2026, 9, 30))
    assert via_month == via_range
    # ... and both equal period_score called directly on the same window.
    direct = period_score(queries.load_observations(date(2026, 9, 1), date(2026, 9, 30)),
                          date(2026, 9, 1), date(2026, 9, 30))
    assert via_month == direct
    assert len(via_month) > 100


def test_date_query_matches_daily_scores():
    day = date(2026, 9, 15)
    got = queries.scores_for_date(day)
    daily = daily_scores(queries.load_observations(day, day))
    assert got == {p: days[day] for p, days in daily.items() if day in days}
    assert len(got) > 100


def test_person_lookup():
    people = queries.load_people()
    assert queries.resolve_person("Q26876", people) == "Q26876"  # QID
    assert queries.resolve_person("Taylor Swift", people) == "Q26876"  # exact name
    assert queries.resolve_person("taylor swift", people) == "Q26876"  # case-insensitive
    with pytest.raises(ValueError):
        queries.resolve_person("Nobody McNobody", people)


def test_person_row_rank_matches_ranking():
    people = queries.load_people()
    scores = queries.scores_for_month("2026-09")
    row = queries.person_row(scores, "Q26876", people)
    assert row["person"] == "Taylor Swift"
    assert row["score"] == scores["Q26876"]
    assert row["rank"] == rank(scores).index("Q26876") + 1
    missing = queries.person_row(scores, "Q0", people)
    assert (missing["score"], missing["rank"]) == (0.0, None)


def test_history_series_matches_daily_scores():
    pid, start, end = "Q26876", date(2026, 9, 1), date(2026, 9, 7)
    rows = queries.history_series(pid, start, end)
    assert [r["date"] for r in rows] == [f"2026-09-0{d}" for d in range(1, 8)]
    assert all(r["person_id"] == pid for r in rows)
    daily = daily_scores(queries.load_observations(start, end)).get(pid, {})
    assert [r["score"] for r in rows] == [daily.get(start.replace(day=d), 0.0) for d in range(1, 8)]


def _csv_back(text):
    return list(csv.DictReader(io.StringIO(text)))


def test_csv_json_round_trip():
    people = queries.load_people()
    rows = queries.ranked_rows(queries.scores_for_month("2026-09"), people, top=5)
    assert json.loads(queries.to_json(rows)) == rows
    back = _csv_back(queries.to_csv(rows, queries.RANK_FIELDS))
    assert [r["person_id"] for r in back] == [r["person_id"] for r in rows]
    assert [float(r["score"]) for r in back] == [r["score"] for r in rows]
    assert [int(r["rank"]) for r in back] == [r["rank"] for r in rows]

    hist = queries.history_series("Q26876", date(2026, 9, 1), date(2026, 9, 3))
    assert json.loads(queries.to_json(hist)) == hist
    back = _csv_back(queries.to_csv(hist, queries.HISTORY_FIELDS))
    assert [r["date"] for r in back] == [r["date"] for r in hist]
    assert [float(r["score"]) for r in back] == [r["score"] for r in hist]


def test_cli_month_csv_and_out(tmp_path, capsys):
    out = tmp_path / "sept.csv"
    assert main(["rank", "--month", "2026-09", "--top", "5", "--out", str(out)]) == 0
    assert [r["person_id"] for r in _csv_back(out.read_text())] != []
    capsys.readouterr()
    assert main(["rank", "--month", "2026-09", "--top", "5", "--format", "csv"]) == 0
    assert capsys.readouterr().out.splitlines()[0] == "person,person_id,score,rank"


def test_cli_person_and_history(capsys):
    assert main(["rank", "--month", "2026-09", "--person", "Taylor Swift", "--format", "json"]) == 0
    (row,) = json.loads(capsys.readouterr().out)
    assert row["person"] == "Taylor Swift" and row["rank"] >= 1
    assert main(["history", "--person", "Q26876", "--from", "2026-09-01",
                 "--to", "2026-09-03", "--format", "json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [r["date"] for r in rows] == ["2026-09-01", "2026-09-02", "2026-09-03"]


def test_cli_rejects_bad_selectors(capsys):
    assert main(["rank", "--date", "2026-09-15", "--month", "2026-09"]) == 2
    assert main(["rank", "--from", "2026-09-01"]) == 2
    assert main(["rank", "--month", "2026-9"]) == 2
    assert main(["rank", "--month", "2026-09", "--person", "Nobody McNobody"]) == 2
