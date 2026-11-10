# Decision: W8 shared-bias audit questions (Q1–Q3, Q6–Q8)

**Date:** 2026-11-09
**Task:** `rv-final-gaps-v7` (final acceptance audit)
**Status:** Delegated decision (owner standing rule 2026-11-09). None of these choices changes a
score: the audit is read-only (`popindex/audit_bias.py`, `score_input: false` in
`reports/bias-audit.json`). The file records the choices the builder `b-w8-audit-v3` already made
on the research recommendations, so that no built choice stands without a record.
**Research:** [research/v2/W8-bias.md](../research/v2/W8-bias.md) §5–§7.

Q4 (Naver/Yandex keys) is settled by the owner's answer in [W2-platforms.md](W2-platforms.md).
Q5 (location stays a separate lens) is settled by the owner-approved v2 contract in
[W6-location.md](W6-location.md). Neither is re-decided here.

| Q | Options | Trade-offs | Choice |
|---|---|---|---|
| Q1 reference mix | (a) UN population R1 only; (b) Pantheon R2 only; (c) both | R1 alone overstates the "gap" for fields where fame is genuinely skewed; R2 alone inherits Wikipedia editor bias; both costs one extra column | **(c) both R1 and R2** |
| Q2 audit severity | (a) informational; (b) warn in CI; (c) fail acceptance | (b)/(c) need pre-registered bands, which do not exist yet, and a hard bar would invite tuning sources to the bar | **(a) informational only**, until two post-W2 measurements exist |
| Q3 commit Wikidata attributes | yes (audit-only table) / no (fetch live each run) | Committing makes the audit offline and reproducible; the data is CC0 | **Yes**, `data/reference/wikidata_attributes.csv` (+ meta), never a score input |
| Q6 top-k under open universe | top-100/1000 only; also top-1% / top-5000 | More cuts cost nothing but add noise at small n | **top-100 and top-1000** now (`TOP_KS` in `popindex/audit_bias.py`); add top-1% once n > 100k |
| Q7 M2 vs W7 LOPO | separate report section; second pass/fail bar | A second bar duplicates LOPO and adds a tunable cutoff | **Separate section**, no pass/fail |
| Q8 China gap | document as known limit; block v2 on a paid/partner path | No feasible keyless or keyed Mainland-China API (research/v2/W2-platforms.md) | **Document as a known limit** |

**Rejected outright (they would change what the index measures, so they are not delegable):**
diversity-aware platform weights (option B), quotas toward a reference (C), Pantheon-blended
headline (E). Building any of them needs an owner `human` task.

**The idea in one sentence:** we publish, next to the ranking, how the top of the list compares
with the world's population and with long-run fame, so a shared tilt across platforms is visible,
but we never use that comparison to change anyone's score.
