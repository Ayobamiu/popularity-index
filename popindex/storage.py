"""Partitioned, append-only snapshot storage (v2 layout). Stdlib only.

v1 layout (frozen, still accepted): ``data/snapshots/<source>.csv.gz``,
one file per source with header ``person_id,date,value``.

v2 layout (this module; see ``research/v2/W5-daily-storage.md`` "## Design")::

    data/v2/vintages/<source>/<YYYY-MM>/<YYYY-MM-DD>[.<n>].csv.gz  # committed, immutable
        # header: person_id,date,value,prev_value,status
        # status is one of: new, revised, missing
    data/v2/manifest/<source>.json      # committed: one entry per vintage
    data/v2-derived/obs/<source>/<YYYY-MM>.csv.gz  # gitignored, rebuilt from vintages
        # header: person_id,date,value (observation month partitions)

Every value string is carried through vintages and derived partitions
verbatim, so scores built from either layout are bit-for-bit identical.
All ``.csv.gz`` files are written deterministically (rows sorted,
``gzip`` ``mtime=0``, ``\\n`` newlines) and atomically (temp file +
``os.replace``), so re-running a migration on the same input gives
byte-identical files.

Which value the index uses when a source revises an old number is an
owner decision (research Q1, unanswered at the time of writing), so
folding takes an explicit ``policy``: ``"latest"`` (default) or
``"first"``. The seed migration below only writes ``new`` rows, for
which both policies agree.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import date, timedelta
from io import TextIOWrapper
from pathlib import Path

from popindex.types import Observation

ROOT = Path(__file__).resolve().parents[1]
V2_DIR = ROOT / "data" / "v2"
VINTAGES_DIR = V2_DIR / "vintages"
MANIFEST_DIR = V2_DIR / "manifest"
DERIVED_DIR = ROOT / "data" / "v2-derived"
OBS_DIR = DERIVED_DIR / "obs"

VINTAGE_HEADER = ("person_id", "date", "value", "prev_value", "status")
OBS_HEADER = ("person_id", "date", "value")
STATUSES = ("new", "revised", "missing")

_VINTAGE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:\.(\d+))?\.csv\.gz$")


@dataclass
class VintageRow:
    """One row of a vintage file. ``value``/``prev_value`` are raw strings."""

    person_id: str
    day: str  # observation date, ISO YYYY-MM-DD
    value: str  # "" exactly when status == "missing"
    prev_value: str  # "" for new rows
    status: str  # one of STATUSES


def _v2(v2_dir: Path | None) -> Path:
    return Path(v2_dir) if v2_dir is not None else V2_DIR


def _derived(derived_dir: Path | None) -> Path:
    return Path(derived_dir) if derived_dir is not None else DERIVED_DIR


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_csv_gz(path: Path, header: tuple[str, ...], rows: list[tuple[str, ...]]) -> None:
    """Write ``rows`` deterministically: sorted, ``\\n`` newlines, ``gzip`` ``mtime=0``.

    The write is atomic: a killed process leaves only a temp file behind.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", compresslevel=9, mtime=0, fileobj=raw) as gz:
                buf = TextIOWrapper(gz, encoding="utf-8", newline="")
                w = csv.writer(buf, lineterminator="\n")
                w.writerow(list(header))
                for row in sorted(rows):
                    w.writerow(list(row))
                buf.flush()
                buf.detach()  # leave the GzipFile context to close the stream
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_csv_gz(path: Path) -> list[dict[str, str]]:
    """Read a ``.csv.gz`` (or plain ``.csv``) file into a list of row dicts."""
    if path.suffix == ".gz":
        with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _parse_vintage_name(name: str) -> tuple[date, int] | None:
    m = _VINTAGE_RE.match(name)
    if not m:
        return None
    return date.fromisoformat(m.group(1)), int(m.group(2)) if m.group(2) else 1


def list_vintages(source: str, v2_dir: Path | None = None) -> list[Path]:
    """All vintage files for ``source``, oldest first."""
    base = _v2(v2_dir) / "vintages" / source
    if not base.is_dir():
        return []
    found: list[tuple[tuple[date, int], Path]] = []
    for path in base.rglob("*.csv.gz"):
        parsed = _parse_vintage_name(path.name)
        if parsed is not None:
            found.append((parsed, path))
    found.sort(key=lambda t: t[0])
    return [p for _, p in found]


def _check_row(row: VintageRow) -> None:
    if row.status not in STATUSES:
        raise ValueError(f"bad status {row.status!r} for {row.person_id} {row.day}")
    date.fromisoformat(row.day)  # raises on malformed dates
    if row.status == "missing":
        if row.value != "":
            raise ValueError(f"missing row must have empty value ({row.person_id} {row.day})")
    elif row.value == "":
        raise ValueError(f"{row.status} row must have a value ({row.person_id} {row.day})")
    if row.status == "new" and row.prev_value != "":
        raise ValueError(f"new row must have empty prev_value ({row.person_id} {row.day})")
    if row.status == "revised" and (row.prev_value == "" or row.prev_value == row.value):
        raise ValueError(f"revised row needs a differing prev_value ({row.person_id} {row.day})")


def write_vintage(
    source: str,
    retrieved: date,
    rows: list[VintageRow],
    raw: list[dict] | None = None,
    v2_dir: Path | None = None,
) -> Path | None:
    """Append one vintage for ``source`` retrieved on ``retrieved``.

    Returns the path written, the existing path when the same vintage
    already holds identical bytes (idempotent re-run), or ``None`` when
    ``rows`` is empty (no-op: nothing new to commit).
    """
    for row in rows:
        _check_row(row)
    if not rows:
        return None
    v2 = _v2(v2_dir)
    month_dir = v2 / "vintages" / source / retrieved.strftime("%Y-%m")
    first = month_dir / f"{retrieved.isoformat()}.csv.gz"
    payload = [tuple(getattr(r, f) for f in ("person_id", "day", "value", "prev_value", "status")) for r in rows]
    # Idempotency: same-day re-run with identical rows writes nothing.
    if first.exists():
        if _payload_matches(first, payload):
            _ensure_manifest_entry(source, first, retrieved, raw or [], v2)
            return first
        n = 2
        while (month_dir / f"{retrieved.isoformat()}.{n}.csv.gz").exists():
            cand = month_dir / f"{retrieved.isoformat()}.{n}.csv.gz"
            if _payload_matches(cand, payload):
                _ensure_manifest_entry(source, cand, retrieved, raw or [], v2)
                return cand
            n += 1
        target = month_dir / f"{retrieved.isoformat()}.{n}.csv.gz"
    else:
        target = first
    write_csv_gz(target, VINTAGE_HEADER, payload)
    _ensure_manifest_entry(source, target, retrieved, raw or [], v2)
    return target


def _payload_matches(path: Path, payload: list[tuple[str, ...]]) -> bool:
    want = sorted(payload)
    try:
        rows = read_csv_gz(path)
    except (OSError, EOFError):
        return False
    got = sorted(
        tuple(r.get(f, "") for f in ("person_id", "date", "value", "prev_value", "status")) for r in rows
    )
    return got == want


def manifest_path(source: str, v2_dir: Path | None = None) -> Path:
    return _v2(v2_dir) / "manifest" / f"{source}.json"


def load_manifest(source: str, v2_dir: Path | None = None) -> dict:
    path = manifest_path(source, v2_dir)
    if not path.exists():
        return {"source": source, "vintages": []}
    return json.loads(path.read_text(encoding="utf-8"))


def _save_manifest(source: str, manifest: dict, v2: Path) -> None:
    path = v2 / "manifest" / f"{source}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(manifest, f, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _vintage_rel(v2: Path, path: Path) -> str:
    try:
        return path.relative_to(v2).as_posix()
    except ValueError:
        return path.name


def _ensure_manifest_entry(
    source: str, path: Path, retrieved: date, raw: list[dict], v2: Path
) -> dict:
    """Create or refresh the manifest entry for ``path``. Returns the manifest."""
    manifest = load_manifest(source, v2)
    rel = _vintage_rel(v2, path)
    rows = read_csv_gz(path)
    days = sorted({r["date"] for r in rows}) if rows else []
    entry = {
        "file": rel,
        "retrieved": retrieved.isoformat(),
        "sha256": sha256_file(path),
        "rows": len(rows),
        "n_new": sum(1 for r in rows if r.get("status") == "new"),
        "n_revised": sum(1 for r in rows if r.get("status") == "revised"),
        "n_missing": sum(1 for r in rows if r.get("status") == "missing"),
        "days": days[:1] + days[-1:] if days else [],
        "raw": raw,
    }
    entries = [e for e in manifest.get("vintages", []) if e.get("file") != rel]
    entries.append(entry)
    entries.sort(key=lambda e: e.get("file", ""))
    manifest["vintages"] = entries
    _save_manifest(source, manifest, v2)
    return manifest


def evidence_bytes(doc: dict) -> bytes:
    return (json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8")


def write_evidence(source: str, day: date, doc: dict, v2_dir: Path | None = None) -> tuple[str, str]:
    """Commit one day's provenance evidence; append-only, like vintages.

    ``evidence/<source>/<YYYY-MM>/<day>.json`` the first time; when a later run
    sees different evidence for the same day (late data in the look-back), it is
    added as ``<day>.2.json``, ``<day>.3.json``, ... and earlier files are kept.
    Identical evidence writes nothing. Returns (path relative to v2, sha256).
    """
    v2 = _v2(v2_dir)
    data = evidence_bytes(doc)
    digest = hashlib.sha256(data).hexdigest()
    month_dir = v2 / "evidence" / source / day.strftime("%Y-%m")
    n = 1
    while True:
        path = month_dir / (f"{day.isoformat()}.json" if n == 1 else f"{day.isoformat()}.{n}.json")
        if not path.exists():
            break
        if path.read_bytes() == data:
            return _vintage_rel(v2, path), digest
        n += 1
    # A later version is written only when it differs from the newest one.
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)
    return _vintage_rel(v2, path), digest


def verify_evidence(source: str, v2_dir: Path | None = None) -> list[str]:
    """Every evidence file a manifest links must exist with the recorded sha256."""
    v2 = _v2(v2_dir)
    errors = []
    seen = set()
    for entry in load_manifest(source, v2).get("vintages", []):
        for r in entry.get("raw") or []:
            rel = r.get("evidence")
            if not rel or rel in seen:
                continue
            seen.add(rel)
            path = v2 / rel
            if not path.exists():
                errors.append(f"{source}: evidence {rel} missing")
            elif sha256_file(path) != r.get("sha256"):
                errors.append(f"{source}: evidence {rel} sha256 mismatch")
    return errors


def verify_vintages(source: str, v2_dir: Path | None = None) -> list[str]:
    """Check every committed vintage against the manifest. Returns errors ([] = ok)."""
    v2 = _v2(v2_dir)
    manifest = load_manifest(source, v2)
    errors: list[str] = []
    for entry in manifest.get("vintages", []):
        rel = entry.get("file", "")
        path = v2 / rel
        if not path.exists():
            errors.append(f"{rel}: file missing")
            continue
        if sha256_file(path) != entry.get("sha256"):
            errors.append(f"{rel}: sha256 mismatch (vintage was edited or corrupted)")
    for path in list_vintages(source, v2):
        if _vintage_rel(v2, path) not in {e.get("file") for e in manifest.get("vintages", [])}:
            errors.append(f"{_vintage_rel(v2, path)}: not recorded in manifest")
    return errors


def fold_vintages(
    source: str,
    v2_dir: Path | None = None,
    policy: str = "latest",
    as_of: date | None = None,
) -> dict[tuple[str, str], str]:
    """Fold vintages to current values: ``(person_id, date) -> value`` (raw strings).

    ``policy="latest"`` applies revisions in retrieval order (a ``missing``
    row deletes any earlier value); ``policy="first"`` keeps the first value
    ever seen. ``as_of`` folds only vintages retrieved on or before that day.
    """
    if policy not in ("latest", "first"):
        raise ValueError(f"unknown policy {policy!r} (want 'latest' or 'first')")
    state: dict[tuple[str, str], str] = {}
    for path in list_vintages(source, v2_dir):
        parsed = _parse_vintage_name(path.name)
        assert parsed is not None
        if as_of is not None and parsed[0] > as_of:
            continue
        for r in read_csv_gz(path):
            key = (r["person_id"], r["date"])
            if r.get("status") == "missing":
                if policy == "latest":
                    state.pop(key, None)
                continue
            if policy == "first" and key in state:
                continue
            state[key] = r["value"]
    return state


def recorded_missing(
    source: str,
    v2_dir: Path | None = None,
    as_of: date | None = None,
) -> set[tuple[str, str]]:
    """`(person_id, day)` pairs currently recorded as missing.

    Vintages fold oldest-first: a `missing` row marks the key, a later
    `new`/`revised` row (the day backfilled) supersedes the marker.
    ``as_of`` keeps only vintages retrieved on or before that day.
    """
    out: set[tuple[str, str]] = set()
    for path in list_vintages(source, v2_dir):
        parsed = _parse_vintage_name(path.name)
        assert parsed is not None
        if as_of is not None and parsed[0] > as_of:
            continue
        for r in read_csv_gz(path):
            key = (r.get("person_id", ""), r.get("date", ""))
            if r.get("status") == "missing":
                out.add(key)
            elif r.get("status") in ("new", "revised"):
                out.discard(key)
    return out


def revision_log(
    source: str,
    v2_dir: Path | None = None,
    as_of: date | None = None,
) -> list[dict[str, str]]:
    """Late-data history for ``source``, oldest first.

    One entry per `revised` row, per backfilled row (a `new` row that
    supersedes a `missing` marker), and per `missing` row that deletes a
    previously-seen value (upstream deletion). Ordinary on-time rows are not
    revisions and are absent. Each entry holds ``person_id``, ``date``,
    ``status``, ``value``, ``prev_value`` ("" for backfills), ``first_seen``
    (the retrieval date of the vintage that introduced the change) and the
    vintage path under ``vintage`` (relative to the v2 dir). ``as_of`` keeps
    only vintages retrieved on or before that day.
    """
    v2 = _v2(v2_dir)
    log: list[dict[str, str]] = []
    missing: set[tuple[str, str]] = set()
    last_value: dict[tuple[str, str], str] = {}
    for path in list_vintages(source, v2_dir):
        parsed = _parse_vintage_name(path.name)
        assert parsed is not None
        retrieved = parsed[0]
        if as_of is not None and retrieved > as_of:
            continue
        rel = _vintage_rel(v2, path)
        entries: list[dict[str, str]] = []
        for r in read_csv_gz(path):
            key = (r["person_id"], r["date"])
            status = r.get("status")
            if status == "revised":
                entries.append(
                    {
                        "person_id": key[0],
                        "date": key[1],
                        "status": "revised",
                        "value": r["value"],
                        "prev_value": r.get("prev_value", ""),
                        "first_seen": retrieved.isoformat(),
                        "vintage": rel,
                    }
                )
                missing.discard(key)
                last_value[key] = r["value"]
            elif status == "new":
                if key in missing:
                    entries.append(
                        {
                            "person_id": key[0],
                            "date": key[1],
                            "status": "new",
                            "value": r["value"],
                            "prev_value": "",
                            "first_seen": retrieved.isoformat(),
                            "vintage": rel,
                        }
                    )
                missing.discard(key)
                last_value[key] = r["value"]
            elif status == "missing":
                if key in last_value:
                    entries.append(
                        {
                            "person_id": key[0],
                            "date": key[1],
                            "status": "missing",
                            "value": "",
                            "prev_value": last_value.pop(key),
                            "first_seen": retrieved.isoformat(),
                            "vintage": rel,
                        }
                    )
                else:
                    missing.add(key)
        entries.sort(key=lambda e: (e["person_id"], e["date"], e["status"], e["value"]))
        log.extend(entries)
    return log


def gaps(
    source: str,
    v2_dir: Path | None = None,
    through: date | None = None,
) -> list[str]:
    """Days with no value for anyone: the outstanding gaps for ``source``.

    A day is a gap when it holds no value and either carries an explicit
    `missing` marker or sits strictly before the latest valued day (which
    also catches silent seed-era days that never had rows, v1 GDELT style).
    Days before the first known day are "not yet due", never gaps, and days
    past the latest known day are unfetched targets, not gaps. ``through``
    caps the scan (the updater passes the source's due day).
    """
    valued_days = {day for _, day in fold_vintages(source, v2_dir)}
    marked_days = {day for _, day in recorded_missing(source, v2_dir)}
    known = valued_days | marked_days
    if not known:
        return []
    end = max(known)
    if through is not None:
        end = min(end, through.isoformat())
    latest_valued = max(valued_days) if valued_days else None
    out: list[str] = []
    day = date.fromisoformat(min(known))
    last = date.fromisoformat(end)
    one = timedelta(days=1)
    while day <= last:
        iso = day.isoformat()
        if iso not in valued_days and (
            iso in marked_days or (latest_valued is not None and iso < latest_valued)
        ):
            out.append(iso)
        day += one
    return out


def rebuild_derived(
    source: str,
    v2_dir: Path | None = None,
    derived_dir: Path | None = None,
    policy: str = "latest",
) -> list[Path]:
    """Rebuild observation-month partitions from vintages. Returns files written."""
    folded = fold_vintages(source, v2_dir, policy)
    by_month: dict[str, list[tuple[str, str, str]]] = {}
    for (pid, day), value in folded.items():
        by_month.setdefault(day[:7], []).append((pid, day, value))
    out_dir = _derived(derived_dir) / "obs" / source
    written: list[Path] = []
    for month in sorted(by_month):
        path = out_dir / f"{month}.csv.gz"
        write_csv_gz(path, OBS_HEADER, by_month[month])
        written.append(path)
    # Stamp last (atomically): a run killed before this line leaves a stale
    # or missing stamp, so the next run rebuilds instead of trusting stale
    # partitions (red team R2 rt-late-data, attack E2).
    _write_stamp(out_dir / STAMP_NAME, _vintage_fingerprint(source, v2_dir, policy))
    return written


STAMP_NAME = "_stamp.json"


def _vintage_fingerprint(source: str, v2_dir: Path | None, policy: str) -> dict:
    v2 = _v2(v2_dir)
    return {
        "policy": policy,
        "vintages": [[_vintage_rel(v2, p), sha256_file(p)] for p in list_vintages(source, v2)],
    }


def _write_stamp(path: Path, stamp: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(stamp, f, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def derived_fresh(
    source: str,
    v2_dir: Path | None = None,
    derived_dir: Path | None = None,
    policy: str = "latest",
) -> bool:
    """True when the derived partitions were rebuilt from exactly the current vintages.

    Compares the stamp written by :func:`rebuild_derived` with the vintage
    files on disk (name + sha256) and the fold policy. Missing stamp = stale.
    """
    path = _derived(derived_dir) / "obs" / source / STAMP_NAME
    try:
        stamp = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return stamp == _vintage_fingerprint(source, v2_dir, policy)


def ensure_derived_fresh(
    source: str,
    v2_dir: Path | None = None,
    derived_dir: Path | None = None,
    policy: str = "latest",
) -> bool:
    """Rebuild derived partitions when stale. Returns True when a rebuild ran."""
    if not list_vintages(source, v2_dir) or derived_fresh(source, v2_dir, derived_dir, policy):
        return False
    base = _derived(derived_dir) / "obs" / source
    if base.is_dir():  # drop partitions for months the fold no longer has
        for old in base.glob("*.csv.gz"):
            old.unlink()
    rebuild_derived(source, v2_dir, derived_dir, policy)
    return True


def repair_manifest(source: str, v2_dir: Path | None = None) -> list[str]:
    """Record vintages that exist on disk but not in the manifest.

    A run killed between the vintage write and the manifest write leaves an
    orphan: its rows are already folded, so a resumed run diffs to nothing
    and would never record it (red team R2 rt-late-data, attack E1). The
    entry is rebuilt from the file itself; the raw-cache provenance of the
    killed run is lost, so ``raw`` is ``[]`` and ``recovered`` is true.
    Returns the repaired relative paths.
    """
    v2 = _v2(v2_dir)
    known = {e.get("file") for e in load_manifest(source, v2).get("vintages", [])}
    repaired: list[str] = []
    for path in list_vintages(source, v2):
        rel = _vintage_rel(v2, path)
        if rel in known:
            continue
        parsed = _parse_vintage_name(path.name)
        assert parsed is not None
        manifest = _ensure_manifest_entry(source, path, parsed[0], [], v2)
        for e in manifest["vintages"]:
            if e.get("file") == rel:
                e["recovered"] = True
        _save_manifest(source, manifest, v2)
        repaired.append(rel)
    return repaired


def latest_retrieved(source: str, v2_dir: Path | None = None) -> date | None:
    """Retrieval date of the newest vintage for ``source`` (None when none)."""
    paths = list_vintages(source, v2_dir)
    if not paths:
        return None
    parsed = _parse_vintage_name(paths[-1].name)
    assert parsed is not None
    return parsed[0]


def _months_in_range(start: date, end: date) -> set[str]:
    months = set()
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        months.add(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return months


def _derived_partitions(
    source: str, derived_dir: Path | None, start: date, end: date
) -> list[Path]:
    base = _derived(derived_dir) / "obs" / source
    if not base.is_dir():
        return []
    months = _months_in_range(start, end)
    return sorted(p for p in base.glob("*.csv.gz") if p.name[:7] in months)


def has_v2(
    source: str, v2_dir: Path | None = None, derived_dir: Path | None = None
) -> bool:
    """True when folded v2 state exists for ``source`` (derived or vintages)."""
    base = _derived(derived_dir) / "obs" / source
    if base.is_dir() and any(base.glob("*.csv.gz")):
        return True
    return bool(list_vintages(source, v2_dir))


def load_observations(
    source: str,
    start: date,
    end: date,
    person_ids: list[str] | None = None,
    v2_dir: Path | None = None,
    derived_dir: Path | None = None,
    policy: str = "latest",
    as_of: date | None = None,
) -> list[Observation]:
    """Observations for ``source`` with ``start <= date <= end`` from v2 state.

    Reads the derived month partitions when present, else folds the vintages
    directly. Values are parsed with ``float()`` exactly like the v1 reader,
    so identical rows give identical ``Observation`` objects.
    Derived partitions must be rebuilt after new vintages (see
    :func:`rebuild_derived`); a month with no partition is folded from the
    vintages instead of being silently dropped.
    ``as_of`` folds only vintages retrieved on or before that day (ignoring
    the derived partitions, which always reflect the latest fold), so any
    past index rebuilds exactly as it was published.
    """
    wanted = None if person_ids is None else set(person_ids)
    rows: list[tuple[str, str, str]] = []  # (person_id, date, value)
    if as_of is not None:
        folded = fold_vintages(source, v2_dir, policy, as_of)
        rows.extend((pid, day, value) for (pid, day), value in folded.items())
    else:
        parts = _derived_partitions(source, derived_dir, start, end)
        if parts and {p.name[:7] for p in parts} >= _months_in_range(start, end):
            for part in parts:
                for r in read_csv_gz(part):
                    rows.append((r["person_id"], r["date"], r["value"]))
        else:
            # Partial derived state (or none): take whichever requested months have
            # partitions and fold the rest from the vintages.
            for part in parts:
                for r in read_csv_gz(part):
                    rows.append((r["person_id"], r["date"], r["value"]))
            have = {p.name[:7] for p in parts}
            folded = fold_vintages(source, v2_dir, policy)
            rows.extend(
                (pid, day, value)
                for (pid, day), value in folded.items()
                if day[:7] not in have
            )
    out: list[Observation] = []
    for pid, day, value in rows:
        if wanted is not None and pid not in wanted:
            continue
        d = date.fromisoformat(day)
        if start <= d <= end and value not in ("", None):
            out.append(Observation(pid, source, d, float(value)))
    out.sort(key=lambda o: (o.date, o.person_id))
    return out


def seed_from_v1(
    source: str,
    v1_path: Path,
    retrieved: date,
    raw: list[dict] | None = None,
    v2_dir: Path | None = None,
) -> Path | None:
    """Seed v2 from a v1 snapshot: one vintage with every row ``status=new``.

    Value strings are copied verbatim, so the folded state is exactly the v1
    content. Returns the vintage path (or ``None`` for an empty snapshot).
    """
    rows = [
        VintageRow(r["person_id"], r["date"], r["value"], "", "new")
        for r in read_csv_gz(v1_path)
        if r.get("value") not in ("", None)
    ]
    return write_vintage(source, retrieved, rows, raw, v2_dir)
