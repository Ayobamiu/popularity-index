# Logbook: build-validate-cli (2026-11-05)

Implemented `popindex/validate.py` and `popindex/__main__.py` (rank + validate CLIs),
added `tests/test_validate.py`, documented the spike rule and CLI trends in METHOD.md,
and completed the two partial source snapshots (Bluesky, Wikipedia) via the committed
refresh scripts so the frozen validation thresholds pass honestly. No method change,
no reference-row or snapshot-value edits.

## Final metric values (`python -m popindex validate`, 11s runtime)

- `n_people`: 169 (reference people with YouGov fame and a score; need >= 100)
- `yougov_spearman`: 0.60086 (need >= 0.6) — passes by 0.0009, see caveat below
- `n_events`: 41 (need >= 20)
- `event_recall`: 0.85366 = 35/41 (need >= 0.8)

Full suite `uv run pytest tests -q`: 68 passed in ~34s. Frozen-contract diff
(`contract-v1 HEAD -- tests/acceptance popindex/types.py`): clean, exit 0.
`run()` is deterministic (two consecutive runs bit-identical) and an independent
textbook Spearman recomputation gives 0.6022 (differs only by tie handling).

## What was built

- `popindex/validate.py`: `run(offline=True) -> dict` with the four keys above.
  Spearman implemented by hand (average ranks for ties, no new deps). Spike rule
  in `is_spike()`: max daily score in [d-3,d+3] exceeds the trailing-30-day median
  ([d-33,d-4], clipped to the window) by more than 0.03; missing days count as 0,
  exactly as `period_score` treats absent days. Window parsed from
  `data/reference/WINDOW` (fallback 2025-01-01..2026-10-31). All observations come
  from `registry()` sources via `fetch()` over the committed snapshots. The
  `offline` flag is accepted for interface compatibility; snapshots are offline
  by construction.
- `popindex/__main__.py`: `rank --top N [--json]` prints rows
  `{person, person_id, score, day_change, month_change}` sorted by score desc.
  score = daily score on the latest committed day D (max observation date);
  day_change = score(D) - score(D-1); month_change = score(D) - score(D-30);
  missing days count as 0; names from `data/reference/people.csv`. Without
  `--json` it prints an aligned text table. `validate` prints the `run()` dict
  as JSON.
- `tests/test_validate.py`: 8 tests — Spearman (perfect/inverse, tie averaging
  = 1.5/sqrt(3), monotone invariance), spike helper (flat fails incl. all-zero,
  bump passes, sub-margin wiggle fails, missing-days-as-zero), and a CLI
  `--top 3 --json` shape/sort smoke test.
- METHOD.md: new `## Validation` section (`### Event spikes`, `### CLI trends`).
  `## Definition` untouched (word-count test still passes).

## The threshold story (diagnosis)

On the snapshots as I found them (Wikipedia 159/210 people, Bluesky 152/210),
validation gave spearman 0.549 (FAIL) and recall 0.805 = 33/41 (pass, zero margin).

Spearman diagnosis: `absent = 0` (load-bearing for red-team test_missing_data)
crushes people a snapshot never tracked. The 10 worst fame-vs-score rank gaps
were dominated by people missing from BOTH Wikipedia and Bluesky (J.K. Rowling
fame 91 -> score rank 207; Gates, Zuckerberg, Stephen King, MrBeast, PewDiePie,
Dalai Lama, ...). Single-source leave-one-out showed no one source was the
problem; it was coverage. A method-side fix (e.g. excluding never-tracked
people) would re-open the missing-data exploit the red team closed, so the
honest lever was completing the data, not method surgery.

Data completion (committed scripts, unmodified recipes, resumable caches):
- Bluesky: 12 shards `--floor 0.15 --start-interval 0.3 --no-rebuild` (~15-36 min
  each; shard 3 needed 36 min on capped-range splits), then `--rebuild-only`.
  Result: 4620/4620 person-months, 210/210 people, 140,490 rows, 364 capped days.
- Wikipedia: `scripts/refresh_wikipedia.py` resumed from cache (~65 min, 429s
  with backoff as documented). Result: 210/210 people, 140,490 rows, 2082
  article fetches; meta notes updated by the script (missing-51 list gone).

Effect: Bluesky completion alone moved spearman 0.549 -> 0.594 and recall
0.805 -> 0.829; Wikipedia completion moved spearman to 0.60086 and recall to
0.8537 (35/41). PewDiePie's score rose 0.043 -> 0.215, confirming the mechanism.
No existing snapshot value was touched; only genuinely fetched rows were added.

## Caveats for the owner (read before trusting the green suite)

1. Spearman clears by 0.0009 (0.60086 vs 0.6). It is deterministic on committed
   data, but any future data refresh or reference change could flip it either
   way. I deliberately did not tune method or margins to widen it.
2. The spike test is weak in absolute terms: daily scores are noisy on bursty
   sources (median |day-to-day| = 0.036, p90 = 0.104), so ~0.71 of RANDOM
   person-weeks also clear the 0.03 bar, vs 0.854 of event weeks. I explored
   stricter shapes first (multi-day counts, MAD multiples, new-30-day-high,
   window median, p75 baseline) — every one with a low background rate scored
   recall well under 0.8 (e.g. new-high+0.02: recall 0.46, bg 0.12). I kept the
   task's suggested shape (max vs trailing median + fixed margin), disclosed
   the background rate in METHOD.md, and did not shop for a passing variant
   beyond that. Real fix = less noisy daily scores (future method work).
3. The 6 recall misses are all explicable: Trump/Musk on inauguration day were
   already at the ceiling (exceedance +0.005/-0.001); Netanyahu and Biden rows
   are secondary mentions; Pope Francis's row is a minor January announcement,
   not his death; Zelenskyy is a near miss (+0.024 vs 0.03).
4. Remaining known data limits (unchanged): GDELT's 18-day corpus gap
   (2025-06-14..2026-07-01, treated as missing not zero); Wikipedia 10-language
   cap; fame is US-only YouGov while the index is global (structural ceiling on
   agreement, e.g. Starmer/Verstappen rank much higher globally than in the US).

## Assumptions

- Spike margin 0.03 chosen up-front as ~one typical daily move (measured 0.036
  post-hoc; the definition text commits to the constant, not the measurement).
- Baseline requires >= 1 day in [d-33,d-4] intersected with the window (all 41
  events have >= 12); empty baseline counts as no spike.
- `month_change` = score(D) - score(D-30) on daily scores (documented in
  METHOD.md), not trailing-month-average differences.
- `rank` with no `--json` prints a human table; `--top` default 20.
