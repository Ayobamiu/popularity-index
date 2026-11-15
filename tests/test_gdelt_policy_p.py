"""GDELT under owner-approved policy P (decisions/w3-names.md, decisions/w3-context-gdelt.md).

Offline: fixture GKG rows + the committed W3 alias table. Names match only as whole PERSONS
entries; ambiguous aliases need exactly one candidate's fixed context term in the row's
PERSONS + ORGANIZATIONS; each row counts once per person; P's parameters are unchanged.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from popindex import resolve
from popindex.names import policy
from popindex.sources import gdelt_gkg
from tests.redteam._alias import gdelt_match_p, write_gkg_zip

ROOT = Path(__file__).resolve().parents[1]
LISA, DRAKE, TRUMP, SWIFT = "Q26707663", "Q33240", "Q22686", "Q26876"
# P's pinned parameter hash (same value research/v2/results/w3-resolver-eval.json records).
EVAL_JSON = ROOT / "research" / "v2" / "results" / "w3-resolver-eval.json"


@lru_cache(maxsize=1)
def index() -> resolve.AliasIndex:
    return resolve.load_alias_index()


def test_lisa_and_drake_are_ambiguous_in_committed_table():
    # Preconditions for the tests below (C2: enwiki disambiguation page / many namesakes).
    assert index().candidates("Lisa") == (LISA,) and not index().is_unique("Lisa")
    assert index().candidates("Drake") == (DRAKE,) and not index().is_unique("Drake")
    assert index().is_unique("Taylor Swift") and index().is_unique("Lalisa Manobal")


def test_ambiguous_alias_without_context_term_gets_zero(tmp_path):
    z = write_gkg_zip(tmp_path / "d.zip", [
        ("lisa", 5, "senate"),
        ("lisa;john smith", 2, ""),
        ("drake", 3, "toronto police"),   # "toronto" is no fixed term of Drake's
    ])
    got = gdelt_match_p(z)
    assert got.get(LISA, 0) == 0 and got.get(DRAKE, 0) == 0


def test_ambiguous_alias_counts_with_exactly_one_context_term(tmp_path):
    z = write_gkg_zip(tmp_path / "d.zip", [
        ("lisa", 4, "universal music group"),   # Lisa's field word "music"
        ("drake", 6, "republic records;music canada"),
    ])
    got = gdelt_match_p(z)
    assert got[LISA] == 4
    assert got[DRAKE] == 6


def test_substring_of_longer_entry_gets_zero(tmp_path):
    z = write_gkg_zip(tmp_path / "d.zip", [
        ("lisa murkowski", 7, "universal music group"),   # namesake, even with a context term
        ("lisa kudrow", 3, ""),
        ("drake bell", 4, "nickelodeon"),
        ("uhuru kenyatta", 3, ""),          # contains "enya"
        ("tiwa adeleke", 5, ""),            # contains "adele"
        ("nikolai aleksiev", 2, ""),        # contains "ksi"
        ("donald trump jr;eric trump", 11, ""),
    ])
    assert gdelt_match_p(z) == {}


def test_unique_full_name_counts_directly_and_once_per_row(tmp_path):
    z = write_gkg_zip(tmp_path / "d.zip", [
        ("taylor swift;travis kelce", 9, ""),
        ("lalisa manobal;lisa", 2, ""),                # unique alias; Lisa counted once
        ("donald trump;donald trump;donald j trump", 3, ""),   # repeats count once
    ])
    got = gdelt_match_p(z)
    assert got[SWIFT] == 9
    assert got[LISA] == 2
    assert got[TRUMP] == 3


def test_attribute_document_is_source_agnostic_and_once_per_person():
    ix = index()
    assert policy.attribute_document(["Lisa"], "a senate vote", ix) == frozenset()
    assert policy.attribute_document(["Lisa"], "her new album", ix) == {LISA}
    assert policy.attribute_document(["Lalisa Manobal", "Lisa"], "", ix) == {LISA}
    assert policy.attribute_document(["unknown person"], "music", ix) == frozenset()


def test_entries_fold_and_split_whole_entries():
    assert gdelt_kg_entries("Lisa; Beyoncé ;;lisa") == ["lisa", "beyonce"]


def gdelt_kg_entries(s: str) -> list[str]:
    return gdelt_gkg.entries(s)


def test_p_parameters_unchanged():
    pinned = json.loads(EVAL_JSON.read_text())
    got = resolve.parameters_sha256(resolve.policy_parameters())
    assert got == _find_sha(pinned), "P's pinned parameters must not change"


def _find_sha(obj):
    if isinstance(obj, dict):
        if "parameters_sha256" in obj:
            return obj["parameters_sha256"]
        for v in obj.values():
            r = _find_sha(v)
            if r:
                return r
    return None
