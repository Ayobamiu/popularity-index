# Popularity Index: Method

## Definition

Each day, for each platform, we line up the people it measures from least to most attention. Each person gets a score between 0 and 1 showing how far up that line they stand; not appearing on a platform scores 0 there. Only the order counts, so units don't matter, and whoever is already first gains nothing from more fake views. Each platform's vote is weighted by how well its order agrees with the other platforms, and platforms that move in lockstep (copies or splits of one measurement) share one vote. A person's daily score is the weighted average of their platform scores. A period's score averages its daily scores, counting days the person appears nowhere as zero.

## Details

Notation: an observation is `(person p, source s, day d, value v)`. Code: `popindex/index.py`.

### Step 1: cells

Values are summed per cell `(s, d, p)`. Non-finite or negative values are dropped (a broken or
malicious feed can't inject NaN or negative attention). A *cell* is one source on one day.

### Step 2: within-cell percentile (unit-free, saturating, small-cell shrinkage)

Inside cell `(s, d)` with `n` people, sort by value; person with (average, for ties) rank
`r ∈ {1..n}` (1 = least attention) gets

    q(s, d, p) = r / (n + 1)          (always strictly inside (0, 1))

* **Unit change** (views vs. thousands of views, or any strictly increasing re-expression such as
  log): ranks are unchanged, so `q` is unchanged, so every score is bit-for-bit identical.
* **Single-platform bot pump**: once the target is #1 on that platform, `q = n/(n+1)` and no
  amount of extra fake attention moves it further. A 1e3x and a 1e6x pump give the same score.
  On a platform with `n` people, a pump can raise one person's `q` by at most `1 - 1/(n+1)`.
* **Sock-puppet / tiny platform**: a 1-person cell gives exactly `1/2`; a 2-person cell gives
  `1/3, 2/3`; a 3-person cell `1/4, 1/2, 3/4`. A tiny platform cannot award extreme values, so it
  can't push anyone to the very top or bottom. (It is still one vote among the person's platforms;
  see "Known limits".)

### Step 3: source weights (agreement / redundancy)

On day `d`, every source `s` gets a weight `w_s = A_s / R_s`, refined for 4 rounds because each
source is compared with a consensus built from the current weights (start: all 1). Let `q_s` be the
source's percentiles over all people of the day (0 where it doesn't report the person).

* **Agreement** `A_s = max(0, Spearman(q_s, consensus of the other sources))`, computed over the
  people `s` reports that at least one other source also reports (`A_s = 0` if fewer than 3).
  *Sock puppets*: a platform whose people exist nowhere else corroborates nothing and gets
  `A = 0`; one that lists real people in an order unlike everyone else's (e.g. inverted to bury
  rivals) has negative correlation and gets `A = 0`. Spearman (ranks) rather than Pearson so one
  wildly pumped person changes `A` by one place's worth only. If no source agrees with any other
  (e.g. two platforms, two people), all get `A = 1`.
* **Redundancy** `R_s = 1 + Σ_{t≠s} sim(s, t)`, `sim = max(0, Pearson(q_s − c, q_t − c))` over the
  people both report, `c` = weighted consensus (`sim = 1` for identical percentile maps).
  *Splits*: one platform reported as `k` sub-sources, exactly or with independent noise (±5–20%),
  deviates from the consensus in lockstep, so the pieces have `sim ≈ 1` and share about one vote.
  Independent platforms have uncorrelated deviations: the fame they all see is in `c`, not in the
  residuals, so they keep `R ≈ 1` however strongly they correlate with each other.
  Agreement is settled before residuals are compared (the first round treats only exact copies as
  redundant), so an outlier's pattern is discounted before it can make honest sources look alike.

### Step 4: daily score

    D(p, d) = Σ_s w_s · q(s, d, p) / Σ_s w_s      over every source s of day d (q = 0 if p is absent)

* **Missing from a platform counts as 0 there.** Not being on a platform is the least attention it
  can show, so deleting yourself from a weak platform can never raise your score (red team attack d:
  under the old "average only where present" rule, #25 rose to #17 by keeping only their best
  platform). A person missing from a platform is still scored, just lower.
* **Pump can't reach the top**: one platform holds about `1/m` of the weight, so it moves `D` by at
  most about `1/m`. A median person pumped to the top of one of four platforms stays mid-table.
* **Responsiveness**: the mean moves whenever any one platform's rank moves, so a real 50x gain on
  one platform that lifts someone's rank there always raises their score.
* **New platforms**: nothing in this computation knows any platform's name or scale. A source
  invented in 2031 is just another cell family, weighted by the same agreement/redundancy rule.

### Step 5: period score (monthly, or any window)

    P(p, [a, b]) = Σ_{d=a..b} D(p, d) / (b − a + 1)     with D(p, d) = 0 on days p appears nowhere

`period_score` is literally the sum of `daily_scores` over the window divided by the number of
calendar days, so **monthly-from-daily equals monthly-direct** exactly (same ranking), not just
approximately. Days on which a person appears on no platform count as zero: being invisible
everywhere is the lowest possible attention, and it stops someone from scoring a high average
from a single good day. Everyone with at least one observation in the window is returned.

### Ranking

`rank(scores)` sorts by score descending, ties (and NaN, placed last) broken by `person_id`
ascending, so output is fully deterministic.

### Why a percentile mean rather than log-shares

Log-share relative to the source's daily median is also unit-free, but it is unbounded above:
a 1e6x pump keeps adding `log(1e6)`. Capping it re-introduces a tuning constant. Ranks are
bounded by construction, need no constants, and are invariant to *any* monotone re-scaling of
a platform, not just multiplication.

### Known limits (see redteam/REPORT.md)

* **Sybil majority**: an attacker who controls many sources that share a fake population, order it
  differently from one another, and all put their client first can still outvote the real
  platforms partly (10 such sources: median person #25 to #9). No source-agnostic statistic can
  tell "many independent platforms" from "many fabricated independent-looking platforms"; source
  admission (public, verifiable feeds) is the real defense.
* **Partial copies**: a source that copies the real consensus order and lies only about its
  client agrees with everyone, so it earns a full vote; the lie is bounded like a single-platform
  pump (rank-capped, about `1/m` of the score).
* **Absent = 0** penalizes people a platform cannot measure for technical reasons (e.g. no
  article yet). Sources should report people they track with value 0 rather than drop them.
* Ranks discard magnitude: the gap between #1 and #2 on a platform counts the same as between
  #50 and #51. This is the price of being unit-free and saturating.

## Validation

### Event spikes

An event on day `d` for person `p` counts as detected ("spike") when the highest daily score in
`[d−3, d+3]` exceeds `p`'s median daily score over the 30 days before that window (`[d−33, d−4]`,
clipped to the reference window) by more than 0.03. Days with no score count as 0, exactly as
`period_score` treats days a person appears nowhere. A flat series (max equals median) always
fails, as does any event week whose scores stay within 0.03 of the trailing median. The 0.03
margin is about one typical day-to-day move of a daily score (measured median 0.036 on the v1
snapshots), so the test asks whether the event week moves the person by more than ordinary daily
jitter. Code: `popindex/validate.py::is_spike`; `run()` reports the fraction detected as
`event_recall` over `data/reference/events.csv`. Measured on v1: 35 of 41 events detected (recall
0.854). For calibration, about 0.71 of random person-weeks also clear the bar, because daily scores
are noisy on bursty sources — the test is weak in absolute terms, though it fails flat series and
sub-margin wiggles by construction. Smoothing bursty counts to cut daily-score noise is future work.

### CLI trends (`python -m popindex rank`)

Each row reports the daily score on the latest committed day `D`, plus `day_change = score(D) −
score(D−1)` and `month_change = score(D) − score(D−30)`, with a missing day counting as 0. Rows
are sorted by score descending. `D` is the maximum observation date across the registry snapshots.
Code: `popindex/__main__.py::rank_rows`.
