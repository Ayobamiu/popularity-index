# Logbook: b-w4-weights (Build W4 part 2: equal weight per kind, split per operator; Definition)

**Date:** 2026-11-09. **Outcome: W4 is live** (`popindex.index.WEIGHTING = "w4"`).

## What is built

- `popindex/w4weights.py`: the owner-approved weights (decisions/w4-weights.md). Each populated
  pinned kind gets an equal share (Q3 B). Inside a kind the share is split equally per declared
  operator, after merging exact-copy sources (Q4 a). Counts of people are used over counts of
  actions inside an operator (Q5 a). There is no agreement factor, co-movement floor or GLS (Q6).
  A source never admitted to the registry gets 0. A kind with a lone operator gets a half share
  (delegated: decisions/w4-single-operator-kind.md; without it a one-platform GDELT pump lifts a
  rank-80 person to rank 10).
- `popindex/index.py`: `_day_scores`/`daily_scores` use W4 weights, so `period_score`, month
  changes, the daily update, queries and checks all use them. Days with no registry-admitted source
  (synthetic test worlds, including the frozen acceptance worlds) keep the v1 rule. The co-movement
  prior is only computed on those days.
- `tests/test_w4weights.py`: equal share per kind and per operator, no kind ever above 1/K,
  exact-copy merging, people over actions, unadmitted sources get 0, routes inherit their operator,
  a k-source Sybil swarm under one operator gains nothing (k = 1, 2, 5, 20), and
  `test_w4_is_the_live_weighting` (the default `daily_scores` equals the W4 day scores).
- METHOD.md: the Definition now uses draft (a) from research/v2/w4-weights.md, quoted verbatim in
  place of v1's agreement/vote sentences. Step 3 under W4 is documented as live, along with its
  arbitrage bounds. Known limits disclose YouGov 0.598.

## Decisions recorded

- `decisions/w4-yougov.md`: the owner's answer "1 a" (2026-11-08), quoted verbatim, accepting
  yougov_spearman below 0.6 under W4, plus the measured values. The frozen test is not edited.
- `decisions/w4-single-operator-kind.md`: delegated lone-operator half share.
- `decisions/w4-redteam-repins.md`: delegated rule for re-pinning v1-era measured numbers (design
  bound asserted, plus a tight W4 pin).

## Changed numbers (old, new, why)

Red-team targets still come from the live ranking at the original fixed indices 80, 105 and 130
(under W4: Q11459, Q1354960, Q2388576). No xfail, skip or deselect was added.

`tests/redteam/test_r2_month_end_pump.py::test_all_platform_last_three_days_period_bound`:

| Assertion | Old | New | Why |
|---|---|---|---|
| month_change gain, 3-day all-platform pump, idx 130 | `<= 0.06` (v1 measured +0.059) | `<= 3/30` (design bound) **and** `<= 0.061` (W4 pin) | W4 measures +0.0608 on the live index-130 person. 0.06 was a v1 measurement, not the defence's bound |
| period_score gain, same attack | `<= 0.06` | `<= 3/30` **and** `<= 0.061` | same, W4 measures +0.0608 |
| added: mechanism bound | none | gain `<= sum(1 - s_d)/30` over the pumped days | derived from the method, not measured |
| rank >= 20, A3 floor | kept | kept | unchanged |

Every other cap in that file (0.011, 1/90 per platform-day, 0.033, 0.008, 1/30, 2/30) passes
unchanged. The +0.0608 comes from the 30-day mean. The same person gains +0.0616 under v1 weights.

`tests/redteam/test_r2_alias_hijack.py` (exact rank pins, all v1-era measurements; the bounds are
kept, and a new assertion is added that the client never beats the single-platform pump):

| Pin | Old (v1) | New (W4) |
|---|---|---|
| LEAKS Lisa (overall, no-GDELT) | (7, 68) | (5, 62) |
| LEAKS Drake | (13, 85) | (14, 85) |
| LEAKS KSI | (108, 190) | (107, 193) |
| LEAKS Adele | (46, 110) | (46, 114) |
| LEAKS Enya | (95, 160) | (93, 168) |
| namesake steal TRUDEAU / WEEKND / CHOPRA | (73,68,65) / (50,36,35) / (103,95,94) | (70,63,63) / (51,35,35) / (99,89,86) |
| hijack policy R, Taylor case | (41, 43) | (42, 35) |
| hijack policy R, Drake case | (44, 73) | (45, 72) |
| bury ranks Swift / Musk / Drake | 42 / 26 / 72 | 35 / 16 / 71 |

Why: these are exact ranks in the live index, and they move when the weights change. The source
ranks (first two numbers of each LEAKS entry) are unchanged. The >= 50-place GDELT-leak bound and
the bound that the client never beats the pump still hold.

Design bounds asserted inside each re-pinned test (added after review, 2026-11-09): every alias-hijack
test that pins a W4 rank also asserts the W4 design bound in the same test. GDELT is the lone operator
of `news_mentions`, so any change to a person's GDELT counts moves their month score by at most GDELT's
normalised weight (live 1/4; asserted <= 1/3 = 1/K for K = 3 kinds). `test_committed_gdelt_shows_mononym_leak`
asserts that bound plus `pump_rank <= overall <= no_gdelt` (keeping the >= 50-place bound).
`test_namesake_steal_bounded_by_single_pump` asserts it for f = 1 (keeping `>= pump_rank` and `>= 20`).
`test_bury_rank_numbers` asserts it for kept = 0, and also asserts that burying never improves the
victim's rank. No threshold was loosened.

`research/v2/results/lopo.{json,md}` are regenerated by `tests/test_check_lopo.py` from the live
period scores, so they now reflect W4. No check code changed. redteam/REPORT.md R2-3 notes the
re-pin.

## Acceptance

- Frozen contract: `tests/acceptance` and `popindex/types.py` are unchanged against `contract-v1`.
- The only acceptance exception is the Spearman clause of
  `test_agrees_with_surveys_and_catches_known_events` (W4 0.598 < 0.6). The owner accepted it, "1 a".

## Checks run (this attempt)

- `uv run pytest -m 'not slow' -q`: 503 passed.
- `uv run pytest tests -q --deselect tests/acceptance/test_real_world.py::test_agrees_with_surveys_and_catches_known_events`:
  571 passed, 1 deselected (4 min 2 s).
- Offline validate under W4: n_people 169, n_events 41, event_recall 0.878, yougov_spearman 0.5981
  (v1 weights measured 0.601, recall 0.854).
- `git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py`: clean.

## Attempt history

Attempts 2-3 built W4 and made it live. Attempt 4 switched it off while the owner's YouGov answer was
unconfirmed. Attempts 5-9 failed on a Cursor network outage. This attempt restores attempt 4's code,
makes W4 live again under the owner's recorded "1 a", and keeps attempt 3's red-team re-pins with
their design bounds.

## Confirmation run (2026-11-09, final attempt)

Kept attempt 4's code without changes and re-ran the acceptance checks:
`git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py` came back clean; the full suite
(with only the YouGov test deselected) gave 571 passed, 1 deselected in 4 min 12 s; offline validate passed
its assertions with yougov_spearman 0.5981 (owner accepted below 0.6 with "1 a", decisions/w4-yougov.md).

## Review fixes (2026-11-09, attempt 1 of this run)

- METHOD.md: the v1 Step 3 header no longer says "still the live rule ... switched off". It now says
  W4 is live and v1 Step 3 applies only to days with no registry-admitted source (synthetic worlds).
  A duplicated stray fragment under it was removed.
- tests/redteam/test_r2_alias_hijack.py: W4 design bounds added inside the LEAKS, namesake and bury
  pin tests (see above). No pin changed in this attempt.
