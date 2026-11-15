# Logbook: b-g1-pool (G-1: lock the W1 reference pool and wire it into index.py Step 2)

Date: 2026-11-14. Role: builder. Attempt 2 (attempt 1 conflicted with the G-6 lag-guard merge in `popindex/update.py`; redone on top of it).

## Decision basis

- Owner (`decisions/w1-universe.md`): comparability **C** (percentile against a fixed, versioned reference pool), pool rule **A** (top N per source over a base period ∪ region × field stratified sample), refreshed **quarterly**.
- Locked here by **delegated decision** (owner standing rule 2026-11-09): [`decisions/w1-pool.md`](../decisions/w1-pool.md).
  - **N = 500** per source over the previous calendar quarter.
  - **Stratified sample of 500**, region × field, equal allocation (round-robin), order inside a stratum = sha256(version | QID).
  - **K = 100**; the surfaced window stays **30 days**.
  - Step 2 formula **(L + E/2 + 1/2)/(n + 1)** against the pool members in the cell.
  - No floor; a cell with no pool member keeps v1's r/(n+1).
- These values were chosen from the research (API budget, top resolution, representativeness, simplicity). They were **not** chosen by scoring options on YouGov or events (`decisions/v2-done.md`). Nothing was tuned. The numbers below were measured once, after choosing.

## What changed

- `popindex/index.py` Step 2:
  - New `_pool_percentiles`, and the `REFERENCE_POOL = True` switch.
  - `reference_pool_dir()` / `use_reference_pool_dir()` choose the pool directory: an override, else `$POPINDEX_V2_DIR/universe/pool`, else the committed `data/v2/universe/pool`.
  - `daily_scores` picks the pool version in force for each day and passes it to `_day_scores`. `_day_scores` ranks an admitted source's cell against the pool when the cell holds at least one pool member.
  - Weights (W4), Steps 3–5 and the v1 GLS path are untouched.
- `popindex/universe/pool.py`:
  - Keyed-hash stratified order. It used to sort by QID, which favours old, famous items.
  - `load_versions`, `version_for_day`, and a per-version `<YYYY-Qn>.meta.json`.
  - `write_pool(note=...)`.
- `popindex/update.py`:
  - `_recompute` and `scores_as_of` score against the run's own `v2/universe/pool`.
  - When `run_w1_daily` refreshes the pool (first run of a quarter), the update recomputes, so the new quarter is scored against the new pool from its first publication. No human step.
- `scripts/build_reference_pool.py` builds the committed versions from committed data with the same functions.
- Committed `data/v2/universe/pool/2025-Q1 … 2026-Q4.csv` (+ meta, `current.json` = 2026-Q4). Each version has 210 members, all from the per-source tops.
  - 2025-Q1 is bootstrapped from itself; its meta says so.
  - The sample was not drawn, because no rule-D snapshot exists in this checkout (no `.popindex-cache/universe`, no `data/v2/universe/snapshots`). The meta says so.
- `tests/test_reference_pool_scoring.py` (new, 8 tests):
  - the locked parameters;
  - committed versions cover every scored quarter;
  - version selection;
  - the pool formula equals v1 inside the pool and outsiders move nobody;
  - a joiner world: with the pool, 50 spam joiners at 10⁹ move no real score, while the v1 live percentile does move them;
  - update wiring;
  - committed pool = rule A rebuilt from committed data;
  - committed scores are identical with and without the pool.
- `params.py` / `universe/__init__.py` docstrings, `METHOD.md` ("Step 2 under W1"), `docs/v2-tools.md` W1 rows, `research/v2/final-gaps.md` (G-1 FIXED).

## Measured effect on scores

Window 2025-01-01..2026-10-31, 4 sources (bluesky, gdelt, hackernews, wikipedia), 210 people. Measured with `period_score` and `validate.run()` before and after the change.

**Top-20 (before = after, bit-identical scores):**

| # | QID | score |
|---|---|---|
| 1 | Q22686 | 0.981882 |
| 2 | Q317521 | 0.975268 |
| 3 | Q26876 | 0.874615 |
| 4 | Q6279 | 0.863639 |
| 5 | Q7747 | 0.851562 |
| 6 | Q26707663 | 0.846350 |
| 7 | Q7407093 | 0.842672 |
| 8 | Q312556 | 0.839026 |
| 9 | Q76 | 0.835294 |
| 10 | Q43723 | 0.803016 |
| 11 | Q36215 | 0.794904 |
| 12 | Q6383803 | 0.784408 |
| 13 | Q5284 | 0.780811 |
| 14 | Q19837 | 0.777307 |
| 15 | Q36159 | 0.767628 |
| 16 | Q10853588 | 0.759730 |
| 17 | Q33240 | 0.746318 |
| 18 | Q39829 | 0.739992 |
| 19 | Q3874799 | 0.734782 |
| 20 | Q2599 | 0.732427 |

**Offline validate:**

| | before | after |
|---|---|---|
| yougov_spearman (n = 169) | 0.598149 | 0.598149 |
| event_recall (41 events) | 0.878049 | 0.878049 |

**Why there is no change:** every one of the 210 committed people is in some source's top 500 in every base quarter, so each quarter's pool holds all of them. With every reported person a pool member, (L + E/2 + 1/2)/(n + 1) equals v1's r/(n + 1) exactly. `test_committed_scores_unchanged_when_every_scored_person_is_in_the_pool` checks this.

**Counterfactual showing the pool is in use:** 300 fake joiners (not in any pool) with 10⁹ Wikipedia views every day.

| Step 2 | max \|Δ score\| of the 210 real people | real top-20 order unchanged |
|---|---|---|
| v1 live percentile (`REFERENCE_POOL=False`) | 0.145901 | no |
| reference pool (live) | **0.0** | yes |

## Red-team pins

**No red-team pin moved, and none was re-pinned.**
- All `tests/redteam/` tests pass unchanged, including the slow real-data pins: `test_real_*`, the swarm / split / target gain bounds, the day-D pump and withholding pins, and the month-end pins.
- No test file was edited apart from adding `tests/test_reference_pool_scoring.py`.
- `tests/acceptance/` and `popindex/types.py` are untouched.
- Why nothing moved: the committed people are all pool members. Attacks that add fake people now score those fakes against the pool, and the fakes cannot move real people.

## Tests run

- Fast set `uv run pytest -m 'not slow' -q`: **579 passed**, 71 deselected (124.96 s).
- All slow tests by name (`uv run pytest -m slow -q tests`; the change touches every real-data scoring path): **70 passed, 1 failed**.
  - The failure is `tests/acceptance/test_real_world.py::test_agrees_with_surveys_and_catches_known_events`: yougov_spearman 0.598149 < 0.6.
  - It is the known G-10 shortfall, accepted by the owner on 2026-11-14 (`decisions/w4-yougov.md`), and it is the **same value as before this change**. It was not caused by G-1, and nothing was tuned for it.
- First fast run (before the fix) failed the frozen `tests/acceptance/test_simple.py::test_core_is_small` (index.py 325 > 300 lines). The pool helpers were moved into `popindex/universe/pool.py`; index.py is now 274 counted lines. The test was not touched.
- New tests run in ≤ 1.5 s each, so none was added to the SLOW list.

## Attempt 2 (rebased on G-6)

- Attempt 1's change was re-applied on top of `ba236db` (G-6 lag guard). The only conflict was `popindex/update.py`: G-6 gave `_recompute` / `scores_as_of` new `_latest_payload` arguments (`v2`, `today`, `sources`, `retry_days`, `policy`). The pool context (`use_reference_pool_dir`) now wraps the G-6 versions of both functions unchanged. The quarter-refresh rescore in `run()` passes `today` and `retry_days` through, so it applies the same lag guard as the first recompute.
- Re-measured on the merged code: fast set **580 passed**, 71 deselected. Slow set by name (`-m slow`): **70 passed, 1 failed**. The failure is the same G-10 YouGov value (0.598149 < 0.6), accepted by the owner, and unchanged by this task.
- The top-20, validate numbers and red-team pins above hold unchanged. `test_committed_scores_unchanged_when_every_scored_person_is_in_the_pool` and all `tests/redteam/` pins pass.

## Assumptions

- Production `data/v2` is the update's v2 dir, so the committed pool files are the ones the cron update reads and refreshes.
- The committed 2026-Q4 version is final for 2026-Q4. The live update first draws the stratified sample at the 2027-Q1 refresh. It does not rebuild 2026-Q4, so already-published days keep their scores.
- Days before 2025-Q1 (outside committed data) have no pool and keep v1's r/(n+1).

## For later tasks

- R2-7 (discovery spam) can now be re-attacked against the built pool. A spam entrant outside the pool cannot move others by construction (tested), but its own pool-relative score is not capped below 1.
- When a rule-D snapshot is available, consider rerunning `scripts/build_reference_pool.py --snapshot <dump>` **only for future quarters**. Rebuilding past versions would change published scores (W5 immutability).
