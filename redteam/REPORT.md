# Red team report: attacks 1–5 (synthetic data)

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

## Not yet attacked (for later red-team tasks)

* Sybil swarms with consistent-but-noisy fake orderings (see attack 2's residual risk).
* Timing: a pump on the last days of a month aimed at `month_change`.
* Attacks on the real snapshots (Wikipedia, GDELT) rather than synthetic data.
