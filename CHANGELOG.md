# Changelog

Errors, corrections and method changes, newest first. Every published ranking
is kept, unchanged, in [`site/archive/`](site/archive/) (served at
<https://ayobamiu.github.io/popularity-index/archive/>); a correction is added
next to the original, never written over it.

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
