# Logbook: b-g8-rerun (G-8: rerun surveys, stability, LOPO and bias audit under the live method)

Date: 2026-11-14. Role: builder. Attempt 2 (this worktree).

## Scope

Re-run W7 survey checks (YouGov UK, Pantheon HPI), stability, leave-one-platform-out,
event-recall reporting, and the W8 bias audit under the **live method** (W4 weights + W3
Wikipedia redirect views + W1 reference-pool Step 2). Commands from `docs/v2-tools.md`.
Pre-registered metrics and thresholds unchanged (`research/v2/W7-preregistration.md`).
No tuning. Each FAIL recorded as a finding in `METHOD.md` (`decisions/v2-done.md`).

## Assumption

* Expanded M2 event recall stays at the **recorded** measurement (0.92); `check_events` re-renders
  only (`decisions/w7-events.md` forbids re-measuring). Frozen v1 `validate.event_recall` on
  `events.csv` is reported for the live method as context.
* Stability S2 still uses the 41-row v1 `events.csv` as coded in `check_stability.py` (not
  `events_v2.csv`); switching would not flip the FAIL verdict.

## Commands run (all exit 0)

```sh
uv run python -m popindex.check_lopo
uv run python -m popindex.check_surveys
uv run python -m popindex.check_stability
uv run python -m popindex.check_events
uv run python -m popindex audit-bias --out-dir reports
```

## Before / after (committed → G-8 2026-11-14)

| Check | Before (committed) | After (live method) | Bar | Verdict |
|---|---|---|---|---|
| LOPO mean ρ | 0.610 | 0.610 | ≥ 0.60 | mean clears; overall **FAIL** (HN floor) |
| LOPO hackernews mean | 0.435 | 0.435 | ≥ 0.50 | **FAIL** |
| YouGov UK ρ (n=149) | 0.590 | **0.588** | ≥ 0.60 | **FAIL** |
| Pantheon HPI ρ (n=208) | 0.365 | **0.367** | ≥ 0.50 | **FAIL** |
| Stability S1 median \|Δrank\| | 9.0 | **10.0** | ≤ 5 | **FAIL** |
| Stability S2 jump rate | 0.2050 (28753/140280) | **0.2358** (33082/140280) | ≤ 0.02 | **FAIL** |
| Events M2 recall (events_v2) | 0.9200 recorded | 0.9200 recorded (not re-run) | ≥ 0.80 | **PASS** (recorded) |
| validate event_recall (events.csv, 41) | 0.878 (G-1) | **0.878** (36/41) | v1 contract | live method |
| Bias top-100 TV(region) | 0.663 | 0.663 | informational | n/a |
| Bias US / Anglo (top-100) | 36% / 67% | 36% / 67% | informational | n/a |
| Bias mean pairwise Pearson | 0.991 | **0.990** | informational | n/a |

## What changed

* Regenerated `research/v2/results/{lopo,surveys,stability,events}.{md,json}` and
  `reports/bias-audit.{md,json}` with live-method values and date **2026-11-14**.
* Updated `surveys_notes.md` / `stability_notes.md` for the G-8 re-measure.
* Disclosed every FAIL in `METHOD.md` Known limits.
* Synced `docs/v2-tools.md` and `research/v2/final-gaps.md` (G-8 FIXED).

## What did not change

* No scoring / pipeline / threshold / red-team pin edits.
* Frozen v1 contract (`tests/acceptance/`, `popindex/types.py`) untouched.
* Events M2 not re-computed.
* No method tuning to pass any bar.

## For later tasks

* W7 FAILs (LOPO HN floor, YouGov UK, Pantheon, stability S1/S2) stand as disclosed findings;
  release policy is already "go" under `decisions/v2-done.md`.
* Stability still keys S2 off the 41-row v1 events file; wiring `events_v2.csv` would not clear
  the 0.02 bar under current daily-rank noise.
* Bias audit remains informational (no CI gate).
