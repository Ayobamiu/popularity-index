# Decision: Round-2 red-team scoring fixes

**Date:** 2026-11-07  
**Task:** `h-rt-fixes`  
**Workstream:** W9 / W10 (red-team round 2)  
**Research:** [research/v2/redteam-fixes/rt-sybil.md](../research/v2/redteam-fixes/rt-sybil.md), [rt-split-floor.md](../research/v2/redteam-fixes/rt-split-floor.md), [rt-month-end.md](../research/v2/redteam-fixes/rt-month-end.md), [rt-late-data.md](../research/v2/redteam-fixes/rt-late-data.md)

## Question asked

Four measured round-2 scoring holes, put to the owner together:

1. **Sybil swarm** ([rt-sybil.md](../research/v2/redteam-fixes/rt-sybil.md)): fake sources that copy a blend of platforms plus noise can each get a full vote and crown someone #1. Options included a provenance/operator gate (A), a persistence factor (B), co-movement with consensus (C), B+C, or a weight cap (D). Recommendation was A now and B+C prototyped next.
2. **Noisy split under the co-movement floor** ([rt-split-floor.md](../research/v2/redteam-fixes/rt-split-floor.md)): one operator can report many noisy "editions" and capture most of the index weight. Options were one vote per operator (A), add 30-day `sim_level` (B), smooth the floor (C), or a share cap (D). Recommendation was A, with B as defense in depth.
3. **Month-end pump** ([rt-month-end.md](../research/v2/redteam-fixes/rt-month-end.md)): `month_change = score(D) − score(D−30)` lets a one-day pump (or withhold on D−30) fake a big rise. Options: keep the two-point trend (A), compare 30-day window means (B), 7-day window means (C), or a robust two-point trend (D). Recommendation was **B**.
4. **Late data** ([rt-late-data.md](../research/v2/redteam-fixes/rt-late-data.md)):
   - **Q-LD1** (duplicated rows): keep summing (a), keep one row per person per day and log `n_duplicates` (b), or sum and only record duplicates (c). Recommendation **(b)**.
   - **Q-LD2** (partial days): status quo (a), explicit `missing` rows plus 30-day retry with no score change (b), or a coverage cutoff in scoring (c). Recommendation **(b)**.

## Owner answer (verbatim)

> yes, decide 1 and 2 as part of W4. it is one of the most important peice of this project. Okay, on monthly-trick, I approve option B. on late data, i approve b

## Context recorded with the answer (not owner words)

- Items **1 (Sybil swarm)** and **2 (noisy split)** are **not** approved as standalone operator-voting / Sybil / split-floor fixes from this answer. Build **no** operator-voting fix from the options in `rt-sybil.md` / `rt-split-floor.md`. They must be asked as part of the W4 weights decision (`h-w4-v2`), together with the option of splitting each count type's weight among the sources of that type.
- Item **3 (month-end):** option **B** approved: `month_change = period_score(D−29…D) − period_score(D−59…D−30)`.
- Item **4 (late data):** option **(b)** approved for **both** Q-LD1 (keep one row per person per day, log repeats as `n_duplicates`) and Q-LD2 (explicit missing rows plus a 30-day retry, no score change).
- Spelling "peice" in the owner quote is kept as written.
- Later W4 recording (`decisions/w4-weights.md`) may settle how Sybil / noisy-split are handled under the type-weight scheme; that settlement is **not** part of this verbatim answer and must not be read back into this file as if the owner chose A/B/C here.

## Sybil (item 1)

### Allows

- Defer Sybil swarm scoring fixes to the **W4 weights** decision (`h-w4-v2` / `decisions/w4-weights.md`).
- Treat Sybil as one of the most important pieces of the project when framing that W4 ask (including splitting each count type's weight among the sources of that type).

### Does not allow

- Building any of the standalone Sybil options from `rt-sybil.md` (A provenance gate, B persistence factor, C consensus co-movement, B+C, or D weight cap) from **this** answer alone.
- Building a separate operator-voting / admission-as-Sybil-fix as a red-team patch outside W4.
- Treating the measured Sybil swarm as closed or the red-team bound as tightened until W4 (or a later owner decision) allows a concrete fix.

## Split-floor (item 2)

### Allows

- Defer noisy-split / co-movement-floor scoring fixes to the **W4 weights** decision (`h-w4-v2` / `decisions/w4-weights.md`), asked together with per-type weight splitting among sources of that type.

### Does not allow

- Building any of the standalone split-floor options from `rt-split-floor.md` (A one vote per operator, B `sim_level`, C smooth the floor, or D operator share cap) from **this** answer alone.
- Building a separate operator-voting merge as a red-team patch outside W4.
- Claiming the measured under-floor split is fixed until W4 (or a later owner decision) allows a concrete fix.

## Month-end (item 3)

### Allows

- Change `month_change` to option **B**:  
  `month_change = period_score(D−29…D) − period_score(D−59…D−30)`.
- Update METHOD.md "CLI trends", `popindex/__main__.py::rank_rows` (or equivalent CLI path), and red-team expectations to match that definition.
- Keep `day_change` as a single-day move (unchanged by this decision).

### Does not allow

- Keeping the two-point trend `score(D) − score(D−30)` as the manipulation-resistant `month_change` (option A).
- Using 7-day window means (option C) or a robust/median two-point trend (option D) instead of B.
- Changing `period_score` itself or inventing a different trend formula than the two 30-day window means above.

## Late data — Q-LD1 (duplicated rows)

### Allows

- Updater keeps **one row per (person, day)** and logs repeats in the run report as `n_duplicates` (option **b**).
- Take the last value for a duplicated person-day instead of summing duplicates in `_fetch_day` (or equivalent updater path).

### Does not allow

- Keeping status-quo double-counting of duplicate rows as the approved policy (option a).
- Only recording `n_duplicates` while still summing (option c).
- Changing the frozen v1 contract or relying on summing partial plugin rows in the updater; plugins that need partials must sum themselves before return (as noted in the research).

## Late data — Q-LD2 (partial days)

### Allows

- Updater-only fix (option **b**): a person reported on day `d−1` but absent on day `d` gets an explicit `missing` row, and is retried for **30 days** like a gap day.
- Storage / visibility and retry only — **scores stay unchanged** (fold still gives "no value").

### Does not allow

- Leaving partial days invisible with no missing-row / retry policy as the approved end state (option a).
- Scoring-side coverage cutoffs that drop or zero a source-day when coverage is low relative to a median (option c).
- Any Q-LD2 change that alters scores on a healthy or partial store; this approval is explicitly no score change.
- Settling related open items such as W5 `policy="latest"` vs `"first"` (`research/v2/W5-late-data-options.md`); those need their own owner decision.
