"""Open-universe entry rule D: Wikidata humans with ≥1 Wikipedia article.

Membership is append-only and mechanical. The primary ingest is a dated
SPARQL/dump snapshot of every Wikidata human with ≥1 Wikipedia sitelink
(``admitted_via=sparql-snapshot``; see ``popindex.universe.snapshot``).
Wikimedia top-list humans may be admitted as a redundant shortlist surface
(``wiki-top``). The v1 reference CSV may seed known people (``seed-v1``).
The full ~4.85M population count is recorded when known; the materialized
member file grows without human edits.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import os
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path

MEMBERS_NAME = "members.csv.gz"
POPULATION_NAME = "population.json"
MEMBER_COLUMNS = ("qid", "name", "first_seen", "admitted_via")


@dataclass(frozen=True)
class Member:
    qid: str
    name: str
    first_seen: str  # ISO date
    admitted_via: str  # e.g. seed-v1, wiki-top, sparql-snapshot


def universe_dir(v2_dir: Path) -> Path:
    return Path(v2_dir) / "universe"


def members_path(v2_dir: Path) -> Path:
    return universe_dir(v2_dir) / MEMBERS_NAME


def population_path(v2_dir: Path) -> Path:
    return universe_dir(v2_dir) / POPULATION_NAME


def load_members(v2_dir: Path) -> dict[str, Member]:
    """qid -> Member from the committed membership file (empty if missing)."""
    path = members_path(v2_dir)
    if not path.exists():
        return {}
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out: dict[str, Member] = {}
    for r in rows:
        q = (r.get("qid") or "").strip()
        if not q or q in out:
            continue
        out[q] = Member(
            qid=q,
            name=(r.get("name") or q).strip(),
            first_seen=(r.get("first_seen") or "").strip(),
            admitted_via=(r.get("admitted_via") or "").strip(),
        )
    return out


def _write_members(v2_dir: Path, members: dict[str, Member]) -> Path:
    """Deterministic gzip CSV (sorted by qid, mtime=0)."""
    path = members_path(v2_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
        with io.TextIOWrapper(gz, encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(MEMBER_COLUMNS)
            for q in sorted(members):
                m = members[q]
                w.writerow([m.qid, m.name, m.first_seen, m.admitted_via])
    _atomic_write_bytes(path, buf.getvalue())
    return path


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _atomic_write_text(path: Path, text: str) -> None:
    _atomic_write_bytes(path, text.encode("utf-8"))


def seed_from_people_csv(v2_dir: Path, people_csv: Path, today: date) -> dict[str, Member]:
    """Admit every row of the v1 reference CSV (all have Wikipedia articles)."""
    members = load_members(v2_dir)
    if not people_csv.exists():
        return members
    day = today.isoformat()
    with people_csv.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            q = (r.get("person_id") or "").strip()
            if not q or q in members:
                continue
            members[q] = Member(
                qid=q,
                name=(r.get("name") or q).strip(),
                first_seen=day,
                admitted_via="seed-v1",
            )
    _write_members(v2_dir, members)
    return members


def admit(
    v2_dir: Path,
    candidates: list[tuple[str, str]],
    *,
    today: date,
    admitted_via: str,
) -> tuple[dict[str, Member], int]:
    """Admit ``(qid, name)`` pairs that are not yet members. Returns (members, n_new).

    Callers must only pass people who already satisfy rule D (human + Wikipedia
    sitelink). This function does not re-check Wikidata.
    """
    members = load_members(v2_dir)
    day = today.isoformat()
    n_new = 0
    for qid, name in candidates:
        q = (qid or "").strip()
        if not q or not q.startswith("Q") or q in members:
            continue
        members[q] = Member(
            qid=q,
            name=(name or q).strip(),
            first_seen=day,
            admitted_via=admitted_via,
        )
        n_new += 1
    if n_new:
        _write_members(v2_dir, members)
    elif not members_path(v2_dir).exists():
        _write_members(v2_dir, members)
    return members, n_new


def write_population(v2_dir: Path, *, today: date, count: int | None, source: str) -> dict:
    """Record the rule-D population size (SPARQL COUNT or unknown)."""
    payload = {
        "date": today.isoformat(),
        "count": count,
        "source": source,
        "rule": "wikidata-human-with-wikipedia",
    }
    path = population_path(v2_dir)
    _atomic_write_text(path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return payload


def load_population(v2_dir: Path) -> dict | None:
    path = population_path(v2_dir)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
