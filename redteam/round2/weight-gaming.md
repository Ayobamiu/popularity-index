# R2-5: Weight gaming against the proposed type-weight schemes (A6, W4)

Red team round 2, task `rt-weight-gaming-v2`, 2026-11-07. Threat A6 / attack plan row R2-5 in
[research/v2/W9-W10-redteam.md](../../research/v2/W9-W10-redteam.md); schemes from
[research/v2/w4-weights.md](../../research/v2/w4-weights.md).

**Status: none of these schemes is approved** (`decisions/weights.md` does not exist). Everything
here runs on a synthetic, seeded world in test code. `popindex/` and METHOD.md are unchanged.

* Prototypes: `tests/redteam/_weightgame.py`
* Regression test: `tests/redteam/test_r2_weight_gaming.py` (32 cases)
* Full grid: `uv run python scripts/redteam_weight_gaming.py` → [weight-gaming-grid.txt](weight-gaming-grid.txt).
  Every number below is copied from that file or from the test.

## Setup

**World.** 60 people, 30 days, seed 20261107. Raw count = `1000·exp(1.5·fame + 0.8·taste(s,p) + 0.5·noise)`.
Fame is shared across platforms, taste is a fixed per-platform liking, and the noise is fresh each
day. Six platforms are laid out like the real registry, using w4 Question 1(b)'s three types:

| type | platform (declared operator) |
|---|---|
| consumption | wiki (wikimedia) |
| news | gdelt (gdelt), ccnews (commoncrawl) |
| social | bluesky (bluesky), hn (ycombinator), mastodon (mastodon) |

Steps 1–2 of METHOD.md (cells, within-cell percentile) are reused unchanged from `popindex.index`.
Step 4 (weighted mean, absent = 0) and Step 5 (period = mean of days) are re-implemented in a few
lines. Only the weights are swapped.

**Schemes prototyped.**

| id | what | w4 reference |
|---|---|---|
| N | naive: one equal vote per registered source, no merging | the "per-platform counts" foil in A6 |
| A | fixed type shares (illustrative: consumption .4, news .3, social .2, engagement .1), renormalised over populated types; inside a type one slot per declared operator, exact copies merged | Option A |
| B | equal share per populated type; one slot per operator; exact copies merged | Option B + Q4(a) (**the recommendation**) |
| Bsrc | B, but one slot per *source* (operators undeclared or not trusted) | Q4 without operators |
| Bpin | B, but the set of active types is pinned by owner decision; a source declaring a non-active type gets 0 until a decision activates that type | **new defence proposed here** |
| C | data-derived: type shares = \|PC1 loadings\| of the correlation matrix of type scores over all (person, day), refit on the scored window | Option C (PCA example in w4) |
| Cfrz | C fitted once on a given window, then frozen | Option C "frozen" |

**Attacker.** The attacker runs or colludes with `mastodon` (social). The client is `p47`, the
mid-table person (ranks 25–35 under B) who does best on mastodon. Baseline client rank (0 = top):
**N #24, A #33, B #30, C #30**. Ranks differ by scheme because the schemes weight the honest
platforms differently. Each attack is compared with the same scheme's own baseline.

## Summary

| attack | N naive | A fixed | B equal/type | Bpin | C data-derived | resists |
|---|---|---|---|---|---|---|
| G1 fake platforms in client's type, k=5 | #24→#11, social weight .50→.73 | #33→#30, type fixed | #30→#24, type fixed at 1/3 | = B | #30→#24 | A, B cap the **type** exactly; nobody caps within-type fakes |
| G1 same, k=50 | #24→**#2** | – | #30→#20 (bound #19 for any k) | = B | – | B (saturates) |
| G1b exact mirrors, k=5 | #24→#20 | – | **no change (bit-identical)** | = B | – | B (merge) |
| G2 relabel mastodon → consumption | **no change** | #33→#26 | #30→#24 | #30→#24 | – | N only; needs admission check |
| G2c one fake in empty type | #24→#20 (1/7) | +0.1 weight, #30 | **#30→#19 (1/4 of all weight)** | **no change** | – | Bpin, then A |
| G3 split mastodon k=5, same operator | #24→#12 | – | **no change (slot 1/9)** | = B | – | B (operator slot) |
| G3 split k=5, lying operators | #24→#12 | – | #30→#24 (platform 0.238 < 1/3) | = B | – | B caps at type, not slot |
| G4 noise feeds in rival type, k=10 | – | – | shares fixed | – | news share .341→.282 (−17%) | B, Cfrz (if fit window clean) |

## G1: fake or copied platforms inside the client's best type

* **Threat.** Register k feeds that look like real platforms and put the client on top. Each feed
  copies mastodon's counts with independent lognormal noise (σ = 0.3), so no two are exact copies.
  Each feed declares type `social` and a new operator of its own. The aim is to grow the type's
  weight (the A6 success metric: type weight +>10%, rank gain ≥ 3) and the client's rank.
  Code: `_weightgame.add_fakes`.
* **Result.**

  | k | N rank | N social weight | A rank | B rank | B social weight | fakes' weight under B |
  |---|---|---|---|---|---|---|
  | 0 | 24 | 0.500 | 33 | 30 | 0.333 | 0 |
  | 1 | 20 | 0.571 (+14%) | 31 | 29 | 0.333 | 0.083 |
  | 3 | 14 | 0.667 | 30 | 27 | 0.333 | 0.167 |
  | 5 | 11 | 0.727 | 30 | 24 | 0.333 | 0.208 |
  | 20 | 5 | 0.885 | – | 20 | 0.333 | 0.290 |
  | 50 | **2** | 0.946 | – | **20** | 0.333 | 0.314 |

  Under N the A6 success metric is met at k = 1 (type weight +14%, rank gain 4). Under B the type
  weight never moves (+0%). The client's score is analytically capped at their real
  consumption + news part + 1/3 = 0.613, which is rank #19 in this world for **any** k. C behaves
  like B here (k = 5: #24, social share .338 → .331), because noisy copies of one platform barely
  change type correlations.
* **What B does not stop.** Fakes still dilute the *real* members of their type. At k = 5 the
  client gains 6 places (#30 → #24), and k/(k+3) of the social third goes to fakes. R2-5's target
  ("shared-weight scheme: gain ≤ 1 rank") is therefore **not met** for k ≥ 3. Only the type-weight
  half of the target (+≤5%) holds. This matches the w4 worked example and Douceur's result:
  fakes claiming to be independent operators can only be stopped at admission.
* **Exact copies (G1b).** k mirrors of mastodon, no boost. Under B (merge) scores are
  **bit-identical** to the baseline. Under N the client goes #24 → #22 / #21 / #20 (k = 1 / 3 / 5),
  because mastodon's view simply counts k+1 times.
* **Recommended defence.** B (or A) with exact-copy merging, plus admission that checks each
  operator's identity (public, verifiable feed). The within-type residual is bounded by the type
  share and should be written into METHOD.md Known limits if B is adopted.
* **Tests.** `test_g1_type_sharing_keeps_attacked_type_weight_fixed_and_bounds_client`,
  `test_g1_naive_per_platform_votes_are_bought_by_fakes`, `test_g1_fixed_shares_A_also_cap_the_type`,
  `test_g1b_exact_mirrors_buy_nothing_under_merge_but_count_under_naive`.

## G2: mislabelling a platform's type

* **Threat.** Type is self-declared by the plugin (w4: "a property of the source plugin"). That
  makes the label a lever. A platform moves itself into a type with fewer members (more weight per
  member), or into an empty type, which under B adds a whole new 1/T share.
* **Result.**

  | lie | N | A | B | Bpin |
  |---|---|---|---|---|
  | mastodon → consumption (shares with wiki: 1/9 → 1/6, +50%) | #24, no change | #33 → #26 | #30 → **#24** | #30 → #24 |
  | mastodon → news | no change | #33 → #32 | #30 → #30 | #30 |
  | mastodon → engagement (empty type) | no change | #33 → #31 | #30 → #26 (mastodon 1/4) | #30 → **#31** (mastodon weight 0) |
  | 1 fake feed declared engagement | #24 → #20 (1/7) | weight 0.1, #30 (from #33) | #30 → **#19**, fake holds **0.25** | **no change**, fake 0 |

  The worst case is G2c under B. One fake feed in an empty type takes a quarter of all weight and
  lifts the client 11 places. The same fake declared `social` (G1, k = 1) got 1/12 and one place.
  B's "a new type joins automatically at 1/T" (w4 Option B, *Scalable*) is exactly the hole.
* **Which scheme resists.** N ignores labels entirely: scores are identical for every relabel,
  because labels carry no weight. Among the type schemes, **Bpin** neutralises type creation. A
  source can't create weight by declaring a type the owner hasn't activated, and a liar who does
  loses their weight (#30 → #31). A bounds type creation to the fixed share of the type claimed
  (0.1). **No scheme with types stops relabelling into an active, thinner type** (consumption): B,
  Bpin and A all reward it.
* **Recommended defence.**
  1. Pin the active type list in `decisions/weights.md`. A new type becomes active only by owner
     decision, which is a method change anyway (w4 Option B caveat (i)).
  2. Make the type follow mechanically from the counted unit, documented in the plugin
     (page request → consumption, article/post → mentions or news/social, …). Check it at
     admission review like the operator, and list it in METHOD.md's Sources table so the public
     can audit it.
  3. Optionally, cap any single operator's weight at what it would get in the most populated
     type. Not prototyped; it would add a rule, so it's left to the owner.
* **Tests.** `test_g2_naive_votes_ignore_labels`, `test_g2_relabel_into_thin_type_pays_under_B`,
  `test_g2c_fake_in_empty_type_takes_a_full_type_share_under_B_but_nothing_when_pinned`,
  `test_g2_relabel_into_unpinned_type_costs_the_liar_under_Bpin`.

## G3: splitting one platform into many

* **Threat.** The mastodon operator republishes its counts as k shards (per instance or
  language). Each person's count is divided by fixed person-specific shares, plus fresh noise
  (σ = 0.4), so the shards are never exact copies and evade exact-copy merging. The operator also
  lists the client at their full count in every shard. Two variants: shards declare the same
  operator, or each shard claims to be its own operator. Code: `_weightgame.split`.
* **Result** (mastodon's total weight after the split / client rank).

  | k | N | Bsrc or B with lying operators | B, same operator |
  |---|---|---|---|
  | 1 (before) | 0.167 / #24 | 0.111 / #30 | 0.111 / #30 |
  | 2 | 0.286 / #20 | 0.167 / #29 | **0.111 / #30** |
  | 3 | 0.375 / #19 | 0.200 / #27 | **0.111 / #30** |
  | 5 | 0.500 / **#12** | 0.238 / #24 | **0.111 / #30** |

  Under N the split platform's weight goes from 1/6 to k/(k+5). Under B with an honest operator it
  stays exactly 1/9. If the operator lies, B still caps the platform below the social share 1/3
  (k/(k+2)·1/3), but the client gains 6 places at k = 5.
* **Which scheme resists.** B with one slot per *declared and verified* operator. The type share
  is a backstop for operator lies. For comparison, v1's data-driven co-movement prior is what
  R2-2 broke: noisy splits tuned under the 0.1 floor
  ([rt-split-floor.md](rt-split-floor.md)).
* **Recommended defence.** Admission records an operator for each source, checked from the API
  host and the organisation behind it. Shards of one operator are merged by declaration, not by
  statistics. The operator field is the same field rt-split-floor option A proposes.
* **Tests.** `test_g3_split_under_one_operator_keeps_one_slot`,
  `test_g3_split_with_fake_operators_is_capped_by_type_but_not_slot`.

## G4: tuning a data-derived weight (Option C)

* **Threat.** Under C, type shares come from the data. Anyone who can add data to the fitting
  window can move them. Two levers were tried on the PCA prototype:
  * (a) **Sabotage a rival type.** k feeds declared `news` with pure-noise order lower news's
    correlation with the other types, so PC1 moves weight away from news (`noise_fakes`).
  * (b) **Combined.** (a) plus 5 consensus-copy feeds in `social` with the client on top
    (`consensus_fakes`), which raise social's correlation with the other types.
* **Result.**

  | attack | refit C type shares (consumption / news / social) |
  |---|---|
  | clean | 0.321 / 0.341 / 0.338 |
  | (a) k = 1 | 0.326 / 0.331 / 0.343 |
  | (a) k = 3 | 0.337 / 0.312 / 0.351 |
  | (a) k = 5 | 0.343 / 0.302 / 0.354 |
  | (a) k = 10 | 0.355 / **0.282** / 0.363 |
  | (b) 5 noise + 5 consensus | 0.343 / 0.296 / **0.362** |

  With 10 noise feeds, news's share falls 17% (past A6's 10% threshold). Under B every share
  stays exactly 1/3. In attack (b) the shift is worth +0.007 of the client's score over B (0.5663
  vs 0.5591) but no extra place (both #22). PCA on a correlation matrix of three similarly
  correlated types is a **weak lever in this world**. It may be stronger with more types or
  weaker correlations between them; that is untested here, so treat it as an assumption.
* **Freezing.** Cfrz fitted on the clean window keeps exactly the clean shares whatever the
  attacker adds later (resists). If the attacker is active during the fitting window, the frozen
  shares are the poisoned ones, identical to refit C (test). Freezing moves the attack to the
  fitting window; it doesn't remove it. This agrees with w4's analysis of Option C.
* **Recommended defence.** Don't refit type weights from data (w4 recommends against C refit
  daily). If the owner wants C, fit once on a window recorded before admission of any new source,
  publish the fitted numbers, and treat them as Option A numbers afterwards.
* **Tests.** `test_g4_noise_feeds_in_a_rival_type_move_pca_weight_but_not_B`,
  `test_g4_combined_attack_gains_more_under_refit_C_than_B`,
  `test_g4_freezing_does_not_help_if_the_fit_window_is_poisoned`.

## Conclusions for the W4 decision (input to the owner, not a decision)

1. **Type sharing (A or B) holds the type-weight half of R2-5 exactly.** Fakes, mirrors and splits
   never change a type's total. Naive one-vote-per-platform loses at k = 1, and at k = 50 the
   client reaches #2.
2. **B as written has one new, large hole: type creation (G2c).** One fake in an empty type takes
   1/T of all weight. Pinning the active type list by owner decision (Bpin) closes it at no cost
   to simplicity. A new type is a method change anyway.
3. **Labels and operators become the attack surface.** Relabelling into a thinner active type
   (+6 places under B) and operator lies (+6 places at k = 5) are not stopped by any weighting
   rule. They need admission review of the declared type and operator, written into the plugin
   and METHOD.md's Sources table.
4. **Within-type Sybils remain** (G1: +6 places at k = 5, capped at #19 for any k in this world).
   That is the R2-1 / Douceur admission problem, now bounded by one type's share instead of
   growing without limit.
5. **Data-derived type shares (C) move with attacker data** (−17% for a rival type). In this world
   the lever is small in rank terms. B has no such lever.

## Limits of this test

* Synthetic world only. On real data there are two populated types under w4 Q1(a), and
  Wikipedia alone would hold 1/2, which makes a consumption relabel worth more than measured here.
  Not measured.
* One client and one seed. The numbers are exact for this world (seeded and deterministic), not
  worst cases from a search, unlike R2-1.
* A's shares are illustrative, so its rows show the mechanism, not a proposal.
