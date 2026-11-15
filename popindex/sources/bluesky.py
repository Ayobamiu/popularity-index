"""Bluesky public discussion volume source under approved policy P.

Raw pull: daily post counts per person from Bluesky's public AppView
(``app.bsky.feed.searchPosts`` ``hitsTotal``), committed under
``data/snapshots/bluesky.csv.gz``. See ``scripts/refresh_bluesky.py`` for the
fetch recipe and ``data/snapshots/bluesky.meta.json`` for provenance.

Policy P (decisions/w3-names.md, decisions/w3-context-sources.md)
    Unique aliases keep ``hitsTotal`` unchanged. Ambiguous aliases take the
    first ``SAMPLE_N`` posts of one ``sort=latest`` request, run
    :func:`popindex.names.policy.attribute` on each post's record text, and
    scale ``hitsTotal`` by the passing share (marked ``estimate``). Only
    counts are stored, never post text.
"""

from __future__ import annotations

from popindex.names import policy
from popindex.sources._snapshot import SnapshotSource

# Delegated (decisions/w3-context-sources.md): one request, limit=100, sort=latest.
SAMPLE_N = 100
SORT = "latest"
MATCHER_ID = "P-bluesky-v1"


def post_text(post: dict) -> str:
    """Context document for one Bluesky post view."""
    record = post.get("record") or {}
    if isinstance(record, dict):
        return str(record.get("text") or "")
    return str(post.get("text") or "")


def posts_count_for_person(
    posts: list[dict],
    name: str,
    person_id: str,
    index: policy.AliasIndex | None = None,
) -> int:
    """How many of ``posts`` policy P credits to ``person_id`` for query ``name``."""
    index = index or policy.load_index()
    n = 0
    for p in posts:
        qid = policy.attribute(name, post_text(p), index)
        if qid == person_id:
            n += 1
    return n


def scale_estimate(hits_total: int, sampled: int, passing: int) -> tuple[float, bool]:
    """(count, is_estimate) from a first-page sample."""
    if sampled <= 0:
        return 0.0, hits_total > 0
    if sampled >= hits_total:
        return float(passing), False
    return round(hits_total * passing / sampled), True


def day_value_under_p(
    name: str,
    person_id: str,
    hits_total: int,
    posts: list[dict] | None,
    index: policy.AliasIndex | None = None,
) -> tuple[float, dict]:
    """Daily count under P for one person.

    Unique names short-circuit to ``hits_total``. Ambiguous names need a
    ``posts`` sample (caller fetches with ``limit=SAMPLE_N``, ``sort=SORT``).
    """
    index = index or policy.load_index()
    if index.is_unique(name):
        return float(hits_total), {"method": "unique", "estimate": False}
    if hits_total == 0:
        return 0.0, {"method": "ambiguous-zero", "estimate": False}
    posts = list(posts or [])[:SAMPLE_N]
    passing = posts_count_for_person(posts, name, person_id, index)
    value, estimate = scale_estimate(hits_total, len(posts), passing)
    method = "ambiguous-sample-exact" if not estimate else "ambiguous-sample-scaled"
    return float(value), {
        "method": method,
        "estimate": estimate,
        "sampled": len(posts),
        "passing": passing,
        "hits_total": hits_total,
        "sample_n": SAMPLE_N,
        "sort": SORT,
    }


SOURCE = SnapshotSource("bluesky")
