# Decision: W5 daily-update owner questions (revision policy, raw cache, Wikipedia route, publication timing)

**Date:** 2026-11-09
**Task:** `rv-final-gaps-v7` (final acceptance audit)
**Status:** Delegated decision (owner standing rule 2026-11-09). None of these changes what the
index measures, breaks SPEC.md's three criteria, or touches the frozen v1 contract, so they are
delegable. Before this file, `research/v2/W5-daily-storage.md` ("Question for the owner") and
`research/v2/W5-late-data-options.md` left them open and the code ran on defaults
(`popindex/update.py` module docstring: "still unanswered").
**Research:** [research/v2/W5-daily-storage.md](../research/v2/W5-daily-storage.md),
[research/v2/W5-late-data-options.md](../research/v2/W5-late-data-options.md).
**Related owner answer:** late-data option (b) in [redteam-fixes.md](redteam-fixes.md) already
settles duplicates (last value wins) and missing rows; it does not settle Q1 below.

## Q1. Revision policy (when a source corrects an old number)

- **Options:** (a) latest value; (b) first value seen; (c) latest but frozen after K days.
- **Trade-offs:** (a) matches a fresh full pull and v1, past days can move but every revision is
  logged and `--as-of` reproduces either side; (b) keeps known errors (e.g. Wikipedia bot
  inflation) and rewards inflate-then-correct; (c) adds a cutoff K an attacker can sit under.
- **Choice: (a) latest value.** Already built (`policy="latest"` default in `popindex/storage.py`
  and `popindex/update.py`); `policy="first"` stays implemented and tested but unused.
- **Idea in one sentence:** when a platform fixes an old count, we use the fixed count and keep a
  public log of what changed and when.

## Q2. Move `data/raw/` out of git (no score change)

- **Options:** untrack going forward; untrack and rewrite history; keep tracking.
- **Trade-offs:** untracking stops repo growth (12,842 raw files tracked on 2026-11-09) while
  manifests keep hashes for reproducibility; rewriting history breaks every clone; keeping it
  grows git by every daily fetch.
- **Choice: untrack going forward; do not rewrite history.** **Built** (G-5): `git rm -r --cached
  data/raw` (no history rewrite), `data/raw/` in `.gitignore`, committed sha256 (+ URL) index at
  `data/v2/raw-cache-manifest.jsonl.gz`, offline tests moved to `tests/fixtures/raw/`.
- **Idea in one sentence:** raw downloads become a local, re-downloadable cache instead of living
  in git.

## Q3. Wikipedia route at scale

- **Options:** keep per-article REST; switch to the `pageview_complete` daily dump.
- **Trade-offs:** REST is the exact v1 route but slow at 10k+ people; the dump has fixed cost but
  title/redirect handling may differ (unverified).
- **Choice: keep REST until a route-consistency check (as in red-team attack 10) shows both
  routes give identical values on a recorded month; then switch.** Matches what is built.
- **Idea in one sentence:** we only change where Wikipedia numbers come from after proving the
  new place gives the same numbers.

## Q4. Publishing a day before every source has delivered it

- **Options:** (a) the headline publishes only days at least the maximum source lag (2 days) old;
  (b) publish early with a "provisional" flag.
- **Trade-offs:** (a) is final on first publication and needs no flag; (b) is fresher but the
  day's score moves when the late source arrives (attack 9 shows the final result does not depend
  on arrival order).
- **Choice: (a) for the headline**, with an optional separate provisional view later.
  **Built** (G-6): `update._latest_payload` publishes the latest day every active scored source
  that covers it has delivered (stored data, or a `missing` marker whose 30-day retry window
  has closed); `history.csv.gz` is not held back.
- **Idea in one sentence:** the daily headline shows the most recent day every platform has
  already reported, so a published score does not change afterwards because a slow platform
  arrived late.
