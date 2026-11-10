# R2 re-test: W4 weights, month_change option B, late-data option (b)

**Date:** 2026-11-09. **Task:** rt-retest-fixes-v2. **Role:** red team.
**Defences attacked:** W4 per-kind / per-operator weights ([decisions/w4-weights.md](../../decisions/w4-weights.md),
`popindex/w4weights.py`, live `WEIGHTING = "w4"`); month_change option B and late-data option (b)
([logbook/b-rt-fix-timing-v2.md](../../logbook/b-rt-fix-timing-v2.md)).
**Tests:** `tests/redteam/test_r2_retest.py` (one regression test per attack, asserting today's measured
numbers). **Measurement scripts:** `scripts/redteam_retest_measure.py` (W4),
`scripts/redteam_retest_month_end.py` (month-end). **No scoring code was changed.**

Data: the committed September 2026 data (wikipedia, gdelt, bluesky, hackernews; 210 people). Live W4
weights on it are 0.25 each (consumption and news each have one operator, so each gets half a kind share;
social has two operators). Target, as in the R2 Sybil swarm: the median person, #105 (0-based), Q1354960,
period score 0.4920. Fake feeds copy the published daily consensus with fresh N(0, 0.2) noise and put the
target on top (the strongest swarm setting from [rt-sybil.md](rt-sybil.md)).

"Admitted" means the attack needs a fake platform to get a registry row (kind, operator, measure) past the
human admission review. The test helper `tests/redteam/_retest.admitted` serves the committed registry plus
the fake rows for the duration of one measurement; nothing is written to `data/v2/sources.toml`.

## Summary

| # | Attack | Before (v1 / prototype) | Now (live W4 / option B / option b) | Verdict |
|---|---|---|---|---|
| S1 | Sybil swarm, unadmitted names, k = 1/5/20 | #105 -> #0 at k = 20, +0.444 | weight 0, rank #105, gain 0 | **closed** |
| S2 | Noisy split under the 0.1 floor (wiki k=5/10, bluesky k=10) | wiki share 0.725 / 0.917 | pieces share one slot: 0.25 exactly; max rank move 5 / 7 / 6 (noise averaging) | **closed** |
| G1 / F1 | Admitted fake **operators**, social, k = 1/5/20 | prototype B: #30 -> #20 | #105 -> #69 / #37 / #21; gain +0.103 / +0.221 / +0.282; fake share 1/6, 5/14, 10/22 | **open** (admission only) |
| F1 | Admitted fake operators in a lone-operator kind (news, consumption), k = 1/5/20 | - | #105 -> #67 / #52 / #44 (news); share 0.2, 1/3, 8/21 | **open** (admission only) |
| F1a | One fake in a lone-operator kind | - | kind doubles 0.25 -> 0.40; fake takes 0.2 (> 1/6 in a two-operator kind) | **open**: lone half-share rewards the first fake |
| G3 | 20 fake sources under **one** operator | prototype N: k/(k+5) | exactly one slot (1/6); #105 -> #68 | **closed** beyond one slot |
| F1c | Admitted source under an existing operator claiming `people` | - | displaces Bluesky (0.25 -> 0); fake takes its whole slot; #105 -> #39, +0.175 | **open** (new) |
| G2 | Mislabel into an unpinned kind | prototype B: #30 -> #26 | scoring refuses (`KindRegistryError`) | **closed** (loud) |
| G2c | Lone fake in an empty kind the owner pins later, k = 1/5/20 | prototype B: 0.25 of all weight | 0.2 / 1/3 / 1/3; #105 -> #67 / #51 / #51 | **open but bounded** |
| G1b | Exact copy under a new operator | prototype B: bit-identical | merged; bit-identical scores | **closed** |
| C2 | Not-quite-exact copy (two lowest people swapped) under a new operator | - | escapes the 1e-9 merge: gdelt copy lifts news 0.25 -> 0.40, #105 -> #91; wikipedia #97; bluesky #107 | **open** |
| C3 | Exact copy + pump of the target only | - | is a new operator: 0.2, #105 -> #68, +0.101 | **open** (admission only) |
| C5 | Exact copy declared in **another kind** | - | not merged (merge is per kind): 0.2, #105 -> #97 | **open** |
| C7-9 | **Suffix-named** unadmitted sources (`wikipedia_s0`, `gdelt_mirror`) | - | inherit the admitted operator's slot with **no admission**: k=20 takes 20/21 of Wikipedia's 0.25; #105 -> #73 (k=20), #75 (k=5), #87 (gdelt mirror + pump) | **open** (new, most serious) |
| G4 | Data-tuned weights (noise feeds) | prototype C: news -17% | weights unchanged by data | **closed** |
| M1 | Pump last k = 1/3/7/15/30 days, every platform | two-point: one day bought +0.22 | month_change gain = period gain exactly (<= k/30); 7 days: #80 -> mc #4 but also Sep #80 -> #35 | **closed as arbitrage**, works as a paid pump |
| M2 | Window edges: D-29, D-30, D-59, D-60, D-60..D-89 | - | D-29 +0.015; D-30 -0.013; D-59 -0.011; before D-59 exactly 0 | **closed** |
| M3 | Withhold the target on every platform over the previous window (all 30 days / last 7) | old: one day +0.22 | all 30 days: +0.56 / +0.63 / +0.47, mc #0 for all three; last 7: +0.15 / +0.13 / +0.10 (#80 -> mc #1); current period score unchanged | **open** (a trade against August, owner decision) |
| M4 | Pump last 3 + withhold previous last 3 | - | +0.123 / +0.113 / +0.106 (idx 80 -> mc #6) | **open** (sum of M1 + M3) |
| L1 | Duplicate rows with different values | k copies summed (10x lift) | last wins: pump-last = one pumped row (0.500), never more; `n_duplicates` logged | **closed** as amplifier |
| L2 | Partial day with one decoy | invisible | `n_missing` 4; P0 0.143 -> 0.238 (scores unchanged by design) | **open**, visible |
| L3 | Two consecutive partial days | - | day 2: `n_missing` 0, no missing rows, never retried after the 7-day look-back; P0 0.143 -> 0.321 | **open** (new: evades Q-LD2) |
| L4 | Withhold a day, backfill a pump inside the 30-day retry | same | history for that day 0.143 -> 0.500; as-of reproducible | **open** (documented A) |

Re-run of the existing R2 files on the live index (all pass, none edited): `test_r2_sybil_swarm.py`,
`test_r2_split_under_floor.py`, `test_r2_weight_gaming.py`, `test_r2_month_end_pump.py`,
`test_r2_late_data.py`. Note: `test_r2_split_under_floor.py` measures `platform_share` with the **v1**
`_source_weights` (via `_splitfloor.daily_weights`), not the live W4 weights; its bounds therefore still
describe v1, and only its rank assertions see W4. `test_r2_weight_gaming.py` tests the prototype schemes in
`tests/redteam/_weightgame.py`, not the live code. The live equivalents are in `test_r2_retest.py`.

## 1. W4 weights

### S1 Sybil swarm: closed
Fakes named `sybil0..` have no registry row, so `w4weights._kind_weights` gives them 0. k = 1, 5, 20: the
target stays #105 with gain exactly 0 (v1: #0, +0.444 at k = 20). Test:
`test_sybil_swarm_of_unadmitted_sources_gets_zero_weight`.

### S2 Noisy split under the floor: closed
`wikipedia_0..wikipedia_{k-1}` resolve to wikimedia's kind and operator, so the pieces split Wikipedia's
0.25 among themselves (v1: 0.725 at k = 5, 0.917 at k = 10). The only rank movement left is the averaging
of the pieces' own noise: largest climb 5 places (wiki k=5), 7 (wiki k=10), 6 (bluesky k=10, sigma 0.75).
Test: `test_noisy_split_keeps_one_operator_slot`.

### G1 / F1 Admitted fake operators: still works
Each fake declared under its own operator is one more unit of its kind. The kind share is fixed, but the
fakes take k/(k + real units) of it. Measured (target #105):

| kind | k=1 | k=5 | k=20 |
|---|---|---|---|
| social_post_mentions | #69, +0.103, share 1/6 | #37, +0.221, 5/14 | #21, +0.282, 10/22 |
| news_mentions | #67, +0.100, 0.2 | #52, +0.154, 1/3 | #44, +0.173, 8/21 |
| consumption | #67, +0.100, 0.2 | #55, +0.149, 1/3 | #46, +0.166, 8/21 |

The design bound holds: fakes never exceed their kind's whole share (< 1/2 of all weight here), versus
-> 1 under v1. But inside that bound the attack works, and the only guard is the human admission review
of "is this operator real and independent?" (decided by the owner, decisions/w4-weights.md). A detail
worth an owner look: in a **lone-operator kind** the first fake doubles the kind (half share -> full
share), so one fake gets 0.2 there versus 1/6 in social. Tests:
`test_admitted_fake_operators_still_buy_weight`, `test_lone_operator_kind_doubles_when_a_fake_operator_joins`.

### G3 Many sources under one operator: closed beyond one slot
20 fakes declared under one operator get one slot, 1/6 total, #105 -> #68 (same as one fake). Test:
`test_many_sources_under_one_fake_operator_share_one_slot`.

### F1c `people` claim under an existing operator: still works (new)
Q5 (a) prefers counts of people inside a unit. A source admitted under operator `bluesky` that declares
`measure = "people"` drops the real Bluesky (`actions`) to weight 0 and takes its whole 0.25 slot:
#105 -> #39, +0.175. An admission reviewer has to check measure claims as carefully as operator claims.
Test: `test_people_measure_claim_displaces_the_real_operator_source`.

### G2 / G2c Kind mislabelling and empty kinds
* A row declaring an unpinned kind (`engagement`) makes scoring refuse with `KindRegistryError`: no weight,
  but the whole daily run stops (loud, not silent). Closed. Test: `test_mislabel_into_unpinned_kind_is_refused_loudly`.
* If the owner pins an empty kind later, the first source there is a lone operator and gets half a kind
  share: 0.2 of all weight (the unpinned prototype B gave 0.25); 5 or 20 fake operators cap at 1/3.
  Target #105 -> #67 (k=1), #51 (k=5, 20). Bounded, still works. Test:
  `test_fakes_in_a_newly_pinned_empty_kind_are_capped`.

### Copies
* **Exact copy, same kind, new operator:** merged, scores bit-identical. Closed.
  (`test_exact_copy_under_new_operator_merges_and_changes_nothing`)
* **Not-quite-exact copy:** swapping the two lowest-valued people each day changes two percentiles by
  1/(n+1) and escapes the `_close` 1e-9 test. The copy then counts as a second operator: a GDELT near copy
  lifts news from 0.25 to 0.40 of all weight (#105 -> #91, +0.020 for this target); Wikipedia near copy
  #97 (+0.028); Bluesky near copy #107 (-0.014). Even without any pump, a near copy changes everyone's
  weights. Still works. (`test_not_quite_exact_copy_escapes_merging`)
* **Copy + pump:** pumping only the target already breaks exactness: 0.2 share, #105 -> #68, +0.101.
  (`test_copy_plus_pump_is_a_new_operator`)
* **Exact copy declared in another kind:** merging only looks inside one kind, so an exact Wikipedia copy
  declared as news counts again: 0.2, #105 -> #97. (`test_exact_copy_declared_in_another_kind_is_not_merged`)

All copy attacks except the last need admission under a fake operator, so the admission review is again
the guard; a merge test by correlation would catch near copies but is a data-dependent cutoff (options
for the owner below).

### C7-C9 Suffix-named sources: still works, needs no admission (new, most serious)
`w4weights._declared` maps any name `<admitted>_<suffix>` to the admitted platform's kind and operator
(meant for test harness pieces like `wikipedia_0`). An unadmitted feed named `wikipedia_s0` therefore
shares Wikipedia's slot: 5 fakes take 5/24 of all weight (#105 -> #75, +0.076), 20 take 20/84 (#73,
+0.086); a pumped `gdelt_mirror` takes half of GDELT (0.125, #87, +0.051). The kind gate
`kinds.refuse_unscorable_sources` ignores names that are neither plugins nor registry rows, and
`update._scored_names` scores every source with a manifest in the v2 store, plugin or not. So anyone who
can write `data/v2/manifest/wikipedia_x.json` plus vintages (repo write access, not an upstream platform)
gets weight with no review. The damage is bounded by the operator's slot (0.25 here). Tests:
`test_suffix_named_unadmitted_sources_inherit_an_operator_slot`, `test_suffix_mirror_with_pump`,
`test_update_scores_any_stored_source_name_without_a_plugin`.

### G4 Data-tuned weights: closed
Ten unadmitted noise feeds (sigma 5) leave every live weight exactly as it was; W4 weights depend on the
data only through exact-copy merging. (`test_noise_feeds_do_not_move_live_weights`)

## 2. month_change option B

Live `month_change = period_score(D-29..D) - period_score(D-59..D-30)`, D = 2026-09-30, targets at
September indices 80, 105, 130, pump = value x 1e6 + 1e6 on every platform.

**M1 multi-day pump.** In every case the month_change gain equals the period-score gain to 1e-12, and is at
most k/30:

| idx | 1 day | 3 days | 7 days | 15 days | 30 days |
|---|---|---|---|---|---|
| 80 | +0.020, mc #65 | +0.059, #16 | +0.128, **#4** | +0.261, #0 | +0.436, #0 |
| 105 | +0.019, #209 | +0.054, #205 | +0.122, #149 | +0.247, #7 | +0.503, #0 |
| 130 | +0.021, #157 | +0.061, #68 | +0.140, #8 | +0.301, #0 | +0.574, #0 |

So the month-end arbitrage is closed (one day buys at most 1/30), but a sustained pump still reaches the
month_change top 10 after 7 days: that is a real, paid pump (the same 7 days move #80's September rank to
#35), not a timing trick. Test: `test_multi_day_pump_costs_the_same_in_the_period_score`.

**M2 window edges** (idx 105). D-29 (first recent day) +0.015, same as any recent day. D-30 and D-59
(previous window) *lower* month_change (-0.013, -0.011) and leave the period score at 0. D-60 and the
whole D-60..D-89 block change month_change by exactly 0: under W4 an admitted source's day score uses no
co-movement memory. Closed. Tests: `test_window_edges`, `test_pump_before_previous_window_has_no_effect`.

**M3 withholding over the previous window: still works.** If every platform stops reporting the target over
D-59..D-30, month_change rises by the whole previous score: +0.562 / +0.634 / +0.468, month_change #0 for
all three targets, current period score unchanged. Over only D-36..D-30 (7 days): +0.154 / +0.134 /
+0.099; #80 reaches month_change **#1** (A3's +0.15 / top-10 bar is met). It is a trade, not free money:
the attacker's earlier month is published as low, and late-data option (b) now writes person-level
`missing` rows for it (visible in the run report's `n_missing`). But the trend field can still be bought
by planned absence. Single-day withholding stays at <= +0.018 (test_r2_month_end_pump.py). Test:
`test_withholding_the_previous_window_still_lifts_month_change`.

**M4 pump + withhold** (last 3 days each side): +0.123 / +0.113 / +0.106, idx 80 -> month_change #6; the sum
of M1 and M3. Test: `test_pump_and_withhold_combined`.

## 3. Late data option (b)

Offline world of `tests/redteam/test_r2_late_data.py` (two scripted sources, six people; P0 is the
attacker and is last on both sources, clean score 1/7 = 0.143).

* **L1 duplicates with different values: closed as an amplifier.** Serving the honest row and a pumped
  duplicate (pump last) stores the pump and scores P0 0.500, exactly what a single pumped row gives;
  pump first, honest last stores the honest value (0.143). `n_duplicates = 1` either way. Before option
  (b), k copies were summed. Test: `test_duplicates_with_different_values_buy_no_more_than_one_report`.
* **L2 partial day with a decoy: still works (visibility only, as approved).** P0 plus one decoy reported:
  `n_missing = 4`, P0 0.143 -> 0.238 (P0 alone: 0.321). Q-LD2 (b) was approved as "scores unchanged", so
  this is the documented residual, now logged. Test: `test_partial_day_with_a_decoy_still_lifts_but_is_logged`.
* **L3 two consecutive partial days: still works, and evades the new defence (new).** Q-LD2's missing rows
  are written for people valued on d-1 but absent on d. If d-1 was itself partial, day d's absentees are
  invisible: `n_missing` is 5 on day 1 and **0** on day 2, so day 2 gets no person-level `missing` rows and
  no 30-day retry. P0 scores 0.321 (vs 0.143) on both days. After upstream fixes both days, a run 10 days
  later (outside the 7-day look-back, inside the 30-day retry) heals day 1 but **never** day 2. So a
  platform (or a broken upstream) that goes partial for two or more days in a row escapes the retry for
  every day after the first. Test: `test_second_consecutive_partial_day_records_no_missing`.
* **L4 backfill pump into a withheld day: still works, as documented in rt-late-data.md (A).** The withheld
  day is retried as a gap for 30 days; a pump served 9 days later rewrites P0's published history for that
  day from 0.143 to 0.500. As-of reproducibility holds (existing test A). Test:
  `test_backfill_pump_into_withheld_day_still_moves_history`.
* Re-run of `test_r2_late_data.py` (A-F) on the current code: all pass unchanged.

## Open items for an owner decision (not fixed here)

1. **Suffix-name inheritance (C7-C9).** Options: (a) restrict `_declared`'s suffix rule to synthetic
   harness runs (no registry source present) and refuse unknown names in production scoring; (b) make
   `update._scored_names` drop store names with no plugin and no registry row; (c) keep it and rely on
   repo write access control. Trade-off: (a)/(b) are one-line, cutoff-free and keep every test world
   working if the harness path stays; (c) leaves an admission bypass. Red-team recommendation: (b) plus
   (a). Idea in one sentence: a source nobody admitted should never carry weight, whatever its name.
2. **Fake operators / `people` claims / copies in other kinds (F1, F1c, C2-C5).** W4 bounds them by the
   kind share; inside it, only the admission review stands. Options: (a) admission checklist items
   (operator independence evidence, measure claim evidence, compare new feed against every admitted
   feed for near-copies); (b) a data test (e.g. rank correlation > 0.99 to an admitted feed -> merge),
   which is a data-dependent cutoff and gameable at the threshold. Recommendation: (a), since W4
   deliberately has no data-dependent weights.
3. **Lone-operator half share (F1a, G2c).** The first second operator doubles a kind's weight. This is the
   owner-approved rule (decisions/w4-single-operator-kind.md); noted only because it makes the first fake
   in a lone kind worth more than in a full kind.
4. **Consecutive partial days (L3).** Options: (a) key person-level missing rows off the last *fully*
   reported day (or the person's last valued day within 30 days) instead of calendar d-1; (b) keep it.
   (a) changes no score and stays cutoff-free. Recommendation: (a). Idea in one sentence: a day should
   count as partial whenever someone recently reported is missing, even if yesterday was partial too.
5. **Planned withholding over the previous window (M3, M4).** Options: (a) accept (a change measure is a
   difference; lowering the baseline is paid in the earlier month's published score); (b) compute
   month_change only over days where the person is reported on both sides, or flag it when the previous
   window has person-level `missing` markers; (c) publish month_change with a flag rather than change the
   score. Recommendation: (c), a visibility flag, since it changes no score and needs no cutoff.
