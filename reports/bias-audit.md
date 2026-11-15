# Shared-bias audit

W8 diagnostic per `research/v2/W8-bias.md`. **Informational only** — gaps are
reported, not gated. Reference tables (UN population R1, Pantheon R2) audit the
index; they never enter `period_score`. This run changes no scores.

Measured: **2026-11-14** (G-8 re-run under live W4 weights + W3 redirects + W1
reference pool). Prior committed run: 2026-11-07 (pre-W4/W3).

Window: 2025-01-01..2026-10-31; sources: bluesky, gdelt, hackernews, wikipedia;
observations: 558180; ranked people: 210.

## Assumptions

- Q1: compare to both R1 and R2 every time (research recommendation; no decisions/ yet).
- Q2: informational only — no CI fail/pass bar.
- Q3: Wikidata P21 snapshot committed for audit joins only.
- R3 (Wikidata universe prior) deferred until W1 open universe.
- M5 (location lens) deferred until W6 ships.

## M1 — Composition vs reference

Eligible universe vs top-100 (top-1000 equals the universe while n ≤ 1000).

| slice | n | TV region (R1) | TV gender (R2) | US | Anglo | male | tech+internet |
|---|---:|---:|---:|---:|---:|---:|---:|
| universe | 210 | 0.554 | 0.019 | 27.1% | 50.0% | 72.9% | 12.4% |
| top-100 | 100 | 0.663 | 0.008 | 36.0% | 67.0% | 75.0% | 5.0% |

Largest absolute region gaps (top-100 − R1 world population share):

- Asia: -0.510
- Americas: +0.381
- Europe: +0.238
- Africa: -0.153
- Oceania: +0.044

Largest gender gaps (top-100 − R2 Pantheon):

- male: +0.008
- other: -0.006
- female: -0.002

Population-normalised country presence (top-100 share / world pop share), highest:

- BB: 286.59×
- IS: 208.79×
- IE: 46.71×
- SI: 38.20×
- GB: 20.03×
- NZ: 15.64×
- NO: 14.66×
- CA: 12.35×
- AU: 12.24×
- RS: 11.95×

## M2 — Leave-one-platform-out (composition movement)

Rebuild the headline with each source removed. High Spearman + tiny composition
deltas ⇒ remaining platforms still share the skew.

| held out | Spearman vs full | top-100 order-flip frac | Δ TV region | Δ Anglo | Δ tech+internet |
|---|---:|---:|---:|---:|---:|
| bluesky | 0.967 | 0.129 | -0.010 | -0.010 | +0.010 |
| gdelt | 0.959 | 0.166 | +0.010 | -0.030 | +0.010 |
| hackernews | 0.996 | 0.048 | +0.000 | -0.010 | -0.010 |
| wikipedia | 0.955 | 0.169 | +0.020 | +0.010 | +0.040 |

## M3 — Cross-platform agreement of demographic tilt

Each platform's own top-100 (raw totals) vs the same references. High mean
Western/male/tech gaps **and** high pairwise gap correlation ⇒ shared bias.

| platform | TV region | US | Anglo | male | tech+internet |
|---|---:|---:|---:|---:|---:|
| bluesky | 0.673 | 40.0% | 65.0% | 75.0% | 8.0% |
| gdelt | 0.633 | 35.0% | 67.0% | 77.0% | 9.0% |
| hackernews | 0.613 | 39.0% | 64.0% | 81.0% | 15.0% |
| wikipedia | 0.653 | 33.0% | 60.0% | 77.0% | 7.0% |

Mean pairwise Pearson of gap vectors: 0.990.

Pairwise Pearson:

- bluesky vs gdelt: 0.992
- bluesky vs hackernews: 0.984
- bluesky vs wikipedia: 0.991
- gdelt vs hackernews: 0.988
- gdelt vs wikipedia: 0.999
- hackernews vs wikipedia: 0.986

## M4 — Monthly series (top-100)

| month | TV region | TV gender | US | Anglo | male | tech+internet |
|---|---:|---:|---:|---:|---:|---:|
| 2025-01 | 0.643 | 0.018 | 34.0% | 64.0% | 76.0% | 6.0% |
| 2025-02 | 0.663 | 0.008 | 35.0% | 66.0% | 75.0% | 5.0% |
| 2025-03 | 0.633 | 0.008 | 35.0% | 64.0% | 74.0% | 7.0% |
| 2025-04 | 0.653 | 0.018 | 36.0% | 67.0% | 76.0% | 7.0% |
| 2025-05 | 0.653 | 0.008 | 37.0% | 66.0% | 74.0% | 6.0% |
| 2025-06 | 0.663 | 0.018 | 35.0% | 65.0% | 73.0% | 6.0% |
| 2025-07 | 0.653 | 0.008 | 36.0% | 66.0% | 74.0% | 5.0% |
| 2025-08 | 0.653 | 0.018 | 36.0% | 66.0% | 76.0% | 6.0% |
| 2025-09 | 0.673 | 0.028 | 36.0% | 66.0% | 77.0% | 5.0% |
| 2025-10 | 0.633 | 0.008 | 33.0% | 61.0% | 75.0% | 5.0% |
| 2025-11 | 0.653 | 0.008 | 31.0% | 63.0% | 75.0% | 6.0% |
| 2025-12 | 0.643 | 0.028 | 34.0% | 64.0% | 77.0% | 6.0% |
| 2026-01 | 0.643 | 0.028 | 36.0% | 64.0% | 77.0% | 7.0% |
| 2026-02 | 0.653 | 0.038 | 38.0% | 65.0% | 78.0% | 8.0% |
| 2026-03 | 0.653 | 0.018 | 36.0% | 65.0% | 76.0% | 7.0% |
| 2026-04 | 0.653 | 0.018 | 36.0% | 65.0% | 76.0% | 7.0% |
| 2026-05 | 0.653 | 0.028 | 33.0% | 64.0% | 77.0% | 5.0% |
| 2026-06 | 0.673 | 0.028 | 34.0% | 66.0% | 77.0% | 5.0% |
| 2026-07 | 0.673 | 0.018 | 34.0% | 65.0% | 73.0% | 5.0% |
| 2026-08 | 0.663 | 0.008 | 33.0% | 66.0% | 74.0% | 4.0% |
| 2026-09 | 0.673 | 0.018 | 34.0% | 63.0% | 73.0% | 5.0% |
| 2026-10 | 0.673 | 0.008 | 30.0% | 62.0% | 75.0% | 5.0% |

## References

- R1: `data/reference/un_population_2023.csv (+ un_m49_regions.csv)`
- R2: `data/reference/pantheon_ref_shares.csv` (CC BY-SA 4.0; Yu et al. 2016)
- Attributes: `data/reference/people.csv + wikidata_attributes.csv + pantheon.csv`

Machine-readable twin: `reports/bias-audit.json`.
