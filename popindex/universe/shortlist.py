"""Mechanical daily shortlist for per-person API platforms (entry rule D).

Shortlist = fixed reference pool ∪ people surfaced in the last N days ∪
yesterday's bulk-score top K. People outside the shortlist score 0 on API
platforms (same "missing = 0" rule as v1).
"""

from __future__ import annotations

import csv
import json
import os
import tempfile
from datetime import date, timedelta
from pathlib import Path

from popindex.universe import params
from popindex.universe.entry import universe_dir


def surfaced_dir(v2_dir: Path) -> Path:
    return universe_dir(v2_dir) / "surfaced"


def shortlist_dir(v2_dir: Path) -> Path:
    return universe_dir(v2_dir) / "shortlist"


def record_surfaced(v2_dir: Path, day: date, qids: list[str]) -> Path:
    """Write the day's surfaced human QIDs (deterministic, sorted, unique)."""
    path = surfaced_dir(v2_dir) / f"{day.isoformat()}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    unique = sorted({q for q in qids if q})
    text = "qid\n" + "".join(q + "\n" for q in unique)
    _atomic_write_text(path, text)
    return path


def load_surfaced_window(v2_dir: Path, today: date, window_days: int = params.SHORTLIST_SURFACED_DAYS) -> set[str]:
    """Union of surfaced QIDs over ``[today - window_days + 1, today]``."""
    out: set[str] = set()
    root = surfaced_dir(v2_dir)
    if not root.is_dir():
        return out
    for back in range(window_days):
        day = today - timedelta(days=back)
        path = root / f"{day.isoformat()}.csv"
        if not path.exists():
            continue
        with path.open(newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                q = (r.get("qid") or "").strip()
                if q:
                    out.add(q)
    return out


def yesterday_top_k(
    scores_dir: Path | None,
    k: int = params.YESTERDAY_TOP_K,
    *,
    today: date | None = None,
) -> list[str]:
    """Top-K person_ids by score on ``today - 1 day``.

    Prefers ``history.csv.gz`` for that calendar day so a same-day re-run of
    the updater (which rewrites ``latest.json``) stays byte-identical. Falls
    back to ``latest.json`` only when ``today`` is omitted (test helper).
    """
    if scores_dir is None:
        return []
    root = Path(scores_dir)
    if today is not None:
        target = (today - timedelta(days=1)).isoformat()
        hist = root / "history.csv.gz"
        if hist.exists():
            import gzip

            scored: list[tuple[float, str]] = []
            try:
                with gzip.open(hist, "rt", encoding="utf-8", newline="") as f:
                    for r in csv.DictReader(f):
                        if (r.get("date") or "") != target:
                            continue
                        pid = (r.get("person_id") or "").strip()
                        if not pid:
                            continue
                        try:
                            scored.append((float(r["score"]), pid))
                        except (KeyError, ValueError):
                            continue
            except OSError:
                scored = []
            if scored:
                scored.sort(key=lambda t: (-t[0], t[1]))
                return [pid for _, pid in scored[:k]]
        return []
    path = root / "latest.json"
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rows = payload.get("rows") or []
    out: list[str] = []
    for r in rows:
        pid = (r.get("person_id") or "").strip()
        if pid:
            out.append(pid)
        if len(out) >= k:
            break
    return out


def build_shortlist(
    *,
    pool_qids: list[str],
    surfaced: set[str],
    top_k: list[str],
) -> list[str]:
    """Ordered unique shortlist: pool first, then top-K, then surfaced (sorted)."""
    seen: set[str] = set()
    out: list[str] = []
    for q in list(pool_qids) + list(top_k) + sorted(surfaced):
        if not q or q in seen:
            continue
        seen.add(q)
        out.append(q)
    return out


def write_shortlist(v2_dir: Path, day: date, qids: list[str]) -> Path:
    path = shortlist_dir(v2_dir) / f"{day.isoformat()}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "qid\n" + "".join(q + "\n" for q in qids)
    _atomic_write_text(path, text)
    return path


def load_shortlist(v2_dir: Path, day: date) -> list[str]:
    path = shortlist_dir(v2_dir) / f"{day.isoformat()}.csv"
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return [(r.get("qid") or "").strip() for r in csv.DictReader(f) if (r.get("qid") or "").strip()]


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
