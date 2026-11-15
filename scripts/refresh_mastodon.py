"""Build data/snapshots/mastodon.csv.gz from one keyless pull of mastodon.social tag history.

    PYTHONPATH=. uv run python scripts/refresh_mastodon.py [--retrieved YYYY-MM-DD]

Raw responses are cached under data/raw/mastodon/<retrieved>/<person_id>.json (resumable; rerun
after a crash and only missing people are fetched). The snapshot keeps the complete UTC days of
that pull (``accounts`` per person per day); see popindex/sources/mastodon.py for route, terms and
the uniform hashtag rule.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
from datetime import date, datetime, timezone
from pathlib import Path

from popindex.sources import mastodon

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "mastodon"
SNAP = ROOT / "data" / "snapshots"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrieved", default=datetime.now(timezone.utc).date().isoformat())
    args = ap.parse_args(argv)
    retrieved = date.fromisoformat(args.retrieved)
    people = mastodon.load_people()
    raw = mastodon.pull(retrieved, RAW, people)
    obs = mastodon.counts(raw, retrieved)
    days = sorted({o.date for o in obs})
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["person_id", "date", "value"])
    for o in obs:
        w.writerow([o.person_id, o.date.isoformat(), int(o.value)])
    with gzip.GzipFile(SNAP / "mastodon.csv.gz", "wb", mtime=0) as f:
        f.write(buf.getvalue().encode("utf-8"))
    meta = {
        "source_url_template": mastodon.TAG_URL.format(tag="{HASHTAG}"),
        "retrieved": retrieved.isoformat(),
        "window": f"{days[0].isoformat()}..{days[-1].isoformat()}",
        "first_day": days[0].isoformat(),
        "terms_url": "https://mastodon.social/terms",
        "notes": (
            "Distinct accounts per UTC day using #<hashtag> as seen by mastodon.social, from the "
            "public keyless tag endpoint's ~7-day history. hashtag = people.csv name, NFC, "
            "case-folded, letters and digits only (uniform rule). Policy P route (a) "
            f"({mastodon.MATCHER_ID}; decisions/w3-context-sources.md): one-word ambiguous "
            "hashtags contribute 0; multi-word and unique one-word keep accounts when the folded "
            "name or folded hashtag passes C2. Only complete UTC days before the retrieval day "
            "are kept. No backfill exists: days before first_day are missing, not zero. Only "
            "counts stored; no post text. Raw responses: data/raw/mastodon/"
            f"{retrieved.isoformat()}/. People: {len(raw)}/{len(people)}."
        ),
        "matcher_id": mastodon.MATCHER_ID,
    }
    (SNAP / "mastodon.meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(raw)} people, {len(obs)} rows, days {days[0]}..{days[-1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
