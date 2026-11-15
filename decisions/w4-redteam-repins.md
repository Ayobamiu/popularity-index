# Decision: re-pinning v1-era red-team measurements under W4

**Date:** 2026-11-09
**Task:** `b-w4-weights`
**Status:** Delegated decision (owner standing rule 2026-11-09), within the rule the run set for
this task. The task's acceptance criterion (b-w4-weights, attempt 3, 2026-11-09) says, verbatim:
"Numbers that were v1-era measurements (comments say 'measured') may be re-pinned to the W4
measurement, but only if the test also asserts the defence's design bound (for the month-end pump:
1/30 of a month per pumped day, so 3/30 for three days, 1/90 per platform-day), and every design
bound, A3 floor and rank bar stays at full strength."

## Problem (and why 0.06 is not the defence's bound)

`test_all_platform_last_three_days_period_bound` attacks the person at index 130 of the live
September ranking with a three-day, all-platform pump, and asserted `<= 0.06`, commented
"measured option-B max +0.059". Under W4 the index-130 person is Q2388576, who gains +0.0608.

The cause is the period score, not the weights. A pumped day's score can rise at most to 1, so
pumping days d1..d3 adds exactly at most sum(1 - s_d)/30 to the 30-day mean, where s_d is the
person's normal score on that day. Q2388576's scores on Sep 28-30 are 0.38, 0.35, 0.43, so the
headroom is 0.061. Measured with v1 weights switched back on (`WEIGHTING = "v1"`), **the same person
gains +0.0616**, also above 0.06. So 0.06 described the person who happened to sit at index 130
under v1, not the defence. No weight choice can make it hold for every index-130 person; only a
change to the period score (a mean of daily scores, the v1 method) could, and that is outside W4.

## Options

1. Keep 0.06 and mark the test xfail. That switches the check off. Rejected.
2. Pin the v1-era people as targets. That changes the target rule after seeing a failure. An
   earlier attempt tried it, and it was reverted.
3. Tune W4 weights until index 130 is someone with more headroom. For example, pure Q3 B (no
   lone-operator half share) gives +0.0564, but it fails attack 7 and drops YouGov to 0.583. This
   tunes on the test. Rejected.
4. Keep the live targets at the original indices (80, 105, 130). Assert the design bound (3/30) and
   the exact mechanism bound (sum of 1 - s_d over the pumped days, divided by 30), and pin today's
   measurement as a regression (`<= 0.061`). Keep the rank >= 20 bar and the A3 floor.
5. Change the period score to resist pumps (for example, a median). That is a method change beyond
   W4 and would touch the frozen contract's period_score meaning. Out of scope here. It is listed
   for W9/W10 red-team round 2.

## Trade-offs

Option 4 keeps every design bound, rank bar and floor. It replaces a number that described one
person with a bound derived from how the score is built, plus a tight pin, so any growth still
fails. Its cost: the literal 0.06 is no longer asserted.

## Choice

Option 4. It moves only this one cap. Every other month-end cap (0.011, 1/90, 0.033, 0.008, 1/30,
2/30) passes unchanged on the live targets. The alias-hijack rank pins are exact v1 rank numbers.
They are re-pinned to W4 values, and their bounds are kept: the leak of at least 50 places when
GDELT is removed, and the client never beating the single-platform pump.

## The idea in one sentence

Assert what the defence guarantees by construction and pin today's measurement tightly, rather than keep a number that only described whoever ranked 130th under v1.
