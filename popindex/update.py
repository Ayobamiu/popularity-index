"""Daily update: fetch each source's latest days, append vintages, recompute scores.

``python -m popindex update [--date D] [--offline] [--sources a,b]``

After scoring, runs the W1 open-universe step (mandatory rule-D SPARQL/dump
snapshot → membership, fixed reference pool, shortlist, miss audit). A
missing snapshot fails the run loudly (no seed+wiki-tops false-D universe).

For every registered source the updater:

1. seeds v2 from the source's v1 snapshot on first contact (``status=new`` rows),
2. plans target days: new days in ``(last_stored, D - lag]``, a 7-day look-back
   ending at ``D - lag`` (catches late/revised numbers), plus recent gap days,
3. fetches one day per unit through the source's ``fetch_latest`` hook (an
   optional method with the same signature as ``fetch``; when absent the
   updater falls back to ``fetch``), caching each unit atomically,
4. diffs fetched values against the folded v2 state (``new``/``revised`` rows,
   explicit ``missing`` rows for gap days, never 0) and appends one immutable
   vintage per source, then rebuilds that source's derived partitions,
5. recomputes scores over the full stored window and writes
   ``data/scores/latest.json`` plus ``data/scores/history.csv.gz``. The
   headline date is the latest day every active scored source that covers it
   has delivered (stored data or a settled ``missing`` marker; W5 Q4 (a)).

The run needs no human input: every default is fixed, unknown ``--sources``
names fail loudly (exit 2), and there are no prompts. Key-gated opt-in
sources (``opt_in=True``, W2 B2) are excluded from the default source set;
pass ``--sources naver`` (etc.) to fetch them. Missing API credentials skip
that source with a clear log line and still exit 0. Sources with
``scored=False`` store vintages when opted in but never enter the scored set
(W4 relative-index / type-weight questions still open).

Late data, backfills and gaps: a revision is always a NEW vintage (committed
files are never edited); the per-source revision history is derived from the
vintages with :func:`popindex.storage.revision_log` (what changed, when it
was first seen); every run report lists the outstanding ``gaps`` per source
plus the run's ``largest_revision``; and ``--as-of X`` (see
:func:`scores_as_of`) rebuilds the index exactly as it was known on day X
without fetching anything. ``--gaps`` prints the outstanding gaps per source,
also without fetching. Both are read-only.

Resumability: each fetched day is written to the raw cache atomically before
the updater moves on, and a progress file records completed units. A killed
run resumes by skipping cache files already retrieved for D; a source commits
only when all its units are done, so a vintage is never half-written.

Idempotency: for fixed upstream data, re-running with the same ``--date``
recomputes the same diff, ``write_vintage`` matches the existing payload and
writes nothing, and vintages, manifests, derived partitions and scores are
byte-identical. Only ``data/v2/runs/`` differs (wall-clock timestamps).

Offline: ``--offline`` never calls a fetch hook and diffs from cache files
only (a source with no cache entry is skipped). ``update.py`` itself imports
no networking code; the only network seam is each source's own hook.

Directory overrides (also used by the tests): ``POPINDEX_V2_DIR``,
``POPINDEX_DERIVED_DIR``, ``POPINDEX_SCORES_DIR``, ``POPINDEX_CACHE``.

Revision policy note: which value the index uses after a revision is W5
question Q1 (research/v2/W5-daily-storage.md), decided as ``"latest"`` in
decisions/w5-update.md (delegated decision); folding defaults to it (see
``popindex/storage.py``) and ``"first"`` stays available as a parameter.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

from popindex import storage
from popindex.index import MONTH_DAYS, daily_scores, month_changes, rank
from popindex.universe.pool import use_reference_pool_dir
from popindex.sources._keyed import (
    credentials_hint,
    credentials_ready,
    is_opt_in,
    is_scored,
)

ROOT = Path(__file__).resolve().parents[1]

# Per-source publication lag in days: day D is available on day D + lag
# (research/v2/W5-daily-storage.md "Per-source publication lag"). A source may
# override this with a ``lag_days`` attribute.
DEFAULT_LAG = {"wikipedia": 2, "gdelt": 1, "hackernews": 1, "bluesky": 1}
LOOKBACK_DAYS = 7
MISSING_RETRY_DAYS = 30


class SimulatedCrash(RuntimeError):
    """Test-only: raised mid-run to prove a killed run resumes cleanly."""


class UpdateError(RuntimeError):
    """A user-facing update failure (bad flag value, unknown source)."""


def resolve_dirs(
    v2_dir: Path | str | None = None,
    derived_dir: Path | str | None = None,
    scores_dir: Path | str | None = None,
    cache_dir: Path | str | None = None,
) -> tuple[Path, Path, Path, Path]:
    """Concrete directories, honouring explicit args then env overrides."""
    v2 = Path(v2_dir or os.environ.get("POPINDEX_V2_DIR") or storage.V2_DIR)
    derived = Path(derived_dir or os.environ.get("POPINDEX_DERIVED_DIR") or storage.DERIVED_DIR)
    scores = Path(scores_dir or os.environ.get("POPINDEX_SCORES_DIR") or (ROOT / "data" / "scores"))
    cache = Path(cache_dir or os.environ.get("POPINDEX_CACHE") or (ROOT / ".popindex-cache"))
    return v2, derived, scores, cache


def lag_of(source) -> int:
    """Publication lag in days for ``source`` (attribute, else the table, else 1)."""
    lag = getattr(source, "lag_days", None)
    if lag is None:
        lag = DEFAULT_LAG.get(getattr(source, "name", ""), 1)
    return int(lag)


def latest_available(source) -> date | None:
    """Latest day a source can serve, or None when unbounded/unknown.

    Snapshot-backed sources report the maximum day in their origin file so the
    updater never mistakes "beyond the snapshot" for a gap day.
    """
    meth = getattr(source, "latest_available", None)
    if meth is None:
        return None
    return meth()


def fetch_latest(source, person_ids, start: date, end: date):
    """Fresh values via the optional ``fetch_latest`` hook, else ``fetch``."""
    hook = getattr(source, "fetch_latest", None)
    if callable(hook):
        return hook(person_ids, start, end)
    return source.fetch(person_ids, start, end)


def fmt(value: float) -> str:
    """Canonical value string for vintages, caches and score files."""
    return repr(float(value))


def _utc_today() -> date:
    return datetime.now(timezone.utc).date()


def _write_json_atomic(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(obj, f, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _cache_path(cache_dir: Path, source_name: str, day: date) -> Path:
    return cache_dir / source_name / f"{day.isoformat()}.json"


def _read_cache(path: Path, day: date) -> dict | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict) or payload.get("date") != day.isoformat():
        return None
    values = payload.get("values")
    if not isinstance(values, dict):
        return None
    return payload


def _fetch_day(
    source, day: date, cache_dir: Path, today: date, offline: bool
) -> tuple[dict[str, float] | None, int]:
    """Fetched ``{person_id: value}`` for one day, via the raw cache.

    Returns ``(None, 0)`` only in offline mode when no cache entry exists (the
    source is then skipped). Non-finite and negative values are dropped,
    mirroring the index's cell totals. Duplicate person-ids keep the **last**
    value (Q-LD1 option b; decisions/redteam-fixes.md); the returned int is
    how many repeated rows were discarded (0 when serving from cache).
    """
    name = source.name
    path = _cache_path(cache_dir, name, day)
    payload = _read_cache(path, day) if path.exists() else None
    # Reuse a same-day fetch only if it found something: an empty answer usually
    # means the source had not published the day yet (e.g. a run just after UTC
    # midnight), and caching it would hide the day from every later run that day.
    if payload is not None and (
        (payload.get("retrieved") == today.isoformat() and payload.get("values")) or offline
    ):
        return {pid: float(v) for pid, v in payload["values"].items()}, 0
    if offline:
        return None, 0
    values: dict[str, float] = {}
    n_duplicates = 0
    for o in fetch_latest(source, None, day, day):
        if o.date != day:
            continue
        v = float(o.value)
        if not math.isfinite(v) or v < 0:
            continue
        if o.person_id in values:
            n_duplicates += 1
        values[o.person_id] = v  # last value wins; plugins must pre-sum partials
    _write_json_atomic(
        path,
        {
            "source": name,
            "date": day.isoformat(),
            "retrieved": today.isoformat(),
            "values": {pid: fmt(v) for pid, v in sorted(values.items())},
        },
    )
    return values, n_duplicates


def _write_evidence(source, days: list[date], v2: Path) -> list[dict]:
    """Commit each fetched day's provenance evidence (docs/daily-update.md "Evidence").

    A source exposes ``evidence(day) -> dict | None`` built from what its fetch
    already kept: the public file it read (URL, bytes, sha256) or the public
    item ids it counted. None (snapshot day, or a source whose count cannot be
    checked, such as Bluesky search) records nothing. Returns the manifest's
    ``raw`` entries: {day, evidence (path under data/v2), sha256}.
    """
    get = getattr(source, "evidence", None)
    if get is None:
        return []
    out = []
    for day in days:  # days that produced values (a gap day has nothing to evidence)
        doc = get(day)
        if doc is None:
            continue
        rel, digest = storage.write_evidence(source.name, day, doc, v2)
        out.append({"day": day.isoformat(), "evidence": rel, "sha256": digest})
    return out


def _seed_if_empty(source, v2: Path, today: date) -> Path | None:
    """Seed v2 from the source's v1 snapshot when no vintage exists yet."""
    name = source.name
    if storage.list_vintages(name, v2):
        return None
    candidates: list[Path] = []
    origin = getattr(source, "path", None)
    if isinstance(origin, Path):
        candidates.append(origin)
    for suffix in (".csv.gz", ".csv"):
        candidates.append(ROOT / "data" / "snapshots" / f"{name}{suffix}")
    for cand in candidates:
        if cand.exists():
            return storage.seed_from_v1(name, cand, today, v2_dir=v2)
    return None


def _plan_targets(
    last_stored: date | None,
    due: date,
    stored_days: set[str],
    lookback: int,
    retry_days: int,
    missing_days: set[str] | None = None,
) -> list[date]:
    """Target days: new days, the look-back window, and recent gap / partial days.

    ``missing_days`` are calendar days that still have outstanding person-level
    ``missing`` markers (Q-LD2 option b): they are retried for ``retry_days``
    even when the day already holds some valued rows.
    """
    one = timedelta(days=1)
    missing_days = missing_days or set()
    targets: set[date] = set()
    if last_stored is None:
        first_new = due - timedelta(days=lookback - 1)
    else:
        first_new = last_stored + one
    d = first_new
    while d <= due:
        targets.add(d)
        d += one
    for back in range(lookback):  # re-check recent days for late/revised numbers
        targets.add(due - back * one)
    if last_stored is not None:  # fresh sources fetch only the look-back window
        for back in range(lookback, retry_days):  # retry older gap / partial days
            d = due - back * one
            iso = d.isoformat()
            if iso not in stored_days or iso in missing_days:
                targets.add(d)
    # Never reach before the first stored day: days before genesis are "not yet
    # due", not gaps (re-fetching them would manufacture spurious missing rows).
    earliest = min(stored_days) if last_stored is not None else None
    return sorted(
        d for d in targets if d <= due and (earliest is None or d.isoformat() >= earliest)
    )


def _recorded_missing(name: str, v2: Path) -> set[tuple[str, str]]:
    """`(person_id, day)` pairs already recorded as missing in some vintage.

    A later `new`/`revised` row for the same key supersedes the marker (the
    day backfilled), so it becomes recordable again. Vintages are folded
    oldest-first.
    """
    return storage.recorded_missing(name, v2)


def _largest_revision(rows: list[storage.VintageRow]) -> dict | None:
    """The run's biggest `revised` row by relative change (None when none).

    Values stay verbatim strings; ``rel_change`` is ``|new-prev|/|prev|``
    (None when prev is 0 and the value changed, i.e. an infinite relative
    move). Ties break deterministically by absolute change, person, day.
    """
    best: dict | None = None
    best_key: tuple | None = None
    revised = sorted(
        (r for r in rows if r.status == "revised"),
        key=lambda r: (r.person_id, r.day),
    )
    for r in revised:  # sorted + strict > keeps the first row on ties
        try:
            prev, new = float(r.prev_value), float(r.value)
        except ValueError:
            continue
        rel = abs(new - prev) / abs(prev) if prev != 0 else None
        key = (rel is None, rel if rel is not None else 0.0, abs(new - prev))
        if best_key is None or key > best_key:
            best_key = key
            best = {
                "person_id": r.person_id,
                "date": r.day,
                "prev_value": r.prev_value,
                "value": r.value,
                "rel_change": rel,
            }
    return best


def _progress_path(v2: Path, today: date) -> Path:
    return v2 / "runs" / f"{today.isoformat()}.progress.json"


def _run_log_path(v2: Path, today: date) -> Path:
    return v2 / "runs" / f"{today.isoformat()}.json"


def _rel(path: Path, base: Path) -> str:
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return path.name


def _names(people_path: Path | None) -> dict[str, str]:
    if people_path is None or not people_path.exists():
        return {}
    import csv

    with people_path.open(newline="", encoding="utf-8") as f:
        return {r["person_id"]: r.get("name", r["person_id"]) for r in csv.DictReader(f)}


def _source_delivered_days(
    name: str,
    v2: Path,
    today: date,
    *,
    sources: dict | None = None,
    retry_days: int = MISSING_RETRY_DAYS,
    as_of: date | None = None,
    policy: str = "latest",
) -> set[date]:
    """Calendar days this source has delivered for the headline lag guard.

    A day counts when the source has stored valued data for it, or an explicit
    ``missing`` marker whose 30-day retry window has closed
    (``decisions/w5-update.md`` Q4 (a); gap G-6).
    """
    folded = storage.fold_vintages(name, v2, policy=policy, as_of=as_of)
    valued = {date.fromisoformat(day) for _, day in folded}
    missing = {
        date.fromisoformat(day)
        for _, day in storage.recorded_missing(name, v2, as_of=as_of)
    }
    src = _lookup_source(name, sources or {})
    lag = lag_of(src) if src is not None else DEFAULT_LAG.get(name, 1)
    due = today - timedelta(days=lag)
    cap = latest_available(src) if src is not None else None
    if cap is not None:
        due = min(due, cap)
    settled_cut = due - timedelta(days=retry_days)
    settled_missing = {d for d in missing if d <= settled_cut}
    return valued | settled_missing


def _publishable_headline_day(
    daily: dict,
    source_names: list[str],
    *,
    v2: Path,
    today: date,
    sources: dict | None = None,
    retry_days: int = MISSING_RETRY_DAYS,
    as_of: date | None = None,
    policy: str = "latest",
) -> date | None:
    """Latest day every active source has delivered (W5 Q4 (a) lag guard).

    Candidates come from ``daily`` (days that have any score). A day D is
    publishable when every scored source that covers D has either stored data
    for D or a settled ``missing`` marker (retry window closed). Sources that
    have not started, or whose genesis is after D, do not block D.
    """
    candidates = sorted({day for per in daily.values() for day in per}, reverse=True)
    if not candidates:
        return None
    per_source: list[tuple[set[date], set[date]]] = []
    for name in source_names:
        delivered = _source_delivered_days(
            name,
            v2,
            today,
            sources=sources,
            retry_days=retry_days,
            as_of=as_of,
            policy=policy,
        )
        missing = {
            date.fromisoformat(d)
            for _, d in storage.recorded_missing(name, v2, as_of=as_of)
        }
        folded_days = {
            date.fromisoformat(d)
            for _, d in storage.fold_vintages(name, v2, policy=policy, as_of=as_of)
        }
        known = folded_days | missing
        per_source.append((delivered, known))
    for day in candidates:
        if all(
            (not known or day < min(known) or day in delivered)
            for delivered, known in per_source
        ):
            return day
    return None


def _latest_payload(
    daily: dict,
    source_names: list[str],
    people: dict[str, str],
    start: date,
    end: date,
    observations: list | None = None,
    as_of: date | None = None,
    *,
    v2: Path | None = None,
    today: date | None = None,
    sources: dict | None = None,
    retry_days: int = MISSING_RETRY_DAYS,
    policy: str = "latest",
) -> dict:
    """`latest.json`-shaped payload from daily scores (shared with as-of).

    The headline day is the latest day every active source has delivered
    (stored data, or a ``missing`` marker whose retry window has closed) —
    ``decisions/w5-update.md`` Q4 (a). ``history.csv.gz`` still holds every
    scored day; only this payload waits for the lag guard.

    ``month_change`` is option B via :func:`popindex.index.month_changes`
    (``period_score(D−29…D) − period_score(D−59…D−30)``). ``observations`` must
    cover both windows (callers already load the full stored span).
    """
    if not daily:
        payload = {
            "date": None,
            "window": [start.isoformat(), end.isoformat()] if start and end else None,
            "sources": source_names,
            "rows": [],
        }
        if as_of is not None:
            payload["as_of"] = as_of.isoformat()
        return payload
    ref_today = today if today is not None else (as_of if as_of is not None else _utc_today())
    if v2 is not None:
        latest_day = _publishable_headline_day(
            daily,
            source_names,
            v2=v2,
            today=ref_today,
            sources=sources,
            retry_days=retry_days,
            as_of=as_of,
            policy=policy,
        )
    else:
        latest_day = max(day for per in daily.values() for day in per)
    if latest_day is None:
        payload = {
            "date": None,
            "window": [start.isoformat(), end.isoformat()],
            "sources": source_names,
            "rows": [],
        }
        if as_of is not None:
            payload["as_of"] = as_of.isoformat()
        return payload
    prev_day = latest_day - timedelta(days=1)
    scored = {p: per.get(latest_day, 0.0) for p, per in daily.items()}
    changes = month_changes(observations or [], latest_day) if observations else {}
    payload = {
        "date": latest_day.isoformat(),
        "window": [start.isoformat(), end.isoformat()],
        "sources": source_names,
        "rows": [
            {
                "person": people.get(p, p),
                "person_id": p,
                "score": scored[p],
                "day_change": scored[p] - daily[p].get(prev_day, 0.0),
                "month_change": changes.get(p, 0.0),
            }
            for p in rank(scored)
        ],
    }
    if as_of is not None:
        payload["as_of"] = as_of.isoformat()
    return payload


def _present_sources(v2: Path) -> set[str]:
    manifest_dir = v2 / "manifest"
    if not manifest_dir.is_dir():
        return set()
    return {p.stem for p in manifest_dir.glob("*.json")}


def _w1_prior_quarter_observations(
    sources: dict,
    v2: Path,
    derived: Path,
    policy: str,
    today: date,
) -> list[tuple[str, str, float]]:
    """Load ``(source, person_id, value)`` rows for the prior calendar quarter.

    Uses the same sources and ``storage.load_observations`` path as score
    recompute, so a real ``python -m popindex update`` can build pool rule A's
    top-N-per-source half from stored vintages (no human input).
    """
    from popindex.universe.pool import prior_quarter_bounds

    start, end, _ = prior_quarter_bounds(today)
    names = sorted(set(sources) | _present_sources(v2))
    out: list[tuple[str, str, float]] = []
    for name in names:
        storage.ensure_derived_fresh(name, v2, derived, policy)
        for o in storage.load_observations(name, start, end, None, v2, derived, policy):
            out.append((o.source, o.person_id, float(o.value)))
    return out


def _pool_dir(v2: Path) -> Path:
    from popindex.universe.pool import pool_dir

    return pool_dir(v2)


def _default_sources(registry_sources: dict) -> dict:
    """Registered sources that run on a plain ``update`` (excludes opt-in)."""
    return {name: src for name, src in registry_sources.items() if not is_opt_in(src)}


def _lookup_source(name: str, sources: dict):
    """Source object from this run's map, else the global registry."""
    src = sources.get(name)
    if src is not None:
        return src
    from popindex.sources import registry

    return registry().get(name)


def _scored_names(sources: dict, v2: Path) -> list[str]:
    """Source names that may enter period/daily scores.

    Includes every source with v2 state except those marked ``scored=False``
    (B2 search-intent panels awaiting a W4 anchoring / weight decision).
    Store names with no live plugin and no kind-registry row are dropped: an
    unreviewed source (e.g. a suffix-named manifest) must never enter scores
    (R2-10 C7-C9; decisions/w4-weights.md admission review).
    """
    from popindex.kinds import load_registry, plugin_source_names

    reg = load_registry()
    plugins = plugin_source_names()
    names: list[str] = []
    for name in sorted(set(sources) | _present_sources(v2)):
        if name not in sources and name not in plugins and name not in reg.sources:
            continue
        src = _lookup_source(name, sources)
        if src is not None and not is_scored(src):
            continue
        names.append(name)
    return names


def _recompute(
    sources: dict,
    v2: Path,
    derived: Path,
    scores_dir: Path,
    policy: str,
    people_path: Path | None,
    today: date | None = None,
    retry_days: int = MISSING_RETRY_DAYS,
) -> dict:
    """Score the full stored window; write history.csv.gz + latest.json.

    Scores cover every scored source with v2 state, not just the ones this
    run fetched, so a filtered run (``--sources a``) cannot narrow the index.
    Opt-in ``scored=False`` sources are stored when fetched but never scored.
    The headline in ``latest.json`` waits for every active source to deliver
    the day (W5 Q4 (a)); history still lists every scored day.
    """
    names = _scored_names(sources, v2)
    folded_all = {name: storage.fold_vintages(name, v2, policy=policy) for name in names}
    days = sorted({day for folded in folded_all.values() for _, day in folded})
    if not days:
        history = scores_dir / "history.csv.gz"
        storage.write_csv_gz(history, ("person_id", "date", "score"), [])
        latest: dict = {"date": None, "window": None, "sources": names, "rows": []}
        _write_json_atomic(scores_dir / "latest.json", latest)
        return latest
    start, end = date.fromisoformat(days[0]), date.fromisoformat(days[-1])
    # W4 Bpin: refuse unregistered / unpinned-kind sources before scoring.
    # All current scored plugins are registered and pinned, so weights/scores
    # are unchanged; this only blocks admission bypasses.
    from popindex.kinds import refuse_unscorable_sources, validate_registry

    validate_registry()
    refuse_unscorable_sources(names)
    obs = []
    for name in names:
        # A run killed between a vintage write and its derived rebuild leaves
        # stale partitions that a resumed run (empty diff) would never refresh.
        storage.ensure_derived_fresh(name, v2, derived, policy)
        obs.extend(storage.load_observations(name, start, end, None, v2, derived, policy))
    # W1 comparability C: score against this v2 dir's versioned reference pool (decisions/w1-pool.md).
    with use_reference_pool_dir(_pool_dir(v2)):
        daily = daily_scores(obs)
        rows = sorted(
            (pid, day.isoformat(), fmt(score))
            for pid, per in daily.items()
            for day, score in per.items()
        )
        storage.write_csv_gz(scores_dir / "history.csv.gz", ("person_id", "date", "score"), rows)
        latest = _latest_payload(
            daily,
            names,
            _names(people_path),
            start,
            end,
            observations=obs,
            v2=v2,
            today=today if today is not None else _utc_today(),
            sources=sources,
            retry_days=retry_days,
            policy=policy,
        )
    _write_json_atomic(scores_dir / "latest.json", latest)
    return latest


def scores_as_of(
    as_of: date,
    *,
    sources: dict | None = None,
    v2_dir: Path | str | None = None,
    derived_dir: Path | str | None = None,
    policy: str = "latest",
    people_path: Path | str | None = "auto",
) -> dict:
    """The index exactly as it was known on day ``as_of`` (read-only).

    Folds only vintages retrieved on or before ``as_of`` and scores them
    with the same code as a daily run, so the payload matches the
    ``latest.json`` that day's run wrote. Fetches nothing and writes nothing;
    ``rows`` is empty (with ``date``/``window`` None) when nothing was known
    yet. Scoring itself is untouched: this only selects which observations
    the v1 scoring sees.
    """
    if sources is None:
        from popindex.sources import registry

        sources = _default_sources(registry())
    v2, derived, _, _ = resolve_dirs(v2_dir, derived_dir, None, None)
    if people_path == "auto":
        candidate = ROOT / "data" / "reference" / "people.csv"
        people_path = candidate if candidate.exists() else None
    elif people_path is not None:
        people_path = Path(people_path)
    names = _scored_names(sources, v2)
    folded_all = {
        name: storage.fold_vintages(name, v2, policy=policy, as_of=as_of) for name in names
    }
    days = sorted({day for folded in folded_all.values() for _, day in folded})
    if not days:
        return {
            "as_of": as_of.isoformat(),
            "date": None,
            "window": None,
            "sources": names,
            "rows": [],
        }
    start, end = date.fromisoformat(days[0]), date.fromisoformat(days[-1])
    from popindex.kinds import refuse_unscorable_sources, validate_registry

    validate_registry()
    refuse_unscorable_sources(names)
    obs = []
    for name in names:
        obs.extend(
            storage.load_observations(
                name, start, end, None, v2, derived, policy, as_of=as_of
            )
        )
    with use_reference_pool_dir(_pool_dir(v2)):
        daily = daily_scores(obs)
        if not daily:
            return {
                "as_of": as_of.isoformat(),
                "date": None,
                "window": None,
                "sources": names,
                "rows": [],
            }
        return _latest_payload(
            daily,
            names,
            _names(people_path),
            start,
            end,
            observations=obs,
            as_of=as_of,
            v2=v2,
            today=as_of,
            sources=sources,
            policy=policy,
        )


def run(
    today: date | None = None,
    *,
    sources: dict | None = None,
    v2_dir: Path | str | None = None,
    derived_dir: Path | str | None = None,
    scores_dir: Path | str | None = None,
    cache_dir: Path | str | None = None,
    offline: bool = False,
    lookback: int = LOOKBACK_DAYS,
    retry_days: int = MISSING_RETRY_DAYS,
    policy: str = "latest",
    crash_after: int | None = None,
    people_path: Path | str | None = "auto",
) -> dict:
    """Run the daily update for ``today`` (default: current UTC date).

    ``sources`` defaults to registered plugins that are not ``opt_in``.
    ``crash_after`` is a test-only hook: raise :class:`SimulatedCrash` after
    that many day-units. Returns a report dict (also written to the run log).
    """
    if today is None:
        today = _utc_today()
    if sources is None:
        from popindex.sources import registry

        sources = _default_sources(registry())
    v2, derived, scores, cache = resolve_dirs(v2_dir, derived_dir, scores_dir, cache_dir)
    if people_path == "auto":
        candidate = ROOT / "data" / "reference" / "people.csv"
        people_path = candidate if candidate.exists() else None
    elif people_path is not None:
        people_path = Path(people_path)
    # Backdated runs would append vintages dated before already-published
    # ones and silently rewrite `--as-of` history (red team R2 rt-late-data,
    # attack F2), so refuse them. Same-day re-runs stay allowed (idempotent).
    for name in sorted(set(sources) | _present_sources(v2)):
        newest = storage.latest_retrieved(name, v2)
        if newest is not None and today < newest:
            raise UpdateError(
                f"refusing backdated run for {today.isoformat()}: {name} already has a "
                f"vintage retrieved {newest.isoformat()} (would rewrite as-of history)"
            )
    started = datetime.now(timezone.utc).isoformat()
    plan: dict[str, list[str]] = {}
    fetched_plan: dict[str, list[str]] = {}
    report_sources: dict[str, dict] = {}
    units_done = 0

    for name in sorted(sources):
        src = sources[name]
        lag = lag_of(src)
        due = today - timedelta(days=lag)
        cap = latest_available(src)
        if cap is not None:
            due = min(due, cap)
        entry: dict = {
            "lag": lag,
            "due": due.isoformat(),
            "seeded": False,
        }
        ready = credentials_ready(src)
        if ready is False:
            hint = credentials_hint(src)
            print(f"{name}: skipped (missing API credentials; {hint})", flush=True)
            entry.update(
                {
                    "status": "skipped-no-key",
                    "targets": [],
                    "gaps": [],
                    "largest_revision": None,
                    "hint": hint,
                }
            )
            report_sources[name] = entry
            plan[name] = []
            continue
        seeded = _seed_if_empty(src, v2, today)
        entry["seeded"] = seeded is not None
        repaired = storage.repair_manifest(name, v2)  # orphan from a killed run
        folded = storage.fold_vintages(name, v2, policy=policy)
        stored_days = {day for _, day in folded}
        last_stored = max((date.fromisoformat(d) for d in stored_days), default=None)
        already_missing = _recorded_missing(name, v2)
        missing_days = {day for _, day in already_missing}
        targets = _plan_targets(
            last_stored, due, stored_days, lookback, retry_days, missing_days=missing_days
        )
        plan[name] = [d.isoformat() for d in targets]
        if repaired:
            entry["repaired_manifest"] = repaired
        if not targets:
            entry.update(
                {
                    "status": "up-to-date",
                    "targets": [],
                    "gaps": storage.gaps(name, v2, through=due),
                    "largest_revision": None,
                    "n_duplicates": 0,
                }
            )
            report_sources[name] = entry
            continue
        entry["targets"] = plan[name]
        vintages_before = set(storage.list_vintages(name, v2))
        fetched: dict[tuple[str, str], float] = {}
        fetched_days: list[date] = []
        n_duplicates = 0
        skipped_offline = False
        fetch_error: str | None = None
        for day in targets:
            # One source's network failure (a stalled download, a host the local
            # network blocks) must not sink the run: keep the days fetched so far,
            # leave this day unrecorded so the next run retries it, and let the
            # other sources and the scoring go ahead. The headline still waits
            # for every active source (W5 Q4 (a)); check_run alerts on the failure.
            try:
                values, dup = _fetch_day(src, day, cache, today, offline)
            except Exception as exc:  # noqa: BLE001 - reported, never silent
                fetch_error = f"{day.isoformat()}: {type(exc).__name__}: {exc}"
                print(f"{name}: fetch failed on {fetch_error}", flush=True)
                break
            if values is None:
                skipped_offline = True
                break
            n_duplicates += dup
            for pid, value in values.items():
                fetched[(pid, day.isoformat())] = value
            fetched_days.append(day)
            units_done += 1
            fetched_plan[name] = [d.isoformat() for d in fetched_days]
            _write_json_atomic(
                _progress_path(v2, today),
                {"date": today.isoformat(), "plan": plan, "fetched": fetched_plan},
            )
            if crash_after is not None and units_done >= crash_after:
                raise SimulatedCrash(f"simulated crash after {units_done} units")
        if skipped_offline:
            entry.update(
                {
                    "status": "skipped-offline",
                    "fetched": [d.isoformat() for d in fetched_days],
                    "gaps": storage.gaps(name, v2, through=due),
                    "largest_revision": None,
                    "n_duplicates": n_duplicates,
                }
            )
            report_sources[name] = entry
            continue
        rows: list[storage.VintageRow] = []
        if fetched or fetched_days:
            have_rows = {day for _, day in fetched}
            people = sorted({pid for pid, _ in folded} | {pid for pid, _ in fetched})
            for (pid, day), value in sorted(fetched.items()):
                prev = folded.get((pid, day))
                if prev is None:
                    rows.append(storage.VintageRow(pid, day, fmt(value), "", "new"))
                elif float(prev) != value:
                    rows.append(storage.VintageRow(pid, day, fmt(value), prev, "revised"))
            # Full gap days (no one reported): explicit missing for everyone known.
            # Partial days (Q-LD2 option b): person on day d−1 but absent on d.
            # One missing row per (person, day) even when both rules apply.
            queued_missing: set[tuple[str, str]] = set()
            gap_days = {d for d in fetched_days if d.isoformat() not in have_rows}
            for day in fetched_days:
                iso = day.isoformat()
                prev_iso = (day - timedelta(days=1)).isoformat()
                expected = {pid for pid, d in folded if d == prev_iso}
                present = {pid for pid, d in fetched if d == iso}
                absent = set(people) - present if day in gap_days else expected - present
                for pid in sorted(absent):
                    key = (pid, iso)
                    if key in folded or key in already_missing or key in queued_missing:
                        continue
                    rows.append(storage.VintageRow(pid, iso, "", "", "missing"))
                    queued_missing.add(key)
        valued = {d for _, d in fetched}
        raw = _write_evidence(src, [d for d in fetched_days if d.isoformat() in valued], v2)
        vintage = storage.write_vintage(name, today, rows, raw, v2_dir=v2) if rows else None
        if vintage is not None or seeded is not None:
            storage.rebuild_derived(name, v2, derived, policy)
        new_files = sorted(set(storage.list_vintages(name, v2)) - vintages_before)
        entry.update(
            {
                "status": "fetch-failed" if fetch_error else ("updated" if new_files else "noop"),
                **({"error": fetch_error} if fetch_error else {}),
                "n_new": sum(1 for r in rows if r.status == "new"),
                "n_revised": sum(1 for r in rows if r.status == "revised"),
                "n_missing": sum(1 for r in rows if r.status == "missing"),
                "n_duplicates": n_duplicates,
                "vintage": _rel(vintage, v2) if vintage else None,
                "no_data": not fetched,
                "gaps": storage.gaps(name, v2, through=due),
                "largest_revision": _largest_revision(rows),
            }
        )
        report_sources[name] = entry

    latest = _recompute(
        sources, v2, derived, scores, policy, people_path, today=today, retry_days=retry_days
    )

    # W1 open universe (owner-approved D / C / A-quarterly + miss audit): grow
    # membership from a mandatory rule-D SPARQL/dump snapshot, refresh the fixed
    # reference pool on quarter boundaries, write the API shortlist, and publish
    # the miss audit. Runs after score recompute so shortlist top-K can read
    # yesterday's rows from history.csv.gz; when the pool is refreshed (new
    # quarter) the scores are recomputed against it below (decisions/w1-pool.md).
    # A missing snapshot fails the update loudly (no false-D
    # seed+wiki-tops universe). Prior-quarter observations feed pool rule A's
    # top-N-per-source half from stored vintages.
    from popindex.universe import UniverseError, run_w1_daily
    from popindex.universe.pool import needs_refresh as pool_needs_refresh

    people_for_w1 = people_path if isinstance(people_path, Path) else None
    w1_obs: list[tuple[str, str, float]] | None = None
    if pool_needs_refresh(v2, today):
        w1_obs = _w1_prior_quarter_observations(sources, v2, derived, policy, today)
    try:
        w1_report = run_w1_daily(
            today,
            v2_dir=v2,
            scores_dir=scores,
            cache_dir=cache,
            people_path=people_for_w1,
            offline=offline,
            observations=w1_obs,
        )
    except UniverseError as exc:
        raise UpdateError(str(exc)) from exc
    if w1_report.get("pool_refreshed"):
        # A new quarter's pool was just written: rescore so the new quarter's days are scored
        # against it from their first publication (a day's score then never changes later).
        latest = _recompute(
            sources, v2, derived, scores, policy, people_path, today=today, retry_days=retry_days
        )

    finished = datetime.now(timezone.utc).isoformat()
    report = {
        "date": today.isoformat(),
        "started_at": started,
        "finished_at": finished,
        "offline": offline,
        "sources": report_sources,
        "w1": w1_report,
        "scores": {
            "date": latest["date"],
            "window": latest["window"],
            "latest": "latest.json",
            "history": "history.csv.gz",
        },
    }
    _write_json_atomic(_run_log_path(v2, today), report)
    try:
        _progress_path(v2, today).unlink()
    except OSError:
        pass
    return report


def cli(argv: list[str] | None = None) -> int:
    """``python -m popindex update`` entry point. Returns an exit code."""
    import argparse

    ap = argparse.ArgumentParser(
        prog="popindex update",
        description="Fetch each source's latest days, append vintages, recompute scores.",
    )
    ap.add_argument("--date", default=None, help="today D (YYYY-MM-DD; default: current UTC date)")
    ap.add_argument("--offline", action="store_true", help="use cached data only; never hit the network")
    ap.add_argument(
        "--sources",
        default=None,
        help="comma-separated source names (default: registered non-opt-in sources)",
    )
    ap.add_argument(
        "--as-of",
        default=None,
        help="print the index as known on day X (YYYY-MM-DD); fetches nothing, writes nothing",
    )
    ap.add_argument(
        "--gaps",
        action="store_true",
        help="print outstanding gaps per source; fetches nothing, writes nothing",
    )
    args = ap.parse_args(argv)
    return run_cli_args(args.date, args.offline, args.sources, args.as_of, args.gaps)


def _parse_cli_date(value: str | None, flag: str) -> date | None:
    """Parse a CLI date flag, printing the usage error and returning None."""
    if value is None:
        return _utc_today()
    try:
        return date.fromisoformat(value)
    except ValueError:
        print(f"error: bad {flag} {value!r} (want YYYY-MM-DD)", flush=True)
        return None


def _select_cli_sources(sources_arg: str | None) -> dict | None:
    """Registered sources filtered by `--sources`, or None after an error.

    With no ``--sources``, opt-in (key-gated) plugins are excluded so the
    daily job needs no keys. Name them explicitly to fetch into v2 storage.
    """
    from popindex.sources import registry

    sources = registry()
    if not sources_arg:
        return _default_sources(sources)
    wanted = [s.strip() for s in sources_arg.split(",") if s.strip()]
    unknown = [s for s in wanted if s not in sources]
    if unknown:
        print(
            f"error: unknown source(s): {', '.join(unknown)} (have: {', '.join(sorted(sources))})",
            flush=True,
        )
        return None
    return {s: sources[s] for s in wanted}


def _print_gaps(today: date, sources: dict) -> int:
    """Print outstanding gaps per source (read-only). Returns an exit code."""
    v2, _, _, _ = resolve_dirs(None, None, None, None)
    for name in sorted(set(sources) | _present_sources(v2)):
        src = sources.get(name)
        lag = lag_of(src) if src is not None else 1
        due = today - timedelta(days=lag)
        cap = latest_available(src) if src is not None else None
        if cap is not None:
            due = min(due, cap)
        gap_days = storage.gaps(name, v2, through=due)
        if not gap_days:
            print(f"{name}: no gaps (through {due.isoformat()})")
        elif len(gap_days) == 1:
            print(f"{name}: 1 gap: {gap_days[0]} (through {due.isoformat()})")
        else:
            print(f"{name}: {len(gap_days)} gaps: {', '.join(gap_days)} (through {due.isoformat()})")
    return 0


def run_cli_args(
    date_str: str | None,
    offline: bool,
    sources_arg: str | None,
    as_of_str: str | None = None,
    gaps_only: bool = False,
) -> int:
    """Shared body for ``update.cli`` and the ``__main__`` subcommand."""
    if as_of_str and gaps_only:
        print("error: choose only one of --as-of, --gaps", flush=True)
        return 2
    if as_of_str:
        as_of = _parse_cli_date(as_of_str, "--as-of")
        if as_of is None:
            return 2
        sources = _select_cli_sources(sources_arg)
        if sources is None:
            return 2
        print(json.dumps(scores_as_of(as_of, sources=sources), indent=2))
        return 0
    if gaps_only:
        today = _parse_cli_date(date_str, "--date")
        if today is None:
            return 2
        sources = _select_cli_sources(sources_arg)
        if sources is None:
            return 2
        return _print_gaps(today, sources)
    today = _parse_cli_date(date_str, "--date")
    if today is None:
        return 2
    sources = _select_cli_sources(sources_arg)
    if sources is None:
        return 2
    try:
        report = run(today, sources=sources, offline=offline)
    except UpdateError as exc:
        print(f"error: {exc}", flush=True)
        return 2
    for name in sorted(report["sources"]):
        entry = report["sources"][name]
        if entry.get("status") == "skipped-no-key":
            continue  # already printed at skip time
        print(
            f"{name}: {entry['status']} "
            f"(due {entry['due']}, +{entry.get('n_new', 0)} new, "
            f"{entry.get('n_revised', 0)} revised, {entry.get('n_missing', 0)} missing, "
            f"{len(entry.get('gaps', []))} gaps)"
        )
    w1 = report.get("w1") or {}
    if w1:
        print(
            f"w1: entry_rule={w1.get('entry_rule')} "
            f"n_members={w1.get('n_members')} "
            f"n_via_snapshot={w1.get('n_via_snapshot')} "
            f"pool={w1.get('pool_version')}"
        )
    print(f"scores for {report['scores']['date']} -> data/scores/latest.json")
    return 0


def tree_bytes(roots: Iterable[Path], exclude_names: tuple[str, ...] = ("runs",)) -> dict[str, str]:
    """Map of relpath -> sha256 for every file under ``roots`` (test helper).

    ``runs/`` run logs carry wall-clock timestamps and are excluded, so two
    runs for the same date compare byte-identical.
    """
    out: dict[str, str] = {}
    for root in roots:
        root = Path(root)
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.name.endswith(".tmp"):
                continue
            rel = path.relative_to(root).as_posix()
            if rel.split("/")[0] in exclude_names:
                continue
            out[f"{root.name}/{rel}"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out
