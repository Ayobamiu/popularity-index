# W3 unlabelled mention frame

Evaluation frame for name-resolution precision/recall
(`research/v2/W3-names.md` evaluation plan; ROADMAP W3). Used later to score
matching policies — **not** wired into v1 scoring.

**There are no labels in this directory yet.** Labelling has not started.
`guideline.md` is fixed first; humans (or an owner-approved process) will label
batch files afterward. No script or keyword rule may assign a label.

## Files

| Path | Role |
|---|---|
| `frame.csv` | Full unlabelled sample (≥300 rows; this snapshot has 320) |
| `guideline.md` | Labelling guide (codes, decision rule, worked examples) |
| `batches/frame-1.csv` … `frame-4.csv` | Disjoint batches (~80 rows each); union = `frame.csv` |
| `batches/overlap.csv` | 80-row agreement set (20 from each batch, seed `20261107`) |
| `scripts/sample_mentions.py` (repo root) | Fetches real mention candidates (never assigns QIDs) |

### `frame.csv` columns

| Column | Meaning |
|---|---|
| `mention_id` | Stable id (`m0001`…) within this snapshot |
| `alias` | Alias string that triggered sampling (from `data/v2/aliases.*`) |
| `alias_fold` | Diacritic-folded alias (v1 fold) |
| `ambiguity_stratum` | `ambiguous` or `unambiguous` (sampling only) |
| `mention_text` | Text shown to the labeller (title, comment snippet, or wiki extract), ≤500 chars |
| `source` | `gdelt`, `hackernews`, or `wikipedia` |
| `source_url` | Traceable URL of the article / HN item / wiki page |

There are **no** `label_qid`, `rationale`, or `labelled_date` columns.

## How the sample was drawn

1. **Alias queries** in `scripts/sample_mentions.py` (`QUERIES`): ~30 ambiguous
   aliases (mononyms, shared names, nicknames, common words: Drake, Lisa, Ninja,
   Speed, Tiger, Woods, Johnson, Mike, MJ, …) and ~22 unambiguous full names
   (Taylor Swift, Keir Starmer, …). Every query string is expected as
   `alias_fold` in `data/v2/aliases.csv.gz`.
2. **Fetch real mentions** into a resumable local cache
   (`.popindex-cache/labels-raw/candidates.jsonl`, gitignored):
   - **GDELT DOC ArtList** — article titles + article URLs
   - **Hacker News Algolia** — story/comment text + `item?id=` URLs
   - **English Wikipedia** — REST page summaries (sentence chunks) for curated
     person / disambiguation / false-friend pages, plus MediaWiki search snippets
3. **Stratified subsample** of 320 rows from that candidate pool (seed
   `20261107`): ~55% ambiguous / ~45% unambiguous; within each stratum, source
   quotas (~40% Wikipedia, ~45% HN, ~15% GDELT) and round-robin across aliases so
   hard cases are not drowned by easy full-name hits. The committed
   `frame.csv` is that subsample with labels stripped.

Mentions are real network fetches. Only IDs/URLs and the short text shown to the
labeller are committed here; the raw candidate pool stays in the local cache.

## Earlier rule-made labels (thrown away)

A previous branch (`cortex/popularity-index-v2/t/b-w3-labels-v2-6`) produced
`mentions.csv` with `label_qid` / `rationale` / `labelled_date` via
`scripts/build_labels.py` (PRIMARY/SAFE_NAMES maps, Wikipedia-title tables, and
keyword cues) and a review CSV. Those labels were **rejected**: they were
rule-generated and passed off as hand labels.

This frame **keeps the sampling** (same 320 mention texts, URLs, strata, and
`sample_mentions.py`) and **throws away every label**. We did **not** bring over
`scripts/build_labels.py`, `scripts/apply_label_review.py`, `review.csv`,
`mentions.csv`, or any label columns. Fresh human labelling must follow
`guideline.md` only.

## Next steps (later tasks)

1. Label `batches/frame-*.csv` per `guideline.md` (one labeller per batch is fine).
2. Independently label `batches/overlap.csv` for agreement.
3. Store labels in a separate file (not back into `frame.csv` columns reserved above)
   once the owner’s labelling process is approved.
