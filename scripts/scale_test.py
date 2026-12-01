"""Scale test: does a day's cost stay flat as the number of people grows?

    uv run python scripts/scale_test.py [YYYY-MM-DD]

Uses a cached Wikipedia dump and cached HN items for one day. Stand-in people
are real titles sampled from the dump itself, so key/token shapes are real.
Prints a JSON report (also written to reports/scale-test.json).
"""

from __future__ import annotations

import itertools
import json
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from popindex.names import policy  # noqa: E402
from popindex.sources import hackernews as hn  # noqa: E402
from popindex.sources import wikipedia as wp  # noqa: E402


def main() -> None:
    day = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2026, 11, 28)
    dump = ROOT / ".popindex-cache" / "wikipedia-dumps" / f"pageviews-{day:%Y%m%d}-user.bz2"
    real = set(wp.load_titles())
    # Sample stand-in titles from the dump (every 150th en/de/fr/es line).
    p = subprocess.Popen(["bzip2", "-dc", str(dump)], stdout=subprocess.PIPE)
    pool: list[bytes] = []
    for i, line in enumerate(p.stdout):
        if i % 150 == 0 and line[:3] in (b"en.", b"de.", b"fr.", b"es.") and b".wikipedia " in line[:16]:
            pool.append(b" ".join(line.split(b" ", 2)[:2]))
            if len(pool) >= 200_000:
                break
    p.kill()
    report: dict = {"day": day.isoformat(), "wikipedia": [], "hackernews": []}
    for n in (len(real), 100_000, 200_000):
        keys = set(itertools.islice(itertools.chain(real, pool), n))
        t = time.monotonic()
        wp.scan(dump, keys)
        report["wikipedia"].append({"titles": len(keys), "scan_seconds": round(time.monotonic() - t, 1)})
        print(report["wikipedia"][-1], flush=True)

    items, _ = hn.day_items(day)
    index = policy.load_index()
    people = hn._load_people()  # noqa: SLF001
    fake = {f"X{i}": t.split(b" ", 1)[1].decode("utf-8", "replace").replace("_", " ")
            for i, t in enumerate(pool[:20_000])}
    for label, ppl in (("people.csv", people), ("people.csv + 20,000", {**people, **fake})):
        m = hn.Matcher(ppl, index)
        # Stand-ins are not in the alias index: count them as unique names.
        t = time.monotonic()
        n_hits = sum(len(m.match(it)) for it in items)
        report["hackernews"].append({"people": len(ppl), "items": len(items), "requests": 24,
                                     "match_seconds": round(time.monotonic() - t, 1),
                                     "matches": n_hits})
        print(report["hackernews"][-1], flush=True)
    out = ROOT / "reports" / "scale-test.json"
    out.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
