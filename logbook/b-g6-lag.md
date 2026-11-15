# b-g6-lag: headline lag guard (W5 Q4 (a))

## What was done

Implemented `decisions/w5-update.md` Q4 (a) / gap G-6: `popindex/update.py::_latest_payload`
no longer publishes the newest day that has any data. The headline day is the
latest day D for which every active scored source that covers D has stored
valued data, or an explicit `missing` marker whose 30-day retry window has
closed. Sources with no state yet, and days before a source's genesis, do not
block D. `history.csv.gz` still lists every scored day.

## Code

- `popindex/update.py`: `_source_delivered_days`, `_publishable_headline_day`,
  and lag-aware `_latest_payload` / `_recompute` / `scores_as_of`.
- `popindex/storage.py`: `recorded_missing(..., as_of=)` so as-of rebuilds use
  the same missing markers the run would have known.
- Offline test `test_headline_waits_for_every_source_then_advances`: one source
  a day behind keeps the headline on the earlier day; after catch-up it advances.
- CLI end-to-end expectation updated: offline headline is `2026-10-31` (v1
  sources), not max(mastodon/ccnews).
- Docs: `docs/v2-tools.md`, `docs/daily-update.md`, `METHOD.md`.

## Assumptions

- "Active source" = scored names from `_scored_names` (same set as scoring).
- Pre-genesis days do not require delivery from a late-starting source
  (mastodon/ccnews do not block 2026-10-31).
- Option (a)'s research shorthand "max lag (2 days) old" is implemented as the
  decision's idea sentence: wait until every covering platform has reported,
  which under normal lags is at least max lag old and also covers a source that
  is simply late past its lag.

## Checks

- `uv run pytest tests/test_update.py tests/test_update_backfill.py … -m 'not slow'`
  passed locally before the full fast suite.
