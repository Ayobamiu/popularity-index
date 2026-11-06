# Popularity Index: Method

## Definition

Each day, for each platform, we line up the people it measures from least to most attention. Each person gets a score between 0 and 1 showing how far up that line they stand. Only the order counts, so units don't matter, and whoever is already first gains nothing from more fake views. A platform covering very few people can't give scores near 0 or 1. Platforms listing exactly the same people in the same order count as one. A person's daily score is the average of their platform scores, using only platforms where they appear. A month's (or any period's) score averages its daily scores, counting days the person appears nowhere as zero.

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

### Step 3: duplicate sources share one vote

On day `d`, sources whose percentile maps `{p: q}` are identical (same people, same `q`, compared
after rounding to 9 decimals) are treated as one measurement reported in pieces. Each of the `k`
members of such a group gets weight `w_s = 1/k`; every other source has `w_s = 1`.

* **Sub-source split** (one platform reported as five sub-platforms with the same ordering, e.g.
  values / 5): the five pieces together carry exactly the weight of the original, so the
  ranking is unchanged.

### Step 4: daily score

    D(p, d) = Σ_s w_s · q(s, d, p) / Σ_s w_s      over sources s on which p appears on day d

* **Missing from a platform** is handled explicitly: the person's average is taken over the
  platforms where they appear, not padded with a 0 (absence from a platform's feed usually means
  "not tracked there", e.g. no account, not "zero attention"). A person missing from one platform
  still gets a finite score.
* **Pump can't reach the top**: with `m` platforms, one platform moves `D` by at most `1/m` of its
  range. A median person (≈ 0.5 everywhere) pumped to the top of one of four platforms gets
  ≈ (0.98 + 3·0.5)/4 ≈ 0.62, far below genuinely famous people who are near the top everywhere.
* **Responsiveness**: the mean (unlike a median) moves whenever any one platform's rank moves,
  so a real 50x gain on one platform that lifts someone's rank there always raises their score.
  The gain is bounded by the rank they can reach, which is what makes it un-gameable.
* **New platforms**: nothing in this computation knows any platform's name or scale. A source
  invented in 2031 is just another cell family.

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

### Known limits (for the red team)

* Duplicate detection is exact: a platform split into sub-sources that order people *differently*
  (e.g. by region) gains extra votes. Mitigation candidate: weight by inverse rank-correlation.
* A person tracked on only one platform has a daily score equal to that platform's percentile.
  A sock-puppet platform listing only its client among many fake people could give that client
  a high `q`; it is limited only by being one vote among the client's other platforms.
* Ranks discard magnitude: the gap between #1 and #2 on a platform counts the same as between
  #50 and #51. This is the price of being unit-free and saturating.
