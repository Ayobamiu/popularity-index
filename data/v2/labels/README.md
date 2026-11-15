# W3 name-mention evaluation labels

Evaluation set for name-resolution precision/recall
(`research/v2/W3-names.md` evaluation plan; ROADMAP W3). Used later to score
matching policies — **not** wired into v1 scoring.

## Owner decision (labelling protocol)

From [`decisions/w3-labelling.md`](../../../decisions/w3-labelling.md), owner answer
verbatim:

> W3 labeller: B.

Protocol B (as recorded with that answer): an AI agent labels every row by reading
it under the fixed guide; a second, independent AI agent labels the 80-row overlap
for Cohen’s κ; the owner settles disagreements and checks a random 10% sample;
files list the AI as the labeller; keyword-rule labelling stays forbidden.

## Owner decision (adjudication)

From [`decisions/w3-label-adjudication.md`](../../../decisions/w3-label-adjudication.md),
owner answer verbatim:

> not needed

The owner said adjudication is **not needed**. No
`owner_adjudication.csv` was written, no owner labels were invented, and disputed
overlap rows (none today — `disagreements.csv` is headers only) stay marked
`disputed` rather than being rewritten to `adjudicated`. The 10% audit sample in
`audit.csv` was not owner-checked under this answer.

**Audit error rate:** undefined — `audit_rows_checked = 0`,
`audit_rows_wrong = 0`, `audit_error_rate = null` in `agreement.json`
(no audit rows marked wrong because none were checked).

## Who labelled

| Role | File(s) | `labeller` column value |
|---|---|---|
| Labeller A (primary) | `batches/labels-a-1.csv` … `labels-a-4.csv` | `AI agent: Composer` |
| Labeller B (overlap only) | `batches/labels-b-overlap.csv` | `AI agent: Composer` |

Both passes used the same labeller identity string. That is honest provenance, not
evidence of two different human labellers. Agreement below should be read with that
limitation in mind (shared tooling / model family can inflate κ).

## Agreement (overlap, n = 80)

Computed by joining A’s labels on the overlap ids with B’s file (no labels altered):

| Metric | Value |
|---|---|
| Exact agreement | 1.0 (80 / 80) |
| Cohen’s κ | 1.0 |
| Disagreements | 0 |
| Owner adjudication | not needed |
| Audit error rate | null (0 checked) |

Source file: `agreement.json`. `disagreements.csv` has headers only (no rows)
because A and B matched on every overlap `label_qid`.

## Files

| Path | Role |
|---|---|
| `frame.csv` | Unlabelled sample (320 rows); no label columns |
| `guideline.md` | Labelling guide (codes, decision rule, worked examples) |
| `batches/frame-1.csv` … `frame-4.csv` | Disjoint batches (~80 each); union = `frame.csv` |
| `batches/overlap.csv` | 80-row agreement set (20 from each batch, seed `20261107`) |
| `batches/labels-a-*.csv` | Labeller A labels (join keys only: `mention_id` + label fields) |
| `batches/labels-b-overlap.csv` | Labeller B labels on the overlap |
| `mentions.csv` | **Join** of `frame.csv` + A batches; adds `status` |
| `agreement.json` | Exact agreement + Cohen’s κ on the overlap; owner adjudication fields |
| `disagreements.csv` | Overlap rows where A and B differ (empty body today) |
| `audit.csv` | Fixed-seed 10% sample of non-overlap rows for owner check |
| `scripts/merge_labels.py` (repo root) | Join + agreement/audit writers; never assigns QIDs |

There is **no** `owner_adjudication.csv`: the owner said adjudication was not
needed, so none was created and no owner label was invented.

### `mentions.csv` columns

Frame columns plus:

| Column | Meaning |
|---|---|
| `label_qid` | Copied verbatim from labeller A (`Q…`, `NOT_PERSON`, `OTHER_PERSON`, or `CANT_TELL`) |
| `rationale` | Copied verbatim from labeller A |
| `labeller` | Copied verbatim from labeller A |
| `status` | `agreed` (overlap, A≡B), `disputed` (overlap, A≠B), or `single` (non-overlap) |

`scripts/merge_labels.py` may only join these files. It must never compute or change
a `label_qid`. There is no `scripts/build_labels.py`. Because adjudication was
not needed, no rows have `labeller=owner` or `status=adjudicated`.

### `audit.csv`

24 rows = 10% of the 240 non-overlap mentions, drawn with seed `20261107`. Columns:
`mention_id`, `mention_text`, `alias`, `label_qid`, `rationale`. Prepared for the
owner’s 10% check under protocol B; under the owner’s “not needed” answer that
check was not performed.

## How the sample was drawn

1. **Alias queries** in `scripts/sample_mentions.py` (`QUERIES`): ~30 ambiguous
   aliases and ~22 unambiguous full names from `data/v2/aliases.csv.gz`.
2. **Fetch real mentions** into a resumable local cache
   (`.popindex-cache/labels-raw/candidates.jsonl`, gitignored).
3. **Stratified subsample** of 320 rows (seed `20261107`): ~55% ambiguous /
   ~45% unambiguous; source quotas across Wikipedia / HN / GDELT.

## Earlier rule-made labels (thrown away)

A previous branch produced rule-generated labels via `scripts/build_labels.py`
(PRIMARY maps, keyword cues). Those were **rejected**. This directory keeps the
sampling frame and uses only hand/AI labels under protocol B. Merge is a join of
those label files — not a restoration of the rejected rule labels.

## Next steps (later tasks)

1. Matching-policy scoring (research Q1) may use `mentions.csv` as the evaluation
   set produced under protocol B; owner adjudication was explicitly not needed, so
   there are no owner-overridden labels to prefer.
2. Still not wired into v1 scores from this step alone.
