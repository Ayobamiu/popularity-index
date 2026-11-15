# Logbook: rt-split-floor, Red team R2: noisy split tuned under the 0.1 co-movement floor (2026-11-07)

## What was tried
- Read METHOD.md Step 3, `popindex/index.py` (`_comovement`, `_source_weights`, `_votes`),
  `tests/redteam/_real.py`, REPORT.md attack 8, and W9-W10 threat A2. This is attempt 2, redone on
  top of the merged rt-sybil work.
- Built `tests/redteam/_splitfloor.py`. It has:
  - `split_noisy`: k pieces, lognormal noise, persistent share α, optional random walk
  - pooled move R² between sources
  - the index's exact per-source daily weight shares (read-only instrumentation of index internals)
- Ran a grid of 320 runs (`scripts/redteam_split_floor_search.py`): 4 platforms × k {2,3,5,10} ×
  10 σ values × α {0, .5}. Each run has a k = 1 same-noise control.
- Measured the D1 floor smoothing (`_COMOVE_FLOOR = 0`) and a cutoff-free `sim_level` prototype
  (`scripts/redteam_split_floor_defense.py`), plus a random-walk counter-attack, all by in-process
  monkeypatching.
- Wrote `tests/redteam/test_r2_split_under_floor.py`, 12 cases, ~35 s.
- Mutation check: `_COMOVE_FLOOR` raised to 0.3 makes the test fail.

## What was learned
- The attack succeeds. Wikipedia k = 5, σ = .25 (piece move R² 0.06–0.07, just under the floor)
  takes the weight share from 0.295 to 0.722. At k = 10 it reaches 0.917, and the
  Wikipedia-strong person Q152316 goes #151 → #55.
- Bluesky and GDELT can be split the same way (≈0.89 at k = 10). Hacker News cannot: most of its
  values are 0, and the noise keeps its ties.
- The floor is the cliff. Most of the gain comes in the step from R² ≈ 0.12 to ≈ 0.07.
- Smoothing the floor (D1) does not fix it. More noise drives R² to about 0.005, giving 0.656 and
  0.888.
- `sim_level` (30-day mean residual similarity) is free on honest data and halves the attack. It is
  beaten by random-walk noise.
- The full fix is structural: one vote per operator. Written as "(needs owner decision)".

## Dead ends
- Expected sim_day to protect: fresh per-piece noise also hides the pieces from it.
- D1 alone, as above.

## Later tasks must know
- The owner decision belongs in `decisions/split-floor.md`. After a fix, tighten the bounds in
  `test_r2_split_under_floor.py` and never loosen them.
- The `sim_level` and Sybil persistence factor (rt-sybil option B) target overlapping signatures and
  should be prototyped together.
