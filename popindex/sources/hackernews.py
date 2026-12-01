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


# ---------------------------------------------------------------------------
# Live route (daily update): every HN story+comment of the day, matched locally.
#
# One Algolia ``search_by_date`` listing per UTC hour (split further if an hour
# has more than 1000 items) returns *all* items of the day with their text:
# ~24 requests per day for everyone, instead of one query per person per day.
# A person is matched when their quoted full name (people.csv) appears as a
# whole-word phrase in any field Algolia searches (title, url, author,
# story_text, comment_text), after the same folding Algolia applies (case,
# accents, punctuation as separators). Parity: reproduces the committed
# per-person Algolia counts exactly for every unique name (418/420
# person-days on 2026-10-12 and 2026-10-30; the 2 others are ambiguous names,
# where live days apply P per decisions/w3-context-sources.md). Only counts
# and matched item ids are cached, never item text.
# ---------------------------------------------------------------------------

import csv as _csv
import html as _html
import json as _json
import os as _os
import re as _re
import time as _time
import unicodedata as _ud
import urllib.request as _ur
from datetime import date as _date, datetime as _dt, timedelta as _td, timezone as _tz
from pathlib import Path as _Path

from popindex.types import Observation as _Obs

_ROOT = _Path(__file__).resolve().parents[2]
LIST_API = "https://hn.algolia.com/api/v1/search_by_date"
USER_AGENT = "popindex/0.3 (+https://github.com/Ayobamiu/popularity-index/issues)"
FIELDS = ("title", "url", "author", "story_text", "comment_text")
LIVE_MATCHER_ID = "P-hackernews-items-v1"
# Own folder: the updater keeps its per-day files at <cache>/hackernews/<day>.json.
EXTRACT_DIR = "hackernews-extract"
_TAG = _re.compile(r"<[^>]+>")
_SPLIT = _re.compile(r"[^0-9a-z]+")


def fold_tokens(s: str | None) -> list[str]:
    s = _ud.normalize("NFKD", _html.unescape(_TAG.sub(" ", s or "")))
    s = "".join(c for c in s if not _ud.combining(c)).lower()
    return [t for t in _SPLIT.split(s) if t]


def _get_json(url: str) -> dict:
    for attempt in range(7):
        try:
            req = _ur.Request(url, headers={"User-Agent": USER_AGENT})
            with _ur.urlopen(req, timeout=60) as r:
                return _json.load(r)
        except Exception:  # noqa: BLE001 - retried; raised after the last attempt
            if attempt == 6:
                raise
            _time.sleep(min(120, 2 ** attempt * 2))
    raise RuntimeError(url)


def day_items(day: _date, get=_get_json) -> tuple[list[dict], int]:
    """(every story+comment created on ``day`` UTC, requests used)."""
    t0 = int(_dt(day.year, day.month, day.day, tzinfo=_tz.utc).timestamp())
    seen: dict[str, dict] = {}
    n = 0

    def window(a: int, b: int) -> None:
        nonlocal n
        r = get(f"{LIST_API}?tags=(story,comment)&numericFilters=created_at_i>={a},"
                f"created_at_i<{b}&hitsPerPage=1000")
        n += 1
        if r["nbHits"] > len(r["hits"]) and b - a > 60:
            m = (a + b) // 2
            window(a, m)
            window(m, b)
            return
        for h in r["hits"]:
            seen[h["objectID"]] = h

    for hour in range(24):
        window(t0 + hour * 3600, t0 + (hour + 1) * 3600)
    return [seen[k] for k in sorted(seen, key=int)], n


class Matcher:
    """Whole-word phrase match of every person's name in one pass per item."""

    def __init__(self, people: dict[str, str], index: policy.AliasIndex):
        self.people, self.index = people, index
        self.first: dict[str, list[tuple[str, list[str]]]] = {}
        for q, name in people.items():
            toks = fold_tokens(name)
            if toks:
                self.first.setdefault(toks[0], []).append((q, toks))

    def match(self, item: dict) -> set[str]:
        toks: list[str] = []
        for f in FIELDS:
            toks += fold_tokens(item.get(f)) + [""]
        found = set()
        for i, t in enumerate(toks):
            for q, nt in self.first.get(t, ()):
                if toks[i:i + len(nt)] == nt:
                    found.add(q)
        out = set()
        for q in found:
            name = self.people[q]
            if self.index.is_unique(name) or policy.attribute(name, hit_text(item), self.index) == q:
                out.add(q)
        return out


def _load_people() -> dict[str, str]:
    with (_ROOT / "data" / "reference" / "people.csv").open(newline="", encoding="utf-8") as f:
        return {r["person_id"]: r["name"] for r in _csv.DictReader(f)}


class HackerNewsSource(SnapshotSource):
    def __init__(self, cache_dir=None, today=None, get=_get_json, **kw):
        super().__init__("hackernews", lag_days=1, **kw)
        self.cache = _Path(cache_dir or _os.environ.get("POPINDEX_CACHE")
                           or _ROOT / ".popindex-cache") / EXTRACT_DIR
        self._today = today or (lambda: _dt.now(_tz.utc).date())
        self._get = get
        self._matcher: Matcher | None = None

    def latest_available(self):
        snap = super().latest_available()
        live = self._today() - _td(days=self.lag_days)
        return max(d for d in (snap, live) if d is not None)

    def extract(self, day: _date) -> dict:
        if self._matcher is None:
            self._matcher = Matcher(_load_people(), policy.load_index())
        out = self.cache / f"{day.isoformat()}.json"
        if out.exists():
            doc = _json.loads(out.read_text())
            if doc.get("matcher") == LIVE_MATCHER_ID:
                return doc
        t0 = _time.monotonic()
        items, n_req = day_items(day, self._get)
        hits: dict[str, list[str]] = {}
        for it in items:
            for q in self._matcher.match(it):
                hits.setdefault(q, []).append(it["objectID"])
        doc = {"day": day.isoformat(), "matcher": LIVE_MATCHER_ID, "n_items": len(items),
               "requests": n_req, "seconds": round(_time.monotonic() - t0, 1),
               "hits": dict(sorted(hits.items()))}
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        tmp.write_text(_json.dumps(doc, sort_keys=True))
        tmp.replace(out)
        return doc

    def evidence(self, day: _date) -> dict | None:
        """The public item ids counted for each person (committed by the updater)."""
        snap_end = super().latest_available()
        f = self.cache / f"{day.isoformat()}.json"
        if (snap_end is not None and day <= snap_end) or not f.exists():
            return None
        d = _json.loads(f.read_text())
        return {"source": "hackernews", "day": day.isoformat(), "matcher": d["matcher"],
                "n_items_read": d["n_items"], "item_url": "https://news.ycombinator.com/item?id={id}",
                "items": d["hits"],
                "check": "each person's value is the number of item ids listed; open each item "
                         "to see the name. People not listed had 0."}

    def fetch_latest(self, person_ids, start, end):
        snap_end = super().latest_available()
        people = sorted(_load_people()) if person_ids is None else sorted(person_ids)
        obs = []
        day = start
        while day <= end:
            if snap_end is not None and day <= snap_end:
                obs.extend(self._fetch_v1(person_ids, day, day))
            else:
                hits = self.extract(day)["hits"]
                obs.extend(_Obs(q, "hackernews", day, float(len(hits.get(q, ())))) for q in people)
            day += _td(days=1)
        obs.sort(key=lambda o: (o.date, o.person_id))
        return obs


SOURCE = HackerNewsSource()
