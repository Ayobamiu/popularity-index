"""Hacker News discussion-volume source under approved policy P.

Raw pull: daily mention counts per person from Hacker News stories+comments
(Algolia HN API), committed under ``data/snapshots/hackernews.csv.gz``. See
``scripts/refresh_hackernews.py`` for the fetch recipe and
``data/snapshots/hackernews.meta.json`` for provenance.

Policy P (decisions/w3-names.md, decisions/w3-context-sources.md)
    Unique aliases (people.csv ``name`` passing C2) keep the v1 quoted-name
    count. Ambiguous aliases page hits and run
    :func:`popindex.names.policy.attribute` on
    ``title + story_text + comment_text``; only hits that attribute to the
    person count. Days too large to page take the first ``SAMPLE_N`` hits
    (chronological via ``search_by_date``) and scale ``nbHits`` by the passing
    share, marked ``estimate``. Only counts are stored, never hit text.
"""

from __future__ import annotations

from popindex.names import policy
from popindex.sources._snapshot import SnapshotSource

# Delegated (decisions/w3-context-sources.md): first-N sample for large days.
SAMPLE_N = 100
MATCHER_ID = "P-hackernews-v1"


def hit_text(hit: dict) -> str:
    """Context document for one HN hit (plan: title + story_text + comment_text)."""
    parts = [hit.get("title") or "", hit.get("story_text") or "", hit.get("comment_text") or ""]
    return "\n".join(p for p in parts if p)


def hit_counts_for_person(
    hits: list[dict],
    name: str,
    person_id: str,
    index: policy.AliasIndex | None = None,
) -> int:
    """How many of ``hits`` policy P credits to ``person_id`` for query ``name``."""
    index = index or policy.load_index()
    n = 0
    for h in hits:
        qid = policy.attribute(name, hit_text(h), index)
        if qid == person_id:
            n += 1
    return n


def scale_estimate(nb_hits: int, sampled: int, passing: int) -> tuple[float, bool]:
    """(count, is_estimate) from a first-page sample (decisions/w3-context-sources.md)."""
    if sampled <= 0:
        return 0.0, nb_hits > 0
    if sampled >= nb_hits:
        return float(passing), False
    return round(nb_hits * passing / sampled), True


def day_value_under_p(
    name: str,
    person_id: str,
    nb_hits: int,
    hits: list[dict] | None,
    index: policy.AliasIndex | None = None,
) -> tuple[float, dict]:
    """Daily count under P for one person.

    Returns ``(value, meta)`` where ``meta`` may include ``estimate`` and
    ``method``. Unique names short-circuit to ``nb_hits`` (no text needed).
    """
    index = index or policy.load_index()
    if index.is_unique(name):
        return float(nb_hits), {"method": "unique", "estimate": False}
    if nb_hits == 0:
        return 0.0, {"method": "ambiguous-zero", "estimate": False}
    hits = list(hits or [])[:SAMPLE_N]
    passing = hit_counts_for_person(hits, name, person_id, index)
    value, estimate = scale_estimate(nb_hits, len(hits), passing)
    method = "ambiguous-paged" if not estimate else "ambiguous-sample-scaled"
    return float(value), {
        "method": method,
        "estimate": estimate,
        "sampled": len(hits),
        "passing": passing,
        "nb_hits": nb_hits,
        "sample_n": SAMPLE_N,
    }


SOURCE = SnapshotSource("hackernews")
