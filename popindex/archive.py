"""Permanent record of every published ranking, by date.

    site/archive/YYYY/MM/DD.csv        the ranking as first recorded (never rewritten)
    site/archive/YYYY/MM/DD.json       its record: status, when, code commit, data fingerprints
    site/archive/YYYY/MM/DD.revN.csv   a later revision of that day (also never rewritten)
    site/archive/YYYY/MM/DD.revN.json  why it was revised, and what it replaces

Rules (owner decision 2026-12-01: freeze + revisions, retrospective history kept):

* A file, once written, is never changed or deleted. ``update()`` refuses to
  overwrite and fails loudly if an existing file's bytes no longer match the
  sha256 its record holds.
* A day is archived only once it is published (on or before the headline day
  of ``data/scores/latest.json``).
* When a day's ranking later differs from its newest archived version (late or
  corrected source data in the 7-day look-back, or a method/code change), a
  new ``revN`` is added with the reason; the earlier versions stay.
* ``status`` is ``published`` for days recorded by the daily run, and
  ``retrospective`` for days computed all at once by the one-time backfill
  (2025-01-01 .. 2026-11-28, computed 2026-12-01). Those were never published
  day by day and are never presented as if they were.

CSV columns: rank, person_id, person, score. Scores are copied byte-for-byte
from ``data/scores/history.csv.gz``; ranks follow ``popindex.index.rank``
(score descending, ties by person_id).
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "site" / "archive"
SCORES = ROOT / "data" / "scores"
V2 = ROOT / "data" / "v2"
PEOPLE = ROOT / "data" / "reference" / "people.csv"
HEADER = ("rank", "person_id", "person", "score")


class ArchiveError(RuntimeError):
    """An archived file was altered, or a write would overwrite one."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def day_paths(root: Path, day: date) -> tuple[Path, str]:
    """(month directory, 'DD') for a day."""
    return root / f"{day:%Y}" / f"{day:%m}", f"{day:%d}"


def ranking_csv(scores: dict[str, str], names: dict[str, str]) -> bytes:
    """The archive CSV for one day. ``scores`` maps person_id -> score string."""
    order = sorted(scores, key=lambda p: (-float(scores[p]), p))
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(HEADER)
    for i, p in enumerate(order, 1):
        w.writerow([i, p, names.get(p, p), scores[p]])
    return buf.getvalue().encode("utf-8")


def load_history(path: Path = SCORES / "history.csv.gz") -> dict[str, dict[str, str]]:
    """{date: {person_id: score string}} exactly as stored."""
    out: dict[str, dict[str, str]] = {}
    with gzip.open(path, "rt", newline="") as f:
        for r in csv.DictReader(f):
            out.setdefault(r["date"], {})[r["person_id"]] = r["score"]
    return out


def load_names(path: Path = PEOPLE) -> dict[str, str]:
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    key = "person_id" if "person_id" in rows[0] else "qid"
    return {r[key]: r.get("name") or r.get("person") or r[key] for r in rows}


def code_commit(root: Path = ROOT) -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def data_fingerprints(v2: Path = V2) -> dict[str, list[dict]]:
    """Every stored vintage (file + sha256) per source: the data the scores fold."""
    out: dict[str, list[dict]] = {}
    for m in sorted((v2 / "manifest").glob("*.json")):
        doc = json.loads(m.read_text())
        out[doc["source"]] = [{"file": v["file"], "sha256": v["sha256"]}
                              for v in sorted(doc["vintages"], key=lambda v: v["file"])]
    return out


def versions(month_dir: Path, dd: str) -> list[Path]:
    """Archived CSVs for a day, oldest first (DD.csv, DD.rev1.csv, ...)."""
    first = month_dir / f"{dd}.csv"
    if not first.exists():
        return []
    revs = sorted(month_dir.glob(f"{dd}.rev*.csv"), key=lambda p: int(p.name.split(".rev")[1][:-4]))
    return [first, *revs]


def _record_path(csv_path: Path) -> Path:
    return csv_path.with_suffix(".json")


def verify(root: Path = ARCHIVE) -> list[str]:
    """Problems: any archived CSV whose bytes differ from its record's sha256."""
    problems = []
    for rec in sorted(root.rglob("*.json")):
        if rec.name == "index.json":
            continue
        doc = json.loads(rec.read_text())
        data = rec.with_suffix(".csv")
        if not data.exists():
            problems.append(f"{data.relative_to(root)}: missing")
        elif sha256(data.read_bytes()) != doc["csv_sha256"]:
            problems.append(f"{data.relative_to(root)}: changed since it was recorded")
    return problems


def _write_new(path: Path, data: bytes) -> None:
    if path.exists():
        raise ArchiveError(f"refusing to overwrite archived file {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def revision_reason(run_day: str, v2: Path = V2) -> str:
    """Why a day changed, from the run log of the run that changed it."""
    run = v2 / "runs" / f"{run_day}.json"
    if run.exists():
        srcs = json.loads(run.read_text()).get("sources", {})
        revised = {s: e.get("n_revised", 0) for s, e in sorted(srcs.items()) if e.get("n_revised")}
        if revised:
            parts = ", ".join(f"{s} ({n} values)" for s, n in revised.items())
            return f"source data revised in the {run_day} run: {parts}"
    return "recomputed by a code or method change (see code_commit and CHANGELOG.md)"


def record(month_dir: Path, dd: str, data: bytes, meta: dict) -> Path:
    """Write the next version of a day (DD.csv or DD.revN.csv) with its record."""
    have = versions(month_dir, dd)
    name = f"{dd}.csv" if not have else f"{dd}.rev{len(have)}.csv"
    path = month_dir / name
    doc = dict(meta)
    doc["csv_sha256"] = sha256(data)
    if have:
        doc["revises"] = have[-1].name
    _write_new(path, data)
    _write_new(_record_path(path), (json.dumps(doc, indent=2, sort_keys=True) + "\n").encode())
    return path


def update(*, status: str = "published", now: datetime | None = None,
           root: Path = ARCHIVE, history: dict[str, dict[str, str]] | None = None,
           published_through: str | None = None, names: dict[str, str] | None = None,
           commit: str | None = None, fingerprints: dict | None = None,
           reason: str | None = None) -> dict[str, list[str]]:
    """Archive every published day not yet recorded, and revise days that changed.

    Returns {"new": [...], "revised": [...]} (ISO dates). Idempotent: a second
    call with the same inputs writes nothing.
    """
    problems = verify(root)
    if problems:
        raise ArchiveError("archive integrity check failed: " + "; ".join(problems))
    now = now or datetime.now(timezone.utc)
    history = load_history() if history is None else history
    if published_through is None:
        published_through = json.loads((SCORES / "latest.json").read_text())["date"]
    names = load_names() if names is None else names
    commit = code_commit() if commit is None else commit
    fingerprints = data_fingerprints() if fingerprints is None else fingerprints
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    run_day = now.date().isoformat()
    done: dict[str, list[str]] = {"new": [], "revised": []}
    for day_s in sorted(d for d in history if d <= published_through):
        day = date.fromisoformat(day_s)
        month_dir, dd = day_paths(root, day)
        data = ranking_csv(history[day_s], names)
        have = versions(month_dir, dd)
        if have and have[-1].read_bytes() == data:
            continue
        meta = {"date": day_s, "recorded_at": stamp, "code_commit": commit,
                "n_people": len(history[day_s]), "data": fingerprints}
        if have:
            meta["status"] = "revised"
            meta["reason"] = reason or revision_reason(run_day)
            done["revised"].append(day_s)
        else:
            meta["status"] = status
            done["new"].append(day_s)
        record(month_dir, dd, data, meta)
    write_index(root)
    return done


def write_index(root: Path = ARCHIVE) -> None:
    """index.json and index.html: every archived day and its versions (derived, rewritable)."""
    days = []
    for first in sorted(root.glob("[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9].csv")):
        month_dir, dd = first.parent, first.stem
        vs = versions(month_dir, dd)
        recs = [json.loads(_record_path(v).read_text()) for v in vs]
        days.append({
            "date": recs[0]["date"],
            "status": recs[0]["status"],
            "versions": [{"file": str(v.relative_to(root)), "recorded_at": r["recorded_at"],
                          "sha256": r["csv_sha256"], **({"reason": r["reason"]} if "reason" in r else {})}
                         for v, r in zip(vs, recs)],
        })
    days.sort(key=lambda d: d["date"], reverse=True)
    (root / "index.json").write_text(json.dumps({"days": days}, indent=1, sort_keys=True) + "\n")
    lines = []
    month = None
    for d in days:
        if d["date"][:7] != month:
            month = d["date"][:7]
            lines.append(f"\n{month}")
        links = " ".join(
            f'<a href="{v["file"]}">{"original" if i == 0 else "rev" + str(i)}</a>'
            for i, v in enumerate(d["versions"]))
        lines.append(f'  {d["date"]}  {d["status"]:<13} {links}')
    body = "\n".join(lines)
    (root / "index.html").write_text(f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Popularity Index — past rankings</title>
</head>
<body>
<p><a href="../">Popularity Index</a> &middot; past rankings</p>
<p>Every published ranking, by date. A file is never changed once written: when a day's
numbers are later revised, the revision is added next to the original with its reason.
<b>published</b>: recorded by the daily run on the day it was published.
<b>retrospective</b>: computed all at once on 2026-12-01 for the history before daily
publishing began; never published day by day. Each file's record (same name, .json)
holds when it was written, the code version and the sha256 of every data file used.
Machine-readable list: <a href="index.json">index.json</a>.</p>
<pre>{body}
</pre>
</body>
</html>
""")


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--status", choices=("published", "retrospective"), default="published")
    ap.add_argument("--verify", action="store_true", help="only check archived files")
    args = ap.parse_args(argv)
    if args.verify:
        problems = verify()
        for p in problems:
            print("ARCHIVE FAIL:", p)
        print(f"{'ok' if not problems else len(problems)} archive check")
        return 1 if problems else 0
    done = update(status=args.status)
    print(f"archive: {len(done['new'])} new day(s), {len(done['revised'])} revised")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
