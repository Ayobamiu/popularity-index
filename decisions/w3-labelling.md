# Decision W3: Who labels the name-mention evaluation set

**Date:** 2026-11-07  
**Task:** `h-w3-labeller`  
**Workstream:** W3 (names: who a count actually belongs to)  
**Research:** [research/v2/W3-names.md](../research/v2/W3-names.md) (Q4; evaluation plan)

## Question asked

Who labels the W3 name-mention evaluation set (the unlabelled frame under `data/v2/labels/`, with batches and the 80-row overlap), so precision/recall of matching policies can be measured. Letter options were put to the owner in `h-w3-labeller`.

## Options offered

The `h-w3-labeller` result passed to this recorder expands only the chosen letter. Option **B** (assistant context, not owner words):

- An AI agent labels every row by reading it under a fixed guide.
- A second, independent AI agent labels the 80-row overlap so agreement (Cohen's kappa) is measured.
- The owner settles disagreements and checks a random 10% sample.
- The files list the AI as the labeller.
- Keyword-rule labelling stays forbidden.

Background for the ask (from `research/v2/W3-names.md` Q4, not a substitute for unexpanded letter text): the research framed the choice as owner/helpers only versus LLM labellers with a 10% human-adjudicated audit (recommendation: two LLM labellers + human adjudication of disagreements and a 10% audit, with κ reported). Other lettered option bodies from `h-w3-labeller` were not included in the task result and are not restated here.

## Owner answer (verbatim)

> W3 labeller: B.

## Context recorded with the answer (not owner words)

- **"B"** means the AI-labeller protocol quoted under Options offered above.
- The phrase "Keyword-rule labelling stays forbidden" is part of that assistant context for option B (consistent with the frame salvage that threw away rule-generated labels).
- The verbatim owner string is only `W3 labeller: B.`; everything else in the human-task result after that is assistant context.

## What this allows

- **AI primary labelling:** an AI agent may label every evaluation-set row by reading it under the fixed labelling guide (`data/v2/labels/guideline.md`).
- **Independent AI overlap:** a second, independent AI agent may label the 80-row overlap so Cohen's κ can be measured.
- **Owner role:** the owner settles disagreements and checks a random 10% sample.
- **Provenance:** label files must list the AI as the labeller (not the owner, and not a keyword rule).

## What this does not allow / does not decide

- **Not** treating the owner (or helpers) as the primary labeller of every row (that would be a different letter than B).
- **Not** keyword-rule / script labelling (`PRIMARY` maps, cue rules, alias-table scores assigning `label_qid`, or restoring rejected rule-made labels).
- **Not** skipping the second independent AI on the overlap, owner disagreement settlement, or the random 10% owner check — those are part of the approved B protocol.
- **Not** the matching policy itself (research Q1 P/B/R/L), minimum recall floor (Q2), Wikipedia redirect pageviews (Q3), or any change to scores / METHOD / the frozen v1 contract from this answer alone.
- Exact AI model names, prompt text beyond the fixed guide, κ acceptance threshold for use, and where finished labels are stored (separate from `frame.csv`) are not fixed in the owner's words; later labelling tasks must stay inside this B protocol.
