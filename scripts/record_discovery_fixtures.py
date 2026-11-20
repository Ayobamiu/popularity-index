"""Record the small offline fixtures for tests/test_discovery.py (needs network).

Usage: uv run python scripts/record_discovery_fixtures.py

Records: the Yoruba and Hausa Wikipedia top lists for 2026-11-04 (smallest lists,
see research/v2/w1-universe.md) plus their pageprops and SPARQL calls; a Wikidata
count + top-5 sample; and two GDELT GKG files for 2026-11-06 truncated to their
first 40 rows (re-zipped) so the fixture stays tiny.
"""

import io
import shutil
import zipfile
from datetime import date
from pathlib import Path

from popindex import discovery as dv

FIX = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "discovery"
GKG_ROWS = 40


def truncating_fetch(url, data=None, accept="application/json"):
    body = dv.http_fetch(url, data=data, accept=accept)
    if url.endswith(".gkg.csv.zip"):
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            name = z.namelist()[0]
            lines = z.read(name).split(b"\n")[:GKG_ROWS]
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(name, b"\n".join(lines) + b"\n")
        body = buf.getvalue()
    return body


def main():
    if FIX.exists():
        shutil.rmtree(FIX)
    rec = dv.RecordedFetcher(FIX, record=truncating_fetch)
    dv.wiki_top(date(2026, 11, 4), fetcher=rec, wikis=("yo", "ha", "xx-missing"))
    dv.wikidata_humans(date(2026, 11, 4), fetcher=rec, sample=5)
    dv.gdelt_persons(date(2026, 11, 6), fetcher=rec, hours=(0, 2, 25), min_articles=1)
    print(len(rec.index), "requests recorded in", FIX)


if __name__ == "__main__":
    main()
