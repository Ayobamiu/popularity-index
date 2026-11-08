# Logbook: b-w1-approved (build owner-approved W1)

Date: 2026-11-08. Role: builder. Attempt 2 (docs / scope fix after reviewer rejection).

## Decision quoted

From `decisions/w1-universe.md`:

> q1: with my prior suggestions, i go with D (which you also recommended) q2: C (rec) q3: A, but it needs to be refreshed more frequently

> on w1, i agree with your suggestion: yes, plus a published check on who it misses. quarterly check seems right

**Allows:** entry D, comparability C, pool A with quarterly refresh, published miss audit.
**Does not lock:** exact N, K, shortlist window, stratification recipe — needed before changing scores.

## What was built (attempt 1, kept)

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
- Tests: `tests/test_universe_w1.py` — D requires `admitted_via=sparql-snapshot`
  membership ≫ seed; missing snapshot fails update; live cache persistence;
  fixture under `tests/fixtures/universe/`. `tests/conftest.py` sets
  `POPINDEX_W1_SNAPSHOT` to that fixture for other update tests.

## Attempt 2 fixes (reviewer)

1. **Restored** the deleted W2 B2 "Key-gated search-intent sources" section in
   `docs/daily-update.md` (naver/yandex env vars, opt-in commands, Google
   Trends note). W1 text is additive only.
2. **Restored** original `--sources` wording in `docs/daily-update.md` and
   `docs/v2-tools.md` (scored sources; default excludes opt-in / key-gated
   plugins) so docs match `popindex/update.py` (`is_opt_in` /
   `_default_sources`). Restored the W2 B2 pointer in `docs/v2-tools.md`.
3. **`popindex/kinds.py` `clear_registry_cache` kept (justified, not W1
   method):** W4's `tests/test_kinds_registry.py` monkeypatches
   `kinds.load_registry` with a plain lambda
   (`test_scoring_refuses_unpinned_kind_source`). The autouse teardown then
   calls `clear_registry_cache()`, which must not assume `cache_clear` exists
   on whatever is currently bound. Without `getattr(..., "cache_clear", None)`,
   fast tests ERROR at teardown (`AttributeError: 'function' object has no
   attribute 'cache_clear'`). No behaviour change for production; only
   defensive teardown. Decision does not speak to this; leaving the broken
   one-liner would fail the suite.
4. **Documented bootstrap plainly:** a live (non-`--offline`) update on a
   fresh checkout **self-heals** via QLever SPARQL and caches the dump; after
   that, cron needs no human input. `--offline` with no dump/cache correctly
   exits 2. One live SPARQL success **or** one dump drop is the only
   bootstrap step. Covered in `docs/daily-update.md` ("W1 rule-D bootstrap"),
   the recover table, and `docs/v2-tools.md` W1 section.

## Assumptions

- Provisional N/K/window/stratification stay infrastructure-only until locked.
- Full ~4.85M dump stays out of git.
- Miss audit matches GDELT names by folded display name until W3.

## For later tasks

- Lock N/K/stratification, then switch Step 2 to fixed-pool percentiles.
- Production: first cron tick must be live (not `--offline`) so SPARQL can
  bootstrap; after the cache exists, offline/resume paths work.
