"""Sample real mention texts for the W3 hand-labelled eval set.

Fetches headlines/comments/extracts that contain aliases from
``data/v2/aliases.csv.gz``. Writes a resumable candidate pool under
``.popindex-cache/labels-raw/candidates.jsonl`` (gitignored). Labelling is a
separate step — this script never assigns QIDs.

Sources:
  - GDELT DOC ArtList (article titles + URLs)
  - Hacker News Algolia (story/comment text + object URLs)
  - English Wikipedia REST summaries (page extracts + page URLs)

Usage:
  uv run python scripts/sample_mentions.py
  uv run python scripts/sample_mentions.py --max-per-query 15
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".popindex-cache" / "labels-raw"
OUT = CACHE / "candidates.jsonl"
UA = "popindex/0.2 (+https://github.com/ayobamiu; w3-labels sample)"

# Stratified query plan: (alias, ambiguity_stratum, notes).
# Ambiguous: mononyms, shared surnames/first names, common words, nicknames.
# Unambiguous: multi-word full names that are effectively unique in news text.
QUERIES: list[tuple[str, str, str]] = [
    # --- ambiguous ---
    ("Drake", "ambiguous", "mononym + enwiki disambiguation"),
    ("Lisa", "ambiguous", "mononym + enwiki disambiguation"),
    ("Adele", "ambiguous", "mononym"),
    ("Bono", "ambiguous", "mononym"),
    ("Ninja", "ambiguous", "mononym / common word"),
    ("Psy", "ambiguous", "mononym"),
    ("KSI", "ambiguous", "mononym / initialism"),
    ("Pelé", "ambiguous", "mononym"),
    ("Neymar", "ambiguous", "mononym"),
    ("Zendaya", "ambiguous", "mononym"),
    ("Lorde", "ambiguous", "mononym"),
    ("Avicii", "ambiguous", "mononym"),
    ("Speed", "ambiguous", "nickname of IShowSpeed; common word"),
    ("Tiger", "ambiguous", "alias of Tiger Woods; common word"),
    ("Woods", "ambiguous", "surname; enwiki disambiguation"),
    ("Johnson", "ambiguous", "surname of Boris Johnson; very common"),
    ("Boris", "ambiguous", "first name; enwiki disambiguation"),
    ("Mike", "ambiguous", "nickname; shared in universe"),
    ("Harry", "ambiguous", "nickname of Prince Harry"),
    ("Hamilton", "ambiguous", "surname; many referents"),
    ("Francis", "ambiguous", "alias of Pope Francis; common name"),
    ("Snoop", "ambiguous", "partial stage name"),
    ("MJ", "ambiguous", "initialism nickname"),
    ("Barry", "ambiguous", "nickname of Barack Obama"),
    ("Margaret", "ambiguous", "alias collision (Psy)"),
    ("King Charles", "ambiguous", "title+name; also Charles III others"),
    ("Queen B", "ambiguous", "nickname of Beyoncé"),
    ("Starboy", "ambiguous", "album/nickname of Wizkid"),
    ("Macca", "ambiguous", "nickname of Paul McCartney"),
    ("JJ", "ambiguous", "initialism alias of KSI"),
    # --- unambiguous ---
    ("Taylor Swift", "unambiguous", "full unique name"),
    ("Beyoncé", "unambiguous", "distinctive mononym in practice"),
    ("Keir Starmer", "unambiguous", "full unique name"),
    ("Volodymyr Zelenskyy", "unambiguous", "full unique name"),
    ("Cristiano Ronaldo", "unambiguous", "full unique name"),
    ("Elon Musk", "unambiguous", "full unique name"),
    ("Greta Thunberg", "unambiguous", "full unique name"),
    ("BTS", "unambiguous", "group handle used as person-universe alias check — skip if not person"),
    ("Xi Jinping", "unambiguous", "full unique name"),
    ("Jacinda Ardern", "unambiguous", "full unique name"),
    ("Simone Biles", "unambiguous", "full unique name"),
    ("Naomi Osaka", "unambiguous", "full unique name"),
    ("Bong Joon-ho", "unambiguous", "full unique name"),
    ("Malala Yousafzai", "unambiguous", "full unique name"),
    ("J. K. Rowling", "unambiguous", "full unique name"),
    ("Oprah Winfrey", "unambiguous", "full unique name"),
    ("Rafael Nadal", "unambiguous", "full unique name"),
    ("Lionel Messi", "unambiguous", "full unique name"),
    ("Bill Gates", "unambiguous", "full unique name"),
    ("Mark Zuckerberg", "unambiguous", "full unique name"),
]

# Drop BTS — not a person in our universe as a group; replace with another.
QUERIES = [q for q in QUERIES if q[0] != "BTS"] + [
    ("Angela Merkel", "unambiguous", "full unique name"),
    ("Emmanuel Macron", "unambiguous", "full unique name"),
]

WIKI_PAGES: list[tuple[str, str, str]] = [
    # (title, alias_to_mark, stratum)
    ("Lisa", "Lisa", "ambiguous"),
    ("Drake", "Drake", "ambiguous"),
    ("Drake_(musician)", "Drake", "ambiguous"),
    ("Drake_University", "Drake", "ambiguous"),
    ("Sir_Francis_Drake", "Drake", "ambiguous"),
    ("Ninja", "Ninja", "ambiguous"),
    ("Ninja_(streamer)", "Ninja", "ambiguous"),
    ("Ninja_(comic_book)", "Ninja", "ambiguous"),
    ("Adele", "Adele", "ambiguous"),
    ("Adele_(disambiguation)", "Adele", "ambiguous"),
    ("Bono", "Bono", "ambiguous"),
    ("Bono_(disambiguation)", "Bono", "ambiguous"),
    ("KSI_(YouTuber)", "KSI", "ambiguous"),
    ("KSI", "KSI", "ambiguous"),
    ("IShowSpeed", "Speed", "ambiguous"),
    ("Speed_(TV_channel)", "Speed", "ambiguous"),
    ("Tiger_Woods", "Tiger", "ambiguous"),
    ("Tiger", "Tiger", "ambiguous"),
    ("Boris_Johnson", "Johnson", "ambiguous"),
    ("Johnson_(surname)", "Johnson", "ambiguous"),
    ("Prince_Harry,_Duke_of_Sussex", "Harry", "ambiguous"),
    ("Harry_(given_name)", "Harry", "ambiguous"),
    ("Pope_Francis", "Francis", "ambiguous"),
    ("Francis_(given_name)", "Francis", "ambiguous"),
    ("Taylor_Swift", "Taylor Swift", "unambiguous"),
    ("Keir_Starmer", "Keir Starmer", "unambiguous"),
    ("Volodymyr_Zelenskyy", "Volodymyr Zelenskyy", "unambiguous"),
    ("Greta_Thunberg", "Greta Thunberg", "unambiguous"),
    ("Simone_Biles", "Simone Biles", "unambiguous"),
    ("Malala_Yousafzai", "Malala Yousafzai", "unambiguous"),
]


def fold(s: str) -> str:
    import unicodedata

    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.casefold()


def get_json(url: str, pauses: list[float] | None = None, timeout: float = 25) -> dict | list | None:
    pauses = pauses or [0, 1.5, 4]
    last = None
    for wait in pauses:
        if wait:
            time.sleep(wait)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
            if not raw.strip():
                last = "empty"
                continue
            return json.loads(raw)
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code == 429:
                ra = e.headers.get("Retry-After")
                time.sleep(float(ra) if ra and ra.isdigit() else 20)
            if e.code in (404, 400):
                return None
        except Exception as e:  # noqa: BLE001
            last = str(e)[:120]
    print(f"  fail {last}: {url[:120]}", flush=True)
    return None


def alias_folds_present() -> set[str]:
    path = ROOT / "data" / "v2" / "aliases.csv.gz"
    folds: set[str] = set()
    with gzip.open(path, "rt", encoding="utf-8") as f:
        import csv

        for row in csv.DictReader(f):
            folds.add(row["alias_fold"])
    return folds


def contains_alias(text: str, alias: str) -> bool:
    if not text:
        return False
    # Word-boundary-ish match on folded text.
    t = fold(text)
    a = fold(alias)
    if not a:
        return False
    return re.search(rf"(?<!\w){re.escape(a)}(?!\w)", t) is not None


def load_done_keys() -> set[str]:
    done: set[str] = set()
    if not OUT.exists():
        return done
    with OUT.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            done.add(row["candidate_key"])
    return done


def append_rows(rows: list[dict]) -> int:
    if not rows:
        return 0
    CACHE.mkdir(parents=True, exist_ok=True)
    with OUT.open("a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return len(rows)


def fetch_gdelt(alias: str, stratum: str, max_n: int, done: set[str]) -> list[dict]:
    q = urllib.parse.quote(f'"{alias}"')
    # Recent rolling window (GDELT DOC often stalls on far-future/empty windows).
    windows = [
        ("20250901000000", "20251107235959"),
        ("20250601000000", "20250831235959"),
    ]
    out: list[dict] = []
    for start, end in windows:
        if len(out) >= max_n:
            break
        url = (
            "https://api.gdeltproject.org/api/v2/doc/doc"
            f"?query={q}&mode=ArtList&format=json&maxrecords=75"
            f"&startdatetime={start}&enddatetime={end}"
        )
        body = get_json(url, timeout=20)
        time.sleep(0.8)
        if not isinstance(body, dict):
            continue
        for art in body.get("articles") or []:
            title = (art.get("title") or "").strip()
            art_url = (art.get("url") or "").strip()
            if not title or not art_url:
                continue
            if not contains_alias(title, alias):
                continue
            key = f"gdelt|{art_url}|{fold(alias)}"
            if key in done:
                continue
            out.append(
                {
                    "candidate_key": key,
                    "source": "gdelt",
                    "source_url": art_url,
                    "query_url": url,
                    "alias": alias,
                    "alias_fold": fold(alias),
                    "ambiguity_stratum": stratum,
                    "mention_text": title,
                    "seendate": art.get("seendate") or "",
                    "domain": art.get("domain") or "",
                    "language": art.get("language") or "",
                    "retrieved": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                }
            )
            done.add(key)
            if len(out) >= max_n:
                break
    return out


def fetch_hn(alias: str, stratum: str, max_n: int, done: set[str]) -> list[dict]:
    q = urllib.parse.quote(f'"{alias}"')
    url = (
        "https://hn.algolia.com/api/v1/search_by_date"
        f"?query={q}&tags=(story,comment)&hitsPerPage={max(max_n * 2, 40)}"
    )
    body = get_json(url)
    time.sleep(0.4)
    if not isinstance(body, dict):
        return []
    out: list[dict] = []
    for hit in body.get("hits") or []:
        oid = hit.get("objectID")
        if not oid:
            continue
        title = hit.get("title") or hit.get("story_title") or ""
        comment = hit.get("comment_text") or hit.get("story_text") or ""
        # Strip simple HTML tags from HN comments.
        comment = re.sub(r"<[^>]+>", " ", comment)
        comment = re.sub(r"\s+", " ", comment).strip()
        text = title.strip()
        if comment:
            text = (text + " — " + comment).strip(" —") if text else comment
        text = text[:500]
        if not contains_alias(text, alias):
            continue
        src = f"https://news.ycombinator.com/item?id={oid}"
        key = f"hn|{oid}|{fold(alias)}"
        if key in done:
            continue
        out.append(
            {
                "candidate_key": key,
                "source": "hackernews",
                "source_url": src,
                "query_url": url,
                "alias": alias,
                "alias_fold": fold(alias),
                "ambiguity_stratum": stratum,
                "mention_text": text,
                "seendate": "",
                "domain": "news.ycombinator.com",
                "language": "English",
                "retrieved": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            }
        )
        done.add(key)
        if len(out) >= max_n:
            break
    return out


def fetch_wiki(title: str, alias: str, stratum: str, done: set[str]) -> list[dict]:
    enc = urllib.parse.quote(title.replace(" ", "_"), safe="_:()")
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{enc}"
    body = get_json(url, timeout=20)
    time.sleep(0.25)
    if not isinstance(body, dict):
        return []
    extract = (body.get("extract") or "").strip()
    page_url = (
        (body.get("content_urls") or {}).get("desktop", {}).get("page")
        or f"https://en.wikipedia.org/wiki/{enc}"
    )
    page_title = body.get("title") or title
    if not extract:
        return []
    # Split into sentences / clauses as separate mention units when possible.
    chunks = re.split(r"(?<=[.!?])\s+", extract)
    chunks = [c.strip() for c in chunks if c.strip()]
    if len(chunks) <= 1:
        chunks = [extract]
    out: list[dict] = []
    for i, chunk in enumerate(chunks):
        if not contains_alias(chunk, alias) and not contains_alias(page_title, alias):
            # Still keep first chunk for disambiguation pages titled with the alias.
            if i > 0:
                continue
            chunk = f"{page_title}: {chunk}"
            if not contains_alias(chunk, alias):
                continue
        key = f"wikipedia|{page_url}|{i}|{fold(alias)}"
        if key in done:
            continue
        out.append(
            {
                "candidate_key": key,
                "source": "wikipedia",
                "source_url": page_url,
                "query_url": url,
                "alias": alias,
                "alias_fold": fold(alias),
                "ambiguity_stratum": stratum,
                "mention_text": chunk[:500],
                "seendate": "",
                "domain": "en.wikipedia.org",
                "language": "English",
                "retrieved": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            }
        )
        done.add(key)
    return out


def fetch_wiki_search(alias: str, stratum: str, max_n: int, done: set[str]) -> list[dict]:
    """MediaWiki opensearch/search snippets that contain the alias (real page URLs)."""
    q = urllib.parse.quote(alias)
    url = (
        "https://en.wikipedia.org/w/api.php"
        f"?action=query&list=search&srsearch={q}&srlimit={max(max_n * 2, 20)}"
        "&srprop=snippet|title&format=json"
    )
    body = get_json(url, timeout=20)
    time.sleep(0.25)
    if not isinstance(body, dict):
        return []
    out: list[dict] = []
    for hit in (body.get("query") or {}).get("search") or []:
        title = (hit.get("title") or "").strip()
        snippet = re.sub(r"<[^>]+>", "", hit.get("snippet") or "")
        snippet = re.sub(r"\s+", " ", snippet).strip()
        text = f"{title}: {snippet}".strip(": ")
        if not contains_alias(text, alias):
            continue
        page_url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(
            title.replace(" ", "_"), safe="_:()/"
        )
        key = f"wikipedia-search|{page_url}|{fold(alias)}"
        if key in done:
            continue
        out.append(
            {
                "candidate_key": key,
                "source": "wikipedia",
                "source_url": page_url,
                "query_url": url,
                "alias": alias,
                "alias_fold": fold(alias),
                "ambiguity_stratum": stratum,
                "mention_text": text[:500],
                "seendate": "",
                "domain": "en.wikipedia.org",
                "language": "English",
                "retrieved": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            }
        )
        done.add(key)
        if len(out) >= max_n:
            break
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-per-query", type=int, default=8)
    ap.add_argument("--gdelt-only", action="store_true")
    ap.add_argument("--skip-gdelt", action="store_true")
    ap.add_argument("--wiki-search", action="store_true", help="also pull MediaWiki search snippets")
    args = ap.parse_args()

    folds = alias_folds_present()
    missing = [a for a, _, _ in QUERIES if fold(a) not in folds]
    if missing:
        print("WARNING: aliases not in table (still sampling):", missing, flush=True)

    done = load_done_keys()
    print(f"resuming with {len(done)} candidates already cached", flush=True)

    total_new = 0
    for alias, stratum, _note in QUERIES:
        print(f"== {alias!r} [{stratum}]", flush=True)
        batch: list[dict] = []
        if not args.skip_gdelt:
            batch.extend(fetch_gdelt(alias, stratum, args.max_per_query, done))
        if not args.gdelt_only:
            batch.extend(fetch_hn(alias, stratum, args.max_per_query, done))
            if args.wiki_search:
                batch.extend(fetch_wiki_search(alias, stratum, args.max_per_query, done))
        n = append_rows(batch)
        total_new += n
        print(f"  +{n} (running new={total_new}, pool={len(done)})", flush=True)

    if not args.gdelt_only:
        print("== wikipedia pages", flush=True)
        for title, alias, stratum in WIKI_PAGES:
            batch = fetch_wiki(title, alias, stratum, done)
            n = append_rows(batch)
            total_new += n
            if n:
                print(f"  {title}: +{n}", flush=True)

    print(f"done. new={total_new} total_pool={len(done)} file={OUT}", flush=True)


if __name__ == "__main__":
    main()
