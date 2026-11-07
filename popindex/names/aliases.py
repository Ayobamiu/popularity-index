"""W3 alias table: every alias per universe person, with provenance.

Built per ``research/v2/W3-names.md``. One row per
``(qid, alias, kind, lang, source, ...)`` where ``kind`` is one of
``label`` / ``alias`` / ``redirect`` / ``nickname`` / ``pseudonym`` / ``handle``.

Research data only: this module never imports the scoring code and changes no
v1 scores. No transliterations are generated (research recommendation: use only
existing Wikidata labels plus v1's diacritic fold).

Layout of the committed table (``data/v2/aliases.csv.gz``)::

    qid, resolved_qid, alias, alias_fold, kind, lang, source, source_detail,
    stable_id, source_url, retrieved, lastrevid,
    ambiguity_universe, ambiguity_global, enwiki_disambiguation

Ambiguity (research C2):

* ``ambiguity_universe`` (always filled): number of universe people sharing
  the folded alias string.
* ``ambiguity_global`` (filled where fetched, else empty): CirrusSearch
  ``inlabel:"X"@en`` totalHits, an upper bound on the number of Wikidata
  items carrying the alias as a label or alias.
* ``enwiki_disambiguation`` (1/0/empty): whether the alias is the title of an
  English Wikipedia disambiguation page (``prop=pageprops``).

Stdlib only.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PEOPLE_CSV = ROOT / "data" / "reference" / "people.csv"
TABLE_PATH = ROOT / "data" / "v2" / "aliases.csv.gz"
META_PATH = ROOT / "data" / "v2" / "aliases.meta.json"
DEFAULT_CACHE = ROOT / ".popindex-cache" / "aliases-raw"

# Contact URL required by Wikimedia UA policy (research/v2/W3-names.md;
# research/sources.md: generic client name + repo contact, no personal email).
USER_AGENT = "popindex/0.2 (+https://github.com/ayobamiu; alias-table build)"

WIKIDATA_API = "https://www.wikidata.org/w/api.php"
WIKIPEDIA_API_TEMPLATE = "https://{lang}.wikipedia.org/w/api.php"

# Same fixed top-10 language list as the v1 wikipedia source
# (scripts/refresh_wikipedia.py::TOP_LANGS): redirects are fetched for the
# intersection of each person's sitelinks with this list.
TOP_LANGS = ["en", "es", "de", "fr", "ru", "it", "ja", "pt", "zh", "pl"]

# Handle properties (external-id) fetched from claims. Stable IDs per the
# research: X numeric ID (P6552 qualifier on P2002), YouTube channel ID
# (P2397 itself), Bluesky DID (resolved from the handle, best effort).
HANDLE_PROPERTIES = {
    "P2002": "X username",
    "P2003": "Instagram username",
    "P2397": "YouTube channel ID",
    "P11245": "YouTube handle",
    "P7085": "TikTok username",
    "P12361": "Bluesky handle",
}
X_NUMERIC_ID_QUALIFIER = "P6552"
NICKNAME_PROPERTY = "P1449"
PSEUDONYM_PROPERTY = "P742"
CLAIM_PROPERTIES = (
    [NICKNAME_PROPERTY, PSEUDONYM_PROPERTY] + sorted(HANDLE_PROPERTIES)
)

ENTITY_BATCH = 50  # wbgetentities max 50 IDs per call
TITLE_BATCH = 50  # max titles per MediaWiki query call

KINDS = ("label", "alias", "redirect", "nickname", "pseudonym", "handle")
SOURCES = (
    "wikidata-label",
    "wikidata-alias",
    "wikidata-nickname",
    "wikidata-pseudonym",
    "redirect",
    "handle",
)

COLUMNS = [
    "qid",
    "resolved_qid",
    "alias",
    "alias_fold",
    "kind",
    "lang",
    "source",
    "source_detail",
    "stable_id",
    "source_url",
    "retrieved",
    "lastrevid",
    "ambiguity_universe",
    "ambiguity_global",
    "enwiki_disambiguation",
]

# Letters with no NFKD decomposition, folded the same way v1 does
# (scripts/refresh_gdelt.py::_EXTRA_FOLD).
_EXTRA_FOLD = str.maketrans({
    "ı": "i", "ł": "l", "ø": "o", "ð": "d", "þ": "th", "đ": "d",
    "ß": "ss", "æ": "ae", "œ": "oe", "ŋ": "n", "ħ": "h",
})

MIN_REQUEST_INTERVAL = 0.4  # 200 req/min ceiling for identified clients
MAX_RETRIES = 6

_last_request_at = 0.0


def cache_root() -> Path:
    """Raw-response cache dir (gitignored, resumable)."""
    override = os.environ.get("POPINDEX_ALIASES_CACHE") or os.environ.get("POPINDEX_CACHE")
    if override:
        return Path(override) / "aliases-raw"
    return DEFAULT_CACHE


def fold_alias(s: str) -> str:
    """Lowercase + strip diacritics, exactly like v1's GDELT fold."""
    s = s.lower().translate(_EXTRA_FOLD)
    return "".join(
        c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)
    )


def clean_alias(s: str) -> str:
    """NFC, collapse inner whitespace, strip. Empty string if blank."""
    return " ".join(unicodedata.normalize("NFC", s).split())


def _polite_get(url: str, timeout: int = 60) -> tuple[int, bytes]:
    """GET with rate limiting, Retry-After honoring, retries. (status, body)."""
    global _last_request_at
    backoff = 15.0
    for attempt in range(MAX_RETRIES):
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
            if e.code in (400, 404):
                return e.code, b""
            if e.code == 429 or 500 <= e.code < 600:
                try:
                    wait_s = float(e.headers.get("Retry-After", backoff))
                except (TypeError, ValueError):
                    wait_s = backoff
                wait_s = min(max(wait_s, backoff), 600.0)
                print(
                    f"  HTTP {e.code} for {url[:100]}...; backing off "
                    f"{wait_s:.0f}s (attempt {attempt + 1})",
                    flush=True,
                )
                time.sleep(wait_s)
                backoff = min(max(wait_s * 2, backoff * 2), 600.0)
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
    """'enwiki' -> 'en'; None for non-Wikipedias (mirrors refresh_wikipedia)."""
    skip = {
        "commonswiki", "specieswiki", "metawiki", "wikidatawiki",
        "mediawikiwiki", "sourceswiki",
    }
    if not key.endswith("wiki") or key in skip:
        return None
    stem = key[: -len("wiki")]
    if not stem or not all(c.islower() or c == "_" for c in stem):
        return None
    return stem.replace("_", "-")


# ---------------------------------------------------------------------------
# Entity fetch (labels, aliases, nickname/pseudonym/handle claims, sitelinks)
# ---------------------------------------------------------------------------

def _entity_cache_path(qid: str) -> Path:
    return cache_root() / "entities" / f"{qid}.json"


def _trim_claims(claims: dict) -> dict:
    """Keep only the properties the alias table uses, with stable-ID data."""
    out: dict = {}
    for prop in CLAIM_PROPERTIES:
        statements = claims.get(prop, [])
        kept = []
        for st in statements:
            if st.get("rank") == "deprecated":
                continue  # explicitly disavowed; not a name people use
            mainsnak = st.get("mainsnak", {})
            if mainsnak.get("snaktype") != "value":
                continue
            value = (mainsnak.get("datavalue") or {}).get("value")
            if value is None:
                continue
            entry: dict = {"value": value}
            if prop == "P2002":
                quals = (st.get("qualifiers") or {}).get(X_NUMERIC_ID_QUALIFIER, [])
                qval = (quals[0].get("datavalue") or {}).get("value") if quals else None
                if qval:
                    entry["numeric_id"] = qval
            refs = st.get("references") or []
            entry["n_references"] = len(refs)
            kept.append(entry)
        if kept:
            out[prop] = kept
    return out


def fetch_entities(qids: list[str]) -> dict[str, dict]:
    """Requested-QID -> cached entity record. Resumable per QID on disk."""
    cache_dir = cache_root() / "entities"
    cache_dir.mkdir(parents=True, exist_ok=True)
    out: dict[str, dict] = {}
    missing = []
    for qid in qids:
        cache = _entity_cache_path(qid)
        if cache.exists():
            out[qid] = json.loads(cache.read_text(encoding="utf-8"))
        else:
            missing.append(qid)
    for i in range(0, len(missing), ENTITY_BATCH):
        batch = missing[i : i + ENTITY_BATCH]
        params = urllib.parse.urlencode({
            "action": "wbgetentities",
            "ids": "|".join(batch),
            # NB: `info` carries lastrevid (an explicit props list replaces
            # the defaults, so it must be named to be returned).
            "props": "info|labels|aliases|claims|sitelinks",
            "format": "json",
            "formatversion": "2",
        })
        url = f"{WIKIDATA_API}?{params}"
        status, body = _polite_get(url)
        if status != 200:
            raise RuntimeError(f"Wikidata returned HTTP {status}")
        payload = json.loads(body)
        entities = payload.get("entities", {})
        for qid in batch:
            entity = entities.get(qid, {})
            record = {
                "requested_qid": qid,
                "resolved_qid": entity.get("id", qid),
                "retrieved": date.today().isoformat(),
                "url": url,
                "lastrevid": entity.get("lastrevid", ""),
                "labels": entity.get("labels", {}),
                "aliases": entity.get("aliases", {}),
                "claims": _trim_claims(entity.get("claims", {})),
                "sitelinks": entity.get("sitelinks", {}),
            }
            _entity_cache_path(qid).write_text(
                json.dumps(record, ensure_ascii=False, sort_keys=True),
                encoding="utf-8",
            )
            out[qid] = record
        print(f"entities: {min(i + ENTITY_BATCH, len(missing))}/{len(missing)}",
              flush=True)
    return out


# ---------------------------------------------------------------------------
# Redirect fetch (main-namespace, no fragment)
# ---------------------------------------------------------------------------

def _redirect_cache_path(lang: str, title: str) -> Path:
    safe = urllib.parse.quote(title.replace(" ", "_"), safe="")
    return cache_root() / "redirects" / f"{lang}__{safe}.json"


def is_usable_redirect(title: str, fragment: str | None, ns: int) -> bool:
    """Main-namespace redirects without a section fragment only (research)."""
    return ns == 0 and not fragment and bool(clean_alias(title))


def fetch_redirects(pairs: list[tuple[str, str]]) -> dict[tuple[str, str], list[str]]:
    """(lang, title) -> usable redirect titles. Resumable per title on disk."""
    cache_dir = cache_root() / "redirects"
    cache_dir.mkdir(parents=True, exist_ok=True)
    out: dict[tuple[str, str], list[str]] = {}
    missing: list[tuple[str, str]] = []
    for pair in pairs:
        cache = _redirect_cache_path(*pair)
        if cache.exists():
            out[pair] = json.loads(cache.read_text(encoding="utf-8"))["redirects"]
        else:
            missing.append(pair)
    by_lang: dict[str, list[str]] = {}
    for lang, title in missing:
        by_lang.setdefault(lang, []).append(title)
    done = 0
    for lang, titles in sorted(by_lang.items()):
        api = WIKIPEDIA_API_TEMPLATE.format(lang=lang)
        for i in range(0, len(titles), TITLE_BATCH):
            batch = titles[i : i + TITLE_BATCH]
            params = urllib.parse.urlencode({
                "action": "query",
                "prop": "redirects",
                "rdlimit": "max",
                "rdnamespace": "0",
                "rdprop": "title|fragment",
                "titles": "|".join(batch),
                "format": "json",
                "formatversion": "2",
            })
            url = f"{api}?{params}"
            status, body = _polite_get(url)
            if status != 200:
                raise RuntimeError(f"{lang}.wikipedia returned HTTP {status}")
            pages = json.loads(body).get("query", {}).get("pages", [])
            by_title = {p.get("title"): p for p in pages}
            for title in batch:
                page = by_title.get(title) or by_title.get(title.replace("_", " "))
                redirects = []
                if page:
                    for rd in page.get("redirects", []):
                        if is_usable_redirect(
                            rd.get("title", ""),
                            rd.get("fragment"),
                            0,
                        ):
                            redirects.append(rd["title"])
                _redirect_cache_path(lang, title).write_text(
                    json.dumps(
                        {"lang": lang, "title": title, "redirects": redirects,
                         "retrieved": date.today().isoformat(), "url": url},
                        ensure_ascii=False, sort_keys=True,
                    ),
                    encoding="utf-8",
                )
                out[(lang, title)] = redirects
            done += len(batch)
            print(f"redirects: {done}/{len(missing)}", flush=True)
    return out


# ---------------------------------------------------------------------------
# Ambiguity: global inlabel counts + enwiki disambiguation flags
# ---------------------------------------------------------------------------

def _inlabel_cache_path(alias: str) -> Path:
    digest = hashlib.sha1(fold_alias(alias).encode("utf-8")).hexdigest()
    return cache_root() / "inlabel" / f"{digest}.json"


def fetch_inlabel(alias: str) -> int | None:
    """CirrusSearch inlabel:"X"@en totalHits (upper bound). Cached. None if unusable."""
    cache = _inlabel_cache_path(alias)
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))["hits"]
    cleaned = clean_alias(alias)
    if not cleaned or len(cleaned) > 200:
        return None
    query = 'inlabel:"%s"@en' % cleaned.replace('"', '\\"')
    params = urllib.parse.urlencode({
        "action": "query",
        "list": "search",
        "srsearch": query,
        "srnamespace": "0",
        "srlimit": "1",
        "format": "json",
        "formatversion": "2",
    })
    url = f"{WIKIDATA_API}?{params}"
    status, body = _polite_get(url)
    if status != 200 or not body:
        return None
    try:
        hits = json.loads(body)["query"]["searchinfo"]["totalhits"]
    except (KeyError, ValueError):
        return None
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(
        json.dumps({"alias": cleaned, "hits": hits,
                    "retrieved": date.today().isoformat(), "url": url},
                   ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )
    return hits


def _pageprop_cache_path(title: str) -> Path:
    safe = urllib.parse.quote(title.replace(" ", "_"), safe="")
    return cache_root() / "pageprops" / f"en__{safe}.json"


def fetch_disambiguation(titles: list[str]) -> dict[str, bool | None]:
    """title -> True/False/None (disambiguation page? / missing or not). Batched."""
    cache_dir = cache_root() / "pageprops"
    cache_dir.mkdir(parents=True, exist_ok=True)
    out: dict[str, bool | None] = {}
    missing = []
    for title in titles:
        cache = _pageprop_cache_path(title)
        if cache.exists():
            out[title] = json.loads(cache.read_text(encoding="utf-8"))["disambiguation"]
        else:
            missing.append(title)
    api = WIKIPEDIA_API_TEMPLATE.format(lang="en")
    for i in range(0, len(missing), TITLE_BATCH):
        batch = missing[i : i + TITLE_BATCH]
        params = urllib.parse.urlencode({
            "action": "query",
            "prop": "pageprops",
            "ppprop": "disambiguation",
            "titles": "|".join(batch),
            "format": "json",
            "formatversion": "2",
        })
        url = f"{api}?{params}"
        status, body = _polite_get(url)
        if status != 200:
            raise RuntimeError(f"en.wikipedia pageprops returned HTTP {status}")
        pages = json.loads(body).get("query", {}).get("pages", [])
        by_title = {p.get("title"): p for p in pages}
        for title in batch:
            page = by_title.get(title) or by_title.get(title.replace("_", " "))
            value: bool | None = None
            if page and not page.get("missing"):
                value = "disambiguation" in (page.get("pageprops") or {})
            _pageprop_cache_path(title).write_text(
                json.dumps({"title": title, "disambiguation": value,
                            "retrieved": date.today().isoformat(), "url": url},
                           ensure_ascii=False, sort_keys=True),
                encoding="utf-8",
            )
            out[title] = value
        print(f"pageprops: {min(i + TITLE_BATCH, len(missing))}/{len(missing)}",
              flush=True)
    return out


# ---------------------------------------------------------------------------
# Bluesky DID resolution (stable ID for handles, best effort)
# ---------------------------------------------------------------------------

def _did_cache_path(handle: str) -> Path:
    safe = urllib.parse.quote(handle, safe="")
    return cache_root() / "did" / f"{safe}.json"


def resolve_bluesky_did(handle: str) -> str:
    """Resolve a Bluesky handle to its DID via .well-known. "" on failure."""
    cache = _did_cache_path(handle)
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8")).get("did", "")
    did = ""
    url = f"https://{handle}/.well-known/atproto-did"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status == 200:
                text = resp.read().decode("utf-8", "replace").strip()
                if text.startswith("did:"):
                    did = text.split()[0]
    except Exception:  # noqa: BLE001 - best effort; handle row keeps no stable ID
        did = ""
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(
        json.dumps({"handle": handle, "did": did,
                    "retrieved": date.today().isoformat(), "url": url},
                   ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )
    return did


# ---------------------------------------------------------------------------
# Row building (pure: no network, fully offline-testable)
# ---------------------------------------------------------------------------

def _claim_values(record: dict, prop: str) -> list[dict]:
    return (record.get("claims") or {}).get(prop, [])


def build_rows(
    record: dict,
    redirects: dict[str, list[str]] | None = None,
    *,
    bluesky_dids: dict[str, str] | None = None,
) -> list[dict]:
    """Alias rows for one entity record. ``redirects`` maps lang -> titles."""
    qid = record["requested_qid"]
    resolved = record.get("resolved_qid", qid)
    retrieved = record.get("retrieved", "")
    lastrevid = record.get("lastrevid", "")
    entity_url = f"https://www.wikidata.org/wiki/{resolved}"
    rows: list[dict] = []

    def add(alias: str, kind: str, lang: str, source: str,
            source_detail: str = "", stable_id: str = "",
            url: str = entity_url) -> None:
        cleaned = clean_alias(alias)
        if not cleaned:
            return
        rows.append({
            "qid": qid,
            "resolved_qid": resolved,
            "alias": cleaned,
            "alias_fold": fold_alias(cleaned),
            "kind": kind,
            "lang": lang,
            "source": source,
            "source_detail": source_detail,
            "stable_id": stable_id,
            "source_url": url,
            "retrieved": retrieved,
            "lastrevid": lastrevid,
            "ambiguity_universe": "",
            "ambiguity_global": "",
            "enwiki_disambiguation": "",
        })

    for lang, label in sorted((record.get("labels") or {}).items()):
        value = label.get("value", "") if isinstance(label, dict) else ""
        add(value, "label", lang, "wikidata-label")
    for lang, aliases in sorted((record.get("aliases") or {}).items()):
        for entry in aliases or []:
            value = entry.get("value", "") if isinstance(entry, dict) else ""
            add(value, "alias", lang, "wikidata-alias")
    for entry in _claim_values(record, NICKNAME_PROPERTY):
        value = entry.get("value") or {}
        add(value.get("text", ""), "nickname",
            value.get("language", ""), "wikidata-nickname",
            source_detail=NICKNAME_PROPERTY)
    for entry in _claim_values(record, PSEUDONYM_PROPERTY):
        value = entry.get("value") or ""
        if isinstance(value, dict):  # defensive: expect a plain string
            value = value.get("text", "")
        add(value, "pseudonym", "zxx", "wikidata-pseudonym",
            source_detail=PSEUDONYM_PROPERTY)
    for prop in sorted(HANDLE_PROPERTIES):
        for entry in _claim_values(record, prop):
            value = entry.get("value") or ""
            if isinstance(value, dict):
                value = value.get("text", "")
            stable_id = ""
            if prop == "P2002" and entry.get("numeric_id"):
                stable_id = str(entry["numeric_id"])
            elif prop == "P2397":
                stable_id = value  # channel IDs are the stable YouTube key
            elif prop == "P12361" and bluesky_dids:
                stable_id = bluesky_dids.get(value, "")
            add(value, "handle", "zxx", "handle", source_detail=prop,
                stable_id=stable_id)
    for lang, titles in sorted((redirects or {}).items()):
        for title in titles:
            url = "https://{}.wikipedia.org/wiki/{}".format(
                lang, urllib.parse.quote(title.replace(" ", "_"), safe=""))
            add(title, "redirect", lang, "redirect",
                source_detail=f"{lang}wiki", url=url)

    # Collapse exact duplicate rows (same string twice in one language).
    seen: set[tuple] = set()
    unique: list[dict] = []
    for row in rows:
        key = (row["qid"], row["alias"], row["kind"], row["lang"],
               row["source"], row["source_detail"])
        if key not in seen:
            seen.add(key)
            unique.append(row)
    return unique


def compute_universe_counts(rows: list[dict]) -> dict[str, int]:
    """Folded alias -> number of distinct universe QIDs carrying it."""
    holders: dict[str, set[str]] = {}
    for row in rows:
        holders.setdefault(row["alias_fold"], set()).add(row["qid"])
    return {alias: len(qids) for alias, qids in holders.items()}


def attach_universe_counts(rows: list[dict]) -> dict[str, int]:
    """Fill ambiguity_universe on every row. Returns the counts map."""
    counts = compute_universe_counts(rows)
    for row in rows:
        row["ambiguity_universe"] = counts[row["alias_fold"]]
    return counts


# ---------------------------------------------------------------------------
# Table IO
# ---------------------------------------------------------------------------

def write_table(rows: list[dict], table_path: Path, meta: dict,
               meta_path: Path) -> None:
    """Write rows (sorted for determinism) plus the meta sidecar."""
    ordered = sorted(
        rows,
        key=lambda r: (r["qid"], r["alias_fold"], r["kind"], r["lang"],
                       r["source"], r["source_detail"], r["alias"]),
    )
    table_path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(table_path, "wt", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for row in ordered:
            w.writerow({c: row.get(c, "") for c in COLUMNS})
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
                         encoding="utf-8")


def load_table(table_path: Path = TABLE_PATH) -> list[dict]:
    """Read the committed table (offline)."""
    with gzip.open(table_path, "rt", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))
