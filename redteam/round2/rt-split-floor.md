# R2 / A2: noisy split tuned under the 0.1 co-movement floor

**Verdict: the attack succeeds on the current index.** On committed real data (September 2026,
210 people, 4 platforms), a platform operator who reports Wikipedia as 5 pieces, each with fresh
noise tuned so the pieces' pairwise daily-move R² is 0.06–0.07 (just under the 0.1 floor), raises
Wikipedia's share of the daily weight from **29.5% to 72%**. At 10 pieces the share is **92%**, and
the index becomes close to "Wikipedia with noise": Kendall τ against the baseline is 0.70, and only
4 of the top 10 stay. A Wikipedia-strong person (`Q152316`) climbs from #151 to **#82** (k = 5) or
**#55** (k = 10), with no fake data beyond the noise. This breaks SPEC.md criterion 3: a measurement
route should be one vote however it is sliced. A fix needs an owner decision, see
[research/v2/redteam-fixes/rt-split-floor.md](../../research/v2/redteam-fixes/rt-split-floor.md).
`popindex/index.py` is unchanged.

Regression test: [tests/redteam/test_r2_split_under_floor.py](../../tests/redteam/test_r2_split_under_floor.py)
(12 cases, passing, ~35 s). It asserts the measured worst case, so it fails if the attack gets stronger.
Mutation check: raising `_COMOVE_FLOOR` from 0.1 to 0.3 (in-process monkeypatch) makes it fail.

## Attack

This is attack 8 residual 1 in REPORT.md and threat A2 in research/v2/W9-W10-redteam.md. The
operator of a real platform `S` stops publishing `S` and publishes `S_0..S_{k-1}` instead. Piece j's
value for person p on day d is

    v(S, p, d) · exp(σ · (α·u[j,p] + √(1−α²)·e[j,p,d])),   u, e iid N(0, 1)

Here `u` is a persistent per-person "edition taste" and `e` is fresh every day. Code:
`split_noisy` in [tests/redteam/_splitfloor.py](../../tests/redteam/_splitfloor.py).

Why it works (METHOD.md Step 3):

1. **`sim_move`.** The fresh noise `e` enters each piece's daily percentile *move* twice (today minus
   yesterday), so the pieces' moves are dominated by their own noise. For Wikipedia, σ = 0.2 already
   brings the pooled move R² between pieces down to 0.11–0.13. σ = 0.25 gives 0.06–0.07, inside the
   threat model's [0.05, 0.1) band. Then `sim_move = max(0, (R² − 0.1)/0.9) = 0`. The mean of the
   prior the index applies, measured over all piece pairs and days, is 0.000.
2. **`sim_day`.** On any single day, each piece's residual against the consensus is the platform's
   own deviation plus fresh noise. Because the noise is fresh per piece, the residual correlation is
   pulled down too. The measured effect: the pieces get almost k full votes.
3. **Agreement.** Each piece is compared with a consensus of the *other* sources weighted
   `w_t·(1 − sim)`. Since sim ≈ 0, the other pieces count fully there. Their average cancels the
   noise and carries the platform's signal, so the pieces vouch for each other and keep a high
   Spearman agreement.
4. **Vote share.** With sim ≈ 0, GLS gives k pieces ≈ k votes. So the platform's weight goes
   from 1 vote in ~3.4 to k votes in ~k + 2.4.

## Setup and search

* World: `tests/redteam/_real.py` committed snapshots, September 1–30 2026, plus the 29 preceding
  days so the first day has a full co-movement window (`full_load`). There are 4 platforms and 210
  people. Baseline weight shares: Bluesky 0.318, Wikipedia 0.295, GDELT 0.263, Hacker News 0.124.
* Grid ([scripts/redteam_split_floor_search.py](../../scripts/redteam_split_floor_search.py)):
  source ∈ {bluesky, gdelt, hackernews, wikipedia} × k ∈ {2, 3, 5, 10} × σ ∈ {0.1 … 1.5}
  (10 values) × α ∈ {0, 0.5}, which is 320 runs. Full output:
  [rt-split-floor-grid.tsv](rt-split-floor-grid.tsv).
* Metrics per run:
  * pooled move R² between pieces
  * mean applied `sim_move`
  * the split platform's mean daily weight share (all pieces together), from the index's own
    `_source_weights`
  * Kendall τ against the baseline
  * the platform-strong target's rank gain, and the largest rank gain of anyone
* **Control** for every run: the platform is replaced by **one** piece with the same noise (k = 1).
  This is the same distortion with no extra votes. It never raises the share: for example Wikipedia
  σ = 0.25 gives 0.295 → 0.289, and σ = 0.5 gives 0.273. So the gains below come from the extra votes, not from the noise.

## Numbers (all measured, α = 0 unless stated)

Wikipedia (move R² between pieces in brackets):

| k | σ = 0.15 | σ = 0.2 | **σ = 0.25** | σ = 0.3 | σ = 0.5 |
|---|---|---|---|---|---|
| 2 | share .316 (R² .25) | .328 (.13) | .342 (.07) | .360 | .447 |
| 3 | .330 (.23) | .363 (.11) | .413 (.06) | .488 | .682 |
| 5 | .352 (.24) | .499 (.12) | **.722 (.067)**, τ .786, target #151→#82 | .835 | .828 |
| 10 | .416 (.25) | .867 (.13) | **.917 (.071)**, τ .704, target #151→#55 | .918 | .910 |

* **The floor is the cliff.** For k = 5, going from σ = 0.15 (R² 0.24, `sim_move` 0.11) to σ = 0.25
  (R² 0.067, `sim_move` 0) takes the share from 0.35 to 0.72. The attacker gains almost everything
  in the last step under the floor.
* **More noise beyond the floor is not much better, and eventually worse.** At σ ≥ 0.75 agreement
  starts to fall. Best σ: 0.25–0.4 for Wikipedia, 0.75–1.0 for Bluesky, 1.5 for GDELT. GDELT's
  moves are more event-driven, so it needs more noise to decorrelate.
* **Other platforms:**
  * Bluesky k = 10, σ = 0.75: share 0.318 → **0.893**, τ 0.755, someone gains 100 places.
  * GDELT k = 10, σ = 1.5: 0.263 → 0.892, τ 0.66.
  * **Hacker News cannot be split this way.** Most of its values are 0, and multiplicative noise
    leaves zeros and ties intact. Piece move R² stays ≥ 0.99 at every σ, and the share stays
    0.126–0.129.
* **Persistent noise mixed in (α = 0.5)** changes little. It needs a slightly larger σ, and the
  peak is the same: Wikipedia k = 10 reaches 0.919.
* **Who gains.** The split platform's ordering takes over the index. Wikipedia's most
  over-represented person relative to the index is also the largest gainer of all at k = 5 and 10.
  So a client who is strong on one platform can be lifted by the platform operator without
  touching that client's numbers.

## What is NOT a defense: smoothing the floor (D1)

research/v2/W9-W10-redteam.md proposed D1: replace the floor with a continuous map. Measured with
`_COMOVE_FLOOR = 0` (`sim_move = R²`, monkeypatched; [rt-split-floor-d1.txt](rt-split-floor-d1.txt)):

* Wikipedia k = 5, σ = 0.25: share **0.656** (v1: 0.722), largest gain 60.
* Wikipedia k = 10, σ = 0.25: **0.888** (v1: 0.917).
* Wikipedia k = 10, σ = 0.5: 0.909.

The attacker simply adds more noise, which drives R² to about 0.005, and the floor no longer
matters. **The floor is the visible edge, but the real hole is that every pairwise statistic that
compares *single-day* data or *daily moves* can be drowned in fresh noise.** D1 is still worth
doing for other reasons, but it does not close A2.

## A defense with no tunable cutoff (prototype, measured)

**Time-averaged residual similarity, `sim_level`.** Average each source's daily residual (its
percentile minus the plain mean of all sources that day) over the trailing 30 days the index
already uses. Then take `max(0, Pearson)` of two sources' averaged residuals across people, and use
`sim = max(sim_day, sim_move, sim_level)`.

* Fresh noise averages out over 30 days: its variance falls by 1/30, the variance of a mean
  ([standard error](https://en.wikipedia.org/wiki/Standard_error)).
* The split platform's persistent deviation from everyone else does not average out, so its pieces
  look alike again.
* Independent platforms keep their own persistent deviations, and those are negatively correlated
  against a mean that contains both.
* There is no new constant. The 30 days are the existing `_MEMORY` window.

Prototype: [scripts/redteam_split_floor_defense.py](../../scripts/redteam_split_floor_defense.py),
which monkeypatches `_comovement` in its own process only. Output:
[rt-split-floor-defense.txt](rt-split-floor-defense.txt).

| | v1 share | with `sim_level` |
|---|---|---|
| honest data: every honest pair's mean `sim_level` | n/a | **0.000** (τ vs v1 = 1.000; shares unchanged) |
| Wikipedia k = 5, σ = .25 | .722 | **.373** (largest gain 13) |
| Wikipedia k = 10, σ = .25 | .917 | **.455** (largest gain 30) |
| Wikipedia k = 3, σ = .5 | .682 | **.291** (no extra share) |
| Bluesky k = 10, σ = .75 | .893 | **.437** |
| GDELT k = 10, σ = 1.5 | .892 | **.448** |

## Residual risk

* **`sim_level` halves the attack but does not end it.** The remaining excess, for example
  0.455 vs 0.295, comes from the 30-day mean still carrying σ²/30 of noise.
* **Random-walk noise defeats `sim_level`.** The counter-move is to make the noise a random walk
  (`walk=True`). The moves stay independent and the levels persist, so the 30-day mean no longer
  averages out. Measured with the defense on, Wikipedia k = 10: σ = 0.05 → share 0.533,
  σ = 0.1 → 0.612, σ = 0.25 → 0.775. Without the defense, the walk at σ = 0.25 gives 0.753 (v1
  pieces' move R² 0.149). The cost to the attacker is that the pieces drift further from the truth
  every day (spread σ√t), so the attack degrades over long horizons. Over one month it still works.
* **The structural fix is at admission, not in the statistics.** The attacker here is a legitimate,
  admitted operator splitting its own reporting. Any data-only signature can be noised past, and
  this generalises Douceur's result for identities
  ([Douceur 2002](https://www.microsoft.com/en-us/research/publication/the-sybil-attack/)). The
  cutoff-free rule that closes it completely is **one vote per admitted operator**:
  * every source registers its operator
  * the sources of one operator are merged into one entry before Step 3, as exact copies already
    are, and share its vote
  This is the provenance gate of research/v2/redteam-fixes/rt-sybil.md option A, applied at
  operator level. It is untested end to end, because the committed registry has one source per
  operator.
* Not measured: noise only on some days, and splits that also delete people from some pieces.

## Reproduce

    PYTHONPATH=. uv run python scripts/redteam_split_floor_search.py > redteam/round2/rt-split-floor-grid.tsv   # ~8 min, 8 cores
    PYTHONPATH=. uv run python scripts/redteam_split_floor_defense.py                                          # ~1 min
    uv run pytest tests/redteam/test_r2_split_under_floor.py -q
