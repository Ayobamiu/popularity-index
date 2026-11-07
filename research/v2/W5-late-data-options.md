# W5: late-data policy options

Task: `b-w5-backfill` (builder). Date: 2026-11-07. Companion to the W5 storage
research (`research/v2/W5-daily-storage.md`, whose open Question 1 this
extends) and to `redteam/REPORT.md` attack 9 (time-shift / backfill).

## What is already built (no decision needed)

Late, revised and backfilled data is handled in the update path without
changing how v1 scores are computed from a given set of observations
(`popindex/index.py` untouched):

* Every revision lands in a **new vintage**; committed vintages are never
  edited (`popindex/storage.py::write_vintage`, same-day changes go to
  `D.2`). `verify_vintages` detects any edit via manifest sha256.
* The **revision log** (`storage.revision_log`) derives, from the vintages,
  what changed and when it was first seen: one entry per `revised` row, per
  backfilled row, and per upstream deletion, with `prev_value`, `first_seen`
  and the vintage file. Each run log also records its `largest_revision`.
* Any past index rebuilds exactly **as known on date X**
  (`update.scores_as_of`, `python -m popindex update --as-of X`), by folding
  only vintages retrieved on or before X.
* **Gaps are reported per source** (`storage.gaps`, every run report, and
  `update --gaps`): explicit `missing` markers and silent seed-era days
  alike. Gaps stay missing; they are never written as 0.
* Offline tests: `tests/test_update_backfill.py` (11 tests). Ops guide:
  `docs/daily-update.md`.

## The policy choice (needs the owner)

Everything above is mechanics. One choice changes scores: **when a source
later corrects an old number, should the headline index use the correction,
or keep the first number it saw?** The build implements the safe default
**(a) latest value**, which keeps current behaviour: it is what a fresh
full pull gives (as v1 did), and it is the pre-existing default of
`fold_vintages`/`load_observations` (`policy="latest"`), so nothing already
published changes meaning. Past scores can still move when a correction
arrives, but visibly: the revision log shows it and `--as-of` reproduces
either side. Switching to (b) later is a one-parameter change
(`policy="first"` is already implemented and tested); no vintage is ever
rewritten either way.

## Question for the owner

**In one sentence: when a source later corrects an old number, should the
index use the correction or keep the first number it saw?**

*Options:*

(a) **Latest value (current default, recommended).** A correction replaces
    the old number everywhere it is used, so the index always reflects the
    best available data, exactly as a fresh full pull would give. Past days'
    scores can move when a correction arrives (bounded: a revised day `d`
    can only affect scores of days `d..d+29`, per METHOD.md steps 3 and 5),
    but every move is visible in the revision log and reproducible both
    ways with `--as-of`. Red-team attack 9 shows backfills converge to the
    on-time result whatever the arrival order. Downside: history is not
    frozen; a published number can shift days later.

(b) **First value (frozen history).** The first number seen for a day is
    kept forever; corrections are still recorded in vintages and the
    revision log, and remain available via `--as-of` comparisons, but never
    move published scores. Downside: scores keep known errors (for example
    Wikipedia's December 2025 bot inflation, documented in W5-daily-storage
    §"Per-source publication lag"), and it rewards a source that inflates
    first and corrects later.

(c) **Two tracks: frozen headline plus corrected series.** Publish each day
    once it is due and never move it (as in (b)), and additionally publish
    a corrected series that applies revisions (as in (a)), clearly labelled.
    Downside: two numbers for every day, so a reader citing the index must
    pick one; the choice of which is "the" index is itself a policy.

*Recommendation:* (a). It keeps the index equal to what the sources say now,
it matches v1 semantics, and the revision log plus `--as-of` close the real
risk of (a), which is history changing unnoticed. Options (b) and (c) add a
second notion of "the score" without removing any gaming vector: an attacker
who can rewrite a source's history can equally poison the first value.
