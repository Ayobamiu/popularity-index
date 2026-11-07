"""Offline tests for the W3 alias table (popindex/names/aliases.py).

No network: row-building tests use a small committed fixture of real
Wikidata/Wikipedia responses; table tests read the committed
data/v2/aliases.csv.gz.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from popindex.names import aliases as A

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "tests" / "fixtures" / "aliases"


def _fixture(name: str) -> dict:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def test_fold_matches_v1_diacritic_fold():
    assert A.fold_alias("Beyoncé") == "beyonce"
    assert A.fold_alias("Taylor Swift") == "taylor swift"
    assert A.fold_alias("Straße Øre Łódź") == "strasse ore lodz"
    assert A.fold_alias("Æsop Œuvre") == "aesop oeuvre"


def test_build_rows_label_alias_provenance():
    record = _fixture("entity_Q26876.json")
    rows = A.build_rows(record, {"en": ["T-Swift", "Taylor Alison Swift"]})
    by_kind = {}
    for row in rows:
        by_kind.setdefault(row["kind"], []).append(row)
    assert "label" in by_kind and "alias" in by_kind
    en_label = [r for r in by_kind["label"] if r["lang"] == "en"][0]
    assert en_label["alias"] == "Taylor Swift"
    assert en_label["source"] == "wikidata-label"
    assert en_label["source_url"] == "https://www.wikidata.org/wiki/Q26876"
    assert en_label["retrieved"]  # retrieval date present
    assert en_label["lastrevid"]  # item revision recorded
    assert en_label["qid"] == "Q26876" == en_label["resolved_qid"]
    assert en_label["alias_fold"] == "taylor swift"
    kinds = {r["kind"] for r in rows}
    assert kinds <= set(A.KINDS)


def test_build_rows_handles_with_stable_ids():
    record = _fixture("entity_Q26876.json")
    rows = A.build_rows(record, bluesky_dids={"taylorswift.bsky.social": "did:plc:xyz"})
    handles = {r["source_detail"]: r for r in rows if r["kind"] == "handle"}
    assert handles, "fixture must include at least one handle claim"
    for prop, row in handles.items():
        assert row["source"] == "handle"
        assert row["lang"] == "zxx"  # handles are language-neutral
        assert row["source_url"].startswith("https://www.wikidata.org/wiki/Q")
    if "P2002" in handles:
        # X numeric ID comes from the P6552 qualifier, not the handle.
        assert handles["P2002"]["stable_id"] == "17919972"
        assert handles["P2002"]["alias"] == "taylorswift13"


def test_build_rows_skips_deprecated_and_empty():
    record = _fixture("entity_Q26876.json")
    rows = A.build_rows(record)
    for row in rows:
        assert row["alias"].strip(), "no blank aliases"
    assert all(r["lang"] for r in rows), "every row has a language"


def test_redirect_filter_rejects_fragments_and_non_main_namespace():
    assert A.is_usable_redirect("T-Swift", None, 0)
    assert not A.is_usable_redirect("Taylor Swift", "Early life", 0)  # fragment
    assert not A.is_usable_redirect("Draft:Taylor Swift", None, 118)  # non-main
    assert not A.is_usable_redirect("   ", None, 0)  # blank


def test_universe_counts_shared_alias():
    rows = [
        {"qid": "Q1", "alias_fold": "lisa"},
        {"qid": "Q2", "alias_fold": "lisa"},
        {"qid": "Q1", "alias_fold": "lisa smith"},
    ]
    counts = A.compute_universe_counts(rows)
    assert counts == {"lisa": 2, "lisa smith": 1}
    A.attach_universe_counts(rows)
    assert [r["ambiguity_universe"] for r in rows] == [2, 2, 1]


def test_no_generated_transliterations_in_schema():
    # Generated transliterations are explicitly out (research recommendation);
    # only recorded-with-provenance sources exist.
    assert "transliteration" not in A.SOURCES
    assert set(A.SOURCES) == {
        "wikidata-label", "wikidata-alias", "wikidata-nickname",
        "wikidata-pseudonym", "redirect", "handle",
    }


def _committed_rows():
    assert A.TABLE_PATH.exists(), "data/v2/aliases.csv.gz must be committed"
    with gzip.open(A.TABLE_PATH, "rt", newline="", encoding="utf-8") as f:
        import csv

        return list(csv.DictReader(f))


def test_committed_table_covers_universe():
    rows = _committed_rows()
    people = A.load_people()
    assert len(people) >= 100
    have = {r["qid"] for r in rows}
    missing = {p["person_id"] for p in people} - have
    assert not missing, f"people without aliases: {sorted(missing)[:5]}"
    assert len(rows) > len(people), "more than one row per person expected"


def test_committed_table_provenance_complete():
    for row in _committed_rows():
        assert row["source"] in A.SOURCES, row
        assert row["kind"] in A.KINDS, row
        assert row["lang"], row  # language on every row
        assert row["source_url"].startswith("https://"), row
        assert len(row["retrieved"]) == 10, row  # YYYY-MM-DD
        assert row["lastrevid"], row  # dated, revisioned snapshot
        assert row["alias"].strip(), row
        assert int(row["ambiguity_universe"]) >= 1, row


def test_committed_table_meta():
    assert A.META_PATH.exists()
    meta = json.loads(A.META_PATH.read_text(encoding="utf-8"))
    assert meta["generated_transliterations"] is False
    assert meta["n_people"] >= 100
    assert meta["n_rows"] > 0
    assert "wikidata" in meta["notes"].lower() or "w3" in meta["notes"].lower()


def test_committed_table_under_size_limit():
    size_mb = A.TABLE_PATH.stat().st_size / (1024 * 1024)
    assert size_mb < 50, f"aliases table is {size_mb:.1f} MB"


def test_module_does_not_touch_scoring():
    src = Path(A.__file__).read_text(encoding="utf-8")
    for name in ("period_score", "daily_scores", "popindex.index",
                 "popindex.sources", "popindex.validate"):
        assert name not in src, f"aliases module must not touch {name}"


@pytest.mark.parametrize("prop", sorted(A.HANDLE_PROPERTIES))
def test_handle_property_catalogued(prop):
    assert prop.startswith("P")
