"""One-time: commit evidence for live days fetched before evidence was recorded (2026-12-01).

    uv run python scripts/backfill_evidence.py          # dry run: report only
    uv run python scripts/backfill_evidence.py --write  # write evidence + link it in manifests

For each live day (after a source's v1 snapshot) it builds the evidence from the
local cache that produced the day, and keeps it ONLY when that cache reproduces
the committed values exactly for every person. Days whose cache is gone get no
evidence (nothing is refetched: a refetch would document a new pull, not the one
that was published). Makes no network calls.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from popindex import storage  # noqa: E402
from popindex.sources import ccnews, gdelt, hackernews, mastodon, wikipedia  # noqa: E402

V2 = ROOT / "data" / "v2"
RUN_DAY = date(2026, 12, 1)  # the retrieval whose vintages these days are in


def recompute(name, src, day: date) -> dict[str, float] | None:
    """The day's values from the cache alone, or None if the cache is incomplete."""
    if name == "wikipedia":
        f = src.cache / wikipedia.EXTRACT_DIR / f"{day}.json"
        import json
        if json.loads(f.read_text()).get("titles_digest") != wikipedia.titles_digest(src.titles()):
            return None
    if name == "mastodon":
        if len(list((src.cache_dir / RUN_DAY.isoformat()).glob("*.json"))) < len(mastodon.load_people()):
            return None
    if name == "ccnews":
        ev = src.evidence(day)
        sums = [__import__("json").loads((src.cache_dir / u["url"].split("/CC-NEWS/")[1]
                                           .replace(".warc.gz", ".json")).read_text())
                for u in ev["files"]]
        return {o.person_id: o.value for o in ccnews.day_counts(sums, day, ccnews.load_people())}
    return {o.person_id: o.value for o in src.fetch_latest(None, day, day)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    sources = {
        "wikipedia": wikipedia.WikipediaSource(use_v2=False, today=lambda: RUN_DAY,
                                               fetch_dump=_no_network),
        "gdelt": gdelt.GdeltSource(use_v2=False, today=lambda: RUN_DAY, fetch_file=_no_network),
        "hackernews": hackernews.HackerNewsSource(use_v2=False, today=lambda: RUN_DAY, get=_no_network),
        "ccnews": ccnews.CCNewsSource(use_v2=False, today=lambda: RUN_DAY, opener=_no_network),
        "mastodon": mastodon.MastodonSource(use_v2=False, today=lambda: RUN_DAY, get=_no_network),
    }
    for name, src in sources.items():
        folded = storage.fold_vintages(name, V2)
        manifest = storage.load_manifest(name, V2)
        entry = next(e for e in manifest["vintages"] if e["file"].endswith(f"{RUN_DAY}.2.csv.gz"))
        first, last = (date.fromisoformat(d) for d in entry["days"])
        raw, kept, skipped = [], [], []
        day = first
        while day <= last:
            ev = src.evidence(day)
            got = recompute(name, src, day) if ev is not None else None
            want = {pid: float(v) for (pid, d), v in folded.items() if d == day.isoformat() and v != ""}
            if got is not None and want and got == want:
                kept.append(day.isoformat())
                if args.write:
                    rel, sha = storage.write_evidence(name, day, ev, V2)
                    raw.append({"day": day.isoformat(), "evidence": rel, "sha256": sha})
            else:
                why = "no cache" if ev is None else ("cache incomplete" if got is None
                                                     else "cache differs from committed values")
                skipped.append(f"{day} ({why})")
            day += timedelta(days=1)
        print(f"{name}: evidence for {len(kept)} day(s): {', '.join(kept) or '-'}")
        print(f"{name}: none for {len(skipped)} day(s): {', '.join(skipped) or '-'}")
        if args.write and raw:
            entry["raw"] = raw
            storage._save_manifest(name, manifest, V2)
    return 0


def _no_network(*_a, **_k):
    raise RuntimeError("backfill_evidence makes no network calls")


if __name__ == "__main__":
    sys.exit(main())
