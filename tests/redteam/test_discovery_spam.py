"""Red team R2 / A4: discovery spam into the candidate universe.

Attack surface: the W1 discovery prototype (`popindex/discovery/`, research data
only) and the entry rules in `research/v2/w1-universe.md`. The attacker wants
fake or minor people admitted as candidates cheaply, or the universe flooded so
downstream percentiles shift. All fixtures here are synthetic and offline: small
fakes shaped like the real feeds (Wikimedia top lists, GKG zips, QLever SPARQL).
No live platform is touched.

MEASURED current behaviour (this test documents it; nothing here claims safety):

* `wiki-top`: any human (P31=Q5) ON a published top-1000 list is admitted with
  count = summed views. Discovery applies no minimum-views filter of its own, so
  the only bar is Wikimedia's per-wiki top-1000 cutoff. Measured live bars
  (`research/v2/w1-discovery-results.md`, 2026-11-05): yo 2 views, ha 4, sw 5,
  bn 29, ..., de 952, ja 1422, en 8489. A stub article needs bar+1 views on the
  cheapest wiki -- about 3 page loads -- to enter. 200 flood entries are all
  admitted; admission scales linearly with no rate limit in discovery code.
* `gdelt-persons`: any lower-cased V1PERSONS string in >=1 sampled article joins
  the population; >=2 (the CSV default) is written out. Cost of a CSV row: the
  name in 2 articles on any GDELT-monitored outlet. No human check, no QID, and
  non-person strings ("los angeles") are admitted as candidates.
* `wikidata-humans`: the COUNT gate admits any P31=Q5 item with >=1 Wikipedia
  sitelink in principle (pinned on the query text -- the population just echoes
  the endpoint's COUNT binding, and no offline fake can genuinely move that
  number, so no N->N+1 delta is asserted). A 1-sitelink stub misses the
  top-by-sitelinks sample: the stub is placed FIRST ahead of the committed
  live top-N rows; discovery's real sample query (ORDER BY DESC(?s) LIMIT)
  excludes it; stripping ORDER BY from that same discovery query against the
  same table admits it -- so only the ORDER BY decides the cut, not
  hand-placement. The live sample's minimum sitelink count is read from the
  committed CSV (`discovery-wikidata-humans-2026-11-05.csv`), not hard-coded
  against synthetic rows. A bare Wikidata item with no sitelink does NOT
  qualify -- pinned by asserting on the COUNT query text. The `--date` is a
  retrieval label only (same query any day).

Downstream impact (scored, not re-measured here): under v1 within-universe
percentiles, 10 junk entries split a tied pair by 0.18
(`research/v2/w1-universe.md`, `research/scripts/w1_iia_toy.py`), so admitted
spam becomes score spam until the owner picks Q2. No defence is implemented:
discovery is research-only and the owner decides the entry rule (ROADMAP W1).
Recommended cutoff-free defence: fixed reference-pool scoring plus smooth
corroboration metadata -- see `redteam/round2/discovery-spam.md`.
"""

from __future__ import annotations

import csv
import io
import json
import re
import socket
import urllib.parse
import zipfile
from datetime import date
from pathlib import Path

import pytest

from popindex import discovery as dv

DAY = date(2026, 11, 4)
SPAM_TITLE = "Zzx Spamson"
SPAM_QID = "Q999999001"
# Committed live sample from the W1 discovery run (research data only).
LIVE_WIKIDATA_CSV = (
    Path(__file__).resolve().parents[2]
    / "research/v2/data/discovery-wikidata-humans-2026-11-05.csv"
)
# Obviously-synthetic COUNT binding used wherever the test only cares that
# discovery echoes the endpoint number (not a real population figure).
FAKE_POPULATION = 42


# ------------------------------------------------------------------ fakes


def _wiki_fake(articles, humans):
    """Synthetic Wikimedia top list + pageprops + P31=Q5 check.

    articles: [(title, views)] served as the wiki's whole top list.
    humans: {title: (qid, label)}; titles missing here are non-humans.
    """

    def fake(url, data=None, accept=""):
        if "pageviews/top" in url:
            arts = [{"article": t.replace(" ", "_"), "views": v} for t, v in articles]
            return json.dumps({"items": [{"articles": arts}]}).encode()
        if url.endswith("/w/api.php"):
            titles = urllib.parse.parse_qs(data.decode())["titles"][0].split("|")
            pages = {}
            for i, t in enumerate(titles):
                qid = humans[t][0] if t in humans else "Q%d" % (700000000 + i)
                pages[str(i)] = {"title": t, "pageprops": {"wikibase_item": qid}}
            return json.dumps({"query": {"pages": pages}}).encode()
        assert url == dv.QLEVER
        req = urllib.parse.unquote_plus(data.decode())
        assert "wdt:P31 wd:Q5" in req  # discovery asks for humans only
        return json.dumps({"results": {"bindings": [
            {"p": {"value": "http://www.wikidata.org/entity/" + q},
             "label": {"value": label}} for q, label in humans.values()]}}).encode()

    return fake


def _gdelt_fake(names_per_article):
    """Synthetic GKG zip: one article row per entry, col 11 = V1PERSONS."""
    lines = ["\t".join(["f%d" % j for j in range(11)] + [";".join(names), "x"])
             for names in names_per_article]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("synthetic.gkg.csv", "\n".join(lines) + "\n")
    blob = buf.getvalue()

    def fake(url, data=None, accept=""):
        assert url.endswith(".zip"), url
        return blob

    return fake


def _wikidata_fake(total, sample_rows):
    queries = []

    def fake(url, data=None, accept=""):
        assert url == dv.QLEVER
        q = urllib.parse.unquote_plus(data.decode())
        queries.append(q)
        if "COUNT" in q:
            return json.dumps({"results": {"bindings": [{"n": {"value": str(total)}}]}}).encode()
        return json.dumps({"results": {"bindings": sample_rows}}).encode()

    fake.queries = queries
    return fake


def _sample_row(i, sitelinks):
    return {"p": {"value": "http://www.wikidata.org/entity/Q%d" % i},
            "s": {"value": str(sitelinks)}, "label": {"value": "Famous %d" % i}}


def _live_wikidata_top_rows(n):
    """First n rows of the committed live top-by-sitelinks sample CSV."""
    rows = list(csv.DictReader(LIVE_WIKIDATA_CSV.open(encoding="utf-8")))
    assert len(rows) >= n, "committed live wikidata sample CSV is shorter than expected"
    return [{"p": {"value": "http://www.wikidata.org/entity/" + r["qid"]},
             "s": {"value": r["count"]}, "label": {"value": r["name"]}} for r in rows[:n]]


def _spam_stub_row():
    return {"p": {"value": "http://www.wikidata.org/entity/" + SPAM_QID},
            "s": {"value": "1"}, "label": {"value": SPAM_TITLE}}


def _wikidata_table_fake(total, table_rows):
    """QLever fake with endpoint semantics for the sample query.

    The sample answer honours discovery's OWN query clauses against a fixed
    table of rows, the way the SPARQL endpoint would: it sorts by sitelinks
    descending ONLY when the query text contains ORDER BY DESC(?s), then takes
    the query's LIMIT rows in that order (insertion order when no ORDER BY is
    present). So whether the stub lands in the top sample is decided by
    discovery's query, not by hand-placing rows. COUNT still echoes `total`
    (an endpoint number no offline fake can genuinely move; not asserted on
    for admission).
    """
    queries = []

    def fake(url, data=None, accept=""):
        assert url == dv.QLEVER
        q = urllib.parse.unquote_plus(data.decode())
        queries.append(q)
        if "COUNT" in q:
            return json.dumps({"results": {"bindings": [{"n": {"value": str(total)}}]}}).encode()
        m = re.search(r"LIMIT (\d+)", q)
        limit = int(m.group(1)) if m else len(table_rows)
        if "ORDER BY DESC(?s)" in q:
            ranked = sorted(table_rows, key=lambda b: -int(b["s"]["value"]))
        else:
            ranked = list(table_rows)
        return json.dumps({"results": {"bindings": ranked[:limit]}}).encode()

    fake.queries = queries
    return fake


def _bindings_for_query(fake, query):
    """Drive a table fake with an arbitrary SPARQL body; return sample bindings."""
    body = urllib.parse.urlencode({"query": query}).encode()
    return json.loads(fake(dv.QLEVER, data=body))["results"]["bindings"]


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    def guard(*a, **k):
        raise AssertionError("network access in an offline test")

    monkeypatch.setattr(socket.socket, "connect", guard)


# ------------------------------------------------------- wiki-top: bot push


def test_wiki_top_spam_stub_just_above_small_wiki_bar_is_admitted():
    # A yo-shaped top list whose last real entry has 3 views (live: yo ended at
    # 3 views on 11-04, 2 on 11-05). The spam stub at 4 views would displace it.
    articles = [("Real Person %d" % i, 500 - i) for i in range(20)]
    articles.append((SPAM_TITLE, 4))
    articles += [("Filler %d" % i, 3) for i in range(5)]
    fake = _wiki_fake(articles, {SPAM_TITLE: (SPAM_QID, SPAM_TITLE)})
    r = dv.wiki_top(DAY, fetcher=fake, wikis=("yo",))
    assert r.notes["per_wiki"]["yo"]["views_last_listed"] == 3
    got = [c for c in r.candidates if c.qid == SPAM_QID]
    assert len(got) == 1 and got[0].count == 4  # admitted at bar + 1 views
    assert r.population == 1


def test_wiki_top_applies_no_minimum_views_filter_of_its_own():
    # Even a 1-view list entry is admitted: the top-1000 cutoff (Wikimedia's,
    # per wiki) is the only bar. Discovery adds nothing on top.
    fake = _wiki_fake([(SPAM_TITLE, 1)], {SPAM_TITLE: (SPAM_QID, SPAM_TITLE)})
    r = dv.wiki_top(DAY, fetcher=fake, wikis=("yo",))
    assert r.candidates == [dv.Candidate(SPAM_QID, SPAM_TITLE, "wiki-top", 1)]


def test_wiki_top_flood_two_hundred_spam_entries_all_admitted():
    arts = [("Spam Person %04d" % i, 10 + i) for i in range(200)]
    humans = {t: ("Q%d" % (800000000 + i), t) for i, (t, _) in enumerate(arts)}
    r = dv.wiki_top(DAY, fetcher=_wiki_fake(arts, humans), wikis=("yo",))
    assert r.population == 200 == len(r.candidates)  # linear, no rate limit


def test_wiki_top_drops_non_human_spam_but_that_is_the_only_content_check():
    arts = [(SPAM_TITLE, 50), ("Spam Cola Drink", 60)]
    fake = _wiki_fake(arts, {SPAM_TITLE: (SPAM_QID, SPAM_TITLE)})
    r = dv.wiki_top(DAY, fetcher=fake, wikis=("yo",))
    assert [c.qid for c in r.candidates] == [SPAM_QID]  # the drink is dropped ...
    # ... but anything marked P31=Q5 sails through: no notability, age, or
    # persistence check exists in discovery code.


# ------------------------------------------------------- gdelt: name-stuffing


def _gdelt_corpus(spam_articles):
    base = [["donald trump", "someone else"]] * 20
    return _gdelt_fake(base + [["Zzx Spamson Iii"]] * spam_articles)


def test_gdelt_two_planted_articles_put_spam_in_the_csv():
    r = dv.gdelt_persons(DAY, fetcher=_gdelt_corpus(2), hours=(0,), min_articles=2)
    got = [c for c in r.candidates if c.name == "zzx spamson iii"]
    assert len(got) == 1 and got[0].count == 2 and got[0].qid == ""
    r0 = dv.gdelt_persons(DAY, fetcher=_gdelt_corpus(0), hours=(0,), min_articles=2)
    assert not [c for c in r0.candidates if c.name == "zzx spamson iii"]
    assert r.population == r0.population + 1  # one planted name, one new entrant


def test_gdelt_one_planted_article_enters_population_but_not_csv():
    r = dv.gdelt_persons(DAY, fetcher=_gdelt_corpus(1), hours=(0,), min_articles=2)
    assert not [c for c in r.candidates if c.name == "zzx spamson iii"]
    assert r.population == 3  # donald trump, someone else, + the spam name
    r1 = dv.gdelt_persons(DAY, fetcher=_gdelt_corpus(1), hours=(0,), min_articles=1)
    assert [c for c in r1.candidates if c.name == "zzx spamson iii"]


def test_gdelt_admits_non_person_strings_as_candidates():
    fake = _gdelt_fake([["los angeles"]] * 3 + [["donald trump"]] * 3)
    r = dv.gdelt_persons(DAY, fetcher=fake, hours=(0,), min_articles=2)
    noise = [c for c in r.candidates if c.name == "los angeles"]
    assert len(noise) == 1 and noise[0].count == 3  # no human check at all


# ------------------------------------------------- wikidata: stub entries


def test_wikidata_one_sitelink_stub_misses_top_sample():
    # Stub FIRST ahead of the committed live top-N. Placement alone cannot
    # drop it: stripping ORDER BY from discovery's OWN sample query against
    # the same table admits the stub; only DESC(?s) before LIMIT excludes it.
    n = 5
    table = [_spam_stub_row()] + _live_wikidata_top_rows(n)
    assert table[0]["p"]["value"].endswith(SPAM_QID)
    assert int(table[0]["s"]["value"]) == 1

    fake = _wikidata_table_fake(FAKE_POPULATION, table)
    r = dv.wikidata_humans(DAY, fetcher=fake, sample=n)
    sample_body = next(q for q in fake.queries if "COUNT" not in q)
    assert "ORDER BY DESC(?s)" in sample_body
    assert "LIMIT %d" % n in sample_body
    assert len(r.candidates) == n
    assert SPAM_QID not in [c.qid for c in r.candidates]
    # Every admitted row outranks the stub on sitelinks (mechanism of the cut).
    assert all(c.count > 1 for c in r.candidates)

    # Counterfactual on discovery's real sample SPARQL with ORDER BY removed:
    # same fake, same table, insertion-order LIMIT -> stub IS admitted.
    q_param = urllib.parse.parse_qs(sample_body)["query"][0]
    assert "ORDER BY DESC(?s)" in q_param
    stripped = q_param.replace("ORDER BY DESC(?s)", "", 1)
    assert "ORDER BY" not in stripped
    bare = _bindings_for_query(fake, stripped)
    assert "ORDER BY DESC(?s)" not in fake.queries[-1]
    assert len(bare) == n
    assert any(b["p"]["value"].endswith(SPAM_QID) for b in bare)


def test_wikidata_live_committed_sample_sits_above_one_sitelink():
    # Live floor, measured from the committed CSV (not hard-coded against
    # synthetic rows): every row of the 2026-11-05 top-by-sitelinks sample
    # has strictly more than 1 sitelink, so a 1-sitelink stub sits below it.
    # min == 113 is the measured floor of that committed sample (994 rows).
    counts = [int(r["count"]) for r in csv.DictReader(LIVE_WIKIDATA_CSV.open(encoding="utf-8"))]
    assert counts, "committed live wikidata sample CSV is missing or empty"
    assert len(counts) == 994
    assert min(counts) == 113
    assert min(counts) > 1


def test_wikidata_sample_query_orders_by_sitelinks_desc_with_limit():
    # The mechanism behind the miss above, pinned on the query text discovery
    # sends: top-by-sitelinks with an explicit LIMIT. A 1-sitelink stub can
    # only enter the sample by outranking LIMIT rows above it.
    fake = _wikidata_fake(FAKE_POPULATION, [_sample_row(1, 10)])
    dv.wikidata_humans(DAY, fetcher=fake, sample=5)
    sample_q = next(q for q in fake.queries if "COUNT" not in q)
    assert "wdt:P31 wd:Q5" in sample_q
    assert "wikibase:sitelinks ?s" in sample_q
    assert "ORDER BY DESC(?s)" in sample_q
    assert "LIMIT 5" in sample_q


def test_wikidata_population_echoes_endpoint_count_without_proving_admission():
    # Honesty pin: population is whatever COUNT binding the endpoint returns.
    # It cannot measure admission offline, so the suite asserts nothing about
    # stub admission from it -- only that discovery passes the number through.
    # FAKE_POPULATION is deliberately not a real census figure.
    r = dv.wikidata_humans(DAY, fetcher=_wikidata_fake(FAKE_POPULATION, [_sample_row(1, 10)]), sample=1)
    assert r.population == FAKE_POPULATION


def test_wikidata_bare_item_without_article_does_not_qualify():
    # The COUNT query itself is the gate: P31=Q5 AND a Wikipedia sitelink.
    # A free one-edit Wikidata item with no article is excluded by construction.
    fake = _wikidata_fake(FAKE_POPULATION, [_sample_row(1, 10)])
    dv.wikidata_humans(DAY, fetcher=fake, sample=1)
    count_q = next(q for q in fake.queries if "COUNT" in q)
    assert "wdt:P31 wd:Q5" in count_q
    assert 'wikibase:wikiGroup "wikipedia"' in count_q


def test_wikidata_day_is_a_retrieval_label_only():
    sample = _live_wikidata_top_rows(5)
    f1, f2 = _wikidata_fake(FAKE_POPULATION, sample), _wikidata_fake(FAKE_POPULATION, sample)
    dv.wikidata_humans(date(2026, 11, 4), fetcher=f1, sample=5)
    dv.wikidata_humans(date(2026, 11, 5), fetcher=f2, sample=5)
    assert f1.queries == f2.queries  # backdating buys nothing
