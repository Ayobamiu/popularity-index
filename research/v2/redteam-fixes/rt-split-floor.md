# Noisy split under the co-movement floor: fix (needs owner decision)

**Status: proposal only. Nothing is built, and `popindex/index.py` is unchanged.** The owner picks
an option. The answer is recorded verbatim in `decisions/split-floor.md` before anyone implements it.

**In one plain sentence:** a platform can report itself as 5 or 10 "editions", each with a bit of
fresh random noise, and today each edition counts as an independent platform. Wikipedia's say in
the index then rises from 30% to 72% (5 editions) or 92% (10). Should one operator always get one
vote, and should the index also compare sources over a month instead of a day?

## Problem (measured, redteam/round2/rt-split-floor.md)

* Committed real data, Sept 2026. Wikipedia split into k pieces with fresh noise σ = 0.25. The
  pieces' move R² is 0.067, under the 0.1 floor, so `sim_move` = 0. Fresh noise also hides them
  from `sim_day`.
* Results (Wikipedia's weight share, then a Wikipedia-strong person's rank):

  | k | Wikipedia share | person #151 → |
  |---|---|---|
  | 1 (baseline) | 0.295 | #151 |
  | 5 | 0.722 | #82 |
  | 10 | 0.917 | #55 |

* Bluesky and GDELT behave the same way (0.89 at k = 10). SPEC criterion 3 is broken.
* Smoothing the floor (W9-W10 option D1) does **not** fix it. With `sim_move = R²` the shares are
  still 0.656 and 0.888, because the attacker adds more noise and R² drops to about 0.005.

## Options

| | Option | Cutoff? | Measured effect | Cost / risk |
|---|---|---|---|---|
| A | **One vote per operator.** Each source in `popindex/sources/` declares its operator. Sources with the same operator are merged into one Step 3 entry that shares one vote, as exact copies are today. | none | Closes the split completely, by construction. *Untested end to end*: the committed registry has one source per operator. | One field per source, checked at code review (admission). The daily run stays automatic. It does not stop an operator who hides behind front companies, which is the Sybil problem ([rt-sybil.md](rt-sybil.md) option A). |
| B | **`sim_level`.** Add a third similarity: `max(0, Pearson)` of two sources' 30-day mean residuals (percentile minus the plain mean of all sources). Then `sim = max(sim_day, sim_move, sim_level)`. | none (reuses the 30-day window) | Honest data: unchanged (τ = 1.000, every honest pair 0.000). Wikipedia k = 5: 0.722 → 0.373. k = 10: 0.917 → 0.455. Bluesky k = 10: 0.893 → 0.437. | Only halves the attack. **Random-walk noise defeats it** (k = 10: 0.533–0.775). Adds one method step. |
| C | **Smooth the floor (D1)** | none | 0.722 → 0.656. 0.917 → 0.888. | Not a fix for this attack on its own. |
| D | Cap the share of any single operator's sources | **yes** | Bounded by the cap. | A tuning constant. Not recommended. |

## Recommendation

**A, with B as defense in depth.**

1. Any data-only statistic can be drowned in noise the attacker chooses. Douceur shows that, without
   an external tie to a real-world entity, duplicates cannot be ruled out
   ([Douceur 2002](https://www.microsoft.com/en-us/research/publication/the-sybil-attack/)). A is
   that external tie, applied once at admission. Sources are already code-reviewed modules, so the
   daily index needs no human input.
2. B catches the cheap version of the attack (fresh noise) even when the operator field is wrong
   or missing. It costs nothing on honest data and needs no constant. It uses the same principle as
   the [standard error of a mean](https://en.wikipedia.org/wiki/Standard_error): independent noise
   shrinks with averaging, a persistent shared deviation does not.
3. After either change, tighten the bounds in `tests/redteam/test_r2_split_under_floor.py` to the
   new measured values (never loosen them). Re-run the W7 validation checks before adopting B.

## Question for the owner

> Should every source declare its operator, so that one operator's sources always share one vote
> (A)? And should the index also add the 30-day `sim_level` similarity (B)? Options: A only / B only /
> A + B (recommended) / neither (accept the risk and keep the measured bound in the test).
