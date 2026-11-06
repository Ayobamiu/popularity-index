# 2026-11-05 — research-events: documented known attention events

Output: `data/reference/events.csv` (41 events, 41 distinct people, 21 countries, 8 fields).
Scripts: `research/scripts/build_events.py` (selection), `research/scripts/finalize_events.py`
(source verification + labels). No score data and nothing in `data/snapshots/` was opened.

## Selection rule (fixed before running, applied mechanically)

1. **Source of candidate events:** English Wikipedia's daily news log,
   `Portal:Current events/<YYYY>_<Month>_<D>` (e.g.
   https://en.wikipedia.org/wiki/Portal:Current_events/2025_May_8), for every day in
   2025-01-15 … 2026-10-15 (639 daily pages, raw wikitext fetched 2026-11-05). Every item there is
   dated by the day it was reported and cites at least one news source.
2. **Candidate:** a news-item line (a bullet carrying ≥1 `[http…]` source link) whose own text
   wikilinks the exact `enwiki_title` of a person in `data/reference/people.csv`
   (first letter case-insensitive). This yielded 562 candidate items for 41 people.
3. **One event per person:** the day on which that person is linked in the most items
   (a proxy for how much news coverage Wikipedia editors gave them, *not* our index); ties go to the
   earliest day; within that day the first such item. Every person with ≥1 candidate is included,
   so there is no extra discretionary filtering.
4. **source_url:** the first cited link in that item that I could fetch on 2026-11-05 (HTTP 200)
   and whose embedded published date (`datePublished`/`article:published_time`) lies within 1 day of
   the event date. If none of the item's links could be fetched (Reuters, AP, Sky, Politico, ESPN,
   France24, USA Today, RFI block automated clients), source_url is the Wikipedia Current Events day
   page itself. That page states the date and links the original report. Column `verification`
   records which case applies (30 news-verified, 11 portal fallback).

Why this rule: it is uniform across people and fields, it is fully reproducible, and it uses only
Wikipedia's editorial record of news. The tie-breaks are fixed and blind to any outcome.

## Rule I tried first and dropped

Before this rule I tried a narrower one: bullets in the Events sections of the year articles
https://en.wikipedia.org/wiki/2025 and https://en.wikipedia.org/wiki/2026 that link a universe
person. It found only 12 people, almost all politicians, which fails the ≥20-person requirement.
I widened the source to the daily portal *before* looking at any outcome data. The year-article
rule is kept in no file. I mention it only for transparency.

## Labels added after selection (they do not change which rows exist)

- `type`: my short label (award, court_ruling, announcement, sports_record, …).
- `subject_role`: `primary` if the person is the main actor or subject of the item, `secondary` if
  they are only named in it. 11 rows are secondary: Biden (TikTok item), Charles III (letter
  presented by Starmer), Billie Eilish (co-credited on Charli XCX's Brit-winning song), Gretzky
  (Ovechkin tied his record), Hamilton (Verstappen broke his lap record), Djokovic (lost to
  Vacherot), Shinzo Abe (trial of his alleged killer), Rushdie (verdict in his attacker's trial),
  Erdoğan (arrest of rival İmamoğlu), Meloni (protests), Netanyahu (Israel–Lebanon ceasefire).
  **Validation should test primary rows first.** A secondary mention may produce little or no spike,
  and that is a property of the event, not a failure of the index.
- `items_that_day` / `items_in_window`: how many portal items named the person that day and in the
  whole window. Most chosen days have only 1 item, so for those people the tie-break chose the
  earliest item. The chosen event is then a documented event but not necessarily that person's
  *biggest* moment. For example, Trump's chosen day is 2025-01-20 (inauguration day, 3 items). Of
  his 276 items, the one kept is the Jan 6 pardons item.

## Date checks

- Source dates were compared automatically with the embedded publication metadata. US-evening events
  carry next-day UTC timestamps. Examples: the Trump pardons on 2025-01-20 (NBC, published
  2025-01-21T00:44Z), Trudeau's tariffs on 2025-02-01 (NBC, 2025-02-02T02:46Z) and the Bad Bunny
  Super Bowl announcement on 2025-09-28 (NPR, 2025-09-29T02:41 ET). In these cases `date` follows
  the portal, i.e. the local day the news broke.
- Dalai Lama row (2025-07-02): the BBC article was first published 2025-07-01T18:20Z, ahead of the
  statement, and updated 2025-07-02 when the statement was made. The portal dates it 2025-07-02.
- Events after June 2026 are beyond my own knowledge. For those rows I rely on the fetched source
  page or the portal entry and have not checked them independently. Rows in this situation: Shakira
  2026-03-24 (portal fallback), Neymar 2026-03-31 (portal fallback), Meloni 2026-03-14 (portal
  fallback), Tim Cook 2026-04-20 (portal fallback). Logan Paul, Kanye West, Sam Altman and Netanyahu
  in 2026 are news-verified by fetch.

## Coverage caveats (for later tasks)

- Fields: politics 19, sport 7, music 6, business 3, religion 3, literature 1, internet 1, tech 1,
  **film/TV 0.** The portal rarely wikilinks actors, so the rule found no film/TV person. I did not
  patch this by hand, because that would break the uniform rule. A validation using these events
  says nothing about film/TV.
- The portal has a politics and conflict bias, and 169 of the 210 universe people never appear as a
  linked name in an item.
- No deaths appear: none of the 210 people died in the window except Pope Francis (2025-04-21). The
  rule picked his 2025-01-21 Petrini announcement because tie → earliest, even though his death had
  more coverage overall. His death day (2025-04-21) has only 1 item with a `[[Pope Francis…]]`
  link, the same count as other days. My unverified guess is that other items name him without a link.
- Rebuild: fetch the 639 raw pages into a scratch dir (`.../index.php?title=Portal:Current_events/<day>&action=raw`),
  then `python3 -I research/scripts/build_events.py DIR --write`, fetch the cited URLs into
  `DIR/src/` with `status.txt`/`status2.txt` (see the shell steps in this task's transcript, or
  re-fetch), then `python3 -I research/scripts/finalize_events.py DIR`.
