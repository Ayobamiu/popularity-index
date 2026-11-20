# Red team report: attacks 1–10 (v1) and round 2 (v2)

## Summary

| # | Attack | Data | Before fix | Status now | Test |
|---|---|---|---|---|---|
| 1 | Noisy split of one platform into k sub-sources | synthetic | **worked** (tau 0.943 at k=5) | fixed (redteam-1) | `tests/redteam/*noisy_split.py` |
| 2 | Sock-puppet platforms (tiny, padded, ×5, inverted) | synthetic | **worked** (#25 → #9) | fixed (redteam-1) | `tests/redteam/*sock_puppet.py` |
| 3 | One-day 1e6× bot spike | synthetic | bounded | held | `tests/redteam/*day_spike.py` |
| 4 | Coordinated ×1.5–3 pump on every platform | synthetic | no arbitrage (costs real k×) | held | `tests/redteam/*coordinated_pump.py` |
| 5 | Delete yourself from weak platforms | synthetic | **worked** (#25 → #17) | fixed (redteam-1) | `tests/redteam/*missing_data.py` |
| 6 | Unit change / monotone rescale of a real source | real | held (bit-identical) | held | `tests/redteam/*real_rescale.py` |
| 7 | 1e6× pump of a mid-ranked real person on one real platform; famous-namesake news collision | real | bounded (best #81 → #35; month_change +≤0.30) | held | `tests/redteam/*real_platform_pump.py` |
| 8 | Copy-platform (exact / noisy mirrors) and per-language split of real Wikipedia | real | **worked** (3 GDELT mirrors tau 0.957; 10 editions tau 0.736, top-10 kept 5) | fixed (redteam-2) | `tests/redteam/*real_copy_split.py` |
| 9 | Time-shift (1–7 day lag), withhold-then-backfill, backdated fake history | real | bounded | held (backfill exactness now also guaranteed under the trailing window) | `tests/redteam/*real_time_shift.py` |
| 10 | Route arbitrage: month vs. sum of days vs. halves vs. query window | real | held | held (kept exact through the fix) | `tests/redteam/*real_route_consistency.py` |
| R2-1 | Sybil swarm of agreeing fake sources (v1 untested attack 1) | real + synthetic | **worked** (#105 → #0 at k=20) | **fixed by W4** ([decisions/w4-weights.md](../decisions/w4-weights.md)): unadmitted fakes weigh 0, #105 stays #105. Residual: admitted fake operators (R2-10 F1); suffix-named feeds closed in G-9 | `tests/redteam/*r2_sybil_swarm.py`; live: `test_sybil_swarm_of_unadmitted_sources_gets_zero_weight` |
| R2-2 | Noisy split tuned under the 0.1 co-movement floor (v1 untested attack 2) | real | **worked** (Wikipedia share 0.295 → 0.722 at k=5) | **fixed by W4** ([decisions/w4-weights.md](../decisions/w4-weights.md)): pieces share one operator slot, 0.25 exactly | `tests/redteam/*r2_split_under_floor.py`; live: `test_noisy_split_keeps_one_operator_slot` |
| R2-3 | Last-day-of-month pump on `month_change` (v1 untested attack 3) | real | **worked** on trend (+0.297; period holds) | **fixed** (option B, [decisions/redteam-fixes.md](../decisions/redteam-fixes.md)): one day buys ≤ 1/30. Residual: withholding over the previous window (R2-10 M3), open | `tests/redteam/*r2_month_end_pump.py`; `test_multi_day_pump_costs_the_same_in_the_period_score` |
| R2-4 | Late-data and backfill games against the daily update | offline update fixtures | mixed (3 storage holes; duplicates and partial days open) | storage **fixed**; duplicates **fixed** and partial days made visible (option b, [decisions/redteam-fixes.md](../decisions/redteam-fixes.md)). Residual: two partial days in a row (R2-10 L3), open | `tests/redteam/*r2_late_data.py` |
| R2-5 | Weight gaming against the W4 candidate schemes | synthetic | **works** on prototypes (fake in empty type takes 1/4 under B; relabel #30 → #24) | **defended by decision** (Option B + pinned kinds + admission review, [decisions/w4-weights.md](../decisions/w4-weights.md)); live re-attack in R2-10 | `tests/redteam/*r2_weight_gaming.py` |
| R2-6 | Adversarial backfill orders + staggered split starts | offline update fixtures + real Wikipedia split | bit-identical across orders; stagger tau 1.0 under W4 | **fails** (order-independent fold; W4 same-operator slot skips co-movement). Residual: L4 backfill pump still rewrites history (R2-10) | `tests/redteam/*r2_backfill_order.py` |
| R2-7 | Discovery spam into the universe | prototype + built `popindex/universe/` | **works** on prototype; **works** on built wiki-top admit (200/200) and pool tops | **partly open**: GDELT names miss-audit only; joiners outside pool move 0; spam **inside** the pool shifts others. Fix: gate pool tops / stratified sample against spam, or require corroboration before pool membership | `tests/redteam/*discovery_spam.py`; `*r2_discovery_spam_built.py` |
| R2-10 | Re-attack of the built fixes (W4 weights, `month_change` option B, late data option b) | real + offline update fixtures | 9 attacks now fail; 5 still work | **partly open**: C7-C9 suffix-name inheritance **fixed** (G-9); re-checked closed after operator fix; remaining holes need owner decisions (F1, C2-C5, M3/M4, L3/L4) | `tests/redteam/*r2_retest.py` |
| W6-G1 | VPN / geo spoof: move FR reader attention to US | synthetic + recorded wikipedia_geo | World region unchanged; FR falls, US rises | held (sum-then-rank + A1) | `tests/redteam/*geo_pump.py` (synthetic + `_real_wikipedia`) |
| W6-G2 | Small-country pump of identical absolute fake counts | synthetic + recorded wikipedia_geo | Larger-region gain equal across countries | held | `tests/redteam/*geo_pump.py` (synthetic + `_real_wikipedia`) |
| W6-G3 | DP-noise-sized spurious row (+50 views) | synthetic + recorded wikipedia_geo | Cannot crown #1 in a busy country | held | `tests/redteam/*geo_pump.py` (synthetic + `_real_wikipedia`) |
| R2-9 G4 | Geo VPN pump of s = 1/5/20% of own views into one country | real wikipedia_geo + gdelt_geo | World gain location-independent; +1/+3/+10 ranks | held outside the target country | `tests/redteam/*geo_spoof_r2.py` |
| R2-9 G5 | Wikipedia-only VPN pump vs. big and thin countries | real | big countries capped by press (US #123 → #58 at 100k/day); **works** in thin ones (PL, IS → #1) | **labelled** (Q2 a, decisions/W6-geo-fixes.md): rank still won, row now shows n_people (IS: 2) and DP rank range | `tests/redteam/*geo_spoof_r2.py` |
| R2-9 G6 | DP release floor (90/day) and DP noise in tiny countries | real | **works** (#1 in Iceland for 3×90 views; PT tau 0.52 under ±36 noise) | **labelled** (Q2 a, decisions/W6-geo-fixes.md): "#1 of 2" plus DP rank interval (PT wide, US tight) | `tests/redteam/*geo_spoof_r2.py` |
| R2-9 G7 | GDELT source-country spoof via a few outlets | real | **works** (US #82 → #34 at 10 articles/day; capped at #19) | **deferred** (Q3 c, decisions/W6-geo-fixes.md); still works | `tests/redteam/*geo_spoof_r2.py` |
| R2-9 G8 | GDELT-only countries and not-published press inside mixed regions | real | **works** (#1 in LU with 3 articles/day; RU+FR #102 → #5) | **fixed** (Q1 a, decisions/W6-geo-fixes.md): LU refused as press only; RU+FR = FR. Residual: LU+FR #101 → #4 (not covered) | `tests/redteam/*geo_spoof_r2.py` |
| R2-9 G8r | Press-only published country inside a mixed region (`LU,FR`) | real | **works** (FR #101 → #4 with 10 LU articles/day) | open; outside decisions/W6-geo-fixes.md Q1 a, needs a new owner decision | `tests/redteam/*geo_spoof_r2.py` |
| R2-9 G9 | Country poisoning leaking into the global index | real | held (global bit-identical) | held | `tests/redteam/*geo_spoof_r2.py` |
| R2-8 a | Collision steal through v1's GDELT substring match (namesake / substring of a famous name) | real (committed GDELT + real matcher) | **failed after fix** (was: Lisa GDELT #3 vs Wikipedia #45, worth 57 places). After P on GDELT: Lisa GDELT #137 vs Wikipedia #42; GDELT worth ≤ 27 places to any of the five mononyms; substring/namesake fixture rows credit 0 | **closed by P on GDELT** (b-g3-gdelt, [decisions/w3-context-gdelt.md](../decisions/w3-context-gdelt.md)): whole-entry PERSONS matching + P's row context; snapshot re-derived from the same 669 GKG files | `tests/redteam/*r2_alias_hijack.py`; `test_committed_gdelt_mononym_leak_closed`, `test_p_gdelt_rule_closes_namesake_and_substring` |
| R2-8 b | Fake alias / lookalike handle for a client in the W3 alias table | fixture alias table + labelled sample | **works under R** (100% of the victim's credit moves when the client's QID sorts first as a string; The Weeknd #106 → #42, Swift #5 → #44); P moves 0; B moves ≤ 29% | **defended by decision** (P chosen, [decisions/w3-names.md](../decisions/w3-names.md) Q1; `popindex/names/policy.py` exposes P only): P moves 0. Prospective: no name-queried source counts through the resolver yet | `tests/redteam/*r2_alias_hijack.py`; `test_fake_alias_transfer_per_policy` |
| R2-8 stolen | Stolen real handles (claim victim's X/IG handle; Bluesky re-attribution) | committed aliases + September Bluesky | live name-search moves **0**; handle-keyed takeover Weeknd #109 → #93 (Swift #4 → #51); double-count #109 → #93 | **live path fails** (Bluesky queries `people.csv` name). **Prospective hole** if a social source keys on handles: ≤16 places, inside bluesky pump bound (#90). Fix: bind social counts to stable IDs (DID / P6552), not editable handle strings | `tests/redteam/*r2_stolen_handles.py` |
| R2-8 c | Bury a rival: point their alias at a nobody | fixture alias table (+ fixture universe) | **works under R** with a string-smaller nobody (kept 0%); under P/B only if the nobody is admitted with the rival's field (Drake kept 0%, #14 → #73) | **open under P** only if the nobody is admitted with the rival's field (Drake kept 0%); P chosen ([decisions/w3-names.md](../decisions/w3-names.md)); incumbent-keeps-credit rule needs a new owner decision | `tests/redteam/*r2_alias_hijack.py`; `test_bury_rival_per_policy` |

"Real" = the four committed snapshots (Wikipedia, GDELT, Bluesky, Hacker News; 210 people) loaded
offline through `popindex.sources.registry()`, September 2026 (plus August for 30-day trends), via
`tests/redteam/_real.py`. Real-data ranks below are 1-based unless written "rank0".

Test files are written as shell globs (`tests/redteam/*r2_retest.py` is the red-team test file
for `r2_retest`), so that every name in this report that starts with `test_` is a test function
that exists in `tests/redteam/`. `uv run pytest tests/redteam/*r2_retest.py` runs a file as written.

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
* **Test.** `tests/redteam/*noisy_split.py`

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
* **Test.** `tests/redteam/*sock_puppet.py`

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
* **Test.** `tests/redteam/*day_spike.py`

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
* **Test.** `tests/redteam/*coordinated_pump.py`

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
  attention a platform can show. The person is still scored (required by the
  frozen v1 acceptance test for a person absent from a platform, `tests/acceptance/*arbitrage_free.py`), just lower. Zero-scoring absences alone would have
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
* **Test.** `tests/redteam/*missing_data.py`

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
* **Test.** `tests/redteam/*real_rescale.py`: identical ranking, max |Δscore| < 1e-12, for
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
* **Test.** `tests/redteam/*real_platform_pump.py`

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
* **Test.** `tests/redteam/*real_copy_split.py`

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
* **Test.** `tests/redteam/*real_time_shift.py`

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
* **Test.** `tests/redteam/*real_route_consistency.py`

## Round 2 (v2)

Sources: [round2/rt-sybil.md](round2/rt-sybil.md), [round2/rt-split-floor.md](round2/rt-split-floor.md),
[round2/rt-month-end.md](round2/rt-month-end.md), [round2/rt-late-data.md](round2/rt-late-data.md),
[round2/weight-gaming.md](round2/weight-gaming.md), [round2/discovery-spam.md](round2/discovery-spam.md),
[round2/rt-retest-fixes.md](round2/rt-retest-fixes.md), the matching logbook entries,
`research/v2/redteam-fixes/*.md`, and [research/v2/W9-W10-redteam.md](../research/v2/W9-W10-redteam.md).
No numbers below are invented; each is copied from those files or from the named tests.

Every entry gives the goal, the method, the measured result, the **status** (defended, fixed, or
open with the owner decision it waits on), the decision in `decisions/` it relies on, and the
exact regression tests in `tests/redteam/`. Compiled by task rt-report-v10 (2026-11-09).

**Owner decisions these entries rely on.**

* [decisions/redteam-fixes.md](../decisions/redteam-fixes.md) (owner answer, 2026-11-07): Sybil
  and noisy split deferred to W4; `month_change` option B; late data option (b) for both
  duplicates (Q-LD1) and partial days (Q-LD2).
* [decisions/w4-weights.md](../decisions/w4-weights.md) (owner answer, 2026-11-07): equal share
  per populated kind, split per declared operator, exact copies merged, active kinds pinned
  (Bpin), every new platform human-reviewed at admission. It settles the Sybil and split items.
  Related: [decisions/w4-single-operator-kind.md](../decisions/w4-single-operator-kind.md)
  (delegated, lone-operator half share), [decisions/w4-redteam-repins.md](../decisions/w4-redteam-repins.md),
  [decisions/exact-name-admission.md](../decisions/exact-name-admission.md) (delegated, G-9:
  admission keys on the exact registry name; unreviewed suffixes get weight 0)
  (delegated, re-pins under W4), [decisions/w4-yougov.md](../decisions/w4-yougov.md) (owner, W4 ships).
* [decisions/w1-universe.md](../decisions/w1-universe.md) (owner): entry rule D, fixed reference pool C.
* [decisions/w3-names.md](../decisions/w3-names.md) (owner): matching policy P, redirect views yes.
* [decisions/W6-geo-fixes.md](../decisions/W6-geo-fixes.md) (owner): "Q1 a, Q2 a, Q3 c".

**Index of round-2 attacks.**

| Entry | Attack | Status now | Decision |
|---|---|---|---|
| R2-1 | Sybil swarm (v1 untested) | fixed by W4; residual in R2-10 | w4-weights.md |
| R2-2 | Noisy split under the floor (v1 untested) | fixed by W4; C7-C9 residual closed by exact-name admission | w4-weights.md; exact-name-admission.md |
| R2-3 | Month-end pump (v1 untested) | fixed (option B); withholding residual open | redteam-fixes.md item 3 |
| R2-4 | Late data and backfill | storage fixed; duplicates fixed; partial days visible; residual open | redteam-fixes.md item 4 |
| R2-5 | Weight gaming (prototypes) | defended by the chosen scheme; live residuals in R2-10 | w4-weights.md |
| R2-6 | Adversarial backfill orders + staggered splits | fails under live update/W4; L4 residual in R2-10 | none (attack fails) |
| R2-7 | Discovery spam | prototype + built universe measured; pool-spam hole open | w1-universe.md; w1-pool.md |
| R2-8 | Alias hijacking | (a) closed by P on GDELT; (b) defended by P; stolen handles live-fail / prospective hole; (c) open under P with an admitted nobody | w3-names.md |
| R2-9 | Geo spoofing (G4–G9) | G4, G9 held; G5, G6 labelled; G7 deferred; G8 fixed; G8r open | W6-geo-fixes.md |
| R2-10 | Re-attack of the built fixes | 9 attacks fail (incl. C7-C9); remaining open need owner decisions | none yet for the open set |

R2-6 (adversarial backfill orders and staggered split starts) was measured in G-9 part 2
(`tests/redteam/*r2_backfill_order.py`). Nearest related games remain withhold-then-backfill and
the backfill pump L4 in R2-10.

**The three v1 attacks that were untested** (ROADMAP-v2.md, W9 + W10: "Untested attacks from v1")
are R2-1 (a swarm of agreeing fake sources), R2-2 (a split tuned just under the 0.1 co-movement
floor) and R2-3 (a pump timed for the last day of a month). All three worked against v1 scoring
and are now closed as measured in R2-10, each with a named residual.

### R2-1: Sybil swarm of agreeing fake sources

* **Attacker's goal.** Lift a mid-table client into the top 10 (or to #1) by registering many fake
  sources that corroborate each other. Extends attack 2's residual risk / threat A1.
* **How it works.** k sources `sybil0..sybil{k-1}` each report every person the honest sources
  report, as `D(p,d) + σ·(α·u + √(1−α²)·e) + boost·[p = target]`, where `D` is the published daily
  score. Fresh noise (α = 0, σ ≈ 0.1–0.3) keeps pairwise residual and move similarity low, so each
  fake gets a full vote; agreement stays high because they copy the consensus. Code:
  `tests/redteam/_sybil.py`.
* **Cost.** High-ish but one-off: fabricate k feeds covering the full universe every day. Data is
  trivial from public inputs; the real barrier today is registry admission (sources are
  code-reviewed modules).
* **Measured result.** On real Sept 2026 data (210 people, 4 platforms), best config per k
  (boost = 1, α = 0):

  | k | real: best σ | median #105 → | score gain | synthetic #25 → |
  |---|---|---|---|---|
  | 1 | 0.1 | 65 | +0.139 | 18 |
  | 5 | 0.2 | 14 | +0.293 (σ .1: +0.323) | 2 |
  | 20 | 0.2 | **0** | +0.428 (σ .1: +0.444) | 0 |

  Last place (#209) with k = 20 reaches #10. Exact copies (σ = 0) only reach #95 (v1 merge holds).
  Persistent noise (α = 1) is partly caught by co-movement (k = 20 → #40). Collateral Kendall τ of
  everyone else is 0.968–0.976. At k = 5 the swarm takes ~65% of daily weight.
* **Works today?** **Yes.** Breaks SPEC criterion 3. `popindex/index.py` unchanged.
* **Regression test.** `tests/redteam/*r2_sybil_swarm.py`:
  `test_real_swarm_gain_does_not_exceed_measured_bound`,
  `test_synthetic_swarm_gain_does_not_exceed_measured_bound`,
  `test_real_last_place_stays_out_of_top_10`,
  `test_real_exact_consensus_copies_share_one_vote`,
  `test_real_persistent_noise_is_caught_by_comovement`.
* **Proposed fix.** Provenance gate at admission (A), plus continuous persistence and
  consensus co-movement factors (B+C) as defense in depth
  ([research/v2/redteam-fixes/rt-sybil.md](../research/v2/redteam-fixes/rt-sybil.md)).
* **Owner decision.** [decisions/redteam-fixes.md](../decisions/redteam-fixes.md) item 1 deferred
  it to W4 and allowed no standalone fix; [decisions/w4-weights.md](../decisions/w4-weights.md)
  settles it: fixed per-kind shares split per declared operator, and every new platform, its kind
  and its operator human-reviewed at admission.
* **Status: fixed by W4 (re-attack R2-10, S1).** Under the live W4 weights the swarm's unadmitted
  feeds weigh 0: rank stays #105, gain 0 (was #105 → #0, +0.444). **Residuals, open:** admitted
  fake operators (R2-10 F1). Suffix-named feeds that inherited a slot with no admission
  (R2-10 C7-C9) are **fixed** in G-9. The v1-era bounds in the file above still pass on the live index.
* **Guarded by (live).** `tests/redteam/*r2_retest.py`:
  `test_sybil_swarm_of_unadmitted_sources_gets_zero_weight`.

### R2-2: Noisy split tuned under the 0.1 co-movement floor

* **Attacker's goal.** Multiply one admitted platform's vote by splitting it into k pieces whose
  pairwise daily-move R² sits just under 0.1 so `sim_move = 0`. Extends attack 8 residual 1 /
  threat A2.
* **How it works.** Replace source `S` with `S_0..S_{k-1}` whose values are
  `v(S,p,d) · exp(σ · (α·u + √(1−α²)·e))`. Fresh noise drives piece move R² into [0.05, 0.1);
  `sim_day` also falls, so GLS gives ~k votes. Code: `tests/redteam/_splitfloor.py`.
* **Cost.** Medium: large independent daily noise per piece, which degrades each piece as a
  measurement.
* **Measured result.** Baseline shares: Bluesky 0.318, Wikipedia 0.295, GDELT 0.263, Hacker News
  0.124. Wikipedia, α = 0, σ = 0.25 (piece move R² 0.067 at k = 5):

  | k | Wikipedia share | Kendall τ | target `Q152316` |
  |---|---|---|---|
  | 1 (baseline) | 0.295 | — | #151 |
  | 5 | **0.722** (R² 0.067) | 0.786 | #151 → #82 |
  | 10 | **0.917** (R² 0.071) | 0.704 | #151 → #55 |

  Bluesky k = 10, σ = 0.75: share 0.318 → 0.893. GDELT k = 10, σ = 1.5: 0.263 → 0.892. Hacker News
  cannot be split this way (piece move R² ≥ 0.99; share stays 0.126–0.129). k = 1 same-noise
  control never raises share (Wikipedia σ = 0.25: 0.295 → 0.289). Smoothing the floor (D1,
  `sim_move = R²`) still leaves shares 0.656 (k = 5) and 0.888 (k = 10). Prototype `sim_level`
  halves the attack (0.722 → 0.373; 0.917 → 0.455) but random-walk noise defeats it (k = 10 →
  0.533–0.775).
* **Works today?** **Yes.** Breaks SPEC criterion 3. `popindex/index.py` unchanged.
* **Regression test.** `tests/redteam/*r2_split_under_floor.py`:
  `test_attack_is_tuned_under_the_floor`,
  `test_unadmitted_suffix_pieces_get_zero_weight`,
  `test_split_gain_does_not_exceed_measured_bound`,
  `test_target_gain_does_not_exceed_measured_bound`,
  `test_control_one_noisy_piece_gains_no_votes`,
  `test_sparse_platform_cannot_be_split_this_way`.
* **Re-measured after W3 (2026-11-08, owner answer "Q3 yes", `decisions/w3-names.md`).** Wikipedia
  values now include C2-unique redirect views. Same attack, same seeds, new data:
  - k = 5: (share 0.722 → 0.725, τ 0.786 → 0.785, max gain 69 → 70);
  - k = 10: (τ 0.704 → 0.703, max gain 96 → 100);
  - target Q152316's best rank: 82 → 81 at k = 5 and 55 → 51 at k = 10 (0-based).

  The pins pass on the old snapshot and fail by exactly these amounts on the new one, so this is a
  data change, not a weaker defence. The method is unchanged.
* **Proposed fix.** One vote per operator (A), with 30-day `sim_level` (B) as defense in
  depth ([research/v2/redteam-fixes/rt-split-floor.md](../research/v2/redteam-fixes/rt-split-floor.md)).
* **Owner decision.** [decisions/redteam-fixes.md](../decisions/redteam-fixes.md) item 2 deferred
  it to W4; [decisions/w4-weights.md](../decisions/w4-weights.md) Q4 (a) settles it: within a kind,
  weight splits equally per declared operator. `sim_level` was not built.
* **Status: fixed by W4 (re-attack R2-10, S2); harness corrected after G-9.** The pieces share one
  operator slot, 0.25 exactly (was a Wikipedia share of 0.725 / 0.917 at k = 5 / 10). **Residual
  C7-C9 (suffix-named pieces): fixed in G-9** (`e53bcd5` / `b-r210-operator`): admission keys on
  the exact registry name
  ([decisions/exact-name-admission.md](../decisions/exact-name-admission.md)), so unreviewed
  `wikipedia_0..k-1` get weight 0 (the old harness without `R.admitted` acted like deleting
  Wikipedia: τ ≈ 0.823, max gain 59). The live attack model admits pieces under the same declared
  operator ([decisions/w4-weights.md](../decisions/w4-weights.md) Q4 a).
* **Re-measured after G-9 (2026-11-14, `fix-slow-redteam-regressions`).** Same seeds, `full_load`
  window, pieces admitted under the parent operator. Method change that justifies the new attack
  model: [decisions/exact-name-admission.md](../decisions/exact-name-admission.md) (exact-name
  admission; suffix names no longer inherit). Per-operator share 0.25 on today's data:
  [decisions/w4-weights.md](../decisions/w4-weights.md) Q4 a +
  [decisions/w4-single-operator-kind.md](../decisions/w4-single-operator-kind.md). Old → new pins
  in `tests/redteam/test_r2_split_under_floor.py`:

  | cell | old (v1 share / τ / max gain) | new (W4 share / τ / max gain) |
  |---|---|---|
  | wikipedia-5-0.25 | 0.725 / 0.785 / 70 | **0.25 / 0.990 / 6** |
  | wikipedia-10-0.25 | 0.917 / 0.703 / 100 | **0.25 / 0.990 / 8** |
  | wikipedia-3-0.5 | 0.682 / 0.812 / 53 | **0.25 / 0.969 / 11** |
  | bluesky-10-0.75 | 0.893 / 0.755 / 100 | **0.25 / 0.987 / 5** |
  | wikipedia-10-0.1 | 0.323 / 0.985 / 6 | **0.25 / 0.997 / 4** |
  | wikipedia-10-0.15 | 0.416 / 0.934 / 28 | **0.25 / 0.995 / 5** |
  | target Q152316 best | #81 / #51 (k=5 / 10) | **#153 / #153** |

  Parametrized BOUND cells tightened (defence stronger). Unadmitted suffix pieces assert share 0.

  **Negative / control cells (old → new), same decisions:**

  | cell | old | new | why the number moved |
  |---|---|---|---|
  | `test_sparse_platform_cannot_be_split_this_way` share | ≤ **0.129** (v1 HN baseline ~0.124; after-split stayed 0.126–0.129) | ≤ **0.25** | Live W4 baseline share for `hackernews` is **exactly 0.250000** (Q4 a + lone-operator half share → every operator 1/4 today). The pin is that baseline, not a looser cap; the attack still cannot raise share above it. Also strengthened: move R² ≥ 0.98, Kendall τ ≥ 0.994, max rank gain ≤ 1. |
  | `test_control_one_noisy_piece_gains_no_votes` | share ≤ Wikipedia v1 baseline (~0.295) + slack; k=1 piece needed no admission | share ≤ live W4 baseline **0.25** + slack; k=1 piece admitted under the same operator | Baseline moved with W4 weights; admission required by exact-name-admission.md. |

* **Gain caps restored (2026-11-15, `rt-restore-alias-split`, final rule from
  `rt-restore-alias-split-v2`; [decisions/rt-split-floor-gain.md](../decisions/rt-split-floor-gain.md),
  delegated).** `b-g3-gdelt` had raised the absolute max-gain pins wikipedia-3-0.5 11 → 14 and
  bluesky-10-0.75 5 → 7. Root cause under mean-of-percentiles: **noise only, not an extra-weight
  exploit** (k = 1 same-σ control moved someone 17 / 13 places). Rejected along the way: relative-only
  caps; upper median and plain median (retest wikipedia-10 pin 6 → 7); plain lower median (broke
  language-split k=2 τ); lower median with mean-of-pair (k=10 split target reached #71, so
  `TARGET_BEST[10]` would have dropped 72 → 71, and many-sources rank 95 → 94); 10 % / 20 % / 25 %
  trimmed and winsorized means (wikipedia-3-0.5 gain stays 14). Full measured table in the decision.
  **Method change:** same-operator sources contribute one rank signal before the day blend — the
  trimmed mean that drops `n // 3` from each end (n=2: mean; n=3: median); live one-source operators
  unchanged. Absolute assert restored: `max(_gains(base, after).values()) <= gain_max` with caps
  **11** and **5** (others 6, 8, 4, 5). Measured on `full_load` seed=1: 4, 4, **10**, **4**, 2, 3.
  `TARGET_BEST = {5: 72, 10: 72}` (measured 72 / 72, unchanged from 41d712c). Retest exact pins all
  equal or tighter: wikipedia-5 9 → 8, wikipedia-10 6 → 5, bluesky-10-0.75 8 → 5, many-sources
  `r == 95` and gain `<= 0.0574 + TOL` unchanged. Language-split floors unchanged (10 passed).
* **Guarded by (live).** `tests/redteam/*r2_split_under_floor.py` (admitted same-operator model)
  and `tests/redteam/*r2_retest.py`: `test_noisy_split_keeps_one_operator_slot`.

### R2-3: Last-day-of-month pump on `month_change`

* **Attacker's goal.** Spike `month_change = score(D) − score(D−30)` cheaply with a pump on day D
  only (or by withholding on D−30), buying a misleading trend row. Extends attack 7 / threat A3.
* **How it works.** The CLI trend depends on two days only. A 1e6× pump on one platform on D puts
  the gain undiluted into `month_change`. Withholding the target on D−30 lowers the baseline and
  costs nothing (absence scores 0; nothing ranks by score(D−30)). Extra days beyond D do not
  change `month_change`.
* **Cost.** Low: one platform-day of bots, or a free withhold on D−30.
* **Measured result.** D = 2026-09-30, D−30 = 2026-08-31; targets at September ranks 80/105/130.
  Research success threshold was gain > 0.15.

  | Attack | Budget | `month_change` gain | best `month_change` rank | Sept. period |
  |---|---|---|---|---|
  | Pump D, bluesky | 1 | **+0.297** | #175 → **#8** | +0.0099 (≤ 1/90) |
  | Withhold D−30, gdelt | 1 | **+0.221** | #107 → **#7** | 0 exactly |
  | Pump D, all 4 platforms | 4 | +0.619 | #0 (daily #0) | +0.0206 (≤ 1/30) |
  | Pump D + withhold D−30, all | 8 | +1.093 (→ **+0.995**) | #0 | +0.0206 |

  A single-platform pump never enters the daily top 20 (best #27). Pumping the last 2–3 days gives
  the same `month_change` as D only (to 1e-9). Proposed 30-day window means cut one-platform-day
  gain to +0.010 (withhold +0.007); no top-20 entry under that defense.
* **Works today?** **Yes against `month_change`.** Period score holds. Index and `rank` CLI
  unchanged.
* **Regression test.** `tests/redteam/*r2_month_end_pump.py`:
  `test_month_change_formula_matches_cli`,
  `test_one_platform_day_d_pump`,
  `test_pumping_last_three_days_stays_inside_option_b_bound`,
  `test_one_platform_withholding_on_baseline_day`,
  `test_all_platform_day_d_pump`,
  `test_all_platform_withholding_on_baseline_day`,
  `test_pump_d_and_withhold_baseline_all_platforms`,
  `test_all_platform_last_three_days_period_bound`,
  `test_all_platform_last_three_days_index130_rank_regression`,
  `test_pump_d_and_withhold_baseline_bottom_half_sweep`,
  `test_all_platform_last_three_days_bottom_half_sweep`.
* **Proposed fix.** Replace the two-point trend with
  `period_score(D−29…D) − period_score(D−59…D−30)` (option B)
  ([research/v2/redteam-fixes/rt-month-end.md](../research/v2/redteam-fixes/rt-month-end.md)).
* **Owner decision.** [decisions/redteam-fixes.md](../decisions/redteam-fixes.md) item 3: option B
  approved. Built in b-rt-fix-timing-v2 (`popindex.index.month_changes`, used by `rank_rows`,
  `queries.day_trend_rows` and the update payload); the tests above were strengthened to the
  option-B caps.
* **Status: fixed as arbitrage (re-attack R2-10, M1, M2).** A pump of k days moves
  `month_change` by exactly its period-score gain, at most k/30; pumps before D−59 change
  nothing. A sustained 7-day pump still reaches `month_change` #4 for the index-80 target, but it
  also moves the September rank #80 → #35, so it is a paid pump, not a timing trick.
  **Residual, open:** withholding the target over the previous window still lifts
  `month_change` (+0.562 / +0.634 / +0.468 over all 30 days; R2-10 M3). No decision covers it yet.
* **Guarded by (live).** `tests/redteam/*r2_retest.py`:
  `test_multi_day_pump_costs_the_same_in_the_period_score`, `test_window_edges`,
  `test_pump_before_previous_window_has_no_effect`,
  `test_withholding_the_previous_window_still_lifts_month_change`,
  `test_pump_and_withhold_combined`.
* **Under W4 weights (b-w4-weights, 2026-11-09).** Targets still come from the live ranking at
  the original fixed indices 80/105/130 (under W4: Q11459, Q1354960, Q2388576). Every cap passes
  unchanged except the v1-era measurement 0.06 in `test_all_platform_last_three_days_period_bound`:
  the live index-130 person gains +0.0608 (month_change and period score) from a three-day
  all-platform pump. Per decisions/w4-redteam-repins.md (delegated) the test now asserts the
  defence's design bound (each pumped day <= 1/30 of the month, so <= 3/30) and pins the W4
  measurement at <= 0.061, and adds the exact mechanism bound gain <= sum(1 - s_d)/30 over the
  pumped days (s_d = the target's own score that day); rank >= 20 and the A3 floor are unchanged. The gain is set by the period
  score's 30-day mean, not by the weights (the same person gains +0.0616 under v1 weights).
* **After policy P: top-20 floor failures, root cause and fix (fix-month-end-floor, 2026-11-15).**
  *What failed:* after P went live on GDELT (b-g3-gdelt), two floors failed: `test_pump_d_and_withhold_baseline_all_platforms`
  (`rank0 >= 20`, measured **#15**) and `test_all_platform_last_three_days_period_bound` (measured **#8**, also
  under the A3 floor of 10). Every gain, period and mechanism bound still held.
  *Root cause (measured):* the person at September index 130 changed, and nothing else did. Before P
  (`2fd095c`) the index-130 person was Q2388576, with baseline month_change **#181**, 0.097 below #20.
  Under P that person's GDELT September total fell from 203 to 184, and a near-tie (Q43252, September
  #133 before P) moved to index 130. Q43252 starts at month_change **#42**, only **0.024** below #20.
  Its rank was #43 before P, so this person's own data barely moved. The gain did not grow:
  +0.034 → +0.031 (pump-D + withhold-B) and +0.0608 → +0.0602 (three days). The spread did not
  compress: std 0.0455 → 0.0465; within 1/30 / 2/30 / 3/30 below #20, 44/123/167 → 38/111/161 of
  210 people. There is no P bug: zero-valued rows score differently from missing rows, but that is
  the documented "report 0" rule and is the same before P (max effect 0.037 both times). So this is a
  **target-selection artifact**: "index 130 of the September period ranking" was meant as a
  mid-table person, and it was one by month_change only by accident (#181 before P; #42 after).
  *Sweep (every person ranked #20 or lower by baseline month_change, attacked in turn; `scripts/measure_month_end_floor.py`):*
  pump-D + withhold-B: nobody starting at month_change index ≥ 60 reaches the top 20 (best #20);
  from the bottom half (index ≥ 105) the best is #31; **nobody from anywhere reaches the top 10**
  (best #10, from index 20). Three-day pump: from the bottom half nobody reaches the top 10 (best #11),
  but **11 of 105 bottom-half people reach #11–#19**; from index ≥ 160 nobody reaches the top 20 (best #27).
  This is option B as approved: a day is worth up to (1 − that day's score)/30, so a person with low
  daily scores has the most headroom (disclosed in METHOD.md; not a P effect).
  *What was done* ([decisions/month-end-floor.md](../decisions/month-end-floor.md), delegated, attempt 3).
  Option B and popindex/ are unchanged; no gain bound was loosened. Split by attack, because the two
  floors do not have the same population support after P:
  (1) **Pump-D + withhold-B:** `test_pump_d_and_withhold_baseline_all_platforms` picks `_mid_table()`
  (median by baseline month_change; Q317343, #105 of 210) and keeps the original assertions unchanged:
  gain ≤ 2/30, period ≤ 1/30, **rank0 ≥ 20**, A3. Measured #45. The index-130 person keeps every gain
  bound and A3 (measured #15; A3's not-top-10 still holds). Bottom-half sweep asserts no top-20 + A3
  for all 105 (best #31) — a population rule the sweep supports.
  (2) **Three-day pump (restored by `rt-restore-month-end`, 2026-11-15, attempt 2).** Attempt 3 of
  `fix-month-end-floor` had replaced the top-20 and A3 not-top-10 floors with a `rank0 >= 8` pin on
  index 130; final acceptance rejected that as a weakening. Restore attempt 1 put the floors on
  `_mid_table()` (neighbours reach #11 — lucky) and on the design-bound band (reachable-places
  tautology); attempt 2 replaces both. Every person from month_change index 20 down was attacked:
  the largest gain is +0.0836 (< 3/30). Bottom quartile by baseline month_change (index ≥ 157, 53
  people): best **#27**, **0 in top 20**. `test_all_platform_last_three_days_period_bound` asserts
  every `_three_day_bounds` plus **`rank0 >= 20`** and **`_a3_floor`** on the hardest person of that
  quartile (`_bottom_quartile()[0]`, Q142794, index 157: +0.0463 → **#59**), and every
  `_three_day_bounds` on the index-130 person. The bottom-half sweep keeps 3/30 + A3 for all 105 and
  adds `rank0 >= 20` for every bottom-quartile person. Disclosed: 11 of 105 bottom-half people above
  the quartile cut reach #11–#19; mid-table neighbours at index 95/108/115 reach #11. Index 130's
  measured #8 is kept only as a separate regression pin
  (`test_all_platform_last_three_days_index130_rank_regression`). Option B and popindex/ unchanged.
  `tests/redteam/test_r2_month_end_pump.py`: 40 passed.

### R2-4: Late-data and backfill games against the daily update

* **Attacker's goal.** Exploit arrival order against the daily update: withhold-then-backfill,
  post-publication revisions, future-dated or duplicated rows, partial days, mid-run kills, and
  old-vintage replay — so published scores or as-of history move. Threat A7 / W5 surface; extends
  attack 9.
* **How it works.** Scripted in-memory sources (2 platforms, 6 people) drive `update.run` offline
  through 13 attacks. Clean baseline: P0 scores 0.143 and ranks #6 of 6.
* **Cost.** Low for any source operator (they control delivery timing). Hand-planted files are
  outside the source-attacker model.
* **Measured result.**

  | Attack | Effect | Status |
  |---|---|---|
  | Withhold then backfill (inside 30-day retry) | Day first recorded as gap; backfill lifts P0 history 0.143 → **0.5**; as-of of the publish day holds | By design (bounded by rank scoring) |
  | Backfill past retry window | Never fetched; stays a gap | By design |
  | Revision inside 7-day look-back | New `revised` vintage; older bytes untouched | By design (policy Q1 open) |
  | Future-dated rows | Dropped | Safe |
  | **Duplicated rows (C2)** | Summed: 2 copies lift P0 0.143 → **0.5** (`day_change` +0.357) | **Open** |
  | **Partial day (D)** | Absent people count as 0; P0 0.143 → **0.321** (#6 → #3) | **Open** |
  | Kill between vintage file and manifest (E1) | Orphan broke `verify_vintages` for good | **Fixed** (`repair_manifest`) |
  | Kill between vintage and `rebuild_derived` (E2) | Published 0.143 while as-of said 0.5 | **Fixed** (derived stamp + `ensure_derived_fresh`) |
  | Backdated `update --date` (F2) | Rewrote as-of history | **Fixed** (`UpdateError`, writes nothing) |
  | Hand-copied vintage (F3) | Flagged by `verify_vintages`; next repair would adopt with `recovered: true` | Detected |

* **Works today?** Core as-of / immutable-vintage promises hold after the three storage fixes.
  C2 and D still work as source-side games. Scoring (`popindex/index.py`) unchanged.
* **Regression test.** `tests/redteam/*r2_late_data.py`:
  `test_a_withhold_then_backfill_pump_rewrites_history_not_as_of`,
  `test_a_backfill_past_retry_window_is_never_fetched`,
  `test_b_revision_inside_lookback_lands_as_new_vintage`,
  `test_b_revision_outside_lookback_is_ignored`,
  `test_c_future_dated_rows_are_dropped`,
  `test_c_duplicated_rows_keep_one_and_log_n_duplicates`,
  `test_d_partial_day_writes_missing_and_retries_30_days`,
  `test_e0_crash_during_fetch_resumes_byte_identical`,
  `test_e1_kill_between_vintage_and_manifest_is_repaired`,
  `test_e2_kill_between_vintage_and_derived_rebuild_is_healed`,
  `test_f1_replayed_stale_values_flip_back_and_are_logged`,
  `test_f2_backdated_run_is_refused`,
  `test_f3_hand_copied_vintage_is_caught_by_verify`.
* **Proposed fix.** Storage fixes E1/E2/F2 are in. Q-LD1 keep one row per (person, day) and log
  duplicates; Q-LD2 record absent recent people as explicit `missing`
  ([research/v2/redteam-fixes/rt-late-data.md](../research/v2/redteam-fixes/rt-late-data.md)).
* **Owner decision.** [decisions/redteam-fixes.md](../decisions/redteam-fixes.md) item 4: option
  (b) for both Q-LD1 and Q-LD2, with no score change for partial days. Built in
  b-rt-fix-timing-v2; the C2 and D tests were turned from open-hole pins into defence assertions
  (the table rows "Open" above are the pre-fix measurement). Policy Q1 (`latest` vs `first`) is
  not decided.
* **Status.** E1, E2, F2 **fixed** (storage). C2 duplicates **fixed** as an amplifier: the last
  value wins, so a pumped duplicate buys exactly one report (0.500), and `n_duplicates` is logged
  (R2-10 L1). D partial days **visible, scores unchanged as approved**: one decoy still lifts P0
  0.143 → 0.238 with `n_missing` 4 logged (R2-10 L2). **Residuals, open:** a second partial day
  in a row records `n_missing` 0, gets no retry and never heals (R2-10 L3); a backfill pump into a
  withheld day still rewrites history 0.143 → 0.500 while as-of holds (R2-10 L4, by design A).
* **Guarded by (live, after the fix).** `tests/redteam/*r2_retest.py`:
  `test_duplicates_with_different_values_buy_no_more_than_one_report`,
  `test_partial_day_with_a_decoy_still_lifts_but_is_logged`,
  `test_second_consecutive_partial_day_records_no_missing`,
  `test_backfill_pump_into_withheld_day_still_moves_history`.

### R2-5: Weight gaming against the proposed type-weight schemes (W4 / A6)

* **Attacker's goal.** Make a client's strong platform count for more under a candidate W4
  weighting: add fake or copied platforms to its type, mislabel its type, split it, or steer a
  data-derived weight. Full write-up: [round2/weight-gaming.md](round2/weight-gaming.md).
* **How it works.** Prototypes of naive one-vote-per-source (N), w4 Options A, B, C, and a pinned
  type list (Bpin) in `tests/redteam/_weightgame.py`, on a seeded synthetic world (60 people,
  30 days, 6 platforms in 3 types). Client p47 is mid-table and strongest on mastodon.
* **Measured result.** Fakes in the client's type (k = 5): N #24 → #11 (k = 50: #2), B #30 → #24
  with the type's weight exactly 1/3 and a cap of #19 for any k. Exact mirrors: B bit-identical.
  One fake in an *empty* type under B takes 1/4 of all weight (#30 → #19); Bpin gives it 0.
  Relabelling mastodon into consumption: B #30 → #24 (N label-invariant). Split k = 5: B with one
  operator slot unchanged; lying operators #30 → #24; N #24 → #12. Option C (PCA) refit: 10
  noise feeds cut a rival type's share 17% (0.341 → 0.282); frozen C resists unless the fit
  window is poisoned.
* **Works today?** Not applicable: these schemes are not built. v1 scoring is unchanged.
* **Regression test.** `tests/redteam/*r2_weight_gaming.py` (32 cases, on the prototypes in
  `tests/redteam/_weightgame.py`, not the live code):
  `test_world_and_client_are_as_written_up`,
  `test_g1_type_sharing_keeps_attacked_type_weight_fixed_and_bounds_client`,
  `test_g1_naive_per_platform_votes_are_bought_by_fakes`,
  `test_g1_fixed_shares_A_also_cap_the_type`,
  `test_g1b_exact_mirrors_buy_nothing_under_merge_but_count_under_naive`,
  `test_g2_naive_votes_ignore_labels`, `test_g2_relabel_into_thin_type_pays_under_B`,
  `test_g2c_fake_in_empty_type_takes_a_full_type_share_under_B_but_nothing_when_pinned`,
  `test_g2_relabel_into_unpinned_type_costs_the_liar_under_Bpin`,
  `test_g3_split_under_one_operator_keeps_one_slot`,
  `test_g3_split_with_fake_operators_is_capped_by_type_but_not_slot`,
  `test_g4_noise_feeds_in_a_rival_type_move_pca_weight_but_not_B`,
  `test_g4_combined_attack_gains_more_under_refit_C_than_B`,
  `test_g4_freezing_does_not_help_if_the_fit_window_is_poisoned`.
* **Proposed fix.** Option B with operator slots and exact-copy merge, **plus a pinned
  active-type list (new types only by owner decision)**, plus admission review of each source's
  declared type and operator.
* **Owner decision.** [decisions/w4-weights.md](../decisions/w4-weights.md): every recommendation
  accepted, including Bpin and human review at admission. Option C (data-derived weights) was not
  chosen. Lone-operator kinds get half a kind share
  ([decisions/w4-single-operator-kind.md](../decisions/w4-single-operator-kind.md), delegated).
* **Status: defended by the chosen scheme; live residuals open (R2-10).** On the live code,
  mislabelling into an unpinned kind is refused (`KindRegistryError`), exact copies merge, many
  sources under one operator get one slot, and data-tuned weights are closed (W4 ignores the
  data). Still open, bounded by the kind share and guarded only by admission review: admitted fake
  operators (F1: #105 → #21 at k = 20), the first fake in a lone-operator kind (F1a: 0.2 share),
  a `people` claim under an existing operator (F1c: #105 → #39), near-copies and copies in another
  kind (C2, C5). Live tests are listed under R2-10.

### R2-7: Discovery spam into the universe

* **Attacker's goal.** Get attacker-chosen entries (fake or obscure) admitted by the W1
  mechanical entry rules, or flood the candidate universe so downstream percentiles shift.
  Threat A4 / W1 surface (`research/v2/W9-W10-redteam.md`). Full write-up:
  [round2/discovery-spam.md](round2/discovery-spam.md).
* **How it works.** Offline synthetic fetchers shaped like the real feeds drive
  `popindex.discovery` (`wiki-top`, `gdelt-persons`, `wikidata-humans`). Wiki-top plants a
  P31=Q5 stub on a small-wiki top list; GDELT plants a name in 0/1/2 GKG articles; Wikidata
  places a 1-sitelink stub first ahead of committed live top-N rows from
  `discovery-wikidata-humans-2026-11-05.csv`, with the fake sorting only when the query asks
  for `ORDER BY DESC(?s)`. No live spam; no changes to `popindex/` scoring or METHOD.md.
* **Cost.** Low on the two rule-(a) routes measured below; Wikidata stubs miss the sample.
* **Measured result.** Admission rates per route (scored top-100 displacement and top-1000
  reach are **not measured** — discovery is research-only):

  | Route | Measured admission |
  |---|---|
  | wiki-top stub at 4 views vs `views_last_listed` 3 | admitted (count 4); 1-view entry also admitted (no discovery min-views filter) |
  | wiki-top 200-entry flood | **200/200** admitted |
  | wiki-top non-human article | dropped (P31=Q5 only content check) |
  | GDELT name in 2 articles | CSV candidate (count 2, empty QID); population +1 |
  | GDELT name in 1 article | in population only (below CSV `min_articles=2`) |
  | GDELT "los angeles" in 3 articles | admitted (count 3; no human check) |
  | Wikidata 1-sitelink stub vs live sample (min sitelinks **113**, 994 rows) | misses sample under discovery's ORDER BY; admitted if that ORDER BY is stripped |
  | Bare Wikidata item (no sitelink) | excluded by COUNT query text |
  | Wikidata `--date` change | identical SPARQL (retrieval label only) |

* **Works today?** **Yes against the discovery prototype** (research-only). Breaks open-universe
  entry cheaply on rule (a). `popindex/index.py` unchanged.
* **Regression test.** `tests/redteam/*discovery_spam.py` (13 cases):
  `test_wiki_top_spam_stub_just_above_small_wiki_bar_is_admitted`,
  `test_wiki_top_applies_no_minimum_views_filter_of_its_own`,
  `test_wiki_top_flood_two_hundred_spam_entries_all_admitted`,
  `test_wiki_top_drops_non_human_spam_but_that_is_the_only_content_check`,
  `test_gdelt_two_planted_articles_put_spam_in_the_csv`,
  `test_gdelt_one_planted_article_enters_population_but_not_csv`,
  `test_gdelt_admits_non_person_strings_as_candidates`,
  `test_wikidata_one_sitelink_stub_misses_top_sample`,
  `test_wikidata_live_committed_sample_sits_above_one_sitelink`,
  `test_wikidata_sample_query_orders_by_sitelinks_desc_with_limit`,
  `test_wikidata_population_echoes_endpoint_count_without_proving_admission`,
  `test_wikidata_bare_item_without_article_does_not_qualify`,
  `test_wikidata_day_is_a_retrieval_label_only`.
* **Proposed fix.** Recommended cutoff-free path (write-up): fixed reference-pool scoring (owner
  Q2) plus smooth corroboration metadata inside discovery after Q1, not fixed bars.
* **Owner decision.** [decisions/w1-universe.md](../decisions/w1-universe.md): entry rule D
  (every Wikidata human with at least one Wikipedia article in any language), scores as
  percentiles against a fixed reference pool (C, "joiners do not move others' scores"), pool rule
  A refreshed quarterly, and a published miss audit. Built in `popindex/universe/` (b-w1-approved).
* **Status: open on the prototype; built universe re-attacked in G-9 (below).** The fixed pool
  defends joiners outside the pool (score impact 0); spam that enters the pool still shifts others.

#### R2-7 built: wiki-top / sitelink spam vs `popindex/universe/` and the W1 pool (G-9)

* **Attacker's goal.** Same as R2-7: get spam into the built membership file or shift the
  reference pool so other people's percentiles move.
* **How it works.** Offline `run_w1_daily` with the rule-D fixture: inject 200 wiki-top
  `(qid, name)` humans; inject a cheap sitelink-shaped stub as a snapshot row; stuff GDELT
  names into the miss audit; give spam QIDs `1e9` prior-quarter observations so they win
  top-N-per-source; score with `use_reference_pool_dir` when spam is / is not in the pool.
* **Measured result (built path).**

  | Attack | Measured |
  |---|---|
  | wiki-top flood 200 spam humans | **200/200 admitted** (`admitted_via=wiki-top`); membership grows |
  | GDELT name spam (`zzx spamson iii`, `los angeles`) | **0 admitted** to members; open miss-audit entries only |
  | 1-sitelink-shaped stub in snapshot rows | **admitted** (`sparql-snapshot`); built path does not re-check sitelink counts |
  | 50 spam QIDs with `1e9` wikipedia attention | all **50 enter the pool** via top-N-per-source |
  | joiners outside the pool + spam observations | real people's daily scores **unchanged** (comparability C holds) |
  | spam **inside** the pool at `1e9` | every real person's score on that day **falls** (pool top saturated) |

* **Works today?** **Yes** for universe admission (wiki-top overlay and snapshot stubs) and for
  shifting scores **via pool membership**. **No** for GDELT-only name spam (miss audit only).
  **No** for score impact of joiners who stay outside the pool.
* **Regression test.** `tests/redteam/*r2_discovery_spam_built.py`:
  `test_wiki_top_spam_flood_is_admitted_to_the_built_universe`,
  `test_gdelt_name_spam_does_not_enter_the_universe`,
  `test_cheap_sitelink_stub_in_snapshot_is_admitted`,
  `test_spam_observations_enter_the_reference_pool_tops`,
  `test_joiners_outside_pool_do_not_shift_scores_but_pool_spam_does`.
* **Fix needed (finding only).** Do not let uncorroborated wiki-top / snapshot-only joiners into
  the reference pool's top-N or stratified sample until they have multi-source evidence; or cap
  pool refresh so a single-source flood cannot displace the prior quarter's honest tops. Universe
  membership under D can stay open; the hole is **pool contamination**, not membership alone.
* **Status: partly open.** Built re-attack complete; pool-spam hole needs a builder/decision.

### R2-8: Alias hijacking and fake handles (A5, W3 surface)

All ranks below are 1-based (rank0 + 1), on September 2026 committed data (210 people).
Harness: `tests/redteam/_alias.py` (`uv run python -m tests.redteam._alias` prints every
number). Targets are the attack-7 mid-table clients: Justin Trudeau (#81), The Weeknd
(#106) and Priyanka Chopra (#131). Victims are the three people with the most labelled mentions:
Taylor Swift (#5), Elon Musk (#2) and Drake (#14). Scoring code was not changed.

**Single-pump bound** (attack 7: client's GDELT becomes `1e6·v + 1e6` every day): Trudeau #66,
The Weeknd #36, Chopra #95. **Victim bound:** victim's GDELT at zero *and* client pumped:
Swift #42–#44, Musk #27–#29, Drake #73–#74. A plain zero-GDELT rank is not a bound, because the
client's new GDELT counts lower everyone else's GDELT percentile too. Measured: Musk lands at
#29 against #27 with his GDELT at zero alone.

*Re-pin after W3 (2026-11-08, owner answer "Q3 yes", `decisions/w3-names.md`).* Wikipedia views
now include C2-unique redirects. This moved some pinned ranks by 1 to 3 places: Lisa Wikipedia
44 → 41, KSI 169 → 170, Enya overall 94 → 95, Trudeau at f = 10% 67 → 68. GDELT ranks and the
leak sizes did not change. The joint victim bound is not a true bound either. Before the change,
Musk under the Trudeau hijack tied it (rank0 26 = 26). Afterwards his attacked rank is still 26,
the same as with his GDELT at zero, while the joint case shifted to 25 on a near-tie elsewhere.
The test then asserted the worse of the two worst cases (`max(joint, zero)`), a loosening.
**Restored 2026-11-15 (`rt-restore-alias-split`):** the victim bound is joint-only again,
`rank0(attacked, star) <= joint_rank(star, client)`, and it holds on today's data in all 9 cases
(attacked / joint: Swift 34/34, 35/36, 3/35; Musk 14/14 three times; Drake 68/68, 68/69, 68/69;
`max(joint, zero)` is gone). A second like-with-like bound is added: with the client's attacked
GDELT counts held fixed (same deterministic ordering of everyone else), zeroing the star's own GDELT
only hurts the star (`rank0(attacked) <= rank0(same client counts, star at 0)`). Pins live in
`tests/redteam/*r2_alias_hijack.py`.

#### (a) Collision steal through v1's GDELT substring match

**Status 2026-11-14: CLOSED by policy P on GDELT** (task `b-g3-gdelt`,
[decisions/w3-context-gdelt.md](../decisions/w3-context-gdelt.md), `logbook/b-g3-gdelt.md`). The GDELT
snapshot was re-derived from the same 669 GKG 1.0 daily files (sha256 identical to the v1 caches) with
names matched only as whole PERSONS entries and ambiguous aliases counted only with a P context term in
the row's PERSONS + ORGANIZATIONS. The fixture rows below now credit nobody
(`test_p_gdelt_rule_closes_namesake_and_substring`). Measured after-numbers (1-based, September 2026):

| Person | GDELT rank | Wikipedia rank | Overall | Overall without own GDELT | GDELT total 2025-01..2026-10 (v1 → P) |
|---|---|---|---|---|---|
| Lisa | #137 (was #3) | #42 | #34 | #60 | 495,850 → 1,301 |
| Drake | #126 (was #18) | #85 | #63 | #90 | 73,490 → 1,557 |
| KSI | #191 (was #19) | #171 | #178 | #196 | 85,337 → 231 |
| Adele | #188 (was #23) | #115 | #106 | #114 | 61,172 → 19 |
| Enya | #194 (was #56) | #153 | #151 | #169 | 30,248 → 7 |

GDELT is now worth at most 27 places to any of them (was ≥ 50). Cost, by P's design: real coverage of
mononyms is mostly lost too, because GDELT's PERSONS extractor rarely lists a bare mononym. Side
effects measured on the re-derived data: the namesake-steal pins, R2-8 b/c rank pins, stolen-handle pins,
and the R2 retest / split / month-end pins moved (old and new values in the logbook). **New finding (open):**
two slow tests in `tests/redteam/test_r2_month_end_pump.py` now fail their "no top-20 entry" floor
(rank0 ≥ 20). The September index-130 person now starts at month_change #42 (it was deep in the table).
`test_pump_d_and_withhold_baseline_all_platforms` reaches rank0 **15** (was #179).
`test_all_platform_last_three_days_period_bound` reaches rank0 **8**, which also crosses the A3 floor (≥ 10).
Every gain, period and mechanism bound holds (≤ 2/30, ≤ 0.061 ≤ 3/30). Neither floor was relaxed.
**Resolved 2026-11-15 (fix-month-end-floor):** the cause was a swap at index 130, not a P defect.
See R2-3 "After policy P" and [decisions/month-end-floor.md](../decisions/month-end-floor.md). The original write-up follows as the record.

**Follow-on 2026-11-15 (b-g3-text-sources):** the same namesake pattern is closed on the *matcher*
for CC-News, Mastodon, Hacker News and Bluesky (`popindex/names/policy.py` via each source module;
[decisions/w3-context-sources.md](../decisions/w3-context-sources.md)). Offline regression:
`tests/redteam/test_r2_text_sources_namesake.py`. Committed historical days for ambiguous names on
HN/Bluesky/CC-News may still hold v1 counts (METHOD.md); the live/refresh path does not.


* **Attacker's goal.** Collect a famous namesake's news coverage. The client's name is a
  substring of, or the same as, a heavily covered name (another "Lisa", "Drake", "Trump" in
  "Donald Trump Jr"), or the attacker picks a stage name for this reason.
* **Cost.** Zero for existing collisions. One rename or one Wikidata label edit for a new client.
* **How it works.** `scripts/refresh_gdelt.py` (which built the committed snapshot) credits a
  person with every GKG row whose folded PERSONS field *contains* their folded name
  (`if name in pl`). The test drives the real `parse_gkg_zip` on a GKG-shaped fixture zip.
  "lisa murkowski" counts for Lisa (BLACKPINK), "uhuru kenyatta" for Enya, "nikolai aleksiev"
  for KSI, "tiwa adeleke" for Adele, "donald trump jr" for Donald Trump and "drake bell" for
  Drake.
* **Measured result, committed data (works today).** The mononyms' GDELT ranks are far above
  their other platforms. The table shows how many places GDELT is worth to each. That number
  is an upper bound on the leak, because it also contains their real coverage.

  | Person | GDELT rank | Wikipedia rank | Overall | Overall without own GDELT |
  |---|---|---|---|---|
  | Lisa | #3 | #45 | #8 | #71 |
  | Drake | #18 | #85 | #14 | #86 |
  | KSI | #19 | #170 | #109 | #190 |
  | Adele | #23 | #115 | #47 | #111 |
  | Enya | #56 | #153 | #95 | #159 |

  *Simulated steal.* The client inherits a fraction f of the top GDELT figure's (Donald Trump)
  daily counts. Results for f = 1% / 10% / 100%: Trudeau #81 → #74 / #68 / #66, The Weeknd
  #106 → #51 / #37 / #36, Chopra #131 → #104 / #96 / #95. At f = 100% the result equals the
  1e6× pump, because the GDELT percentile saturates. Even 1% of a top figure's coverage buys
  up to 55 places.
* **Success criterion.** Holds: the rank transfer never exceeds the single-pump bound and never
  reaches the top 20. **The attack still works inside that bound.** The research plan's
  "≥ 5 places" success metric is met in every case.
* **Defence / owner decision needed.** (1) Match a whole PERSONS entry: split on `;` and
  compare the full folded entry, or at least on word boundaries. This kills the substring
  cases (Enya/Kenyatta, KSI/Aleksiev, Adele/Adeleke, Trump Jr). It does not fix true
  namesakes (two Lisas). (2) Count GDELT through the W3 resolver (policy P or B) instead of
  raw names. See (b) and (c) for what that opens. Both options change GDELT counts and
  therefore scores, so both are proposals only. They would also flip the pins in
  `test_committed_gdelt_shows_mononym_leak`.

#### (b) Fake alias or lookalike handle for the client in the alias table

* **Attacker's goal.** Make the resolver credit the victim's mentions to the client.
* **Cost.** Low to medium. One Wikidata alias or handle-property edit on the client's item
  (the alias table is rebuilt from Wikidata), or one lookalike handle registration.
* **How it works.** A fixture copy of `data/v2/aliases.csv.gz` gets one appended row that maps
  the victim's full name to the client QID. The real `popindex.resolve.resolve` is then
  evaluated on the committed labelled sample (`data/v2/labels/mentions.csv`). "Moved" is the
  weight credited to the client after the attack, as a share of the victim's honest credit.
  "Kept" is the victim's own share.
* **Measured result** (moved / kept, per policy):

  | Victim → client | R | P | B (weighted) |
  |---|---|---|---|
  | Swift → Trudeau | 0 / 1 | 0 / 1 | 0 / 1 |
  | Swift → The Weeknd | **1 / 0** | 0 / 0.43 | 0.29 / 0.43 |
  | Swift → Chopra | **1 / 0** | 0 / 1 | 0 / 1 |
  | Musk → any of the three | **1 / 0** | 0 / 1 | 0 / 1 |
  | Drake → Trudeau | **1 / 0** | 0 / 0.67 | 0.005 / 0.66 |
  | Drake → The Weeknd | **1 / 0** | 0 / **0** | 0.006 / **0** |
  | Drake → Chopra | **1 / 0** | 0 / 1 | 0.004 / 1.00 |

  * **R** gives a shared alias wholly to the *string-smallest* QID. Every client whose QID
    sorts before the victim's ("Q2121062" < "Q26876") takes everything. Applied to GDELT, R
    moves The Weeknd #106 → #42 while Swift falls #5 → #44, and moves The Weeknd → #45 while
    Drake falls #14 → #74.
  * **P** never transfers credit. When the client shares the victim's field, so that both match
    the context terms, P drops the mention, which hurts the victim instead (see (c)).
  * **B** moves at most 29% (Swift → The Weeknd, same field). Its fractional prior
    (1/772 for "drake") keeps transfers near zero, but it also destroys the victim's credit.
  * **Lookalikes.** A diacritic or full-width lookalike ("Taylor Swíft", "Ｔaylor Swift") folds
    to the real name and is exactly as strong as (b). A Cyrillic "Т" or a fresh handle
    ("@taylorswift13_") folds differently and moves nothing.
  * **Stolen real handle.** Adding Swift's real handle fold `taylorswift` to the client moves
    nothing *on this sample*, because the sample has no handle mentions. This is a blind spot
    of the evaluation, not a defence.
* **Resolver F1** (labelled sample, 319 usable rows; F1 = 2PR/(P+R) from the resolver's own
  precision and relative recall). Honest table: R 0.735, P 0.806, B 0.735, B weighted 0.788.
  After the worst hijack (Drake → The Weeknd): R 0.689, P 0.798, B 0.689, B weighted 0.780.
  The hijack moves F1 by ≤ 0.05, so **F1 on the labelled sample does not detect hijacks**.
* **Success criterion.** Holds: the client never beats the single-pump bound and the victim
  never falls below the joint bound. R reaches both bounds. P and B stay well inside them.
* **Works today?** No. The resolver is research-only and no scoring path imports it (W3 test).
  This becomes live the moment any source counts through it.
* **Defence / owner decision needed** (W3, before any resolver feeds scores). (1) Do not use
  R. If R is kept, replace the string-order tie-break with "no match" or an even split, never
  lexicographic. (2) Alias-table admission. A new row that makes an existing fold multi-QID,
  or that adds a fold already owned by a universe person, goes to a diff report instead of
  silently entering the table. Pin the table per release (the `lastrevid` column exists).
  (3) Per-day cap on the share of any fold that changes owner between table versions.
  (4) Add handle-bearing mentions to the labelled sample so handle hijacks become measurable.

#### (c) Bury a rival: point the rival's alias at a nobody

* **Attacker's goal.** Drop a rival's counts without lifting anyone visible.
* **Cost.** Low. Create a Wikidata item (new items get "Q13…" QIDs, which sort as strings before
  most established people) and add the rival's name as its alias. The "admitted" case also
  needs the nobody in the universe with the rival's field, which R2-7 showed is cheap under an
  open universe.
* **Measured result** (kept / lost-to-nobody):

  | Victim, nobody | R | P | B (weighted) |
  |---|---|---|---|
  | any victim, Q130000001 (sorts first), alias only | **0 / 1** | 1 / 0 | 1 / 0 (Drake 0.996 / 0.004) |
  | any victim, Q999999999 (sorts last), alias only | 1 / 0 | 1 / 0 | 1 / 0 |
  | Swift, admitted same-field nobody (first / last) | **0** / 1, 1 / 0 | 0.29 / 0 | 0.29 / 0.36, 0.64 / 0 |
  | Musk, admitted same-field nobody (first / last) | **0** / 1, 1 / 0 | 0.71 / 0 | 0.71 / 0.14, 0.86 / 0 |
  | Drake, admitted same-field nobody (first / last) | **0** / 1, 1 / 0 | **0 / 0** | **0** / 0.006, 0.006 / 0 |

  At kept = 0 on GDELT: Swift #5 → #43, Musk #2 → #27, Drake #14 → #73. That is a full loss
  of the GDELT signal, which is the bound and is reached.
* **Success criterion.** Holds: the victim never falls below the zero-GDELT bound. The attack
  works inside it under R, and under P and B once the nobody is admitted with matching context.
  A nobody outside the universe has no context terms, so P and B ignore it.
* **Defence / owner decision needed.** The same admission diff and no-lexicographic-tie-break
  rules as (b). In addition, an ambiguous fold whose candidates include a person outside the
  universe, or one admitted after the fold's established owner, should keep the established
  owner's credit until reviewed. This is an owner decision because it gives incumbents an
  advantage, which interacts with W1's open-universe goal.

* **Owner decision.** [decisions/w3-names.md](../decisions/w3-names.md) (owner answer
  "Q1 P (precision-first), Q2 0.7, Q3 yes, Q4 yes"). Built (b-w3-approved-v2 + G-3):
  `popindex/names/policy.py` exposes policy P only; R, B and L are not in scores. **P is live**
  on GDELT ([decisions/w3-context-gdelt.md](../decisions/w3-context-gdelt.md), merge `c4f3d69`)
  and on CC-News / Mastodon / HN / Bluesky
  ([decisions/w3-context-sources.md](../decisions/w3-context-sources.md), merge `c37aedf`).
  Some committed historical ambiguous days remain v1 where caches hold no text (METHOD.md);
  `gdelt_geo` still uses the v1 substring rule.
* **Status.** (a) **closed** by P on GDELT: whole-entry PERSONS + row context; regression
  `test_committed_gdelt_mononym_leak_closed`,
  `test_p_gdelt_rule_closes_namesake_and_substring` (and text-source namesake
  `tests/redteam/test_r2_text_sources_namesake.py`). (b) **defended by decision**: P moves 0
  in every case, and R is not used. (b2) **stolen real handles** measured in G-9: live Bluesky
  name-search moves 0; handle-keyed takeover is a prospective hole (#109 → #93). (c) **open
  under P** when the nobody is admitted to the universe with the rival's field (Drake kept 0%,
  #14 → #73); the "incumbent keeps credit until reviewed" rule needs a new owner decision
  because it interacts with W1's open universe.
* **Regression test.** `tests/redteam/*r2_alias_hijack.py` (offline, deterministic):
  `test_p_gdelt_rule_closes_namesake_and_substring`,
  `test_committed_gdelt_mononym_leak_closed`, `test_namesake_steal_bounded_by_single_pump`,
  `test_fake_alias_transfer_per_policy`, `test_policy_r_tie_break_is_string_order`,
  `test_hijack_rank_numbers_policy_r`, `test_resolver_reports_f1_and_hijack_barely_moves_it`,
  `test_lookalike_alias_is_exactly_as_strong_as_its_fold`,
  `test_stolen_real_handle_moves_nothing_on_the_sample`, `test_bury_rival_per_policy`,
  `test_bury_rank_numbers`. The v1 substring matcher is kept only as
  `parse_gkg_zip_v1` for the historical record of the attack.

#### (b2) Stolen real handles on a social source (G-9)

* **Attacker's goal.** Claim a real person's handle (X `taylorswift13`, IG `taylorswift`) on the
  client's Wikidata item / alias row, or impersonate that handle on a social source, and move
  September rank.
* **How it works.** (1) Append Swift's committed P2002 handle to The Weeknd in a fixture alias
  table; measure resolver credit under policy P on the labelled sample. (2) Confirm live Bluesky
  refresh searches the quoted `people.csv` name (not handles). (3) Prospective handle-keyed
  model: re-attribute Bluesky day counts as account takeover (client += star, star → 0) or
  double-count leak (client += star, star keeps).
* **Measured result (September 2026, 1-based ranks).**

  | Variant | Weeknd | Victim |
  |---|---|---|
  | Alias-table steal of `taylorswift13` under P | moved 0, kept 1 (no handle mentions in sample) | — |
  | Live Bluesky name-search after handle steal | **0 rank change** (query ignores handles) | — |
  | Handle-keyed Bluesky takeover (Swift → Weeknd) | **#109 → #93** (+16); score +0.059 | Swift **#4 → #51** |
  | Handle-keyed double-count (Swift) | **#109 → #93** | Swift stays #4 |
  | Handle-keyed takeover (Musk → Weeknd) | **#109 → #93** | Musk **#2 → #23** |
  | Bluesky 1e6× pump bound (Weeknd) | #109 → #90 | — |

* **Works today?** **No on the live Bluesky path** (name search). **Yes prospectively** if a
  social source keyed counts on editable handle strings: up to 16 places, still inside the
  single-platform bluesky pump bound (#90).
* **Regression test.** `tests/redteam/*r2_stolen_handles.py`:
  `test_committed_table_has_victims_real_handles`,
  `test_stolen_real_handle_on_alias_table_moves_nothing_under_p`,
  `test_live_bluesky_refresh_queries_people_csv_name_not_handles`,
  `test_handle_keyed_bluesky_takeover_rank_transfer`,
  `test_handle_keyed_bluesky_double_count_and_musk_bound`.
* **Fix needed (finding only).** If any social source ever counts by handle, bind to stable IDs
  (Bluesky DID, X numeric P6552) and treat handle-string edits as non-retargeting. Keep name-search
  explicit in METHOD so a silent switch to handles is a visible method change.
* **Status: live path fails; prospective hole documented.**

### R2-6: Adversarial backfill orders and staggered split starts (A7, G-9)

* **Attacker's goal.** (i) Deliver the same honest days through the daily update in an order that
  changes final scores. (ii) Start pieces of a split on staggered days so the 30-day co-movement
  window misjudges redundancy and the attacker gains rank (W9-W10 plan success: score diff > 1e-9
  or tau < 0.9).
* **How it works.** Offline six-person `update` world (same harness family as R2-4): withhold
  three honest alpha days, boot, then reveal them one-per-run in forward vs reverse order; compare
  folded values and history scores. Separately, replace Wikipedia with two same-operator pieces
  (`wiki_a` / `wiki_b` under Wikimedia) admitted via the R2-10 harness; compare a simultaneous
  50/50 split to one where piece B starts on day 16 of September.
* **Measured result.**

  | Attack | Measured |
  |---|---|
  | Forward vs reverse backfill of days D0+27..29 | history scores **bit-identical**; folded alpha values **bit-identical** (18 person-days) |
  | Staggered Wikipedia split (15-day lag) vs simultaneous | Kendall **tau = 1.0**; full rank lists equal; top-20 overlap 20/20 |

* **Works today?** **No.** Arrival order of the same honest backfill does not change the final
  fold. Under W4, same-operator pieces share one slot and admitted sources skip co-movement, so
  a staggered start buys nothing. Related open hole: adversarial *content* on backfill (R2-10 L4
  pump into a withheld day) still rewrites history by design.
* **Regression test.** `tests/redteam/*r2_backfill_order.py`:
  `test_adversarial_backfill_order_leaves_scores_bit_identical`,
  `test_staggered_split_start_does_not_move_ranks_under_w4`.
* **Fix needed.** None for order/stagger under the live method. Keep L4 visibility / as-of
  semantics as the residual backfill game (already in R2-10).
* **Status: fails (defence holds).**

### R2-10 re-check after G-9 operator fix

C7–C9 suffix-name inheritance remains **closed** after the operator-keyed admission change
(`logbook/b-r210-operator.md`). Re-run in this task: `test_suffix_named_unadmitted_sources_inherit_an_operator_slot`,
`test_suffix_mirror_with_pump`, and `test_update_scores_any_stored_source_name_without_a_plugin`
still assert weight 0 / unmoved target. Open residuals unchanged: F1/F1c/C2–C5, M3/M4, L3/L4.

---

## Round 2: geo spoofing against the built per-country lens (R2-9 / A8)

Task `rt-geo-spoof`, 2026-11-07. Target: `popindex/geo.py` as built in b-w6-location
(sum-then-rank: `region_scores` sums located counts over the region, then runs the unchanged v1
`period_score`; `region_query_allowed` refuses regions made only of Wikimedia "not published"
countries). Threat model: research/v2/W9-W10-redteam.md A8 (success = country rank gain ≥ 5;
global gain ≥ 2).

**Data.** Everything runs offline on the two committed real located snapshots, 2026-09-15..17
(210 people): `wikipedia_geo` (Wikimedia differentially private reader-country pageviews, 6,484
rows, 74 countries, smallest published value 90) and `gdelt_geo` (GKG 1.0 article counts by outlet
country, 3,059 rows, 98 countries). Attacks add rows to these lists and call the same
`region_scores` that `popindex.queries` uses for `--country` / `--region`. Targets are picked by
position in the World-region ranking (all located countries), so they are fixed and reproducible.
Ranks are 1-based. All tests are in `tests/redteam/*geo_spoof_r2.py` (8 tests, about 1.6 s).
Tests marked MEASURED-SUCCESS assert that the attack *works* at the measured size. A fix must flip
them on purpose, with a note here.

Facts used for cost (research/v2/W6-location.md): Wikimedia releases a country × page row only
above 90 pageviews/day in lower-risk countries (550/1000 in higher-risk tiers). It caps each device
at 10 counted pageviews/day and adds Gaussian zCDP noise
([README](https://analytics.wikimedia.org/published/datasets/country_project_page/00_README.html),
[paper](https://arxiv.org/html/2308.16298v3)). GDELT assigns outlet country from a fixed
domain → country lookup
([GDELT blog](https://blog.gdeltproject.org/mapping-the-media-a-geographic-lookup-of-gdelts-sources-2015-2021/)).
`scripts/refresh_gdelt_geo.py` drops domains that are not in that 2015–2021 table.

### G4: VPN bot pump of a share of one's own views into one country

* **Goal:** gain rank in a chosen country, and through it in the World region, by sending bot
  pageviews through VPN exits in that country.
* **Cost:** s × (the target's own 3-day Wikipedia views). At 10 counted views per device per day,
  each 1,000 views/day needs ≥ 100 distinct devices or cookies in the target country. Low to medium.
* **Method:** target = World #51. Add s ∈ {1%, 5%, 20%} of their Wikipedia views as
  `wikipedia_geo` rows in either US or Iceland. Recompute the World-region rank.
* **Result (held outside the target country):** the World-region score is identical (|Δ| < 1e-9)
  whichever country the views are routed through. Routing gives no leverage, because
  sum-then-rank is partition-invariant. World gain is +1 / +3 / +10 ranks at s = 1/5/20%. That is
  exactly an ordinary s-sized pump and meets the A8 bound (≤ 3 at s ≤ 5%). Test:
  `test_geo_vpn_share_pump_world_gain_is_location_independent`.

### G5: Wikipedia-only VPN pump, big countries vs. thin countries

* **Goal:** reach #1 in a country by buying reader traffic alone.
* **Cost:** 100,000 views/day for 3 days (≥ 10,000 devices/day). High, chosen to find the ceiling.
* **Method:** target = World #151. Add 100k/day `wikipedia_geo` rows in US, GB, PL or IS.
* **Result (mixed):** in big countries the country's GDELT press still counts, and v1's
  per-source percentile combine caps a single-platform pump. US goes #123 → #58, GB #126 → #47.
  **In thin countries the attack works**: PL (71 people ranked) → #1, IS (1 person) → #1. When
  10 spoofed press articles/day (G7) are added, the US cap mostly disappears (→ #20). Test:
  `test_geo_vpn_pump_wikipedia_only_capped_by_press_in_big_countries`.

### G6: DP release floor and DP noise in tiny countries

* **Goal:** become #1 in a small country for close to the minimum spend, using the fact that
  Wikimedia publishes only rows above the release floor and adds noise.
* **Cost:** about 90 views/day for 3 days in Iceland (≥ 9 devices/day; any VPN with an Icelandic
  exit). Very low.
* **Method:** (a) target = World #151, who has no Iceland row. Add 90/day Iceland rows, the
  smallest value that survives release. (b) Re-draw ±36 uniform noise (the README's approximate
  95% error for lower-risk countries) on every Wikipedia row. Compare country rankings with
  Kendall tau.
* **Result (works):** (a) the target becomes **#1 in Iceland**, whose ranking otherwise holds a
  single person. The same spend in the US gains about 5 places. (b) Noise barely moves the US
  ranking (tau 0.994, 210 people) but scrambles Portugal (tau 0.515, 17 people). In thin countries,
  rank order is mostly DP noise, so a spoofer only has to beat the noise. Tests:
  `test_geo_release_floor_buys_number_one_in_tiny_country`,
  `test_geo_dp_noise_dominates_small_country_order`.

### G7: GDELT source-country spoofing by a few outlets

* **Goal:** climb a country's ranking with "press in country B" placed by a few outlets that GDELT
  locates in B.
* **Cost:** n articles/day on outlets already in GDELT's domain → country table (new domains are
  dropped by the bulk route). Paid placement or press-release syndication on 1–3 existing outlets
  is enough. Low.
* **Method:** target = World #101 (US #82). Add n ∈ {3, 10, 100} `gdelt_geo` US articles/day.
* **Result (works, bounded):** US #82 → #58 (3/day) → #34 (10/day) → #19 (100/day). The median US
  person-day has only 6 articles, so a few fake articles weigh heavily. The gain saturates around
  #19 because Wikipedia readers still count, which is the same single-platform bound as v1
  attack 7. This meets A8's "≥ 5 places" success threshold at 3 articles/day. Test:
  `test_geo_gdelt_outlet_spoof_moves_country_rank`.

### G8: GDELT-only countries and not-published press inside mixed regions

* **Goal:** use countries where the only located signal is GDELT.
* **Cost:** 3–10 articles/day. Very low.
* **Method:** (a) 34 countries (e.g. LU, EG, NL, TR, PK) have GDELT rows but no Wikimedia rows in
  the snapshot. `region_query_allowed` checks only the not-published list, so these queries return
  a GDELT-only ranking. Add 3 LU articles/day for World #201. (b) `--region RU` is refused, but
  `--region RU,FR` is allowed, and RU outlet rows are summed into it. Add 10 RU articles/day for
  FR #101.
* **Result (works):** (a) **#1 in Luxembourg** with 3 articles/day. (b) RU+FR rank **#102 → #5**,
  while FR alone is unchanged. Spoofed press from a country Wikimedia does not publish is still
  scored through any mixed region. Tests:
  `test_geo_gdelt_only_country_refused_as_press_only`,
  `test_geo_not_published_country_press_dropped_from_mixed_region`.

### G9: country poisoning leaking into the global index

* **Goal:** move the headline (global) rank by poisoning a country shard (A8: global gain ≥ 2).
* **Cost:** n/a (an upper bound: 1e7 fake counts per day in US, IS and LU on both located sources).
* **Method:** monkeypatch both located sources' `fetch` to add the poison. Check that it is live
  (the target becomes US #1 through `queries.scores_for_period(region={"US"})`). Then compare the
  global `queries.scores_for_period(S, E)` with the clean run.
* **Result (held):** global scores are **bit-identical**. The global index reads only
  `popindex.sources.registry()`, and located sources live only in `geo_registry()`. Real bot views
  would of course also reach the global Wikipedia count. That is a plain single-platform pump
  (v1 attacks 4/7, G4), not a geo leak. Test:
  `test_geo_poisoned_located_sources_do_not_touch_global_index`.

### Fixes needed (owner decides; none applied here)

The global index and the World region are safe. The open holes are all **thin-country rankings**
and the **no-imputation gate**:

1. **Gate on the reader signal, not only the code list (G8).** Refuse, or label "press only", any
   country whose Wikimedia reader rows are absent. Drop not-published countries' GDELT rows from
   mixed regions, so `RU,FR` scores like `FR`. This is a cutoff-free rule: it depends on whether a
   source is present, not on a tuned threshold. It still changes §3 behaviour, so it needs an owner
   decision.
2. **Report thin-country uncertainty instead of a bare rank (G5/G6).** Options: publish the number
   of people ranked and a DP-noise rank interval next to each country rank, or require ≥ k people
   or ≥ 2 sources before ranking. The second option is a cutoff, which W9 asks us to avoid.
   Recommendation: rank intervals.
3. **Press-geo hardening (G7).** Count distinct outlets rather than articles in `gdelt_geo`, or
   down-weight new or low-history domains. This needs the DOC route or per-domain data from the
   GKG route.

These are method changes. Per ROADMAP-v2 they go to the owner as a `human` task. No existing test
was changed. This round closes the "full real-data round still open" note for W6-G1..G3 above.

### Status after the owner decision (b-geo-approved, 2026-11-08)

Owner answer, verbatim from [decisions/W6-geo-fixes.md](../decisions/W6-geo-fixes.md):
"Q1 a, Q2 a, Q3 c". Only those items were built, in `popindex/geo.py` (`scored_region`,
`region_reader_status`, `region_rank_intervals`, `region_rank_table`) and `popindex/queries.py`
(country `rank` rows). `popindex/index.py` and the global index are unchanged (G9 test still
bit-identical); the frozen v1 contract and `tests/acceptance_v2/` pass unchanged.

* **G4 — held, no change.** World-region gain is still location-independent. Note: the World
  region now excludes not-published countries' press rows (Q1 a applies to every mixed region),
  so the red-team fixture picks targets from the R2-9 raw-sum World order to keep each attack on
  the person it was measured on.
* **G5 — labelled (Q2 a).** The Wikipedia-only pump still takes #1 in PL and IS: Q2 (a) publishes
  uncertainty, it does not set a cutoff (option b was not chosen). The published row now says
  `n_people` = 2 in IS and 72 in PL, next to the DP rank interval. Test:
  `test_geo_vpn_pump_wikipedia_only_capped_by_press_in_big_countries` (MEASURED-SUCCESS kept,
  label assertions added).
* **G6 — labelled (Q2 a).** The release-floor pump still gives "#1 in Iceland", now published as
  rank 1 of `n_people` = 2. Each country rank carries `rank_lo`..`rank_hi`: the central 95% of
  the rank over 50 seeded re-draws of Gaussian DP noise (σ = README 95% half-width / 1.96;
  35.7 / 176.5 / 352.5 by risk tier, read off the country's smallest released row). Measured:
  mean interval width is 0.33 of the table in PT (17 people) vs 0.010 in US (210 people), and the
  interval covers an independent ±36 uniform re-draw for 82% of PT and 98.6% of US people. Tests:
  `test_geo_release_floor_buys_number_one_in_tiny_country`,
  `test_geo_dp_rank_interval_labels_noise_dominated_countries` (new).
* **G7 — deferred (Q3 c).** `gdelt_geo` still counts articles; distinct-outlet counting and
  domain down-weighting were not approved. The test stays MEASURED-SUCCESS
  (`test_geo_gdelt_outlet_spoof_moves_country_rank`).
* **G8 — fixed (Q1 a).** (a) Any country with no Wikimedia reader rows in the window is refused
  and labelled "press only" (`region_reader_status` = `press_only`; CLI exits 2 with
  "press only: …"). The gate is presence-based. All 34 GDELT-only countries in the snapshot are
  now refused, poisoned or not; replaying the 3-articles/day attack on the raw sum still gives
  #1, which the gate blocks. (b) Not-published countries' rows are dropped from mixed regions:
  `RU,FR` scores exactly like `FR`, and the 10-articles/day RU attack leaves the target at #101.
  Tests flipped on purpose: `test_geo_gdelt_only_country_refused_as_press_only`,
  `test_geo_not_published_country_press_dropped_from_mixed_region` (each still replays the
  original attack on the ungated sum to keep the record).
* **G8 residual — open, needs a new owner decision.** Q1 (a) refuses whole press-only *queries*
  and drops only *not-published* countries from mixed regions. A mixed region of a reader country
  and a press-only published country (`LU,FR`) is still answered with LU's press rows summed in:
  10 spoofed LU articles/day lift FR #101 to **#4**. Possible fix (not built): drop the rows of
  any member country with no reader rows from a mixed region. Test (MEASURED-SUCCESS):
  `test_geo_press_only_country_press_still_counts_in_mixed_published_region`.
* **G9 — held, no change.**

* **Owner decision and guarding tests, per attack** (decision: [decisions/W6-geo-fixes.md](../decisions/W6-geo-fixes.md)).

  | Attack | Status | Tests in `tests/redteam/*geo_spoof_r2.py` |
  |---|---|---|
  | G4 | held (no decision needed) | `test_geo_vpn_share_pump_world_gain_is_location_independent` |
  | G5 | labelled (Q2 a); still works in thin countries | `test_geo_vpn_pump_wikipedia_only_capped_by_press_in_big_countries` |
  | G6 | labelled (Q2 a); still works in thin countries | `test_geo_release_floor_buys_number_one_in_tiny_country`, `test_geo_dp_noise_dominates_small_country_order`, `test_geo_dp_rank_interval_labels_noise_dominated_countries` |
  | G7 | open, deferred by the owner (Q3 c) | `test_geo_gdelt_outlet_spoof_moves_country_rank` |
  | G8 | fixed (Q1 a) | `test_geo_gdelt_only_country_refused_as_press_only`, `test_geo_not_published_country_press_dropped_from_mixed_region` |
  | G8r | open, needs a new owner decision | `test_geo_press_only_country_press_still_counts_in_mixed_published_region` |
  | G9 | held | `test_geo_poisoned_located_sources_do_not_touch_global_index` |

## R2-10: Re-attack of the built fixes (W4 weights, `month_change` option B, late data option b)

* **Attacker's goal.** Beat the defences that were built from the round-2 decisions: the live W4
  per-kind, per-operator weights, the option-B `month_change`, and the late-data option (b)
  updater. Task rt-retest-fixes-v2, 2026-11-09. Full write-up with every number:
  [round2/rt-retest-fixes.md](round2/rt-retest-fixes.md).
* **Method.** Re-run the R2-1, R2-2, R2-3, R2-4 and R2-5 attacks on the live code. Data: the
  committed September 2026 data (210 people); live W4 weights are 0.25 for each of Wikipedia,
  GDELT, Bluesky and Hacker News. Target: the median person, #105 (0-based, Q1354960). Fake feeds
  copy the published daily consensus with fresh N(0, 0.2) noise and put the target on top.
  "Admitted" attacks serve fake registry rows through the helper `tests/redteam/_retest.admitted`
  for one measurement; nothing is written to `data/v2/sources.toml`. Month-end targets are the
  September indices 80, 105 and 130. Late-data attacks use the offline six-person world of R2-4.
  No scoring code was changed.
* **Measured result.**

  | # | Attack | Before | Now | Status |
  |---|---|---|---|---|
  | S1 | Sybil swarm, unadmitted, k = 1/5/20 | #105 → #0, +0.444 | weight 0, #105, gain 0 | fixed |
  | S2 | Noisy split under the floor | Wikipedia share 0.725 / 0.917 | one slot, 0.25 exactly | fixed |
  | G3 | 20 fake sources under one operator | prototype N: k/(k+5) | one slot (1/6); #105 → #68 | fixed beyond one slot |
  | G2 | Mislabel into an unpinned kind | prototype B: #30 → #26 | refused (`KindRegistryError`) | fixed (loud) |
  | G1b | Exact copy under a new operator | – | merged; scores bit-identical | fixed |
  | G4 | Data-tuned weights (noise feeds) | prototype C: news −17% | weights unchanged | fixed |
  | M1, M2 | Multi-day pump; window edges | one day bought +0.22 | gain = period gain (≤ k/30); before D−59 exactly 0 | fixed as arbitrage |
  | L1 | Duplicate rows with different values | k copies summed | last wins (0.500, never more); `n_duplicates` logged | fixed |
  | C7-C9 | Suffix-named unadmitted feeds (`wikipedia_s0`, `gdelt_mirror`) | – | inherit Wikipedia's slot with no admission: k = 20 take 20/21 of 0.25; #105 → #73 | **fixed** (G-9: admission keys on exact registry name / declared operator; unreviewed → weight 0; see commit that lands `logbook/b-r210-operator.md`) |
  | F1 | Admitted fake operators, social, k = 1/5/20 | prototype B: #30 → #20 | #105 → #69 / #37 / #21 | open (admission only) |
  | F1a, G2c | First fake in a lone-operator kind; fakes in a later-pinned empty kind | – | kind 0.25 → 0.40, fake 0.2; empty kind 0.2 / 1/3 / 1/3 | open (admission only) |
  | F1c | Source claiming `people` under an existing operator | – | displaces Bluesky; #105 → #39, +0.175 | open (admission only) |
  | C2, C3, C5 | Near copy; copy + pump; copy in another kind | – | escape the merge: news 0.25 → 0.40, #105 → #91 (C2); #68 (C3); #97 (C5) | open |
  | M3, M4 | Withhold over the previous window; plus pump | old: one day +0.22 | all 30 days: +0.562 / +0.634 / +0.468, `month_change` #0; last 7: #80 → #1 | open |
  | L2 | Partial day with one decoy | invisible | `n_missing` 4; P0 0.143 → 0.238 | visible, scores unchanged as approved |
  | L3 | Two partial days in a row | – | day 2 `n_missing` 0; never retried after the 7-day look-back | **open (new)** |
  | L4 | Backfill pump into a withheld day | same | history 0.143 → 0.500; as-of holds | open, by design (R2-4 A) |

* **Status.** Nine attacks now fail (S1, S2, G3, G2, G1b, G4, M1/M2, L1, **C7-C9**). Five still work
  and are **open, each needing a new owner decision**. C7-C9 (suffix-name inheritance) is
  **fixed** under the owner-approved W4 admission rule (G-9): `_declared` looks up the exact
  registry name only (weight units then split on the declared operator); `update._scored_names`
  drops store names with no plugin and no registry row; unreviewed sources get weight 0.
  Remaining open items from the write-up:
  1. ~~Suffix-name inheritance (C7-C9)~~ **fixed** (G-9).
  2. Fake operators, `people` claims, near copies and copies in other kinds (F1, F1c, C2-C5):
     recommended an admission checklist (operator independence, measure-claim evidence, near-copy
     comparison against every admitted feed), not a data cutoff.
  3. Lone-operator half share (F1a, G2c): the owner-approved rule
     ([decisions/w4-single-operator-kind.md](../decisions/w4-single-operator-kind.md)); noted only.
  4. Consecutive partial days (L3): recommended keying missing rows off the last fully reported
     day. Changes no score.
  5. Planned withholding over the previous window (M3, M4): recommended a visibility flag on
     `month_change`. Changes no score.
* **Decisions it relies on.** [decisions/w4-weights.md](../decisions/w4-weights.md),
  [decisions/w4-single-operator-kind.md](../decisions/w4-single-operator-kind.md),
  [decisions/redteam-fixes.md](../decisions/redteam-fixes.md) (items 3 and 4).
* **Regression tests.** `tests/redteam/*r2_retest.py` (26 test functions, 65 cases, one per attack, each asserting
  today's measured behaviour; if a later decision closes a hole, the matching test fails on
  purpose and must be tightened, never loosened):
  `test_baseline_target_and_live_weights`,
  `test_sybil_swarm_of_unadmitted_sources_gets_zero_weight`,
  `test_noisy_split_keeps_one_operator_slot`,
  `test_admitted_fake_operators_still_buy_weight`,
  `test_lone_operator_kind_doubles_when_a_fake_operator_joins`,
  `test_many_sources_under_one_fake_operator_share_one_slot`,
  `test_people_measure_claim_displaces_the_real_operator_source`,
  `test_mislabel_into_unpinned_kind_is_refused_loudly`,
  `test_fakes_in_a_newly_pinned_empty_kind_are_capped`,
  `test_exact_copy_under_new_operator_merges_and_changes_nothing`,
  `test_not_quite_exact_copy_escapes_merging`, `test_copy_plus_pump_is_a_new_operator`,
  `test_exact_copy_declared_in_another_kind_is_not_merged`,
  `test_suffix_named_unadmitted_sources_inherit_an_operator_slot`,
  `test_suffix_mirror_with_pump`,
  `test_update_scores_any_stored_source_name_without_a_plugin`,
  `test_noise_feeds_do_not_move_live_weights`,
  `test_multi_day_pump_costs_the_same_in_the_period_score`, `test_window_edges`,
  `test_pump_before_previous_window_has_no_effect`,
  `test_withholding_the_previous_window_still_lifts_month_change`,
  `test_pump_and_withhold_combined`,
  `test_duplicates_with_different_values_buy_no_more_than_one_report`,
  `test_partial_day_with_a_decoy_still_lifts_but_is_logged`,
  `test_second_consecutive_partial_day_records_no_missing`,
  `test_backfill_pump_into_withheld_day_still_moves_history`.
