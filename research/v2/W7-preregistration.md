# W7 pre-registration: event selection rules and check thresholds

Status: **committed 2026-11-07, before any v2 validation measurement.** Normative for the
W7 build (`ROADMAP-v2.md` W7). It fixes *how events are chosen* and *what counts as passing*
before anyone looks at scores. Thresholds below are justified only by prior commitments
(SPEC.md's frozen bars), published statistical conventions, and list-size fractions — never by
measured index values. Changes to this document require an owner decision recorded in
`decisions/`; re-running measurements is never a reason to change a threshold.

Inputs read: `ROADMAP-v2.md` (W7), `SPEC.md` (Validation), `METHOD.md` (Validation),
`popindex/validate.py`, `data/reference/events.csv` (41 rows), `data/reference/people.csv`
(210 people, 9 fields, 47 countries), `data/reference/WINDOW` (2025-01-01..2026-10-31),
`tests/acceptance/test_real_world.py` (frozen bars: `yougov_spearman >= 0.6`,
`event_recall >= 0.8`).

Companion proposal with options and sources: `research/v2/W7-checks.md`.

## 0. No-looking rule (procedure)

1. The expanded event set (§1) is selected, frozen, and committed — with its SHA-256 recorded in
   the builder's logbook entry — **before** `validate` (or any code computing the §2 metrics) is
   run on the expanded set.
2. Selection uses only `people.csv`, the window, portal/dated-news text, and the rules below.
   Index scores, ranks, daily series, and every validation metric are off-limits during selection.
3. Each check is measured **once** on the frozen inputs. If a check fails, the fix goes into the
   method or the data, never into the thresholds (§4).

## 1. Event selection rules

**E1 — Universe.** Every row's `person_id` is one of the 210 IDs in `data/reference/people.csv`.
No one else, no exceptions.

**E2 — Window.** Every `date` falls in 2025-01-01..2026-10-31 inclusive (`data/reference/WINDOW`).

**E3 — Size.** The file holds **≥150 rows**, including the existing 41 rows kept unchanged
(same `person_id`, `date`, `description`, `source_url`; new columns may be added uniformly to all
rows, existing values are never edited).

**E4 — Field quota.** Every field present in `people.csv` (music, film_tv, sport, politics,
business, tech, religion, literature, internet) accounts for **≥10 events**, counted by the
event person's field. (Film and TV are the single `film_tv` field in `people.csv`.)

**E5 — Country quota.** The event persons span **≥20 distinct countries** (`country` column of
`people.csv`).

**E6 — Temporal spread.** Every calendar quarter of the window (2025-Q1 … 2026-Q4, 8 quarters)
holds **≥10 events** by event date.

**E7 — Per-person cap.** No `person_id` appears in more than **5 rows**.

**E8 — Eligible event types (closed list).** New rows use exactly one of these `type` values
(the existing 41 rows keep their current free-text values untouched):

| `type` | Eligible happenings |
|---|---|
| `election_or_appointment` | elected, appointed, sworn in, nominated to public office |
| `award` | won a named prize or honour |
| `release` | album, film, TV series, book, or game launched / premiered |
| `sports_result` | final, title, record set or broken, upset, transfer, fight |
| `scandal_or_crime` | arrest, charge, trial, verdict, sentence, admitted misconduct |
| `death` | death of the person |
| `relationship` | marriage, divorce, birth of a child (documented, not rumour) |
| `health` | hospitalisation, diagnosis, surgery (documented) |
| `retirement_or_departure` | retirement, resignation, stepping down, withdrawal |
| `announcement` | candidacy declaration, company / product / policy launch, acquisition |
| `diplomatic_or_state` | state visit, summit, state honour, state funeral attendance |
| `attack_or_incident` | person victim of an attack, accident, or assault |
| `protest_or_movement` | leading or headlining a major protest or movement action |
| `milestone` | first-ever or record achievement outside sport (e.g. auction record) |

**E9 — Documentation.** Every new row carries a `source_url`: a dated news report from an
established outlet, published within 7 days of the event date. `portal_url` cites the Wikipedia
Current Events day page when it carries the item; when the portal has no such item (common for
entertainment releases), `portal_url` stays empty and `verification` notes the retrieval date and
that no portal item exists. `portal_category`, `items_that_day`, `items_in_window` follow the v1
conventions where a portal item exists, else stay empty.

**E10 — Discovery procedure (fixed order).**

1. Crawl every Portal:Current_events day page for 2025-01-01..2026-10-31; extract items naming
   any universe person (match on `enwiki_title` or Wikidata label/alias). Keep eligible types.
2. Dedupe per E11.
3. Fill quota gaps field by field, in alphabetical field order; within a field, persons in
   ascending `person_id` order; within a person, earliest eligible dated-news event first.
   Entertainment/trade press counts as established outlets for E9 at this step.
4. Take candidates in that order until the total is ≥150 **and** E4–E7 all hold, then stop
   (finish the current person before stopping). Cap the file at 200 rows.

**E11 — Dedupe / tie-breaks.** Same person within any 7-day span → a single row: keep the
earliest date; prefer `subject_role` = `primary` over `secondary`; then prefer a row with a
portal item. Same person and same date with several items → the same preference order applies.
No two rows share a (`person_id`, `date`) pair.

**E12 — Exclusions.** No rumours or single-anonymous-source stories; no recurring scheduled slots
(weekly episode, regular column, routine match); no anniversary pieces where nothing new happened
(a new proceeding about an old death, e.g. a trial opening, is eligible); nothing dated outside
the window even if reported inside it.

**E13 — Roles.** `subject_role` is `primary` (the person is the story's subject or actor) or
`secondary` (the story is about something else but turns on them, e.g. their record broken by
another). Both count toward recall, as in v1.

**E14 — Schema.** New rows use the v1 columns: `person_id,name,date,type,description,source_url,
subject_role,portal_category,portal_url,items_that_day,items_in_window,verification`.

## 2. Metrics and pass thresholds

Shared definitions. **Spearman** is `popindex/validate.py::spearman` (Pearson of average ranks;
ties share a rank). **Daily ranks**: all 210 universe people every day, ordered by daily score
descending with missing days counting as 0, ties (and NaN, last) broken by ascending `person_id`
— the `rank()` semantics. Calendar months are 2025-01 … 2026-10 (22 months).

**M1 — Leave-one-platform-out (LOPO).** For each source `s` in the registry and each calendar
month `m`: LOPO scores are `period_score` over month `m` computed on all observations **except**
`s`'s (weights recomputed without `s` — anything less is not leave-one-out); the held-out side
is `s`'s monthly totals (raw values summed per person over `m`, 0 where `s` has no observation).
People set: the union of both sides' keys (0 where a side lacks the person). Cells with fewer
than 50 people are skipped and reported. `rho(s,m)` is the Spearman correlation over the union.

- **PASS iff mean `rho` over all non-skipped cells ≥ 0.60 AND every source's mean over months
  ≥ 0.50.** Skipped cells are reported; more than 10% skipped fails the check.
- Why these numbers (a priori): 0.60 is SPEC.md's frozen survey-agreement bar, applied to
  cross-platform agreement as the "no inconsistent routes" criterion demands; 0.50 is the
  large-effect threshold for correlations in Cohen's conventions, used here as the floor so no
  single platform is entirely unpredictable from the rest.

**M2 — Event recall.** The v1 spike rule unchanged (`is_spike`: highest daily score in ±3 days
exceeds the trailing-30-day median by more than 0.03; missing days count as 0): continuity with
v1, and the frozen acceptance test already pins the bar.

- **PASS iff hits / rows over the frozen ≥150-row file ≥ 0.80.**
- Reported without thresholds (diagnostic): recall on `primary` rows only; recall per field.

**M3 — YouGov UK agreement.** `data/reference/yougov_uk.csv` mirrors the `yougov.csv` schema
(`person_id,name,fame_pct,popularity_pct,period,source_url,retrieved`), built only from
`namespace:"uk"` pages (redirect target `yougov.com/en-gb/...`), one row per person, entity-name
match checked per row as in v1.

- **PASS iff Spearman(full-window period scores, `fame_pct`) ≥ 0.60 over ≥100 covered people.**
- Why (a priori): the same instrument and the same frozen SPEC bar as the US check (≥100 people,
  ≥0.6), on a different panel.

**M4 — Pantheon HPI agreement.** `data/reference/pantheon.csv` with columns
`person_id,name,hpi,l,occupation,pantheon_slug,source_url,retrieved`, matched by Wikidata QID
(`wd_id` = `person_id`) against the Pantheon 2025 person dataset; people with no match are
excluded and reported.

- **PASS iff Spearman(full-window period scores, `hpi`) ≥ 0.50 over ≥100 matched people.**
- Why (a priori): HPI measures long-run historical fame — a related but distinct construct from
  current attention — so the bar is Cohen's large-effect threshold (0.50), one step below the
  0.60 survey bar.

**M5 — Stability.** Ranks per the shared definition above.

- **S1 jitter: PASS iff the median over all person-days (210 people × every day after the
  window's first) of |rank(d) − rank(d−1)| ≤ 5.**
- **S2 unexplained jumps: PASS iff the fraction of person-days with |rank(d) − rank(d−1)| > 20
  AND no event row for that person within ±7 days ≤ 0.02.**
- Both must pass. Why these numbers (a priori): 5 and 20 ranks are ≈2.5% and ≈10% of the
  210-person list — day-to-day order should be near-static, with headroom for event-driven moves
  via the ±7-day exemption.

## 3. Reporting

`validate.run()` keeps its four v1 keys byte-identical and gains: `lopo_mean`, `lopo_per_source`,
`lopo_cells`, `lopo_skipped`, `yougov_uk_spearman`, `yougov_uk_n`, `pantheon_spearman`,
`pantheon_n`, `event_recall_primary`, `event_recall_per_field`, `stability_jitter`,
`stability_jump_rate`.

## 4. Failure rule

A failed check fails validation. Thresholds change only by owner decision recorded in
`decisions/`, never by re-running or by inspecting near-misses.
