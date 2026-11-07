# W5 research: daily update design and storage layout

Task: `r-w5-storage` (researcher). Date: 2026-11-06. No code was changed.
Inputs read: `ROADMAP-v2.md` (W5, "Laptop limits"), `SPEC.md`, `METHOD.md` (steps 3 and 5),
`popindex/sources/_snapshot.py`, the four plugins, `data/snapshots/*.meta.json`, `scripts/refresh_*.py`,
`redteam/REPORT.md` attack 9.

Every external claim has a URL in `## Sources` (cited as [S1], [S2], ...). Claims marked
**(local)** were measured in this repo on 2026-11-06 with the command shown. Claims marked
**(unverified)** are my belief and have not been checked against a primary source.

## The idea in one sentence

Every day, fetch only the days each source has finished publishing (plus a short look-back to catch
late or corrected numbers), save what arrived as a new dated file that is never edited again, and
compute the index from those files, so you can always rebuild exactly what any past day's index said.

## What exists today (local facts)

* v1 storage is one file per source: `data/snapshots/<source>.csv.gz` (`person_id,date,value`) plus a
  `<source>.meta.json`. Each holds 210 people × 669 days (2025-01-01..2026-10-31) = 140,490 rows
  (GDELT: 136,710, because it has no rows for missing days). Compressed sizes: 360–756 KB, about
  3–5.4 bytes per row; uncompressed about 22–25 bytes per row. **(local:** `du -sh data/snapshots/*`,
  `gzip -dc … | wc -l -c`**)**
* `data/raw/` is **committed to git**: 12,408 files. Disk use: Wikipedia 244 MB, Bluesky 63 MB,
  HN 39 MB, GDELT 2.7 MB. `.gitignore` does not exclude it. **(local:** `git ls-files data/raw | wc -l`,
  `du -sh data/raw/*`**)** ROADMAP-v2 asks for raw caches to be kept out of git (see Question 2).
* Raw caches are keyed per person-month (Bluesky, HN), per article-year (Wikipedia) or per day
  (GDELT bulk, with `sha256`, `url`, `retrieved`, `status`). 18 of the 669 GDELT days are
  `"status": "missing"` (HTTP 404 at GDELT), which is 2.7%. **(local:** `grep -h -o '"status": …'
  data/raw/gdelt/bulk/*.json | sort | uniq -c`**)**
* A day's score depends on data from its trailing 30 days `[d−29, d]` (co-movement similarity,
  METHOD.md step 3), and `period_score` is the mean of daily scores (METHOD.md step 5). So **a
  revised value on day `d` can change the scores of days `d … d+29`**, and nothing before `d`. This
  bounds the work needed to recompute after late data.
* Attack 9 showed that once a backfill arrives, scores are bit-for-bit those of on-time delivery,
  for any arrival order, while a 7-day lag costs agreement (lowest tau 0.948) but singles nobody out
  (`redteam/REPORT.md`). So the index can absorb late data. The open risk is **that history changes
  without anyone noticing**. The design below closes that.

## Per-source publication lag and revision behaviour

| Source (v1 route) | When day D is available | Can old values change? | What we do |
|---|---|---|---|
| Wikipedia, REST per-article pageviews | About 1 day after the UTC day ends. Third-party docs say "a delay of about a day" [S1], "generally takes a full 24 hours … sometimes longer", and yesterday may be blank rather than 0 [S2]. Airbyte never requests dates later than two days ago [S3]. The bulk `pageview_complete` daily file for 2026-10-01 was posted 2026-10-02 02:29 (server time) [S5]. | **Yes, documented.** Wikimedia found bot traffic misclassified as `user`. It deployed a new heuristic on 2026-04-04 and **backfilled public pageview data back to 2025-12-01 between 2026-04-28 and 2026-05-15** [S6]. A 2025 incident corrected March–August 2025 user pageviews by 2–15% per month [S7]. Earlier datasets were also backfilled months later [S8]. Classifier changes in 2020 changed what counts as `user` [S9]. | Lag L=2 days. Re-check the full history weekly. That costs no extra requests, because one per-article request covers any date range (v1 already fetches the whole window in one request per article, see `wikipedia.meta.json`). |
| GDELT 1.0 daily GKG (bulk) | GDELT 1.0 "posts the previous day's data at 6AM EST of next day" [S10] (≈11:00 UTC). | No revision policy is documented **(unverified)**. Some days are never published: 18/669 = 2.7% returned 404 **(local)**. gdeltPyR also warns that "some time intervals can have missing data" [S10]. | L=1 day, fetched after 12:00 UTC. A missing day stays *missing* (no rows, never 0) and is retried for 7 days. A stored `sha256` per day file lets a re-fetch show whether GDELT replaced a file. |
| Hacker News via Algolia | The search API filters on `created_at_i` (Unix seconds) [S11], and the index is near-real-time **(unverified: no published latency)**. A comment made on day D is dated D whenever it is indexed. | Counts for past days can go **down** when items are deleted or flagged dead and leave the index **(unverified)**. The API has a ~1,000-hit pagination ceiling per query and a rate limit of 10,000 requests/hour/IP [S12]. | L=1 day. Re-check the last 7 days daily. |
| Bluesky `app.bsky.feed.searchPosts` | Real-time AppView search **(unverified latency)**. `since`/`until` filter on `sortAt`, "which may not match `createdAt`" [S13]. | **Yes, by design.** `sortAt` = `createdAt` whenever `createdAt` is between the Unix epoch and `indexedAt` [S14]. A post indexed today that *claims* last week's `createdAt` therefore appears in last week's count. The Bluesky app flags a post as backdated when `createdAt` is ≥24 h before `indexedAt` [S15]. `hitsTotal` "may be rounded/truncated" [S16], and v1 saw it saturate at 10,000 (`bluesky.meta.json`). Deleted posts likely drop out of later counts **(unverified)**. | L=1 day. Re-check the last 7 days daily. **Backdating is a cheap late-data attack vector** for W11 (red team): a client can post today with old `createdAt` values. |

Wikimedia's own robot policy asks for fewer than 5 concurrent requests, fewer than 10 requests per
second, and an identifiable User-Agent [S17][S18]. The daily job keeps v1's `popindex/<version>
(research)` agent and its per-source pacing.

**Why the Wikipedia backfill matters.** Our v1 snapshot was retrieved on 2026-11-06, after the
May 2026 correction, so it holds the corrected numbers. A daily job running in January 2026 would
first have stored the *uncorrected* December numbers. When the correction arrived, it would have had
to either keep the old numbers or replace them. That is exactly the choice in Question 1, and it is
why every value must carry the date it was retrieved.

## Options

### A. Storage format for committed snapshots

| | CSV.gz (v1 today) | Parquet | SQLite |
|---|---|---|---|
| Dependencies | stdlib `csv` + `gzip` [S19] | needs `pyarrow` or similar, a large third-party binary wheel [S20] | stdlib `sqlite3` [S21] |
| Size per row | ~4 B compressed **(local)** | smaller (columnar plus dictionary/RLE encoding [S22]). No local measurement. | about uncompressed size plus indexes (> 25 B/row) **(unverified)** |
| Git behaviour | Small immutable files are ideal. Rewriting a `.gz` daily stores a full new blob each time, because compressed bytes delta poorly [S23]. | Same as `.gz` (binary). | Worst: one big binary that changes on every write gets a new full blob per commit [S23]. |
| Diff/audit | `gzip -dc \| diff` works, and a human can read it | needs tooling | needs tooling |
| Determinism | byte-identical output if `mtime=0` is passed to `gzip` [S19] | depends on library version | file layout is not canonical **(unverified)** |
| Query speed at scale | full scan per file, but partitions keep scans small | fast column scans | fast indexed queries; SQLite suits local single-user analysis [S24] |
| v1 compatibility | `SnapshotSource` already reads it | new reader | new reader |

### B. What gets committed

1. **Rewrite monthly partitions in place** (`obs/<source>/<YYYY-MM>.csv.gz` rewritten daily). This is
   simple, but each daily rewrite of the current month adds a full new blob. At the scale below that
   is ~1.2 MB × 10 sources × 30 days ≈ 360 MB of git per month. It also hides revisions: nothing
   shows which value changed.
2. **Plain (uncompressed) CSV partitions in git.** Git's delta compression handles appended text
   well [S23], so the repo grows slowly. But the working tree is about 6× bigger (~25 B/row), and
   revisions are still silent.
3. **Append-only vintages plus derived partitions (recommended).** Each run writes one new, never
   edited file per source holding only the rows that are new or changed. The monthly partitions are
   *built* from the vintages, are gitignored, and take seconds to rebuild. Revisions are explicit
   rows (`prev_value`). Any past index can be rebuilt "as of" a date.

### C. Wikipedia route at scale

1. **Keep the per-article REST route** (v1). It is one request per article per run, whatever the
   window. At 10k people × 10 editions = 100k articles and < 10 req/s [S17], that is ≥ 2.8 h per
   run. This only fits the 60-minute limit when spread over several resumable runs, and those
   long runs already happen.
2. **Daily bulk dump** `pageview_complete/<YYYY>/<YYYY-MM>/pageviews-<YYYYMMDD>-user.bz2`. One
   file covers every article in every edition, ~460–790 MB per day, posted ~2–3 h after the day
   ends [S5]. Fields are wiki code, title, page id, daily total and hourly counts [S4]. The job
   streams it, keeps only rows whose (wiki, title) is in our sitelink set, then deletes it, so disk
   use stays constant. The cost does not grow with the number of people. **This is a route change:
   see Question 3.**

## Recommendation

1. **Format: CSV.gz, stdlib only**, written deterministically (sorted rows, `gzip` `mtime=0`), so
   the same input always gives the same bytes. Parquet's gains don't justify a new binary
   dependency at laptop scale. SQLite stays available as an **optional, gitignored query cache**
   built from the CSVs (useful for W6 queries), never as the stored truth.
2. **Committed truth = append-only vintages** (option B3), partitioned by source and retrieval
   month. Monthly observation partitions are derived, gitignored, and checked by a test that
   rebuilds them.
3. **Raw caches out of git** in a gitignored cache directory. Each vintage records the URL,
   retrieval time and `sha256` of every raw response, so any raw file can be re-fetched and
   checked. (Untracking the existing `data/raw/` is an owner decision: Question 2.)
4. **Lags:** Wikipedia 2 days, GDELT 1 day (fetch after 12:00 UTC), HN 1 day, Bluesky 1 day.
   **Look-back:** 7 days daily for every source, plus a weekly full-history re-check for
   Wikipedia, which costs no extra requests.
5. **Never let late data rewrite history unnoticed:** every changed value is a `prev_value` row in
   a dated vintage. The run summary lists them. `validate` reports the count and size of revisions
   per source with **no threshold** (in line with W11's "no tunable cutoff"). Which value the index
   uses is Question 1.
6. **v1 stays untouched:** `data/snapshots/*` and `SnapshotSource` are left as they are. v2
   storage lives under `data/v2/`. The first vintage of each source is seeded *from* the v1
   snapshot, so v2 starts from bit-identical values.
7. **Schedule at 12:30 UTC daily** (after GDELT's ~11:00 UTC posting [S10] and Wikimedia's ~03:00
   posting [S5]). The instructions are below and nothing is installed.

## Design

### Layout

```
data/
  snapshots/                         # v1, frozen; untouched (v1 contract reads these)
  v2/                                # committed
    vintages/<source>/<YYYY-MM>/<YYYY-MM-DD>[.<n>].csv.gz
        # one per run that changed something; month = retrieval month
        # columns: person_id,date,value,prev_value,status
        #   status ∈ {new, revised, missing}; prev_value empty for new rows
    manifest/<source>.json           # per vintage: sha256, rows, n_new, n_revised,
                                     # days covered, raw-response index (url, retrieved, sha256)
    runs/<YYYY-MM>/<YYYY-MM-DD>T<HHMM>Z.json   # run log: plan, statuses, timings, kill/resume
  v2-derived/                        # gitignored, rebuilt from vintages
    obs/<source>/<YYYY-MM>.csv.gz    # person_id,date,value  (current values, per policy)
    query.sqlite                     # optional W6 cache
~/Library/Caches/popindex/raw/<source>/...   # gitignored; override with POPINDEX_CACHE
```

`<n>` exists only if a second run on the same UTC day finds *changed* values. A same-day re-run
that only adds rows the first run lacked, or finds nothing, keeps a single file (see idempotency).

### Size estimates

Basis: ~4 B/row compressed and ~25 B/row uncompressed **(local)**. Target scale: 10,000 people ×
10 sources.

| Item | Size |
|---|---|
| One source-month partition (10k × 30 rows) | ~1.2 MB gz (far under the 50 MB file cap) |
| A year of derived partitions, all sources (36.5M rows) | ~150 MB gz; ~0.9 GB uncompressed |
| One daily vintage, one source (10k new rows + 7-day look-back revisions, usually few) | ~40–80 KB gz |
| Git growth per year from vintages | ~10 × 60 KB × 365 ≈ **0.2 GB/year** |
| Seed vintages (v1 history, 4 sources) | ~2.2 MB (same as v1 snapshots) |
| Raw cache, gzip-compressed, kept for the look-back window only | bounded: ~7 days × requests. Wikipedia dump route: 0 (streamed). Today's uncompressed per-article JSON route: 244 MB for 210 people would be ~12 GB at 10k people **(extrapolated)**, so raw files must be gzipped and pruned. |

All of this stays well under the 30 GB laptop budget.

### Update algorithm (`python -m popindex update [--date D] [--deadline MIN]`)

`--date D` sets "today" (UTC). It defaults to the clock, and tests always pass it explicitly.

1. **Plan.** For each source `s`: `last_s` = the latest day with a value for everyone (from the
   manifest). The targets are every day in `(last_s, D − L_s]` **plus** the look-back
   `[D − L_s − 6, D − L_s]`, plus every day currently `missing` within 30 days. On Sundays, also
   Wikipedia's full history. Write the plan into the run log.
2. **Fetch work units.** A unit is (source, key, range), for example (wikipedia, article,
   window), (gdelt, day), (hn, person, day), or (bluesky, person, day split). Each response is
   written to the raw cache **atomically** (write `*.tmp`, then `os.replace` [S25]) with its URL,
   status, `retrieved` time and `sha256`. A unit whose cache file exists **and was retrieved on
   run date D** is skipped. This is what makes a killed run resume. Units fetched on earlier dates
   are re-fetched only if they fall inside the look-back.
3. **Deadline.** Stop starting new units at `deadline − 5 min` (default deadline 55 min), then go
   to step 4 with whatever is complete. A source whose units are not all done is **not committed**
   this run, which avoids a half-written day. The run log records `"partial": true`, and the next
   run resumes from the cache. If the process is killed (SIGKILL at 60 min), nothing is
   half-written: only `.tmp` files are lost, and they are deleted on the next start.
4. **Diff and commit per source.** Parse the cached responses into `(person, date, value)` exactly
   as v1 does. Compare them with the current derived state:
   new key → `new`; different value → `revised` (with `prev_value`); source says no data
   (404/blank) → `missing` (only if no value exists yet, and **never** written as 0). If there are
   no rows, write no vintage (no-op). Otherwise write the vintage deterministically (sorted, `mtime=0`),
   **atomically**, then update the manifest. This is the only step that touches committed files.
5. **Rebuild derived partitions** for the touched months, applying the revision policy (Question 1).
6. **Recompute.** Score only days `[min changed date, D − L_max]`, extended by 29 days to cover the
   trailing window. Older scores cannot change (see "What exists today").
7. **Report.** The run log and stdout show the days added per source, `revised` count and largest
   relative change, still-missing days, and whether the run was partial.

**Idempotency.** For a fixed raw cache, steps 4–6 are pure functions, so re-running with the same
`--date` gives byte-identical files. If a vintage for D already exists, the re-run recomputes the
diff against the state *before* that vintage. If the result is identical, it does nothing. If it is
a superset (the earlier run was partial), it replaces the vintage, which is allowed only until the
next UTC day. Any value that *differs* from the existing same-day vintage goes into `D.2`. Once a
vintage's day has passed it is immutable, and a test checks that a manifest `sha256` never changes.

**Gaps.** Three different states are kept apart: **0** (the source reports zero), **missing**
(the source has no data for that day, e.g. a GDELT 404), and **not yet due** (inside the lag).
Missing days get no rows, which matches v1 GDELT. They are retried for 30 days and stay visible in
`validate`. Whether the index publishes day D before every source has delivered is Question 4.

**Late data cannot rewrite history unnoticed**, for three reasons:
(a) vintages are append-only, and every change is a `revised` row with `prev_value`;
(b) `rank --as-of V` (W6) can fold the vintages up to V and reproduce any index published in the
past;
(c) `validate` lists revisions per source and day, with no cutoff.
Backdated Bluesky posts show up as `revised` counts for old days. They are visible and bounded by
the 7-day look-back, unless the owner widens it.

### Offline test strategy (recorded fixtures)

* **Transport seam.** Every fetch goes through `get(url) -> (status, headers, body)`. Tests inject a
  `FixtureTransport` that serves files from `tests/fixtures/w5/<source>/` (a few people, ~10 days,
  each file < 100 KB), recorded once from the real APIs with the same User-Agent. A socket guard
  makes any real network call fail the test.
* **Injected clock.** Always pass `--date`. Lags are tested by moving the date one day at a time.
* **Scenarios.** Each has a fixture and a test:
  1. a normal day;
  2. a re-run with nothing new, giving byte-identical output (idempotency);
  3. **kill and resume**: the transport raises after N units at random positions; re-run; the
     final committed bytes equal an uninterrupted run (repeat for several N);
  4. a GDELT 404 day, which stays missing, is not 0, and fills in when a later fixture serves it;
  5. HTTP 429 and backoff;
  6. a Wikipedia revision (the fixture serves a corrected value on day 3), giving a `revised` row
     with `prev_value`, and `--as-of` before it reproduces the old index;
  7. a backdated Bluesky post, which raises an old day's count;
  8. shuffled arrival order of sources, giving identical scores (as in attack 9);
  9. seeding v2 from the v1 snapshots, which reproduces v1 `daily_scores` exactly (guards the v1
     contract);
  10. an immutability check: no committed vintage's sha256 changes across runs.
* The existing `tests/acceptance/` and `tests/redteam/` keep reading `data/snapshots/` unchanged.

### Scheduling (instructions only; nothing is installed)

Run it once by hand first: `cd <repo> && .venv/bin/python -m popindex update`.

**cron** (`crontab -e`). Times are local; 12:30 UTC is 07:30 EST / 08:30 EDT:
```
30 8 * * * cd /path/to/popularity-index && .venv/bin/python -m popindex update >> logs/update.log 2>&1
```
On macOS, cron may need Full Disk Access to read files under `~/Documents` **(unverified)**.

**launchd** (preferred on a Mac). Save as `~/Library/LaunchAgents/org.popindex.update.plist`, then run
`launchctl load ~/Library/LaunchAgents/org.popindex.update.plist`:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>org.popindex.update</string>
  <key>WorkingDirectory</key><string>/path/to/popularity-index</string>
  <key>ProgramArguments</key><array>
    <string>/path/to/popularity-index/.venv/bin/python</string>
    <string>-m</string><string>popindex</string><string>update</string></array>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>8</integer><key>Minute</key><integer>30</integer></dict>
  <key>StandardOutPath</key><string>/path/to/popularity-index/logs/update.log</string>
  <key>StandardErrorPath</key><string>/path/to/popularity-index/logs/update.log</string>
</dict></plist>
```
Use `StartCalendarInterval`, not `StartInterval`. `StartInterval` firings are missed while the Mac
sleeps [S26], while calendar-interval jobs reportedly run at the next wake [S27]. The algorithm's
plan step catches up on any days skipped, so a missed day is harmless. To remove the job:
`launchctl unload …` and delete the plist.

## Question for the owner

Questions 1, 3 and 4 can change scores. Question 2 does not change scores but changes the repo.
Research is done. Each question should become a `human` task. Nothing here is built until the owner
answers.

1. **Revision policy (changes scores when a source revises).** In one sentence: when a source
   later corrects an old number, should the index use the correction or keep the first number it
   saw?
   *Options:*
   (a) **latest value**: more accurate, and matches what a fresh full pull would give (as v1 did);
   past days' scores move, but visibly.
   (b) **first value**: published history never moves, but scores keep known errors (e.g.
   Wikipedia's Dec 2025 bot inflation [S6]), and it rewards a platform that inflates first and
   corrects later.
   (c) **latest, but frozen after K days**: no option-free version exists, because K is a cutoff
   that can be gamed.
   *Recommendation:* (a), with every revision recorded and `--as-of` available, so nothing changes
   silently.
2. **Move `data/raw/` out of git (no score change).** In one sentence: should the 349 MB of raw
   API responses stop being tracked in git and live in a local cache that can be re-downloaded
   instead?
   *Options:* untrack going forward (`git rm --cached`; history keeps the old copies); also rewrite
   history to shrink the repo (destructive for every clone); or keep tracking.
   *Recommendation:* untrack going forward and keep hashes in the manifests; don't rewrite history.
3. **Wikipedia route at scale (may change scores slightly).** In one sentence: when we track
   thousands of people, should Wikipedia counts come from one big daily file instead of one request
   per article?
   *Options:* keep REST (exact v1 route; slow at 10k people); switch to the `pageview_complete`
   dump [S5] (fixed cost; title and redirect handling may differ from REST **(unverified)**).
   *Recommendation:* switch only after a route-consistency check (as in attack 10) shows both
   routes give identical values on a recorded month. Until then keep REST for the 210 v1 people.
4. **Publishing a day before every source has delivered (changes that day's score later).** In
   one sentence: should the index for yesterday come out right away, or wait until all sources
   have delivered it?
   *Options:*
   (a) publish only days at least `max lag` (2 days) old: final on first publication;
   (b) publish early with a "provisional" flag, accepting that the score shifts once the late
   source arrives (attack 9 shows the final result does not depend on arrival order).
   *Recommendation:* (a) for the headline index, plus a separate provisional view if wanted.

## Sources

* [S1] PostHog docs, Wikipedia pageviews source ("delay of about a day"): https://github.com/PostHog/posthog.com/blob/master/contents/docs/data-pipelines/sources/wikipedia-pageviews.md
* [S2] Massviews FAQ ("generally takes a full 24 hours … sometimes longer"; blank vs zero): https://pageviews.wmcloud.org/massviews/faq
* [S3] Airbyte Wikipedia Pageviews connector (published a few hours after the UTC day; never requests later than two days ago): https://docs.airbyte.com/integrations/sources/wikipedia-pageviews
* [S4] Wikimedia `pageview_complete` dumps readme (row format, bzip): https://dumps.wikimedia.org/other/pageview_complete/readme.html
* [S5] Wikimedia `pageview_complete` 2026-10 directory listing (file names, sizes 460–790 MB, posting times; fetched live 2026-11-06): https://dumps.wikimedia.org/other/pageview_complete/2026/2026-10/
* [S6] Wikitech, Data issue 2026-06-10 "Nov 2025 spike in bot traffic" (heuristic deployed 2026-04-04; public pageviews backfilled to 2025-12-01, 2026-04-28..05-15): https://wikitech.wikimedia.org/wiki/Data_Platform/Data_Lake/Data_Issues/2026-06-10_Nov_2025_spike_in_bot_traffic
* [S7] Wikitech, Data issue 2025-06-03 "May 2025 spike in bot traffic" (corrected user pageviews, −2.4% to −15.5% per month): https://wikitech.wikimedia.org/wiki/Data_Platform/Data_Lake/Data_Issues/2025-06-03_May_2025_spike_in_bot_traffic
* [S8] Wikitech, Data issue 2024-09-20 (backfills corrected Aug–Nov 2024 months later; July could not be backfilled): https://wikitech.wikimedia.org/wiki/Data_Platform/Data_Lake/Data_Issues/2024-09-20_Unique_Devices_by_Family_Inflated_Due_to_Miscategorized_Traffic
* [S9] Wikimedia Analytics list, "automated" marker added to pageview data (May 2020): https://lists.wikimedia.org/pipermail/analytics/2020-May/006850.html
* [S10] gdeltPyR README ("1.0 posts the previous day's data at 6AM EST of next day"; missing intervals): https://github.com/linwoodc3/gdeltPyR/blob/master/README.md
* [S11] HN Search API docs (`search_by_date`, `numericFilters=created_at_i`): https://hn.algolia.com/api
* [S12] "The Hacker News Search API" (≈1,000-result pagination ceiling; 10,000 requests/hour/IP): https://dev.to/odeeb/the-hacker-news-search-api-free-no-key-and-surprisingly-powerful-5e8l
* [S13] bluesky-social/indigo, `feedsearchPosts.go` (`until` uses `sortAt`, "which may not match `createdAt`"): https://github.com/bluesky-social/indigo/blob/0ae16078d6a6/api/bsky/feedsearchPosts.go
* [S14] Bluesky docs, Timestamps (`sortAt` logic used by the App View): https://docs.bsky.app/docs/advanced-guides/timestamps
* [S15] bluesky-social/social-app PR #6156, backdated post indicator (≥24 h): https://github.com/bluesky-social/social-app/pull/6156/files
* [S16] atproto lexicon `app.bsky.feed.searchPosts` (`hitsTotal` "may be rounded/truncated"): https://raw.githubusercontent.com/bluesky-social/atproto/main/lexicons/app/bsky/feed/searchPosts.json
* [S17] Wikitech Robot policy (identify User-Agent; the draft update says < 5 concurrent, < 10 req/s): https://wikitech.wikimedia.org/wiki/Robot_policy and https://wikitech.wikimedia.org/wiki/User:GLavagetto_(WMF)/Robot_policy_update_draft
* [S18] Wikimedia Foundation User-Agent Policy: https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy
* [S19] Python docs, `gzip` (stdlib; `mtime` argument for reproducible output): https://docs.python.org/3/library/gzip.html
* [S20] Apache Arrow, Python installation (`pyarrow` is a separate package): https://arrow.apache.org/docs/python/install.html
* [S21] Python docs, `sqlite3` (stdlib): https://docs.python.org/3/library/sqlite3.html
* [S22] Apache Parquet docs (columnar format, encodings): https://parquet.apache.org/docs/
* [S23] Pro Git, Git Internals: Packfiles (delta storage of objects): https://git-scm.com/book/en/v2/Git-Internals-Packfiles
* [S24] SQLite, Appropriate Uses For SQLite: https://www.sqlite.org/whentouse.html
* [S25] Python docs, `os.replace` (atomic rename on POSIX): https://docs.python.org/3/library/os.html#os.replace
* [S26] Apple StackExchange quoting `launchd.plist(5)` ("If the system is asleep … that interval will be missed"): https://apple.stackexchange.com/questions/473841/launchctl-and-sleep-states
* [S27] Apple Developer Forums, StartCalendarInterval runs at next wake (forum report, not official docs): https://forums.developer.apple.com/thread/23361
