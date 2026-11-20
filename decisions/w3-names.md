# Decision W3: Name matching policy (precision vs recall)

**Date:** 2026-11-08
**Task asked:** `h-w3-v3` (owner question); recorded by `d-w3-v3`
**Workstream:** W3 (names: who a count actually belongs to)
**Decision gate (ROADMAP-v2.md, W3):** "the owner approves the matching policy (the precision vs. recall
trade-off) before it changes the scores."
**Research:** [research/v2/W3-names.md](../research/v2/W3-names.md), section "Questions for the owner"
**Evidence available at the time:** [research/v2/results/w3-resolver-eval.md](../research/v2/results/w3-resolver-eval.md)
**Related decisions:** [w3-labelling.md](w3-labelling.md) (labeller protocol B),
[w3-label-adjudication.md](w3-label-adjudication.md) ("not needed")

This is an **owner answer**, not a delegated decision.

## Owner answer (verbatim)

> Q1 P (precision-first), Q2 0.7, Q3 yes, Q4 yes.

The human-task result passed to this recorder carried that string twice ("Human answer: …" and
"Human answered: …"), word for word the same. Nothing else was supplied.

## Questions and options offered

The `h-w3-v3` prompt text was not passed to this recorder. The questions Q1 to Q4 below are copied from
`research/v2/W3-names.md` ("Questions for the owner"), which is where the Q1 to Q4 numbering and option
letters (P, B, R, L) the owner used come from. *Assumption:* `h-w3-v3` asked these same four questions.

### Q1. Matching policy (the precision vs recall trade-off)

*Idea in one plain sentence:* should a name count for a person only when it can mean nobody else (or the
text proves it is them), even if that misses some real mentions?

| Option | What it does | Gains | Costs |
|---|---|---|---|
| **P. Precision-first** (recommended) | Unique aliases + verified handles count; ambiguous names (incl. "Lisa", "Drake") count only with a rule-chosen context term. | Hard to game (a collision drops an alias, never steals counts); mononyms stop collecting others' mentions; stays right as the universe grows. | Misses some real mentions of ambiguous people, who may score lower than they should; extra context queries on Bluesky/HN. |
| **B. Balanced** | P plus ambiguous names at a fractional weight from a fixed prior (C5). | Higher recall; each mention counts at most once in total. | Prior is gameable; harder to explain. |
| **R. Recall-first** | Count every alias, nickname and redirect. | Catches nicknames and spellings; simplest code. | Collisions add other people's counts; alias hijacking pays; noise grows with the universe. Weakest on criterion 3. |
| **L. Model-based** (later) | An entity linker (e.g. OpenTapioca) decides each mention. | Possibly best of both. | Needs every mention's text, a pinned opaque model, harder to explain. |

Research recommendation: **P**, evaluated on the plan before any score change; consider L only if P's
measured recall on ambiguous people falls below a threshold the owner sets *before* the test split is
opened.

**Owner: P (precision-first).**

### Q2. Minimum acceptable recall for ambiguous people (sets when to escalate to L)

Options: **0.5** / **0.7** / **"no floor, precision only"**. Research recommendation: 0.7, fixed before the
test split.

**Owner: 0.7.**

### Q3. Wikipedia redirect pageviews

Add views of redirects that pass the uniqueness rule (+1% to +7% measured)? Research recommendation: yes;
cheap, and wrong-person redirects (mother, brother) are excluded by the rule.

**Owner: yes.**

### Q4. Who labels the evaluation set

Owner/helpers only, or LLM labellers with a 10% human-adjudicated audit? Research recommendation: two LLM
labellers + human adjudication of disagreements and a 10% audit, with κ reported for both.

**Owner: yes.**

## Context recorded with the answer (not owner words)

- **Q4 "yes" is read as "yes to the recommendation"**, because Q4 as worded in the research is an
  either/or, not a yes/no question. That reading matches the owner's earlier answer `W3 labeller: B.`
  ([w3-labelling.md](w3-labelling.md)). It adds nothing beyond that decision. The later answer
  `not needed` on adjudication ([w3-label-adjudication.md](w3-label-adjudication.md)) still stands for
  the current labels.
- **Measured state when the answer was given** (from `research/v2/results/w3-resolver-eval.md`, research
  only, not wired into scoring). Policy P on 319 usable mentions: precision 82.3% [76.9, 86.6], relative
  recall 78.9% [73.4, 83.6]. **Ambiguous stratum: relative recall 50.0% [40.6, 59.4] (n=104)**, below the
  owner's 0.7 floor. Unambiguous stratum: precision 99.3%, recall 100.0%.
- **Caveats on that measurement.** The current evaluation uses all 320 labelled mentions. It has no sealed
  50/50 dev/test split. The resolver's parameters (context word lists and prior) are recorded as
  "fixed before labels: **not verified**" (`parameters_sha256` pinned by `tests/v2/test_resolver.py`).
  So the 0.7 floor has been set, but it has **not yet been tested on a sealed test split in the way the
  research plan describes**.

## What this answer allows

1. **P is the approved W3 matching policy.** This meets the ROADMAP W3 decision gate for P only. A builder
   may wire P into scoring:
   - an alias counts directly only if it is unique (research rule C2);
   - verified platform handles count, keyed by stable ID (X numeric ID, YouTube channel ID, Bluesky DID);
   - ambiguous names, including ambiguous canonical names like "Lisa" and "Drake", count only when a
     rule-chosen context term is present (C3);
   - each document counts once across aliases.

   This holds subject to SPEC.md's three criteria, the frozen v1 contract (`tests/acceptance/`,
   `popindex/types.py`, tag `contract-v1`), and the research recommendation to evaluate before any score
   change.
2. **A fixed recall floor of 0.7** for P on ambiguous people. It is the threshold for escalating to L.
   The value is the owner's and must not be changed by a builder.
3. **Research and evaluation of L (an entity-linking model, e.g. OpenTapioca)** as the escalation path if
   P's recall on ambiguous people is below 0.7. On the current (unsealed) sample it is 0.50. This
   allowance is for research and evaluation only (see item 2 below).
4. **Adding Wikipedia redirect pageviews** to a person's Wikipedia count, only for redirects that pass the
   uniqueness rule (C2). That includes the score change it causes (research measured +1% to +7%).
5. **The evaluation labelling protocol stays as already decided**: two LLM labellers, human adjudication of
   disagreements, a 10% audit, and κ reported. This is the same as `w3-labelling.md` (B).

## What this answer does not allow / does not decide

1. **Not B, R or L for scoring.** Neither the balanced fractional prior (B) nor recall-first counting (R)
   may drive scores. Each stays research-only, as in `popindex/resolve.py` today.
2. **Not switching scoring to L (entity-linking model) without a new owner approval.** The owner chose P,
   not L. The 0.7 floor allows escalating to *consider* L, and the research wording is "consider L only
   if …". It does not approve L as the policy. Bringing in a pinned model would also need a check against
   SPEC.md's "simple" criterion.
3. **Not changing the 0.7 floor**, and not swapping in another metric for it, such as overall recall
   instead of ambiguous-stratum recall. The floor applies to relative recall on ambiguous people.
4. **Not unpinning or retuning P's parameters** (context word lists, uniqueness rule) to clear the 0.7 floor
   after seeing results. That would defeat the point of the floor. `parameters_sha256` stays pinned. Any
   change needs a recorded reason and a fresh, sealed evaluation.
5. **Not counting redirects that fail the uniqueness rule**, such as redirects to relatives or shared names.
6. **Not generating transliterations.** No question asked about this, and the research recommendation
   ("do not generate transliterations") stands.
7. **Not a standalone GDELT substring-match change outside P.** Research recommendation 4 (whole names
   within the PERSONS list) was not asked as its own question. It is allowed only as part of how P matches
   GDELT names.
8. **Not new labellers, owner labels or adjudication rows.** Q4 "yes" adds nothing to `w3-labelling.md` or
   `w3-label-adjudication.md`.
9. **Not any change to the Definition**, the type weights (W4), the frozen v1 contract, or any other
   workstream.

## Idea in one plain sentence

A name counts for a person only when it can mean nobody else or the text shows it is them; if that misses
more than 30% of real mentions of people with shared names, we look at a smarter matcher, and Wikipedia
redirect views count only for redirects that point to nobody else.
