# 2026-11-06: Rewrite METHOD.md Definition in plain language

## What was done
Rewrote only the `## Definition` paragraph of METHOD.md as one plain-language
paragraph (112 words, 7 short sentences, no parentheses, no jargon). Left
`popindex/index.py`, `tests/acceptance/`, `popindex/types.py`, and all tests
untouched, and left `## Details` untouched.

## New paragraph
Each day, each platform ranks the people it sees from least to most attention.
Only the order matters, so extra fake views cannot push the top person any
higher. Concrete example: beating 90 of 100 people scores about 0.9 there;
a person a platform does not show scores 0 there. Weighting in one sentence:
platforms that mostly agree with the rest count more, platforms that just copy
each other count as one. A day's score blends platform scores by vote share;
a month or any stretch is the average over its days with unseen days as zero.

## Accuracy check against popindex/index.py
- Ranking per (source, day), least to most: `_cell_percentiles` sorts by value,
  rank r of n maps to r/(n+1).
- Only order matters; leader capped: percentile depends only on rank; top of
  cell is n/(n+1), so extra views past #1 change nothing.
- Example "beats 90 of 100 -> about 0.9": r=91, n=100, q=91/101=0.901. True.
  (The task's draft wording "90th most-viewed" would mean near the bottom, so
  it was rephrased to "beats 90 of 100" to stay true of r/(n+1).)
- Absent scores 0: `_day_scores` uses `pct.get(p, 0.0)`; missing counts as 0.
- Weighting: `_source_weights` sets agreement from rank order vs other sources
  with own copies excluded (`w[t]*(1-sim)`), and `_votes` shares about one vote
  among copies/splits via the similarity matrix. "Agree more counts more; copies
  count as one" matches this without jargon.
- Daily blends by vote share: `D = sum w*q / sum w` (weighted mean).
- Period is mean over calendar days with unseen days 0: `period_score` sums
  daily scores and divides by number of days.

## Details section
No edit needed: `## Details` already states r/(n+1) (Step 2), Spearman
agreement (Step 3), self-copy exclusion via `w_t*(1-sim)` (Step 3), and both
copy-detection rules — same-day co-deviation `sim_day` and trailing-30-day
move similarity `sim_move` with the 0.1 floor (Step 3).

## Verification
- Word count of Definition block within 20-120; single paragraph; no `(`;
  no "consensus"/"weighted average"/"percentile"/"Spearman"/"correlated".
- `git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py`
  must stay clean; `uv run pytest tests -q` must pass.
