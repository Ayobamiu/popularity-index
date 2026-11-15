# Logbook: Build W3 unlabelled mention frame (b-w3-labels-frame-1)

Date: 2026-11-07. Worker: builder (unattended Cortex run).

## What was built

Unlabelled evaluation frame for W3 name resolution (ROADMAP W3;
`research/v2/W3-names.md` evaluation plan), salvaging sampling from rejected
branch `cortex/popularity-index-v2/t/b-w3-labels-v2-6` and dropping every label.

- `scripts/sample_mentions.py` — brought over as-is (fetches candidates; never
  assigns QIDs). Did **not** bring `build_labels.py`, `apply_label_review.py`,
  `review.csv`, or `mentions.csv`.
- `data/v2/labels/frame.csv` — 320 rows, columns only
  `mention_id,alias,alias_fold,ambiguity_stratum,mention_text,source,source_url`
  (unique ids; real texts/URLs from the prior sample).
- `data/v2/labels/guideline.md` — fixed before labelling: codes are Wikidata QID
  | `OTHER_PERSON` | `NOT_PERSON` | `CANT_TELL`; decide from `mention_text` only;
  no scripts/keyword rules; worked examples (Drake / Francis Drake; Lisa /
  Mona Lisa); rationale must cite the row’s evidence.
- Batches: `batches/frame-1.csv` … `frame-4.csv` (80 each, in order; cover every
  frame row exactly once).
- `batches/overlap.csv` — 80 rows, 20 from each batch, mixed strata, seed
  `20261107` (for a second independent labeller).
- `data/v2/labels/README.md` — sampling story, no labels yet, why rule-made
  labels were thrown away.
- `tests/v2/test_labels_frame.py` — columns, uniqueness, batch partition,
  overlap subset, no label columns / no `build_labels.py` / no `mentions.csv`.

## Assumptions

- Reusing the exact 320-row subsample from the rejected branch (seed `20261107`
  stratified pick) is the intended “keep sampling, drop labels” salvage; no
  re-fetch was required for this task.
- Overlap seed `20261107` matches the prior sampling seed for reproducibility.
- Frozen v1 paths (`tests/acceptance/`, `popindex/types.py`) and scoring were
  left untouched.

## Checks

- `uv run pytest -m 'not slow' -q` (run at end of task).
- Acceptance-style asserts on frame/batches/overlap/guideline presence.

## Dead ends / rejected prior work

Rule-generated labels (PRIMARY/SAFE_NAMES/keyword maps in `build_labels.py`)
were discarded entirely so they cannot be mistaken for hand labels.
