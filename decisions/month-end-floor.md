# Month-end pump: the top-20 floor after policy P

**Delegated decision (owner standing rule 2026-11-09)** — task `fix-month-end-floor`, 2026-11-15.
Logbook: `logbook/fix-month-end-floor.md`. Red-team entry: `redteam/REPORT.md` R2-3.

## Question

After policy P went live on GDELT, two slow tests in `tests/redteam/test_r2_month_end_pump.py`
failed their "no top-20 entry by month_change" floor: `test_pump_d_and_withhold_baseline_all_platforms`
(rank 15) and `test_all_platform_last_three_days_period_bound` (rank 8, also under the A3 bar of 10).
What should these tests assert so that they protect at least as much as before, without changing
option B (decisions/redteam-fixes.md item 3) or the method?

## Root cause (measured; numbers in the logbook)

- **Target swap, not a stronger attack.** The target is `month_rank()[130]`, index 130 of the September
  *period-score* ranking. Before P (commit `2fd095c`) that was Q2388576 (month_change #181); after P it
  is Q43252 (month_change #42). The two were near-ties (Q43252 was September #133 before P); P lowered
  Q2388576's GDELT September total (203 → 184) and they swapped. Q43252's own data barely changed
  (it was month_change #43 before P too).
- **The gain did not grow:** pump-D + withhold-B gains +0.034 (pre-P target) vs +0.031 (now); the
  three-day pump +0.0608 vs +0.0602.
- **The month_change spread did not compress:** std 0.0455 → 0.0465; people within 1/30 below #20:
  44 → 38; within 2/30: 123 → 111; within 3/30: 167 → 161 (of 210).
- **No P bug:** zero-valued rows score differently from missing rows (max month_change difference
  0.037), but that is the documented "report 0 rather than drop" rule (METHOD.md) and is the same
  before P (0.037).
- **What it shows:** the top-20 floor was never a consequence of option B. Option B's bound is a gain
  of at most 1/30 per pumped or withheld day. A person whose month_change is within that much of #20
  can enter the top 20. Over the same data, a three-day pump takes the person at month_change index
  80 to #8 and index 150 to #20. This is the approved design working as approved; P only moved which
  person the test happened to pick.

## Options

1. **Re-pick the target by month_change index 130** and keep the floor as it was. Trade-off: it passes
   (Q2263 → #56 / #59), but only because that person gains little. Other mid-table indices fail the
   three-day floor (index 80 → #8), so this would be a lucky pick, not a guarantee.
2. **Tighten the defence** (for example a median or trimmed mean of the days, or cap each day's
   contribution below 1/30). Trade-off: every version changes option B's formula
   (period_score(D−29…D) − period_score(D−59…D−30)), which the owner approved. It would also break
   "the month is the average of its days" (SPEC simple / arbitrage-free). Not open to a delegated decision.
3. **Exact pins `== 15` / `== 8`.** These were rejected in b-g3-gdelt attempt 1 as weakening, and the
   precedent (decisions/w4-redteam-repins.md) forbids them.
4. **(Chosen) Assert the design bound, then a measured pin, then the floor where the bound guarantees
   it, on a target picked by a stated rule.** For the index-130 person, every gain bound stays
   unchanged, and the test adds:
   (a) a design bound in places: rank ≥ the number of people still above the target's baseline +
   bound after the attack;
   (b) a measured regression pin used as a lower bound on rank (≥ 15, ≥ 8);
   (c) the A3 floor where it holds (pump-D + withhold-B).
   The "no top-20 entry" floor, with the full A3 floor, is asserted on rule-picked targets. The rule is
   `_reach_target(bound)`: the best-placed person whose baseline month_change is more than `bound`
   below #20's, using 2/30 and 3/30. For pump-D + withhold-B it is also asserted on the median person
   by month_change. Trade-off: the floor no longer claims "nobody from #42 can reach the top 20".
   That claim is false under option B, and the tests now say so instead of failing.

## Choice

Option 4. No gain bound was loosened, no exact pin, xfail or skip was added, and option B is unchanged.
The floor is now checked on the hardest person the design bound protects, picked by rule from
whatever the data are, so it cannot pass or fail because of an accidental swap at index 130 again.
Measured: median person #45 and 2/30-reach person #58 (pump-D + withhold-B); 3/30-reach person
(month_change #181) #87 (three-day pump). Index-130 person: #15 (≥ 8 places bound) and #8 (≥ 3).

**In one plain sentence:** a paid month-end pump can lift anyone by at most 1/30 per day, so the tests
check that bound and check that nobody farther than that from the top 20 can reach it, instead of
pretending a person who already starts at #42 cannot.
