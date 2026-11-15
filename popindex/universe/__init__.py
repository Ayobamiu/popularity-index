"""W1 open universe: entry rule D, fixed-pool comparability C, miss audit.

Owner-approved (`decisions/w1-universe.md`). Wired into
``python -m popindex update`` so membership, shortlist, reference pool and the
miss audit advance with no human input. Does **not** change
``popindex/index.py`` scoring (Step 2 ranks against the pool; decisions/w1-pool.md).

Entry rule D membership requires a dated SPARQL/dump snapshot of every
Wikidata human with ≥1 Wikipedia article (``admitted_via=sparql-snapshot``).
Without that snapshot the daily step fails loudly and does **not** claim
``entry_rule: D`` or grow membership from seed/`people.csv` + wiki-tops alone.
Seed and wiki-tops are optional overlays only after snapshot ingest. The
research candidate lister package stays separate; this module does not import it.
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from typing import Iterable, Sequence

from popindex.universe import entry, miss_audit, pool, shortlist, snapshot, surface
from popindex.universe.params import (
    SHORTLIST_SURFACED_DAYS,
    STRATIFIED_SAMPLE_SIZE,
    TOP_N_PER_SOURCE,
    YESTERDAY_TOP_K,
)
from popindex.universe.snapshot import SnapshotRequiredError, SnapshotRow

ROOT = Path(__file__).resolve().parents[2]

# Re-export for callers / tests.
__all__ = [
    "SnapshotRequiredError",
    "UniverseError",
    "iter_member_qids",
    "load_shortlist_for",
    "run_w1_daily",
]


class UniverseError(RuntimeError):
    """W1 step cannot claim entry rule D (missing snapshot or other hard failure)."""


def _allow_live_surface(offline: bool) -> bool:
    """Live Wikimedia/GDELT surface fetch: on for real daily runs, off under pytest.

    Update unit tests call ``update.run`` with ``offline=False`` and local Demo
    sources; they must not hang on multi-minute pageview/GKG downloads.
    Pytest sets ``PYTEST_CURRENT_TEST``. Production / cron has no such variable,
    so the universe still grows with no human input.
    """
    if offline:
        return False
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return False
    if os.environ.get("POPINDEX_W1_SURFACE", "").lower() in {"0", "false", "off", "cache"}:
        return False
    return True


def run_w1_daily(
    today: date,
    *,
    v2_dir: Path,
    scores_dir: Path | None = None,
    cache_dir: Path | None = None,
    people_path: Path | None = None,
    offline: bool = False,
    surfaced_humans: list[tuple[str, str]] | None = None,
    gdelt_names: list[tuple[str, int]] | None = None,
    population: int | None = None,
    observations: list[tuple[str, str, float]] | None = None,
    fetcher=None,
    snapshot_path: Path | None = None,
    snapshot_rows: Sequence[SnapshotRow] | None = None,
    snapshot_max_rows: int | None = None,
) -> dict:
    """Run one mechanical W1 day. Idempotent for fixed inputs. Never prompts.

    Requires a non-empty rule-D SPARQL/dump snapshot before claiming
    ``entry_rule: D``. Seed/`people.csv` and wiki-tops are overlays after
    snapshot ingest only.

    Parameters
    ----------
    surfaced_humans
        Optional ``(qid, name)`` humans already known to have a Wikipedia
        article (e.g. from a Wikimedia top list). Used for the shortlist
        surface and as optional redundant admits **after** snapshot ingest.
    gdelt_names
        Optional ``(name, article_count)`` for the miss audit.
    observations
        Optional ``(source, person_id, value)`` rows for the pool's prior
        quarter (already restricted to that base period).
    snapshot_path / snapshot_rows
        Rule-D SPARQL/dump materialization. Tests inject a fixture; production
        resolves cache / env / live SPARQL via ``snapshot.resolve_snapshot``.
    """
    if people_path is None:
        candidate = ROOT / "data" / "reference" / "people.csv"
        people_path = candidate if candidate.exists() else None

    # --- resolve rule-D snapshot FIRST (mandatory) ---
    try:
        snap = snapshot.resolve_snapshot(
            today=today,
            cache_dir=cache_dir,
            v2_dir=v2_dir,
            offline=offline,
            path=snapshot_path,
            rows=snapshot_rows,
            fetcher=fetcher,
            max_rows=snapshot_max_rows,
        )
    except SnapshotRequiredError as exc:
        raise UniverseError(str(exc)) from exc

    if snap is None or not snap.rows:
        raise UniverseError(
            "rule-D SPARQL/dump snapshot required before claiming entry rule D; "
            "found none (set POPINDEX_W1_SNAPSHOT, place "
            "data/v2/universe/snapshots/latest.csv[.gz], keep a cache under "
            ".popindex-cache/universe/rule-d-latest.csv.gz, or allow a live "
            "SPARQL materialization). Refusing to seed people.csv or admit "
            "wiki-tops as the universe."
        )

    # --- resolve surface signals (no human input; soft-fail) ---
    # Surface is for shortlist / miss-audit overlays only; never the universe.
    humans = list(surfaced_humans) if surfaced_humans is not None else None
    names = list(gdelt_names) if gdelt_names is not None else None
    pop = population
    if humans is None or names is None or pop is None:
        cached = surface.load_cached_surface(cache_dir, today) if cache_dir else None
        if cached:
            if humans is None:
                humans = [(q, n) for q, n in cached.get("humans") or []]
            if names is None:
                names = [(n, int(c)) for n, c in cached.get("gdelt_names") or []]
            if pop is None and cached.get("population") is not None:
                pop = int(cached["population"])
        elif _allow_live_surface(offline):
            try:
                payload = surface.fetch_surface_signals(
                    today, fetcher=fetcher or surface.http_fetch
                )
                if cache_dir is not None:
                    surface.write_cached_surface(cache_dir, today, payload)
                if humans is None:
                    humans = [(q, n) for q, n in payload.get("humans") or []]
                if names is None:
                    names = [(n, int(c)) for n, c in payload.get("gdelt_names") or []]
                if pop is None and payload.get("population") is not None:
                    pop = int(payload["population"])
            except Exception:
                humans = humans or []
                names = names or []
        else:
            humans = humans or []
            names = names or []
    humans = humans or []
    names = names or []

    # --- entry rule D: ingest SPARQL/dump snapshot into members ---
    members, n_snapshot_new = snapshot.ingest_snapshot(v2_dir, snap.rows, today=today)
    snap_attrs = snapshot.attrs_from_rows(snap.rows)
    snapshot_info = snapshot.write_ingest_meta(
        v2_dir,
        today=today,
        source=snap.source,
        n_rows=len(snap.rows),
        n_new=n_snapshot_new,
        retrieved=snap.retrieved,
    )
    if pop is None:
        pop = len(snap.rows)

    # Optional overlays only after snapshot ingest (seed ⊂ D; wiki-tops ⊂ D).
    n_seeded = 0
    if people_path is not None:
        before = len(members)
        members = entry.seed_from_people_csv(v2_dir, people_path, today)
        n_seeded = len(members) - before

    members, n_admitted = entry.admit(
        v2_dir, humans, today=today, admitted_via="wiki-top"
    )
    if population is not None:
        pop_source = "sparql-count"
        pop = population
    else:
        pop_source = "sparql-snapshot"
        if pop is None:
            pop = len(snap.rows)
    pop_payload = entry.write_population(
        v2_dir,
        today=today,
        count=int(pop),
        source=pop_source,
    )

    # --- surfaced window + shortlist ---
    shortlist.record_surfaced(v2_dir, today, [q for q, _ in humans])
    surfaced = shortlist.load_surfaced_window(
        v2_dir, today, window_days=SHORTLIST_SURFACED_DAYS
    )

    # --- reference pool (rule A, quarterly) ---
    # Stratified sample draws from rule-D membership attrs (snapshot + people).
    pool_refreshed = False
    if pool.needs_refresh(v2_dir, today):
        base_start, base_end, base_q = pool.prior_quarter_bounds(today)
        obs = list(observations or [])
        tops = pool.top_n_per_source(obs, n=TOP_N_PER_SOURCE) if obs else {}
        attrs: dict[str, tuple[str, str]] = dict(snap_attrs)
        if people_path is not None:
            for q, pair in pool.attrs_from_people_csv(people_path).items():
                attrs[q] = pair  # people.csv wins when both know the QID
        for q in members:
            attrs.setdefault(q, ("unknown", "unknown"))
        sample = pool.stratified_sample(
            attrs, size=STRATIFIED_SAMPLE_SIZE, seed_key=pool.quarter_id(today)
        )
        # Pool rule A only: top-N-per-source ∪ stratified sample.
        pool_members = pool.build_pool_members(per_source_tops=tops, sample=sample)
        pool.write_pool(
            v2_dir,
            today=today,
            members=pool_members,
            base_start=base_start,
            base_end=base_end,
            base_quarter=base_q,
            per_source_tops=tops,
            stratified=sample,
        )
        pool_refreshed = True
    pool_qids = pool.load_pool_qids(v2_dir)

    top_k = shortlist.yesterday_top_k(scores_dir, k=YESTERDAY_TOP_K, today=today)
    sl = shortlist.build_shortlist(pool_qids=pool_qids, surfaced=surfaced, top_k=top_k)
    shortlist.write_shortlist(v2_dir, today, sl)

    # --- published miss audit ---
    audit = miss_audit.update_from_gdelt_names(
        v2_dir, today=today, names=names, members=members
    )

    n_via_snapshot = sum(
        1 for m in members.values() if m.admitted_via == "sparql-snapshot"
    )
    return {
        "date": today.isoformat(),
        "entry_rule": "D",
        "comparability": "C",
        "pool_rule": "A",
        "pool_refresh": "quarterly",
        "n_members": len(members),
        "n_seeded": n_seeded,
        "n_admitted": n_admitted,
        "n_snapshot_new": n_snapshot_new,
        "n_via_snapshot": n_via_snapshot,
        "n_snapshot_rows": len(snap.rows),
        "snapshot": snapshot_info,
        "population": pop_payload,
        "n_surfaced_today": len({q for q, _ in humans}),
        "n_shortlist": len(sl),
        "pool_version": pool.load_current(v2_dir).get("version") if pool.load_current(v2_dir) else None,
        "pool_refreshed": pool_refreshed,
        "miss_audit": {"n_open": audit["n_open"], "n_resolved": audit["n_resolved"]},
        "params": {
            "top_n_per_source": TOP_N_PER_SOURCE,
            "stratified_sample_size": STRATIFIED_SAMPLE_SIZE,
            "shortlist_surfaced_days": SHORTLIST_SURFACED_DAYS,
            "yesterday_top_k": YESTERDAY_TOP_K,
            "snapshot_refresh_days": params_snapshot_refresh(),
        },
        "scoring_unchanged": True,
    }


def params_snapshot_refresh() -> int:
    from popindex.universe.params import SNAPSHOT_REFRESH_DAYS

    return SNAPSHOT_REFRESH_DAYS


def load_shortlist_for(v2_dir: Path, day: date) -> list[str]:
    """Convenience for API sources: the mechanical shortlist for ``day``."""
    return shortlist.load_shortlist(v2_dir, day)


def iter_member_qids(v2_dir: Path) -> Iterable[str]:
    return entry.load_members(v2_dir).keys()
