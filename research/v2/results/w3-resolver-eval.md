# W3 resolver evaluation

Research-only matching policies R / P / B on `data/v2/labels/mentions.csv`
using `data/v2/aliases.csv.gz`. **Not wired into scoring.**

## Parameters (fixed before labels)

Parameters locked from alias-table schema + people.csv before reading mentions.csv labels; not tuned on the evaluation set.

```json
{
  "uniqueness": {
    "universe_qids": 1,
    "enwiki_disambiguation_must_be_false": true,
    "ambiguity_global_max_when_present": 1,
    "missing_ambiguity_global": "does_not_veto"
  },
  "context_terms": {
    "sources": [
      "multi_word_people_csv_name",
      "enwiki_title_parenthetical",
      "FIELD_CONTEXT[field]",
      "COUNTRY_CONTEXT[country]"
    ],
    "field_keys": [
      "business",
      "film_tv",
      "internet",
      "literature",
      "music",
      "politics",
      "religion",
      "sport",
      "tech"
    ]
  },
  "prior": {
    "rule": "uniform over table QIDs for the folded alias; lex-smallest QID on ties",
    "fractional_weight": "1 / max(ambiguity_global, n_qids, PRIOR_FLOOR)",
    "PRIOR_FLOOR": 2
  },
  "note": "Parameters locked from alias-table schema + people.csv before reading mentions.csv labels; not tuned on the evaluation set."
}
```

Mentions: **320**. Disputed and `CANT_TELL` rows are
held out of precision/recall and listed under each policy's `held_out`.

## Policy R

Usable rows: 319 (held out: disputed=0, CANT_TELL=1).

| slice | precision (95% Wilson) | relative recall (95% Wilson) |
|---|---|---|
| overall | 66.5% [61.1, 71.5] (n=313, k=208) | 84.2% [79.1, 88.2] (n=247, k=208) |
| stratum=ambiguous | 38.5% [31.5, 46.0] (n=169, k=65) | 62.5% [52.9, 71.2] (n=104, k=65) |
| stratum=unambiguous | 99.3% [96.2, 99.9] (n=144, k=143) | 100.0% [97.4, 100.0] (n=143, k=143) |
| source=gdelt | 65.4% [46.2, 80.6] (n=26, k=17) | 81.0% [60.0, 92.3] (n=21, k=17) |
| source=hackernews | 64.7% [56.7, 71.9] (n=150, k=97) | 89.0% [81.7, 93.6] (n=109, k=97) |
| source=wikipedia | 68.6% [60.4, 75.8] (n=137, k=94) | 80.3% [72.2, 86.5] (n=117, k=94) |

Routes: `{'recall': 313, 'none': 6}`

Held-out ids:
- CANT_TELL: ['m0317']
- disputed: []

## Policy P

Usable rows: 319 (held out: disputed=0, CANT_TELL=1).

| slice | precision (95% Wilson) | relative recall (95% Wilson) |
|---|---|---|
| overall | 82.3% [76.9, 86.6] (n=237, k=195) | 78.9% [73.4, 83.6] (n=247, k=195) |
| stratum=ambiguous | 55.9% [45.8, 65.6] (n=93, k=52) | 50.0% [40.6, 59.4] (n=104, k=52) |
| stratum=unambiguous | 99.3% [96.2, 99.9] (n=144, k=143) | 100.0% [97.4, 100.0] (n=143, k=143) |
| source=gdelt | 58.3% [32.0, 80.7] (n=12, k=7) | 33.3% [17.2, 54.6] (n=21, k=7) |
| source=hackernews | 85.5% [77.7, 90.8] (n=110, k=94) | 86.2% [78.5, 91.5] (n=109, k=94) |
| source=wikipedia | 81.7% [73.7, 87.7] (n=115, k=94) | 80.3% [72.2, 86.5] (n=117, k=94) |

Routes: `{'unique': 196, 'none': 82, 'context': 41}`

Held-out ids:
- CANT_TELL: ['m0317']
- disputed: []

## Policy B

Usable rows: 319 (held out: disputed=0, CANT_TELL=1).

| slice | precision (95% Wilson) | relative recall (95% Wilson) |
|---|---|---|
| overall | 65.2% [59.8, 70.2] (n=319, k=208) | 84.2% [79.1, 88.2] (n=247, k=208) |
| stratum=ambiguous | 37.1% [30.3, 44.5] (n=175, k=65) | 62.5% [52.9, 71.2] (n=104, k=65) |
| stratum=unambiguous | 99.3% [96.2, 99.9] (n=144, k=143) | 100.0% [97.4, 100.0] (n=143, k=143) |
| source=gdelt | 65.4% [46.2, 80.6] (n=26, k=17) | 81.0% [60.0, 92.3] (n=21, k=17) |
| source=hackernews | 63.4% [55.5, 70.6] (n=153, k=97) | 89.0% [81.7, 93.6] (n=109, k=97) |
| source=wikipedia | 67.1% [59.0, 74.4] (n=140, k=94) | 80.3% [72.2, 86.5] (n=117, k=94) |

Routes: `{'unique': 196, 'prior': 82, 'context': 41}`

Held-out ids:
- CANT_TELL: ['m0317']
- disputed: []

## Policy B_weighted

Usable rows: 319 (held out: disputed=0, CANT_TELL=1).

| slice | precision (95% Wilson) | relative recall (95% Wilson) |
|---|---|---|
| overall | 78.4% (n_eff=249.56092962437518) | 79.2% (n_eff=247.0) |
| stratum=ambiguous | 49.8% (n_eff=105.5609296243753) | 50.5% (n_eff=104.0) |
| stratum=unambiguous | 99.3% (n_eff=144.0) | 100.0% (n_eff=143.0) |
| source=gdelt | 58.4% (n_eff=12.018134715025898) | 33.4% (n_eff=21.0) |
| source=hackernews | 80.5% (n_eff=117.41238480267734) | 86.7% (n_eff=109.0) |
| source=wikipedia | 78.2% (n_eff=120.13041010667209) | 80.3% (n_eff=117.0) |

Routes: `{'unique': 196, 'prior': 82, 'context': 41}`

Held-out ids:
- CANT_TELL: ['m0317']
- disputed: []

## Assumption log

- Uniqueness is read from the alias table (`ambiguity_global`,
  `enwiki_disambiguation`, universe QID count), not from the sampling stratum.
- Policy R returns a QID only when the folded alias maps to exactly one table QID.
- Policy P requires uniqueness or exactly one context-term hit.
- Policy B equals P, and otherwise returns the prior QID at fractional weight
  (`B_weighted` soft-counts that weight; hard `B` treats prior hits as predictions).
- Relative recall denominator = usable rows whose `label_qid` is a QID.
- `popindex/index.py` and v1 scores were not modified (`scoring_untouched`).
  Blob matches merge-base with `cortex/popularity-index-v2/main`. The tag
  `contract-v1` predates `index.py`, so a raw new-file diff against that tag
  is not evidence of a scoring change.

