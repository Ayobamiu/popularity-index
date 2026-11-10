# Logbook: rt-report-v10 — compile red-team round 2 into redteam/REPORT.md

**Date:** 2026-11-09. **Role:** red team (report only). **No code or tests changed.**

## What I did

- Gave every round-2 attack in `redteam/REPORT.md` an entry with goal, method, measured result,
  status, the `decisions/` file it relies on, and the exact test function names:
  R2-1 Sybil swarm, R2-2 noisy split under the floor, R2-3 month-end pump, R2-4 late data,
  R2-5 weight gaming, R2-7 discovery spam, R2-8 alias hijacking, R2-9 geo spoofing (G4–G9, G8r),
  and a new entry **R2-10** for the re-attack of the built fixes (it replaces the short
  "Round 2: re-test" section, with all its numbers kept).
- Replaced the stale "Awaiting owner decision (h-rt-fixes)" status lines. The decisions exist:
  `decisions/redteam-fixes.md` (Sybil and split deferred to W4; month_change B; late data b),
  `decisions/w4-weights.md` (settles Sybil and split), `decisions/w1-universe.md`,
  `decisions/w3-names.md`, `decisions/W6-geo-fixes.md`.
- Added an index table and a paragraph that names the three v1 attacks left untested
  (ROADMAP-v2.md W9 + W10): R2-1, R2-2, R2-3.
- Summary table: updated R2-1..R2-4 and R2-8 statuses; added rows for R2-5, R2-7, R2-10.
- Rewrote "Not yet attacked": the W9 + W10 items are all covered; gaps listed are discovery spam
  on the built `popindex/universe/`, stolen real handles, and R2-6 as planned.

## Fixes to make the report's test-name check pass

The check `grep -oE 'test_[a-z0-9_]+' redteam/REPORT.md` → `def <name>` in `tests/redteam`
failed on the report as I found it (24 misses):
- File names like `tests/redteam/test_r2_sybil_swarm.py` produce tokens that are not functions.
  I wrote every test file as a shell glob, `tests/redteam/*r2_sybil_swarm.py`, and said so under
  the summary table. The glob runs as written with pytest.
- Stale names after b-rt-fix-timing-v2 and b-geo-approved renamed tests:
  `test_pumping_last_three_days_stays_inside_option_b_bound`,
  `test_c_duplicated_rows_keep_one_and_log_n_duplicates`,
  `test_d_partial_day_writes_missing_and_retries_30_days`,
  `test_geo_gdelt_only_country_refused_as_press_only`,
  `test_geo_not_published_country_press_dropped_from_mixed_region`.
- Attack 5 cited a frozen acceptance test (in `tests/acceptance/`, not `tests/redteam/`); it is
  now described by file instead of by function name.

## Sources used

`redteam/round2/*.md`, the logbooks rt-sybil, rt-split-floor, rt-month-end, rt-late-data,
rt-weight-gaming-v2, rt-discovery-spam-v2, rt-alias-hijack, rt-geo-spoof, rt-retest-fixes-v2,
b-rt-fix-timing-v2, b-w1-approved, b-w3-approved-v2, the decisions above, and the test files'
function names (collected: `tests/redteam/test_r2_retest.py` has 26 functions, 65 cases).

## Judgement calls

- R2-1/R2-2 are marked "fixed by W4" on the strength of R2-10's live measurement (S1, S2), with
  their residuals (admitted fake operators, suffix-named feeds) named as open.
- R2-7 stays **open**: W1 is decided and built, but no red-team test attacks the built universe.
- R2-8 (b) is "defended by decision" (P chosen, P moves 0); (a) and (c) stay open.
- R2-6 (planned adversarial backfill orders) was never run as its own task; the report says so
  instead of claiming coverage.

## Checks

- Frozen contract diff against `contract-v1`: clean.
- Report test-name check: every `test_` name found in `tests/redteam`.
- `uv run pytest tests/redteam -q -m "not slow"`: 245 passed, 53 deselected (68 s).
- No `.py`, `pyproject.toml` or `uv.lock` change, so the fast-set gate is skipped by design.
