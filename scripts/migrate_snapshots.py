#!/usr/bin/env python3
"""Seed the v2 partitioned layout from v1 single-file snapshots.

For every ``<source>.csv[.gz]`` in ``data/snapshots/`` this writes one seed
vintage (every row ``status=new``, value strings copied verbatim) under
``data/v2/vintages/``, records it in ``data/v2/manifest/<source>.json``, and
rebuilds the gitignored derived month partitions under
``data/v2-derived/obs/``.

The seed vintage is dated by each snapshot's own ``.meta.json`` ``retrieved``
day, so the manifest says when the numbers were actually pulled. Sources that
already have vintages are skipped unless ``--force`` is given (which deletes
that source's vintages first; only for re-running a migration, never for
published vintages).

Stdlib only. Idempotent: re-running without ``--force`` changes nothing.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from popindex import storage  # noqa: E402

SOURCES = ("bluesky", "gdelt", "hackernews", "wikipedia")


def _retrieved_day(snap_dir: Path, source: str) -> date:
    meta = snap_dir / f"{source}.meta.json"
    if meta.exists():
        try:
            raw = json.loads(meta.read_text(encoding="utf-8")).get("retrieved", "")
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).date()
        except (ValueError, TypeError):
            pass
    return datetime.now(timezone.utc).date()


def _v1_path(snap_dir: Path, source: str) -> Path | None:
    plain, gz = snap_dir / f"{source}.csv", snap_dir / f"{source}.csv.gz"
    if plain.exists():
        return plain
    return gz if gz.exists() else None


def migrate(
    snap_dir: Path,
    v2_dir: Path,
    derived_dir: Path,
    retrieved: date | None,
    force: bool,
) -> dict[str, str]:
    report: dict[str, str] = {}
    for source in SOURCES:
        v1 = _v1_path(snap_dir, source)
        if v1 is None:
            report[source] = "no v1 snapshot, skipped"
            continue
        if storage.list_vintages(source, v2_dir):
            if not force:
                report[source] = "vintages exist, skipped (use --force to reseed)"
                continue
            shutil.rmtree(v2_dir / "vintages" / source, ignore_errors=True)
            manifest = storage.manifest_path(source, v2_dir)
            if manifest.exists():
                manifest.unlink()
        day = retrieved or _retrieved_day(snap_dir, source)
        vintage = storage.seed_from_v1(source, v1, day, v2_dir=v2_dir)
        parts = storage.rebuild_derived(source, v2_dir, derived_dir)
        report[source] = f"seeded {vintage.name} + {len(parts)} month partitions"
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Seed v2 storage from v1 snapshots.")
    ap.add_argument("--snapshots", type=Path, default=ROOT / "data" / "snapshots")
    ap.add_argument("--v2", type=Path, default=storage.V2_DIR)
    ap.add_argument("--derived", type=Path, default=storage.DERIVED_DIR)
    ap.add_argument("--retrieved", type=date.fromisoformat, default=None,
                    help="retrieval day for the seed vintages (default: each .meta.json day)")
    ap.add_argument("--force", action="store_true", help="reseed sources that have vintages")
    args = ap.parse_args(argv)
    for source, msg in migrate(args.snapshots, args.v2, args.derived, args.retrieved, args.force).items():
        print(f"{source}: {msg}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
