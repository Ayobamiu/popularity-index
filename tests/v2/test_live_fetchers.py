"""Live daily fetchers: Wikipedia dump scan, GDELT day file, HN item matching.

Offline: every network call is replaced by a local fake.
"""

from __future__ import annotations

import bz2
import csv
import gzip
import json
from datetime import date
from pathlib import Path

from popindex.names import policy
from popindex.sources import hackernews as hn
from popindex.sources import wikipedia as wp
from popindex.sources.gdelt import GdeltSource

DUMP_LINES = [
    "aa.wikibooks Foo null desktop 9 A9",
    "de.wikipedia Taylor_Swift 1 desktop 5 A5",
    "en.wikipedia Taylor_Swift null mobile-app 89 K89",
    "en.wikipedia Taylor_Swift 5422144 desktop 2441 A2441",
    "en.wikipedia Taylor_Swift 5422144 mobile-web 7186 A7186",
    "en.wikipedia Taylor_Swift_discography 7 desktop 50 A50",  # longer title: not a match
    "en.wikipedia Taylor_Swift mobile-web 3 C3",  # 5-column row (no page id field; readme)
    "en.wikipedia Tay_Tay 9 desktop 4 A4",  # counted redirect
]


def _titles(tmp: Path) -> Path:
    path = tmp / "titles.csv.gz"
    with gzip.open(path, "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["qid", "lang", "title", "kind"])
        w.writerow(["Q26876", "en", "Taylor_Swift", "article"])
        w.writerow(["Q26876", "de", "Taylor_Swift", "article"])
        w.writerow(["Q26876", "en", "Tay_Tay", "redirect"])
    return path


def _fake_dump(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(bz2.compress(("\n".join(DUMP_LINES) + "\n").encode()))


def test_wikipedia_scan_sums_access_methods_and_redirects(tmp_path):
    src = wp.WikipediaSource(cache_dir=tmp_path, titles_path=_titles(tmp_path),
                             today=lambda: date(2026, 11, 30), fetch_dump=_fake_dump,
                             directory=tmp_path, use_v2=False)
    obs = src.fetch_latest(None, date(2026, 11, 28), date(2026, 11, 28))
    assert [(o.person_id, o.value) for o in obs] == [("Q26876", 89 + 2441 + 7186 + 3 + 5 + 4)]


def test_wikipedia_extract_is_cached_and_deterministic(tmp_path):
    calls = []

    def fetch(url, dest):
        calls.append(url)
        _fake_dump(url, dest)

    kw = dict(cache_dir=tmp_path, titles_path=_titles(tmp_path), today=lambda: date(2026, 11, 30),
              fetch_dump=fetch, directory=tmp_path, use_v2=False)
    a = wp.WikipediaSource(**kw).extract(date(2026, 11, 28))
    b = wp.WikipediaSource(**kw).extract(date(2026, 11, 28))
    assert a == b and len(calls) == 1
    assert a["url"].endswith("/2026/2026-11/pageviews-20261128-user.bz2")
    assert len(a["sha256"]) == 64


def test_wikipedia_old_dumps_are_pruned(tmp_path):
    src = wp.WikipediaSource(cache_dir=tmp_path, titles_path=_titles(tmp_path),
                             today=lambda: date(2026, 11, 30), fetch_dump=_fake_dump,
                             directory=tmp_path, use_v2=False)
    old = tmp_path / "wikipedia-dumps" / "pageviews-20261101-user.bz2"
    _fake_dump("", old)
    src.extract(date(2026, 11, 28))
    assert not old.exists()
    assert (tmp_path / "wikipedia-dumps" / "pageviews-20261128-user.bz2").exists()


def test_gdelt_missing_day_yields_no_rows(tmp_path):
    def missing(url, dest):
        raise FileNotFoundError(url)

    src = GdeltSource(cache_dir=tmp_path, today=lambda: date(2026, 11, 30),
                      fetch_file=missing, directory=tmp_path, use_v2=False)
    assert src.fetch_latest(["Q1"], date(2026, 11, 28), date(2026, 11, 28)) == []


def test_hn_matcher_whole_words_across_fields():
    index = policy.load_index()
    m = hn.Matcher({"Q7407093": "Sam Altman"}, index)
    assert m.match({"comment_text": "I think <i>Sam Altman</i>&#x27;s plan"}) == {"Q7407093"}
    assert m.match({"url": "https://x.com/sam-altman-interview"}) == {"Q7407093"}
    assert m.match({"title": "Samaltman"}) == set()
    assert m.match({"title": "Sam", "comment_text": "Altman"}) == set()  # not across fields


def test_hn_day_items_splits_full_windows():
    calls = []

    def get(url):
        calls.append(url)
        a = int(url.split("created_at_i>=")[1].split(",")[0])
        b = int(url.split("created_at_i<")[1].split("&")[0])
        n = 1500 if b - a == 3600 else 700
        return {"nbHits": n, "hits": [{"objectID": str(a + i)} for i in range(min(n, 1000))]}

    items, n_req = hn.day_items(date(2026, 11, 28), get)
    assert n_req == 24 * 3  # every full hour split once into two halves
    assert len(items) == len({i["objectID"] for i in items})


def test_wikipedia_unpublished_day_is_a_gap(tmp_path):
    # Wikimedia publishes day D's dump during D+1: a 404 is "not yet", not a crash.
    def missing(url, dest):
        raise FileNotFoundError(url)

    src = wp.WikipediaSource(cache_dir=tmp_path, titles_path=_titles(tmp_path),
                             today=lambda: date(2026, 12, 1), fetch_dump=missing,
                             directory=tmp_path, use_v2=False)
    assert src.extract(date(2026, 11, 30)) is None
    assert src.fetch_latest(None, date(2026, 11, 30), date(2026, 11, 30)) == []


def test_extract_caches_never_share_the_updaters_per_day_files(tmp_path):
    # The updater keeps <cache>/<source name>/<day>.json; a fetcher that saved its
    # own results there would have them overwritten and redo the day every run.
    from popindex import update
    from popindex.sources import bluesky, gdelt, hackernews

    day = date(2026, 11, 28)
    src = wp.WikipediaSource(cache_dir=tmp_path, titles_path=_titles(tmp_path),
                             today=lambda: date(2026, 11, 30), fetch_dump=_fake_dump,
                             directory=tmp_path, use_v2=False)
    src.extract(day)
    assert not update._cache_path(tmp_path, "wikipedia", day).exists()  # noqa: SLF001
    for name, folder in (("wikipedia", wp.EXTRACT_DIR), ("gdelt", gdelt.EXTRACT_DIR),
                         ("hackernews", hackernews.EXTRACT_DIR)):
        assert folder != name
    assert hackernews.HackerNewsSource(cache_dir=tmp_path).cache.name != "hackernews"
    assert bluesky.BlueskySource(cache_dir=tmp_path).cache.name != "bluesky"
