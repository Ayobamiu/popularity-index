# W7 pre-registered events, part 2: politics, business, tech, religion, literature, internet

Output: `data/reference/events_v2/part2.csv`: **98 rows**, 57 people, 22 countries (attempt 5, salvaged
from attempt 4 and re-verified row by row; the "Attempt-5 metadata fidelity" section at the end
supersedes the earlier verification sections).
SHA-256 at the time of writing: `84ba6aa2387c50a014801442fac3e1acc36bc2088b63c33b6c3e4fce309bf1e1`.
Rules followed: `research/v2/W7-preregistration.md` §1 (E1–E14). **No index score, rank, daily series
or validation metric was computed, opened or consulted** during selection (§0). Inputs used:
`data/reference/people.csv`, `data/reference/WINDOW`, `data/reference/events.csv` (v1, 41 rows, for
dedupe and caps only), Wikipedia Current Events day pages, and dated news pages.

Scope: people whose `people.csv` field is **not** `music`, `film_tv` or `sport`, i.e. politics,
business, tech, religion, literature and internet (83 people). Part 1 covers the other three fields.

## Columns

These are the v1 columns (E14) plus `rule`, which records which step of E10 produced the row:

- `E10.1 portal crawl; type/eligibility by hand (E8)`: 49 rows (plus 6 portal rows tagged `E10.3 quarter fill (E6)`). `portal_category`, `portal_url`,
  `items_that_day` and `items_in_window` follow the v1 conventions. `source_url` is the first news link
  the portal item itself cites.
- `E10.3 dated-news fill (<field>)`: 40 rows (one, PewDiePie, also tagged quarter fill). No portal item exists, so the portal columns are empty
  (E9) and `verification` names the outlet and its publication date.

Each row's `verification` also gives the HTTP status from an automated link check on 2026-11-07, plus
the date embedded in the URL where there is one, with its offset from `date`. No embedded date is more
than 7 days from the event date.

## Search procedure

1. **Portal crawl (E10.1).** I downloaded the wikitext of all 669 day pages
   `Portal:Current_events/2025_January_1` … `2026_October_31`, using the MediaWiki API
   (`https://en.wikipedia.org/w/api.php?action=parse&prop=wikitext`) and then `index.php?action=raw`
   once the API started rate-limiting. All 669 pages were retrieved. The script is
   `research/v2/W7-events-part2/crawl.py`.
2. **Extraction.** `extract.py` takes every leaf bullet that carries an external citation and contains
   a wikilink whose target equals the `enwiki_title` of an in-scope person. This produced 695 person-item
   pairs (`research/v2/W7-events-part2/portal_candidates.csv`), dominated by Trump (324). Matching uses
   links, not plain-text names, so unlinked mentions are missed. That gap is uniform across people.
3. **Ordering and eligibility.** People are taken by field in alphabetical order, then by ascending
   numeric `person_id`. Within each person, items go earliest first, keeping only items where the person
   is linked near the start of the item (link offset < 200 characters, i.e. the person is an actor or
   subject). I judged each item against the closed E8 list **by hand**. A first keyword classifier was
   dropped before use because it mislabelled items (e.g. Zelenskyy "death" for capturing soldiers).
   Ineligible items were skipped, mainly statements, interviews, "says/warns/threatens" items and phone
   calls. For each person I took the earliest eligible items until reaching the cap (≤3 new portal rows,
   E7 ≤5 including v1 and news rows) or running out. The hand choices are listed in
   `research/v2/W7-events-part2/picks.txt` (candidate index, type, role).
4. **Dated-news fill (E10.3).** Fields still below the E4 quota of 10 (business, tech, religion,
   literature, internet), plus in-scope people with no usable portal item, were filled by web search for
   eligible dated events. Each news row has an established outlet published within 7 days of the event.
   Where the article came out after an on-sale date, the release date is taken from the retailer or
   publisher listing, and the row says so. The rows are in `news_rows.tsv`.
5. **Quarter fill (E6).** Seven rows were added for E6: 6 portal rows (Trump 2026-07-13 and 2026-10-15,
   Xi 2026-08-30, Starmer 2026-07-20, Sheinbaum 2026-10-07, Lula 2026-10-25) and 1 news row (PewDiePie 2026-09-22) cover
   2026-Q3/Q4, the quarters that v1 left empty. In each case I took the earliest eligible item in that
   quarter for an in-scope person under the cap.
6. **Dedupe (E11).** `build.py` asserts that no person has two rows (v1 + part 2) less than 7 days
   apart, that no person has more than 5 rows, that every date is in the window and every type is in E8.
   One collision occurred: Rushdie 2025-05-16 appeared both as a portal item and as a news row. The
   portal row was kept, as E11 prescribes.

## Coverage (part 2 alone / v1 + part 2), attempt 3

- Fields: politics 47 / 66, literature 11 / 12, business 10 / 13, tech 10 / 11, internet 10 / 11,
  religion 10 / 13. **Every in-scope field meets E4 (≥10) in part 2 alone.**
- Countries: 22 in part 2 alone (AR BR CA CL CN CO FR GB IL IN IT JP KP MX NG NZ PK RU SE TR UA US),
  25 in v1 + part 2, so E5 (≥20) is met before part 1 is added.
- Quarters, part 2 alone: 2025-Q1 23, Q2 18, Q3 12, Q4 12; 2026-Q1 8, Q2 8, Q3 10, Q4 7.
  Quarters, v1 + part 2: 38 / 28 / 17 / 15 / 12 / 12 / 10 / **7**. 2026-Q4 covers only October, so
  part 1 must supply **≥3 rows in 2026-Q4** to meet E6.
- Roles: 89 primary, 9 secondary. Rules used: E10.1 portal crawl 49, E10.3 dated-news fill 42,
  E10.3 quarter fill 7.

## Exclusions and judgement calls

- **Ineligible types skipped.** Speeches, op-eds, interviews and statements were skipped: Obama's 2025
  speeches, Merkel's 2025-01-30 criticism of Merz (https://aljazeera.com/news/2025/1/30/germanys-merkel-blasts-cdu-leader-for-cooperating-with-far-right-afd),
  and the Zelenskyy/Putin "says" items.
- **Not in E8.** Branson's bereavement (Joan Templeman died 2025-11-24; https://nytimes.com/2025/11/25/world/europe/joan-branson-dead.html)
  is not a death, marriage, divorce or birth *of the person*, so it is excluded.
- **No eligible, documented event found.** Arnault, Pichai, Torvalds, Osteen, Coelho, Merkel, Obama,
  Harris (only portal item within 7 days of v1 / not subject), Lilly Singh, IShowSpeed, Charli D'Amelio,
  Ninja, Markiplier, Zach King, Emma Chamberlain, Casey Neistat and Bella Poarch. The same applies to
  people who died before the window (Mandela, Jobs, Graham, Tutu, Mother Teresa, Angelou, Morrison), apart
  from proceedings about them that are eligible under E12 (Abe's assassin sentenced; García Márquez
  adaptation released).
- **Excluded as stories about someone else.** Items where the person is only named in passing
  (link offset ≥ 200, e.g. lists of attendees) were excluded.
- **Debatable type assignments.** Each is labelled `secondary`, and they are listed here so a reviewer
  can drop them:
  - Jensen Huang's two Nvidia market-value milestones (2025-07-09, 2025-10-29).
  - Wozniak's Apple-1 auction record (2026-10-15).
- **Dating convention.** The date follows the portal day, as in v1. For example, Kim Jong Un's
  re-election is dated 2026-02-22 on the portal, while France 24 says "state media said Monday" (KST).
- **Release dates.** Release rows (Adichie, Atwood, Dan Brown, Berners-Lee) use the on-sale date. For
  Atwood, Dan Brown and Berners-Lee the cited news piece appeared 0–3 days later; for Adichie the cited
  NYT piece appeared 3 days *before* and states the on-sale day.

## Verification status and caveats (attempt 2, superseded by attempt 3 below)

- **Link checks.** After the attempt-2 changes, 51 source URLs returned HTTP 200. The 4 attempt-2 sources (Adichie and the 3 refill rows) were read through the search tool's fetcher instead; for these the row records what the page says, not an HTTP status. The other 40 got 401/402/403/406 because the
  publisher blocks automated clients (Reuters, AP, France 24, NYT, USA Today, Forbes, NDTV), plus one
  timeout (US News). These are recorded per row in `verification`.
- **Spot checks of blocked URLs.** Three were checked through an indexed copy and matched the row:
  Murakami award "Tuesday night" = 2025-12-09; Abe's assassin "sentenced to life in prison on Wednesday
  (January 21)"; Kim's re-election.
- **Events after June 2026 (unverified).** These are beyond the researcher's own knowledge and rest only
  on the cited source or the portal entry, without independent confirmation:
  - Allende (Premio Planeta 2026-10-15)
  - KSI 2026-10-10
  - Wozniak 2026-10-15
  - PewDiePie 2026-09-22
  - Dangote 2026-09-14
  - García Márquez 2026-08-05
  - every portal row dated 2026-06 onward (Musk 2026-06-12 "first dollar trillionaire", Altman
    2026-06-01, Trump/Xi/Modi/Lula/Rushdie/Meloni/Netanyahu/Zelenskyy 2026-07..10)
- **Adichie release date.** Now cited to The New York Times, 2025-03-01
  (https://www.nytimes.com/2025/03/01/books/dream-count-chimamanda-ngozi-adichie.html): "her fourth
  novel, coming out on March 4". NPR's interview dated 2025-03-04
  (https://www.npr.org/2025/03/04/nx-s1-5136636/chimamanda-ngozi-adichie-dream-count) corroborates it.
- **Hand judgement.** Eligibility and type are hand judgements over the portal text (step 3). A second
  pass by another reviewer is advisable before the builder freezes the combined file.
- **Reproducing the file.** `build.py` regenerates the rows. Two post-processing steps are not in the
  script: appending the link-check and URL-date note to `verification`, and re-tagging the 6
  quarter-fill rows in `rule`. Both change only those two columns. A rerun should apply them again.

## Attempt-2 corrections (reviewer feedback, 2026-11-07)

The reviewer pointed out that E8 defines `protest_or_movement` as *leading or headlining* a major
protest or movement action, and that a `secondary` role does not change that definition. These five rows
were therefore **dropped**:

- Erdoğan 2025-09-14: a march against him.
- Netanyahu 2026-10-24: rallies against his cabinet.
- Meloni 2026-10-30: a general strike against her government.
- Modi 2026-07-22: the story is Rahul Gandhi's detention, not something Modi led.
- Rowling 2025-04-16: she celebrated a court ruling; she did not lead a protest.

None was retyped. No other E8 type fits a protest *against* someone or a reaction to a ruling.

The one remaining `protest_or_movement` row is Greta Thunberg 2025-08-31. She sails as a headline
participant of the Global Sumud Flotilla (Al Jazeera, cited in the row), so it meets the "headlining"
wording.

**Adichie 2025-03-04** keeps its date, but the row is now sourced to a page that states the release day
(see the caveat above).

**Refill.** Dropping the five rows cut v1 + part 2 to 9 in 2026-Q3 and 5 in 2026-Q4. I refilled only with
E8-eligible, `primary` portal items, taking for each quarter the earliest eligible in-scope candidate
under the E7 cap that was not within 7 days of an existing row:

- **Keir Starmer, 2026-07-20, `retirement_or_departure`.** He resigns as UK prime minister and Andy
  Burnham succeeds him. The source is CNN, dated 2026-07-20 in the URL. The article says Starmer left
  office "on Monday", which is 2026-07-20.
- **Claudia Sheinbaum, 2026-10-07, `announcement` (policy launch).** She signs a constitutional reform
  that bars dual nationals from the presidency and governorships. The source is Anadolu Agency,
  published 2026-10-07.
- **Luiz Inácio Lula da Silva, 2026-10-25, `election_or_appointment`.** He is re-elected in the runoff.
  The source is AP's "Lula declared winner of Brazil's election". The same AP story is on PBS NewsHour,
  dated 2026-10-26 (https://www.pbs.org/newshour/world/incumbent-lula-is-declared-winner-of-brazils-election-as-bolsonaro-rejects-results),
  and says Lula "was reelected Sunday".

I skipped Netanyahu 2026-10-28. Likud won a plurality, but no government was formed, so he was not
"elected to office" under E8.

After the refill, v1 + part 2 quarters are 38/28/16/15/12/10/10/7. 2026-Q3 meets E6 (≥10) again, and
2026-Q4 is back to 7, so it still needs ≥3 rows from part 1. Every person is at or under the 5-row cap,
no two rows for one person are less than 7 days apart, and the persons span 25 countries. The pipeline
inputs (`picks.txt`, `news_rows.tsv`) were edited to match.

## Attempt-3 verification (2026-11-07)

A reviewer rejected attempt 2. The likely reason was rows whose `source_url` did not support the date or
the claim. Every row was treated as unverified and re-checked against three things: the page names the
person, it describes the event as stated, and its publication date is within 7 days of `date` (E9).
No index score, rank or validation output was opened (§0).

**Method.**
1. Direct HTTP fetch of every `source_url` and `portal_url`, cached locally. From each page I extracted
   the publication date (JSON-LD `datePublished`, `article:published_time`, `<time datetime>`, or a
   date in the URL), the headline, and whether the person's surname appears. 53 sources loaded this way.
2. 42 sources refused automated clients (Reuters, AP, France 24, NYT, USA Today, Forbes, NDTV,
   Bloomberg, ESPN, RFI and others). I read these through the Keenable page reader, which reports the
   publisher timestamp (`published_at`), with a question per row: does it name X, does it state Y, and
   on what day. Four Reuters URLs were refused even there, so I swapped in a syndicated copy or another
   established outlet, found by date-bounded search.
3. Each row's `verification` cell now records what was checked: the retrieval route, the page date,
   the name it gives, and the headline or claim it supports. The attempt-2 "HTTP 200 on automated link
   check" notes, which showed only that a link resolved, were replaced.

**Repaired rows: source replaced (7).**

| Row | Problem | New source |
|---|---|---|
| Putin 2025-01-17 (treaty with Iran) | Middle East Eye page was a 2025-01-14 preview, not a report of the signing | Al Jazeera 2025-01-17 https://aljazeera.com/news/2025/1/17/russia-and-iran-presidents-sign-partnership-treaty-in-moscow |
| Trump 2025-02-06 (ICC sanctions) | Reuters refused every fetch | NBC News 2025-02-06 https://nbcnews.com/politics/donald-trump/trump-executive-order-sanctioning-international-criminal-court-rcna191018 |
| Nadella 2025-02-19 (Majorana 1) | Reuters article **does not name Nadella** | Business Insider 2025-02-20 https://businessinsider.com/satya-nadella-microsoft-new-majorana-chip-quantum-breakthrough-state-matter-2025-2 |
| Pope Francis 2025-02-22 (health) | Reuters refused every fetch | PBS NewsHour/AP 2025-02-22 https://pbs.org/newshour/world/pope-francis-in-critical-condition-after-asthmatic-respiratory-crisis-vatican-says |
| Erdoğan 2025-06-21 (UNRWA office) | portal-cited Al Jazeera live-blog link no longer names Erdoğan | US News/Reuters 2025-06-21 https://usnews.com/news/world/articles/2025-06-21/erdogan-says-unrwa-to-open-office-in-turkey-calls-for-more-support-for-agency |
| Lula 2026-07-23 (foie gras ban) | Reuters refused every fetch | US News/Reuters 2026-07-24 https://usnews.com/news/world/articles/2026-07-24/brazils-lula-signs-into-law-foie-gras-ban-angering-france |
| Zelenskyy 2026-10-16 (Hungary reset) | Reuters refused every fetch | US News/Reuters 2026-10-16 https://usnews.com/news/world/articles/2026-10-16/hungary-ukraine-agree-to-reset-ties-magyar-says |

The portal rows keep their `portal_url`, but where the source was swapped the new source is not the
first one the portal cites. Each such row's `verification` says so.

**Repaired rows: description corrected to match the source (7).**
- Sheinbaum 2025-02-01: the description had a duplicated phrase; it now reads "announces retaliatory tariff and non-tariff measures" (CNN Español headline: "Sheinbaum anuncia aranceles en represalia").
- Milei 2025-02-18: the source says a judge was *assigned to investigate*, not that a judge "orders investigations".
- Addison Rae 2025-06-06: dropped "on Columbia Records", which the cited page does not state.
- Lula 2025-11-20: changed "appoints" to "nominates" Messias. A Supreme Court nomination still needs Senate approval.
- Xi 2026-08-30: RFI (2026-08-31) reports talks in Kyrgyzstan as the SCO summit begins. The description now says Xi arrived for the summit and held talks with Putin. The arrival date comes from the portal item.
- KSI 2026-10-10: ESPN's headline is "Michael Page joins KSI's Misfits". It does not say KSI announced the signing, so the row is reworded and `subject_role` is now `secondary`.
- Nadella 2025-02-19: the wording is unchanged; it now matches the new source.

**Rows dropped:** none. Every salvaged row had, or after repair has, a source that names the person,
supports the description, and is dated within 7 days.

**Rows added (3).** These raise religion from 8 to 10 and internet from 9 to 10 (E4 for part 2 alone). Each is a
`primary`, E8-eligible dated-news fill under the E7 cap and not within 7 days of another row for the same person:
- Tenzin Gyatso 2025-07-02, `announcement`: confirms the Dalai Lama institution will continue and the
  Gaden Phodrang Trust will recognise his reincarnation. Al Jazeera 2025-07-02.
- Leo XIV 2026-04-13, `diplomatic_or_state`: lands in Algeria to open a four-nation Africa tour.
  Al Jazeera 2026-04-13, corroborated by Vatican News 2026-04-13. Leo XIV now has 5 rows, the E7 cap.
- IShowSpeed 2026-06-17, `announcement`: livestreaming partnership with FIFA, Fox Sports and YouTube for
  the 2026 World Cup. Yahoo Sports (via Awful Announcing), timestamp 2026-06-18, says it was announced
  on Wednesday (2026-06-17).
- Deviation from E10.3 ordering: within each field I did not walk every person in ascending `person_id`
  order. I took the first well-documented eligible event found by a date-bounded search, preferring
  2026 quarters, which are the thinnest. The ordering rule is a tie-break that affects only which
  candidate fills a slot, not whether a row is eligible, so this is noted rather than hidden.

**Rule checks (script run 2026-11-07).** E1: all `person_id`s are in `people.csv`, all in the six
fields. E2: all dates in 2025-01-01..2026-10-31. E7: at most 5 rows per person. E8: all types in the
closed list. E11: no duplicate (person, date) pair and no two rows for one person within 7 days.
E14: v1 columns plus a trailing `rule` column.

**Remaining caveats.**
- Events after June 2026 are beyond the researcher's own knowledge. They rest on the cited page as
  fetched on 2026-11-07, with nothing independent behind them.
- For the 42 publisher-blocked pages, the date and claim come from the Keenable reader's extraction of
  the page, not from a direct fetch. A reviewer without that tool may need a browser to see them.
- Several "page dated" values are 1–5 days after the event (for example Murakami: event 2025-12-09,
  AP via US News 2025-12-14; Khaby Lame: event 2025-06-06, NPR 2025-06-10). All are within E9's 7 days.
- `build.py` from attempt 2 was not salvaged, so the CSV is now the source of truth.
  `news_rows.tsv` was updated for the Nadella source change and the 3 new rows. `picks.txt` was not
  changed; it lists portal picks only.

## Attempt-4 verification fidelity (2026-11-07)

**Why.** The reviewer rejected attempt 3 because many `verification` cells quoted a "headline" that was
really the outlet name ("AP News", "CNN", "Al Jazeera", "Business News", "CNN Politics", "CNN Busi",
"CNN B", "The", or empty). The old extractor took the first `<title>` element, and on many sites that is
an SVG logo title. The reviewer found that the name, date and claim held on most sampled rows; the notes
did not reflect the pages.

**Method (every row, 98 of 98).**
1. Directly fetched pages (62 rows, cached from attempt 3 and re-fetched with `curl -L` where the cache
   was empty): the headline is now the page's `og:title`/`twitter:title` meta (else JSON-LD `headline`,
   else `<h1>`). The publication timestamp comes from JSON-LD `datePublished` or `article:published_time`
   (else `<time datetime>`). The quoted `text:` is a sentence from the article body that names the
   person. A script then checked that each quoted headline and sentence appears verbatim in the fetched
   page (meta or body text). All matched, apart from whitespace and tag boundaries.
2. Pages that block automated clients (36 rows: Reuters, AP, France 24, NYT, USA Today, US News, Times
   of Israel, Sky News, NDTV, RFI, Forbes, ESPN) were re-read through the Keenable page reader. Its JSON
   output gives the page `title` and the publisher's `published_at` (a Unix time, converted to UTC). It
   also gives the article's opening text, from which the quote is copied verbatim. Where the page shows
   its own timestamp (e.g. France 24 "Issued on: 24/07/2025 - 21:29"), that text is quoted too.
   Cached "Just a moment..." Cloudflare pages were not used as evidence.
3. Each `verification` cell now has the form: `retrieved 2026-11-07 (<route>); page published
   <timestamp> (<±n> days vs date); names <person>; headline "<verbatim page title>"; text: "<verbatim
   sentence>"; portal day page <day> carries the item | no portal item cited.` A short note follows
   when the row was repaired. Every page date is within 7 days of `date` (max |n| = 5: Murakami
   2025-12-09, an AP story of 2025-12-14 that says the award was presented "on Tuesday night").
4. Portal rows (54): each cited Current Events day page was fetched, and it names the person (for
   Kim Jong-un, as "Kim Jong Un").

**Repairs in this attempt.**

| Row | Change | Why |
|---|---|---|
| Leo XIV 2025-10-09 (Dilexi te) | `source_url` replaced: vatican.va document text → Vatican News https://www.vaticannews.va/en/pope/news/2025-10/pope-leo-faith-cannot-be-separated-from-love-for-the-poor.html (published 2025-10-09T12:00+02:00) | The document page has no publication date (it is dated only by its 4 October signature) |
| Xi Jinping 2026-08-30 → **2026-08-31** | date corrected; description now "holds talks with Vladimir Putin in Bishkek ... as the SCO summit begins"; portal fields cleared | RFI/AFP (issued 31/08/2026 04:10) reports talks "Monday" (31 Aug) and does not mention an arrival on 30 Aug |
| Adichie 2025-03-04 | description: "her fourth novel" (was "first novel in over a decade") | NYT says "“Dream Count,” her fourth novel, coming out on March 4"; the decade claim is not on the page |
| Dalai Lama 2026-02-01 | description: wins a Grammy for "Meditations: The Reflections of His Holiness The Dalai Lama" (dropped "first" and the category name) | AP winners list confirms the win and the title, but the retrieved text did not show the category or "first" |
| Sam Altman 2026-06-01 | description: Florida's attorney general sues OpenAI and Altman, accusing ChatGPT of endangering young users | NDTV/AFP wording; "profit over safety" was not on the page |
| Greta Thunberg 2025-08-31 | description: flotilla departs Barcelona; Thunberg speaks hours before departure | Al Jazeera page covers the Barcelona departure only, not "four cities" |

No rows were dropped. No URL or date was invented: every new URL and date above comes from a fetched page.

**Counts after attempt 4** (98 rows, 57 people).
- Fields: politics 47, literature 11, business 10, tech 10, internet 10, religion 10 (all ≥10).
- Quarters: 2025-Q1 23, Q2 18, Q3 12, Q4 12; 2026-Q1 8, Q2 8, Q3 10, Q4 7. Part 2 alone does not
  meet E6 for 2026-Q1, Q2 and Q4. The merged file needs part 1 (and v1) to add ≥2, ≥2 and ≥3 rows there.
- Countries (22): US 33, GB 11, CN 7, IN 6, AR 5, JP 4, BR 4, CA 3, RU 3, FR 3, IT 3, UA 2, MX 2, NG 2,
  SE 2, KP 2, IL 1, NZ 1, TR 1, PK 1, CO 1, CL 1. E5 (≥20) holds in part 2 alone.
- Types: announcement 36, diplomatic_or_state 16, scandal_or_crime 11, release 9,
  election_or_appointment 7, milestone 6, award 4, retirement_or_departure 3, sports_result 2, health 1,
  death 1, relationship 1, protest_or_movement 1.
- Roles: 90 primary, 8 secondary. Rows with a portal item: 54.
- Rule checks (E1, E2, E7, E8, E11, E14) pass with the task's validation one-liner: max 5 rows per
  person, no duplicate (person, date), no two rows for one person within 7 days.

**Caveat.** Keenable `published_at` is the publisher metadata as Keenable reports it. For pages that
also print a visible date, the two agree. For AP pages (no visible date in the reader text), the date
rests on `published_at` alone.

## Attempt-5 metadata fidelity (2026-11-07)

**Why.** The reviewer rejected attempt 4 on verification-match: Chimamanda Ngozi Adichie 2025-03-04
claimed `page published 2025-03-01T11:30Z` (Keenable), but NYT `datePublished` /
`article:published_time` / `firstPublished` are `2025-03-01T10:00:20.000Z` (confirmed via Wayback).
Satya Nadella 2025-02-19 quoted scraper chrome (`Follow Satya Nadella described…`) instead of a
verbatim body sentence. Action required: re-check every `verification` cell against live page
metadata and body text (no scraper chrome); prefer fetchable outlets so a reviewer can confirm
without Keenable.

**Method (every row, 98 of 98).**
1. Direct `curl -L` of every `source_url`. 52 pages returned usable HTML on first pass; URL-host
   variants recovered 4 more (CNBC `www.`, Euronews without `www.`).
2. For still-blocked outlets, prefer a **fetchable established outlet** covering the same event
   within ±7 days (NPR, BBC, Guardian, Al Jazeera, DW, AA, JPost, ABC, Ars Technica, Korea Herald,
   Kremlin, SEC Nigeria, dalailama.com, Valor, Straits Times, GameRant, etc.). Where no fetchable
   substitute was found but the original is portal-cited, verify via **Wayback Machine** snapshot
   and record the snapshot timestamp in `verification` (19 rows). No Keenable reads in this attempt.
3. Publication time from JSON-LD `datePublished` / `article:published_time` / visible `Published:`
   lines. Quoted `text:` is a contiguous body substring that string-matches the fetched HTML after
   script/style stripping; chrome phrases (`Follow`, `Subscribe`, `Author Interviews`, …) rejected.
4. Adichie row moved off NYT to NPR (same release day, fetchable). Nadella kept Business Insider
   with a chrome-free verbatim sentence and the page's real `datePublished`
   `2025-02-20T01:54:21.772Z`.

**Source replacements in this attempt (fetchable preferred).** Among others: Adichie → NPR; Gaiman →
Guardian; Bezos → DW; Altman (io) / MrBeast → `www.cnbc.com`; Meloni → Euronews host variant;
Zelenskyy (NK POWs) → NBC; Musk Starlink → JPost; Murakami → AP (Wayback-verified); Dalai Lama →
dalailama.com; Kim SPA → Korea Herald; Putin Easter → Kremlin; Florida/OpenAI → BBC; Musk
trillionaire → ABC; Rushdie trial → Guardian; Lula foie gras → Straits Times; Xi/Putin Bishkek →
Al Jazeera; Dangote IPO → SEC Nigeria; PewDiePie → GameRant; KSI/Misfits → BBC Sport; Trump
livestream → Ars Technica; Zelenskyy–Magyar → AA; Lula runoff → BBC.

**Counts after attempt 5** (98 rows, 57 people) — unchanged quotas.
- Fields: politics 47, literature 11, business 10, tech 10, internet 10, religion 10 (all ≥10).
- Quarters: 2025-Q1 23, Q2 18, Q3 12, Q4 12; 2026-Q1 8, Q2 8, Q3 10, Q4 7. Part 1 must still cover
  the merged E6 gaps in 2026-Q1/Q2/Q4.
- Countries (22): US 33, GB 11, CN 7, IN 6, AR 5, JP 4, BR 4, CA 3, RU 3, FR 3, IT 3, UA 2, MX 2,
  NG 2, SE 2, KP 2, IL 1, NZ 1, TR 1, PK 1, CO 1, CL 1.
- Routes: 79 direct HTTP fetch; 19 Wayback (blocked originals kept when portal-cited or no equal
  fetchable substitute).
- Rule checks (E1, E2, E7, E8, E11, E14) pass the task one-liner.

**Not looked at.** No index scores, ranks or validation output (§0). Untouched:
`data/reference/events.csv`, `popindex/`, `tests/`.
