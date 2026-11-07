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

**FAIL** — mean rho 0.611 (bar 0.60); skipped 0/88 (max share 0.10).

## Per-source means (floor 0.50)

| source | mean rho | months | verdict |
|---|---|---|---|
| bluesky | 0.742 | 22/22 | pass |
| gdelt | 0.611 | 22/22 | pass |
| hackernews | 0.438 | 22/22 | FAIL |
| wikipedia | 0.653 | 22/22 | pass |

## Per-cell rho

| month | bluesky | gdelt | hackernews | wikipedia |
|---|---|---|---|---|
| 2025-01 | 0.731 | 0.625 | 0.472 | 0.629 |
| 2025-02 | 0.756 | 0.653 | 0.460 | 0.696 |
| 2025-03 | 0.739 | 0.648 | 0.377 | 0.663 |
| 2025-04 | 0.757 | 0.646 | 0.402 | 0.673 |
| 2025-05 | 0.742 | 0.607 | 0.420 | 0.651 |
| 2025-06 | 0.767 | 0.617 | 0.391 | 0.662 |
| 2025-07 | 0.734 | 0.599 | 0.433 | 0.613 |
| 2025-08 | 0.714 | 0.592 | 0.445 | 0.623 |
| 2025-09 | 0.735 | 0.602 | 0.458 | 0.613 |
| 2025-10 | 0.731 | 0.604 | 0.507 | 0.638 |
| 2025-11 | 0.742 | 0.584 | 0.527 | 0.639 |
| 2025-12 | 0.745 | 0.638 | 0.471 | 0.654 |
| 2026-01 | 0.701 | 0.552 | 0.411 | 0.610 |
| 2026-02 | 0.742 | 0.592 | 0.421 | 0.625 |
| 2026-03 | 0.743 | 0.620 | 0.412 | 0.676 |
| 2026-04 | 0.753 | 0.601 | 0.403 | 0.681 |
| 2026-05 | 0.745 | 0.628 | 0.467 | 0.684 |
| 2026-06 | 0.764 | 0.660 | 0.406 | 0.700 |
| 2026-07 | 0.777 | 0.609 | 0.412 | 0.676 |
| 2026-08 | 0.725 | 0.594 | 0.400 | 0.623 |
| 2026-09 | 0.742 | 0.591 | 0.478 | 0.682 |
| 2026-10 | 0.733 | 0.585 | 0.460 | 0.645 |
