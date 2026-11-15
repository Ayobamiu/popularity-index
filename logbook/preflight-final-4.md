# Preflight 4: full acceptance after red-team restorations (2026-11-15)

**Task:** `preflight-final-4`. Ran the three acceptance commands once each after
`rt-restore-alias-split-v2` (tip `7a3fe25`). No edits to `tests/acceptance/`,
`popindex/types.py`, tests, scoring code, or thresholds.

## Commands, exit codes, counts

### 1. Frozen v1 contract

```
git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py
```

- **Exit code:** 0
- **Output:** (empty)

### 2. Full suite (deselected frozen YouGov clause)

```
uv run pytest tests -q --deselect tests/acceptance/test_real_world.py::test_agrees_with_surveys_and_catches_known_events
```

- **Exit code:** 0
- **Counts:** **697 passed, 1 deselected** in 398.47s (0:06:38)
- Deselected: frozen YouGov clause (owner-accepted G-10; `decisions/w4-yougov.md`)
- Failing test names: none

### 3. Offline validate

```
uv run python -c "from popindex.validate import run; r=run(offline=True); assert r['n_people']>=100 and r['n_events']>=20 and r['event_recall']>=0.8, r; print('yougov_spearman', r['yougov_spearman'])"
```

- **Exit code:** 0
- **Printed:** `yougov_spearman 0.591681257341868`
- **Full result:**
  ```
  {'n_people': 169, 'yougov_spearman': 0.591681257341868, 'n_events': 41, 'event_recall': 0.8780487804878049}
  ```
- Asserts held: `n_people>=100`, `n_events>=20`, `event_recall>=0.8`

## Docs updated

- `research/v2/final-gaps.md` open-residuals G-9 row and summary row 9: **697 passed, 1 deselected**, tip `7a3fe25`, date 2026-11-15 (`preflight-final-4`)

## Assumptions

- Tip includes `rt-restore-alias-split-v2` (alias-hijack joint bound + split-under-floor trimmed-mean pooling); full suite had not been re-run since that merge.
- Count rose from preflight-final-2's 695 to 697 from new unit/red-team coverage in that restore (no failures).
- No code change required; research + logbook only.
