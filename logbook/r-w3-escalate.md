# 2026-11-14 — research W3: escalate P → L? (delegated) + context-matching plan

## Output
- `decisions/w3-escalation.md`: **Delegated decision (owner standing rule 2026-11-09)**: do **not**
  escalate to L. P stays the policy. Five options measured, with trade-offs, conditions and follow-ups.
- `research/v2/results/w3-escalation-eval.{md,json}`: precision, recall_all and recall_index per
  option, per stratum and per source (95% Wilson), plus every mention whose outcome differs from P.
- `research/v2/w3_escalation/fetch_wikidata.py` (one-off fetch, polite with 429 back-off) and
  `wikidata_cache.json` (Wikidata snapshot of 2026-11-14: 30 ambiguous aliases, 586 candidate items,
  1,508 one-hop labels). `eval_escalation.py` re-runs offline:
  `uv run python research/v2/w3_escalation/eval_escalation.py`.
- `research/v2/W3-context-matching.md`: per-source plan (GDELT, Bluesky, HN, CC-News, Mastodon), 8
  cited sources, live probes.
- `docs/v2-tools.md`: link to the new decision (required by `tests/test_docs_v2_commands.py`).
- No pipeline code, P parameters (`parameters_sha256` 08f55cd3… unchanged), scores, METHOD.md or
  tests changed.

## What I did
1. Read decisions/w3-names.md, research/v2/W3-names.md (option L = C4), the resolver eval, policy.py
   and resolve.py, and the redteam/REPORT.md R2-8 rows.
2. Listed P's errors on the ambiguous stratum. **Finding:** 39 of the 104 QID-labelled ambiguous rows
   are *other* people who share the name (JJ Redick, Margaret Atwood, Josh Hamilton…). No resolver bound
   to the index alias table may credit them to anyone, so the resolver-eval recall (0.50) is capped at
   65/104 = 0.625 for every option. On the 65 real mentions of index people, P's recall is 0.80
   [0.687, 0.879].
3. Tried to run a real linker. The public OpenTapioca instance fails DNS ("Could not resolve host
   opentapioca.org", 2026-11-14). ReFinED and others need large model and knowledge-base downloads.
   Built an L-style proxy instead (all-Wikidata candidates + context compatibility + sitelinks
   prior), and three cheaper options (P-C2, M1, M2).
4. Measured them. L proxy: ambiguous precision 75.5% vs P 55.9%, but recall_index 61.5% vs P 80.0%.
   M2 and L were designed after reading P's errors, so their numbers are optimistic (stated in the
   decision).
5. Probed Bluesky and HN live for boolean OR (neither works; space = AND). Fetched docs for GDELT
   GKG 2.1, Bluesky OpenAPI, HN API, Mastodon search and timelines, and CC-NEWS.

## Assumptions
- The owner's floor "recall for ambiguous people" means index people with shared names. Both recall
  figures are reported, and the decision holds under either reading (L does not raise recall under
  either).
- The Wikidata search top 20 stands in for "all of Wikidata" in P-C2 and L.
- Wikidata requests used a generic User-Agent without personal contact data.

## Checks
- `uv run pytest -m 'not slow' -q`: 572 passed. Frozen contract diff is empty.

## For later tasks
- Builder: add recall_index next to the existing relative recall in `popindex/resolve.py`'s eval
  report (reporting only, no parameter change).
- The re-test on a sealed split is still owed. If P's recall_index on it is below 0.70, reopen.
- P's real weak point is **precision** on globally shared one-word names that pass as "unique"
  (Psy, Bono, Ninja, Pelé, KSI, Adele), because `ambiguity_global` is sparse. M2 is a candidate fix,
  to be pre-registered and sealed-tested.
- GDELT: match whole PERSONS entries (also closes R2-8 a), and use the row's name lists as context.
  Re-label a GDELT sample from GKG rows, since the current sample is DOC headlines only.
- Alias-table oddity: "Margaret" maps to Q20150 (Psy) through a `wikidata-alias` row in `data/v2/aliases.csv.gz`, possibly a bad Wikidata edit (research §D risk). Not
  investigated.
