# R2 / A7: late-data and backfill games against the daily update

**Verdict: mixed.** The daily update's core promises hold under every attack I tried: committed
vintages are never edited, a revision is always a new vintage, and `update --as-of X` gives back
the index exactly as it was published on day X. **Three update/storage holes broke those promises
after a killed or misdated run. All three are fixed here** (E1, E2, F2 below), and each fix is
guarded by a test that fails on the old `popindex/update.py`. **Two source-side games still work
and need an owner decision:** a duplicated row counts k times (C2), and a partial day reads as
"the others got 0" (D). The proposals are in
[research/v2/redteam-fixes/rt-late-data.md](../../research/v2/redteam-fixes/rt-late-data.md).
`popindex/index.py` (scoring) is unchanged.

Regression test: [tests/redteam/test_r2_late_data.py](../../tests/redteam/test_r2_late_data.py)
(13 cases, offline, ~17 s). It asserts the measured behaviour, both the fixed holes and the open ones.

## Setup

All attacks run offline against `popindex.update.run` with a scripted in-memory source. Its
upstream is a mutable `{day: {person: value}}` dict, and a socket guard fails any network call.
There are two sources (`alpha`, `beta`, lag 1) and six people. P0, the attacker, is always the
smallest (~100 vs ~150 for P5). The store is bootstrapped with one run per day from 2026-10-09 to
2026-10-30. Defaults are `LOOKBACK_DAYS = 7`, `MISSING_RETRY_DAYS = 30` and `policy="latest"`.
Clean baseline: P0 scores 0.143 and ranks #6 of 6. Scores are within-day ranks across platforms
(METHOD.md), so a single platform-day pumped 1e6× can lift P0 at most to #1 on that platform.
Here that means 0.5, because one of two platforms carries half the weight.

"Published" means the `latest.json` a run writes. "As-of" means `update.scores_as_of(X)`, which
folds only vintages retrieved on or before X.

## Results

| # | Attack | Effect on published scores | As-of reproducibility | Status |
|---|---|---|---|---|
| A1 | Withhold day x (empty response), backfill it 1 day later with P0 at 1e6× | Day x is first recorded as a **gap** (explicit `missing` rows, never 0). The backfill is accepted on the next re-check, and P0's **history** score for day x goes 0.143 → **0.5**. `revision_log` records it (`status=new`, `first_seen=2026-11-02`). | Holds: `as_of(2026-11-01)` equals what was published that day | By design (W5). Bounded by rank scoring |
| A2 | Same, but the backfill arrives after the 30-day retry window | Never fetched. The day stays a gap for good | Holds | By design |
| B1 | Revise a day 3 days back (inside the 7-day look-back) to 1e6× | Lands as a **new** `revised` vintage. Older vintage bytes are untouched. History moves. `largest_revision` in the run report names P0 | Holds | By design. Policy Q1 still open |
| B2 | Revise a day 9 days back (outside the look-back) | Ignored: that day is never re-fetched unless it is a gap | Holds | By design |
| C1 | Serve future-dated rows (day+5) inside today's response | Dropped (`_fetch_day` keeps only `o.date == day`). The index date stays at the due day | Holds | Safe |
| C2 | Serve P0's row twice (or 10×) for one day | **Summed**: one duplicate doubles P0's raw value. 2 copies already lift P0 from #6 to #1 on alpha, so the score goes 0.143 → **0.5** (`day_change` +0.357) | Holds (the summed value is what was stored) | **Open, needs owner decision** |
| D | Partial day: alpha serves only P0's row | Not a gap: no `missing` rows for the others, who count as 0 on alpha that day. P0 rises 0.143 → **0.321** (#6 → #3). Heals only if the other rows arrive inside the 7-day look-back | Holds (as-of returns the partial index that was published) | **Open, needs owner decision** |
| E0 | Kill during fetch (`crash_after=3`), then re-run | Resumes byte-identical to an uninterrupted run (vintages, derived, scores) | Holds | Safe (already tested by W5) |
| E1 | Kill after a vintage file is written, before its manifest entry | **Before:** the re-run diffs to nothing (the rows are already folded), so the orphan is never recorded. `verify_vintages` then fails **for good**. **After:** `storage.repair_manifest` records it on the next run (`recovered: true`, `raw: []`), and the run report lists it as `repaired_manifest` | Holds | **Fixed** |
| E2 | Kill after a vintage is written, before `rebuild_derived` | **Before:** the re-run diffs to nothing, so `rebuild_derived` never runs, and `latest.json` and `history.csv.gz` are built from **stale** derived partitions. P0 is published at 0.143 while `as_of` for the same day says 0.5: what was published and the as-of rebuild **disagree**. Every later run where that source has no new rows keeps this stale state. **After:** `rebuild_derived` writes a stamp (vintage names + sha256 + policy) as its last step. `_recompute` rebuilds any source whose stamp does not match. The published index then matches the uninterrupted reference exactly | Broken before, holds after | **Fixed** |
| E3 | Kill after `rebuild_derived`, before `_recompute` | `latest.json` is one day stale until the next run, which always recomputes | Holds | Safe |
| F1 | Upstream replays an old vintage (re-serves the pre-revision value) | Recorded as a second `revised` row back to the old value. The flip-flop is visible in `revision_log` with both `first_seen` dates | Holds (each day's published index reproduces) | By design under `policy="latest"` (Q1) |
| F2 | Backdated run: `update --date 2026-10-20` when vintages up to 2026-10-30 exist | **Before:** writes a vintage dated 2026-10-20 (a `.2` file when one exists). That silently **rewrites `as_of(2026-10-20)`** and every later as-of. **After:** `run` raises `UpdateError("refusing backdated run …")` and writes nothing. Same-day re-runs stay allowed (idempotent) | Broken before, holds after | **Fixed** |
| F3 | Copy an old vintage file into the store by hand | `verify_vintages` flags it "not recorded in manifest". Note: the next `update` run's E1 repair would then **adopt** it with `recovered: true`. Anyone with write access to `data/v2/` can do far worse, so this is outside the source-attacker threat model. The `recovered` flag keeps it visible in review | Holds | Detected and flagged |

## Why the holes existed

* **E1 and E2** have the same root cause. The updater diffs fetched values against the *folded
  vintages*. Once a vintage file is on disk its rows are folded, so a resumed run computes an empty
  diff, skips `write_vintage` (which would have refreshed the manifest), and skips `rebuild_derived`.
  The W5 resume guarantee covered a kill *during fetch*, not a kill between the three commit steps
  (vintage file → manifest → derived partitions). Fix: both later steps are now checked on every
  run against what is on disk, instead of being inferred from "did this run write a vintage".
* **F2.** The as-of fold selects vintages by retrieval date, which comes from the file name, and
  `run` trusted any `--date`. An operator mistake (or a cron with a broken clock) could add
  "history" behind already-published days. Fix: refuse a `today` earlier than the newest vintage of
  any source.
* **C2 and D** are not storage bugs. The updater copies v1 semantics exactly: METHOD.md step 1 sums
  duplicate rows into cell totals, and step 4 counts an absent person as 0. Both are scoring
  semantics, so the fixes are proposals for the owner.

## Fixes made (update/storage layer only)

* `popindex/storage.py`: `rebuild_derived` writes `obs/<source>/_stamp.json`. New functions:
  `derived_fresh`, `ensure_derived_fresh` (also drops orphan month partitions), `repair_manifest`,
  `latest_retrieved`.
* `popindex/update.py`: `run` refuses backdated dates and calls `repair_manifest` for each source
  (reported as `repaired_manifest`). `_recompute` calls `ensure_derived_fresh` before reading derived
  partitions.
* Scores on a healthy store are byte-identical to before. The full suite passes, and these tests
  check it: `tests/test_update.py`, `tests/test_update_backfill.py`, and the E0 tree-bytes test.

## Residual risk

* A1 and B1 are working as designed, but they let a source rewrite the *history* (and so period
  scores and `month_change`) for up to 7 days back (revisions) or 30 days back (gap backfills).
  Rank scoring caps the effect at one platform's weight share per day. A7 in
  research/v2/W9-W10-redteam.md combined with the A3 month-end result shows the dangerous case:
  withholding day D−30 and backfilling it after the D publication. Whether revisions should be taken
  at all is owner question Q1 (`policy="first"` is already a one-parameter switch).
* The run report shows `largest_revision`, but nothing alerts on it. A threshold would be a cutoff,
  so I left it out on purpose.
* Same-day re-runs that refetch after the cache was deleted can append a `.2` vintage, and the
  as-of rebuild for that day then shows the later of the two same-day states.
