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
    ):
        self.name = name
        self.directory = Path(directory) if directory is not None else SNAPSHOT_DIR
        self.v2_dir = Path(v2_dir) if v2_dir is not None else None
        self.derived_dir = Path(derived_dir) if derived_dir is not None else None
        self.use_v2 = use_v2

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
        wanted = None if person_ids is None else set(person_ids)
        out = []
        for row in self._rows():
            pid = row["person_id"]
            if wanted is not None and pid not in wanted:
                continue
            d = date.fromisoformat(row["date"])
            if start <= d <= end and row["value"] not in ("", None):
                out.append(Observation(pid, self.name, d, float(row["value"])))
        out.sort(key=lambda o: (o.date, o.person_id))
        return out
