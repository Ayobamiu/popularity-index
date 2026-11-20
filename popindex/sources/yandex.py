"""Yandex Wordstat search-dynamics source (W2 B2, free OAuth token, opt-in).

Official API documentation
    https://yandex.com/support2/wordstat/en/content/api-structure
    https://yandex.ru/support2/wordstat/en/content/api-wordstat

Route
    ``POST https://api.wordstat.yandex.net/v1/dynamics`` with JSON body
    ``phrase``, ``period`` (``daily`` / ``weekly`` / ``monthly``),
    ``fromDate``, optional ``toDate`` / ``regions`` / ``devices``.
    Auth header: ``Authorization: Bearer <oauth-token>`` and
    ``Content-type: application/json``. Access also requires registering a
    ClientId with Yandex Direct support (same docs); the ClientId is not
    sent on each request.

Credentials (environment only; never committed)
    ``POPINDEX_YANDEX_OAUTH_TOKEN`` — OAuth token from the Wordstat API app
    page. Optional ``POPINDEX_YANDEX_CLIENT_ID`` is recorded only for
    operator docs / access requests; readiness checks the token alone.

Value stored
    Absolute query ``count`` per person per UTC day from ``dynamics[]``
    (official response: ``date``, ``count``, ``share``). Unlike Naver /
    Google Trends ratios, Wordstat daily counts are absolute, but type
    weights and whether search-intent enters the scored set are still W4
    decisions, so this source sets ``scored = False``.

Opt-in
    ``opt_in = True``: excluded from the default ``update`` source set.
    Enable with ``--sources yandex`` once the token is set. Missing token →
    updater skips with a clear log line and exits 0.

Uniform name rule
    Phrase = the person's ``name`` from ``data/reference/people.csv``,
    NFC-normalised with collapsed whitespace. Same rule for everyone.

Limits (official docs)
    Daily dynamics cover at most the last 60 days. Personal and global
    quotas apply (HTTP 429 / 503). We send at most one request per person
    per cached window and back off on those status codes.

Offline use
    ``fetch()`` reads only a committed snapshot when one exists (none yet).
    ``fetch_latest()`` hits the network only when the token is present (or
    a test ``post`` hook is injected).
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
API_URL = "https://api.wordstat.yandex.net/v1/dynamics"
USER_AGENT = "popindex/0.2 (Popularity Index research; Yandex Wordstat dynamics)"
TOKEN_ENV = "POPINDEX_YANDEX_OAUTH_TOKEN"
CLIENT_ID_ENV = "POPINDEX_YANDEX_CLIENT_ID"  # optional; registration only
DEFAULT_CACHE = ROOT / ".popindex-cache" / "yandex-raw"
MIN_INTERVAL_S = 0.35
# Official daily window is the last ~60 days; pad so a single-day update
# still reuses one cached dynamics pull.
WINDOW_PAD_DAYS = 29


def phrase(name: str) -> str:
    """Uniform rule: NFC, whitespace collapsed."""
    return " ".join(unicodedata.normalize("NFC", name).split())


def load_people(path: Path = PEOPLE) -> dict[str, str]:
    with path.open(newline="", encoding="utf-8") as f:
        return {row["person_id"]: row["name"] for row in csv.DictReader(f)}


def parse_dynamics(payload: dict, person_id: str) -> list[Observation]:
    """Observations from a Wordstat ``/v1/dynamics`` response.

    Synthetic fixtures under ``tests/fixtures/sources/yandex/`` follow the
    official schema (``dynamics[].date`` / ``count`` / ``share``).
    """
    out: list[Observation] = []
    for point in payload.get("dynamics") or []:
        raw_day = point.get("date")
        if not raw_day:
            continue
        day = date.fromisoformat(str(raw_day)[:10])
        count = float(point["count"])
        if count < 0:
            continue
        out.append(Observation(person_id, "yandex", day, count))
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
        headers={**headers, "User-Agent": USER_AGENT, "Content-type": "application/json"},
        method="POST",
    )
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
            retry_after = e.headers.get("Retry-After") if e.headers else None
            if retry_after and retry_after.isdigit():
                time.sleep(min(int(retry_after) + 1, 300))
                continue
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(min(2 ** attempt * 5, 300))
    raise RuntimeError(f"giving up on {url}")


def pull(
    start: date,
    end: date,
    cache_dir: Path,
    people: dict[str, str] | None = None,
    token: str | None = None,
    post: Callable[[str, dict, dict[str, str]], dict] | None = None,
    min_interval: float = MIN_INTERVAL_S,
) -> list[Observation]:
    """Fetch daily query counts for ``people`` over ``[start, end]``, cached per person."""
    people = load_people() if people is None else people
    creds = env_credentials(TOKEN_ENV)
    token = token or (creds or {}).get(TOKEN_ENV)
    if not token:
        return []
    post_fn = post or _http_post_json
    headers = {"Authorization": f"Bearer {token}"}
    day_dir = Path(cache_dir) / f"{start.isoformat()}_{end.isoformat()}"
    out: list[Observation] = []
    last = 0.0
    for pid, name in sorted(people.items()):
        q = phrase(name)
        if not q:
            continue
        path = day_dir / f"{pid}.json"
        if path.exists():
            payload = json.loads(path.read_text(encoding="utf-8"))
            out.extend(parse_dynamics(payload["response"], pid))
            continue
        body = {
            "phrase": q,
            "period": "daily",
            "fromDate": start.isoformat(),
            "toDate": end.isoformat(),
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
        out.extend(parse_dynamics(response, pid))
    out.sort(key=lambda o: (o.date, o.person_id))
    return out


class YandexSource(SnapshotSource):
    """Key-gated Yandex Wordstat plugin: opt-in, unscored until W4 weights."""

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
        super().__init__("yandex", lag_days=1, **kw)
        self.cache_dir = Path(cache_dir) if cache_dir is not None else Path(
            os.environ.get("POPINDEX_YANDEX_CACHE") or DEFAULT_CACHE
        )
        self._post = post
        self._today = today or (lambda: datetime.now(timezone.utc).date())
        self._people = people
        self.min_interval = min_interval

    def credentials_ready(self) -> bool:
        return env_credentials(TOKEN_ENV) is not None

    def credentials_hint(self) -> str:
        return f"set {TOKEN_ENV} (optional {CLIENT_ID_ENV} for access registration)"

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
        creds = env_credentials(TOKEN_ENV) or {}
        obs = pull(
            window_start,
            end,
            self.cache_dir,
            people=people,
            token=creds.get(TOKEN_ENV, "fixture-token"),
            post=self._post,
            min_interval=self.min_interval,
        )
        return [o for o in obs if start <= o.date <= end]


SOURCE = YandexSource()
