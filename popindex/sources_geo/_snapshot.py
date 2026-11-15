"""Snapshot-backed located sources (offline, deterministic).

Layout for a located source ``<name>``:

* ``data/snapshots/<name>.csv`` or ``.csv.gz`` with header
  ``person_id,date,location,value`` (ISO ``YYYY-MM-DD``; ``location`` =
  ISO 3166-1 alpha-2; ``value`` = raw attention count in that country).
* ``data/snapshots/<name>.meta.json`` documenting the upstream pull.
"""

from __future__ import annotations

import csv
import gzip
import json
from datetime import date
from pathlib import Path

from popindex.types_v2 import LocatedObservation

SNAPSHOT_DIR = Path(__file__).resolve().parents[2] / "data" / "snapshots"


class LocatedSnapshotSource:
    """Located source whose ``fetch()`` reads a committed snapshot."""

    location_scheme = "ISO3166-1"

    def __init__(self, name: str, directory: Path | None = None):
        self.name = name
        self.directory = Path(directory) if directory is not None else SNAPSHOT_DIR
        self._cache: tuple[Path, int, int, list] | None = None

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

    def _rows(self) -> list[tuple[str, date, str, str]]:
        path = self.path
        try:
            stat = path.stat()
        except OSError:
            return []
        key = (path, stat.st_mtime_ns, stat.st_size)
        if self._cache is not None and self._cache[:3] == key:
            return self._cache[3]
        opener = gzip.open if path.suffix == ".gz" else open
        rows: list[tuple[str, date, str, str]] = []
        with opener(path, "rt", newline="", encoding="utf-8") as f:  # type: ignore[arg-type]
            for row in csv.DictReader(f):
                if row.get("value") in ("", None) or not row.get("location"):
                    continue
                rows.append(
                    (
                        row["person_id"],
                        date.fromisoformat(row["date"]),
                        row["location"].strip().upper(),
                        row["value"],
                    )
                )
        self._cache = (path, stat.st_mtime_ns, stat.st_size, rows)
        return rows

    def fetch(self, person_ids: list[str] | None, start: date, end: date) -> list[LocatedObservation]:
        wanted = None if person_ids is None else set(person_ids)
        out = [
            LocatedObservation(pid, self.name, d, float(value), loc)
            for pid, d, loc, value in self._rows()
            if (wanted is None or pid in wanted) and start <= d <= end
        ]
        out.sort(key=lambda o: (o.date, o.location, o.person_id))
        return out
