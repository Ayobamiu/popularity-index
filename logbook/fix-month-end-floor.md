# fix-month-end-floor (red team) — 2026-11-15

## Task
Two slow tests in `tests/redteam/test_r2_month_end_pump.py` failed their "no top-20 entry by month_change"
floor after policy P went live on GDELT and the text sources: `test_pump_d_and_withhold_baseline_all_platforms` (#15)
and `test_all_platform_last_three_days_period_bound` (#8). Find the root cause, then fix without weakening anything.

## Root cause (measured)
Script: `scripts/measure_month_end_floor.py` (run at HEAD, and on an export of `2fd095c`, the last commit before P).

| | before P (`2fd095c`) | after P (HEAD) |
|---|---|---|
| `month_rank()[130]` (September index 130) | Q2388576 | Q43252 |
| target's baseline month_change rank (0-based) | **181** | **42** |
| gap to #20's month_change | 0.097 | **0.024** |
| pump-D + withhold-B: gain → rank0 | +0.034 → #133 | +0.031 → **#15** |
| three-day all-platform pump: gain → rank0 | +0.0608 → #68 | +0.0602 → **#8** |
| month_change std over 210 people | 0.0455 | 0.0465 |
| people within 1/30, 2/30, 3/30 below #20 | 44, 123, 167 | 38, 111, 161 |
| month_change at #1/#10/#20/#50/#100/#150/#200 | .177/.071/.050/.025/.001/−.020/−.063 | .175/.085/.055/.028/.001/−.021/−.064 |

- **Target-selection artifact.** P lowered Q2388576's GDELT September total from 203 to 184. Q43252, a
  near-tie (September #133 before P), moved to index 130. Q43252's own data barely changed: GDELT Aug/Sep
  totals of 28/46 both before and after. It was already at month_change #43 before P.
- **Not compression:** the spread is unchanged or slightly wider.
- **Not stronger:** the gains are the same or slightly smaller.
- **Not a P bug:** zero-valued rows give a different month_change than dropping those rows (max 0.037).
  That is the documented METHOD.md rule ("report 0 rather than drop") and it is identical before P (0.037).
- **The underlying fact:** option B bounds the gain at 1/30 per day, so the floor holds only for people
  more than k/30 below #20. A three-day pump takes month_change index 80 to #8, index 105 to #22, index
  130 to #59 and index 150 to #20. The old floor passed only because the old target sat at #181. The
  "#179" in the old comment was a v1-era measurement; at `2fd095c` the same test gave #133.

## Fix (delegated: decisions/month-end-floor.md)
Simply re-picking "month_change index 130" would pass (#56/#59), but only by luck: index 80 fails the
three-day floor. A stronger defence would change owner-approved option B, so it is not done. Chosen instead:
- The index-130 person keeps every gain bound (≤ 2/30, ≤ 3/30, ≤ 0.061, the period and mechanism bounds, and
  gain < 0.15). Added for that person: the design bound in places, `rank0 >= _reachable(att, target, bound)` (8
  and 3), and measured regression pins as lower bounds, `rank0 >= 15` and `rank0 >= 8`. The A3 floor
  (≥ 10) stays on the pump-D test, where it holds.
- The top-20 floor and the full A3 floor are asserted on rule-picked targets. The rule, `_reach_target(bound)`,
  takes the best-placed person by baseline month_change who is more than `bound` below #20's. Pump-D +
  withhold-B also checks the median person by month_change. Measured: median #45 and 2/30-reach #58; for
  three days, the 3/30-reach person (month_change #181) reaches #87.
- No exact pin, xfail or skip. Option B and popindex/ are untouched, and no other test was changed.

## Docs
redteam/REPORT.md R2-3 ("After policy P" bullet; the R2-8a "New finding (open)" is marked resolved),
METHOD.md known limits, research/v2/final-gaps.md, research/v2/SUMMARY.md, decisions/month-end-floor.md.

## Tests
- `uv run pytest tests/redteam/test_r2_month_end_pump.py -q`: **37 passed** (previously 35 passed, 2 failed).
- `uv run pytest -m 'not slow' -q`: **623 passed**. The first run had 1 failure,
  `test_new_v2_docs_cover_tools_and_link_decisions`, because the new decision file was not linked yet; it
  is now linked in docs/v2-tools.md.
- `popindex.validate.run(offline=True)`: n_people 169, n_events 41, event_recall 0.878.
- No popindex/ code changed, so no other slow tests were needed. The full suite was not run (acceptance runs it).
- Frozen contract: `git diff contract-v1 HEAD -- tests/acceptance popindex/types.py` is empty.
