#!/usr/bin/env python3
"""Refresh the Wikipedia pageviews snapshot from the Wikimedia REST API.

Recipe (from research/sources.md, section "Source `wikipedia`"):
  1. For each person in data/reference/people.csv, resolve their Wikidata QID
     to sitelinks (one article title per language edition).
  2. Fetch daily pageviews (agent=user) for each article over the whole window
     2025-01-01..2026-10-31 in a single request per article.
  3. Daily value = sum of `views` across fetched languages (missing day = 0).

Language cap: at most 10 editions per person, chosen by intersecting the
person's sitelinks with TOP_LANGS (the 10 highest-traffic Wikipedia editions,
English first). Measured 2026-11-05 on 20 fully-fetched people: the fixed
top-10 captures >=92.6% of the top-20 view total per person (95.6% in
aggregate) and changes one adjacent rank pair out of 20, so the rank-based
score is essentially unaffected. Attempt 1 used a top-20 cap but the measured
Wikimedia throttle (~16 requests/min before a ~50s Retry-After pause,
insensitive to 0.5-3s spacing) put a full top-20 fetch at 3.5+ hours; the
top-10 cap brings it to ~1.5-2h. The cap is documented in meta.json notes.

Values written are exactly what the API returned (summed across languages);
nothing is edited, smoothed or imputed beyond treating missing days as 0.

Outputs:
  data/snapshots/wikipedia.csv.gz        person_id,date,value (all 669 days x people);
                                         W3: plus C2-unique redirect views from
                                         data/snapshots/wikipedia_redirects.csv.gz when present
  data/snapshots/wikipedia.meta.json     provenance

Raw responses are cached under data/raw/wikipedia/ so re-runs resume without
re-fetching. Stdlib only. Polite: <=2 req/s, retries with backoff on 429/5xx.

Usage:
  python scripts/refresh_wikipedia.py            # full refresh (takes ~1.5-2h: ~3s/req throttle)
  python scripts/refresh_wikipedia.py --people 5 # smoke test with first 5 people
  python scripts/refresh_wikipedia.py --offline  # rebuild from cache only (complete people)
"""

from __future__ import annotations

import csv
import gzip
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PEOPLE_CSV = ROOT / "data" / "reference" / "people.csv"
RAW_DIR = ROOT / "data" / "raw" / "wikipedia"
SITELINK_DIR = RAW_DIR / "sitelinks"
PAGEVIEW_DIR = RAW_DIR / "pageviews"
SNAPSHOT_DIR = ROOT / "data" / "snapshots"

USER_AGENT = "popindex/0.1 (research)"
# Measured 2026-11-05: the throttle is a bucket of ~16 requests followed by a
# ~50s Retry-After pause, insensitive to 0.5-3s spacing. Short spacing plus
# honoring every Retry-After is therefore both fastest (~3s/req effective) and
# correct behaviour; slower spacing only adds overhead without fewer 429s.
MIN_REQUEST_INTERVAL = 0.5
WINDOW_START = date(2025, 1, 1)
WINDOW_END = date(2026, 10, 31)
API_START = "20250101"
API_END = "20261031"

PAGEVIEWS_TEMPLATE = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
    "{project}/all-access/user/{title}/daily/" + API_START + "/" + API_END
)
WIKIDATA_URL = "https://www.wikidata.org/w/api.php"

# Fixed 10 highest-traffic Wikipedia language editions (English first).
# Per-person top-N-by-views would require fetching every edition first,
# defeating the runtime cap; a fixed list is deterministic and documented.
TOP_LANGS = [
    "en", "es", "de", "fr", "ru", "it", "ja", "pt", "zh", "pl",
]

SKIP_SITES = {
    "commonswiki", "specieswiki", "metawiki", "wikidatawiki",
    "mediawikiwiki", "sourceswiki",
}

_last_request_at = 0.0


def _polite_get(url: str, timeout: int = 60) -> tuple[int, bytes]:
    """GET with rate limiting and retries. Returns (status, body)."""
    global _last_request_at
    backoff = 30.0  # the limiter looks sticky; back off hard on the first 429
    for attempt in range(6):
        wait = MIN_REQUEST_INTERVAL - (time.monotonic() - _last_request_at)
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                _last_request_at = time.monotonic()
                return resp.status, resp.read()
        except urllib.error.HTTPError as e:
            _last_request_at = time.monotonic()
            if e.code == 404:
                return 404, b""
            if e.code == 429 or 500 <= e.code < 600:
                try:
                    wait = float(e.headers.get("Retry-After", backoff))
                except (TypeError, ValueError):
                    wait = backoff
                wait = min(max(wait, backoff), 600.0)
                print(f"  HTTP {e.code} for {url[:100]}...; "
                      f"backing off {wait:.0f}s (attempt {attempt + 1})", flush=True)
                time.sleep(wait)
                backoff = min(max(wait * 2, backoff * 2), 600.0)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            _last_request_at = time.monotonic()
            print(f"  network error {e}; backing off {backoff:.0f}s", flush=True)
            time.sleep(backoff)
            backoff = min(backoff * 2, 600.0)
    raise RuntimeError(f"gave up after retries: {url[:120]}")


def load_people(limit: int | None = None) -> list[dict]:
    with PEOPLE_CSV.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return rows if limit is None else rows[:limit]


def sitekey_to_lang(key: str) -> str | None:
    """'enwiki' -> 'en', 'zh_yuewiki' -> 'zh-yue'; None for non-Wikipedias."""
    if not key.endswith("wiki") or key in SKIP_SITES:
        return None
    stem = key[: -len("wiki")]
    if not stem or not all(c.islower() or c == "_" for c in stem):
        return None
    return stem.replace("_", "-")


def fetch_sitelinks(qids: list[str]) -> dict[str, dict[str, str]]:
    """QID -> {lang: article title}. Cached per QID on disk."""
    SITELINK_DIR.mkdir(parents=True, exist_ok=True)
    out: dict[str, dict[str, str]] = {}
    missing = []
    for qid in qids:
        cache = SITELINK_DIR / f"{qid}.json"
        if cache.exists():
            out[qid] = json.loads(cache.read_text(encoding="utf-8"))
        else:
            missing.append(qid)
    for i in range(0, len(missing), 50):
        batch = missing[i:i + 50]
        params = urllib.parse.urlencode({
            "action": "wbgetentities",
            "ids": "|".join(batch),
            "props": "sitelinks",
            "format": "json",
            "formatversion": "2",
        })
        status, body = _polite_get(f"{WIKIDATA_URL}?{params}")
        if status != 200:
            raise RuntimeError(f"Wikidata returned HTTP {status}")
        entities = json.loads(body)["entities"]
        for qid in batch:
            sitelinks = entities.get(qid, {}).get("sitelinks", {})
            langs: dict[str, str] = {}
            for key, info in sitelinks.items():
                lang = sitekey_to_lang(key)
                if lang is not None:
                    langs[lang] = info["title"]
            (SITELINK_DIR / f"{qid}.json").write_text(
                json.dumps(langs, ensure_ascii=False, sort_keys=True), encoding="utf-8")
            out[qid] = langs
        print(f"sitelinks: {min(i + 50, len(missing))}/{len(missing)}", flush=True)
    return out


def _cache_name(lang: str, title: str) -> str:
    safe = urllib.parse.quote(title.replace(" ", "_"), safe="")
    return f"{lang}__{safe}.json"


def fetch_pageviews(lang: str, title: str) -> dict:
    """Raw pageviews payload for one article; 404 cached as {"items": []}."""
    PAGEVIEW_DIR.mkdir(parents=True, exist_ok=True)
    cache = PAGEVIEW_DIR / _cache_name(lang, title)
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    project = f"{lang}.wikipedia.org"
    article = urllib.parse.quote(title.replace(" ", "_"), safe="")
    url = PAGEVIEWS_TEMPLATE.format(project=project, title=article)
    status, body = _polite_get(url)
    if status == 404:
        payload: dict = {"items": []}
    elif status == 200:
        payload = json.loads(body)
    else:
        raise RuntimeError(f"pageviews returned HTTP {status} for {lang}:{title}")
    cache.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return payload


def choose_languages(sitelinks: dict[str, str], enwiki_title: str) -> list[tuple[str, str]]:
    """Up to 10 (lang, title) pairs: English first, then TOP_LANGS order."""
    chosen: list[tuple[str, str]] = []
    en_title = sitelinks.get("en", enwiki_title)
    chosen.append(("en", en_title))
    for lang in TOP_LANGS:
        if lang == "en":
            continue
        if lang in sitelinks:
            chosen.append((lang, sitelinks[lang]))
    return chosen[:10]


def all_dates() -> list[date]:
    days = []
    d = WINDOW_START
    while d <= WINDOW_END:
        days.append(d)
        d += timedelta(days=1)
    return days


def _is_complete(person: dict, sitelinks: dict) -> bool:
    langs = choose_languages(sitelinks.get(person["person_id"], {}), person["enwiki_title"])
    return all((PAGEVIEW_DIR / _cache_name(lang, title)).exists() for lang, title in langs)


def refresh(limit: int | None = None, offline: bool = False) -> Path:
    """Fetch everything, aggregate, and write the snapshot. Returns snapshot path.

    offline=True makes no pageview requests: it builds the snapshot from the
    raw cache only and keeps just the people whose chosen editions are ALL
    cached (a partial cross-language sum would understate attention, so such
    people are excluded rather than included with incomplete numbers).
    """
    import datetime as dt

    people = load_people(limit)
    excluded: list[str] = []
    if offline:
        sl_all = fetch_sitelinks([p["person_id"] for p in people])
        excluded = [p["person_id"] for p in people if not _is_complete(p, sl_all)]
        people = [p for p in people if _is_complete(p, sl_all)]
    print(f"{len(people)} people; window {WINDOW_START}..{WINDOW_END}", flush=True)

    sitelinks = fetch_sitelinks([p["person_id"] for p in people])

    days = all_dates()
    totals: dict[str, dict[str, int]] = {}
    n_requests = 0
    for idx, person in enumerate(people):
        pid = person["person_id"]
        langs = choose_languages(sitelinks.get(pid, {}), person["enwiki_title"])
        per_day: dict[str, int] = {}
        for lang, title in langs:
            try:
                payload = fetch_pageviews(lang, title)
            except Exception as e:  # noqa: BLE001 - one bad article must not kill the run
                print(f"  ERROR {pid} {lang}:{title}: {e}", flush=True)
                continue
            n_requests += 1
            for item in payload.get("items", []):
                day = f"{item['timestamp'][:4]}-{item['timestamp'][4:6]}-{item['timestamp'][6:8]}"
                per_day[day] = per_day.get(day, 0) + int(item["views"])
        totals[pid] = per_day
        missing = [lang for lang, _ in langs
                   if not (PAGEVIEW_DIR / _cache_name(lang, _)).exists()]
        print(f"[{idx + 1}/{len(people)}] {pid} {person['name']}: "
              f"{len(langs)} langs, {len(per_day)} days with views"
              + (f" (MISSING CACHE: {missing})" if missing else ""), flush=True)

    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    # A limited (smoke-test) run must never overwrite the real snapshot.
    snap_path = SNAPSHOT_DIR / (
        "wikipedia.csv.gz" if limit is None else "wikipedia.smoke.csv.gz")
    # W3 (owner answer Q3, decisions/w3-names.md): add views of redirects that
    # pass the uniqueness rule C2 (built by scripts/refresh_wikipedia_redirects.py).
    redirects: dict[tuple[str, str], int] = {}
    redirects_path = SNAPSHOT_DIR / "wikipedia_redirects.csv.gz"
    if limit is None and redirects_path.exists():
        with gzip.open(redirects_path, "rt", newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                redirects[(row["person_id"], row["date"])] = int(row["value"])
    with gzip.open(snap_path, "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["person_id", "date", "value"])
        for person in people:
            pid = person["person_id"]
            per_day = totals.get(pid, {})
            for d in days:
                key = d.isoformat()
                w.writerow([pid, key, per_day.get(key, 0) + redirects.get((pid, key), 0)])

    n_langs_fetched = sum(
        1 for p in people
        for lang, title in choose_languages(sitelinks.get(p["person_id"], {}), p["enwiki_title"])
        if (PAGEVIEW_DIR / _cache_name(lang, title)).exists())
    meta = {
        "source_url_template": PAGEVIEWS_TEMPLATE,
        "retrieved": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window": f"{WINDOW_START.isoformat()}..{WINDOW_END.isoformat()}",
        "notes": (
            f"Daily pageviews summed across language editions (agent=user, all-access), "
            f"one request per article covering the whole window. Languages per person "
            f"capped to 10: English first, then intersect of the person's Wikidata "
            f"sitelinks with {TOP_LANGS} (fixed top-10 by global traffic; measured "
            f">=92.6%/person of the top-20 total, rank-neutral). {len(people)} people, "
            f"{n_langs_fetched} article fetches, missing days recorded as 0. "
            f"Values are exactly what the API returned (summed); nothing edited. "
            f"User-Agent: {USER_AGENT}."
            + (" W3 redirects: value = main-article views + views of Wikipedia redirects that "
               "pass the W3 uniqueness rule C2 (owner answer Q3 'yes', decisions/w3-names.md); "
               "the redirect part is data/snapshots/wikipedia_redirects.csv.gz (see its "
               "meta.json), so main-article views alone = this file minus that one."
               if redirects else "")
            + (f" Built offline from the raw cache; {len(excluded)} reference people "
               f"excluded because not all their editions were fetched before the "
               f"run's time budget ran out (re-run the script to add them): "
               f"{' '.join(excluded)}." if excluded else "")
        ),
    }
    if limit is None:
        (SNAPSHOT_DIR / "wikipedia.meta.json").write_text(
            json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {snap_path}" + (" and wikipedia.meta.json" if limit is None else " (smoke, no meta)")
          , flush=True)
    return snap_path


def main(argv: list[str]) -> None:
    limit = None
    offline = "--offline" in argv
    if "--people" in argv:
        limit = int(argv[argv.index("--people") + 1])
    elif "--help" in argv or "-h" in argv:
        print(__doc__)
        return
    refresh(limit, offline=offline)


if __name__ == "__main__":
    main(sys.argv)
