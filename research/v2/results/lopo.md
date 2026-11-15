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

**FAIL** — mean rho 0.587 (bar 0.60); skipped 0/88 (max share 0.10).

## Per-source means (floor 0.50)

| source | mean rho | months | verdict |
|---|---|---|---|
| bluesky | 0.696 | 22/22 | pass |
| gdelt | 0.562 | 22/22 | pass |
| hackernews | 0.402 | 22/22 | FAIL |
| wikipedia | 0.688 | 22/22 | pass |

## Per-cell rho

| month | bluesky | gdelt | hackernews | wikipedia |
|---|---|---|---|---|
| 2025-01 | 0.677 | 0.578 | 0.445 | 0.662 |
| 2025-02 | 0.716 | 0.605 | 0.457 | 0.720 |
| 2025-03 | 0.692 | 0.589 | 0.350 | 0.694 |
| 2025-04 | 0.715 | 0.598 | 0.356 | 0.708 |
| 2025-05 | 0.712 | 0.584 | 0.391 | 0.690 |
| 2025-06 | 0.740 | 0.576 | 0.375 | 0.683 |
| 2025-07 | 0.699 | 0.574 | 0.391 | 0.657 |
| 2025-08 | 0.667 | 0.550 | 0.400 | 0.668 |
| 2025-09 | 0.696 | 0.576 | 0.430 | 0.671 |
| 2025-10 | 0.697 | 0.578 | 0.468 | 0.679 |
| 2025-11 | 0.692 | 0.529 | 0.491 | 0.672 |
| 2025-12 | 0.695 | 0.562 | 0.423 | 0.683 |
| 2026-01 | 0.653 | 0.502 | 0.371 | 0.640 |
| 2026-02 | 0.691 | 0.560 | 0.386 | 0.675 |
| 2026-03 | 0.685 | 0.544 | 0.366 | 0.701 |
| 2026-04 | 0.712 | 0.519 | 0.358 | 0.702 |
| 2026-05 | 0.707 | 0.578 | 0.437 | 0.706 |
| 2026-06 | 0.713 | 0.589 | 0.387 | 0.721 |
| 2026-07 | 0.728 | 0.545 | 0.356 | 0.709 |
| 2026-08 | 0.660 | 0.527 | 0.339 | 0.671 |
| 2026-09 | 0.693 | 0.567 | 0.448 | 0.724 |
| 2026-10 | 0.671 | 0.535 | 0.423 | 0.691 |
