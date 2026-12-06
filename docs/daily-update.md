# Daily update: run, resume, recover, schedule

How to run the popularity index's daily update (`python -m popindex update`),
including the W1 open-universe step (membership, reference pool, shortlist,
miss audit), what to do when it is interrupted, and how the owner can schedule
it. Scoring (`popindex/index.py`) is unchanged. The owner's machine runs it daily through `scripts/daily.sh` (launchd);
the last section shows how to set that up elsewhere.

## What one run does

```
python -m popindex update [--date D] [--offline] [--sources a,b]
```

For each source: seed v2 from the v1 snapshot on first contact, fetch every
due day plus a 7-day look-back (which catches late and corrected numbers) and
recent gap days, append **one new immutable vintage** holding only new,
revised or newly-missing rows, rebuild that source's derived partitions, then
recompute scores into `data/scores/latest.json` and
`data/scores/history.csv.gz`, then run the W1 open-universe step
(rule-D SPARQL/dump snapshot → membership, reference pool, shortlist,
miss audit). A non-empty rule-D snapshot is **required**: without
`POPINDEX_W1_SNAPSHOT`, `data/v2/universe/snapshots/latest.csv(.gz)`, a
cache under `.popindex-cache/universe/`, or a successful live SPARQL
materialization, the update **exits 2** and does not invent a universe
from `people.csv` + wiki-tops. On live SPARQL success the full dump is
always cached for later offline runs. Membership is
`admitted_via=sparql-snapshot` (seed/wiki-tops optional overlays only).
On a quarter boundary the pool refresh loads prior-quarter observations
from the same stored vintages/derived partitions the scorer uses, so
pool rule A is top-N-per-source ∪ stratified sample **from that rule-D
membership** (not a `people.csv` dump). The run needs no human input:
unknown `--sources` names, bad dates, and a missing rule-D snapshot
exit 2; there are no prompts, and stdin is never read.

Flags:

| Flag | Meaning |
|---|---|
| `--date D` | Act as if today is D (UTC, `YYYY-MM-DD`). Default: the clock. |
| `--offline` | Never fetch; diff from cache only, skip sources with no cache. Scores are still recomputed. |
| `--sources a,b` | Update only these registered sources (scores still cover every **scored** source with v2 state). Default (no flag) is every registered source **except** opt-in / key-gated plugins (`opt_in=True`). |
| `--as-of X` | Read-only: print the index as known on day X as JSON. Fetches nothing, writes nothing. |
| `--gaps` | Read-only: print outstanding gaps per source. Fetches nothing, writes nothing. |

Exit codes: 0 on success, 2 on bad flags (`--date`, `--as-of`, unknown
sources, or `--as-of` together with `--gaps`) or when the W1 step lacks a
rule-D snapshot.

## Daily fetch routes and budgets

Every scored source fetches new days live. Four of the five read each source's
own daily output once and count everyone in one pass, so a day's cost does not
grow with the number of people ranked (measured: `reports/scale-test.json`).

| Source | Raw material read per day | Measured cost (2026-11-28) | Budget (fails the run) | Lag |
|---|---|---|---|---|
| wikipedia | Wikimedia *pageview complete* user dump, every article in every language (`dumps.wikimedia.org/other/pageview_complete/`) | 530 MB, 1 request, 42 s scan (flat from 10k to 140k titles); 172-221 s in the scheduled job, which macOS runs as a low-priority background task (measured 2026-12-03..05) | 700 MB, 450 s scan | 1 |
| gdelt | GDELT 1.0 GKG daily file, every article (`data.gdeltproject.org/gkg/`) | 17-19 MB, 1 request, <1 s parse | 60 MB, 60 s | 1 |
| hackernews | Every story and comment of the day, one Algolia listing per UTC hour | 24 requests, ~27 s (match: 0.3 s at 210 people, 0.5 s at 20,210) | 120 requests, 300 s | 1 |
| bluesky | `searchPosts` per person per day (the snapshot recipe) | 222 requests, 50 s at 210 people (grows with people) | 1,000 requests, 1,200 s | 1 |
| ccnews | Common Crawl News WARC files, ~10 GB/day; files scanned in parallel processes (`POPINDEX_CCNEWS_WORKERS`, default min(6, cores-2); the scheduled job sets 2 and runs at low priority: launchd `Nice 15`, `ProcessType Background`, `LowPriorityIO`) | network-bound | newest file at most 4 days old | 1 |
| mastodon | mastodon.social tag history (unchanged) | | | 1 |

`scripts/check_run.py` checks the newest extract of each source against these
budgets and the published day against a 1-day staleness limit (the page promises yesterday's scores each morning);
`scripts/daily.sh` runs it after every update and fails with a macOS
notification when any check fails.

**Parity (how the routes were accepted).** On days both cover, the live route
was compared with the committed snapshot and with each platform's own API:

* Wikipedia: 20/20 random titles equal the per-article REST API on 2026-11-28,
  and 20/20 on 2026-10-15. On 2026-10-31, 207/210 people equal the snapshot
  (the rest: sitelink titles that changed since 2026-11-05). On 2026-10-15
  only 1/210 equal the snapshot, but the REST API *today* equals the dump on
  every sampled title: Wikimedia revised that day after the snapshot was pulled
  on 2026-11-06. The dump route reports current official numbers.
* GDELT: 210/210 people equal the snapshot on 2026-10-31 (same files, same parser).
* Hacker News: 418/420 person-days equal the snapshot on 2026-10-12 and
  2026-10-30. Both differences are ambiguous names (Lisa, Drake) where live days
  apply policy P and the committed days stay v1, as decided in
  `decisions/w3-context-sources.md`.
* Bluesky: same recipe as the snapshot. `hitsTotal` drifts down slowly as posts
  are deleted (Taylor Swift 2026-10-30: 526 at pull, 520 a month later), so the
  7-day look-back records small downward revisions.

Raw dumps are re-downloadable from their publishers, so caches keep only each
day's extract with the file's URL, size and sha256 (Wikipedia keeps the last 8
raw dumps so look-back never re-downloads). User-Agent:
`popindex/0.3 (+https://github.com/Ayobamiu/popularity-index/issues)`.

## Where state lives

| Path | What | Committed? |
|---|---|---|
| `data/v2/vintages/<source>/<YYYY-MM>/…csv.gz` | Append-only vintages; never edited after writing | yes |
| `data/v2/manifest/<source>.json` | Per-vintage sha256, row counts, raw-response index | yes |
| `data/v2/raw-cache-manifest.jsonl.gz` | sha256 (+ URL when known) for every historical `data/raw/` file | yes |
| `data/v2/runs/<D>.json` | Run log: plan, per-source status, gaps, largest revision | yes |
| `data/v2/runs/<D>.progress.json` | Resume marker; exists only while a run is incomplete | no (transient) |
| `data/v2-derived/obs/…` | Month partitions rebuilt from vintages | no (gitignored) |
| `data/scores/latest.json`, `history.csv.gz` | Latest index and full daily history | yes |
| `data/v2/universe/members.csv.gz` | Rule-D membership (`sparql-snapshot` + optional seed / wiki-top) | no (~55 MB at full rule D; rebuilt locally from the snapshot) |
| `data/v2/universe/snapshots/latest.csv.gz` | Optional drop-in rule-D dump (~4.85M; keep out of git) | no (local / cache) |
| `data/raw/…` | Historical + refresh raw responses (re-downloadable) | no (gitignored; G-5) |
| `.popindex-cache/<source>/<day>.json` | Raw per-day fetch cache | no (gitignored) |
| `.popindex-cache/universe/rule-d-latest.csv.gz` | Cached SPARQL materialization of rule D | no (gitignored) |

Overrides (used the same way by tests): `POPINDEX_V2_DIR`,
`POPINDEX_DERIVED_DIR`, `POPINDEX_SCORES_DIR`, `POPINDEX_CACHE`,
`POPINDEX_W1_SNAPSHOT` (path to a rule-D CSV/TSV dump).

Per-source publication lag: Wikipedia 2 days, everything else 1 day, so day D
is due on day D + lag. A source may also cap how far the updater looks
(`latest_available`); days past the cap are "not due", never gaps. The
headline in `latest.json` waits until every active scored source that covers
a day has delivered it (or a `missing` marker's 30-day retry has closed);
`history.csv.gz` is not held back (`decisions/w5-update.md` Q4 (a)).

## Key-gated search-intent sources (W2 B2, opt-in)

Owner-approved B2 panels (`decisions/W2-platforms.md`). They are registered
plugins but **not** in the default update set and **not** in the scored set
until W4 settles relative-index anchoring / type weights (`scored=False`).
Credentials are read **only** from environment variables (never committed).
When a key is missing, `update --sources <name>` logs a skip line and exits 0;
the rest of the daily job is unchanged.

| Source | Measures | Env vars | Opt-in |
|---|---|---|---|
| `naver` | Naver DataLab relative search ratio (Korea), daily | `POPINDEX_NAVER_CLIENT_ID`, `POPINDEX_NAVER_CLIENT_SECRET` | `python -m popindex update --sources naver` |
| `yandex` | Yandex Wordstat query `count` (Russia), daily | `POPINDEX_YANDEX_OAUTH_TOKEN` (optional `POPINDEX_YANDEX_CLIENT_ID` for access registration) | `python -m popindex update --sources yandex` |

Google Trends alpha was named in B2 but has **no public request/response
schema** without alpha approval
(https://developers.google.com/search/apis/trends), so no plugin was built;
see `logbook/b-w2-b2-keyed.md`.

Official docs: Naver
https://developers.naver.com/docs/serviceapi/datalab/search/search.md ;
Yandex https://yandex.com/support2/wordstat/en/content/api-structure .

## W1 rule-D bootstrap (fresh checkout)

A non-empty rule-D snapshot is required before the update may claim entry
rule D. On a **live** (non-`--offline`) run with network access, the cron
job **self-heals**: if no dump/cache exists, it materializes the universe via
one streamed QLever SPARQL query and writes
`.popindex-cache/universe/rule-d-latest.csv.gz`, refreshed every 7 days.
Later offline runs reuse that cache with no further human input.

`--offline` (or a live run whose SPARQL call fails with no prior cache)
**exits 2** rather than inventing a false-D universe from `people.csv` +
wiki-tops. To pre-seed without waiting for SPARQL, drop a CSV/TSV dump at
`data/v2/universe/snapshots/latest.csv.gz` or set `POPINDEX_W1_SNAPSHOT` to
its path. One successful live SPARQL run **or** one dump drop is enough;
after that, daily update needs no human input.

## Late data, revisions, gaps

* A changed value is a `revised` row (with `prev_value`) in a new vintage.
  Committed files are never rewritten; a second same-day run with changed
  values writes `D.2`.
* What changed and when it was first seen: `storage.revision_log(source)`
  (one entry per revision, backfill and upstream deletion), plus
  `n_revised`/`largest_revision` in each run log.
* Reproduce a past index: `python -m popindex update --as-of 2026-11-02`.
  Output has the same shape as `latest.json` plus an `as_of` field, and is
  byte-equal to what that day's run published.
* Gaps: `python -m popindex update --gaps [--date D]`, or the `gaps` list in
  any run report. A gap is a day with no value for anyone — an explicit
  `missing` marker or a silent seed-era day (v1 GDELT style). Gaps are never
  scored as 0 and are retried for 30 days.

Which value the index uses after a revision is the latest one, recorded as a
delegated decision in `decisions/w5-update.md` (options in
`research/v2/W5-late-data-options.md`).

## Normal operation

First ever run (seeds v2 from the committed v1 snapshots, then updates):

```
cd /path/to/popularity-index
uv run python -m popindex update
```

Daily run (same command; a re-run for the same day is a byte-identical
no-op apart from `runs/`, which carries wall-clock timestamps):

```
uv run python -m popindex update --date 2026-11-07
```

Check what a run did: read `data/v2/runs/<D>.json`, or re-run with the same
`--date` and confirm every source reports `noop`.

## Resume after an interruption

A run killed at any point (SIGKILL at a time limit, reboot, Ctrl-C) resumes
cleanly:

1. Each fetched day is written to the raw cache **atomically** before the
   updater moves on, and a source's vintage is committed only after **all**
   its units are fetched — a vintage is never half-written.
2. Just run the same command again with the same `--date`. Units already in
   the cache for D are skipped (not re-fetched); the run continues where it
   stopped.
3. On success the progress file `data/v2/runs/<D>.progress.json` is deleted.
   Its presence means "this date still has work to do".
4. A kill *between* the commit steps (vintage file → manifest entry → derived
   partitions) is healed by the next run too. Any vintage missing from its
   manifest is recorded again (`recovered: true`, listed as
   `repaired_manifest` in the run report), and derived partitions whose
   `_stamp.json` doesn't match the vintages on disk are rebuilt before
   scoring (red team R2, `redteam/round2/rt-late-data.md`, E1/E2).
5. A run dated before the newest vintage of any source is refused
   (`UpdateError`, nothing written). It would rewrite `--as-of` history.
   Re-running the same date is fine.

There is deliberately no `--deadline`/partial commit: a source with
incomplete units is skipped for that run and retried on the next one.

## Recover from damage

| Situation | Recovery |
|---|---|
| Suspect a vintage was edited or corrupted | `storage.verify_vintages(source)` (per source) compares every vintage against the manifest sha256 and reports mismatches. Vintages are append-only, so restore the file from git (`git checkout -- data/v2/…`) — nothing else references it by mutable state. |
| Derived partitions deleted or stale | Rebuild from the vintages: `storage.rebuild_derived(source)` per source, or delete `data/v2-derived/` and re-run the update (missing months are folded from vintages when read). |
| Cache deleted or suspect | Safe to delete `.popindex-cache/` entirely: the next run re-fetches. Idempotency does not depend on the cache. |
| Leftover `*.tmp` files after a kill | Harmless; the writers use temp-file + atomic rename, so a `*.tmp` file is always an incomplete write. Delete them or leave them — they are ignored. |
| Scores look wrong | Re-run with the same `--date` (must be a no-op), then compare against `update --as-of <earlier date>` to see whether a late revision moved history, and check the run log's `largest_revision`. Scoring itself reads only committed vintages, so any past result is reproducible. |
| No v2 state at all (fresh clone) | Run the update once (live, not `--offline`): each source is seeded from its committed v1 snapshot, and the W1 step self-heals by fetching the rule-D SPARQL snapshot into cache (see above). `--offline` on a fresh clone with no dump/cache exits 2 on the W1 step. |

## Schedule it (instructions only — nothing here installs anything)

Run once a day at **12:30 UTC**: after GDELT's ~11:00 UTC posting and
Wikimedia's ~03:00 UTC posting (see `research/v2/W5-daily-storage.md`). The
plan step catches up on any skipped days, so a missed day is harmless.

First run it once by hand (above) and confirm `data/scores/latest.json`
updates. Then pick one of:

**cron** (`crontab -e`). Times are local; 12:30 UTC is 07:30 EST / 08:30 EDT:

```
30 8 * * * cd /path/to/popularity-index && uv run python -m popindex update >> logs/update.log 2>&1
```

**launchd** (preferred on a Mac). Save as
`~/Library/LaunchAgents/org.popindex.update.plist`, replacing both
`/path/to/popularity-index` paths, then:

```
launchctl load ~/Library/LaunchAgents/org.popindex.update.plist
```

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

Prefer `StartCalendarInterval` over `StartInterval`: interval firings are
missed while the Mac sleeps, while calendar jobs run at the next wake. To
remove the job: `launchctl unload
~/Library/LaunchAgents/org.popindex.update.plist` and delete the plist.

Notes: create `logs/` first (the scheduler will not make it for you); rotate
or truncate `logs/update.log` occasionally; keep the machine's Python
environment (`uv run` handles it) and repo path stable, since the plist and
crontab point at absolute paths.

## Evidence

Each run commits, for every live day it fetched that produced values, the evidence the
counts came from: `data/v2/evidence/<source>/<YYYY-MM>/<day>.json` (built by the source's
`evidence(day)` from caches the fetch already keeps; no extra requests). The vintage's
manifest entry links each file by sha256 in `raw`. Files are append-only: identical
evidence writes nothing, different evidence for the same day (late data in the look-back)
is added as `<day>.2.json`, and so on.

| Source | Evidence | Size per day (210 people) |
|---|---|---|
| wikipedia | dump URL, bytes, sha256, title-set digest | <1 KB |
| gdelt | GKG file URL, bytes, sha256, matcher stamp | <1 KB |
| ccnews | WARC URLs (+ bytes, sha256 when scanned since 2026-12-01), HTML pages per file | ~4 KB |
| hackernews | item ids counted, per person | ~1 KB |
| mastodon | per-hashtag `accounts`/`uses` the server reported (non-zero only) | ~3 KB |
| bluesky | none: the search count has nothing behind it to commit (METHOD.md "Sources") | - |

Total about 10 KB a day. The CC-News per-article list is not committed (about 0.4 MB a day,
growing with people): it is reproducible by rescanning the listed public WARC files.
`scripts/check_run.py` fails when a linked file is missing or its sha256 differs, or when a
source's newest evidence is older than its lag + 2 days.

## Ranking archive

`python -m popindex.archive` (run by `scripts/daily.sh` after the update)
records every published day under `site/archive/YYYY/MM/DD.csv` (rank,
person_id, person, score) with `DD.json` (status, `recorded_at`, code commit,
sha256 of the CSV and of every stored vintage). Files are never rewritten: a
day whose ranking later changes (look-back revisions or a method change) gets
`DD.revN.csv` / `DD.revN.json` with the reason and the version it revises.
Status is `published` for days recorded by the daily run and `retrospective`
for the one-time backfill of 2025-01-01..2026-11-28 (computed 2026-12-01).
Every run first checks each archived CSV against its recorded sha256 and fails
if one changed (`python -m popindex.archive --verify` runs only the check).
After pushing, `daily.sh` asks the Wayback Machine to save the page, the
archive index and each archive CSV the commit added (at most 20). Errors and
method changes are listed in [CHANGELOG.md](../CHANGELOG.md).
