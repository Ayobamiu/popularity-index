# Changelog

Errors, corrections and method changes, newest first. Every published ranking
is kept, unchanged, in [`site/archive/`](site/archive/) (served at
<https://ayobamiu.github.io/popularity-index/archive/>); a correction is added
next to the original, never written over it.

## 2026-12-06

**Scores are one day fresher.** Common Crawl News was the only source waiting
two days after a day ended; the ranking is published only once every source
has the day, so the whole index ran two days behind. It now waits one day,
like the other sources (a day is still used only once Common Crawl has
published a file that starts after it). From 2026-12-06 each morning's run
publishes the previous day. No scores changed.

**The page shows when it was updated and when the next update is due.** The
page and a new `status.json` give the day scored, when it was updated, when
the next update should be done by, and whether every source reported that
day. The top 20 now show scores to 2 decimals and movement in rank (vs
yesterday, vs 30 days ago) instead of 4-decimal score changes, which were
mostly day-to-day noise. The downloads keep full precision. The long method
paragraph moved to the method page.

## 2026-12-01

**Error: the first public ranking (2026-10-31) used outdated scores.** From
04:53 to 05:22 UTC the page showed the 2026-10-31 ranking from score files
last written at commit `97f75f2`, before the current method (fixed reference
pool, name-matching policy P, equal weight per kind of attention) was built.
Recomputed with the current method, 189 of 210 people have a different rank
that day (largest move: 66 places; largest score change: 0.28). The page was
replaced at 05:22 UTC by the 2026-11-29 ranking under the current method.
The history download served in that window (`history.csv.gz`, commit
[`036510b`](https://github.com/Ayobamiu/popularity-index/commit/036510b0144ef36645885e8e68120063fde794a5))
had the same problem for every day. Cause: the release step checked the
score file's date but not that it matched the current code. The archive keeps
the ranking as shown (`archive/2026/10/31.csv`) and its correction
(`archive/2026/10/31.rev1.csv`).

**Evidence for each day's counts, and what cannot be checked.** From this date each
live day's counts are committed with the evidence they came from
(`data/v2/evidence/`): the public file and its sha256 for Wikipedia, GDELT and Common
Crawl News, the item ids for Hacker News, the reported counts for Mastodon. For
2026-11 this exists only for days whose local cache still reproduced the committed
values exactly (Wikipedia 26–28, GDELT and Hacker News 25–29, Common Crawl News 6–29,
Mastodon 25–30); the other November days have none. The page and METHOD.md now say
plainly that Bluesky's figure is the count Bluesky's search reports and cannot be
independently checked (about 13% of the weight), and that the front page's earlier
"anyone can reproduce the ranking" held for the computation, not for every count.

**Ranking archive started.** One file per published day, with a record of
when it was written, the code version and the sha256 of every data file used.
Days 2025-01-01 to 2026-11-28 were computed all at once on this date and are
marked `retrospective`; they were never published day by day. From 2026-11-29
each day is recorded by the daily run (`published`), and each day's page and
archive file are also saved to the Internet Archive's Wayback Machine as an
independent timestamped copy.

**Daily fetch from each source's own daily output** (see
[METHOD.md](METHOD.md#sources) and
[docs/daily-update.md](docs/daily-update.md#daily-fetch-routes-and-budgets)).
The definitions of the values are unchanged.
