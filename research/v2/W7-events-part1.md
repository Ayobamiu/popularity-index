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

## Attempt 5 corrections (2026-11-07, source support + source_quote)

Restored `part1.csv` from `cortex/popularity-index-v2/t/ev-part1-3`, then repaired
rows the reviewer rejected for unsupported dates/claims, replaced every
`movieweb.com` URL, and added a uniform `source_quote` column. Every
`source_url` was re-fetched (curl + live WebFetch spot-checks); publish dates
recorded in `verification`. Row count stays **85**; no drops. Film/TV rows
remain (27). Schema: `source_quote` inserted after `source_url`.

### Flagged rows

- **Q158957 Priyanka Chopra / Heads of State (2025-07-02).** Old Bollywood
  Hungama Amul piece published 2025-07-10 — outside E9's 7-day window.
  Replaced with Deadline review published 2025-06-27 (inside window):
  https://deadline.com/2025/06/heads-of-state-review-john-cena-idris-elba-action-violence-1236444129/
  Quote: "MI6 agent Noel Bissett (Priyanka Chopra Jonas)" and
  "Release Date: July 2, 2025". (An earlier The Hindu interview of 2025-07-03
  said only "currently streaming", without naming July 2; Deadline is stronger.)

- **Q43416 Keanu Reeves / Ballerina (2025-06-06).** Old filmfocusonline review
  never stated a theatrical release date. Replaced with IndieWire review
  published 2025-06-04:
  https://www.indiewire.com/criticism/movies/ballerina-review-ana-de-armas-john-wick-keanu-reeves-1235129385/
  Quote: "Keanu Reeves is very much in this movie" and 'Lionsgate will
  release "Ballerina" in theaters on Friday, June 6.'

- **Q26707663 Lisa / VMAs (2026-09-27).** Removed the unsupported "first
  K-pop soloist" claim. Same WNCY/Reuters source
  https://wncy.com/2026/09/27/madonna-sabrina-carpenter-and-lisa-win-at-mtvs-video-music-awards/
  (published 2026-09-27) only supports: Lisa won best pop video for "Dream".
  Description and `source_quote` now match that text; byline Sep 27 / Sunday
  pins the date.

### movieweb.com replacements (E9; live pages do not fetch)

- **Q14752155 Pedro Pascal / Materialists (2025-06-13)** → BBC Culture,
  published 2025-06-09:
  https://www.bbc.com/culture/article/20250606-materialists-review
  Quote names Pedro Pascal and "Materialists is released in US cinemas on 13
  June". Softened description (dropped "Harry Castillo"; BBC does not name
  the character).

- **Q129817 Russell Crowe / Nuremberg (2025-11-07)** → Los Angeles Times,
  published 2025-11-06:
  https://www.latimes.com/entertainment-arts/movies/story/2025-11-06/nuremberg-review-russel-crowe-rami-malek-michael-shannon-james-vanderbilt
  Quote: "Russell Crowe as Göring" and "wide release Friday, Nov. 7".

- **Q129591 Hugh Jackman / Song Sung Blue (2025-12-25)** → IndieWire,
  published 2025-12-24:
  https://www.indiewire.com/criticism/movies/song-sung-blue-review-1235157619/
  Quote: "Mike Sardina (Hugh Jackman)" and Focus Features opens/releases in
  theaters on December 25.

### Other rows repaired while re-checking every source_url

- **Q6096 Snoop Dogg / Iz It a Crime (2025-05-15):** hotnewhiphop returned
  garbage markup → USA TODAY published 2025-05-15
  https://www.usatoday.com/story/entertainment/music/2025/05/15/snoop-dogg-album-iz-it-a-crime-trump/83646194007/
  ("released his surprise album, \"Iz It a Crime,\" on May 15").
- **Q615 Messi / Cape Verde (2026-07-03):** EuropeSays returned HTTP 500 →
  beIN SPORTS published 2026-07-04 (Friday = 2026-07-03)
  https://www.beinsports.com/en-us/soccer/fifa-world-cup-2026/articles/argentina-3-2-cape-verde-aet-more-messi-history-as-scalonis-men-survive-in-world-cup-classic-2026-07-04
  (30 World Cup appearances + goals to 20).
- **Q495980 Bong Joon-ho / Mickey 17 (2025-03-07):** kept KQED review
  published 2025-03-06; quote now states "opening Friday, March 7" /
  "March 7, 2025".
- **Q214289 Michelle Yeoh / Section 31 (2025-01-24):** Collider published
  Jan 23, 2025; quote names Michelle Yeoh and "premiere on Paramount+ on
  Friday, January 24, 2025".
- **Q2599 Paul McCartney / Now and Then Grammy (2025-02-02):** Guinness
  quote now includes "2 February 2025" + Paul McCartney.
- **Q38111 Leonardo DiCaprio / One Battle After Another (2025-09-26):**
  The Only Critic Sep 24, 2025; quote names DiCaprio and "opens in theaters
  Friday, September 26th".
- **Q3840847 Lupita Nyong'o / Odyssey (2026-07-17):** Metro Jul 15, 2026;
  quote names Lupita Nyong'o and "releases in cinemas on July 17, 2026".
- Plus quote/date cleanups on Verstappen birth, Verstappen Abu Dhabi,
  Ronaldo Nations League, Beckham knighthood, Messi World Cup final,
  Rosalía Brits, Tom Hanks / The Americas, Luka Dončić trade (Yardbarker
  Feb 2, 2025).

### Schema note for merger

- New column `source_quote` must be added uniformly to the merged events file
  (including the frozen 41 v1 rows) per E3/E14 column-extension rule; v1 rows
  need quotes pulled from their existing `source_url`s at merge time.
- `rule` column still needs the same uniform treatment (`v1:kept` suggested).

## Attempt 6 corrections (2026-11-07, fix-4 attempt 2: quote/claim alignment + outlets)

Reviewer findings on the attempt-5 file: (1) some quotes did not support every
claim in their description; (2) several quotes were not clean verbatim excerpts
(`...` splices, mid-word starts/ends, backticks, page chrome); (3) ten rows cited
outlets that are not clearly established. All three are fixed for **every** row,
not only the named ones.

### Method (applies to all 85 rows)
- Every `source_url` was re-fetched on 2026-11-07. HTML was turned into text:
  inline tags (`a`, `em`, `strong`, `span` …) were removed without adding a
  space, and block tags became a single space.
- Every `source_quote` is now **one contiguous verbatim span** of that page text,
  normally whole sentences. A script checks this: `quote in page_text`. It passes
  85/85, and all 85 URLs return HTTP 200. The quotes have no `...`, `…`, splices or
  backticks.
- Every `description` was trimmed or rewritten so that each claim in it is
  stated by the quote. A few film/sport rows have the person's name and the date
  far apart on the page (more than about 1,500 characters). For these, the
  description keeps only what the quote states, plus the person's involvement.
  That involvement is backed by a **second verbatim excerpt from the same page**,
  recorded in `verification` as `second verbatim excerpt on the same page: "..."`
  and also string-checked. These rows are Yeoh, Keanu Reeves, Theron, Jackman,
  Messi final, Messi Cape Verde, Messi Algeria, Daniel Craig, Pacquiao, Salah,
  del Toro and The Weeknd.
- `verification` now opens with `source published YYYY-MM-DD (outlet)`. The
  earlier portal note is kept.
- Rows whose quote gives a weekday instead of a date ("on Tuesday", "today")
  rely on the publish date in `verification`. This follows the task rule for
  'today'/'this week' stories. Every such publish date falls within 0–2 days
  of the row date.

### Unsupported claims removed (reviewer's named rows)
| Row | Change |
|---|---|
| Q34424 Shakira 2025-02-16 | "hospitalised in Lima with an abdominal issue" became "postpones her February 16 concert at the National Stadium in Lima because of a medical emergency that put her in a hospital emergency room". The quote is three contiguous sentences from [Collider](https://collider.com/shakira-cancels-peru-concert/) (pub 2025-02-17). |
| Q36153 Beyoncé 2025-08-12 | The quote now starts at "Beyoncé has won her first Primetime Emmy Award…" and runs to "…Outstanding Costumes for a Variety, Nonfiction or Reality Program." in [Black Enterprise](https://www.blackenterprise.com/beyonce-wins-first-emmy-for-beyonce-bowl-costume-design-edging-closer-to-egot-status/) (pub 2025-08-14). It states "first", the category and "announced Aug. 12". |
| Q44333953 Bad Bunny 2026-02-01 | The quote is the AP caption ("…68th annual Grammy Awards on Sunday, Feb. 1, 2026…") through "It is the first time a Spanish-language album has taken home the top prize." ([SHOOT/AP](https://www.shootonline.com/shoot_column/bad-bunny-wins-album-of-the-year-at-the-2026-grammy-awards-a-first-for-a-spanish-language-album/), pub 2026-02-02). |
| Q11571 Ronaldo 2026-06-23 | "5-0" removed. The quote ("On Tuesday, as he took the field against Uzbekistan … the first player (man or woman) to score in six World Cups.") is from [NPR Illinois/NPR](https://www.nprillinois.org/2026-06-23/portugals-ronaldo-shakes-off-world-cup-doubters-scores-2-after-sluggish-start), pub 2026-06-23. |
| Q142794 Neymar 2025-01-31 | The quote is now the body text: "Santos have confirmed they have re-signed Neymar … terminated his contract with Al-Hilal earlier this week by mutual consent … six-month deal." ([SoccerNews](http://soccernews.com/santos-confirm-stunning-neymar-return/381344/), pub 2025-01-31). |
| Q21621995 Mbappé 2026-07-18 | voc.systems was replaced by [DW](https://www.dw.com/en/frances-mbappe-sets-world-cup-scoring-record-with-22-goals/a-78022308) (pub 2026-07-18): "…became the top scorer in World Cup history on Saturday after netting a 22nd goal in the third-place play-off against England. However, his team suffered a 6-4 defeat…". "Scores twice" was dropped because DW's quoted span does not say it. |
| Q39476 Emma Watson | The backtick run is gone. The quote is the single sentence "Emma Watson was banned from driving for six months on Wednesday after being caught speeding." "Fined"/"High Wycombe" were dropped from the description. |
| Q26707663 Lisa 'Alter Ego' | popjournalofficial was replaced by the [NME review](https://www.nme.com/reviews/album/lisa-blackpink-alter-ego-review-3842131) (pub 2025-02-28; "Record label: LLOUD / RCA Records Release date: February 28, 2025"). |

### Non-established outlets replaced (date and person re-checked)
| Row | Old | New source (publish date) |
|---|---|---|
| Lisa 2025-02-28 | popjournalofficial.com | NME (2025-02-28) |
| Karol G 2025-05-08 | truffleculture.com | [Billboard](https://www.billboard.com/culture/tv-film/karol-g-tomorrow-was-beautiful-documentary-special-fans-1235964836/) (2025-05-07): "premiering on Netflix Thursday (May 8)" |
| Snoop Dogg 2025-05-15 | usatoday.com (HTTP 402 to scripted fetch) | [Rolling Stone](https://www.rollingstone.com/music/music-news/snoop-dogg-iz-it-a-crime-album-1235339622/) (2025-05-15). "via Death Row and Gamma" was dropped from the description because it is not in the quoted span. |
| Springsteen 2025-06-27 | bestclassicbands.com (fetch failed) | [Los Angeles Times](https://www.latimes.com/entertainment-arts/music/story/2025-06-27/bruce-springsteen-tracks-ii-lost-albums-california-trump) (2025-06-27). "Seven records" became "83 mostly unheard songs". |
| Taylor Swift 2025-10-03 | preprod.thewrap.com | the live [thewrap.com](https://www.thewrap.com/taylor-swift-the-life-of-a-showgirl-album-reactions-reviews-roundup/) article (2025-10-03). It says "released … Thursday night", which is the midnight-ET release on 3 Oct. "Via Republic" was dropped. |
| Shakira 2025-11-26 | scottmendelson.substack.com | [Deadline](https://deadline.com/2025/11/zootopia-2-review-disney-1236627513/) (2025-11-25): "Release date: November 26, 2025 … Voice cast: … Shakira". The "Gazelle" role was dropped from the description. |
| Daniel Craig 2025-09-06 | technosports.co.in | [Variety](https://variety.com/2025/film/news/wake-up-dead-man-rian-johnson-daniel-craig-knives-out-tiff-1236510479/) (Sep 6 2025, 6:32pm PT): "…the Saturday night showing. In the latest installment, Craig returns as detective Benoit Blanc…" |
| DiCaprio 2025-09-26 | theonlycritic.com | [Variety](https://variety.com/2025/film/news/leonardo-dicaprio-ex-agent-name-too-ethnic-lenny-williams-1236528713/) (2025-09-25): "…'One Battle After Another,' which hits theaters Sept. 26." |
| Cotillard 2026-05-15 | lepetitseptieme.ca | [Deadline](https://deadline.com/2026/05/karma-review-marion-cotillard-religious-cult-cannes-festival-1236906021/) (2026-05-15): "Karma, premiering out of competition tonight at the Cannes Film Festival" |
| Mbappé 2026-07-18 | voc.systems | DW (2026-07-18), as above |
| Messi 2026-10-23 | chronicle.ng | [Al Jazeera](https://www.aljazeera.com/sports/2026/10/24/lionel-messi-receives-top-spanish-award-in-recognition-of-social-work) (2026-10-24): "received Spain's most prestigious sports award on Friday … Princess of Asturias Award for Sports". "Oviedo" was dropped. |
| The Weeknd 2025-01-31 | universalmusic.ca (label press release, not an outlet) | [NME](https://www.nme.com/reviews/album/the-weeknd-hurry-up-tomorrow-review-3833573) (2025-01-31): "Release date: January 31, 2025 Record label: XO/Republic Records" |

### Other descriptions trimmed to their quote
These rows only had descriptive extras removed, such as ordinal album counts
("sixth", "eighth"), labels, "first Japanese-born", "10-part", "fined",
"Chennai", "Oviedo" and roles: Bono, Bad Bunny 2025, McCartney, Drake, Rahman,
Elton John, Lorde, Bieber, Burna Boy, Ed Sheeran, Rihanna, Rosalía (both),
Depardieu (both), Yeoh, Ejiofor, Tom Hanks, Bong, Blanchett, Pascal (both),
Attenborough, Jackie Chan, Keanu Reeves, Priyanka Chopra, Theron, SRK,
Cumberbatch, del Toro, Kidman, Crowe, Jackman, Zendaya, Lupita, Cotillard
(October), Ichiro, Dončić, LeBron, Woods, McGregor, Ohtani (both), Salah,
Verstappen (both), Kohli, Djokovic (both), Mbappé 2025, Ronaldo 2025, Beckham,
Pacquiao, Messi (final, Algeria, Cape Verde, Switzerland), Jake Paul,
Khaby Lame, Addison Rae, Taylor Swift (Feb 2026, VMAs), Bolt, Parton and
Federer. No row was dropped and no row was redated. The row count is still 85,
film_tv rows are still present (27), and E3–E7 counts are unchanged from attempt 5.

### Residual caveats (open, not hidden)
- Some outlets are niche or trade titles rather than national titles, though
  they are editorial news sites that E10 step 3 allows: Rock Cellar Magazine,
  The Upcoming, The GATE, Memorable TV, music-news.com / film-news.co.uk,
  SoccerNews, Yardbarker, SPORTbible, Royal Central, Tennis Industry, Indulge
  Express, Riviera Radio and Qiushi (Xinhua copy). The reviewer did not flag
  them. A later pass can swap them if the owner wants national outlets only.
- Khaby Lame's quote is 777 characters, because the detention and the voluntary
  departure come from two ICE statements in the same paragraph.

## Attempt 7 corrections (2026-11-07, fix-5: quotes must pin the date)

Reviewer (cursor-judge) rejected attempt 6 on two named rows and required a
full re-check of every quote that lacked a calendar date or a same-day
relative weekday/`today` anchored by `verification` publish date:

1. **Q14752155 Pedro Pascal / Materialists (2025-06-13).** BBC Culture quote
   was only the "starry love triangle" sentence; the page does state
   "Materialists is released in US cinemas on 13 June" ~5k characters later,
   but that was not in `source_quote`. Replaced source with The Hollywood
   Reporter review published 2025-06-09 (inside E9):
   https://www.hollywoodreporter.com/movies/movie-reviews/materialists-review-dakota-johnson-chris-evans-pedro-pascal-1236257284/
   Contiguous quote: "Materialists The Bottom Line … Release date: Friday,
   June 13 Cast: Dakota Johnson, Chris Evans, Pedro Pascal". Description
   trimmed to claims that quote supports (dropped "US cinemas").
2. **Q17305712 Burna Boy / No Sign of Weakness (2025-07-11).** NME page
   states "Release Date: July 11, 2025" but the old quote omitted it (pub
   2025-07-15 cannot pin July 11 alone). Expanded the contiguous NME excerpt
   to run from the closing "No Signs Of Weakness" sentence through
   "Details Release Date: July 11, 2025 Record Label: …".

### Other NO_DATE quotes expanded or re-sourced (same audit)

Every row was re-fetched (85/85 HTTP 200). Quotes that had neither a calendar
date nor a relative weekday/`today`/`tonight` were expanded so the quote
itself pins the event, or the source was swapped:

| Row | Fix |
|---|---|
| Q6096 Snoop Dogg 2025-05-15 | Quote now includes Rolling Stone byline "May 15, 2025" + "album has arrived … 21st solo studio album". |
| Q1225 Springsteen 2025-06-27 | Contiguous LA Times span from "Tracks II" dek through "June 27, 2025" byline and "Tracks II: The Lost Albums … 83 songs". |
| Q34086 Bieber 2025-07-11 | Quote: "Justin Bieber drops surprise album 11 July 2025 … titled Swag." |
| Q28843759 Rosalía LUX 2025-11-07 | Quote starts at Billboard dateline "11/7/2025 Why Rosalía's 'Lux'…" through London Symphony Orchestra body. |
| Q28843759 Rosalía Brits 2026-02-28 | Quote starts at Guardian byline "Sat 28 Feb 2026" through "international artist" win over Taylor Swift / Bad Bunny. |
| Q21621995 Mbappé 2025-05-25 | SI page buried "Published May 25, 2025" after the body, so the date was not near the award text. Swapped to [BBC Sport](https://www.bbc.com/sport/football/articles/cdr562z5xdmo) published 2025-05-26 (within E9): "Published 26 May 2025 … Golden Shoe … 31 league goals … La Liga's top scorer prize." Description aligned to BBC wording. |
| Q10520 Beckham 2025-06-14 | Quote: "14th June 2025 Sir David Beckham has been made a knight in the King's Birthday Honours." |
| Q486359 Pacquiao 2025-07-19 | Quote includes "On July 19 at the MGM Grand Arena…" through "majority draw." |
| Q16235544 KSI 2025-03-21 | Quote includes "Published 17:05 21 Mar 2025" through March 29 bout + "struggling with illness." |
| Q615 Messi Cape Verde 2026-07-03 | Quote includes "on Friday" + "30 World Cup appearances" (beIN pub 2026-07-04 → Friday = 2026-07-03). |
| Q180453 Dolly Parton 2026-08-25 | Quote includes "Published : Aug. 25, 2026" + "has died in Nashville." |
| Q26876 Taylor Swift VMA 2026-09-27 | Expanded WNCY/Reuters quote from "LOS ANGELES, Sept 27" through "was named video of the year." |
| Q26707663 Lisa VMA 2026-09-27 | Swapped WNCY → [Billboard](https://www.billboard.com/music/awards/blackpink-lisa-wins-best-pop-vmas-award-2026-1236348648/) (Sunday Sept. 27): "won the Moon Person for best pop" for "Dream". Description now says "best pop" (not "best pop video") to match the cited source; still no "first K-pop soloist". |
| Q8927 Cotillard 2026-05-15 | Quote includes Deadline "May 15, 2026 11:59am" + "Karma, premiering … tonight at the Cannes Film Festival". |

Named rows that already passed the prior spot-check were left on their sources:
Q158957 (Deadline Heads of State), Q43416 (IndieWire Ballerina), Q129817
(LA Times Nuremberg), Q129591 (IndieWire Song Sung Blue). Film/TV coverage
unchanged (27 `film_tv` rows). No rows dropped or redated; still 85 rows.
All 85 `source_quote` values string-match their re-fetched page text.
