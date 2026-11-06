# 2026-11-05 build-core (attempt 3)

## What was done
- `popindex/index.py`: source-agnostic scoring. Per (source, day) fair rank percentile r/(n+1);
  sources with identical percentile maps on a day share one vote (weight 1/k); daily score =
  weighted mean over the sources a person appears on; period score = sum of daily scores / days
  in window (absent days = 0); `rank` sorts by score desc, ties by person_id.
- `popindex/sources/__init__.py`: `registry()` auto-discovers modules (pkgutil, skips `_*`) with `SOURCE`.
- `popindex/sources/_snapshot.py`: `SnapshotSource(name)` reads `data/snapshots/<name>.csv[.gz]`
  (person_id,date,value) offline; `.meta()` reads `<name>.meta.json`.
- `data/reference/WINDOW`: canonical window 2025-01-01..2026-10-31.
- `METHOD.md` (Definition: one plain paragraph, 114 words), `tests/test_index.py` (10 unit tests).

## What was learned
- A median aggregate across sources fails the "50x real gain must register" test (median doesn't
  move if the boosted platform is already above the median); a mean of bounded percentiles does,
  while still bounding any one platform's influence to 1/m.
- Exact duplicate grouping makes the "split into 5 sub-sources" test exactly invariant.
- Defining period_score as sum(daily)/n_days makes monthly-from-daily vs direct identical by construction.

## Dead ends / feedback from earlier attempts
- Attempts 1-2 were rejected on the Definition wording: "cannot single out a winner" was false for
  2-3 person platforms (they still give 1/3, 2/3 etc.) and the sentence was jargon-heavy. Now it says a
  tiny platform "can't give scores near 0 or 1", which is what r/(n+1) really does.

## Open for later tasks
- No source plugins exist yet; `test_at_least_three_real_platforms` needs ≥3 modules like
  `SOURCE = SnapshotSource("wikipedia")` plus snapshot files.
- Known limits for red team (METHOD.md "Known limits"): splits that reorder people get extra votes;
  a sock-puppet platform with many fake people can give its client a high percentile (one vote).
