"""CLI / query ``--country`` and ``--region`` (W6 location lens)."""

from __future__ import annotations

import json
from datetime import date

import pytest

from popindex import queries
from popindex.__main__ import main
from popindex.geo import NOT_PUBLISHED


def test_scores_for_date_france_offline():
    scores = queries.scores_for_date(date(2026, 9, 15), region={"FR"})
    assert len(scores) > 10
    assert all(0.0 < s < 1.0 for s in scores.values())


def test_region_query_deterministic():
    day = date(2026, 9, 15)
    both = queries.scores_for_date(day, region={"FR", "DE"})
    assert both
    assert both == queries.scores_for_date(day, region={"FR", "DE"})
    assert queries.parse_region("FR,DE,IT") == {"FR", "DE", "IT"}


def test_not_published_country_errors():
    cn = next(iter(NOT_PUBLISHED))
    with pytest.raises(ValueError, match="no located reader data"):
        queries.scores_for_date(date(2026, 9, 15), region={cn})


def test_cli_rank_country(capsys):
    assert main(["rank", "--date", "2026-09-15", "--country", "FR", "--top", "5", "--format", "json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert len(rows) == 5
    assert rows[0]["rank"] == 1
    assert "person_id" in rows[0]


def test_cli_history_country(capsys):
    rc = main(
        [
            "history",
            "--person",
            "Q26876",
            "--from",
            "2026-09-15",
            "--to",
            "2026-09-17",
            "--country",
            "US",
            "--format",
            "json",
        ]
    )
    assert rc == 0
    rows = json.loads(capsys.readouterr().out)
    assert [r["date"] for r in rows] == ["2026-09-15", "2026-09-16", "2026-09-17"]


def test_cli_rejects_country_and_region(capsys):
    assert main(["rank", "--date", "2026-09-15", "--country", "FR", "--region", "DE,IT"]) == 2
    assert "only one" in capsys.readouterr().err.lower()


def test_cli_not_published(capsys):
    assert main(["rank", "--date", "2026-09-15", "--country", "CN", "--top", "5"]) == 2
    err = capsys.readouterr().err
    assert "no located" in err.lower() or "not-published" in err.lower()
