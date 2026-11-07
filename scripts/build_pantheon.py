"""Build data/reference/pantheon.csv from the Pantheon 2025 person dataset (W7, metric M4).

Pantheon (Yu et al. 2016, doi:10.1038/sdata.2015.75) is licensed CC BY-SA 4.0
(https://pantheon.world/en/data/permissions). We commit only the subset of rows for
the 210 reference people, matched exactly by Wikidata QID (``wd_id`` == ``person_id``),
with an attribution header and per-row ``source_url``; provenance (download URL, date,
size, SHA-256) goes to ``data/reference/pantheon.meta.json``.

Usage:
    curl -L -o /tmp/pantheon/person_2025_update.csv.bz2 \\
        https://storage.googleapis.com/pantheon-public-data/person_2025_update.csv.bz2
    uv run python -I scripts/build_pantheon.py /tmp/pantheon/person_2025_update.csv.bz2 [YYYY-MM-DD] [HTTP-Last-Modified]
"""

from __future__ import annotations

import bz2
import csv
import hashlib
import io
import json
import sys
import urllib.parse
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "data" / "reference"
DOWNLOAD_URL = "https://storage.googleapis.com/pantheon-public-data/person_2025_update.csv.bz2"
DATASETS_PAGE = "https://pantheon.world/data/datasets"
LICENCE_PAGE = "https://pantheon.world/en/data/permissions"
LICENCE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
ATTRIBUTION = (
    "# Derived from Pantheon 2025 person dataset (Pantheon, MIT Media Lab / Datawheel; "
    "Yu et al. 2016, doi:10.1038/sdata.2015.75), " + DOWNLOAD_URL + ". "
    "Licensed CC BY-SA 4.0 (" + LICENCE_URL + "); this subset is shared under the same licence. "
    "Changes: rows filtered to data/reference/people.csv by Wikidata QID; columns selected/renamed."
)
COLS = ["person_id", "name", "hpi", "l", "occupation", "pantheon_slug", "source_url", "retrieved"]


def main(argv: list[str]) -> None:
    src = Path(argv[1])
    retrieved = argv[2] if len(argv) > 2 else date.today().isoformat()
    last_modified = argv[3] if len(argv) > 3 else None  # HTTP Last-Modified of the download
    blob = src.read_bytes()
    people = list(csv.DictReader((REF / "people.csv").open(encoding="utf-8")))
    want = {p["person_id"]: p for p in people}
    found: dict[str, dict] = {}
    n_rows = 0
    reader = csv.DictReader(io.TextIOWrapper(bz2.BZ2File(io.BytesIO(blob)), encoding="utf-8"))
    for r in reader:
        n_rows += 1
        qid = r["wd_id"]
        if qid in want:
            if qid in found:
                raise SystemExit(f"duplicate wd_id {qid} in Pantheon file")
            found[qid] = r
    rows = []
    for p in people:  # keep people.csv order
        r = found.get(p["person_id"])
        if r is None:
            continue
        rows.append({
            "person_id": p["person_id"],
            "name": p["name"],
            "hpi": r["hpi"],
            "l": r["l"],
            "occupation": r["occupation"],
            "pantheon_slug": r["slug"],
            "source_url": "https://pantheon.world/profile/person/" + urllib.parse.quote(r["slug"]),
            "retrieved": retrieved,
        })
    with (REF / "pantheon.csv").open("w", newline="", encoding="utf-8") as f:
        f.write(ATTRIBUTION + "\n")
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    missing = [f"{p['name']} ({p['person_id']})" for p in people if p["person_id"] not in found]
    meta = {
        "dataset": "Pantheon 2025 person dataset (Pantheon 2.0, 2025 update)",
        "download_url": DOWNLOAD_URL,
        "datasets_page": DATASETS_PAGE,
        "retrieved": retrieved,
        "source_last_modified": last_modified,
        "bytes": len(blob),
        "sha256": hashlib.sha256(blob).hexdigest(),
        "rows_in_source": n_rows,
        "licence": "CC BY-SA 4.0",
        "licence_url": LICENCE_URL,
        "licence_page": LICENCE_PAGE,
        "citation": "Yu, A. Z., Ronen, S., Hu, K., Lu, T. & Hidalgo, C. A. (2016). Pantheon 1.0, a manually "
                    "verified dataset of globally famous biographies. Scientific Data 3, 150075. "
                    "doi:10.1038/sdata.2015.75",
        "match": "exact join wd_id == people.csv person_id (Wikidata QID)",
        "matched": len(rows),
        "universe": len(people),
        "unmatched": missing,
        "committed_subset": "data/reference/pantheon.csv (only the matched reference people)",
    }
    (REF / "pantheon.meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"matched {len(rows)}/{len(people)}; unmatched: {missing}")


if __name__ == "__main__":
    main(sys.argv)
