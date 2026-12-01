"""Mastodon hashtag-history source (W2 candidate 1, free and keyless).

Route
    ``GET https://mastodon.social/api/v1/tags/{hashtag}`` (public, no key, no login;
    https://docs.joinmastodon.org/methods/tags). The response's ``history[]`` holds one entry per
    UTC day for about the last 7 days, each with ``day`` (unix seconds at UTC midnight), ``uses``
    and ``accounts`` (https://docs.joinmastodon.org/entities/Tag). An unknown tag returns HTTP 200
    with zero counts, so 0 means "nobody used it", not "missing".

Value stored
    ``accounts``: the number of distinct accounts that used the hashtag that day, as seen by
    mastodon.social (its own posts plus federated posts it received). Counting accounts rather than
    ``uses`` blunts one account spamming a tag (research/v2/W2-platforms.md, candidate 1).

Uniform name rule
    hashtag = the person's ``name`` from data/reference/people.csv, NFC-normalised, case-folded,
    keeping only Unicode letters and digits (``Taylor Swift`` -> ``taylorswift``,
    ``Beyoncé`` -> ``beyoncé``). The same rule for everyone, with no per-person tuning.

Policy P (decisions/w3-names.md, decisions/w3-context-sources.md route (a))
    One-word ambiguous hashtags contribute 0. Multi-word (and unique one-word) hashtags
    keep the day's ``accounts`` when the folded ``name`` or the folded hashtag string
    passes P's uniqueness rule C2. No status text is fetched; only counts are stored.
    Attribution goes through ``popindex.names.policy`` (C2 via the alias index).

Terms
    mastodon.social terms of service, https://mastodon.social/terms (same text served as JSON at
    https://mastodon.social/api/v1/instance/terms_of_service, effective 2026-08-31). They describe
    content being made available "via one or more APIs for application access" and indexed "in
    search engines and databases", and contain no ban on bots or automated access (checked
    2026-11-07). We store only daily counts, never post text or account names.

Rate limits and politeness
    mastodon.social answers unauthenticated requests with ``X-RateLimit-Limit: 300`` per 5 minutes
    (probe 2026-11-07; https://docs.joinmastodon.org/api/rate-limits). We send at most one request
    per second (210 people = ~3.5 minutes), honour ``X-RateLimit-Remaining``/``Reset`` and HTTP 429,
    and identify ourselves with a descriptive User-Agent that carries no personal contact data.

Caching / resume
    Every raw tag response is cached as ``<cache>/<retrieved YYYY-MM-DD>/<person_id>.json`` (the
    default cache is ``.popindex-cache/mastodon-raw``; the committed snapshot's raw pull lives in
    ``data/raw/mastodon/``). A killed run resumes from the cache, and one day's pull serves every
    history day the updater asks for, so the daily update makes one request per person per day.

Coverage and limits
    Fediverse users seen by mastodon.social (about 272k monthly active users on the instance itself,
    research/v2/W2-platforms.md). No backfill is possible: past days drop out of the API after about
    7 days, so the series exists only from the first collection onward (``first_day`` in
    ``data/snapshots/mastodon.meta.json``); earlier days are missing, not zero. This source must run
    in the daily update (W5) to accumulate history. The committed snapshot (complete UTC days of the
    first pull) lies after the v1 data window 2025-01-01..2026-10-31, so it does not change any
    score inside that window.

Offline use
    ``fetch()`` reads only the committed snapshot (``data/snapshots/mastodon.csv.gz``), like every
    other v1 source. Only ``fetch_latest()`` (the daily update's hook, used when not ``--offline``)
    touches the network, and only for days the API still serves.
"""

from __future__ import annotations

import csv
import json
import os
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from popindex.names import policy
from popindex.sources._snapshot import SnapshotSource
from popindex.types import Observation

ROOT = Path(__file__).resolve().parents[2]
PEOPLE = ROOT / "data" / "reference" / "people.csv"
INSTANCE = "https://mastodon.social"
TAG_URL = INSTANCE + "/api/v1/tags/{tag}"
USER_AGENT = "popindex/0.2 (Popularity Index research; daily public hashtag counts)"
MIN_INTERVAL_S = 1.0
HISTORY_DAYS = 7
DEFAULT_CACHE = ROOT / ".popindex-cache" / "mastodon-raw"
MATCHER_ID = "P-mastodon-route-a-v1"


def hashtag(name: str) -> str:
    """Uniform rule: NFC, case-folded, Unicode letters and digits only."""
    return "".join(ch for ch in unicodedata.normalize("NFC", name).casefold() if ch.isalnum())


def _name_tokens(name: str) -> list[str]:
    return [t for t in name.replace(",", " ").split() if t]


def hashtag_counts_under_p(
    name: str,
    accounts: float,
    index: policy.AliasIndex | None = None,
) -> float:
    """Route (a): one-word ambiguous → 0; else keep accounts when C2 passes.

    C2 is checked on the folded people.csv ``name`` and on the folded hashtag
    string (decisions/w3-context-sources.md). Uses ``policy.load_index`` so
    scoring code never imports the research resolver directly.
    """
    index = index or policy.load_index()
    tokens = _name_tokens(name)
    if len(tokens) <= 1 and not index.is_unique(name):
        return 0.0
    if index.is_unique(name) or index.is_unique(hashtag(name)):
        return float(accounts)
    return 0.0


def parse_history(payload: dict, retrieved: date) -> dict[date, float]:
    """``{day: accounts}`` for complete UTC days (strictly before the retrieval day)."""
    out: dict[date, float] = {}
    for item in payload.get("history") or []:
        day = datetime.fromtimestamp(int(item["day"]), tz=timezone.utc).date()
        if day >= retrieved:  # today's entry is still filling up
            continue
        out[day] = float(int(item["accounts"]))
    return out


def load_people(path: Path = PEOPLE) -> dict[str, str]:
    with path.open(newline="", encoding="utf-8") as f:
        return {row["person_id"]: row["name"] for row in csv.DictReader(f)}


def _http_get_json(url: str) -> dict:
    """GET with a descriptive UA, backing off on 429/5xx and on an exhausted rate-limit bucket."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                remaining = resp.headers.get("X-RateLimit-Remaining")
                if remaining is not None and int(remaining) <= 1:
                    reset = resp.headers.get("X-RateLimit-Reset")
                    if reset:
                        wait = (datetime.fromisoformat(reset.replace("Z", "+00:00"))
                                - datetime.now(timezone.utc)).total_seconds()
                        time.sleep(min(max(wait, 0.0) + 1.0, 330.0))
                return body
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(min(2 ** attempt * 5, 300))
    raise RuntimeError(f"giving up on {url}")


def pull(
    retrieved: date,
    cache_dir: Path,
    people: dict[str, str] | None = None,
    get: Callable[[str], dict] = _http_get_json,
    min_interval: float = MIN_INTERVAL_S,
) -> dict[str, dict]:
    """Raw tag payload per person for one retrieval day, cached so a killed run resumes."""
    people = load_people() if people is None else people
    day_dir = Path(cache_dir) / retrieved.isoformat()
    out: dict[str, dict] = {}
    last = 0.0
    for pid in sorted(people):
        path = day_dir / f"{pid}.json"
        if path.exists():
            out[pid] = json.loads(path.read_text(encoding="utf-8"))
            continue
        tag = hashtag(people[pid])
        if not tag:
            continue
        wait = min_interval - (time.monotonic() - last)
        if wait > 0:
            time.sleep(wait)
        last = time.monotonic()
        url = TAG_URL.format(tag=urllib.parse.quote(tag))
        payload = {"request": url, "retrieved": retrieved.isoformat(), "response": get(url)}
        day_dir.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, path)
        out[pid] = payload
    return out


def counts(
    raw: dict[str, dict],
    retrieved: date,
    people: dict[str, str] | None = None,
    index: policy.AliasIndex | None = None,
) -> list[Observation]:
    """Observations under policy P route (a) from one retrieval day's raw payloads."""
    people = load_people() if people is None else people
    index = index or policy.load_index()
    obs = [
        Observation(
            pid,
            "mastodon",
            day,
            hashtag_counts_under_p(people.get(pid, ""), value, index),
        )
        for pid, payload in raw.items()
        for day, value in parse_history(payload["response"], retrieved).items()
        if pid in people
    ]
    obs.sort(key=lambda o: (o.date, o.person_id))
    return obs


class MastodonSource(SnapshotSource):
    """Snapshot-backed for ``fetch()``; live (cached) for the daily update's ``fetch_latest()``."""

    def __init__(self, cache_dir: Path | None = None, get: Callable[[str], dict] = _http_get_json,
                 today: Callable[[], date] | None = None, min_interval: float = MIN_INTERVAL_S, **kw):
        super().__init__("mastodon", lag_days=1, **kw)
        self.min_interval = min_interval
        self.cache_dir = Path(cache_dir) if cache_dir is not None else Path(
            os.environ.get("POPINDEX_MASTODON_CACHE") or DEFAULT_CACHE)
        self._get = get
        self._today = today or (lambda: datetime.now(timezone.utc).date())

    def latest_available(self) -> date | None:
        """A live source: the last complete UTC day (never earlier than the snapshot's last day)."""
        snap = super().latest_available()
        live = self._today() - timedelta(days=1)
        return max(d for d in (snap, live) if d is not None)

    def evidence(self, day: date) -> dict | None:
        """What mastodon.social reported for the day, per hashtag (committed by the updater).

        A count the server reports, like Bluesky's: it can be re-requested only while
        the day is in the tag's ~7-day history, so this file is the lasting record.
        Hashtags not listed were reported as 0 accounts.
        """
        snap_end = super().latest_available()
        today = self._today()
        day_dir = self.cache_dir / today.isoformat()
        in_window = today - timedelta(days=HISTORY_DAYS) <= day < today
        if (snap_end is not None and day <= snap_end) or not in_window or not day_dir.is_dir():
            return None
        midnight = str(int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp()))
        tags: dict[str, dict] = {}
        n = 0
        for f in sorted(day_dir.glob("*.json")):
            payload = json.loads(f.read_text(encoding="utf-8"))
            n += 1
            for item in (payload.get("response") or {}).get("history") or []:
                if str(item.get("day")) == midnight and int(item.get("uses", 0)):
                    tags[f.stem] = {"request": payload["request"],
                                    "accounts": int(item["accounts"]), "uses": int(item["uses"])}
        if n == 0:
            return None
        return {"source": "mastodon", "day": day.isoformat(), "matcher": MATCHER_ID,
                "n_tags_requested": n, "tags": tags,
                "check": "server-reported counts; re-request a tag within ~7 days of the day to "
                         "compare. Policy P sets ambiguous one-word names to 0."}

    def fetch_latest(self, person_ids, start: date, end: date) -> list[Observation]:
        today = self._today()
        oldest_live = today - timedelta(days=HISTORY_DAYS - 1)
        if end < oldest_live:  # the API no longer serves these days: committed data only
            return self._fetch_v1(person_ids, start, end)
        raw = pull(today, self.cache_dir, get=self._get, min_interval=self.min_interval)
        wanted = None if person_ids is None else set(person_ids)
        return [o for o in counts(raw, today)
                if start <= o.date <= end and (wanted is None or o.person_id in wanted)]


SOURCE = MastodonSource()
