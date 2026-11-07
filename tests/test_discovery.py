"""Offline tests for the W1 discovery prototype (popindex/discovery, research data only).

All network calls go through `RecordedFetcher`, which serves small live
responses recorded by scripts/record_discovery_fixtures.py into
tests/fixtures/discovery/ (Yoruba + Hausa top lists for 2026-11-04, a Wikidata
count with a top-5 sample, two truncated GDELT GKG files for 2026-11-06). A
socket guard fails any real connection.
"""

from __future__ import annotations

import csv
import socket
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from popindex import discovery as dv
from popindex.__main__ import main

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "discovery"
WIKI_DAY, GKG_DAY = date(2026, 11, 4), date(2026, 11, 6)


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    def guard(*a, **k):
        raise AssertionError("network access in an offline test")

    monkeypatch.setattr(socket.socket, "connect", guard)


@pytest.fixture
def fetcher():
    return dv.RecordedFetcher(FIX)


def test_rules_registry_has_at_least_both_research_rules():
    assert {"wiki-top", "wikidata-humans"} <= set(dv.RULES)
    assert "gdelt-persons" in dv.RULES


def test_wiki_top_keeps_only_humans_and_matches_research_counts(fetcher):
    r = dv.wiki_top(WIKI_DAY, fetcher=fetcher, wikis=("yo", "ha", "xx-missing"))
    # research/v2/w1-universe.md table, 2026-11-04: ha 650 articles / 214 humans / last 4 views; yo 320 / 39 / 3.
    assert r.notes["per_wiki"]["ha"] == {"articles": 650, "humans": 214, "views_last_listed": 4}
    assert r.notes["per_wiki"]["yo"] == {"articles": 320, "humans": 39, "views_last_listed": 3}
    assert r.notes["skipped_wikis"] == ["xx-missing"]  # an unpublished list is skipped, not zero
    qids = [c.qid for c in r.candidates]
    assert len(qids) == len(set(qids)) == r.population
    assert all(q.startswith("Q") and c.count > 0 for q, c in zip(qids, r.candidates))
    assert [c.count for c in r.candidates] == sorted((c.count for c in r.candidates), reverse=True)
    assert {c.rule for c in r.candidates} == {"wiki-top"}


def test_wiki_top_sums_views_across_editions():
    day = date(2026, 1, 1)
    top = {"yo": [("Ada", 5), ("Lagos", 9)], "ha": [("Ada_L", 7)]}

    def fake(url, data=None, accept=""):
        import json, urllib.parse

        if "pageviews/top" in url:
            w = url.split("/top/")[1].split(".")[0]
            arts = [{"article": t, "views": v} for t, v in top[w]]
            return json.dumps({"items": [{"articles": arts}]}).encode()
        if url.endswith("/w/api.php"):
            titles = urllib.parse.parse_qs(data.decode())["titles"][0].split("|")
            ids = {"Ada": "Q1", "Lagos": "Q2", "Ada L": "Q1"}
            pages = {str(i): {"title": t, "pageprops": {"wikibase_item": ids[t]}} for i, t in enumerate(titles)}
            return json.dumps({"query": {"pages": pages}}).encode()
        assert url == dv.QLEVER
        return json.dumps({"results": {"bindings": [
            {"p": {"value": "http://www.wikidata.org/entity/Q1"}, "label": {"value": "Ada"}}]}}).encode()

    r = dv.wiki_top(day, fetcher=fake, wikis=("yo", "ha"))
    assert r.candidates == [dv.Candidate("Q1", "Ada", "wiki-top", 12)]  # Q2 (a city) is dropped


def test_wikidata_humans_counts_population_and_samples(fetcher):
    r = dv.wikidata_humans(WIKI_DAY, fetcher=fetcher, sample=5)
    assert r.population == 4_848_541  # recorded QLever count (research measured 4,848,524 earlier)
    assert len(r.candidates) == 5 and r.population > len(r.candidates)
    assert r.candidates[0].qid == "Q302" and r.candidates[0].count > 300
    assert all(c.rule == "wikidata-humans" for c in r.candidates)


def test_gdelt_persons_counts_articles_per_name(fetcher):
    r = dv.gdelt_persons(GKG_DAY, fetcher=fetcher, hours=(0, 2, 25), min_articles=1)
    assert r.notes["files"] == 2 and r.notes["missing_files"] == ["20261106250000"]
    assert r.notes["articles"] == 80
    assert r.population == r.notes["distinct_names"] == len(r.candidates)
    assert r.candidates[0].name == "donald trump" and r.candidates[0].count == 8
    assert all(c.qid == "" for c in r.candidates)  # unresolved names: W3 resolves them
    # the CSV threshold only drops rows; the population still counts every name
    r2 = dv.gdelt_persons(GKG_DAY, fetcher=fetcher, hours=(0, 2, 25), min_articles=2)
    assert r2.population == r.population and all(c.count >= 2 for c in r2.candidates)
    assert len(r2.candidates) < len(r.candidates)


def test_cli_writes_csv_with_required_columns_and_prints_counts(tmp_path, fetcher, monkeypatch, capsys):
    monkeypatch.setattr(dv, "http_fetch", fetcher)
    monkeypatch.setattr(dv, "DEFAULT_WIKIS", ("yo", "ha"))
    monkeypatch.setattr(dv.wiki_top, "__defaults__", (dv.http_fetch, ("yo", "ha")))
    rc = main(["discover", "--rule", "wiki-top", "--date", "2026-11-04", "--out-dir", str(tmp_path)])
    assert rc == 0
    path = tmp_path / "discovery-wiki-top-2026-11-04.csv"
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert list(rows[0]) == ["qid", "name", "rule", "count"]
    assert len(rows) == 253 and all(r["rule"] == "wiki-top" and int(r["count"]) > 0 for r in rows)
    out = capsys.readouterr().out
    assert "wiki-top\t2026-11-04\tcandidates_written=253\tpopulation=253" in out


def test_cli_rejects_unknown_rule(tmp_path):
    assert main(["discover", "--rule", "nope", "--date", "2026-11-04", "--out-dir", str(tmp_path)]) == 2
    assert not list(tmp_path.iterdir())


def test_discovery_is_not_used_by_scoring_or_the_universe():
    """Research data only: no scoring, source, update or validation module imports discovery."""
    for p in (ROOT / "popindex").rglob("*.py"):
        if "discovery" in p.parts or p.name == "__main__.py":
            continue
        assert "discovery" not in p.read_text(encoding="utf-8"), p
    code = "import sys, popindex.index, popindex.update, popindex.validate; print('popindex.discovery' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"
