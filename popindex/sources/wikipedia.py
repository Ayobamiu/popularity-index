"""Wikipedia pageviews source.

``fetch()`` reads committed data (v2 vintages, else the v1 snapshot), offline.
``fetch_latest()`` (the daily update) reads Wikimedia's *pageview complete*
daily dump: one file per day holding every article in every language
(https://dumps.wikimedia.org/other/pageview_complete/, CC0). One download per
day replaces one throttled REST request per article, so the cost of a day does
not grow with the number of people ranked.

Definition (unchanged from the v1 REST recipe, scripts/refresh_wikipedia.py):
value(person, day) = user-agent pageviews, all access methods, summed over
the person's article titles (``data/v2/wikipedia_titles.csv.gz``: English
plus the fixed top-10 language editions, from Wikidata sitelinks) and their
W3 C2-unique redirect titles. A title with no row in the dump has 0 views.

Cache (``.popindex-cache/``, gitignored):
* ``wikipedia-dumps/pageviews-YYYYMMDD-user.bz2``: raw dump, kept
  ``KEEP_DUMP_DAYS`` days so the updater's 7-day look-back never re-downloads.
* ``wikipedia-extract/YYYY-MM-DD.json``: the day's extract (views per matched title)
  with the dump's URL, size and sha256, so any day can be re-verified against
  Wikimedia's permanent archive.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from popindex.sources._snapshot import SnapshotSource
from popindex.types import Observation

ROOT = Path(__file__).resolve().parents[2]
TITLES = ROOT / "data" / "v2" / "wikipedia_titles.csv.gz"
DEFAULT_CACHE = ROOT / ".popindex-cache"
DUMP_URL = "https://dumps.wikimedia.org/other/pageview_complete/{y}/{y}-{m}/pageviews-{ymd}-user.bz2"
USER_AGENT = "popindex/0.3 (+https://github.com/Ayobamiu/popularity-index/issues)"
KEEP_DUMP_DAYS = 8
CHUNK = 1 << 20


def load_titles(path: Path = TITLES) -> dict[bytes, str]:
    """Dump key ``b"<lang>.wikipedia <Title_with_underscores>"`` -> QID."""
    out: dict[bytes, str] = {}
    with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = f"{row['lang']}.wikipedia {row['title'].replace(' ', '_')}".encode()
            out[key] = row["qid"]
    return out


def titles_digest(titles: dict[bytes, str]) -> str:
    h = hashlib.sha256()
    for k in sorted(titles):
        h.update(k + b"\t" + titles[k].encode() + b"\n")
    return h.hexdigest()[:16]


def dump_url(day: date) -> str:
    return DUMP_URL.format(y=f"{day:%Y}", m=f"{day:%m}", ymd=f"{day:%Y%m%d}")


def download(url: str, dest: Path, retries: int = 5) -> None:
    """Resumable download (HTTP Range) to ``dest``; verifies the final size."""
    part = dest.with_suffix(dest.suffix + ".part")
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(retries):
        have = part.stat().st_size if part.exists() else 0
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        if have:
            req.add_header("Range", f"bytes={have}-")
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                if have and r.status != 206:  # server ignored Range: start over
                    have = 0
                total = have + int(r.headers.get("Content-Length", 0))
                with part.open("ab" if have else "wb") as f:
                    shutil.copyfileobj(r, f, CHUNK)
            if part.stat().st_size == total:
                part.rename(dest)
                return
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise FileNotFoundError(url) from e
            if e.code == 416:  # already complete
                part.rename(dest)
                return
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(min(60, 2 ** attempt * 5))
    raise RuntimeError(f"download failed after {retries} attempts: {url}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def scan(dump: Path, keys: set[bytes]) -> dict[str, int]:
    """One pass over the dump: summed daily totals for every wanted title.

    ``bzip2 -dc`` decompresses in its own process (the floor, ~40s/day) while
    this loop does one set lookup per line, so cost is flat in ``len(keys)``.
    The daily total is the second-to-last field (rows without a page id have
    one column fewer; access method rows are summed = all-access).
    """
    views: dict[bytes, int] = {}
    proc = subprocess.Popen(["bzip2", "-dc", str(dump)], stdout=subprocess.PIPE, bufsize=CHUNK)
    assert proc.stdout is not None
    for line in proc.stdout:
        sp = line.find(b" ")
        sp2 = line.find(b" ", sp + 1)
        key = line[:sp2]
        if key in keys:
            parts = line.split()
            views[key] = views.get(key, 0) + int(parts[-2])
    if proc.wait() != 0:
        raise RuntimeError(f"bzip2 failed on {dump}")
    return {k.decode(): v for k, v in sorted(views.items())}


# Own folder: the updater keeps its per-day files at <cache>/wikipedia/<day>.json.
EXTRACT_DIR = "wikipedia-extract"


class WikipediaSource(SnapshotSource):
    """Committed data for ``fetch()``; the daily dump for ``fetch_latest()``."""

    def __init__(self, cache_dir: Path | None = None, titles_path: Path = TITLES,
                 today: Callable[[], date] | None = None,
                 fetch_dump: Callable[[str, Path], None] = download, **kw):
        super().__init__("wikipedia", lag_days=1, **kw)
        self.cache = Path(cache_dir or os.environ.get("POPINDEX_CACHE") or DEFAULT_CACHE)
        self.titles_path = Path(titles_path)
        self._today = today or (lambda: datetime.now(timezone.utc).date())
        self._fetch_dump = fetch_dump
        self._titles: dict[bytes, str] | None = None

    def titles(self) -> dict[bytes, str]:
        if self._titles is None:
            self._titles = load_titles(self.titles_path)
        return self._titles

    def latest_available(self) -> date | None:
        snap = super().latest_available()
        live = self._today() - timedelta(days=self.lag_days)
        return max(d for d in (snap, live) if d is not None)

    def extract(self, day: date) -> dict | None:
        """The day's extract, from cache when built for the same title set.

        None when Wikimedia has not published the day's dump yet (it appears
        during the following day); the updater retries the day on its next run.
        """
        titles = self.titles()
        digest = titles_digest(titles)
        out = self.cache / EXTRACT_DIR / f"{day.isoformat()}.json"
        if out.exists():
            cached = json.loads(out.read_text())
            if cached.get("titles_digest") == digest:
                return cached
        url = dump_url(day)
        dump = self.cache / "wikipedia-dumps" / url.rsplit("/", 1)[1]
        if not dump.exists():
            try:
                self._fetch_dump(url, dump)
            except FileNotFoundError:
                return None
        t0 = time.monotonic()
        views = scan(dump, set(titles))
        payload = {
            "date": day.isoformat(), "url": url, "bytes": dump.stat().st_size,
            "sha256": sha256_file(dump), "titles_digest": digest, "n_titles": len(titles),
            "scan_seconds": round(time.monotonic() - t0, 1), "views": views,
        }
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True))
        tmp.replace(out)
        self._prune_dumps()
        return payload

    def evidence(self, day: date) -> dict | None:
        """The public file the day's counts were read from (committed by the updater)."""
        snap_end = super().latest_available()
        f = self.cache / EXTRACT_DIR / f"{day.isoformat()}.json"
        if (snap_end is not None and day <= snap_end) or not f.exists():
            return None
        d = json.loads(f.read_text())
        return {"source": "wikipedia", "day": day.isoformat(),
                "file": {"url": d["url"], "bytes": d["bytes"], "sha256": d["sha256"]},
                "titles_file": "data/v2/wikipedia_titles.csv.gz",
                "titles_digest": d["titles_digest"], "n_titles": d["n_titles"],
                "check": "download the file, compare sha256, and sum the views of each "
                         "person's titles listed in titles_file"}

    def _prune_dumps(self) -> None:
        cutoff = self._today() - timedelta(days=KEEP_DUMP_DAYS)
        for f in (self.cache / "wikipedia-dumps").glob("pageviews-*-user.bz2"):
            try:
                d = datetime.strptime(f.name[10:18], "%Y%m%d").date()
            except ValueError:
                continue
            if d < cutoff:
                f.unlink(missing_ok=True)

    def fetch_latest(self, person_ids, start: date, end: date) -> list[Observation]:
        snap_end = super().latest_available()
        titles = self.titles()
        wanted = None if person_ids is None else set(person_ids)
        people = sorted({q for q in titles.values() if wanted is None or q in wanted})
        obs: list[Observation] = []
        day = start
        while day <= end:
            if snap_end is not None and day <= snap_end:
                obs.extend(self._fetch_v1(person_ids, day, day))
            else:
                doc = self.extract(day)
                if doc is None:  # not published yet = no rows (a gap, retried)
                    day += timedelta(days=1)
                    continue
                views = doc["views"]
                per: dict[str, int] = dict.fromkeys(people, 0)
                for key, v in views.items():
                    q = titles.get(key.encode())
                    if q in per:
                        per[q] += v
                obs.extend(Observation(q, "wikipedia", day, float(per[q])) for q in people)
            day += timedelta(days=1)
        obs.sort(key=lambda o: (o.date, o.person_id))
        return obs


SOURCE = WikipediaSource()
