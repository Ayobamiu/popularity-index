"""R2-style regression: a namesake cannot steal counts on CC-News, Mastodon, HN, Bluesky.

Offline fixture payloads only. Under policy P (decisions/w3-context-sources.md), an
ambiguous mononym without the index person's context term credits nobody on these
sources; a page/post that only fits a different sense of the name does not move
counts to the index person either.
"""

from __future__ import annotations

from popindex.names import policy
from popindex.sources import bluesky, ccnews, hackernews, mastodon

LISA = "Q26707663"
DRAKE = "Q33240"


def test_namesake_cannot_steal_on_ccnews_mastodon_hn_bluesky():
    ix = policy.load_index()
    # CC-News: "Lisa Murkowski"-style page (senate) must not credit the rapper.
    html = (
        b"<html><body><article><p>Lisa Murkowski cast a senate vote; Lisa spoke.</p>"
        b"</article></body></html>"
    )
    # Whole-phrase matcher looks for people.csv name "Lisa", not "Lisa Murkowski".
    # A bare "Lisa" in a senate article still has no music context → 0.
    m = ccnews.Matcher({LISA: "Lisa", DRAKE: "Drake"})
    assert LISA not in ccnews.attribute_page(html, m, ix)

    # Mastodon: one-word ambiguous hashtag contributes 0 (route a).
    assert mastodon.hashtag_counts_under_p("Lisa", 1_000.0, ix) == 0.0
    assert mastodon.hashtag_counts_under_p("Drake", 1_000.0, ix) == 0.0

    # Hacker News: namesake / wrong-sense hits do not credit the index person.
    hn_hits = [
        {"title": "Ask HN: Lisa?", "story_text": "US senate confirmation", "comment_text": ""},
        {"title": "Drake Bell", "story_text": "Nickelodeon actor", "comment_text": ""},
    ]
    assert hackernews.hit_counts_for_person(hn_hits, "Lisa", LISA, ix) == 0
    assert hackernews.hit_counts_for_person(hn_hits, "Drake", DRAKE, ix) == 0

    # Bluesky: same rule on post text.
    posts = [
        {"record": {"text": "Lisa from the senate hearing today"}},
        {"record": {"text": "Drake Bell nostalgia thread"}},
    ]
    assert bluesky.posts_count_for_person(posts, "Lisa", LISA, ix) == 0
    assert bluesky.posts_count_for_person(posts, "Drake", DRAKE, ix) == 0
