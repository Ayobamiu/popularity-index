"""Fetch the Wikidata facts the W3 escalation eval needs; cache them as JSON.

Research-only (task r-w3-escalate). Run once; the eval reads only the cache, so
re-running the eval is offline and deterministic.

    uv run python research/v2/w3_escalation/fetch_wikidata.py
"""
from __future__ import annotations

import csv
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).with_name("wikidata_cache.json")
API = "https://www.wikidata.org/w/api.php"
UA = "popindex-research/0.2 (W3 escalation evaluation; research use)"
# One-hop properties: research C3 "occupation (P106), band/team/party" plus
# family/partner/works/labels, the graph neighbours an entity linker uses.
HOP_PROPS = ("P106", "P463", "P54", "P102", "P264", "P26", "P451", "P40", "P22",
             "P25", "P3373", "P800", "P1449", "P742", "P27", "P39", "P641", "P136")


def get(params: dict) -> dict:
    params = {**params, "format": "json"}
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(8):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                time.sleep(1.5)
                return json.load(r)
        except urllib.error.HTTPError as e:  # 429: honour Retry-After
            wait = int(e.headers.get("Retry-After") or 0) or 15 * (attempt + 1)
            time.sleep(min(wait, 120))
        except Exception:  # noqa: BLE001 - retry politely
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(url)


def entities(ids: list[str], props: str) -> dict:
    out = {}
    for i in range(0, len(ids), 50):
        out.update(get({"action": "wbgetentities", "ids": "|".join(ids[i:i + 50]),
                        "props": props, "languages": "en"}).get("entities", {}))
    return out


def main() -> None:
    import sys
    sys.path.insert(0, str(ROOT))
    from popindex import resolve as R

    idx = R.load_alias_index()
    rows = list(csv.DictReader((ROOT / "data/v2/labels/mentions.csv").open(encoding="utf-8")))
    aliases = sorted({r["alias"] for r in rows if r["ambiguity_stratum"] == "ambiguous"})
    index_qids = sorted({q for a in aliases for q in idx.candidates(a)})

    # 1. Whole-Wikidata candidates for each ambiguous alias (what a linker sees).
    search: dict[str, list[str]] = {}
    for a in aliases:
        res = get({"action": "wbsearchentities", "search": a, "language": "en",
                   "type": "item", "limit": 20})
        search[a] = [h["id"] for h in res.get("search", [])]
    cand_qids = sorted({q for v in search.values() for q in v} | set(index_qids))

    # 2. Labels, descriptions, sitelink counts, one-hop claims.
    ents = entities(cand_qids, "labels|descriptions|aliases|sitelinks|claims")
    facts: dict[str, dict] = {}
    hop_ids: set[str] = set()
    for q, e in ents.items():
        hops = []
        for p in HOP_PROPS:
            for c in e.get("claims", {}).get(p, []):
                v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
                if isinstance(v, dict) and "id" in v:
                    hops.append(v["id"])
                elif isinstance(v, dict) and "text" in v:
                    hops.append("TEXT:" + v["text"])
        facts[q] = {
            "label": e.get("labels", {}).get("en", {}).get("value", ""),
            "description": e.get("descriptions", {}).get("en", {}).get("value", ""),
            "aliases": [x["value"] for x in e.get("aliases", {}).get("en", [])],
            "sitelinks": len(e.get("sitelinks", {})),
            "is_human": any(c.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id") == "Q5"
                            for c in e.get("claims", {}).get("P31", [])),
            "hops": hops,
        }
        hop_ids.update(h for h in hops if not h.startswith("TEXT:"))
    hop_ents = entities(sorted(hop_ids), "labels")
    hop_labels = {q: e.get("labels", {}).get("en", {}).get("value", "") for q, e in hop_ents.items()}
    OUT.write_text(json.dumps({
        "retrieved": time.strftime("%Y-%m-%d"),
        "api": API, "hop_props": HOP_PROPS,
        "search": search, "facts": facts, "hop_labels": hop_labels,
    }, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    print(len(search), "aliases;", len(facts), "candidate items;", len(hop_labels), "hop labels")


if __name__ == "__main__":
    main()
