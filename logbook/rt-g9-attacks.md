# G-9 part 2: discovery spam (built), stolen handles, R2-6

Task `rt-g9-attacks-2` (attempt 2 after 60 min timeout). Red team only; no method fixes.

## What I did

1. **Discovery spam vs built universe + W1 pool** — offline attacks on `run_w1_daily` /
   `entry.admit` / pool refresh. Tests in `tests/redteam/test_r2_discovery_spam_built.py`.
2. **Stolen real handles** — claim Swift's committed X handle; measure alias-table P, live
   Bluesky name-search, and prospective handle-keyed Bluesky re-attribution. Tests in
   `tests/redteam/test_r2_stolen_handles.py`.
3. **R2-6** — adversarial backfill order through `update.run`; staggered same-operator Wikipedia
   split under W4. Tests in `tests/redteam/test_r2_backfill_order.py`.
4. **R2-10 re-check** — C7–C9 suffix tests still assert attack fails after the operator fix.
5. Wrote REPORT.md entries (summary table, R2-6, R2-7 built, R2-8 stolen, R2-10 re-check).

## What I found

| Attack | Works? | Numbers |
|---|---|---|
| Wiki-top spam → built members | **yes** | 200/200 admitted |
| GDELT name spam → universe | **no** | miss audit only |
| Cheap sitelink stub in snapshot | **yes** | admitted as sparql-snapshot |
| Spam → reference pool tops | **yes** | 50/50 with 1e9 attention |
| Joiners outside pool | **no** (defence) | scores unchanged |
| Spam inside pool | **yes** | every real score falls that day |
| Stolen handle → live Bluesky | **no** | name search; 0 rank change |
| Handle-keyed Bluesky takeover | **yes (prospective)** | Weeknd #109→#93; Swift #4→#51; +0.059 score |
| R2-6 backfill order | **no** | forward ≡ reverse (bit-identical) |
| R2-6 staggered split | **no** | tau 1.0 under W4 |
| R2-10 C7–C9 | still **fixed** | weight 0 |

## Fix needed (findings only; not implemented)

* **Pool contamination:** keep uncorroborated wiki-top/snapshot joiners out of top-N / stratified
  sample until multi-source evidence, or protect prior-quarter honest tops from single-source floods.
* **Handle-keyed social counts:** if ever used, bind to stable IDs (DID / P6552), not editable
  handle strings.
* R2-6 needs no new fix; L4 backfill *content* pump remains the open residual.

## Later tasks must know

* Built R2-7 / stolen-handle / R2-6 gaps from `final-gaps.md` are now measured.
* New tests are all under ~2.5 s (not added to SLOW).
* Frozen v1 contract untouched; no scoring/method code changed.
