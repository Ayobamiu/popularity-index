"""W1 research measurement (not part of the index): how many humans do Wikimedia's
daily top-1000 lists surface?

Usage: python3 -I research/scripts/w1_measure_top.py YYYY-MM-DD OUT.json [wiki ...]

For each wiki: GET the Pageviews 'top' endpoint for the day, map titles to Wikidata QIDs
(action=query&prop=pageprops), then keep QIDs with P31=Q5 (QLever Wikidata SPARQL). Prints
per-wiki counts, the views at rank 1000 (the entry bar), and the union size.
"""
import json
import sys
import time
import urllib.parse
import urllib.request

UA = "popindex-research/0.2 (W1 universe measurement; https://github.com/ayobamiu)"
QLEVER = "https://qlever.dev/api/wikidata"


def get(url, data=None, accept="application/json"):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": accept})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())
        except Exception:
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(url)


def top(wiki, day):
    y, m, d = day.split("-")
    u = f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/{wiki}.wikipedia/all-access/{y}/{m}/{d}"
    return get(u)["items"][0]["articles"]


def qids(wiki, titles):
    out = {}
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        p = urllib.parse.urlencode({"action": "query", "prop": "pageprops", "ppprop": "wikibase_item",
                                    "redirects": 1, "format": "json", "titles": "|".join(chunk)})
        r = get(f"https://{wiki}.wikipedia.org/w/api.php", data=p.encode())  # POST: long titles
        norm = {n["to"]: n["from"] for n in r.get("query", {}).get("normalized", [])}
        for pg in r.get("query", {}).get("pages", {}).values():
            q = pg.get("pageprops", {}).get("wikibase_item")
            if q:
                out[norm.get(pg["title"], pg["title"])] = q
        time.sleep(0.1)
    return out


def humans(qs):
    """Return {qid: has_english_article} for the QIDs that are humans."""
    res = {}
    qs = sorted(set(qs))
    for i in range(0, len(qs), 1500):
        vals = " ".join("wd:" + q for q in qs[i:i + 1500])
        query = ("PREFIX wdt: <http://www.wikidata.org/prop/direct/> PREFIX wd: <http://www.wikidata.org/entity/> "
                 "PREFIX schema: <http://schema.org/> SELECT ?p ?en WHERE { VALUES ?p { " + vals + " } "
                 "?p wdt:P31 wd:Q5 . OPTIONAL { ?en schema:about ?p ; schema:isPartOf <https://en.wikipedia.org/> } }")
        r = get(QLEVER, data=urllib.parse.urlencode({"query": query}).encode(),
                accept="application/sparql-results+json")
        for b in r["results"]["bindings"]:
            q = b["p"]["value"].rsplit("/", 1)[1]
            res[q] = res.get(q, False) or ("en" in b)
    return res


def main():
    day, out, wikis = sys.argv[1], sys.argv[2], sys.argv[3:]
    per = {}
    import os
    cache_dir = out + ".cache"
    os.makedirs(cache_dir, exist_ok=True)
    for w in wikis:
        cf = os.path.join(cache_dir, w + ".json")
        if os.path.exists(cf):
            per[w] = json.load(open(cf))
            continue
        try:
            arts = top(w, day)
        except RuntimeError:
            print(w, "no top list for this day (skipped)", file=sys.stderr)
            continue
        m = qids(w, [a["article"].replace("_", " ") for a in arts])
        per[w] = {"n_articles": len(arts), "views_at_last_rank": arts[-1]["views"],
                  "qids": sorted(set(m.values()))}
        json.dump(per[w], open(cf, "w"))
        print(w, len(arts), len(per[w]["qids"]), file=sys.stderr)
    allq = sorted({q for v in per.values() for q in v["qids"]})
    h = humans(allq)
    summary = {}
    for w, v in per.items():
        hs = [q for q in v["qids"] if q in h]
        summary[w] = {"articles": v["n_articles"], "humans": len(hs),
                      "humans_without_en_article": sum(1 for q in hs if not h[q]),
                      "views_at_rank_1000": v["views_at_last_rank"]}
    union = sorted(h)
    result = {"day": day, "per_wiki": summary, "union_humans": len(union),
              "union_without_en_article": sum(1 for q in union if not h[q]), "union_qids": union}
    json.dump(result, open(out, "w"), indent=1)
    print(json.dumps({k: v for k, v in result.items() if k != "union_qids"}, indent=1))


if __name__ == "__main__":
    main()
