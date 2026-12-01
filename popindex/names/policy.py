"""W3 approved matching policy for scoring paths (decisions/w3-names.md).

The owner approved **P (precision-first)** only. This module is the single
entry point scoring code may use; it never exposes policies R or B (those stay
research-only in ``popindex.resolve``) and it never changes P's pinned
parameters (``popindex.resolve.parameters_sha256``).

What is wired into scores today:

* **Wikipedia redirect pageviews (owner Q3: yes)** — a redirect's views count
  for a person only if the redirect title passes P's uniqueness rule (C2).
  ``counted_redirects()`` selects them; ``scripts/refresh_wikipedia_redirects.py``
  fetches their views; ``scripts/refresh_wikipedia.py`` adds them to the
  ``wikipedia`` snapshot that ``popindex/sources/wikipedia.py`` serves.

* **GDELT GKG rows (decisions/w3-context-gdelt.md)** — names match only as
  whole entries of a row's PERSONS list; ``attribute_document()`` credits each
  row at most once per person, with the row's PERSONS + ORGANIZATIONS as the
  context document for ambiguous aliases (``popindex/sources/gdelt_gkg.py``,
  ``scripts/refresh_gdelt.py``).

* **CC-News, Mastodon, Hacker News, Bluesky (decisions/w3-context-sources.md)** —
  the same ``attribute_document()`` / ``attribute()`` entry point; each source
  supplies its own document text (article body, hit fields, post text) or, for
  Mastodon route (a), a C2 hashtag gate with no status text. See METHOD.md
  ("W3 name matching") for which historical days remain under v1.
"""

from __future__ import annotations

import csv
import gzip
import urllib.parse
from collections.abc import Iterable
from pathlib import Path

from popindex import resolve

APPROVED_POLICY: resolve.Policy = "P"

# Re-exported so source modules use P through this module only (they may not
# import the research resolver directly; tests/v2/test_resolver.py).
AliasIndex = resolve.AliasIndex


def load_index(
    aliases_path: Path = resolve.DEFAULT_ALIASES,
    people_path: Path = resolve.DEFAULT_PEOPLE,
) -> resolve.AliasIndex:
    """The committed W3 alias table + people context terms that P runs on."""
    return resolve.load_alias_index(aliases_path, people_path)


def attribute(alias: str, mention_text: str, index: resolve.AliasIndex) -> str | None:
    """QID that the approved policy P gives a mention of ``alias``, else None.

    P never returns fractional weights: a hit is either 1.0 or no match.
    """
    hit = resolve.resolve(alias, mention_text, APPROVED_POLICY, index)
    return hit.qid if hit.weight == 1.0 else None


def attribute_document(
    aliases: Iterable[str], context_text: str, index: resolve.AliasIndex
) -> frozenset[str]:
    """People one document counts for under P (source-agnostic).

    ``aliases`` are the alias strings a source found in the document (how they
    are found is the source's business, e.g. whole PERSONS entries on GDELT);
    ``context_text`` is the document's context (text or joined fields). Each
    alias goes through :func:`attribute` with the same context: a unique alias
    (rule C2) counts directly; an ambiguous one counts only when exactly one
    candidate's fixed context term is present (rule C3). The result is a set,
    so a document counts once per person however many of their aliases hit.
    P's parameters are used as pinned; nothing here is tunable.
    """
    out: set[str] = set()
    for alias in aliases:
        qid = attribute(alias, context_text, index)
        if qid is not None:
            out.add(qid)
    return frozenset(out)


def redirect_title(row: dict) -> tuple[str, str] | None:
    """``(lang, title)`` of an alias-table redirect row, from its source URL."""
    url = row.get("source_url") or ""
    host, sep, path = url.partition(".wikipedia.org/wiki/")
    if not sep or not host.startswith("https://"):
        return None
    lang = host[len("https://"):]
    return lang, urllib.parse.unquote(path)


def redirect_counts(row: dict, index: resolve.AliasIndex) -> bool:
    """True when a redirect row's views may count for its person (rule C2)."""
    if row.get("kind") != "redirect":
        return False
    qid = row.get("resolved_qid") or row.get("qid")
    if not index.is_unique(row["alias"]):
        return False
    return index.candidates(row["alias"]) == (qid,)


def counted_redirects(
    aliases_path: Path = resolve.DEFAULT_ALIASES,
    people_path: Path = resolve.DEFAULT_PEOPLE,
) -> tuple[dict[str, list[tuple[str, str]]], dict[str, int]]:
    """QID → sorted ``(lang, title)`` redirects whose views count; plus counts."""
    index = resolve.load_alias_index(aliases_path, people_path)
    out: dict[str, set[tuple[str, str]]] = {}
    n_redirect = n_unique = 0
    opener = gzip.open if str(aliases_path).endswith(".gz") else open
    with opener(aliases_path, "rt", encoding="utf-8", newline="") as f:  # type: ignore[arg-type]
        for row in csv.DictReader(f):
            if row.get("kind") != "redirect":
                continue
            n_redirect += 1
            if not redirect_counts(row, index):
                continue
            title = redirect_title(row)
            if title is None:
                continue
            n_unique += 1
            out.setdefault(row.get("resolved_qid") or row["qid"], set()).add(title)
    stats = {
        "redirect_rows": n_redirect,
        "redirect_rows_counted": n_unique,
        "redirect_rows_excluded": n_redirect - n_unique,
        "distinct_titles_counted": sum(len(v) for v in out.values()),
    }
    return {q: sorted(v) for q, v in out.items()}, stats


def matcher_stamp_parts() -> tuple[str, str]:
    """(P parameters sha256, alias table sha256): what a matcher's counts depend on.

    Lets source caches stamp themselves without importing the resolver directly.
    """
    import hashlib  # noqa: PLC0415

    return (resolve.parameters_sha256(resolve.policy_parameters()),
            hashlib.sha256(resolve.DEFAULT_ALIASES.read_bytes()).hexdigest())

