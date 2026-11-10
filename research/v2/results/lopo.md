# Leave-one-platform-out (LOPO) results

W7 check M1 per `research/v2/W7-preregistration.md` (thresholds fixed before
measuring; this report never moves them). For each source and each calendar
month, the index is rebuilt from all other sources (`period_score`, weights
recomputed without the held-out source) and Spearman-correlated against the
held-out source's monthly raw totals, over the union of both sides' people
(0 where a side lacks the person). Cells under 50 people are skipped.

Window: 2025-01-01..2026-10-31 (22 months);
sources: bluesky, gdelt, hackernews, wikipedia;
observations: 558180.

## Verdict

**FAIL** — mean rho 0.610 (bar 0.60); skipped 0/88 (max share 0.10).

## Per-source means (floor 0.50)

| source | mean rho | months | verdict |
|---|---|---|---|
| bluesky | 0.755 | 22/22 | pass |
| gdelt | 0.611 | 22/22 | pass |
| hackernews | 0.435 | 22/22 | FAIL |
| wikipedia | 0.640 | 22/22 | pass |

## Per-cell rho

| month | bluesky | gdelt | hackernews | wikipedia |
|---|---|---|---|---|
| 2025-01 | 0.742 | 0.625 | 0.468 | 0.617 |
| 2025-02 | 0.767 | 0.650 | 0.457 | 0.682 |
| 2025-03 | 0.753 | 0.643 | 0.374 | 0.646 |
| 2025-04 | 0.772 | 0.645 | 0.398 | 0.659 |
| 2025-05 | 0.758 | 0.607 | 0.418 | 0.639 |
| 2025-06 | 0.772 | 0.617 | 0.389 | 0.656 |
| 2025-07 | 0.748 | 0.599 | 0.428 | 0.603 |
| 2025-08 | 0.726 | 0.590 | 0.441 | 0.614 |
| 2025-09 | 0.748 | 0.603 | 0.456 | 0.608 |
| 2025-10 | 0.745 | 0.605 | 0.504 | 0.627 |
| 2025-11 | 0.753 | 0.586 | 0.522 | 0.626 |
| 2025-12 | 0.755 | 0.638 | 0.466 | 0.641 |
| 2026-01 | 0.720 | 0.556 | 0.407 | 0.595 |
| 2026-02 | 0.758 | 0.589 | 0.414 | 0.614 |
| 2026-03 | 0.756 | 0.620 | 0.412 | 0.662 |
| 2026-04 | 0.772 | 0.598 | 0.402 | 0.666 |
| 2026-05 | 0.762 | 0.634 | 0.467 | 0.670 |
| 2026-06 | 0.777 | 0.661 | 0.405 | 0.682 |
| 2026-07 | 0.792 | 0.610 | 0.408 | 0.655 |
| 2026-08 | 0.738 | 0.596 | 0.397 | 0.607 |
| 2026-09 | 0.753 | 0.591 | 0.475 | 0.672 |
| 2026-10 | 0.743 | 0.585 | 0.457 | 0.635 |
