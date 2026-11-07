"""Collect YouGov UK fame % for the reference universe (ROADMAP-v2.md W7, metric M3).

One-off reference-data builder, same procedure as the v1 US file
(``data/reference/yougov.csv``) with the UK host:

* per person, try slug candidates (v1 US slug first, then the enwiki title,
  bracket-stripped title, name, ASCII-folded and punctuation-stripped variants);
* fetch ``https://yougov.co.uk/topics/entertainment/explore/public_figure/<Slug>``,
  which redirects to ``https://yougov.com/en-gb/topics/public_figure/<Slug>``;
* accept only pages whose embedded state says ``"namespace":"uk"`` and carries the
  ``/rating_data/scores/`` JSON with a ``fame`` value (real figures only, never
  estimated); record YouGov's entity name so the name match can be audited per row;
* read the "Data collection period" quarter label once from the UK ratings listing.

Writes ``data/reference/yougov_uk_raw.jsonl`` (every attempt, hit or miss) and
``data/reference/yougov_uk.csv`` (hits whose entity name matches). Polite: 1.5 s
between requests, generic research User-Agent.

Usage: ``uv run python scripts/fetch_yougov_uk.py`` (fetch), or ``... --from-raw``
to rebuild the CSV from the committed raw attempts without refetching.
"""

from __future__ import annotations

import csv
import json
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "data" / "reference"
UA = "popindex-research/0.2 (academic popularity-index research)"
PAGE = "https://yougov.co.uk/topics/entertainment/explore/public_figure/"
LISTING = "https://yougov.co.uk/ratings/entertainment/fame/people/all"
PAUSE = 1.5

# Known benign entity-name differences (YouGov label vs universe name), audited by hand.
NAME_ALIASES = {
    "Q56226": {"kim jong un"},  # Kim Jong-un
    "Q17293": {"dalai lama"},  # Tenzin Gyatso / 14th Dalai Lama
    "Q43274": {"king charles iii"},  # Charles III
}


def get(url: str, tries: int = 4) -> tuple[int | None, str, str]:
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=45) as r:
                return r.status, r.geturl(), r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return 404, url, ""
            time.sleep(5 * (i + 1))
        except Exception:
            time.sleep(3)
    return None, url, ""


def fold(x: str) -> str:
    return unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode()


def norm(x: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", fold(x).lower()).strip()


def slug_candidates(title: str, name: str) -> list[str]:
    base = re.sub(r"\s*\(.*\)$", "", title)
    raw = [title, base, name]
    c = [x.replace(" ", "_") for x in raw]
    c += [fold(x) for x in c]
    c += [fold(x).replace(".", "").replace("'", "") for x in c]
    c += [re.sub(r"[.\s]+", "_", fold(x)).strip("_") for x in raw]  # "A. R. Rahman" -> "A_R_Rahman"
    c += [fold(x).replace("-", "_").replace(" ", "_") for x in raw]  # "Bong Joon-ho" -> "Bong_Joon_ho"
    out: list[str] = []
    for x in c:
        if x and x not in out:
            out.append(x)
    return out


def fetch_person(slug: str) -> dict | None:
    st, final, h = get(PAGE + urllib.parse.quote(slug))
    if st != 200:
        return None
    m = re.search(r'"entity-[^"]*":\{"basicDetails":\{"name":"([^"]*)"', h)
    s = re.search(r'/rating_data/scores/":(\{[^}]*\})', h)
    ns = re.search(r'"namespace":"([a-z]+)"', h)
    if not m or not s or not ns or ns.group(1) != "uk":
        return None
    score = json.loads(s.group(1))
    if "fame" not in score:
        return None
    return {
        "slug": slug,
        "yougov_name": json.loads('"%s"' % m.group(1)),
        "source_url": final,
        "namespace": ns.group(1),
        "score": score,
    }


def quarter_label() -> str:
    st, final, h = get(LISTING)
    m = re.search(r"Data collection period:\s*([A-Za-z]+ quarter of \d{4})", h)
    return m.group(1) if m else "quarter label not found on listing page"


def main() -> None:
    today = date.today().isoformat()
    people = list(csv.DictReader((REF / "people.csv").open(encoding="utf-8")))
    us = {}
    for line in (REF / "yougov_raw.jsonl").open(encoding="utf-8"):
        d = json.loads(line)
        us[d["person_id"]] = d["slug"]
    period_q = quarter_label()
    time.sleep(PAUSE)
    raw_rows, csv_rows = [], []
    for p in people:
        cands = slug_candidates(p["enwiki_title"], p["name"])
        if p["person_id"] in us:
            s0 = us[p["person_id"]]
            cands = [s0] + [c for c in cands if c != s0]
        hit, tried = None, []
        for s in cands:
            tried.append(s)
            hit = fetch_person(s)
            time.sleep(PAUSE)
            if hit:
                break
        raw_rows.append({"person_id": p["person_id"], "name": p["name"], "tried": tried,
                         "hit": hit, "retrieved": today, "period_label": period_q})
        print("hit " if hit else "miss", p["person_id"], p["name"], hit and hit["yougov_name"], flush=True)
    with (REF / "yougov_uk_raw.jsonl").open("w", encoding="utf-8") as f:
        for r in raw_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    build_csv(people, raw_rows)


def name_ok(p: dict, hit: dict | None) -> bool:
    return bool(hit) and (
        norm(hit["yougov_name"]) == norm(p["name"])
        or norm(hit["yougov_name"]) == norm(re.sub(r"\s*\(.*\)$", "", p["enwiki_title"]))
        or norm(hit["yougov_name"]) in NAME_ALIASES.get(p["person_id"], set())
    )


def build_csv(people: list[dict], raw_rows: list[dict]) -> None:
    """Write yougov_uk.csv from raw attempts: only hits whose entity name matches."""
    by_id = {p["person_id"]: p for p in people}
    csv_rows = []
    for r in raw_rows:
        p, hit = by_id[r["person_id"]], r["hit"]
        if not hit:
            continue
        if not name_ok(p, hit):
            print("NAME MISMATCH (excluded):", p["person_id"], p["name"], "vs", hit["yougov_name"])
            continue
        sc = hit["score"]
        csv_rows.append({
            "person_id": p["person_id"],
            "name": p["name"],
            "fame_pct": sc["fame"],
            "popularity_pct": sc.get("popularity", ""),
            "period": f"YouGov Ratings UK, {r['period_label']} (listing label as displayed on {r['retrieved']}; "
                      f"n={sc.get('interviews')} interviews)",
            "source_url": hit["source_url"],
            "retrieved": r["retrieved"],
        })
    cols = ["person_id", "name", "fame_pct", "popularity_pct", "period", "source_url", "retrieved"]
    with (REF / "yougov_uk.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(csv_rows)
    print(f"done: {len(csv_rows)} rows")


def rebuild_from_raw() -> None:
    people = list(csv.DictReader((REF / "people.csv").open(encoding="utf-8")))
    raw = [json.loads(ln) for ln in (REF / "yougov_uk_raw.jsonl").open(encoding="utf-8")]
    build_csv(people, raw)


if __name__ == "__main__":
    import sys

    rebuild_from_raw() if "--from-raw" in sys.argv else main()
