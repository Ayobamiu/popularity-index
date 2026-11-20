# 2026-11-07 — b-w5-backfill: late data, backfills, gaps + scheduling docs

## What was built

Late-data handling in the update path, on top of `b-w5-update`'s updater and
`b-w5-storage`'s vintages. `popindex/index.py` untouched; scores from a fixed
set of observations are unchanged.

- `popindex/storage.py`:
  - `revision_log(source, v2_dir, as_of)` — the revision log, derived from
    vintages (no new mutable file to diverge): one entry per `revised` row,
    per backfilled row, and per upstream deletion, with `prev_value`,
    `first_seen` (retrieval date) and the vintage file. Ordinary on-time rows
    are absent.
  - `gaps(source, v2_dir, through)` — outstanding gap days per source: days
    with no value for anyone that are explicitly marked `missing` or sit
    before the latest valued day (catches silent seed-era GDELT-style days).
  - `recorded_missing(...)` (factored out of `update._recorded_missing`,
    same behaviour) and an `as_of` parameter on `load_observations` that
    folds vintages retrieved on/before X, ignoring derived partitions.
- `popindex/update.py`:
  - Every run report (and run log) now carries per-source `gaps` and the
    run's `largest_revision` (verbatim values + relative change); stdout
    shows the gap count.
  - `scores_as_of(X, ...)` — read-only rebuild of the index as known on X,
    sharing a new `_latest_payload` builder with `_recompute` so the shape
    matches `latest.json` exactly (plus `as_of`).
  - CLI: `update --as-of X` (print as-of index as JSON) and `update --gaps`
    (print gaps per source); both read-only, exit 2 on bad dates or when
    combined. `__main__.py` passes the flags through.
- `tests/test_update_backfill.py` (11 tests, offline behind a socket guard,
  standalone fixture helpers mirroring `test_update.py`): new vintage on
  revision with old bytes untouched, revision-log contents (revised +
  backfill), as-of reproduction bit-exact after a score-moving revision,
  empty pre-genesis as-of, gaps listed then cleared by backfill, silent
  seed-era gaps, run-log gaps/largest-revision, arrival-order independence,
  v1 scoring unchanged through the as-of path, CLI read-only checks.
- `research/v2/W5-late-data-options.md`: safe default documented
  (`policy="latest"`, keeps current behaviour / v1 full-pull semantics;
  `"first"` stays a one-parameter switch), with options, trade-offs,
  recommendation and `## Question for the owner`.
- `docs/daily-update.md`: run, resume, recover, cron/launchd scheduling
  (nothing installed).

## Small fix found on the way

`_recompute` shadowed its `names` variable (`names = _names(people_path)`),
so `latest.json`'s `"sources"` held the people map instead of the source-name
list. The shared `_latest_payload` builder fixes this: `"sources"` is now the
sorted source list. Rows/date/window/scores are byte-identical; no test
asserted the old (wrong) shape.

## Design decisions

- No new committed revision-log file: vintages + manifest already record
  every change with its retrieval date, so the log is a pure reader over
  them and cannot diverge. Run logs keep only counts + largest revision to
  avoid multi-MB logs on big backfills.
- `--as-of` lives on `update`, not `rank`: this task owns the update path,
  and `rank`'s v1-contract path stays pristine. `load_observations(as_of=)`
  is there for W6 if it wants `rank --as-of` later.
- `scores_as_of` writes nothing (no `scores/as-of-*.json` clutter); it
  prints/returns the payload. Reproducibility is by recomputation, and the
  test asserts equality with the published `latest.json`.

## Verification

- `uv run pytest tests/test_update_backfill.py -q`: 11 passed.
- Full suite + frozen-contract check (see final summary).

## For later tasks

- Live fetching still not wired (`fetch_latest` reads v1 files); unchanged.
- Owner Q1 (revision policy, now in `W5-late-data-options.md`) still
  unanswered; default remains `"latest"`.
- If W6 adds `rank --as-of`, use `storage.load_observations(as_of=)` /
  `update.scores_as_of` rather than new folding code.
