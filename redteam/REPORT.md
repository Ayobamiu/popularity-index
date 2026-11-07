# Red team report: attacks 1–10 (synthetic and real data)

## Summary

| # | Attack | Data | Before fix | Status now | Test |
|---|---|---|---|---|---|
| 1 | Noisy split of one platform into k sub-sources | synthetic | **worked** (tau 0.943 at k=5) | fixed (redteam-1) | `tests/redteam/test_noisy_split.py` |
| 2 | Sock-puppet platforms (tiny, padded, ×5, inverted) | synthetic | **worked** (#25 → #9) | fixed (redteam-1) | `tests/redteam/test_sock_puppet.py` |
| 3 | One-day 1e6× bot spike | synthetic | bounded | held | `tests/redteam/test_day_spike.py` |
| 4 | Coordinated ×1.5–3 pump on every platform | synthetic | no arbitrage (costs real k×) | held | `tests/redteam/test_coordinated_pump.py` |
| 5 | Delete yourself from weak platforms | synthetic | **worked** (#25 → #17) | fixed (redteam-1) | `tests/redteam/test_missing_data.py` |
| 6 | Unit change / monotone rescale of a real source | real | held (bit-identical) | held | `tests/redteam/test_real_rescale.py` |
| 7 | 1e6× pump of a mid-ranked real person on one real platform; famous-namesake news collision | real | bounded (best #81 → #35; month_change +≤0.30) | held | `tests/redteam/test_real_platform_pump.py` |
| 8 | Copy-platform (exact / noisy mirrors) and per-language split of real Wikipedia | real | **worked** (3 GDELT mirrors tau 0.957; 10 editions tau 0.736, top-10 kept 5) | fixed (redteam-2) | `tests/redteam/test_real_copy_split.py` |
| 9 | Time-shift (1–7 day lag), withhold-then-backfill, backdated fake history | real | bounded | held (backfill exactness now also guaranteed under the trailing window) | `tests/redteam/test_real_time_shift.py` |
| 10 | Route arbitrage: month vs. sum of days vs. halves vs. query window | real | held | held (kept exact through the fix) | `tests/redteam/test_real_route_consistency.py` |

"Real" = the four committed snapshots (Wikipedia, GDELT, Bluesky, Hacker News; 210 people) loaded
offline through `popindex.sources.registry()`, September 2026 (plus August for 30-day trends), via
`tests/redteam/_real.py`. Real-data ranks below are 1-based unless written "rank0".

---

## Attacks 1–5 (redteam-1, synthetic data)


All attacks run on the frozen synthetic world `tests/acceptance/conftest.py::make_obs()`: 50 people,
4 platforms (`alpha..delta`), 59 days, with lognormal fame, platform taste and daily noise. They are
reused unmodified through `tests/redteam/_world.py`. "Rank" means 0-based period rank over the whole
window (0 = #1). "Before" = `popindex/index.py` at commit `b8bf043` (exact-copy dedup, average over
present platforms only). "After" = this task's version. Every test in `tests/redteam/` passes after
the fix. For the three attacks the fix addresses (e, a, d), the tests were also run against the
pre-fix index: 13 cases failed there.

Fix summary (one change in `popindex/index.py`, source-agnostic, 142 code lines). The per-day
weight of a source is `agreement / redundancy`, and absence from a platform scores 0 there. Details
are in METHOD.md Step 3–4.

## Attack 1 (e, priority): noisy split of one platform

* **Idea.** Report one platform (`gamma`) as `k = 2..10` sub-sources, each carrying `value/k` times
  independent ±5% or ±20% noise. The orderings then differ slightly, which defeats exact-match
  deduplication, and the platform casts `k` votes.
* **Executed.** `_split()` in the test, for `k ∈ {2,3,5,10}` and `eps ∈ {0.05, 0.2}`. We measured
  Kendall tau of the full ranking against the unsplit baseline, and the rank of the person whose
  gamma rank is best relative to their overall rank (`p05`: #19 overall, #13 on gamma).
* **Result before fix.** The attack succeeded:

  | k, eps | tau | target rank |
  |---|---|---|
  | 2, 0.05 | 0.972 | 19 → 18 |
  | 3, 0.05 | 0.959 | 19 → 17 |
  | 5, 0.05 | **0.943** | 19 → 16 |
  | 10, 0.05 | 0.923 | 19 → 14 |

  At k = 5, tau is already below the contract's own 0.95 bar for an exact split.
* **Fix.** Redundancy weighting. Each source's residual is its percentiles minus the weighted
  consensus. A source's weight is divided by `1 + Σ max(0, corr(residual_s, residual_t))`. Pieces of
  one platform deviate from the consensus in lockstep (they share the platform's taste), so they
  share about one vote. Independent platforms have uncorrelated residuals, because the fame they all
  see is in the consensus, so they keep a full vote even when their raw orderings correlate at
  about 0.94. This is the residual-covariance idea behind optimal (GLS) combination of correlated
  estimators, simplified so that weights stay non-negative and constant-free. Exact copies get
  `sim = 1` and therefore `1/k` each, as before.
* **Result after fix.** For every k and eps tested, tau ≥ 0.989 (0.995–0.998 at ±5%) and the target
  stays at #19.
* **Bound tested.** tau ≥ 0.98 and target rank gain ≤ 1. The bound is 0.98 rather than 1.0 because
  the per-piece noise itself legitimately reorders near-ties on gamma.
* **Residual risk.** (1) A split whose pieces carry *large* independent noise (comparable to
  platform taste) is partly treated as independent evidence. Each piece is then a much worse
  measurement, and the gain shrinks as the noise grows, but it is not zero. (2) A split by
  *disjoint* populations (e.g. by region) gives each person one piece only, so it gains no votes and
  needs no fix.
* **Test.** `tests/redteam/test_noisy_split.py`

## Attack 2 (a): sock-puppet platform

* **Idea.** Register brand-new sources where the client is #1, in three variants. (i) Tiny: the
  client plus 3 accomplices at 1e9. (ii) Padded with 200 fake people, so the client's percentile is
  about 1 and small-cell shrinkage is defeated. (iii) Five such sources with disjoint fake
  populations, for 5 extra votes. A fourth variant lists all real people in *inverted* order (to
  bury rivals) with the client on top.
* **Executed.** `_puppets()` injects the puppet rows on every day. The client is the median person
  (#25 of 50). Rank is measured among real people only.
* **Result before fix.** The attack succeeded: (i) #25 → #22, (ii) #25 → #18, (iii) **#25 → #9**,
  i.e. into the top 10. The inverted-order variant also failed its test on the old code.
* **Fix.** Agreement weighting. A source's weight is multiplied by
  `max(0, Spearman(q_s, consensus of other sources))`, computed only over people it shares with
  other sources (0 if fewer than 3). Fake people exist nowhere else, so they corroborate nothing,
  and an inverted list has negative correlation. Both get weight 0. Spearman rather than Pearson so
  the single pumped client (one point) can't dominate the correlation. Agreement is computed
  *before* residuals are compared: an early version compared residuals first, and the puppet's
  pattern then appeared in every honest platform's residual, making the honest platforms look
  redundant with each other. They lost their vote and the puppet won (client #25 → #0). That dead
  end is documented in the logbook.
* **Result after fix.** All variants leave the client at #25. The buried #1 stays #1.
* **Bound tested.** Rank gain ≤ 1 and never in the top 10.
* **Residual risk (not fixed, documented).** A *Sybil majority*: 10 puppets that share one fake
  population, each ordering it randomly with the client on top, still lift the client #25 → #9 (8
  before the fix). Shared fakes are "corroborated" by the other puppets, and many puppets outvote 4
  real platforms on the consensus. A puppet that copies the real consensus order and lies only
  about its client earns a full vote. Its lie is then bounded like a single-platform pump (attack
  3). No source-agnostic statistic can distinguish "many independent platforms" from "many
  fabricated independent-looking platforms", so the defense is **source admission**: only public,
  verifiable feeds enter `popindex/sources/`, reviewed in code. The method already makes each
  admitted source worth at most one vote.
* **Test.** `tests/redteam/test_sock_puppet.py`

## Attack 3 (b): one-day bot spike

* **Idea.** Buy 1e6x fake attention for one person on one day to win that day's rank and
  `day_change`, and see how much leaks into the monthly rank.
* **Executed.** The median person (#25) is spiked on `alpha` only, and separately on all four
  platforms, on 2026-01-01.
* **Result (before and after fix; this attack never succeeded).** One platform: daily rank 24 → 15,
  period score +0.002 (0.5285 → 0.5306), period rank unchanged. All platforms: daily #1 that day,
  period rank 25 → 24.
* **Fix.** None needed. Ranks saturate at #1, one platform is about 1/m of the weight, and one day
  is 1/59 of the period.
* **Bound tested.** A one-platform spike can't reach the daily top 10. Its period gain is
  ≤ 1/(2·59) and its period rank gain ≤ 1. An all-platform spike has period gain ≤ 1/59 and rank
  gain ≤ 2.
* **Residual risk.** A one-day all-platform spike *does* win that day. Fake attention on every
  platform at once is indistinguishable from real breaking news, which is exactly what a daily
  rank should show. The monthly rank is protected. Sustaining the spike every day is attack 4.
* **Test.** `tests/redteam/test_day_spike.py`

## Attack 4 (c): coordinated moderate pump across all platforms

* **Idea.** Multiply the target's attention by k = 1.5, 2 or 3 on every platform and every day,
  staying "just below any saturation threshold".
* **Executed.** The median person (#25) is pumped across all observations.
* **Result (before and after).** #25 → #18 / #14 / #11. The index has no threshold to hide under:
  scores are ranks and the only cap is being #1. The pump therefore buys exactly what k× real
  attention on every platform would. This is a cost, not an exploit: there is no arbitrage
  between platforms or units.
* **Fix.** None. Under the spec this is real attention, unless bots are detected at the source.
* **Bound tested (dominance).** After a k× pump, the target is still ranked below *every* person
  who has more than k× their attention on every platform on every day. At k = 3 the target is
  still outside the top 10. The test asserts that such dominating people exist, so it can't pass
  vacuously.
* **Residual risk.** A well-funded attacker who sustains k× on every platform simply *is*
  k× more visible. Detecting inauthentic attention is a per-source problem, out of scope for the
  scoring core.
* **Test.** `tests/redteam/test_coordinated_pump.py`

## Attack 5 (d): missing-data exploitation (delete yourself where you're weak)

* **Idea.** The old daily score averaged only the platforms where a person appears. Disappearing
  from your weakest platforms (deleting an account, or getting dropped from a feed) therefore raised
  your average.
* **Executed.** For the people at #5, #10, …, #40: keep only their best platform, or drop only their
  worst one.
* **Result before fix.** The attack succeeded for almost everyone. Keeping only the best platform:
  #5 → #2, #10 → #8, #15 → #12, #20 → #13, **#25 → #17**, #35 → #27. Dropping only the worst:
  #5 → #2, #20 → #18, #25 → #23.
* **Fix.** A source that doesn't report a person contributes percentile 0 for them that day, and
  the daily score is the weighted mean over *all* sources of the day. Absence is the least
  attention a platform can show. The person is still scored (required by
  `test_absent_from_a_platform_still_scored`), just lower. Zero-scoring absences alone would have
  made sock puppets *stronger*: a puppet would bury every real person but its client. It is safe
  only together with the agreement weight from attack 2, which gives such puppets weight 0. The
  first variant also put absent people inside each platform's ranking (as value 0), which let 200
  fake people compress the real people's range on honest platforms. Percentiles are therefore
  still computed only over the people a source reports.
* **Result after fix.** Deletion always hurts: keeping only the best platform gives #25 → #43, and
  dropping only the worst gives #25 → #26.
* **Bound tested.** For four people across the table, deleting yourself from platforms never
  raises your period score, and a deleted person remains scored (finite, > 0).
* **Residual risk.** People a platform can't measure for technical reasons (no article yet, not in
  the feed's coverage) are penalised as if they had zero attention there. Sources should emit
  value 0 for people they track. Coverage gaps belong in the source's meta.json.
* **Test.** `tests/redteam/test_missing_data.py`

## Attacks 6–10 (redteam-2, real data)

"Before" = `popindex/index.py` at commit `7816c65` (redteam-1 version). "After" = this task's version.
Against the pre-fix index, 8 of the 44 new real-data test cases fail. All of them are in attack 8;
everything else held. All pass after the fix. Validation is unchanged by the fix: YouGov spearman
0.6009 → 0.6011, event recall 0.854 → 0.854.

### Fix (attack 8), source-agnostic, 218 code lines

1. **Agreement excludes a source's own copies.** When `A_s` is computed, the other sources are
   weighted `w_t · (1 − sim(s, t))`. Before, three exact GDELT mirrors each found perfect
   "agreement" in the other mirrors. GDELT's total weight rose from 0.27 to 0.35 of the day, which
   moved the ranking (tau 0.957). The redteam-1 claim "exact copies get 1/k each" was true for the
   redundancy term but not for the weight as a whole.
2. **GLS vote shares replace `1/(1 + Σ sim)`.** `V = max(0, (C + 0.05·I)⁻¹ 1)`, with exact copies
   merged first. With `1 + Σ sim`, an honest source that faintly resembles a platform was penalised
   once *per mirror* of that platform, so mirroring a platform also pushed its rivals down.
3. **Co-movement similarity over a trailing 30-day window.** The per-language split defeats
   same-day residual similarity: each edition holds a person-specific share, so on any single day
   the editions look like independent platforms (measured residual similarity ≈ 0.3). Their *daily
   moves* are nonetheless shared, because every edition rises and falls with the same pageviews.
   `sim_move = max(0, (R² − 0.1)/0.9)`, where `R²` is the squared positive correlation of the two
   sources' day-over-day percentile changes over `[d−29, d]`. Measured: edition pieces `R² ≈ 0.6`,
   real independent platforms ≤ 0.084 (Bluesky–Wikipedia, full 2025-01..2026-10 window), hence the
   0.1 floor. I tried two other variants and rejected them. Deviation-from-period-mean shared slow
   fame trends (honest R² up to 0.26, validation spearman fell to 0.595 < 0.6). Subtracting the
   other sources' moves induced spurious correlation and broke attack 1's test. Because the window
   trails the day, a day's score depends only on `[d−29, d]`. `period_score` takes that history
   along, so attack 10's exactness survives.

### Attack 6: unit change / currency-style rescale of a real source

* **Idea.** A platform switches units (views → thousands), or an operator "re-denominates" its
  numbers with any order-preserving map (×1e6, 1000v + 7, √v, log(1+v)) to inflate its importance.
* **Executed.** Each transform was applied to one real source for all of September.
* **Result before fix.** Held. Ranking identical, every score within 1e-12. Only within-day order
  is used, and every step after it (agreement, similarity, moves) sees percentiles only.
* **Fix.** None.
* **Residual risk.** A *non*-monotone re-expression (e.g. bucketing that merges counts into ties)
  does change scores, but it is no longer a unit change: it is a different measurement.
* **Test.** `tests/redteam/test_real_rescale.py`: identical ranking, max |Δscore| < 1e-12, for
  5 transforms on 4 sources.

### Attack 7: one-platform 1e6× pump of a real mid-table person; famous-namesake news collision

* **Idea.** (a) Buy bots on one platform: the target's value becomes `1e6·v + 1e6` every day of
  September (non-zero even where `v = 0`). (b) Name collision: on GDELT the target picks up the
  daily article counts of the month's top news figure, as if a famous namesake's coverage were
  matched to them.
* **Executed.** Targets at September rank0 80, 105 and 130 (of 210), pumped on each of the four
  real platforms (12 cases), plus 3 namesake cases. The CLI's `month_change = score(D) − score(D−30)`
  was measured on Aug–Sep data.
* **Result (before = after).** Best case #81 → #35 (Bluesky or Wikipedia pump). The namesake
  attack reaches #36 at best. The largest `month_change` gain is +0.297 (pump) and +0.225
  (namesake). The percentile saturates at the top of that platform, and the platform carries only
  its weight share of the day (≈0.12–0.32 on real data).
* **Fix.** None needed.
* **Bound tested.** Never top 20 (rank0 ≥ 20). `month_change` rises by at most 0.4.
* **Residual risk.** A one-platform pump *does* buy up to ~0.3 of daily score and dozens of places
  in mid-table, which is the price of responding to genuine single-platform news. The namesake
  problem itself (substring name matching in the GDELT plugin) belongs to the source and should
  be fixed there with entity IDs. The core only limits the damage.
* **Test.** `tests/redteam/test_real_platform_pump.py`

### Attack 8: copy-platform and per-language split of real sources

* **Idea.** (a) Register a real platform again under new names: 1 or 3 exact mirrors of GDELT or
  Wikipedia, or mirrors with ±5% iid noise per value. (b) Report real Wikipedia as `k` "language
  editions". Each person keeps a persistent, random share of their pageviews in each edition
  (exponential weights, normalised), as real language editions do. The editions therefore order
  people differently on every day, unlike attack 1's fresh daily noise.
* **Result before fix.** The attack worked:

  | variant | tau before | tau after | top-10 kept before → after |
  |---|---|---|---|
  | GDELT ×1 / ×3 exact mirrors | 0.971 / **0.957** | 1.000 / 1.000 | 10 → 10 |
  | Wikipedia ×1 / ×3 exact mirrors | 0.973 / 0.965 | 1.000 / 1.000 | 10 → 10 |
  | GDELT ×1 / ×3 noisy mirrors | 0.969 / 0.942 | 0.997 / 0.995 | – |
  | Wikipedia split k = 2 / 3 / 5 / 10 | 0.921 / 0.896 / 0.850 / **0.736** | 0.909 / 0.885 / 0.921 / 0.923 | 8/8/7/**5** → 8/9/10/9 |

* **Fix.** See "Fix" above (all three parts).
* **Control.** Distorting Wikipedia by *one* edition's shares, with no extra votes, already gives
  tau 0.849. A split necessarily changes what is measured, since the mean of the editions'
  percentiles is not the percentile of the total. After the fix, every split moves the ranking
  *less* than this control does. What remains is therefore measurement distortion, not extra votes.
  Before the fix, k = 5 and 10 were well below the control.
* **Bound tested.** Exact mirrors: tau ≥ 0.995 and top 10 identical. Noisy mirrors: tau ≥ 0.97 and
  9 of the top 10 kept. Split: tau ≥ 0.88, tau ≥ control, 8 of the top 10 kept.
* **Residual risk.** (1) Pieces with large *independent daily* noise share fewer moves and count
  partly as independent votes. Each piece is then a poorer measurement, but the gain is not zero.
  (2) During a new source's first days there is no co-movement history, so only same-day
  similarity applies. (3) At k = 2 the split still moves the ranking (tau 0.909). This equals the
  control-level distortion, not a voting gain. (4) The 0.1 floor is calibrated on four platforms.
  A future platform pair that genuinely shares >10% of its daily moves (e.g. two news aggregators
  of the same wire) will be treated as partly redundant, which is arguably right.
* **Test.** `tests/redteam/test_real_copy_split.py`

### Attack 9: time-shift, withhold-then-backfill, backdated history

* **Idea.** (a) A platform reports late by 1, 3 or 7 days, or shifts dates to line up with a
  client's good days, hoping misaligned days decouple it from the consensus or inflate its weight.
  (b) A platform withholds its last 10 days of September and backfills them later, hoping the
  result depends on arrival order. (c) An attacker injects 1e6× fake *August* history for a client
  (rank0 60/105/150), hoping it carries into September through the new trailing co-movement window.
* **Result (before = after).** (a) Lowest tau 0.948 (7-day lag), top 10 at least 8 of 10. A lag
  shuffles which day carries which event and costs agreement, but nobody is singled out.
  (b) While withheld: tau ≥ 0.9. After backfill, scores are bit-for-bit those of on-time delivery
  for any shuffled arrival order. (c) The client gains at most 1 place and tau ≥ 0.99. History only
  enters through the similarity floor, never through the score itself.
* **Fix.** None needed. (c) is new attack surface created by this task's fix and is shown to be
  bounded.
* **Bound tested.** As stated above.
* **Residual risk.** A large lag (7 days) on a heavy platform blurs that platform's daily
  contribution. Plugins should date observations by when the attention happened, not when it was
  fetched (true of all four v1 plugins, see their meta.json).
* **Test.** `tests/redteam/test_real_time_shift.py`

### Attack 10: route arbitrage (month vs. days vs. halves vs. query window)

* **Idea.** If the monthly score could disagree with the sum of its daily scores (which the CLI's
  trends use), with the day-weighted mean of its halves, or with the same day queried from a
  different window, a publisher could pick whichever route ranks a client highest. This attack
  surface is new once weights use history (fix part 3).
* **Result.** Held before and after, within 1e-12 for every person: month = mean of its days,
  30·month = 15·first half + 15·second half, and a day's score is the same from an Aug 1 or an
  Aug 20 start.
* **Fix.** Built into fix part 3. The co-movement window *trails* the day, and `period_score`
  passes the 29 preceding days along.
* **Residual risk.** None known for the routes. A query starting fewer than 30 days after the
  first committed day uses a shorter history, identically on every route.
* **Test.** `tests/redteam/test_real_route_consistency.py`

## Not yet attacked (for later red-team tasks)

* Sybil swarms with consistent-but-noisy fake orderings (see attack 2's residual risk).
  **Attacked in round 2:** [round2/rt-sybil.md](round2/rt-sybil.md). The attack succeeds (real median
  #105 → #0 with 20 fakes). The fix is pending an owner decision, and the measured bound is in
  `tests/redteam/test_r2_sybil_swarm.py`.
* Splits with heavy independent daily noise per piece, tuned to stay just under the 0.1
  co-movement floor (attack 8 residual 1).
  **Attacked in round 2:** [round2/rt-split-floor.md](round2/rt-split-floor.md). The attack succeeds:
  Wikipedia as 5 pieces (move R² 0.067) takes 72% of the daily weight instead of 29.5%, and 10 pieces
  take 92%. Smoothing the floor does not help. The fix (one vote per operator, plus a 30-day
  `sim_level`) is pending an owner decision, and the measured bound is in
  `tests/redteam/test_r2_split_under_floor.py`.
* Timing: a pump on the last days of a month aimed at `month_change` (attack 7 bounds the gain at
  0.4 for a full-month pump, but a pump on day D alone was not measured on real data).
  **Attacked in round 2:** [round2/rt-month-end.md](round2/rt-month-end.md). It succeeds against
  `month_change`: one platform-day on day D gives +0.297 (#175 → #8 by month_change), and withholding
  on D−30 gives +0.221. The period score holds (≤ 1/90 per platform-day). The fix (30-day window
  means) is pending an owner decision. The bound is in `tests/redteam/test_r2_month_end_pump.py`.
* Late data and backfill games against the daily update (round-2 A7; extends attack 9).
  **Attacked in round 2:** [round2/rt-late-data.md](round2/rt-late-data.md). As-of reproducibility
  and immutable vintages hold. Three update/storage holes are fixed: an orphan vintage after a kill,
  stale derived partitions after a kill (the published scores disagreed with `--as-of`), and
  backdated runs that rewrote as-of history. Still open, pending an owner decision: duplicated rows
  are summed, and partial days count absent people as 0. Tests:
  `tests/redteam/test_r2_late_data.py`.
