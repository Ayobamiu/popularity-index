"""W3 owner-approved changes (decisions/w3-names.md: "Q1 P (precision-first), Q2 0.7, Q3 yes, Q4 yes").

* Only policy P is reachable from scoring code (B, R, L are not approved for scores).
* Q3: Wikipedia redirect views count only for redirects passing the uniqueness rule C2,
  and the scored Wikipedia snapshot = main-article views + exactly those redirect views.
* Name-queried sources (GDELT, CC-News, Mastodon, HN, Bluesky) attribute through
  ``popindex/names/policy.py`` (METHOD.md, "W3 name matching"; some historical
  days remain v1 — see decisions/w3-context-sources.md).
"""

from __future__ import annotations

import csv
import gzip
import json
import re
import sys
from pathlib import Path

import pytest

from popindex import resolve
from popindex.names import policy
from popindex.resolve import AliasIndex, FoldInfo

ROOT = Path(__file__).resolve().parents[2]
SNAP = ROOT / "data" / "snapshots"
REDIRECTS = SNAP / "wikipedia_redirects.csv.gz"
# data/raw/ is gitignored (G-5); equality checks use the recorded fixture copy.
RAW = ROOT / "tests" / "fixtures" / "raw" / "wikipedia" / "redirects"
WIKI_RAW_FIX = ROOT / "tests" / "fixtures" / "raw" / "wikipedia"


def _index() -> AliasIndex:
    folds = {
        "t-swift": FoldInfo(("Q1",), ambiguity_global=None, enwiki_disambiguation=False),
        "swift": FoldInfo(("Q1", "Q2"), ambiguity_global=None, enwiki_disambiguation=False),
        "lisa": FoldInfo(("Q1",), ambiguity_global=None, enwiki_disambiguation=True),
        "taylor": FoldInfo(("Q1",), ambiguity_global=500, enwiki_disambiguation=False),
    }
    return AliasIndex(folds=folds, people={})


def _row(alias: str, qid: str = "Q1", kind: str = "redirect") -> dict:
    return {
        "qid": qid, "resolved_qid": qid, "alias": alias, "kind": kind,
        "source_url": f"https://en.wikipedia.org/wiki/{alias.replace(' ', '_')}",
    }


def test_only_policy_p_is_exposed_to_scoring():
    assert policy.APPROVED_POLICY == "P"
    src = (ROOT / "popindex" / "names" / "policy.py").read_text(encoding="utf-8")
    # No call into the resolver with an unapproved policy letter.
    assert not re.search(r"""resolve\.resolve\([^)]*["'](R|B)["']""", src)
    assert "prior_qid_and_weight" not in src


def test_attribute_never_returns_fractional_or_prior_hits():
    idx = _index()
    assert policy.attribute("T-Swift", "anything", idx) == "Q1"  # unique alias
    assert policy.attribute("Swift", "anything", idx) is None  # two QIDs, no context
    assert policy.attribute("Lisa", "no context here", idx) is None  # disambiguation page


def test_redirect_rule_c2():
    idx = _index()
    assert policy.redirect_counts(_row("T-Swift"), idx)  # one QID, no flags
    assert not policy.redirect_counts(_row("Swift"), idx)  # shared with another QID
    assert not policy.redirect_counts(_row("Lisa"), idx)  # enwiki disambiguation
    assert not policy.redirect_counts(_row("Taylor"), idx)  # ambiguity_global > 1
    assert not policy.redirect_counts(_row("Unknown"), idx)  # not in table
    assert not policy.redirect_counts(_row("T-Swift", kind="alias"), idx)  # not a redirect
    assert not policy.redirect_counts(_row("T-Swift", qid="Q2"), idx)  # belongs to someone else


def test_redirect_title_from_source_url():
    assert policy.redirect_title(
        {"source_url": "https://pt.wikipedia.org/wiki/El_Touro_Mi%C3%BAra"}
    ) == ("pt", "El_Touro_Miúra")
    assert policy.redirect_title({"source_url": "https://example.org/x"}) is None


def _read(path: Path) -> dict[tuple[str, str], int]:
    with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
        return {(r["person_id"], r["date"]): int(r["value"]) for r in csv.DictReader(f)}


def test_committed_redirect_views_are_exactly_the_c2_redirects():
    """Every cached title is a counted (C2) redirect of that person, and the
    committed redirect snapshot is exactly the sum of the cache."""
    counted, stats = policy.counted_redirects()
    assert stats["redirect_rows_excluded"] > 0  # the rule does exclude something
    totals: dict[tuple[str, str], int] = {}
    cached_people = sorted(p.name.split(".")[0] for p in RAW.glob("*.json.gz"))
    assert cached_people == sorted(counted)
    for qid in cached_people:
        with gzip.open(RAW / f"{qid}.json.gz", "rt", encoding="utf-8") as f:
            cache = json.load(f)
        assert set(cache) == {f"{lang}:{title}" for lang, title in counted[qid]}, qid
        for days in cache.values():
            for d, v in days.items():
                totals[(qid, d)] = totals.get((qid, d), 0) + v
    assert _read(REDIRECTS) == totals


@pytest.mark.parametrize("qid", ["Q26876", "Q33240", "Q76"])
def test_scored_wikipedia_snapshot_is_main_plus_redirects(qid, monkeypatch):
    """wikipedia.csv.gz = main-article views (raw cache, v1 recipe) + C2 redirect views."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import refresh_wikipedia as rw

    # Point the refresh script at the committed fixture subset (data/raw/ is gitignored).
    monkeypatch.setattr(rw, "RAW_DIR", WIKI_RAW_FIX)
    monkeypatch.setattr(rw, "SITELINK_DIR", WIKI_RAW_FIX / "sitelinks")
    monkeypatch.setattr(rw, "PAGEVIEW_DIR", WIKI_RAW_FIX / "pageviews")

    person = next(p for p in rw.load_people() if p["person_id"] == qid)
    sitelinks = rw.fetch_sitelinks([qid])
    main: dict[str, int] = {}
    for lang, title in rw.choose_languages(sitelinks.get(qid, {}), person["enwiki_title"]):
        for item in rw.fetch_pageviews(lang, title).get("items", []):
            ts = item["timestamp"]
            day = f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}"
            main[day] = main.get(day, 0) + int(item["views"])
    redirects = _read(REDIRECTS)
    snap = {k: v for k, v in _read(SNAP / "wikipedia.csv.gz").items() if k[0] == qid}
    assert len(snap) == 669
    for (pid, day), value in snap.items():
        assert value == main.get(day, 0) + redirects.get((pid, day), 0), (pid, day)
    assert any(redirects.get((qid, d)) for _, d in snap), "expected some redirect views"


def test_wikipedia_meta_documents_redirects():
    meta = json.loads((SNAP / "wikipedia.meta.json").read_text(encoding="utf-8"))
    assert "W3 redirects" in meta["notes"]
    rmeta = json.loads((SNAP / "wikipedia_redirects.meta.json").read_text(encoding="utf-8"))
    assert rmeta["window"] == meta["window"]
    assert rmeta["people_missing_from_cache"] == []
    assert rmeta["selection"]["redirect_rows_counted"] + rmeta["selection"]["redirect_rows_excluded"] \
        == rmeta["selection"]["redirect_rows"]


def test_p_parameters_still_pinned():
    """The 0.7 floor must not be met by retuning P (decision 'does not allow' 4)."""
    from tests.v2.test_resolver import EXPECTED_PARAMETERS_SHA256

    assert resolve.parameters_sha256(resolve.policy_parameters()) == EXPECTED_PARAMETERS_SHA256
