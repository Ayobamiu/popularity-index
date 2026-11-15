"""Fixed, versioned reference pool (comparability C, pool rule A, quarterly).

Scores are percentiles against this pool (joiners cannot move others):
``popindex/index.py`` Step 2 reads the versioned ``<YYYY-Qn>.csv`` files written
here (``load_versions`` / ``version_for_day``). N, K and the stratification are
locked in ``decisions/w1-pool.md`` (delegated decision, owner standing rule
2026-11-09).

Pool membership = union of **only**:
  * top ``TOP_N_PER_SOURCE`` people per source over the prior calendar quarter
    (by summed raw attention when observations are supplied; otherwise empty),
  * a stratified sample of size ``STRATIFIED_SAMPLE_SIZE`` by region × field
    from the open-universe membership attributes.

Region/field attrs for the sample come from the rule-D snapshot (when it
carries them) plus ``people.csv`` overlays; every member gets at least
``(unknown, unknown)``. ``people.csv`` is **not** unioned into the pool.
"""

from __future__ import annotations

import bisect
import csv
import hashlib
import json
import os
import re
import tempfile
from collections import defaultdict
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

from popindex.universe import params
from popindex.universe.entry import universe_dir

CURRENT_NAME = "current.json"


def pool_dir(v2_dir: Path) -> Path:
    return universe_dir(v2_dir) / "pool"


def current_path(v2_dir: Path) -> Path:
    return pool_dir(v2_dir) / CURRENT_NAME


def quarter_id(day: date) -> str:
    """Calendar quarter label, e.g. ``2026-Q4``."""
    return f"{day.year}-Q{(day.month - 1) // 3 + 1}"


def prior_quarter_bounds(day: date) -> tuple[date, date, str]:
    """Inclusive [start, end] and id of the calendar quarter before ``day``'s."""
    q = (day.month - 1) // 3 + 1
    if q == 1:
        y, pq = day.year - 1, 4
    else:
        y, pq = day.year, q - 1
    start_month = 3 * (pq - 1) + 1
    start = date(y, start_month, 1)
    if pq == 4:
        end = date(y, 12, 31)
    else:
        end = date(y, start_month + 3, 1) - timedelta(days=1)
    return start, end, f"{y}-Q{pq}"


def load_current(v2_dir: Path) -> dict | None:
    path = current_path(v2_dir)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def needs_refresh(v2_dir: Path, today: date) -> bool:
    """True when no pool exists or its version is not today's quarter."""
    cur = load_current(v2_dir)
    if cur is None:
        return True
    return cur.get("version") != quarter_id(today)


def top_n_per_source(
    observations: list[tuple[str, str, float]],
    *,
    n: int = params.TOP_N_PER_SOURCE,
) -> dict[str, list[str]]:
    """``source -> top-n person_ids`` by summed value. ``observations`` are
    ``(source, person_id, value)`` already restricted to the base period.
    """
    totals: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for source, pid, value in observations:
        if value < 0:
            continue
        totals[source][pid] += float(value)
    out: dict[str, list[str]] = {}
    for source, people in totals.items():
        ranked = sorted(people, key=lambda p: (-people[p], p))
        out[source] = ranked[:n]
    return out


def stratified_sample(
    attrs: dict[str, tuple[str, str]],
    *,
    size: int = params.STRATIFIED_SAMPLE_SIZE,
    seed_key: str = "",
) -> list[str]:
    """Deterministic stratified sample by (region, field) (decisions/w1-pool.md).

    ``attrs`` maps qid -> (region, field). Within each stratum, people are
    ordered by ``sha256(seed_key + "|" + qid)`` (a keyed shuffle: the pool
    version is the key, so the draw changes each quarter and is not biased
    towards old, low-numbered Wikidata items); strata are walked in round-robin
    (equal allocation) so every region × field cell gets a turn before any cell
    gets a second pick. Fully determined by attrs, size and seed_key.
    """
    strata: dict[tuple[str, str], list[str]] = defaultdict(list)
    for qid, (region, field) in attrs.items():
        strata[(region or "unknown", field or "unknown")].append(qid)
    for key in strata:
        strata[key].sort(key=lambda q: (hashlib.sha256(f"{seed_key}|{q}".encode()).hexdigest(), q))
    keys = sorted(strata)
    if not keys or size <= 0:
        return []
    out: list[str] = []
    seen: set[str] = set()
    idx = {k: 0 for k in keys}
    while len(out) < size:
        progressed = False
        for k in keys:
            i = idx[k]
            bucket = strata[k]
            if i >= len(bucket):
                continue
            q = bucket[i]
            idx[k] = i + 1
            progressed = True
            if q not in seen:
                seen.add(q)
                out.append(q)
                if len(out) >= size:
                    break
        if not progressed:
            break
    return out


def build_pool_members(
    *,
    per_source_tops: dict[str, list[str]],
    sample: list[str],
) -> list[str]:
    """Union of per-source tops and the stratified sample (stable order)."""
    seen: set[str] = set()
    out: list[str] = []
    for source in sorted(per_source_tops):
        for q in per_source_tops[source]:
            if q not in seen:
                seen.add(q)
                out.append(q)
    for q in sample:
        if q not in seen:
            seen.add(q)
            out.append(q)
    return out


def write_pool(
    v2_dir: Path,
    *,
    today: date,
    members: list[str],
    base_start: date,
    base_end: date,
    base_quarter: str,
    per_source_tops: dict[str, list[str]],
    stratified: list[str],
    note: str | None = None,
) -> dict:
    """Write versioned CSV + meta + current.json pointer. Idempotent for same inputs."""
    version = quarter_id(today)
    root = pool_dir(v2_dir)
    root.mkdir(parents=True, exist_ok=True)
    csv_path = root / f"{version}.csv"
    text = "qid\n" + "".join(q + "\n" for q in members)
    _atomic_write_text(csv_path, text)
    payload = {
        "version": version,
        "refreshed": today.isoformat(),
        "refresh": params.POOL_REFRESH,
        "rule": "A",
        "base_quarter": base_quarter,
        "base_start": base_start.isoformat(),
        "base_end": base_end.isoformat(),
        "top_n_per_source": params.TOP_N_PER_SOURCE,
        "stratified_sample_size": params.STRATIFIED_SAMPLE_SIZE,
        "n_members": len(members),
        "n_from_tops": len({q for qs in per_source_tops.values() for q in qs}),
        "n_from_sample": len(stratified),
        "members_file": csv_path.name,
        "members": members,
    }
    if note:
        payload["note"] = note
    meta = {k: v for k, v in payload.items() if k != "members"}
    _atomic_write_text(root / f"{version}.meta.json", json.dumps(meta, indent=2, sort_keys=True) + "\n")
    _atomic_write_text(current_path(v2_dir), json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return payload


_VERSION_RE = re.compile(r"^(\d{4})-Q([1-4])\.csv$")


def load_versions(directory: Path) -> dict[str, frozenset[str]]:
    """``version -> member qids`` for every ``<YYYY-Qn>.csv`` in a pool directory."""
    out: dict[str, frozenset[str]] = {}
    d = Path(directory)
    if not d.is_dir():
        return out
    for path in sorted(d.iterdir()):
        if not _VERSION_RE.match(path.name):
            continue
        with path.open(newline="", encoding="utf-8") as f:
            out[path.stem] = frozenset(
                (r.get("qid") or "").strip() for r in csv.DictReader(f) if (r.get("qid") or "").strip()
            )
    return out


def version_for_day(versions: dict[str, frozenset[str]], day: date) -> frozenset[str] | None:
    """Pool in force on ``day``: the version of ``day``'s quarter, else the latest earlier
    version (a pool stays in force until it is refreshed). None before the first version."""
    want = quarter_id(day)
    best = None
    for v in sorted(versions):  # "YYYY-Qn" sorts chronologically
        if v <= want:
            best = v
    return versions[best] if best is not None else None


def load_pool_qids(v2_dir: Path) -> list[str]:
    cur = load_current(v2_dir)
    if cur is None:
        return []
    members = cur.get("members")
    if isinstance(members, list) and members:
        return [str(q) for q in members]
    name = cur.get("members_file")
    if not name:
        return []
    path = pool_dir(v2_dir) / str(name)
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return [(r.get("qid") or "").strip() for r in csv.DictReader(f) if (r.get("qid") or "").strip()]


def attrs_from_people_csv(people_csv: Path) -> dict[str, tuple[str, str]]:
    """qid -> (country-as-region, field) from the v1 reference CSV."""
    out: dict[str, tuple[str, str]] = {}
    if not people_csv.exists():
        return out
    with people_csv.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            q = (r.get("person_id") or "").strip()
            if not q:
                continue
            out[q] = ((r.get("country") or "unknown").strip(), (r.get("field") or "unknown").strip())
    return out


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# --- Scoring side (popindex/index.py Step 2; decisions/w1-pool.md) ---------------------------

_ROOT = Path(__file__).resolve().parents[2]
_POOL_DIR_OVERRIDE: list[Path] = []
_POOL_CACHE: dict[tuple, dict[str, frozenset[str]]] = {}


def reference_pool_dir() -> Path:
    """Directory of the versioned pool files used for scoring: the innermost
    ``use_reference_pool_dir`` override, else ``$POPINDEX_V2_DIR/universe/pool``, else the
    committed ``data/v2/universe/pool``."""
    if _POOL_DIR_OVERRIDE:
        return _POOL_DIR_OVERRIDE[-1]
    v2 = os.environ.get("POPINDEX_V2_DIR")
    return pool_dir(Path(v2) if v2 else _ROOT / "data" / "v2")


@contextmanager
def use_reference_pool_dir(path: Path):
    """Score against the pool files under ``path`` (the daily update passes its own v2 pool dir)."""
    _POOL_DIR_OVERRIDE.append(Path(path))
    try:
        yield
    finally:
        _POOL_DIR_OVERRIDE.pop()


def scoring_versions() -> dict[str, frozenset[str]]:
    """``load_versions(reference_pool_dir())``, cached on file names and mtimes."""
    d = reference_pool_dir()
    try:
        key = (str(d),) + tuple(sorted((f.name, f.stat().st_mtime_ns) for f in d.iterdir() if f.suffix == ".csv"))
    except OSError:
        return {}
    if key not in _POOL_CACHE:
        _POOL_CACHE.clear()
        _POOL_CACHE[key] = load_versions(d)
    return _POOL_CACHE[key]


def pool_percentiles(values: dict[str, float], ref: frozenset[str]) -> dict[str, float]:
    """Percentile against the reference pool members present in one cell: (L + E/2 + 1/2) / (n + 1).

    n = pool members the source reports that day, L = how many are below the value, E = how many
    equal it. A pool member gets exactly ``index._cell_percentiles`` inside the pool (r / (n + 1),
    ties averaged); anyone else lands between the pool members around them, strictly inside
    (0, 1), saturates past the pool's top member, and never shifts another person's percentile."""
    refv = sorted(v for p, v in values.items() if p in ref)
    n = len(refv)
    out: dict[str, float] = {}
    for p, v in values.items():
        lo, hi = bisect.bisect_left(refv, v), bisect.bisect_right(refv, v)
        out[p] = (lo + (hi - lo) / 2 + 0.5) / (n + 1)
    return out
