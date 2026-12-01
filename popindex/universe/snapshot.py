"""Rule-D universe snapshot: Wikidata humans with ≥1 Wikipedia article.

Owner entry rule D (`decisions/w1-universe.md`) is the dated mechanical set of
every Wikidata human (P31=Q5) that has a Wikipedia sitelink — about 4.85M
people (research/v2/w1-universe.md). Membership is filled by ingesting that
snapshot into ``members.csv.gz`` with ``admitted_via=sparql-snapshot``.

A non-empty snapshot is **mandatory** before the daily step may claim entry
rule D. Soft-failing to seed/`people.csv` + wiki-tops is forbidden.

Sources (first match wins), none require a human click:

1. Explicit ``rows`` / ``path`` (tests and operators).
2. ``POPINDEX_W1_SNAPSHOT`` env pointing at a CSV/TSV (optionally ``.gz``).
3. Drop-in under ``{v2_dir}/universe/snapshots/latest.csv(.gz)``.
4. Cached file under ``{cache_dir}/universe/rule-d-latest.csv.gz``.
5. One live streamed SPARQL query against QLever (when network is allowed); on success
   the full materialization is written to the cache (refreshed every
   SNAPSHOT_REFRESH_DAYS), so later offline runs need no human dump drop.

The full ~4.85M file stays out of git (laptop / 50 MB guards). Offline tests
use a small fixture under ``tests/fixtures/universe/``.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import os
import re
import tempfile
import urllib.parse
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence

from popindex.universe import entry, params
from popindex.universe.surface import QLEVER, SPARQL_PREFIXES, Fetcher, http_fetch

SNAPSHOT_META_NAME = "snapshot.json"
CACHE_LATEST_NAME = "rule-d-latest.csv.gz"
CACHE_META_NAME = "rule-d-latest.meta.json"
COLUMNS = ("qid", "name", "region", "field")


class SnapshotRequiredError(RuntimeError):
    """No usable rule-D SPARQL/dump snapshot; refuse to claim entry rule D."""


@dataclass(frozen=True)
class SnapshotRow:
    qid: str
    name: str
    region: str = "unknown"
    field: str = "unknown"


@dataclass(frozen=True)
class SnapshotLoad:
    rows: list[SnapshotRow]
    source: str  # path / env / cache / sparql / injected
    retrieved: str  # ISO date or datetime


def cache_dir_universe(cache_dir: Path) -> Path:
    return Path(cache_dir) / "universe"


def latest_cache_path(cache_dir: Path) -> Path:
    return cache_dir_universe(cache_dir) / CACHE_LATEST_NAME


def latest_meta_path(cache_dir: Path) -> Path:
    return cache_dir_universe(cache_dir) / CACHE_META_NAME


def snapshot_meta_path(v2_dir: Path) -> Path:
    return entry.universe_dir(v2_dir) / SNAPSHOT_META_NAME


def _open_text(path: Path):
    if str(path).endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8", newline="")
    return path.open("rt", encoding="utf-8", newline="")


def parse_snapshot_file(path: Path) -> list[SnapshotRow]:
    """Read ``qid,name[,region,field]`` from CSV/TSV, plain or gzipped."""
    if not path.exists():
        return []
    with _open_text(path) as f:
        raw = f.read()
    if not raw.strip():
        return []
    first = raw.splitlines()[0]
    dialect = csv.excel_tab if "\t" in first and "," not in first else csv.excel
    stream = io.StringIO(raw)
    reader = csv.DictReader(stream, dialect=dialect)
    fieldnames = [c.strip().lower() for c in (reader.fieldnames or [])]
    # Normalise keys on each row via a lowercased map.
    rows: list[SnapshotRow] = []
    seen: set[str] = set()
    if "qid" in fieldnames or "person_id" in fieldnames:
        for r in reader:
            lower = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
            q = lower.get("qid") or lower.get("person_id") or ""
            if not q or not q.startswith("Q") or q in seen:
                continue
            seen.add(q)
            rows.append(
                SnapshotRow(
                    qid=q,
                    name=lower.get("name") or q,
                    region=lower.get("region") or lower.get("country") or "unknown",
                    field=lower.get("field") or "unknown",
                )
            )
        return rows
    # No usable header: positional qid,name[,region,field]
    stream = io.StringIO(raw)
    for parts in csv.reader(stream, dialect=dialect):
        if not parts:
            continue
        q = parts[0].strip()
        if q.lower() in {"qid", "person_id"} or not q.startswith("Q") or q in seen:
            continue
        seen.add(q)
        name = parts[1].strip() if len(parts) > 1 and parts[1].strip() else q
        region = parts[2].strip() if len(parts) > 2 and parts[2].strip() else "unknown"
        field = parts[3].strip() if len(parts) > 3 and parts[3].strip() else "unknown"
        rows.append(SnapshotRow(qid=q, name=name, region=region, field=field))
    return rows


def write_snapshot_file(path: Path, rows: Sequence[SnapshotRow]) -> Path:
    """Deterministic gzip CSV (sorted by qid, mtime=0) for cache / fixtures."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(rows, key=lambda r: r.qid)
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
        with io.TextIOWrapper(gz, encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(COLUMNS)
            for r in ordered:
                w.writerow([r.qid, r.name, r.region, r.field])
    data = buf.getvalue()
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return path


def attrs_from_rows(rows: Iterable[SnapshotRow]) -> dict[str, tuple[str, str]]:
    return {r.qid: (r.region or "unknown", r.field or "unknown") for r in rows}


def ingest_snapshot(
    v2_dir: Path,
    rows: Sequence[SnapshotRow],
    *,
    today: date,
) -> tuple[dict[str, entry.Member], int]:
    """Admit every snapshot QID with ``admitted_via=sparql-snapshot``.

    Existing members (e.g. seed-v1) are left unchanged; only new QIDs are
    added. Returns (members, n_new).
    """
    candidates = [(r.qid, r.name) for r in rows]
    return entry.admit(
        v2_dir, candidates, today=today, admitted_via="sparql-snapshot"
    )


def write_ingest_meta(
    v2_dir: Path,
    *,
    today: date,
    source: str,
    n_rows: int,
    n_new: int,
    retrieved: str,
) -> dict:
    """Write durable snapshot meta. ``n_new`` is returned for the run report
    but omitted from the file so a same-day re-run stays byte-identical.
    """
    payload = {
        "date": today.isoformat(),
        "source": source,
        "retrieved": retrieved,
        "n_rows": n_rows,
        "rule": "wikidata-human-with-wikipedia",
        "admitted_via": "sparql-snapshot",
    }
    path = snapshot_meta_path(v2_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") == text:
        out = dict(payload)
        out["n_new"] = n_new
        return out
    path.write_text(text, encoding="utf-8")
    out = dict(payload)
    out["n_new"] = n_new
    return out


def _cache_is_fresh(cache_dir: Path, today: date) -> bool:
    meta_path = latest_meta_path(cache_dir)
    data_path = latest_cache_path(cache_dir)
    if not data_path.exists() or not meta_path.exists():
        return False
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    retrieved = (meta.get("retrieved") or meta.get("date") or "")[:10]
    try:
        day = date.fromisoformat(retrieved)
    except ValueError:
        return False
    age = (today - day).days
    return 0 <= age <= int(params.SNAPSHOT_REFRESH_DAYS)


def _sparql_query(*, limit: int | None = None) -> str:
    """Every rule-D human (P31=Q5 with a Wikipedia sitelink), with English label."""
    return (
        SPARQL_PREFIXES
        + "SELECT DISTINCT ?p ?label WHERE { "
        + "?p wdt:P31 wd:Q5 . "
        + '?a schema:about ?p ; schema:isPartOf ?w . ?w wikibase:wikiGroup "wikipedia" . '
        + 'OPTIONAL { ?p rdfs:label ?label . FILTER(LANG(?label) = "en") } '
        + "}"
        + (f" LIMIT {int(limit)}" if limit else "")
    )


_TSV_ESCAPE = re.compile(r"\\(.)")
_TSV_UNESCAPE = {"t": "\t", "n": "\n", "r": "\r"}


def _tsv_term(cell: str) -> str:
    """A SPARQL TSV term as plain text: <iri> -> iri, "lit"@en -> lit."""
    cell = cell.strip()
    if cell.startswith("<") and cell.endswith(">"):
        return cell[1:-1]
    if cell.startswith('"'):
        cell = cell[1:cell.rindex('"')] if cell.count('"') >= 2 else cell[1:]
        cell = _TSV_ESCAPE.sub(lambda m: _TSV_UNESCAPE.get(m.group(1), m.group(1)), cell)
    return cell


def _parse_results(raw: bytes) -> list[tuple[str, str]]:
    """(person IRI, label) pairs from a SPARQL TSV or JSON result."""
    text = raw.decode("utf-8")
    if text.lstrip().startswith("{"):
        return [(b["p"]["value"], b.get("label", {}).get("value", ""))
                for b in json.loads(text)["results"]["bindings"]]
    out: list[tuple[str, str]] = []
    lines = text.split("\n")
    for line in lines[1:]:  # first line is the header (?p ?label)
        if not line:
            continue
        cells = line.split("\t")
        out.append((_tsv_term(cells[0]), _tsv_term(cells[1]) if len(cells) > 1 else ""))
    return out


def fetch_sparql_snapshot(
    fetcher: Fetcher = http_fetch,
    *,
    max_rows: int | None = None,
) -> list[SnapshotRow]:
    """Live rule-D materialization in ONE streamed query (injectable fetcher).

    One request returns the whole set (~4.86M rows, ~150 MB of TSV), refreshed
    every SNAPSHOT_REFRESH_DAYS. It replaced ~485 keyset-paged queries, each
    re-sorting the full set, which the free QLever endpoint rate-limited (429).
    Raises on transport/parse failure. An empty result set is not a valid
    rule-D snapshot (callers must refuse to claim entry rule D).
    """
    body = urllib.parse.urlencode({"query": _sparql_query(limit=max_rows)}).encode()
    raw = fetcher(QLEVER, data=body, accept="text/tab-separated-values")
    best: dict[str, str] = {}
    for iri, label in _parse_results(raw):
        q = iri.rsplit("/", 1)[-1]
        if not q.startswith("Q"):
            continue
        if q not in best or (label and not best[q]):
            best[q] = label
    rows = [SnapshotRow(qid=q, name=best[q] or q) for q in sorted(best)]
    return rows[:max_rows] if max_rows is not None else rows


def _allow_live_snapshot(offline: bool) -> bool:
    if offline:
        return False
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return False
    if os.environ.get("POPINDEX_W1_SNAPSHOT_FETCH", "").lower() in {"0", "false", "off"}:
        return False
    return True


def local_snapshot_candidates(v2_dir: Path | None) -> list[Path]:
    """Drop-in dump locations under v2 state (no human prompt)."""
    if v2_dir is None:
        return []
    root = entry.universe_dir(v2_dir) / "snapshots"
    return [
        root / "latest.csv.gz",
        root / "latest.csv",
        root / "rule-d-latest.csv.gz",
        root / "rule-d-latest.csv",
    ]


def persist_materialization(
    rows: Sequence[SnapshotRow],
    *,
    today: date,
    cache_dir: Path | None,
    v2_dir: Path | None,
    source: str = "sparql",
) -> None:
    """Always cache a successful live materialization for later offline runs."""
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    meta = {
        "retrieved": today.isoformat(),
        "fetched_at": stamp,
        "n_rows": len(rows),
        "source": source,
        "endpoint": QLEVER if source == "sparql" else None,
    }
    if cache_dir is not None:
        write_snapshot_file(latest_cache_path(cache_dir), rows)
        latest_meta_path(cache_dir).write_text(
            json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    # Not copied into data/v2/universe/snapshots/: a drop-in there is read before
    # the cache with no age check, so a copy would freeze the weekly refresh.
    # ``v2_dir`` is kept for callers; the cache serves later offline runs.


def resolve_snapshot(
    *,
    today: date,
    cache_dir: Path | None = None,
    v2_dir: Path | None = None,
    offline: bool = False,
    path: Path | None = None,
    rows: Sequence[SnapshotRow] | None = None,
    fetcher: Fetcher | None = None,
    max_rows: int | None = None,
) -> SnapshotLoad | None:
    """Locate a non-empty rule-D snapshot without human input.

    Returns ``None`` only when nothing usable exists. Live SPARQL failures
    raise :class:`SnapshotRequiredError` (never soft-fail to an empty list).
    """
    if rows is not None:
        materialised = list(rows)
        if not materialised:
            return None
        return SnapshotLoad(
            rows=materialised,
            source="injected",
            retrieved=today.isoformat(),
        )
    if path is not None:
        parsed = parse_snapshot_file(Path(path))
        if parsed:
            return SnapshotLoad(rows=parsed, source=str(path), retrieved=today.isoformat())
        return None

    env = os.environ.get("POPINDEX_W1_SNAPSHOT", "").strip()
    if env:
        parsed = parse_snapshot_file(Path(env))
        if parsed:
            return SnapshotLoad(rows=parsed, source=f"env:{env}", retrieved=today.isoformat())

    for candidate in local_snapshot_candidates(v2_dir):
        if candidate.exists():
            parsed = parse_snapshot_file(candidate)
            if parsed:
                return SnapshotLoad(
                    rows=parsed, source=f"drop-in:{candidate.name}", retrieved=today.isoformat()
                )

    if cache_dir is not None and latest_cache_path(cache_dir).exists():
        if offline or _cache_is_fresh(cache_dir, today) or not _allow_live_snapshot(offline):
            parsed = parse_snapshot_file(latest_cache_path(cache_dir))
            if parsed:
                retrieved = today.isoformat()
                meta_path = latest_meta_path(cache_dir)
                if meta_path.exists():
                    try:
                        retrieved = json.loads(meta_path.read_text(encoding="utf-8")).get(
                            "retrieved", retrieved
                        )
                    except (OSError, ValueError):
                        pass
                return SnapshotLoad(rows=parsed, source="cache", retrieved=str(retrieved)[:10])

    if _allow_live_snapshot(offline):
        try:
            fetched = fetch_sparql_snapshot(fetcher or http_fetch, max_rows=max_rows)
        except Exception as exc:
            # Stale cache may still save an offline-capable run after a blip.
            if cache_dir is not None and latest_cache_path(cache_dir).exists():
                parsed = parse_snapshot_file(latest_cache_path(cache_dir))
                if parsed:
                    return SnapshotLoad(
                        rows=parsed, source="cache-stale", retrieved=today.isoformat()
                    )
            raise SnapshotRequiredError(
                "rule-D SPARQL snapshot fetch failed; refusing to claim entry "
                f"rule D without a Wikidata-human-with-Wikipedia materialization: {exc}"
            ) from exc
        if not fetched:
            if cache_dir is not None and latest_cache_path(cache_dir).exists():
                parsed = parse_snapshot_file(latest_cache_path(cache_dir))
                if parsed:
                    return SnapshotLoad(
                        rows=parsed, source="cache-stale", retrieved=today.isoformat()
                    )
            raise SnapshotRequiredError(
                "rule-D SPARQL snapshot returned 0 rows; refusing to claim entry "
                "rule D (would otherwise fall back to seed + wiki-tops)"
            )
        persist_materialization(
            fetched, today=today, cache_dir=cache_dir, v2_dir=v2_dir, source="sparql"
        )
        return SnapshotLoad(rows=fetched, source="sparql", retrieved=today.isoformat())

    # Offline / pytest with a stale cache still beats inventing a false-D universe.
    if cache_dir is not None and latest_cache_path(cache_dir).exists():
        parsed = parse_snapshot_file(latest_cache_path(cache_dir))
        if parsed:
            return SnapshotLoad(rows=parsed, source="cache-stale", retrieved=today.isoformat())
    return None
