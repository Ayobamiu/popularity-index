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
| bluesky | 0.742 | 22/22 | pass |
| gdelt | 0.609 | 22/22 | pass |
| hackernews | 0.438 | 22/22 | FAIL |
| wikipedia | 0.650 | 22/22 | pass |

## Per-cell rho

| month | bluesky | gdelt | hackernews | wikipedia |
|---|---|---|---|---|
| 2025-01 | 0.732 | 0.624 | 0.471 | 0.624 |
| 2025-02 | 0.756 | 0.651 | 0.460 | 0.693 |
| 2025-03 | 0.739 | 0.645 | 0.377 | 0.659 |
| 2025-04 | 0.758 | 0.643 | 0.402 | 0.666 |
| 2025-05 | 0.745 | 0.602 | 0.420 | 0.647 |
| 2025-06 | 0.768 | 0.615 | 0.391 | 0.662 |
| 2025-07 | 0.735 | 0.597 | 0.433 | 0.611 |
| 2025-08 | 0.716 | 0.589 | 0.445 | 0.622 |
| 2025-09 | 0.736 | 0.600 | 0.458 | 0.612 |
| 2025-10 | 0.731 | 0.605 | 0.507 | 0.636 |
| 2025-11 | 0.743 | 0.583 | 0.526 | 0.637 |
| 2025-12 | 0.745 | 0.636 | 0.471 | 0.652 |
| 2026-01 | 0.702 | 0.552 | 0.412 | 0.609 |
| 2026-02 | 0.741 | 0.592 | 0.422 | 0.624 |
| 2026-03 | 0.742 | 0.618 | 0.412 | 0.674 |
| 2026-04 | 0.753 | 0.598 | 0.404 | 0.678 |
| 2026-05 | 0.745 | 0.626 | 0.468 | 0.682 |
| 2026-06 | 0.765 | 0.659 | 0.407 | 0.698 |
| 2026-07 | 0.777 | 0.608 | 0.411 | 0.674 |
| 2026-08 | 0.724 | 0.592 | 0.401 | 0.620 |
| 2026-09 | 0.741 | 0.589 | 0.478 | 0.679 |
| 2026-10 | 0.732 | 0.583 | 0.460 | 0.644 |
