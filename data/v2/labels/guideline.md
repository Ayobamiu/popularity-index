# W3 name-resolution labelling guide

Fixed **before** any labelling starts. Use this guide only. Do not invent extra codes.

This evaluation frame measures how well a matching policy attributes a real name
mention to the right person (`research/v2/W3-names.md` evaluation plan; ROADMAP W3).
Labels are human judgments. **No script, keyword map, alias table score, or name
resolver may choose a label.** Reading aids (Wikidata search, `data/v2/aliases.csv.gz`)
are allowed only to look up the QID **after** you have decided who the text is about
from the mention itself.

## What you see

Each row in `frame.csv` / a batch file has:

| Column | Meaning |
|---|---|
| `mention_id` | Stable id for this frame |
| `alias` | Alias string that triggered sampling |
| `alias_fold` | Diacritic-folded form of the alias |
| `ambiguity_stratum` | `ambiguous` or `unambiguous` (sampling stratum only — **not** a hint for the label) |
| `mention_text` | The only text you may use to decide |
| `source` | `gdelt`, `hackernews`, or `wikipedia` |
| `source_url` | Traceable URL (for audit / re-fetch; do not browse it to decide the label) |

## Decision rule

**Decide from `mention_text` only.** Ignore the sampling stratum, the source name, and
any prior knowledge of how the row was sampled. If the snippet is too thin to tell,
use `CANT_TELL` — do not guess from the alias alone.

## Label codes (`label_qid`)

Exactly one of:

1. **A Wikidata QID** (e.g. `Q33240`) — the alias in this text refers to that **person**.
   Look the QID up in `data/v2/aliases.csv.gz` or on Wikidata **after** you know who it is.
2. **`OTHER_PERSON`** — the alias refers to a person, but you cannot identify which one
   (or they are clearly someone else and you have no reliable QID).
3. **`NOT_PERSON`** — the alias is not about a person in this text (product, place, animal,
   artwork, common word, group-as-thing, disambiguation listing without a specific person, etc.).
4. **`CANT_TELL`** — the snippet does not give enough evidence to choose among the above.

Do **not** use bare `NONE`. The older rule-labelling pass used `NONE` as a catch-all; that
code is retired.

## Rationale

Write a short rationale in your own words that **quotes or paraphrases the specific
evidence in this row’s `mention_text`**. Generic lines (“ambiguous without cues”,
“distinctive name”) are not enough. Name the cue that decided the label.

## Worked examples

These are teaching examples. Real rows may differ; always read the row’s own text.

### Drake — rapper vs explorer

| mention_text (abridged) | label_qid | Why |
|---|---|---|
| “Drake drops new album; Kendrick diss track dominates charts” | `Q33240` | Music/rap context identifies Drake the musician. |
| “Sir Francis Drake circumnavigated the globe in the 16th century” | `OTHER_PERSON` | Historical explorer, not the musician; if you know his QID you may use it, else `OTHER_PERSON`. |
| “Drake University expands its engineering campus” | `NOT_PERSON` | Institution, not a person. |
| “Drake scored again last night” | `CANT_TELL` | Could be sports or music; snippet alone does not decide. |

### Lisa — Blackpink vs Mona Lisa

| mention_text (abridged) | label_qid | Why |
|---|---|---|
| “Blackpink’s Lisa opens a solo tour in Bangkok” | `Q26707663` | Blackpink / solo-tour cue → Lalisa Manoban. |
| “Tourists lined up for hours to see the Mona Lisa” | `NOT_PERSON` | Artwork, not a person named Lisa. |
| “Lisa filed the quarterly report yesterday” | `CANT_TELL` or `OTHER_PERSON` | A person may be meant, but which Lisa is unknown → prefer `CANT_TELL` if even personhood is thin, else `OTHER_PERSON`. |

### Other quick cases

- “smoothie with protein, collagen, Macca and vitamins” → `NOT_PERSON` (maca powder, not Paul McCartney).
- “King Charles may refer to: Charles I; Charles II; Charles III…” → `NOT_PERSON` or `CANT_TELL` (disambiguation listing, not a specific-person mention). Prefer `NOT_PERSON` when the text is clearly a listing page extract.
- “like Neymar” next to footballer / Boeing joke → QID for Neymar if the text is clearly about that footballer.

## Batching and agreement

- Primary labelling uses `batches/frame-1.csv` … `frame-4.csv` (disjoint; together = all of `frame.csv`).
- A second, independent labeller labels `batches/overlap.csv` (80 rows: 20 from each batch, mixed strata, seed `20261107`) to measure agreement. Do not copy another labeller’s answers.

## What is forbidden

- Running or writing a script that assigns `label_qid` from keyword lists, PRIMARY maps, Wikipedia-title tables, or alias-table ambiguity scores.
- Copying labels from any earlier `mentions.csv` / `review.csv` / rule-based pass.
- Deciding from `source_url` page content instead of `mention_text`.
- Using the sampling stratum as evidence.

When unsure between a specific QID and `OTHER_PERSON` / `CANT_TELL`, choose the more
conservative code (`OTHER_PERSON` or `CANT_TELL`). Wrong person attributions hurt the
index more than missed matches.
