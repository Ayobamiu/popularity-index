"""Naver DataLab search-trend source (W2 B2, free key, opt-in).

Official API documentation
    https://developers.naver.com/docs/serviceapi/datalab/search/search.md

Route
    ``POST https://openapi.naver.com/v1/datalab/search`` with JSON body
    ``startDate``, ``endDate``, ``timeUnit=date``, and up to five
    ``keywordGroups`` (each ``groupName`` + ``keywords``). Headers:
    ``X-Naver-Client-Id``, ``X-Naver-Client-Secret``, ``Content-Type:
    application/json``. Daily call limit: 1,000 (official docs).

Credentials (environment only; never committed)
    ``POPINDEX_NAVER_CLIENT_ID`` and ``POPINDEX_NAVER_CLIENT_SECRET`` —
    Client ID / Secret from https://developers.naver.com/ after registering
    an application with the DataLab (search trend) API enabled.

Value stored
    Relative search ratio per person per UTC day (``results[].data[].ratio``).
    Ratios are scaled to 100 within each request window and keyword-group
    set (official docs). Absolute search volume is not available. Relative
    anchoring across requests is an unanswered W4 question
    (``decisions/W2-platforms.md``, ``research/v2/W2-platforms.md``), so this
    source sets ``scored = False`` and stays out of the default scored set.

Opt-in
    ``opt_in = True``: ``python -m popindex update`` without ``--sources``
    does not fetch this plugin. Enable with ``--sources naver`` once keys
    are set. Missing keys → updater skips with a clear log line and exits 0.

Uniform name rule
    Keyword = the person's ``name`` from ``data/reference/people.csv``,
    NFC-normalised with collapsed whitespace. Same rule for everyone.

Offline use
    ``fetch()`` reads only a committed snapshot when one exists (none yet;
    keys have not been supplied). ``fetch_latest()`` talks to the network
    only when credentials are present and a ``post`` hook is not injecting
    fixtures.
"""

from __future__ import annotations

import csv
import json
import os
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from popindex.sources._keyed import env_credentials
from popindex.sources._snapshot import SnapshotSource
from popindex.types import Observation

ROOT = Path(__file__).resolve().parents[2]
PEOPLE = ROOT / "data" / "reference" / "people.csv"
API_URL = "https://openapi.naver.com/v1/datalab/search"
USER_AGENT = "popindex/0.2 (Popularity Index research; Naver DataLab search ratios)"
CLIENT_ID_ENV = "POPINDEX_NAVER_CLIENT_ID"
CLIENT_SECRET_ENV = "POPINDEX_NAVER_CLIENT_SECRET"
BATCH_SIZE = 5  # official max keywordGroups per request
DEFAULT_CACHE = ROOT / ".popindex-cache" / "naver-raw"
MIN_INTERVAL_S = 0.25
# Window pad so a single-day update still gets a multi-day relative series
# (a 1-day × 1-keyword request collapses to ~100 whenever volume > 0).
WINDOW_PAD_DAYS = 29


def keyword(name: str) -> str:
    """Uniform rule: NFC, whitespace collapsed."""
    return " ".join(unicodedata.normalize("NFC", name).split())


def load_people(path: Path = PEOPLE) -> dict[str, str]:
    with path.open(newline="", encoding="utf-8") as f:
        return {row["person_id"]: row["name"] for row in csv.DictReader(f)}


def parse_results(payload: dict, person_by_title: dict[str, str]) -> list[Observation]:
    """Observations from a DataLab response shaped like the official docs.

    ``person_by_title`` maps each ``results[].title`` (our groupName = person_id)
    to the person_id. Synthetic fixtures under ``tests/fixtures/sources/naver/``
    follow the same schema.
    """
    out: list[Observation] = []
    for block in payload.get("results") or []:
        title = block.get("title")
        pid = person_by_title.get(title) if title is not None else None
        if pid is None:
            continue
        for point in block.get("data") or []:
            period = point.get("period")
            if not period:
                continue
            day = date.fromisoformat(str(period)[:10])
            ratio = float(point["ratio"])
            if ratio < 0:
                continue
            out.append(Observation(pid, "naver", day, ratio))
    out.sort(key=lambda o: (o.date, o.person_id))
    return out


def _http_post_json(
    url: str,
    body: dict,
    headers: dict[str, str],
) -> dict:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={**headers, "User-Agent": USER_AGENT, "Content-Type": "application/json"},
        method="POST",
    )
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(min(2 ** attempt * 5, 300))
    raise RuntimeError(f"giving up on {url}")


def pull(
    start: date,
    end: date,
    cache_dir: Path,
    people: dict[str, str] | None = None,
    client_id: str | None = None,
    client_secret: str | None = None,
    post: Callable[[str, dict, dict[str, str]], dict] | None = None,
    min_interval: float = MIN_INTERVAL_S,
) -> list[Observation]:
    """Fetch relative ratios for ``people`` over ``[start, end]``, cached per batch."""
    people = load_people() if people is None else people
    creds = env_credentials(CLIENT_ID_ENV, CLIENT_SECRET_ENV)
    client_id = client_id or (creds or {}).get(CLIENT_ID_ENV)
    client_secret = client_secret or (creds or {}).get(CLIENT_SECRET_ENV)
    if not client_id or not client_secret:
        return []
    post_fn = post or _http_post_json
    headers = {
        "X-Naver-Client-Id": client_id,
        "X-Naver-Client-Secret": client_secret,
    }
    items = [(pid, keyword(name)) for pid, name in sorted(people.items()) if keyword(name)]
    out: list[Observation] = []
    last = 0.0
    day_dir = Path(cache_dir) / f"{start.isoformat()}_{end.isoformat()}"
    for i in range(0, len(items), BATCH_SIZE):
        batch = items[i : i + BATCH_SIZE]
        batch_id = f"batch-{i // BATCH_SIZE:04d}"
        path = day_dir / f"{batch_id}.json"
        person_by_title = {pid: pid for pid, _ in batch}
        if path.exists():
            payload = json.loads(path.read_text(encoding="utf-8"))
            out.extend(parse_results(payload["response"], person_by_title))
            continue
        body = {
            "startDate": start.isoformat(),
            "endDate": end.isoformat(),
            "timeUnit": "date",
            "keywordGroups": [
                {"groupName": pid, "keywords": [kw]} for pid, kw in batch
            ],
        }
        wait = min_interval - (time.monotonic() - last)
        if wait > 0:
            time.sleep(wait)
        last = time.monotonic()
        response = post_fn(API_URL, body, headers)
        record = {
            "request": {"url": API_URL, "body": body},
            "retrieved": datetime.now(timezone.utc).date().isoformat(),
            "response": response,
        }
        day_dir.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, path)
        out.extend(parse_results(response, person_by_title))
    out.sort(key=lambda o: (o.date, o.person_id))
    return out


class NaverSource(SnapshotSource):
    """Key-gated Naver DataLab plugin: opt-in, unscored until W4 anchoring."""

    opt_in = True
    scored = False

    def __init__(
        self,
        cache_dir: Path | None = None,
        post: Callable[[str, dict, dict[str, str]], dict] | None = None,
        today: Callable[[], date] | None = None,
        min_interval: float = MIN_INTERVAL_S,
        people: dict[str, str] | None = None,
        **kw,
    ):
        super().__init__("naver", lag_days=1, **kw)
        self.cache_dir = Path(cache_dir) if cache_dir is not None else Path(
            os.environ.get("POPINDEX_NAVER_CACHE") or DEFAULT_CACHE
        )
        self._post = post
        self._today = today or (lambda: datetime.now(timezone.utc).date())
        self._people = people
        self.min_interval = min_interval

    def credentials_ready(self) -> bool:
        return env_credentials(CLIENT_ID_ENV, CLIENT_SECRET_ENV) is not None

    def credentials_hint(self) -> str:
        return f"set {CLIENT_ID_ENV} and {CLIENT_SECRET_ENV}"

    def latest_available(self) -> date | None:
        snap = super().latest_available()
        if not self.credentials_ready() and self._post is None:
            return snap
        live = self._today() - timedelta(days=1)
        return max(d for d in (snap, live) if d is not None)

    def fetch_latest(self, person_ids, start: date, end: date) -> list[Observation]:
        if not self.credentials_ready() and self._post is None:
            return []
        people = self._people if self._people is not None else load_people()
        if person_ids is not None:
            wanted = set(person_ids)
            people = {pid: name for pid, name in people.items() if pid in wanted}
        window_start = start - timedelta(days=WINDOW_PAD_DAYS)
        creds = env_credentials(CLIENT_ID_ENV, CLIENT_SECRET_ENV) or {}
        obs = pull(
            window_start,
            end,
            self.cache_dir,
            people=people,
            client_id=creds.get(CLIENT_ID_ENV, "fixture"),
            client_secret=creds.get(CLIENT_SECRET_ENV, "fixture"),
            post=self._post,
            min_interval=self.min_interval,
        )
        return [o for o in obs if start <= o.date <= end]


SOURCE = NaverSource()
