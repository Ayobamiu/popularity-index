# rt-late-data: proposed scoring-side fixes (needs owner decision)

Source: red team R2 A7, [redteam/round2/rt-late-data.md](../../../redteam/round2/rt-late-data.md);
measured in `tests/redteam/test_r2_late_data.py`. Nothing here is built. The update/storage-layer
fixes (E1, E2, F2) are already in, because they change no scores on a healthy store.

## Q-LD1: duplicated rows (attack C2)

**In one sentence:** if a platform sends the same row twice, should we count it twice?

Today: we count it twice. METHOD.md step 1 sums raw values per (source, day, person), and the
updater does the same (`_fetch_day`, "duplicates are summed"). In the test, one duplicate of the
smallest person's row lifts them from #6 to #1 on that platform for that day (0.143 → 0.5).

| Option | What changes | Trade-off |
|---|---|---|
| (a) Keep summing (status quo) | Nothing | A buggy or hostile feed can double anyone it likes, and nothing records it |
| (b) Updater keeps one row per (person, day) and logs the repeats in the run report (`n_duplicates`) | `_fetch_day` takes the last value instead of the sum. Index unchanged | Breaks any plugin that relies on summing partial rows (e.g. one row per language edition). The v1 Wikipedia plugin pre-sums, so no v1 plugin breaks, but plugins would have to sum their own partials |
| (c) Keep summing but record `n_duplicates` per source-day | Visibility only | No protection |

**Recommendation: (b).** Plugins already return one row per person per day, so a repeated row
can only be a bug or an attack. No threshold or cutoff is involved.

## Q-LD2: partial days (attack D)

**In one sentence:** if a platform reports only some people for a day, should the others count
as 0 or as "not reported"?

Today: they count as 0 (METHOD.md step 4). That is deliberate, so a person cannot gain by deleting
themselves from a weak platform. But a platform that reports only the attacker for a day lifts
them 0.143 → 0.321 (#6 → #3). The day is not flagged as a gap and heals only if the missing rows
arrive within the 7-day look-back.

| Option | What changes | Trade-off |
|---|---|---|
| (a) Status quo | Nothing | Partial days are invisible and can only help whoever *is* reported |
| (b) Updater only: a person reported on day d−1 but absent on day d gets an explicit `missing` row, and gets retried for 30 days like a gap day | Storage records it. The fold still gives "no value", so scores are unchanged | Visibility plus a retry. No score change, so it is safe to build if you approve |
| (c) Scoring: treat a source-day as missing for everyone when it covers less of the universe than its own recent days (e.g. coverage relative to a 30-day median) | Index | Needs a coverage rule, which is close to a cutoff; it conflicts with SPEC's "simple" |

**Recommendation: (b) now. Revisit (c) only if (b)'s records show real partial days.**

## Related, already open

* Owner question Q1 (research/v2/W5-late-data-options.md): `policy="latest"` vs `"first"`. This
  decides whether attacks A1/B1/F1 (backfill and revision rewrite history) are allowed at all.
* rt-month-end (research/v2/redteam-fixes/rt-month-end.md): withholding D−30 and backfilling later
  combines A3 with A7. Its 30-day-window fix covers that combination too.
