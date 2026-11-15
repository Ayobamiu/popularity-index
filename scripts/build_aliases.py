#!/usr/bin/env python3
"""Build the W3 alias table (research data only; v1 scores untouched).

Fetches, per universe person (Wikidata QID): multilingual labels + aliases,
nickname (P1449) / pseudonym (P742) claims, platform handles (P2002, P2003,
P2397, P11245, P7085, P12361) with stable IDs where available, and Wikipedia
redirects in the v1 top-10 languages. Every row carries provenance (source,
language, source URL, retrieval date, item revision) and ambiguity measures
(universe-wide always; global inlabel counts and enwiki disambiguation flags
where fetched).

Raw responses are cached under .popindex-cache/aliases-raw/ (gitignored), so
re-runs resume without re-fetching. Stdlib only. Polite: sequential requests,
>=0.4s spacing, every Retry-After honored.

Outputs:
  data/v2/aliases.csv.gz      the table (see popindex/names/aliases.py)
  data/v2/aliases.meta.json   provenance + coverage notes

Usage:
  python scripts/build_aliases.py                          # full build
  python scripts/build_aliases.py --people 5               # smoke test (no overwrite)
  python scripts/build_aliases.py --offline                # build from cache only
  python scripts/build_aliases.py --inlabel-budget 500     # cap global-ambiguity lookups
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from popindex.names import aliases as A  # noqa: E402

SMOKE_TABLE = A.ROOT / "data" / "v2" / "aliases.smoke.csv.gz"
SMOKE_META = A.ROOT / "data" / "v2" / "aliases.smoke.meta.json"

# Matching candidates first: the aliases a C2/C3 policy would query.
INLABEL_PRIORITY_KINDS = ("label", "alias", "nickname", "pseudonym", "handle")
INLABEL_PRIORITY_LANGS = ("en", "zxx")


def _inlabel_priority(row: dict) -> tuple:
    # Canonical English names first, then the shortest candidate strings
    # (short aliases are where ambiguity bites, so their global counts are
    # the most valuable); everything else after.
    if row["kind"] == "label" and row["lang"] == "en":
        tier = 0
    elif (row["kind"] in INLABEL_PRIORITY_KINDS
          and row["lang"] in INLABEL_PRIORITY_LANGS):
        tier = 1
    else:
        tier = 2
    return (tier, len(row["alias_fold"]), row["alias_fold"])


def build(limit: int | None = None, offline: bool = False,
          inlabel_budget: int = 3000) -> tuple[Path, dict]:
    people = A.load_people(limit)
    qids = [p["person_id"] for p in people]

    excluded: list[str] = []
    if offline:
        cached = [q for q in qids if (A.cache_root() / "entities" / f"{q}.json").exists()]
        excluded = [q for q in qids if q not in cached]
        people = [p for p in people if p["person_id"] in cached]
        qids = [p["person_id"] for p in people]
    print(f"{len(people)} people", flush=True)

    records = A.fetch_entities(qids)

    # Redirect titles per person: English article always, plus the v1 top-10
    # languages present in the person's sitelinks.
    pairs: list[tuple[str, str]] = []
    person_titles: dict[str, list[tuple[str, str]]] = {}
    by_qid = {p["person_id"]: p for p in people}
    for qid in qids:
        sitelinks = (records[qid].get("sitelinks") or {})
        langs: dict[str, str] = {}
        for key, info in sitelinks.items():
            lang = A.sitekey_to_lang(key)
            if lang is not None and isinstance(info, dict):
                langs[lang] = info.get("title", "")
        chosen = [("en", langs.get("en") or by_qid[qid]["enwiki_title"])]
        for lang in A.TOP_LANGS:
            if lang != "en" and lang in langs:
                chosen.append((lang, langs[lang]))
        person_titles[qid] = chosen
        pairs.extend(chosen)
    unique_pairs = sorted(set(pairs))
    if offline:
        unique_pairs = [
            pr for pr in unique_pairs
            if A._redirect_cache_path(*pr).exists()  # noqa: SLF001 - cache check
        ]
    redirects = A.fetch_redirects(unique_pairs)

    # Stable IDs for Bluesky handles (best effort, cached).
    handles = sorted({
        (e.get("value") or "")
        for qid in qids
        for e in (records[qid].get("claims") or {}).get("P12361", [])
        if isinstance(e.get("value"), str) and e.get("value")
    })
    dids: dict[str, str] = {}
    if not offline:
        for handle in handles:
            dids[handle] = A.resolve_bluesky_did(handle)
        print(f"bluesky DIDs resolved: {sum(bool(d) for d in dids.values())}"
              f"/{len(dids)}", flush=True)

    rows: list[dict] = []
    for qid in qids:
        per_lang: dict[str, list[str]] = {}
        for lang, title in person_titles[qid]:
            per_lang.setdefault(lang, []).extend(
                redirects.get((lang, title), []))
        rows.extend(A.build_rows(records[qid], per_lang, bluesky_dids=dids))

    counts = A.attach_universe_counts(rows)

    # Global ambiguity (inlabel), priority order, within budget. Resumable:
    # cached aliases cost no request.
    if not offline and inlabel_budget > 0:
        by_fold: dict[str, dict] = {}
        for row in rows:
            by_fold.setdefault(row["alias_fold"], row)
        ordered = sorted(by_fold.values(), key=_inlabel_priority)
        spent = 0
        for row in ordered:
            if spent >= inlabel_budget:
                break
            cache = A._inlabel_cache_path(row["alias"])  # noqa: SLF001
            if not cache.exists():
                spent += 1
            hits = A.fetch_inlabel(row["alias"])
            by_fold[row["alias_fold"]]["_hits"] = hits
            if spent and spent % 200 == 0:
                print(f"inlabel: {spent}/{inlabel_budget} fresh lookups",
                      flush=True)
        print(f"inlabel: {spent} fresh lookups", flush=True)
        for row in rows:
            hits = by_fold[row["alias_fold"]].get("_hits")
            if hits is not None:
                row["ambiguity_global"] = hits
    elif offline:
        for row in rows:
            cache = A._inlabel_cache_path(row["alias"])  # noqa: SLF001
            if cache.exists():
                import json

                row["ambiguity_global"] = json.loads(
                    cache.read_text(encoding="utf-8"))["hits"]

    # Enwiki disambiguation flags for English matching candidates (batched).
    if not offline:
        titles = sorted({
            r["alias"] for r in rows
            if r["kind"] in ("label", "alias", "nickname", "pseudonym")
            and r["lang"] == "en" and len(r["alias"]) <= 200
        })
        flags = A.fetch_disambiguation(titles)
        by_alias = dict(zip(titles, [flags[t] for t in titles]))
        for row in rows:
            if row["lang"] == "en" and row["alias"] in by_alias:
                value = by_alias[row["alias"]]
                row["enwiki_disambiguation"] = (
                    "" if value is None else int(value))

    kinds: dict[str, int] = {}
    sources: dict[str, int] = {}
    for row in rows:
        kinds[row["kind"]] = kinds.get(row["kind"], 0) + 1
        sources[row["source"]] = sources.get(row["source"], 0) + 1
    meta = {
        "built": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "universe": "data/reference/people.csv",
        "n_people": len(people),
        "n_rows": len(rows),
        "n_distinct_folded_aliases": len(counts),
        "kinds": kinds,
        "sources": sources,
        "inlabel_filled": sum(1 for r in rows if r["ambiguity_global"] != ""),
        "disambiguation_filled": sum(
            1 for r in rows if r["enwiki_disambiguation"] != ""),
        "bluesky_dids_resolved": sum(bool(d) for d in dids.values()),
        "generated_transliterations": False,
        "user_agent": A.USER_AGENT,
        "notes": (
            "W3 alias table per research/v2/W3-names.md (research data only; "
            "v1 scores unchanged). Redirects: main namespace, no section "
            "fragment, English always plus the v1 top-10 language editions "
            "present in each person's sitelinks; wrong-person redirects "
            "(e.g. relatives) are recorded with their ambiguity counts and "
            "left for the matching policy to exclude. Deprecated-rank claims "
            "skipped. No transliterations generated: existing Wikidata "
            "labels only, plus v1's diacritic fold (alias_fold). lang=zxx "
            "marks language-neutral strings (handles, pseudonyms). "
            "ambiguity_universe counts universe people sharing alias_fold; "
            "ambiguity_global is the CirrusSearch inlabel totalHits upper "
            "bound where fetched (re-run to fill the rest from cache). "
            + (f"Offline build; {len(excluded)} people excluded (no cache): "
               f"{' '.join(excluded)}." if excluded else "")
        ),
    }

    if limit is None:
        A.write_table(rows, A.TABLE_PATH, meta, A.META_PATH)
        print(f"wrote {A.TABLE_PATH} and {A.META_PATH}", flush=True)
        return A.TABLE_PATH, meta
    A.write_table(rows, SMOKE_TABLE, meta, SMOKE_META)
    print(f"wrote {SMOKE_TABLE} (smoke, real table untouched)", flush=True)
    return SMOKE_TABLE, meta


def main(argv: list[str]) -> None:
    limit = None
    offline = "--offline" in argv
    budget = 3000
    if "--people" in argv:
        limit = int(argv[argv.index("--people") + 1])
    if "--inlabel-budget" in argv:
        budget = int(argv[argv.index("--inlabel-budget") + 1])
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return
    build(limit, offline=offline, inlabel_budget=budget)


if __name__ == "__main__":
    main(sys.argv)
