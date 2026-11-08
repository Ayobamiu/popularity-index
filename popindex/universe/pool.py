"""Fixed, versioned reference pool (comparability C, pool rule A, quarterly).

Scores will eventually be percentiles against this pool (joiners cannot move
others). This module only maintains pool membership; ``popindex/index.py`` is
unchanged until N/K/stratification are owner-locked for a scoring switch.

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

import csv
import json
import os
import tempfile
from collections import defaultdict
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
    """Deterministic stratified sample by (region, field).

    ``attrs`` maps qid -> (region, field). Within each stratum, people are
    sorted by qid; strata are walked in round-robin so every cell gets a turn
    before any cell gets a second pick. ``seed_key`` only affects the docstring
    version stamp (selection itself is fully determined by attrs + size).
    """
    del seed_key  # reserved for future keyed shuffles; keep selection stable
    strata: dict[tuple[str, str], list[str]] = defaultdict(list)
    for qid, (region, field) in attrs.items():
        strata[(region or "unknown", field or "unknown")].append(qid)
    for key in strata:
        strata[key].sort()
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
) -> dict:
    """Write versioned CSV + current.json pointer. Idempotent for same inputs."""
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
    _atomic_write_text(current_path(v2_dir), json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return payload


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
