"""Build data/v2/wikipedia_titles.csv.gz: which Wikipedia titles count for whom.

    uv run python scripts/build_wikipedia_titles.py

Rows ``qid,lang,title,kind`` where kind is ``article`` (Wikidata sitelink,
English plus the fixed top-10 editions; same rule as the v1 REST recipe,
scripts/refresh_wikipedia.py ``choose_languages``) or ``redirect`` (W3 C2-unique
redirects, ``popindex.names.policy.counted_redirects``). Read by the daily
dump fetcher, popindex/sources/wikipedia.py. Sitelinks come from one
wbgetentities request per 50 people.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from popindex.names import policy  # noqa: E402
from popindex.sources.wikipedia import TITLES, USER_AGENT  # noqa: E402
import refresh_wikipedia as rw  # noqa: E402

WIKIDATA = "https://www.wikidata.org/w/api.php"


def sitelinks(qids: list[str]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for i in range(0, len(qids), 50):
        batch = qids[i:i + 50]
        q = urllib.parse.urlencode({"action": "wbgetentities", "ids": "|".join(batch),
                                    "props": "sitelinks", "format": "json", "formatversion": "2"})
        req = urllib.request.Request(f"{WIKIDATA}?{q}", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as r:
            ents = json.load(r)["entities"]
        for qid in batch:
            langs = {}
            for key, info in ents.get(qid, {}).get("sitelinks", {}).items():
                lang = rw.sitekey_to_lang(key)
                if lang is not None:
                    langs[lang] = info["title"]
            out[qid] = langs
        time.sleep(1)
    return out


def main() -> None:
    people = rw.load_people()
    links = sitelinks([p["person_id"] for p in people])
    rows: set[tuple[str, str, str, str]] = set()
    for p in people:
        for lang, title in rw.choose_languages(links.get(p["person_id"], {}), p["enwiki_title"]):
            rows.add((p["person_id"], lang, title.replace(" ", "_"), "article"))
    counted, stats = policy.counted_redirects()
    for qid, titles in counted.items():
        for lang, title in titles:
            rows.add((qid, lang, title.replace(" ", "_"), "redirect"))
    keys: dict[tuple[str, str], str] = {}
    for qid, lang, title, _ in sorted(rows):
        if keys.setdefault((lang, title), qid) != qid:
            raise SystemExit(f"title {lang}:{title} claimed by {keys[(lang, title)]} and {qid}")
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["qid", "lang", "title", "kind"])
    w.writerows(sorted(rows))
    with gzip.GzipFile(TITLES, "wb", mtime=0) as gz:
        gz.write(buf.getvalue().encode())
    meta = {
        "built": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "people": len(people), "rows": len(rows),
        "articles": sum(r[3] == "article" for r in rows),
        "redirects": sum(r[3] == "redirect" for r in rows), "redirect_stats": stats,
        "rule": "articles: English + fixed top-10 editions from Wikidata sitelinks "
                "(scripts/refresh_wikipedia.py choose_languages); redirects: W3 C2 "
                "(popindex.names.policy.counted_redirects)",
    }
    TITLES.with_suffix("").with_suffix(".meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
