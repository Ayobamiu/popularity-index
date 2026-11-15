# Preflight 2: full acceptance after fix-month-end-floor (2026-11-15)

**Task:** `preflight-final-2`. Ran the three acceptance commands once each after
`fix-month-end-floor` (`decisions/month-end-floor.md`). No edits to
`tests/acceptance/`, `popindex/types.py`, tests, scoring code, or thresholds.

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
- **Counts:** **695 passed, 1 deselected** in 387.83s (0:06:27)
- Deselected: frozen YouGov clause (owner-accepted G-10; `decisions/w4-yougov.md`)

### 3. Offline validate

```
uv run python -c "from popindex.validate import run; r=run(offline=True); assert r['n_people']>=100 and r['n_events']>=20 and r['event_recall']>=0.8, r; print(r)"
```

- **Exit code:** 0
- **Result:**
  ```
  {'n_people': 169, 'yougov_spearman': 0.591681257341868, 'n_events': 41, 'event_recall': 0.8780487804878049}
  ```
- Asserts held: `n_people>=100`, `n_events>=20`, `event_recall>=0.8`

## Docs updated

- `research/v2/final-gaps.md` row 9 and G-9 residuals: **695 passed, 1 deselected**, date 2026-11-15
- `research/v2/SUMMARY.md`: no full-suite test-count line to update

## Assumptions

- Tip includes `fix-month-end-floor`; full suite had not been re-run since that merge.
- No code change required; research + logbook only.
