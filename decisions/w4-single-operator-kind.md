# Decision: what a kind with a single operator may contribute (W4 scoring)

**Date:** 2026-11-08
**Task:** `b-w4-weights` (attempt 2)
**Status:** Delegated decision (owner standing rule 2026-11-09). Built in popindex/w4weights.py; live since W4 was switched on (`popindex.index.WEIGHTING = "w4"`, owner answer "1 a" in decisions/w4-yougov.md). (Status line corrected 2026-11-09 by rv-final-gaps-v7; it previously said "not live while W4 is switched off", which was true only before b-w4-weights finished.)
**Builds on:** [decisions/w4-weights.md](w4-weights.md) (Q3 B equal share per populated kind, Q4 a split per operator)

## Problem (measured)

Today's committed data (September 2026) has three populated pinned kinds, and two of them have
a single operator: consumption = Wikipedia (wikimedia) alone, news_mentions = GDELT alone (CC-News
has no committed rows), social_post_mentions = Bluesky + Hacker News. Pure Q3 B gives Wikipedia 1/3,
GDELT 1/3, Bluesky 1/6, Hacker News 1/6 (v1 averaged 0.30 / 0.26 / 0.32 / 0.12 that month).

With one platform holding 1/3 of the score, a 1e6x pump of a mid-table person on that one platform
(tests/redteam/test_real_platform_pump.py, attack 7) breaks the top-20 bound. All 12 target/source
cases plus the namesake case, with pure Q3 B (rank after attack, 0-based; trend gain):

| September rank of target | bluesky | gdelt | hackernews | wikipedia | GDELT namesake |
|---|---|---|---|---|---|
| 80 (Q6109517) | 68, +0.04 | **10**, +0.27 | 56, +0.08 | 68, +0.04 | **10**, +0.27 |
| 105 (Q10993) | 85, +0.07 | 61, +0.15 | 76, +0.09 | 44, +0.20 | 61, +0.15 |
| 130 (Q317343) | 87, +0.13 | 65, +0.19 | 98, +0.09 | 74, +0.16 | 65, +0.19 |

Cause: the rank-80 person is strong on Wikipedia/social but weak on GDELT, so saturating their GDELT
percentile adds about 1/3 x (1 - their GDELT percentile) to every day. A lone operator holding a whole
kind share is a single point of attack worth 1/K of the index (K = populated kinds).

## Options

1. **Pure Q3 B** (no limit). Simplest; fails attack 7 (rank 10). Not arbitrage-free on today's data.
2. **Cap every operator at a fixed fraction of the total, redistribute the excess.** Bounds the pump,
   but adds a tuning number plus a redistribution loop; the cap must move as kinds are added.
3. **A kind with a single operator gets half a share until a second operator is admitted.** One
   number (0.5). On today's data every platform gets 1/4. A kind can never exceed its approved equal
   share; adding sources under the same operator, or exact copies under a new operator, changes nothing.
   Trade-off: admitting a genuine second operator (human-reviewed, per the owner's admission rule)
   lifts that kind from half to a full share, so admission review carries that responsibility.
4. **Keep v1 GLS/agreement inside single-operator kinds.** Reintroduces the data-driven lever that
   Q6 dropped (R2-1, R2-2). Rejected by the owner's Q4/Q6 answers.

## Choice

**Option 3**, `_LONE_OPERATOR_SHARE = 0.5` in `popindex/w4weights.py`. Measured with it (same table,
targets re-picked from the W4 baseline as the test does): worst case rank 34 (bluesky, rank-80
target), worst trend gain +0.22 (bound 0.4); all 15 cases pass.

**The idea in one sentence:** one company alone cannot speak for a whole kind of attention, so a kind
counts fully only once two independent operators report it.

## Status (2026-11-09)

Kept and live. The run's guidance for b-w4-weights (attempt 2, 2026-11-09) confirms it as a
Delegated decision (owner standing rule 2026-11-09): it serves the arbitrage-free criterion and
never lets a kind exceed its approved equal share, so it refines rather than changes the owner's
Q3 B. W4 weights went live in the same task (`popindex.index.WEIGHTING = "w4"`); see
logbook/b-w4-weights.md.
