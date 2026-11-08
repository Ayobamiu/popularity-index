# Logbook: b-w4-kinds (W4 part 1 — kind registry, operators, pinned kinds, admission)

Date: 2026-11-07. Role: builder. Attempt 2 (fixes reviewer rejection).

## What was built
- **`data/v2/sources.toml`**: committed registry for every live `popindex/sources` plugin
  (8: wikipedia, gdelt, ccnews, bluesky, hackernews, mastodon, naver, yandex). Each row
  declares `kind`, `operator`, `measure` per `decisions/w4-weights.md` taxonomy **(b)** and
  Q5 (prefer people — Mastodon is `people`; the rest are `actions`).
- **Pinned kinds (Bpin):** `consumption`, `news_mentions`, `social_post_mentions`. Empty
  kinds (`engagement`, `creation`, `following`) stay in the taxonomy but are not pinned.
- **`popindex/kinds.py`**: load/validate registry; `require_scorable` / `scorable_sources` /
  `refuse_unscorable_sources`; generated count table (`render_count_table_markdown`,
  `python -m popindex.kinds --table` / `--write-admission`); `follower_daily_change`
  helper for Q2 **(b)**.
- **Scoring-path gate (attempt-2 fix):** `daily_scores` calls `refuse_unscorable_sources`
  before weighting. `update._recompute` and `scores_as_of` also call `validate_registry` +
  `refuse_unscorable_sources` on the scored name list. Unregistered live plugins and
  unpinned-kind registry rows raise `KindRegistryError`. Synthetic harness names (neither
  plugins nor registry rows) are ignored so the frozen v1 acceptance suite stays green.
- **`docs/admission.md`**: human-only admission checklist and record format; generated
  kinds × sources × operators table between markers (not hand-maintained).
- **`tests/test_kinds_registry.py`**: registry completeness; refusal via `require_scorable`
  and via `daily_scores` for unregistered plugin / unpinned kind; admission table equals
  generator output; registered-pinned scores match synthetic-name baseline (no weight
  change). Removed the prior test that forbade wiring kinds into `index.py`.

## What was not changed
- **Score formulas** in `popindex/index.py` (`_source_weights` still agreement × GLS).
  The gate is assert-only while all 8 sources are registered and pinned.
- Frozen v1 contract: `tests/acceptance/`, `popindex/types.py`.
- METHOD.md / Definition (follow-on `b-w4-weights`).

## Assumptions
- Kind ids use snake_case (`news_mentions`, `social_post_mentions`) matching taxonomy **(b)**.
- Operator slugs: `wikimedia`, `gdelt`, `commoncrawl`, `bluesky`, `ycombinator`, `mastodon`,
  `naver`, `yandex`.
- Naver/Yandex remain in the registry under `consumption`; existing `scored=False` keeps
  them out of the daily scored set.
- Synthetic red-team / acceptance source names (`alpha`, `wikipedia_mirror`, …) are not
  treated as production platforms by the gate.

## Verification
- `uv run pytest tests/test_kinds_registry.py -q` — 13 passed.
- `uv run pytest -m 'not slow' -q` — (run during attempt 2).
- Frozen contract untouched: `tests/acceptance/`, `popindex/types.py`.

## Notes for later tasks (`b-w4-weights` and Method)
- Replace Step 3 weights with equal-per-populated-pinned-kind + within-kind operator split;
  keep calling the kind gate (already on the scoring path).
- Do not auto-pin kinds from data.
- Drop v1 agreement factor only in that follow-on task.
- Wire following sources through `follower_daily_change` before they enter cells.
- After registry edits: `uv run python -m popindex.kinds --write-admission`.
