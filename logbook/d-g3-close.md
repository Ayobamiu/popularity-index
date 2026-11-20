# d-g3-close: G-3 close-out (docs, final-gaps, summary, acceptance)

**Date:** 2026-11-15. **Task:** docs + status refresh after `b-g3-gdelt` and
`b-g3-text-sources`. No scoring code changed in this task.

## Docs updated (consistent with live P)

| File | Change |
|---|---|
| `METHOD.md` | Lead: P live on all name-queried sources; sample-and-scale formula; P vs v1 historical days; YouGov **0.5917** after GDELT P; month-end floor disclosure |
| `docs/v2-tools.md` | Removed “redirects-only” framing; P live on all name-queried sources; merges `c4f3d69` / `c37aedf`; R2-8 a test names; sample-and-scale |
| `research/v2/final-gaps.md` | **G-3 FIXED** (no `STILL OPEN` on G-3); criterion row 3 FIXED; residual list drops G-3 |
| `research/v2/SUMMARY.md` | W3 built/measured/still-open refreshed; YouGov table **0.5917** |
| `redteam/REPORT.md` | R2-8 summary row (a) already closed; owner-decision / status block updated so (a) reads closed with `test_committed_gdelt_mononym_leak_closed` |

Evidence merges: `c4f3d69` (`b-g3-gdelt`), `c37aedf` (`b-g3-text-sources`). Decisions:
`decisions/w3-context-gdelt.md`, `decisions/w3-context-sources.md`.

## Acceptance run

### 1. Frozen v1 contract

```
git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py
```

- **Exit code:** 0

### 2. Full suite (deselected frozen YouGov clause)

```
uv run pytest tests -q --deselect tests/acceptance/test_real_world.py::test_agrees_with_surveys_and_catches_known_events
```

- **Exit code:** 1 (2 failures, expected / disclosed; floors not weakened)
- **Summary:** `2 failed, 691 passed, 1 deselected in 350.90s`
- **Failures (same as `logbook/b-g3-gdelt.md`):**
  - `tests/redteam/test_r2_month_end_pump.py::test_pump_d_and_withhold_baseline_all_platforms`
    — `assert _rank_of(...) >= 20` fails at **15**
  - `tests/redteam/test_r2_month_end_pump.py::test_all_platform_last_three_days_period_bound`
    — `assert _rank_of(...) >= 20` fails at **8**
- Cause unchanged: after GDELT P, `month_rank()[130]` starts at month_change #42; same
  bounded gain enters the top 20. Design gain caps still hold. No pin change in this task.

### 3. Offline validate

```
uv run python -c "from popindex.validate import run; r=run(offline=True); assert r['n_people']>=100 and r['n_events']>=20 and r['event_recall']>=0.8, r; print(r['yougov_spearman'])"
```

- **Exit code:** 0
- **Printed yougov_spearman:** `0.591681257341868`
- Asserts held (`n_people` / `n_events` / `event_recall`). Shortfall remains owner-accepted
  (`decisions/w4-yougov.md`); P was not tuned toward it.

### Docs tests + fast set

- `uv run pytest tests/test_docs_v2_commands.py -q` → **20 passed**
- `uv run pytest -m 'not slow' -q` → **623 passed, 71 deselected**
- `! grep -n 'STILL OPEN' research/v2/final-gaps.md | grep -q 'G-3'` → exit 0

## Assumptions

- G-3 is closed when live/refresh paths use P on every name-queried source and the GDELT
  snapshot is re-derived; leftover v1 historical ambiguous HN/Bluesky/CC-News days and
  `gdelt_geo` substring are honesty residuals, not open G-3.
- The two slow month-end-pump floor fails are a G-9 / red-team follow-up, not a docs pin fix.

## For later tasks

- Red team or owner: whether a fully paid all-platform month-end pump from #42 into the top 20
  (ranks 15 / 8) is acceptable, or the defence needs tightening.
- Re-fetch ambiguous HN/Bluesky historical days and CC-News 2026-11-05 under P when network
  and storage allow; move `gdelt_geo` to P.
- Sealed-split re-test of W3 `recall_index` still owed.
