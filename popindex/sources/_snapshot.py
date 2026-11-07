"""Shared helper for snapshot-backed sources (offline, deterministic).

Layout, for a source called ``<name>``:

* ``data/snapshots/<name>.csv`` or ``data/snapshots/<name>.csv.gz`` with header
  ``person_id,date,value`` (date is ISO ``YYYY-MM-DD``; value is the raw attention count).
* ``data/snapshots/<name>.meta.json`` with ``{"source_url_template", "retrieved", "window"}``
  documenting where and when the raw pull came from.

A plugin module then needs only::

    from popindex.sources._snapshot import SnapshotSource
    SOURCE = SnapshotSource("myplatform")
"""

from __future__ import annotations

import csv
import gzip
import json
from datetime import date
from pathlib import Path

from popindex import storage
from popindex.types import Observation

SNAPSHOT_DIR = Path(__file__).resolve().parents[2] / "data" / "snapshots"


class SnapshotSource:
    """A source whose fetch() reads a committed snapshot instead of the network.

    Reads the v2 partitioned layout (``popindex.storage``) when vintages or
    derived partitions exist for this source, and otherwise falls back to the
    v1 single file ``<directory>/<name>.csv[.gz]``. Pass ``use_v2=False`` to
    force the v1 file.
    """

    def __init__(
        self,
        name: str,
        directory: Path | None = None,
        v2_dir: Path | None = None,
        derived_dir: Path | None = None,
        use_v2: bool = True,
        lag_days: int | None = None,
    ):
        self.name = name
        self.directory = Path(directory) if directory is not None else SNAPSHOT_DIR
        self.v2_dir = Path(v2_dir) if v2_dir is not None else None
        self.derived_dir = Path(derived_dir) if derived_dir is not None else None
        self.use_v2 = use_v2
        #: Publication lag in days for the daily update (None = updater default).
        self.lag_days = lag_days
        self._v1_cache: tuple[Path, int, int, list] | None = None

    @property
    def path(self) -> Path:
        plain = self.directory / f"{self.name}.csv"
        gz = self.directory / f"{self.name}.csv.gz"
        return plain if plain.exists() or not gz.exists() else gz

    @property
    def meta_path(self) -> Path:
        return self.directory / f"{self.name}.meta.json"

    def meta(self) -> dict:
        return json.loads(self.meta_path.read_text()) if self.meta_path.exists() else {}

    def _rows(self):
        path = self.path
        if not path.exists():
            return
        if path.suffix == ".gz":
            with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
                yield from csv.DictReader(f)
        else:
            with path.open(newline="", encoding="utf-8") as f:
                yield from csv.DictReader(f)

    def fetch(self, person_ids: list[str] | None, start: date, end: date) -> list[Observation]:
        """Observations for the given people (None = everyone) with start <= date <= end."""
        if self.use_v2 and storage.has_v2(self.name, self.v2_dir, self.derived_dir):
            return storage.load_observations(
                self.name, start, end, person_ids, self.v2_dir, self.derived_dir
            )
        return self._fetch_v1(person_ids, start, end)

    def _v1_rows(self) -> list[tuple[str, date, str]]:
        """Parsed ``(person_id, date, value)`` rows of the origin v1 file.

        Memoized per file identity (path, mtime, size) so the daily update's
        per-day fetches scan the snapshot once per process.
        """
        path = self.path
        try:
            stat = path.stat()
        except OSError:
            return []
        key = (path, stat.st_mtime_ns, stat.st_size)
        if self._v1_cache is not None and self._v1_cache[:3] == key:
            return self._v1_cache[3]
        rows = [
            (row["person_id"], date.fromisoformat(row["date"]), row["value"])
            for row in self._rows()
            if row.get("value") not in ("", None)
        ]
        self._v1_cache = (path, stat.st_mtime_ns, stat.st_size, rows)
        return rows

    def _fetch_v1(
        self, person_ids: list[str] | None, start: date, end: date
    ) -> list[Observation]:
        wanted = None if person_ids is None else set(person_ids)
        out = [
            Observation(pid, self.name, d, float(value))
            for pid, d, value in self._v1_rows()
            if (wanted is None or pid in wanted) and start <= d <= end
        ]
        out.sort(key=lambda o: (o.date, o.person_id))
        return out

    def fetch_latest(
        self, person_ids: list[str] | None, start: date, end: date
    ) -> list[Observation]:
        """Latest available values for the daily update.

        Snapshot-backed sources serve their origin v1 file (bypassing v2
        state), so the updater diffs the origin against what is stored. Live
        sources will override this hook with real network fetches.
        """
        return self._fetch_v1(person_ids, start, end)

    def latest_available(self) -> date | None:
        """Maximum day present in the origin v1 file (None when absent)."""
        days = [d for _, d, _ in self._v1_rows()]
        return max(days) if days else None
