# 2026-11-05 — research: reference universe + YouGov fame data

## Output
- `data/reference/people.csv`: 210 real people across 9 fields (music, film_tv, sport, politics, business, tech, religion, literature, internet) and 47 countries (ISO 3166-1 alpha-2).
- `data/reference/yougov.csv`: **169 rows** with YouGov Ratings fame % (range 32–98) and popularity %. 43 countries are represented among these rows.
- `data/reference/yougov_raw.jsonl`: an audit trail. For each row it stores the YouGov slug, the entity name YouGov shows, the final URL and the full score object (fame, popularity, dislike, neutral, interviews).
- `research/scripts/build_reference.py`: the script that rebuilds everything above from the web.

## Method
1. I listed candidates by **English Wikipedia title**, aiming for a wide spread of fields, countries and fame levels. I did not choose or drop anyone based on how they might score.
2. **QIDs were never typed by hand.** They come from the Wikidata API `wbgetentities?sites=enwiki&titles=…` (https://www.wikidata.org/w/api.php). Because the lookup goes from the exact enwiki title to its sitelink, the `person_id` and `enwiki_title` match by construction. All 210 resolved. Two titles were redirects and were fixed by hand ("Rosalía (singer)" → "Rosalía", "Jungkook" → "Jung Kook"), using https://en.wikipedia.org/w/api.php?action=query&redirects=1.
3. **YouGov:** I fetched `https://today.yougov.com/topics/entertainment/explore/public_figure/<Slug>`, which redirects to `https://yougov.com/en-us/topics/public_figure/<Slug>`. `source_url` records that final URL. The page is server-rendered, and its embedded state includes `…/rating_data/scores/":{"dislike":24,"fame":98,"interviews":4116,"neutral":21,"popularity":53}`. That is the same "Fame 98% / Popularity 53%" shown in the visible HTML. I checked this match by eye for Taylor Swift. Every number is parsed from that page. Nothing was estimated.
4. Slug guesses were: the enwiki title with underscores, the title without its "(…)" qualifier, the Wikidata label, and ASCII-folded versions with dots and apostrophes removed (e.g. `Beyonce`, `J_K_Rowling`, `Lupita_Nyongo`). There are 3 manual overrides: `Dalai_Lama`, `King_Charles_III`, `Prince_Harry`. For every match I checked that YouGov's entity name matches the person. All 169 matched (e.g. "Drake" → YouGov "Drake", the musician).

## Caveats / things later tasks must know
- **Period:** the static HTML gives no quarter label. It only has the template text "…collected during", which is filled in client-side. `period` therefore reads "latest YouGov Ratings quarter as displayed on 2026-11-05 (US, n=… interviews)". YouGov says it updates Ratings every quarter (that wording is in the page's own text).
- **YouGov panel is US adults** (`namespace":"us"` in the page state). For non-US people, fame % means US fame, not global fame. Expect lower agreement for that group. This is a property of the benchmark, not an error in the data.
- **41 universe members have no YouGov row** (the slug was not found or the page had no score). Examples: Neymar, Kylian Mbappé, Steve Jobs, Pope Francis, Nelson Mandela, Jack Ma, Shah Rukh Khan, Jake Paul, IShowSpeed. They stay in `people.csv` for global coverage. Validation should join on `person_id` and use only the 169 covered people. Some of these may exist under slugs I didn't guess. Several are deceased, and YouGov may not publish current ratings for them (unverified).
- `field` and `country` are my own labels (primary field; country of citizenship or main career). I did not check them against Wikidata P27. Puerto Rico (Bad Bunny) is coded `US`. Hong Kong (Jackie Chan) is coded `HK`.
- Low coverage: religion has only 3 YouGov rows (Pope Leo XIV, Joel Osteen, Dalai Lama), tech + business has 10.

## Dead ends
- `api.yougov.com/public-data/v5/...` returned nothing to plain curl. Use the HTML page instead.
- Wikidata `normalize=1` is only allowed with a single title, so batched calls fail with it. Wikidata also rate-limits fast reruns, so the script backs off between retries.
