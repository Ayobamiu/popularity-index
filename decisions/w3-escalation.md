# Decision W3: escalate name matching from policy P to L?

**Delegated decision (owner standing rule 2026-11-09)**

**Date:** 2026-11-14
**Task:** `r-w3-escalate` (research). Logbook: [logbook/r-w3-escalate.md](../logbook/r-w3-escalate.md)
**Workstream:** W3 (names)
**Builds on:** [w3-names.md](w3-names.md) (owner: "Q1 P (precision-first), Q2 0.7, Q3 yes, Q4 yes"),
[research/v2/W3-names.md](../research/v2/W3-names.md) (what L is: section C4 and option L),
[research/v2/results/w3-resolver-eval.md](../research/v2/results/w3-resolver-eval.md) (the 0.50 figure).
**New evidence:** [research/v2/results/w3-escalation-eval.md](../research/v2/results/w3-escalation-eval.md)
(and `.json`), made by `research/v2/w3_escalation/eval_escalation.py` from the labelled sample
`data/v2/labels/mentions.csv` (320 rows, 319 usable) and a Wikidata snapshot cached in
`research/v2/w3_escalation/wikidata_cache.json` (fetched 2026-11-14 by `fetch_wikidata.py`).
**Context-matching plan:** [research/v2/W3-context-matching.md](../research/v2/W3-context-matching.md)

## Idea in one plain sentence

We keep the simple name rule (P), because a model-based matcher (L) found fewer real mentions on our
labelled sample, not more, and the "0.50" that triggered this question mostly counts mentions of people
who are not in the index, which no matcher should credit to anyone in the index.

## The question

The owner set a recall floor of 0.7 for P on people with shared (ambiguous) names, as the trigger to
consider L ("consider L only if P's measured recall on ambiguous people falls below a threshold",
w3-names.md). The resolver eval reported 0.50. Should we escalate to L?

## What was measured (same labelled sample, 319 usable mentions)

Two recall figures are reported for every option, because the question turned on the denominator:

* **recall_all**: denominator is every mention labelled with *any* Wikidata QID. This is how the 0.50
  was computed (`popindex/resolve.py`: "Relative recall denominator = usable rows whose `label_qid` is a
  QID").
* **recall_index**: denominator is mentions whose labelled QID is the index person the name points to in
  the alias table, i.e. real mentions of *an index person with a shared name*.

On the ambiguous stratum, 104 rows carry a QID label, but only **65** of them are the index person the
name points to. The other **39** are other people who share the name: JJ Redick and JJ Cale for "JJ",
Margaret Mitchell and Margaret Atwood for "Margaret", Josh and Linda Hamilton for "Hamilton", Tiger Shroff
for "Tiger", and so on. Every resolver bound to the index's alias table, P, the middle options or L,
must give those 39 mentions to *nobody in the index*. That is the right answer, but recall_all scores it
as a miss. So **recall_all on the ambiguous stratum can never exceed 65/104 = 0.625 for any option**,
including a perfect L. Read as recall_all, the 0.7 floor is unreachable by any matcher.

Options measured (definitions in the eval script's docstring):

| Option | What it is | Built how |
|---|---|---|
| **P** | Approved policy, pinned parameters (`parameters_sha256` 08f55cd3…, unchanged) | as is |
| **P-C2** | P, but "unique" checked against all of Wikidata (research rule C2 as written), not only the sparse `ambiguity_global` column | mechanical |
| **M1** | P plus research rule C3 as written: context terms also from one-hop Wikidata items (occupation, band/label, team, party, family, works, citizenship, genre) and the Wikidata description | mechanical |
| **M2** | M1 plus a name-boundary rule for one-word names (must be capitalised; must not be part of a longer name such as "Adele Roberts" or "Barry Manilow") | **designed after reading P's errors**, so optimistic |
| **L** | L-style linker proxy (OpenTapioca-like): candidates from all of Wikidata (top 20 search hits), context compatibility from Wikidata facts, popularity prior (sitelinks) for ties, M2's name gate; credits an index person only if they win | designed after reading P's errors, so optimistic |

Results (95% Wilson intervals; k/n in the results file):

| Option | Ambiguous precision | Ambiguous recall_index | Ambiguous recall_all | Overall precision | Overall recall_index | Overall recall_all |
|---|---|---|---|---|---|---|
| **P** | 55.9% [45.8, 65.6] | **80.0% [68.7, 87.9]** (52/65) | 50.0% [40.6, 59.4] | 82.3% [76.9, 86.6] | 93.8% [89.6, 96.3] | 78.9% [73.4, 83.6] |
| P-C2 | 64.5% [52.1, 75.3] | 61.5% [49.4, 72.4] | 38.5% [29.7, 48.1] | 88.8% [83.8, 92.4] | 88.0% [82.9, 91.7] | 74.1% [68.3, 79.2] |
| M1 | 46.5% [37.6, 55.6] | 81.5% [70.4, 89.1] | 51.0% [41.5, 60.4] | 76.0% [70.4, 80.8] | 94.2% [90.2, 96.7] | 79.4% [73.9, 83.9] |
| M2 | 71.2% [59.4, 80.7] | 72.3% [60.4, 81.7] | 45.2% [36.0, 54.8] | 90.5% [85.7, 93.8] | 91.3% [86.7, 94.5] | 76.9% [71.3, 81.7] |
| **L** (proxy) | 75.5% [62.4, 85.1] | 61.5% [49.4, 72.4] | 38.5% [29.7, 48.1] | 92.9% [88.4, 95.7] | 88.0% [82.9, 91.7] | 74.1% [68.3, 79.2] |

On the unambiguous stratum every option gives the same figures as P (precision 99.3%, recall 100%;
143/144 and 143/143).

Per source, P's weak spot is **GDELT** (ambiguous recall_index 41.2% [21.6, 64.0], 7/17): ten of P's
thirteen index-person misses are "Drake" in GDELT headlines ("Top5 ignites beef with Drake", "Drake
Hits Up Oktoberfest In Germany"), where the sample holds only the headline and no context word. In
production, GDELT gives each article's full list of person and organisation names ([W3-context-matching
§GDELT](../research/v2/W3-context-matching.md#gdelt)), which the headline-only sample cannot show.
On Wikipedia P's index-person recall is 100% (25/25); on Hacker News 87.0% (20/23).

### What a real L would cost, and why only a proxy was measured

* The public OpenTapioca instance the research named as the best fit ("public instance at
  opentapioca.org", research/v2/W3-names.md C4) **no longer resolves**: `curl https://opentapioca.org/api/annotate`
  failed with "Could not resolve host" on 2026-11-14 (measured from this worktree). Self-hosting it means
  building its index from the Wikidata dump, which the research measured at 103.7 GB (W3-names.md §B).
* ReFinED and the other linkers need a pinned model and knowledge base and the full text of every
  mention (W3-names.md C4). The proxy above uses the same ingredients a linker uses (all-Wikidata
  candidates, a popularity prior, context compatibility) so it shows the direction, but **it is not a
  trained model, and a trained model might do better. That is unverified.**

## Options and trade-offs

| Option | Gains | Costs | SPEC criteria |
|---|---|---|---|
| **A. Stay on P, no escalation** (chosen) | Already approved and wired for redirects; the highest recall on index people of any option except M1 (80.0%); precision-first, as the owner chose; no model; deterministic daily run | Ambiguous precision is low (55.9%) because some globally shared one-word names pass as "unique" (Psy, Bono, Ninja, Pelé, KSI, Adele); recall_index 0.80 has a lower bound of 0.687, just under 0.7 | Simple, scalable (fixed rule per alias), arbitrage-free on fake aliases (red team R2-8 b: P moves 0) |
| B. Escalate to L (entity linker) | Best ambiguous precision measured (75.5%, proxy) | Lower recall on index people (61.5%), below the floor however it is read; needs the text of every mention from every source (Bluesky and HN counts come from count endpoints today); a pinned, opaque model whose updates rewrite history; the public OpenTapioca instance is gone; the owner's record says L for scoring needs a new owner approval (w3-names.md, "does not allow" 2) | Weakest on "simple"; adversarial context against models is unverified; popularity prior helps against R2-8 c (a "nobody" has few sitelinks) but is itself a rich-get-richer prior |
| C. P-C2 (C2 as written) | Precision up (64.5% ambiguous, 88.8% overall) | Recall on index people drops to 61.5%, below the floor: Adele, Zendaya, Lorde, KSI lose their bare-name mentions because some other Wikidata item shares the name | Simple; a new item with the same label can switch a name off for everyone (research D1 "denial") |
| D. M1 (C3 terms from Wikidata) | +1 recall (81.5%) | Precision falls to 46.5%: generic one-hop labels ("tiger", "speed", "United States") fire on unrelated text | Simple, but noisier |
| E. M2 (name-boundary rule) | Precision 71.2% at recall 72.3% on this sample | Designed after seeing the errors, so the numbers are optimistic; breaks headline-case text ("Drake Iceman Livestreams") | Simple; must not be adopted without a fresh sealed evaluation (w3-names.md, "does not allow" 4) |

## Decision

**Do not escalate to L. Policy P stays the W3 matching policy.**

Reasons, in order:

1. **L does not fix the problem it was meant to fix.** The floor exists to protect recall on people with
   shared names. The L proxy lowers that recall from 80.0% to 61.5% on index people (and from 50.0% to
   38.5% on recall_all). Escalating would trade recall for precision, the opposite of what the floor asks.
2. **The 0.50 trigger is mostly the denominator.** 39 of the 104 rows are other people with the same name,
   and recall_all is capped at 0.625 for every option. The owner's floor is worded as "minimum acceptable
   recall for ambiguous **people**" (w3-names.md Q2), meaning index people with shared names. On that
   reading P measures **0.80** (52/65), above the floor. This is not a change to the owner's metric. It
   is the same relative recall with the denominator restricted to the people the floor is about, and both
   figures are reported side by side. Under either reading, escalating to L does not help (point 1).
3. **SPEC "simple" and the daily run.** L needs every mention's full text from every source, a pinned
   model and a large knowledge base, and the public instance it was chosen for is gone. The daily index
   must run without a human. P is a fixed lookup plus a fixed word list.
4. **Arbitrage.** P is the policy the red team found moves 0% of credit under fake aliases (R2-8 b,
   redteam/REPORT.md). L's popularity prior would help against R2-8 c (burying a rival via a
   newly admitted "nobody"), but it adds an untested attack surface (adversarial context) and a gameable
   prior (research option B's objection to priors applies).

### Conditions and follow-ups (for builder and research tasks; this decision does not change code)

1. **Report both recall figures from now on.** The resolver eval should print recall_index next to the
   existing relative recall, so the floor is tested on the people it is about. This is reporting only. It
   does not touch P's parameters or `parameters_sha256`.
2. **Re-test on a sealed split before treating the floor as passed for good.** recall_index is 0.80 with
   a lower bound of 0.687 on n=65. When the planned sealed test split exists (w3-names.md caveats), the
   rule stays: if P's recall_index on it is below 0.70, this question reopens.
3. **P's real weakness is precision, not recall**, on globally shared one-word names that pass as
   "unique" because `ambiguity_global` is sparse (the P-C2 run shows this). Two remedies were measured,
   P-C2 and M2. Neither is adopted: P-C2 drops recall below the floor, and M2 was designed on this sample.
   A future task may pre-register M2 (or a variant) and test it on the sealed split. That is a parameter
   change and needs the recorded reason and fresh sealed evaluation that w3-names.md requires.
4. **Context matching for non-Wikipedia sources** follows
   [research/v2/W3-context-matching.md](../research/v2/W3-context-matching.md). Most of P's misses are
   GDELT headlines, which full GKG rows should fix (the names list for each article).
5. **No L for scoring.** If a later sealed evaluation of a *trained* linker shows higher recall_index
   than P at no lower precision, that would be new evidence. Switching scoring to L would still need a
   new owner approval (w3-names.md, "does not allow" 2).

## What this decision does not do

It does not change P, its parameters or word lists, the 0.7 floor, the frozen v1 contract
(`tests/acceptance/`, `popindex/types.py`), the Definition, or any score. It changes no pipeline code.
