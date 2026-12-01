"""GDELT news-mention source.

``fetch()`` reads committed data (v2 vintages, else the v1 snapshot), offline.
``fetch_latest()`` (the daily update) reads the day's GDELT 1.0 GKG file
(``https://data.gdeltproject.org/gkg/YYYYMMDD.gkg.csv.zip``, one row per
article, every article GDELT saw that day) and counts everyone in one pass
under owner-approved policy P (``popindex.sources.gdelt_gkg``). This is the
same route and parser that produced the committed snapshot
(``scripts/refresh_gdelt.py --route bulk``); one file per day, so the cost of
a day does not grow with the number of people ranked.

Cache: ``.popindex-cache/gdelt-extract/YYYY-MM-DD.json`` (counts, URL, sha256 and the
matcher stamp; a cache made under another alias table or policy is rebuilt).
The zip itself is not kept: GDELT serves it permanently and the sha256 pins it.
"""

from __future__ import annotations

import json
import os
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from popindex.names import policy
from popindex.sources import gdelt_gkg
from popindex.sources._snapshot import SnapshotSource
from popindex.sources.wikipedia import DEFAULT_CACHE, download, sha256_file
from popindex.types import Observation

URL = "https://data.gdeltproject.org/gkg/{ymd}.gkg.csv.zip"
# Own folder: the updater keeps its per-day files at <cache>/gdelt/<day>.json.
EXTRACT_DIR = "gdelt-extract"


def matcher_stamp() -> dict:
    """Same stamp as scripts/refresh_gdelt.py: what the counts were derived with."""
    params, aliases = policy.matcher_stamp_parts()
    return {
        "matcher": gdelt_gkg.MATCHER_ID,
        "policy": "P",
        "parameters_sha256": params,
        "aliases_sha256": aliases,
        "context_fields": list(gdelt_gkg.CONTEXT_FIELDS),
    }


class GdeltSource(SnapshotSource):
    def __init__(self, cache_dir: Path | None = None,
                 today: Callable[[], date] | None = None,
                 fetch_file: Callable[[str, Path], None] = download, **kw):
        super().__init__("gdelt", lag_days=1, **kw)
        self.cache = Path(cache_dir or os.environ.get("POPINDEX_CACHE") or DEFAULT_CACHE)
        self._today = today or (lambda: datetime.now(timezone.utc).date())
        self._fetch_file = fetch_file
        self._index = None
        self._stamp: dict | None = None

    def latest_available(self) -> date | None:
        snap = super().latest_available()
        live = self._today() - timedelta(days=self.lag_days)
        return max(d for d in (snap, live) if d is not None)

    def extract(self, day: date) -> dict | None:
        """The day's counts (cached), or None when GDELT has no file for it."""
        if self._stamp is None:
            self._stamp = matcher_stamp()
        out = self.cache / EXTRACT_DIR / f"{day.isoformat()}.json"
        if out.exists():
            doc = json.loads(out.read_text())
            if doc.get("stamp") == self._stamp:
                return doc
        url = URL.format(ymd=f"{day:%Y%m%d}")
        tmp = self.cache / EXTRACT_DIR / f"{day.isoformat()}.zip"
        try:
            self._fetch_file(url, tmp)
        except FileNotFoundError:
            return None
        try:
            if self._index is None:
                self._index = policy.load_index()
            t0 = time.monotonic()
            counts, n_rows = gdelt_gkg.parse_gkg_zip(tmp, self._index)
            doc = {"day": day.isoformat(), "status": "ok", "url": url,
                   "bytes": tmp.stat().st_size, "sha256": sha256_file(tmp),
                   "n_rows": n_rows, "stamp": self._stamp,
                   "scan_seconds": round(time.monotonic() - t0, 1),
                   "counts": dict(sorted(counts.items()))}
        finally:
            tmp.unlink(missing_ok=True)
        part = out.with_suffix(".tmp")
        part.write_text(json.dumps(doc, sort_keys=True))
        part.replace(out)
        return doc

    def evidence(self, day: date) -> dict | None:
        """The public file the day's counts were read from (committed by the updater)."""
        snap_end = super().latest_available()
        f = self.cache / EXTRACT_DIR / f"{day.isoformat()}.json"
        if (snap_end is not None and day <= snap_end) or not f.exists():
            return None
        d = json.loads(f.read_text())
        return {"source": "gdelt", "day": day.isoformat(),
                "file": {"url": d["url"], "bytes": d["bytes"], "sha256": d["sha256"]},
                "n_rows": d["n_rows"], "matcher": d["stamp"],
                "check": "download the file, compare sha256, count articles naming each person "
                         "under policy P (popindex/sources/gdelt_gkg.py)"}

    def fetch_latest(self, person_ids, start: date, end: date) -> list[Observation]:
        snap_end = super().latest_available()
        people = person_ids
        if people is None:
            people = sorted({o.person_id for o in self._fetch_v1(None, snap_end, snap_end)}) \
                if snap_end else []
        obs: list[Observation] = []
        day = start
        while day <= end:
            if snap_end is not None and day <= snap_end:
                obs.extend(self._fetch_v1(person_ids, day, day))
            else:
                doc = self.extract(day)
                if doc is not None:  # no file = no rows (a gap, retried by the updater)
                    c = doc["counts"]
                    obs.extend(Observation(q, "gdelt", day, float(c.get(q, 0))) for q in people)
            day += timedelta(days=1)
        obs.sort(key=lambda o: (o.date, o.person_id))
        return obs


SOURCE = GdeltSource()
