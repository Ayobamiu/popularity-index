# Logbook: b-w1-approved (build owner-approved W1)

Date: 2026-11-08. Role: builder. Attempt fixing reviewer false-D rejection.

## Decision quoted

From `decisions/w1-universe.md`:

> q1: with my prior suggestions, i go with D (which you also recommended) q2: C (rec) q3: A, but it needs to be refreshed more frequently

> on w1, i agree with your suggestion: yes, plus a published check on who it misses. quarterly check seems right

**Allows:** entry D, comparability C, pool A with quarterly refresh, published miss audit.
**Does not lock:** exact N, K, shortlist window, stratification recipe — needed before changing scores.

## What was wrong (reviewer)

Previous builds claimed `entry_rule: D` when `resolve_snapshot` returned
`None`, then grew membership from `people.csv` seed + wiki-top admits while
`population` could still be a SPARQL COUNT. Live SPARQL soft-failed to `[]`.
That is false-D.

## What was built

- `popindex/universe/`: entry D, pool C/A-quarterly, shortlist, miss audit,
  surface signals, SPARQL/dump snapshot ingest.
- **Mandatory snapshot:** `run_w1_daily` raises `UniverseError` if no non-empty
  rule-D snapshot; `update.run` turns that into `UpdateError` (CLI exit 2).
  No seed / wiki-top membership without snapshot ingest first.
- **Live success always caches** full materialization to
  `.popindex-cache/universe/rule-d-latest.csv.gz` **and**
  `data/v2/universe/snapshots/latest.csv.gz` (no human dump drop later).
- Live SPARQL exceptions / empty results raise (stale cache may still save a
  run); they never soft-fail into seed+tops labeled D.
- Wired into `python -m popindex update` after score recompute; prior-quarter
  observations feed pool tops from stored vintages.
- **`popindex/index.py` untouched.** Frozen v1 contract untouched.
- Docs: `docs/v2-tools.md`, `docs/daily-update.md`, README pointer.
- Tests: `tests/test_universe_w1.py` — D requires `admitted_via=sparql-snapshot`
  membership ≫ seed; missing snapshot fails update; live cache persistence;
  fixture under `tests/fixtures/universe/`. `tests/conftest.py` sets
  `POPINDEX_W1_SNAPSHOT` to that fixture for other update tests.

## Assumptions

- Provisional N/K/window/stratification stay infrastructure-only until locked.
- Full ~4.85M dump stays out of git.
- Miss audit matches GDELT names by folded display name until W3.

## For later tasks

- Lock N/K/stratification, then switch Step 2 to fixed-pool percentiles.
- Production cron needs one successful live SPARQL (or a dropped dump) before
  offline-only updates can claim D.
