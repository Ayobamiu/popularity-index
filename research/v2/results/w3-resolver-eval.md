# W3 resolver evaluation

Research-only matching policies R / P / B on `data/v2/labels/mentions.csv`
using `data/v2/aliases.csv.gz`. **Not wired into scoring.** Live matching policy for
Wikipedia redirects and the approved W3 rule is **P** (`popindex/names/policy.py`;
`parameters_sha256` below). Policies R and B stay research-only.

## Finding (2026-11-14): keep P; disclose recall_all 0.50 < 0.7

**Live policy: P.** No escalation. Decision:
[`decisions/w3-escalation.md`](../../../decisions/w3-escalation.md) (delegated, owner standing
rule 2026-11-09). Pipeline code, P parameters and this file's measured tables are unchanged.

On the ambiguous stratum under P (numbers below, unchanged):

| Metric | Value | Meaning |
|---|---|---|
| Ambiguous precision | 55.9% [45.8, 65.6] (52/93) | of P's predictions that match a labelled QID |
| **recall_all** (relative recall) | **50.0% [40.6, 59.4] (52/104)** | denominator = every usable row whose `label_qid` is a QID |
| **recall_index** | **80.0% [68.7, 87.9] (52/65)** | denominator = rows whose labelled QID is the index person that alias points to |

**Disclosure:** recall_all **0.50 < 0.7** (owner floor Q2 in `decisions/w3-names.md`). Escalation
to L was measured and declined: an L-style proxy dropped recall_index to 61.5% and recall_all to
38.5% (`research/v2/results/w3-escalation-eval.md`). Of the 104 QID-labelled ambiguous rows, 39 are
other people who share the name (JJ Redick, Margaret Atwood, Josh Hamilton, …); no alias-table
matcher should credit those to anyone in the index, so recall_all is capped at 65/104 = 0.625 for
every option. On the 65 real mentions of index people, P is above the floor (0.80). Re-test on a
sealed split remains owed; if recall_index there is below 0.70, reopen. Both recall figures are
reported from the escalation eval; this committed resolver table still prints relative recall
(= recall_all) only, matching `popindex/resolve.py`'s current report columns.

## Parameters and whether they were fixed before the labels

**Not verified.** The labels already existed in the repo when these parameters were written, and no earlier commit or document records the word lists or the prior, so 'fixed before looking at the labels' cannot be verified. What can be checked: (1) no code path reads label_qid when building parameters (they come only from people.csv field/country/name/enwiki_title and the alias table); (2) the parameter block is unchanged since its first commit afae9db, and parameters_sha256 is pinned by tests/v2/test_resolver.py, so any later change after the results were seen fails a test. One later change is recorded: policy R now counts multi-QID aliases via the prior pick (reviewer request: R must count any alias), which does not touch the context lists or the prior.

- Labels first committed: 6da4b92 2026-11-07T20:45:03-08:00 (data/v2/labels/mentions.csv)
- Resolver first committed: afae9db 2026-11-08T17:20:20-08:00 (popindex/resolve.py)
- `parameters_sha256`: `08f55cd3a0a03ad2fc90eb2cdf3697a7423215e6dcf4bf64ac67c011cf495f37` (pinned by a test)

Taken from research/v2/W3-names.md (rules only):

- uniqueness_rule: research/v2/W3-names.md C2: an alias counts only if it names exactly one entity; enwiki disambiguation pageprops flag. Implemented on the alias table (ambiguity_global, enwiki_disambiguation, universe QID count).
- context_rule: research/v2/W3-names.md C3: context term chosen by rule from occupation (P106), band/team/party, country (P27), or the full name. The doc gives the rule, not word lists.
- prior_rule: research/v2/W3-names.md C5: split ambiguous mentions by a fixed prior '(e.g. pageview share among items sharing the alias)'. The doc gives no formula.

Builder choices that the research doc does not specify:

- FIELD_CONTEXT word lists keyed by people.csv `field` (stand-in for P106 occupations; band/team/party not used)
- COUNTRY_CONTEXT demonym lists keyed by people.csv `country` (stand-in for P27)
- enwiki title parenthetical (e.g. 'Drake (musician)' -> 'musician') as an extra term
- uniform prior instead of pageview share; weight 1/max(ambiguity_global, n_qids, 2); lex-smallest QID as the prior pick
- missing ambiguity_global does not veto uniqueness

Full parameter block (including word lists) is in the JSON under `parameters`.

Mentions: **320**. Disputed and `CANT_TELL` rows are
held out of precision/recall and listed under each policy's `held_out`.

## Policy R

Usable rows: 319 (held out: disputed=0, CANT_TELL=1).

| slice | precision (95% CI) | relative recall (95% CI) |
|---|---|---|
| overall | 65.2% [59.8, 70.2] (n=319, k=208) | 84.2% [79.1, 88.2] (n=247, k=208) |
| stratum=ambiguous | 37.1% [30.3, 44.5] (n=175, k=65) | 62.5% [52.9, 71.2] (n=104, k=65) |
| stratum=unambiguous | 99.3% [96.2, 99.9] (n=144, k=143) | 100.0% [97.4, 100.0] (n=143, k=143) |
| source=gdelt | 65.4% [46.2, 80.6] (n=26, k=17) | 81.0% [60.0, 92.3] (n=21, k=17) |
| source=hackernews | 63.4% [55.5, 70.6] (n=153, k=97) | 89.0% [81.7, 93.6] (n=109, k=97) |
| source=wikipedia | 67.1% [59.0, 74.4] (n=140, k=94) | 80.3% [72.2, 86.5] (n=117, k=94) |

Intervals: 95% Wilson score interval.

Routes: `{'recall': 313, 'recall_prior_pick': 6}`

Held-out ids:
- CANT_TELL: ['m0317']
- disputed: []

## Policy P

Usable rows: 319 (held out: disputed=0, CANT_TELL=1).

| slice | precision (95% CI) | relative recall (95% CI) |
|---|---|---|
| overall | 82.3% [76.9, 86.6] (n=237, k=195) | 78.9% [73.4, 83.6] (n=247, k=195) |
| stratum=ambiguous | 55.9% [45.8, 65.6] (n=93, k=52) | 50.0% [40.6, 59.4] (n=104, k=52) |
| stratum=unambiguous | 99.3% [96.2, 99.9] (n=144, k=143) | 100.0% [97.4, 100.0] (n=143, k=143) |
| source=gdelt | 58.3% [32.0, 80.7] (n=12, k=7) | 33.3% [17.2, 54.6] (n=21, k=7) |
| source=hackernews | 85.5% [77.7, 90.8] (n=110, k=94) | 86.2% [78.5, 91.5] (n=109, k=94) |
| source=wikipedia | 81.7% [73.7, 87.7] (n=115, k=94) | 80.3% [72.2, 86.5] (n=117, k=94) |

Intervals: 95% Wilson score interval.

Routes: `{'unique': 196, 'none': 82, 'context': 41}`

Held-out ids:
- CANT_TELL: ['m0317']
- disputed: []

## Policy B

Usable rows: 319 (held out: disputed=0, CANT_TELL=1).

| slice | precision (95% CI) | relative recall (95% CI) |
|---|---|---|
| overall | 65.2% [59.8, 70.2] (n=319, k=208) | 84.2% [79.1, 88.2] (n=247, k=208) |
| stratum=ambiguous | 37.1% [30.3, 44.5] (n=175, k=65) | 62.5% [52.9, 71.2] (n=104, k=65) |
| stratum=unambiguous | 99.3% [96.2, 99.9] (n=144, k=143) | 100.0% [97.4, 100.0] (n=143, k=143) |
| source=gdelt | 65.4% [46.2, 80.6] (n=26, k=17) | 81.0% [60.0, 92.3] (n=21, k=17) |
| source=hackernews | 63.4% [55.5, 70.6] (n=153, k=97) | 89.0% [81.7, 93.6] (n=109, k=97) |
| source=wikipedia | 67.1% [59.0, 74.4] (n=140, k=94) | 80.3% [72.2, 86.5] (n=117, k=94) |

Intervals: 95% Wilson score interval.

Routes: `{'unique': 196, 'prior': 82, 'context': 41}`

Held-out ids:
- CANT_TELL: ['m0317']
- disputed: []

## Policy B_weighted

Usable rows: 319 (held out: disputed=0, CANT_TELL=1).

| slice | precision (95% CI) | relative recall (95% CI) |
|---|---|---|
| overall | 78.4% [73.3, 83.1] (n=319, n_eff=249.56) | 79.2% [74.0, 84.0] (n=247, n_eff=247.00) |
| stratum=ambiguous | 49.8% [40.6, 59.3] (n=175, n_eff=105.56) | 50.5% [40.6, 60.1] (n=104, n_eff=104.00) |
| stratum=unambiguous | 99.3% [97.9, 100.0] (n=144, n_eff=144.00) | 100.0% [100.0, 100.0] (n=143, n_eff=143.00) |
| source=gdelt | 58.4% [28.7, 86.7] (n=26, n_eff=12.02) | 33.4% [14.3, 54.6] (n=21, n_eff=21.00) |
| source=hackernews | 80.5% [73.3, 86.7] (n=153, n_eff=117.41) | 86.7% [80.4, 92.6] (n=109, n_eff=109.00) |
| source=wikipedia | 78.2% [70.7, 85.2] (n=140, n_eff=120.13) | 80.3% [72.9, 87.5] (n=117, n_eff=117.00) |

Intervals: 95% percentile bootstrap over mentions, 2000 resamples, seed 20261108.

Routes: `{'unique': 196, 'prior': 82, 'context': 41}`

Held-out ids:
- CANT_TELL: ['m0317']
- disputed: []

## Assumption log

- Uniqueness is read from the alias table (`ambiguity_global`,
  `enwiki_disambiguation`, universe QID count), not from the sampling stratum.
- Policy R counts any table alias at weight 1 with no context. When the folded
  alias maps to several table QIDs, R returns the fixed-prior pick (lex-smallest
  QID, same rule as B); route `recall_prior_pick`.
- Policy P requires uniqueness or exactly one context-term hit.
- Policy B equals P, and otherwise returns the prior QID at fractional weight
  (`B_weighted` soft-counts that weight; hard `B` treats prior hits as predictions).
- Weighted cells have no Wilson interval (counts are fractional); they use a
  95% percentile bootstrap over mentions, 2000 resamples, seed 20261108, resampling the mentions in each cell.
  A percentile bootstrap gives a zero-width interval when no resample contains
  an error (e.g. 100% recall on the unambiguous stratum). That means 'no errors
  observed', not certainty; the hard-count Wilson interval for the same slice
  under policy B is the more honest bound there.
- Relative recall denominator = usable rows whose `label_qid` is a QID.
- `popindex/index.py` and v1 scores were not modified (`scoring_untouched`).
  Blob matches merge-base with `cortex/popularity-index-v2/main`. The tag
  `contract-v1` predates `index.py`, so a raw new-file diff against that tag
  is not evidence of a scoring change.

