"""CC-News, Mastodon, Hacker News, Bluesky under policy P (decisions/w3-context-sources.md).

Offline: fixture payloads / monkeypatched inputs. Ambiguous aliases without a context term
get 0 credit; with exactly one candidate's context term they count for that candidate;
unique aliases are unchanged. P's parameters are not touched.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from popindex import resolve
from popindex.names import policy
from popindex.sources import bluesky, ccnews, hackernews, mastodon

ROOT = Path(__file__).resolve().parents[1]
LISA, DRAKE, SWIFT = "Q26707663", "Q33240", "Q26876"
EVAL_JSON = ROOT / "research" / "v2" / "results" / "w3-resolver-eval.json"


@lru_cache(maxsize=1)
def index() -> resolve.AliasIndex:
    return resolve.load_alias_index()


def test_p_parameters_unchanged():
    pinned = json.loads(EVAL_JSON.read_text())

    def find_sha(obj):
        if isinstance(obj, dict):
            if "parameters_sha256" in obj:
                return obj["parameters_sha256"]
            for v in obj.values():
                r = find_sha(v)
                if r:
                    return r
        return None

    assert resolve.parameters_sha256(resolve.policy_parameters()) == find_sha(pinned)


# ---- CC-News -----------------------------------------------------------------
def test_ccnews_ambiguous_without_context_gets_zero():
    html = b"<html><body><p>Senator Lisa voted today in Washington.</p></body></html>"
    m = ccnews.Matcher({LISA: "Lisa", DRAKE: "Drake"})
    assert ccnews.attribute_page(html, m, index()) == set()


def test_ccnews_ambiguous_with_one_context_term_counts():
    html = (
        b"<html><body><article><p>Lisa dropped a new album with her music label.</p>"
        b"</article></body></html>"
    )
    m = ccnews.Matcher({LISA: "Lisa", DRAKE: "Drake", SWIFT: "Taylor Swift"})
    assert ccnews.attribute_page(html, m, index()) == {LISA}


def test_ccnews_unique_alias_unchanged_without_context():
    html = b"<html><body><p>Taylor Swift played two encores.</p></body></html>"
    m = ccnews.Matcher({SWIFT: "Taylor Swift", LISA: "Lisa"})
    assert ccnews.attribute_page(html, m, index()) == {SWIFT}


def test_ccnews_prefers_article_block_over_boilerplate():
    # Context term only in a related-stories box outside <article> must not credit Lisa.
    html = (
        b"<html><body><article><p>Lisa met the mayor.</p></article>"
        b"<aside>Related: music awards</aside></body></html>"
    )
    m = ccnews.Matcher({LISA: "Lisa"})
    assert ccnews.attribute_page(html, m, index()) == set()


def test_ccnews_alias_outside_article_cannot_borrow_inner_context():
    # Reviewer false-positive: alias outside <article>/<main>, context term only inside.
    html = (
        b"<html><body><div>Lisa</div>"
        b"<article><p>new album music release tonight</p></article></body></html>"
    )
    m = ccnews.Matcher({LISA: "Lisa"})
    assert ccnews.attribute_page(html, m, index()) == set()


def test_ccnews_later_span_window_not_first_alias_only():
    # Reviewer false-negative: first 'Lisa' far from context; second next to context terms.
    # Window must be built from the matched span, and any attributing span must credit.
    padding = b"x" * 600
    html = (
        b"<html><body><p>Lisa " + padding + b" Lisa album music</p></body></html>"
    )
    m = ccnews.Matcher({LISA: "Lisa"})
    assert ccnews.attribute_page(html, m, index()) == {LISA}


# ---- Mastodon ----------------------------------------------------------------
def test_mastodon_one_word_ambiguous_hashtag_is_zero():
    ix = index()
    assert mastodon.hashtag_counts_under_p("Lisa", 12.0, ix) == 0.0
    assert mastodon.hashtag_counts_under_p("Drake", 9.0, ix) == 0.0


def test_mastodon_unique_and_multiword_unchanged():
    ix = index()
    assert mastodon.hashtag_counts_under_p("Taylor Swift", 4.0, ix) == 4.0
    assert mastodon.hashtag_counts_under_p("Beyoncé", 7.0, ix) == 7.0


# ---- Hacker News -------------------------------------------------------------
def test_hn_ambiguous_without_context_gets_zero():
    hits = [
        {"title": "Lisa in the Senate", "story_text": "", "comment_text": "a vote"},
        {"title": "Drake", "story_text": "Toronto police blotter", "comment_text": ""},
    ]
    assert hackernews.hit_counts_for_person(hits, "Lisa", LISA, index()) == 0
    assert hackernews.hit_counts_for_person(hits, "Drake", DRAKE, index()) == 0
    value, meta = hackernews.day_value_under_p("Lisa", LISA, 2, hits, index())
    assert value == 0.0 and meta["estimate"] is False


def test_hn_ambiguous_with_context_counts_and_unique_unchanged():
    hits = [
        {"title": "Lisa", "story_text": "new music video", "comment_text": ""},
        {"title": "Lisa", "story_text": "senate hearing", "comment_text": ""},
    ]
    assert hackernews.hit_counts_for_person(hits, "Lisa", LISA, index()) == 1
    value, meta = hackernews.day_value_under_p("Lisa", LISA, 2, hits, index())
    assert value == 1.0 and not meta["estimate"]
    # Unique: short-circuit to nbHits, no text needed.
    v2, m2 = hackernews.day_value_under_p("Taylor Swift", SWIFT, 17, None, index())
    assert v2 == 17.0 and m2["method"] == "unique"


def test_hn_sample_scales_and_marks_estimate():
    hits = [{"title": "Lisa album music", "story_text": "", "comment_text": ""}] * 10
    value, meta = hackernews.day_value_under_p("Lisa", LISA, 100, hits, index())
    assert meta["estimate"] is True
    assert value == 100.0  # 10/10 passing → scale 100


# ---- Bluesky -----------------------------------------------------------------
def test_bluesky_ambiguous_without_context_gets_zero():
    posts = [{"record": {"text": "Lisa is in the senate today"}}]
    assert bluesky.posts_count_for_person(posts, "Lisa", LISA, index()) == 0
    value, meta = bluesky.day_value_under_p("Lisa", LISA, 50, posts, index())
    assert value == 0.0


def test_bluesky_ambiguous_with_context_counts_and_unique_unchanged():
    posts = [
        {"record": {"text": "Lisa new album out now"}},
        {"record": {"text": "Lisa at the capitol"}},
    ]
    assert bluesky.posts_count_for_person(posts, "Lisa", LISA, index()) == 1
    value, meta = bluesky.day_value_under_p("Lisa", LISA, 2, posts, index())
    assert value == 1.0 and not meta["estimate"]
    v2, m2 = bluesky.day_value_under_p("Taylor Swift", SWIFT, 42, None, index())
    assert v2 == 42.0 and m2["method"] == "unique"


def test_bluesky_sample_scales_and_marks_estimate():
    posts = [{"record": {"text": "Drake the Canadian rapper dropped music"}}] * 5
    value, meta = bluesky.day_value_under_p("Drake", DRAKE, 200, posts, index())
    assert meta["estimate"] is True and meta["sort"] == "latest"
    assert value == 200.0
