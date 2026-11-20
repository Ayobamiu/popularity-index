"""W1 discovery prototype: list candidate people per open-universe entry rule.

RESEARCH DATA ONLY. Nothing here is imported by scoring (`popindex.index`),
the reference universe (`data/reference/people.csv`), the sources or the daily
update. It lists who *would* enter the universe under each entry rule studied
in research/v2/w1-universe.md, with a count per candidate, so the owner can
compare the rules before deciding (ROADMAP-v2 W1 decision gate).

Rules (one function each, see `RULES`):

- ``wiki-top``        rule (a), Wikipedia part: humans (Wikidata P31=Q5) among
                      the Wikimedia Pageviews daily top-1000 articles of a set
                      of Wikipedia editions. count = views summed over editions.
- ``gdelt-persons``   rule (a), news part: person-name strings in GDELT GKG
                      V1PERSONS for a sample of 15-minute files of the day.
                      Names are unresolved (no QID; W3 resolves names).
                      count = number of articles naming the person.
- ``wikidata-humans`` rule (b): Wikidata humans with >=1 Wikipedia sitelink.
                      The full population (about 4.85M) is counted by SPARQL;
                      the CSV holds a sample (the top-N by sitelinks).
                      count = number of Wikimedia sitelinks.

Every rule takes an injectable ``fetcher(url, data=None) -> bytes`` so tests
run offline on recorded fixtures (tests/fixtures/discovery/).
"""

from __future__ import annotations

import csv
import io
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable

Fetcher = Callable[..., bytes]

UA = "popindex-research/0.2 (W1 discovery prototype; research data only)"
QLEVER = "https://qlever.dev/api/wikidata"
TOP_URL = "https://wikimedia.org/api/rest_v1/metrics/pageviews/top/{wiki}.wikipedia/all-access/{y}/{m:02d}/{d:02d}"
GKG_URL = "https://data.gdeltproject.org/gdeltv2/{stamp}.gkg.csv.zip"

# The 24 editions measured in research/v2/w1-universe.md (rule (a) table).
DEFAULT_WIKIS = ("en de fr es ja ru zh pt it ar fa hi id tr ko sw ha yo bn vi pl uk he th").split()
# One GKG file every two hours (1/8 of the day), as in the W1 research sample.
DEFAULT_GKG_HOURS = tuple(range(0, 24, 2))
GKG_MIN_ARTICLES = 2  # names in fewer articles are counted but not written (CSV size)
WIKIDATA_SAMPLE = 1000

COLUMNS = ("qid", "name", "rule", "count")
SPARQL_PREFIXES = (
    "PREFIX wd: <http://www.wikidata.org/entity/> PREFIX wdt: <http://www.wikidata.org/prop/direct/> "
    "PREFIX schema: <http://schema.org/> PREFIX wikibase: <http://wikiba.se/ontology#> "
    "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> "
)


@dataclass(frozen=True)
class Candidate:
    qid: str  # Wikidata QID, or "" when the rule yields unresolved names
    name: str
    rule: str
    count: int


@dataclass
class Discovery:
    rule: str
    day: date
    candidates: list[Candidate]
    population: int  # how many people the rule admits (>= len(candidates) when sampled)
    notes: dict = field(default_factory=dict)


def http_fetch(url: str, data: bytes | None = None, accept: str = "application/json") -> bytes:
    """Live fetcher (urllib) with a descriptive User-Agent and a few retries."""
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": accept})
    last: Exception | None = None
    for attempt in range(6):
        time.sleep(0.25)  # politeness throttle between live requests
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            # Always drain/close the error body so sockets do not sit in CLOSE_WAIT.
            try:
                e.read()
            finally:
                e.close()
            if e.code == 404:
                raise FileNotFoundError(url) from e
            last = e
            if e.code in (429, 503):  # rate limited / unavailable: honour Retry-After
                retry = e.headers.get("Retry-After", "")
                time.sleep(int(retry) if retry.isdigit() else 10 * (attempt + 1))
                continue
        except Exception as e:  # network hiccup: back off and retry
            last = e
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"fetch failed: {url}: {last}")


def _sparql(query: str, fetcher: Fetcher) -> list[dict]:
    body = urllib.parse.urlencode({"query": SPARQL_PREFIXES + query}).encode()
    raw = fetcher(QLEVER, data=body, accept="application/sparql-results+json")
    return json.loads(raw)["results"]["bindings"]


def _qid(uri: str) -> str:
    return uri.rsplit("/", 1)[1]


# ---------------------------------------------------------------- rule (a): wiki-top


def _top_list(wiki: str, day: date, fetcher: Fetcher) -> list[dict]:
    url = TOP_URL.format(wiki=wiki, y=day.year, m=day.month, d=day.day)
    return json.loads(fetcher(url))["items"][0]["articles"]


def _titles_to_qids(wiki: str, titles: list[str], fetcher: Fetcher) -> dict[str, str]:
    out: dict[str, str] = {}
    for i in range(0, len(titles), 50):
        chunk = titles[i : i + 50]
        body = urllib.parse.urlencode(
            {"action": "query", "prop": "pageprops", "ppprop": "wikibase_item", "redirects": 1,
             "format": "json", "titles": "|".join(chunk)}
        ).encode()
        r = json.loads(fetcher(f"https://{wiki}.wikipedia.org/w/api.php", data=body)).get("query", {})
        back = {n["to"]: n["from"] for n in r.get("normalized", [])}
        redirected = {n["to"]: n["from"] for n in r.get("redirects", [])}
        for pg in r.get("pages", {}).values():
            q = pg.get("pageprops", {}).get("wikibase_item")
            if not q:
                continue
            t = pg["title"]
            t = redirected.get(t, t)
            out[back.get(t, t)] = q
    return out


def _humans(qids: list[str], fetcher: Fetcher) -> dict[str, str]:
    """{qid: English label or ''} for the QIDs that are humans (P31=Q5)."""
    res: dict[str, str] = {}
    qs = sorted(set(qids))
    for i in range(0, len(qs), 1500):
        vals = " ".join("wd:" + q for q in qs[i : i + 1500])
        rows = _sparql(
            "SELECT ?p ?label WHERE { VALUES ?p { " + vals + " } ?p wdt:P31 wd:Q5 . "
            'OPTIONAL { ?p rdfs:label ?label . FILTER(LANG(?label) = "en") } }',
            fetcher,
        )
        for b in rows:
            q = _qid(b["p"]["value"])
            res[q] = res.get(q) or b.get("label", {}).get("value", "")
    return res


def wiki_top(day: date, fetcher: Fetcher = http_fetch, wikis: tuple[str, ...] = tuple(DEFAULT_WIKIS)) -> Discovery:
    """Rule (a), Wikipedia: humans on any listed edition's daily top-1000 list."""
    views: Counter[str] = Counter()
    first_title: dict[str, str] = {}
    per_wiki: dict[str, dict] = {}
    skipped: list[str] = []
    wiki_qids: dict[str, set[str]] = {}
    for w in wikis:
        try:
            arts = _top_list(w, day, fetcher)
        except FileNotFoundError:
            skipped.append(w)  # Wikimedia lags per wiki; a missing list is skipped, not zero
            continue
        titles = [a["article"].replace("_", " ") for a in arts]
        m = _titles_to_qids(w, titles, fetcher)
        qs = set()
        for a, t in zip(arts, titles):
            q = m.get(t)
            if q:
                views[q] += int(a["views"])
                first_title.setdefault(q, t)
                qs.add(q)
        wiki_qids[w] = qs
        per_wiki[w] = {"articles": len(arts), "views_last_listed": int(arts[-1]["views"]) if arts else 0}
    labels = _humans(list(views), fetcher)
    for w, qs in wiki_qids.items():
        per_wiki[w]["humans"] = sum(1 for q in qs if q in labels)
    cands = [Candidate(q, labels[q] or first_title[q], "wiki-top", views[q]) for q in labels]
    return Discovery("wiki-top", day, _sorted(cands), len(cands), {"per_wiki": per_wiki, "skipped_wikis": skipped})


# ---------------------------------------------------------------- rule (a): gdelt-persons


def gdelt_persons(
    day: date,
    fetcher: Fetcher = http_fetch,
    hours: tuple[int, ...] = DEFAULT_GKG_HOURS,
    min_articles: int = GKG_MIN_ARTICLES,
) -> Discovery:
    """Rule (a), news: distinct V1PERSONS names (lower-cased) in sampled GKG files."""
    articles: Counter[str] = Counter()
    n_articles = 0
    files, missing = 0, []
    for h in hours:
        stamp = f"{day:%Y%m%d}{h:02d}0000"
        try:
            raw = fetcher(GKG_URL.format(stamp=stamp), accept="application/zip")
        except FileNotFoundError:
            missing.append(stamp)
            continue
        files += 1
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for member in z.namelist():
                with z.open(member) as f:
                    for line in io.TextIOWrapper(f, encoding="utf-8", errors="replace"):
                        cols = line.rstrip("\n").split("\t")
                        if len(cols) <= 11:
                            continue
                        n_articles += 1
                        names = {n.strip().lower() for n in cols[11].split(";") if n.strip()}
                        articles.update(names)
    cands = [Candidate("", n, "gdelt-persons", c) for n, c in articles.items() if c >= min_articles]
    notes = {"files": files, "missing_files": missing, "articles": n_articles,
             "distinct_names": len(articles), "min_articles_written": min_articles}
    return Discovery("gdelt-persons", day, _sorted(cands), len(articles), notes)


# ---------------------------------------------------------------- rule (b): wikidata-humans


def wikidata_humans(day: date, fetcher: Fetcher = http_fetch, sample: int = WIKIDATA_SAMPLE) -> Discovery:
    """Rule (b): Wikidata humans with >=1 Wikipedia sitelink (count + top-`sample` by sitelinks).

    Wikidata has no per-day history on the SPARQL endpoint, so `day` is the
    retrieval label only: the count is the state of the endpoint when run.
    """
    total = int(
        _sparql(
            "SELECT (COUNT(DISTINCT ?p) AS ?n) WHERE { ?p wdt:P31 wd:Q5 . "
            '?a schema:about ?p ; schema:isPartOf ?w . ?w wikibase:wikiGroup "wikipedia" }',
            fetcher,
        )[0]["n"]["value"]
    )
    rows = _sparql(
        "SELECT ?p ?s ?label WHERE { ?p wdt:P31 wd:Q5 ; wikibase:sitelinks ?s . "
        'OPTIONAL { ?p rdfs:label ?label . FILTER(LANG(?label) = "en") } } '
        f"ORDER BY DESC(?s) LIMIT {int(sample)}",
        fetcher,
    )
    seen: dict[str, Candidate] = {}
    for b in rows:
        q = _qid(b["p"]["value"])
        if q not in seen:
            seen[q] = Candidate(q, b.get("label", {}).get("value", q), "wikidata-humans", int(b["s"]["value"]))
    notes = {"population": total, "sample": "top by sitelinks", "sample_size": len(seen)}
    return Discovery("wikidata-humans", day, _sorted(list(seen.values())), total, notes)


# ---------------------------------------------------------------- registry, output, CLI

RULES: dict[str, Callable[..., Discovery]] = {
    "wiki-top": wiki_top,
    "gdelt-persons": gdelt_persons,
    "wikidata-humans": wikidata_humans,
}


def _sorted(cands: list[Candidate]) -> list[Candidate]:
    return sorted(cands, key=lambda c: (-c.count, c.qid, c.name))


def write_csv(result: Discovery, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"discovery-{result.rule}-{result.day.isoformat()}.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(COLUMNS)
        for c in result.candidates:
            w.writerow([c.qid, c.name, c.rule, c.count])
    return path


def summary_line(result: Discovery) -> str:
    return (f"{result.rule}\t{result.day.isoformat()}\tcandidates_written={len(result.candidates)}"
            f"\tpopulation={result.population}\tnotes={json.dumps(result.notes, sort_keys=True)}")


def run_cli(rule: str, day: str, out_dir: Path, fetcher: Fetcher | None = None, echo=print) -> int:
    rules = list(RULES) if rule == "all" else [rule]
    if any(r not in RULES for r in rules):
        echo(f"unknown rule {rule!r}; choose from: {', '.join(RULES)} or all")
        return 2
    d = date.fromisoformat(day)
    fetcher = fetcher or http_fetch
    for r in rules:
        result = RULES[r](d, fetcher=fetcher)
        path = write_csv(result, out_dir)
        echo(summary_line(result))
        echo(f"wrote {path}")
    return 0


# ---------------------------------------------------------------- recorded fixtures


def request_key(url: str, data: bytes | None = None) -> str:
    """Stable file key for one request (URL + POST body), used by recorded fixtures."""
    import hashlib

    return hashlib.sha1(url.encode() + b"\0" + (data or b"")).hexdigest()[:16]


class RecordedFetcher:
    """Serve responses recorded in `fixture_dir/index.json`; an unrecorded request is a 404.

    index.json maps request_key -> {"url": ..., "file": ...}. Pass `record=fetcher`
    to fetch and save unknown requests instead (used by scripts/record_discovery_fixtures.py).
    """

    def __init__(self, fixture_dir: Path, record: Fetcher | None = None):
        self.dir = Path(fixture_dir)
        self.index_path = self.dir / "index.json"
        self.index = json.loads(self.index_path.read_text()) if self.index_path.exists() else {}
        self.record = record
        self.calls: list[str] = []

    def __call__(self, url: str, data: bytes | None = None, accept: str = "application/json") -> bytes:
        self.calls.append(url)
        k = request_key(url, data)
        if k in self.index:
            entry = self.index[k]
            if entry.get("status") == 404:
                raise FileNotFoundError(url)
            return (self.dir / entry["file"]).read_bytes()
        if self.record is None:
            raise FileNotFoundError(url)
        try:
            body = self.record(url, data=data, accept=accept)
        except FileNotFoundError:
            self.index[k] = {"url": url, "status": 404}
            self._save()
            raise
        ext = ".zip" if url.endswith(".zip") else ".json"
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / (k + ext)).write_bytes(body)
        self.index[k] = {"url": url, "file": k + ext}
        self._save()
        return body

    def _save(self) -> None:
        self.index_path.write_text(json.dumps(self.index, indent=1, sort_keys=True) + "\n")
