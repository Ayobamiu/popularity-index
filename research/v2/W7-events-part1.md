# W7 events part 1: entertainment + sport (pre-registered selection)

Status: selection committed 2026-11-07. No index scores, ranks, daily series, or
validation metrics were looked at during selection (E-preregistration §0).
Companion data: `data/reference/events_v2/part1.csv` (85 rows).

## Scope

People in `data/reference/people.csv` whose field is `film_tv`, `music`, `sport`,
or `internet` (read as "other entertainment" for this part), dates inside
`data/reference/WINDOW` (2025-01-01..2026-10-31), no (`person_id`, `date`) pair
duplicating `data/reference/events.csv`. Rules: `research/v2/W7-preregistration.md`
(E1–E14), followed exactly; the `rule` column in the CSV names the E8
eligible-type rule applied to each row (e.g. `E8:release`).

## Coverage achieved

- 85 rows: 27 music, 27 film_tv, 27 sport, 4 internet. (v1 had zero film/TV
  events; this part adds 27.)
- 32 distinct countries (people.csv `country` of event persons): AR, AU, BB, BR,
  CA, CH, CL, CO, EG, ES, FR, GB, HK, IE, IN, IT, JM, JP, KE, KR, MX, MY, NG, NL,
  NZ, PH, PT, RS, SI, TH, US, ZA.
- Quarters: 2025-Q1: 21, Q2: 22, Q3: 15, Q4: 7, 2026-Q1: 4, Q2: 3, Q3: 11,
  Oct-2026: 2.
- Per-person max is 5 rows including the existing 41 v1 rows (Lionel Messi
  at the E7 cap; Taylor Swift dropped to 4 after attempt 3); no two rows share
  a (`person_id`, `date`) pair and no person has two rows within 7 days (E11).
- 14 rows carry a portal item (all from the portal crawl); the rest keep
  `portal_url` empty per E9 with the check noted in `verification`.

## Search procedure

1. **Portal crawl (E10 step 1).** Fetched all 669 Portal:Current_events day pages
   for 2025-01-01..2026-10-31 and extracted items naming any in-scope universe
   person (match on `name`, `enwiki_title`, or surname; 539 raw matches, mostly
   surname false positives such as "Jordan" the country or "West" in "West
   Bank"). After manual review, 28 genuine items name an in-scope person; 13 of
   those are already in `events.csv` (v1); the other 15 yielded 14 new rows
   (one, Gretzky 2025-04-06, lost on E11 dedupe). Day pages often carry the
   *event* without the person (e.g. 2026-07-19 carries the World Cup final but
   never names Messi), so those rows keep `portal_url` empty per E9.
   `items_in_window` counts portal items naming the person across the window
   (same convention as v1: e.g. Messi 7); `items_that_day` is 1 for every
   portal row (verified: no day page names the same person twice).
2. **Dedupe (E10 step 2 / E11).** Applied against `events.csv` and within this
   file: no shared (`person_id`, `date`); 7-day same-person collisions resolved
   to a single earliest row (see exclusions: Gretzky, Messi 6/22 + 6/27 + 7/7).
3. **Gap fill (E10 step 3).** Fields in alphabetical order (film_tv, internet,
   music, sport); within a field, persons in ascending person_id order; within a
   person, earliest eligible verified event first; second events only where they
   add quarter/type coverage. Entertainment/trade press accepted as established
   outlets per E10.3.
4. **Verification.** Every `source_url` was fetched on 2026-11-07 and checked to
   state the event date (full date, or month+day with a publication date pinning
   the year) and name the person; each source was published within 7 days of the
   event date (E9). Blocked (403/404/JS-only) or dateless pages were replaced
   until all 85 passed. Verification scripts live in /tmp (`verify_part1.py`,
   `portal_crawl.py`), not the repo.

## Candidates excluded and why

- Hugh Jackman / Deborra-Lee Furness divorce (filing/finalization dates
  conflict across outlets: May 23 vs May 27 filing; June 3 vs June 12 judgment).
  Excluded as insufficiently datable; replaced with Jackman's 'Song Sung Blue'
  theatrical release (2025-12-25).
- Wayne Gretzky secondary row for Ovechkin breaking his goals record
  (2025-04-06, portal item): within 7 days of his existing 2025-04-04 row →
  E11 dedupe (keep earliest).
- Lionel Messi portal items on 2026-06-22 (passes Klose), 2026-06-27 (scores in
  7 straight) and 2026-07-07 (scores in 9 straight): each falls within 7 days
  of a kept Messi row (06-16, 07-03) → E11 dedupe.
- Shakira World Cup final halftime-headliner announcement (2026-05-14, portal
  item): a performance announcement fits no E8 type cleanly (announcement is
  candidacy/company/product/policy/acquisition only) → excluded.
- Dolly Parton husband's death (2025-03-03): no eligible E8 type (death covers
  only the person's own death; relationship covers marriage/divorce/birth).
- Rafael Nadal Roland-Garros tribute (2025-05-25): ceremony fits no E8 type.
- Champions League final 2026-05-30 (PSG–Arsenal), 2026 World Series
  (Brewers–Rays), Super Bowl LX (Seahawks–Patriots, MVP Kenneth Walker III),
  Oscars 2026 acting winners, Ballon d'Or 2026 (Kane): no universe person
  involved → E1.
- Bad Bunny Super Bowl LX halftime performance (2026-02-08): a performance fits
  no E8 type cleanly (not release/award/milestone as documented) → excluded.
- Lisa's acting debut in 'The White Lotus' S3 (2025-02-16): eligible but cut —
  her 2025-02-28 album release already covers her and the 200-row file cap
  (E10.4) is shared with part 2.
- Tom Brady's Super Bowl LIX broadcast debut (2025-02-09): broadcasting fits no
  E8 type → excluded.
- Zendaya / Tom Holland engagement (2025-01-10 row, attempt 2): engagement is
  not in E8's closed `relationship` list (marriage, divorce, birth of a child
  only) → dropped in attempt 3, replaced with Depardieu trial opening.
- Taylor Swift / Travis Kelce engagement announcement (2025-08-26): same E8
  reason → dropped in attempt 3, replaced with Beyoncé Emmy win.
- MrBeast / Thea Booysen engagement announcement (2025-01-01): same E8
  reason → dropped in attempt 3, replaced with KSI fight withdrawal.
- Marion Cotillard / Guillaume Canet separation announcement (2025-06-27):
  source states separation, not divorce; separation is not in E8's closed
  list → dropped in attempt 3, replaced with Pascal Materialists release.
- Rihanna third-child birth (2025-09-13 birth, announced 2025-09-24): the birth
  was kept secret for 11 days, so no source published within E9's 7-day window
  of the birth date (2025-09-06..20) could state it — all reports are dated
  2025-09-24 or later. A birth row therefore cannot satisfy E9 → dropped in
  attempt 3, replaced with Rihanna's Smurfs theatrical release (2025-07-18).

## Notes for the merger (part 2 + freeze)

- The `rule` column is new: E3 requires new columns be added uniformly to all
  rows at merge time (existing 41 rows need `rule` values too; suggested value
  `v1:kept` — do NOT rename v1 types).
- Row budget: 41 (v1) + 85 (part 1) = 126, leaving 74 rows before the E10.4 cap
  of 200. Part 2 (politics, business, tech, religion, literature) needs ≥10 per
  field (E4) plus E6 quarter coverage — feasible but tight; part 2 should not
  exceed ~70 rows.
- Messi is at the E7 per-person cap of 5 (including v1 rows); part 2 must not
  add rows for him. Swift dropped to 4 after attempt 3 (one spare slot).
- Freeze procedure (preregistration §0): record the merged file's SHA-256 in
  the builder's logbook entry before the first validation run on it.

## Attempt 2 corrections (2026-11-07, after reviewer spot-check)

- **Zendaya engagement row moved from 2025-01-06 to 2025-01-10.** The old source
  (ELLE Canada) rested on TMZ and anonymous "sources close to the couple", which
  E12 forbids. The first confirmation by a named party is Dominic Holland's
  (Tom Holland's father) Patreon post on Friday, Jan. 10, 2025, reported the same
  day by People: https://people.com/tom-holland-s-dad-confirms-son-engagement-to-zendaya-8772616
  (the article states "In a Patreon post shared on Friday, Jan. 10"; Sky News
  ran it the same day: https://news.sky.com/story/tom-holland-and-zendayas-engagement-confirmed-by-spider-man-actors-dad-13286875).
  The 2025-01-05 Golden Globes ring sighting and the 2025-01-06 reports that cite
  anonymous sources are excluded under E12. Type interpretation: a publicly
  confirmed engagement counts as `relationship` (marriage) under E8. The same
  reading applies to the Taylor Swift row of 2025-08-26 (joint announcement by
  both named parties).
- **Odyssey rows (2026-07-17) re-sourced.** The old URL was a tag index page that
  did not state the date. New sources:
  - Zendaya: Mercury News review, dated 2026-07-15 (date in the URL path), which
    names "Zendaya as Athena" and says "Opens in theaters July 17":
    https://www.mercurynews.com/2026/07/15/review-christopher-nolan-is-up-to-the-challenge-in-odyssey/
  - Lupita Nyong'o: Metro (UK) review, dated 2026-07-15, which names "Lupita
    Nyong'o as Helen of Troy and Clytemnestra" and says "The Odyssey releases in
    cinemas on July 17, 2026":
    https://metro.co.uk/2026/07/15/odyssey-review-christopher-nolans-epic-will-change-cinema-forever-29142345/
  Both were published 2 days before the event, inside the E9 7-day window. The
  Globe and Mail review (https://www.theglobeandmail.com/culture/film-and-tv/film/article-the-odyssey-review-christopher-nolan/,
  "Opens in theatres July 17") backs this up, but a live fetch returned a
  different page, so it is not used as a source.
- We swept every other row for rumour wording ("reports", "sources", "rumour")
  and for tag/topic/search index URLs. No other row relies on anonymous sources
  or points at an index page.

## Attempt 3 corrections (2026-11-07, after reviewer spot-check)

The reviewer rejected 5 rows under E8/E9. All 5 were replaced in place
(same field, same quarter, same row count of 85); every replacement source was
fetched and checked to state the event date and name the person, with a
publication date inside the E9 7-day window, and the matching Portal day page
was checked for an item naming the person (none found — all 5 keep
`portal_url` empty per E9).

- **Zendaya engagement (2025-01-10) → Depardieu trial opening (2025-03-24).**
  E8's `relationship` list is closed (marriage, divorce, birth of a child);
  engagement is not eligible, so the attempt-2 "confirmed engagement counts as
  marriage" reading was wrong and the row was dropped. Replacement: Gérard
  Depardieu (Q106508, film_tv, FR) goes on trial in Paris,
  `scandal_or_crime`. Source (SHOOTonline, AP wire, published 2025-03-24):
  https://www.shootonline.com/article/gerard-depardieus-trial-gets-underway-in-paris-for-alleged-sexual-assaults-on-film-set/
  states "went on trial Monday" with photo captioned "Monday, March 24, 2025
  in Paris". 50 days from his 2025-05-13 verdict row (E11 clean).
- **Taylor Swift engagement (2025-08-26) → Beyoncé Emmy win (2025-08-12).**
  Same E8 reason. Replacement: Beyoncé (Q36153, music, US) wins her first
  Primetime Emmy (Outstanding Costumes for "Beyoncé Bowl"), `award`. Source
  (Black Enterprise, published 2025-08-14):
  https://www.blackenterprise.com/beyonce-wins-first-emmy-for-beyonce-bowl-costume-design-edging-closer-to-egot-status/
  states the win was "announced Aug. 12 by the Television Academy".
- **MrBeast engagement (2025-01-01) → KSI fight withdrawal (2025-03-21).**
  Same E8 reason. Replacement: KSI (Q16235544, internet, GB) withdraws from
  the March 29 Misfits Boxing bout vs Dillon Danis through illness,
  `retirement_or_departure` (withdrawal). Source (SportBible, published
  2025-03-21):
  https://www.sportbible.com/boxing/boxing-news/ksi-dillon-danis-misfits-cancelled-002859-20250321
  states "KSI vs Dillon Danis is off" with KSI "in bed taking antibiotics".
- **Cotillard separation (2025-06-27) → Pascal Materialists release
  (2025-06-13).** The source states separation, not divorce; separation is not
  in E8's closed list. Replacement: Pedro Pascal (Q14752155, film_tv, CL)
  co-stars in "Materialists" released by A24, `release`. Source (MovieWeb,
  published 2025-06-09):
  https://movieweb.com/materialists-pedro-pascal-celine-song-rotten-tomatoes-score/
  names "Pedro Pascal" and states "Releasing on Friday, June 13".
- **Rihanna birth (2025-09-24) → Rihanna Smurfs release (2025-07-18).** The
  cited source states the birth was September 13 and the announcement
  September 24. Re-dating to the birth (2025-09-13) is impossible under E9:
  the birth was secret for 11 days and every report is dated 2025-09-24 or
  later, so no source published within 7 days of September 13 states the
  birth. The birth row was therefore dropped. Replacement: Rihanna (Q36844,
  music, BB) voices Smurfette in "Smurfs", `release`. Source (The GATE,
  published 2025-07-17):
  https://www.thegate.ca/film/069878/smurfs-review-it-smurfing-smurfs-derogatory/
  names "Smurfette (Rihanna)" and states "opens in theatres everywhere on
  Friday, July 18, 2025".
- Coverage is unchanged by the swaps: 85 rows (27 music, 27 film_tv, 27 sport,
  4 internet), 32 countries, same quarter counts (each replacement is in the
  same quarter as the dropped row). Film/TV coverage is intact (27 film_tv
  rows, all `release`/`award`/`scandal_or_crime`).
