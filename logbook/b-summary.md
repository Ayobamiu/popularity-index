# Logbook: b-summary — research/v2/SUMMARY.md + final-gaps refresh

Date: 2026-11-14. Role: builder (docs / audit). Worktree `b-summary-1`.

## What was done

1. Wrote [`research/v2/SUMMARY.md`](../research/v2/SUMMARY.md) — one plain section per
   W1–W11 with decision links (owner vs delegated), modules/commands built, measured
   values+dates from `research/v2/results/` and `reports/`, and open items including
   every owner-pending release item then listed (B2 keys, B4 emails, B5, daily
   scheduler, merge v2; mastodon/ccnews admission sign-off was listed then —
   recorded 2026-11-14 in `d-admission-signoff`).
2. Listed every failing pre-registered check (incl. YouGov US 0.598 owner-accepted) in
   SUMMARY and cross-checked against `METHOD.md` Known limits.
3. Updated [`research/v2/final-gaps.md`](../research/v2/final-gaps.md): G-1…G-10 status
   table (FIXED / SETTLED / OPEN / PARTIAL) with merge commits.
4. Ran full acceptance once (deselect frozen YouGov clause) and offline `validate`;
   results below.

## Assumptions

* G-7 (`contract-v2` tag) is **OPEN** on this branch (`git tag` = `contract-v1`, `v1` only)
  even though `types_v2.py` + `tests/acceptance_v2/` exist.
* G-9 is **PARTIAL**: R2-10 closed and built-universe attacks measured; residual holes stay open.
* Figures for W7/W8 are the G-8 re-run dated **2026-11-14**; event recall M2 stays the
  recorded 0.92 (not re-measured).

## Acceptance run

Command:

```sh
uv run pytest tests -q \
  --deselect tests/acceptance/test_real_world.py::test_agrees_with_surveys_and_catches_known_events \
  -p no:cacheprovider
```

Result (pasted):

```
3 failed, 659 passed, 1 deselected in 313.97s (0:05:13)
```

Failures (all in `tests/redteam/test_r2_split_under_floor.py`, measured BOUND vs live
kendall_tau after a noisy Wikipedia split — pre-existing on this branch; this task
changed no `.py`):

* `test_split_gain_does_not_exceed_measured_bound[wikipedia-3-0.5]`
  — tau 0.823 < bound 0.985−0.005
* `test_split_gain_does_not_exceed_measured_bound[wikipedia-10-0.1]`
  — tau 0.823 < bound 0.985−0.005
* `test_split_gain_does_not_exceed_measured_bound[wikipedia-10-0.15]`
  — tau 0.823 < bound 0.934−0.005

Likely cause for a later task: BOUND was pinned before W1 pool Step 2 went live
(`f06dbf9`); re-pin under the live method the same way as `decisions/w4-redteam-repins.md`
(do not loosen to hide a worse attack).

Deselected (owner-accepted shortfall, frozen test unchanged):

* `tests/acceptance/test_real_world.py::test_agrees_with_surveys_and_catches_known_events`
  (YouGov US Spearman 0.598 < 0.6)

## Offline validate

```sh
uv run python -m popindex validate
```

```json
{
  "n_people": 169,
  "yougov_spearman": 0.598149302572145,
  "n_events": 41,
  "event_recall": 0.8780487804878049
}
```

## Verification guards

* `git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py` → exit 0
* No `*.py` / `pyproject.toml` / `uv.lock` change vs merge-base with
  `cortex/popularity-index-v2/main` → fast suite skipped by Cortex rule
* `SUMMARY.md` contains W1…W11

## G-1…G-10 (as recorded in final-gaps)

| Gap | Status |
|---|---|
| G-1 | FIXED `f06dbf9` |
| G-2 | SETTLED `222e874` |
| G-3 | OPEN (escalation settled `0ceb3b8`) |
| G-4 | FIXED `db33cb3` (sign-off later recorded: `h-v2-signoff` / `d-admission-signoff`) |
| G-5 | FIXED `91b3005` |
| G-6 | FIXED `ba236db` |
| G-7 | FIXED later (`contract-v2` on `2811798`, owner 1a via `h-v2-signoff`) |
| G-8 | FIXED `8adc51b` |
| G-9 | PARTIAL (`1d84343` + `62724b6`; residuals open) |
| G-10 | SETTLED `222e874` |

## Later tasks must know

1. SUMMARY is the one-page W1–W11 status; keep measured figures in sync with
   `research/v2/results/` / `reports/` when re-running checks.
2. Re-pin or re-decide `test_r2_split_under_floor` BOUND under live W1 pool (3 fails above).
3. Still open for builders: G-3 context matching, G-9 pool/handle/geo residuals.
   (G-7 tag closed by owner 1a / `h-v2-signoff`.)
4. Still open for owner: B2 keys, send B4 emails, B5, install scheduler, merge v2.
   (Mastodon/ccnews admission sign-off recorded in `d-admission-signoff`.)
