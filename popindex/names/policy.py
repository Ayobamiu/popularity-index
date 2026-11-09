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

What is not wired yet (see METHOD.md, "W3 name matching"): P's context rule for
name-queried sources (Bluesky, Hacker News, GDELT, CC-News, Mastodon) needs the
text of each matched document, which the committed count snapshots do not hold.
"""

from __future__ import annotations

import csv
import gzip
import urllib.parse
from pathlib import Path

from popindex import resolve

APPROVED_POLICY: resolve.Policy = "P"


def attribute(alias: str, mention_text: str, index: resolve.AliasIndex) -> str | None:
    """QID that the approved policy P gives a mention of ``alias``, else None.

    P never returns fractional weights: a hit is either 1.0 or no match.
    """
    hit = resolve.resolve(alias, mention_text, APPROVED_POLICY, index)
    return hit.qid if hit.weight == 1.0 else None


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
