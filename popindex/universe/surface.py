"""Optional live surface signals for universe growth and the miss audit.

Used by the daily W1 step when not ``offline``. Failures are soft: the update
continues with seed membership and any previously recorded surfaced files.
Tests inject ``surfaced_humans`` / ``gdelt_names`` and never hit the network.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path
from typing import Callable

Fetcher = Callable[..., bytes]

UA = "popindex/0.2 (W1 open-universe daily update; +https://github.com/local/popularity-index)"
QLEVER = "https://qlever.dev/api/wikidata"
TOP_URL = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/top/"
    "{wiki}.wikipedia/all-access/{y}/{m:02d}/{d:02d}"
)
GKG_URL = "https://data.gdeltproject.org/gdeltv2/{stamp}.gkg.csv.zip"
DEFAULT_WIKIS = ("en de fr es ja ru zh pt it ar fa hi id tr ko sw ha yo bn vi pl uk he th").split()
GKG_HOURS = tuple(range(0, 24, 2))
SPARQL_PREFIXES = (
    "PREFIX wd: <http://www.wikidata.org/entity/> PREFIX wdt: <http://www.wikidata.org/prop/direct/> "
    "PREFIX schema: <http://schema.org/> PREFIX wikibase: <http://wikiba.se/ontology#> "
    "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> "
)


def http_fetch(url: str, data: bytes | None = None, accept: str = "application/json") -> bytes:
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": accept})
    last: Exception | None = None
    for attempt in range(4):
        time.sleep(0.2)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            try:
                e.read()
            finally:
                e.close()
            if e.code == 404:
                raise FileNotFoundError(url) from e
            last = e
            if e.code in (429, 503):
                retry = e.headers.get("Retry-After", "")
                time.sleep(int(retry) if retry.isdigit() else 5 * (attempt + 1))
                continue
        except Exception as e:
            last = e
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"fetch failed: {url}: {last}")


def sparql_population(fetcher: Fetcher = http_fetch) -> int:
    body = urllib.parse.urlencode(
        {
            "query": SPARQL_PREFIXES
            + "SELECT (COUNT(DISTINCT ?p) AS ?n) WHERE { ?p wdt:P31 wd:Q5 . "
            '?a schema:about ?p ; schema:isPartOf ?w . ?w wikibase:wikiGroup "wikipedia" }'
        }
    ).encode()
    raw = fetcher(QLEVER, data=body, accept="application/sparql-results+json")
    return int(json.loads(raw)["results"]["bindings"][0]["n"]["value"])


def cache_path(cache_dir: Path, day: date) -> Path:
    return Path(cache_dir) / "universe" / f"surface-{day.isoformat()}.json"


def load_cached_surface(cache_dir: Path | None, day: date) -> dict | None:
    if cache_dir is None:
        return None
    path = cache_path(cache_dir, day)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_cached_surface(cache_dir: Path, day: date, payload: dict) -> Path:
    path = cache_path(cache_dir, day)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def fetch_surface_signals(
    day: date,
    *,
    fetcher: Fetcher = http_fetch,
    wikis: tuple[str, ...] = tuple(DEFAULT_WIKIS),
    hours: tuple[int, ...] = GKG_HOURS,
) -> dict:
    """Return ``{humans: [[qid,name],...], gdelt_names: [[name,count],...], population: int|None}``.

    Humans come from Wikimedia daily top lists (rule D subset: they have a
    Wikipedia article by construction). GDELT names feed the miss audit only.
    """
    import io
    import zipfile
    from collections import Counter

    views: Counter[str] = Counter()
    titles: dict[str, str] = {}
    for w in wikis:
        try:
            url = TOP_URL.format(wiki=w, y=day.year, m=day.month, d=day.day)
            arts = json.loads(fetcher(url))["items"][0]["articles"]
        except (FileNotFoundError, KeyError, IndexError, ValueError, RuntimeError):
            continue
        page_titles = [a["article"].replace("_", " ") for a in arts]
        # pageprops in chunks of 50
        qmap: dict[str, str] = {}
        for i in range(0, len(page_titles), 50):
            chunk = page_titles[i : i + 50]
            body = urllib.parse.urlencode(
                {
                    "action": "query",
                    "prop": "pageprops",
                    "ppprop": "wikibase_item",
                    "redirects": 1,
                    "format": "json",
                    "titles": "|".join(chunk),
                }
            ).encode()
            try:
                r = json.loads(
                    fetcher(f"https://{w}.wikipedia.org/w/api.php", data=body)
                ).get("query", {})
            except (FileNotFoundError, RuntimeError, ValueError):
                continue
            back = {n["to"]: n["from"] for n in r.get("normalized", [])}
            redirected = {n["to"]: n["from"] for n in r.get("redirects", [])}
            for pg in r.get("pages", {}).values():
                q = pg.get("pageprops", {}).get("wikibase_item")
                if not q:
                    continue
                t = pg["title"]
                t = redirected.get(t, t)
                qmap[back.get(t, t)] = q
        for a, t in zip(arts, page_titles):
            q = qmap.get(t)
            if q:
                views[q] += int(a["views"])
                titles.setdefault(q, t)

    humans: list[list[str]] = []
    if views:
        qs = sorted(views)
        labels: dict[str, str] = {}
        for i in range(0, len(qs), 1500):
            vals = " ".join("wd:" + q for q in qs[i : i + 1500])
            body = urllib.parse.urlencode(
                {
                    "query": SPARQL_PREFIXES
                    + "SELECT ?p ?label WHERE { VALUES ?p { "
                    + vals
                    + " } ?p wdt:P31 wd:Q5 . "
                    'OPTIONAL { ?p rdfs:label ?label . FILTER(LANG(?label) = "en") } }'
                }
            ).encode()
            try:
                rows = json.loads(
                    fetcher(QLEVER, data=body, accept="application/sparql-results+json")
                )["results"]["bindings"]
            except (FileNotFoundError, RuntimeError, ValueError, KeyError):
                rows = []
            for b in rows:
                q = b["p"]["value"].rsplit("/", 1)[1]
                labels[q] = b.get("label", {}).get("value", "") or titles.get(q, q)
        humans = [[q, labels[q]] for q in labels]

    articles: Counter[str] = Counter()
    for h in hours:
        stamp = f"{day:%Y%m%d}{h:02d}0000"
        try:
            raw = fetcher(GKG_URL.format(stamp=stamp), accept="application/zip")
        except (FileNotFoundError, RuntimeError):
            continue
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for member in z.namelist():
                with z.open(member) as f:
                    for line in io.TextIOWrapper(f, encoding="utf-8", errors="replace"):
                        cols = line.rstrip("\n").split("\t")
                        if len(cols) <= 11:
                            continue
                        for n in cols[11].split(";"):
                            n = n.strip().lower()
                            if n:
                                articles[n] += 1
    gdelt_names = [[n, c] for n, c in articles.most_common()]

    population = None
    try:
        population = sparql_population(fetcher)
    except (FileNotFoundError, RuntimeError, ValueError, KeyError, IndexError):
        population = None

    return {"humans": humans, "gdelt_names": gdelt_names, "population": population}
