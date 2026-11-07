# R2 / A1: Sybil swarm of agreeing fake sources

**Verdict: the attack succeeds on the current index.** On committed real data (September 2026, 210
people, 4 platforms), 5 fake sources lift the median person from #105 to #14, and 20 lift them to #0
(first place). 20 fakes lift the last-placed person (#209) to #10. This breaks SPEC.md criterion 3
("Nobody can game it… bounded, saturating effect"). The gain grows with k until the score hits its
ceiling. A scoring fix needs an owner decision: see
[research/v2/redteam-fixes/rt-sybil.md](../../research/v2/redteam-fixes/rt-sybil.md).
`popindex/index.py` is unchanged.

Regression test: [tests/redteam/test_r2_sybil_swarm.py](../../tests/redteam/test_r2_sybil_swarm.py)
(9 cases, passing). It asserts the measured worst case, so it fails if the attack gets any stronger.

## Attack

This is the residual risk of v1 attack 2 (REPORT.md: "a puppet that copies the real consensus order
and lies only about the client"), and threat A1 in research/v2/W9-W10-redteam.md. The attacker
registers k sources `sybil0..sybil{k-1}`. On each day `d`, each one reports every person the
honest sources report, with

    value(j, p, d) = D(p, d) + σ·(α·u(j,p) + √(1−α²)·e(j,p,d)) + boost·[p = target]

* `D` = the honest published daily score. The inputs are public, so the attacker can compute it.
* `u` = noise fixed per person ("taste"). `e` = fresh noise each day. Both are independent across fakes.
* Code: [tests/redteam/_sybil.py](../../tests/redteam/_sybil.py).

Why it works (METHOD.md Step 3):

1. **Agreement.** Each fake ranks people almost exactly like the consensus, so its Spearman
   agreement is near the maximum. The boost moves a single person, worth one place.
2. **`sim_day`.** The fakes' residuals against the consensus are independent noise, so none of them
   resembles another fake or any honest source.
3. **`sim_move`.** With fresh noise, the fakes' daily moves are mostly their own noise, so their
   pairwise move R² stays under the 0.1 floor.
4. **Vote share.** Steps 1–3 make each fake count as one more independent platform. The swarm takes
   k/(k+≈3) of the daily weight (65% at k=5, see "Signatures" below), and in every fake cell the
   target sits at percentile ≈ 1.

## Setup and search

* Worlds:
  * Real: `tests/redteam/_real.py`, September 2026. Target = median of the baseline ranking,
    `Q2121062` at #105 of 210 (last place: `Q5048547`, #209).
  * Synthetic: `tests/redteam/_world.py`, 50 people. Target = #25. Rank is counted among real
    people only.
* Grid (`scripts/redteam_sybil_search.py`): k ∈ {1,2,3,5,10,20} × σ ∈ {0, .02, .05, .1, .2, .3, .5}
  × α ∈ {0, 1} × boost ∈ {.05, .1, .2, .5, 1}, which is 390 configurations per world. Full output:
  [rt-sybil-grid-real.tsv](rt-sybil-grid-real.tsv) and
  [rt-sybil-grid-synthetic.tsv](rt-sybil-grid-synthetic.tsv).
* Refinement ([rt-sybil-refine.txt](rt-sybil-refine.txt)):
  * α ∈ {0, .3, .5, .7} × σ ∈ {.15, .2, .25} at k = 5 and 20
  * 3 extra noise seeds
  * 5 other target positions, with Kendall τ of everyone else

## Numbers (all measured)

Best configuration per k. In every case boost = 1 (target on top of every fake cell) and α = 0
(fresh noise) were best.

| k  | real: best σ | rank #105 → | score gain | synthetic: best σ | rank #25 → | score gain |
|----|------|------|--------|------|-----|--------|
| 1  | 0.1  | 65   | +0.139 | 0.1  | 18  | +0.090 |
| 2  | 0.1  | 51   | +0.213 | 0.3  | 11  | +0.202 |
| 3  | 0.2  | 34   | +0.233 | 0.3  | 8   | +0.260 |
| 5  | 0.2  | 14   | +0.293 (σ .1: +0.323) | 0.2 | 2 | +0.322 |
| 10 | 0.3  | 4    | +0.336 | 0.2  | 0   | +0.372 |
| 20 | 0.2  | **0**| +0.428 (σ .1: +0.444) | 0.2 | 0 | +0.399 |

Baseline period scores: 0.496 for the real target and 0.529 for the synthetic one.

**Noise size σ** (real, k=20, boost 1, α=0):

| σ | 0 | .02 | .05 | .1 | .2 | .3 | .5 |
|---|---|---|---|---|---|---|---|
| rank | 95 | 72 | 10 | 2 | 0 | 0 | 1 |

* σ = 0: the fakes are exact copies, merged into one vote (v1's defense holds).
* Small σ: the target's shared boost dominates the residual correlation, so `sim_day` partly
  merges the fakes.
* σ ≈ 0.1–0.3 is the sweet spot.
* Above 0.3, agreement starts to fall.

**Boost size** (real, k=10, σ=0.2): boost .05 → #94, .1 → #79, .2 → #58, .5 → #11, 1 → #6.
Larger is strictly better. Nothing penalises an extreme boost, because Spearman counts the
target as only one place.

**Persistent vs fresh noise α:**

* At α = 1 the fakes share every daily move (pairwise move R² ≈ 0.9). The co-movement prior then
  merges them: k=20 reaches only #40 on real data, but #1 on synthetic, where the honest platforms
  are themselves stable.
* Mixtures α ≤ 0.7 work as well as α = 0 (k=5: #15–#18; k=20: #0).

**Robustness:**

* Seeds 1–3 at k=5 / k=20 give #13–#16 / #0.
* Other target positions (k = 1 / 5 / 20, σ .2):

  | start | k = 1 | k = 5 | k = 20 |
  |---|---|---|---|
  | #10 | #6 | #1 | #0 |
  | #50 | #24 | #6 | #0 |
  | #150 | #101 | #34 | #2 |
  | #209 (last) | #161 | #72 | #10 |

* Collateral damage is small: Kendall τ of everyone else is 0.968–0.976. The swarm copies the
  consensus, so it is close to invisible in the rest of the table.

**Signatures** (`scripts/redteam_sybil_signatures.py`, real, k=5, σ=.1, mid-month day). Columns:
the source's share of the day's weight, persistence (mean day-to-day correlation of its deviation
from the consensus), and the R² of its daily moves on the consensus's moves.

| source | weight share | persistence | move R² |
|---|---|---|---|
| bluesky / gdelt / hackernews / wikipedia | .106 / .092 / .040 / .114 | .78 / .81 / .81 / .86 | .32 / .31 / .05 / .20 |
| sybil0–4 (α=0) | .118–.135 each (65% total) | **.02–.07** | .32–.34 |
| sybil0–4 (α=1) | 0–.05 each | .97–.98 | **.88–.91** |

## Residual risk

* **Cost.** The attacker needs k sources admitted to the registry. Each must cover every person the
  index covers, every day.
  * The data is trivial to fabricate from public inputs.
  * The real barrier is admission. Sources are code in `popindex/sources/`, reviewed before they
    are merged, so today this is a governance attack, not a runtime one.
* **Scale with the open universe (W1).** More sources mean each honest platform holds a smaller
  share. Even k=1 already moves the median 40 places.
* **Detectability.** The swarm barely disturbs anyone else (τ ≥ 0.968). Score-level monitoring
  would not notice it. Source-level signatures do (see "Signatures"): no persistent taste, and
  moves that track the consensus.

## Defense ideas (preferring no tunable cutoff)

Douceur (2002) shows Sybil attacks cannot be ruled out without some external cost on identities
([paper](https://www.microsoft.com/en-us/research/publication/the-sybil-attack?ref=blog.kleros.io)). So:

1. **Provenance (no cutoff, no code).** Make registry admission the identity cost. Each new source
   must name an independent operator and a measurement of real attention. The owner approves it in
   `decisions/`. This is the only defense that also covers a perfect forger.
2. **Taste persistence as evidence (continuous).**
   * Idea: multiply a source's agreement by `max(0, persistence)`, the trailing-window correlation
     of its deviation from the leave-one-out consensus between consecutive days.
   * Measured separation: honest .78–.86, fresh-noise fakes .02–.07.
   * Persistent-noise fakes pass this check, but their moves then track the consensus. That leads
     to idea 3.
3. **Co-movement with the consensus of others, not just pairwise (continuous).**
   * Idea: treat `R²(moves_s, moves of the leave-one-out consensus)` as similarity to the honest
     group as a whole, with no 0.1 floor (threat-model defense D1). A fake copying a blend of
     platforms resembles no single platform, which is exactly the gap the pairwise `sim` leaves.
   * Weak point: an attacker who mixes α (≈0.5–0.7) sits between ideas 2 and 3. Both discounts then
     apply only partially, so the residual gain must be measured before adopting either.
4. **Cap the total weight of unproven sources.** Rejected: it needs a tunable cutoff.

Ideas 2 and 3 have **not** been prototyped in `popindex/index.py` (the task forbids editing it).
They are written up for the owner in research/v2/redteam-fixes/rt-sybil.md.

## Reproduce

    uv run python scripts/redteam_sybil_search.py real       > redteam/round2/rt-sybil-grid-real.tsv
    uv run python scripts/redteam_sybil_search.py synthetic  > redteam/round2/rt-sybil-grid-synthetic.tsv
    uv run python scripts/redteam_sybil_signatures.py 5 0.1 0.0 1.0
    uv run pytest tests/redteam/test_r2_sybil_swarm.py -q    # ~60 s

A mutation check confirmed the test catches a weaker defense: with the co-movement floor raised
to 0.999, `test_real_persistent_noise_is_caught_by_comovement` fails.
