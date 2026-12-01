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


# ---------------------------------------------------------------------------
# Live route (daily update): the same per-person-day searchPosts recipe that
# built the committed snapshot (scripts/refresh_bluesky.py fetch_day_unique /
# fetch_day_ambiguous; hitsTotal, cap splitting, P sample for ambiguous
# names), one UTC day at a time. Cost is ~1 request per person per day, so it
# grows with the number of people (the one source that does; see METHOD.md
# "Sources"). Only counts are cached, never post text.
# ---------------------------------------------------------------------------

import csv as _csv
import json as _json
import os as _os
import sys as _sys
from datetime import datetime as _dt, timedelta as _td, timezone as _tz
from pathlib import Path as _Path

from popindex.types import Observation as _Obs

_ROOT = _Path(__file__).resolve().parents[2]
LIVE_MATCHER_ID = "P-bluesky-live-v1"


def _recipe():
    if str(_ROOT / "scripts") not in _sys.path:
        _sys.path.insert(0, str(_ROOT / "scripts"))
    import refresh_bluesky  # noqa: PLC0415

    refresh_bluesky.USER_AGENT = "popindex/0.3 (+https://github.com/Ayobamiu/popularity-index/issues)"
    return refresh_bluesky


class BlueskySource(SnapshotSource):
    def __init__(self, cache_dir=None, today=None, **kw):
        super().__init__("bluesky", lag_days=1, **kw)
        self.cache = _Path(cache_dir or _os.environ.get("POPINDEX_CACHE")
                           or _ROOT / ".popindex-cache") / "bluesky-live"
        self._today = today or (lambda: _dt.now(_tz.utc).date())

    def latest_available(self):
        snap = super().latest_available()
        live = self._today() - _td(days=self.lag_days)
        return max(d for d in (snap, live) if d is not None)

    def extract(self, day) -> dict:
        out = self.cache / f"{day.isoformat()}.json"
        if out.exists():
            doc = _json.loads(out.read_text())
            if doc.get("matcher") == LIVE_MATCHER_ID:
                return doc
        rb = _recipe()
        index = policy.load_index()
        with (_ROOT / "data" / "reference" / "people.csv").open(newline="", encoding="utf-8") as f:
            people = [(r["person_id"], r["name"]) for r in _csv.DictReader(f)]
        state = {"last_start": 0.0, "interval": rb.START_INTERVAL_S, "requests": 0,
                 "floor": rb.MAX_INTERVAL_S}
        t0 = _dt.now(_tz.utc)
        values: dict[str, dict] = {}
        d = day.isoformat()
        for pid, name in people:
            query = f'"{name}"'
            if index.is_unique(name):
                v, rec = rb.fetch_day_unique(query, d, state)
            else:
                rec = rb.fetch_day_ambiguous(query, name, pid, d, state, index)
            rec.pop("parts", None)
            values[pid] = rec
        doc = {"day": d, "matcher": LIVE_MATCHER_ID, "retrieved": t0.isoformat(),
               "requests": state["requests"],
               "seconds": round((_dt.now(_tz.utc) - t0).total_seconds(), 1),
               "values": values}
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        tmp.write_text(_json.dumps(doc, sort_keys=True))
        tmp.replace(out)
        return doc

    def fetch_latest(self, person_ids, start, end):
        snap_end = super().latest_available()
        wanted = None if person_ids is None else set(person_ids)
        obs = []
        day = start
        while day <= end:
            if snap_end is not None and day <= snap_end:
                obs.extend(self._fetch_v1(person_ids, day, day))
            else:
                vals = self.extract(day)["values"]
                obs.extend(_Obs(q, "bluesky", day, float(r["value"])) for q, r in vals.items()
                           if wanted is None or q in wanted)
            day += _td(days=1)
        obs.sort(key=lambda o: (o.date, o.person_id))
        return obs


SOURCE = BlueskySource()
