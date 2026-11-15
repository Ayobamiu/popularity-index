# Logbook: b-w3-labels-merge-1

**Date:** 2026-11-07  
**Task:** Merge W3 labels into mentions.csv, measure agreement, prepare adjudication

## What was tried

- Read `decisions/w3-labelling.md` (owner: `W3 labeller: B.`), the label batch files,
  and the unlabelled frame README.
- Added `scripts/merge_labels.py`: join-only merge of `frame.csv` with
  `labels-a-{1..4}.csv` into `mentions.csv` (copies `label_qid` / `rationale` /
  `labeller` verbatim; sets `status` from the B overlap join). Never assigns QIDs.
- With `labels-b-overlap.csv` present, computed exact agreement and Cohen’s κ,
  wrote `agreement.json` and `disagreements.csv`, and a fixed-seed 10%
  (`seed=20261107`) audit sample of non-overlap rows → `audit.csv`.
- Updated `data/v2/labels/README.md` with labeller identity, the owner quote,
  reported κ, and that adjudication is pending.
- Added `tests/v2/test_labels.py`; relaxed the frame test that forbade
  `mentions.csv`’s existence (frame still has no label columns;
  `build_labels.py` still forbidden).

## What was learned

- Overlap exact agreement = **1.0** (80/80); Cohen’s κ = **1.0**; disagreements
  file is empty. Both A and B used `labeller=AI agent: Composer`, so κ should be
  read with that shared-identity limitation — reported honestly in the README,
  not treated as two independent humans.
- No label values were synthesised: every `mentions.csv` label field matches the
  corresponding A-batch row.

## Dead ends

- None. Did not restore or reintroduce `scripts/build_labels.py`.

## For later tasks

- Owner still needs to review `audit.csv` (and any future `disagreements.csv`
  rows) before labels are treated as accepted for matching-policy scoring.
- Matching policy (research Q1) is still an open owner decision; this merge does
  not change scores or METHOD.
