"""Published miss audit: high-attention people with no Wikipedia article.

Owner condition on entry rule D (`decisions/w1-universe.md`): publish who the
platforms show getting attention that the Wikipedia requirement excludes, and
how long until they get an article (enter the universe).

GDELT V1PERSONS names are the main signal here (unresolved strings). When a
later day admits a matching QID/name into the universe, the open row is
resolved with ``days_to_entry``.
"""

from __future__ import annotations

import csv
import json
import os
import re
import tempfile
from datetime import date
from pathlib import Path

from popindex.universe import params
from popindex.universe.entry import Member, universe_dir

OPEN_NAME = "open.csv"
RESOLVED_NAME = "resolved.csv"
LATEST_JSON = "latest.json"
LATEST_MD = "latest.md"
OPEN_COLUMNS = ("key", "name", "first_seen", "last_seen", "peak_count", "source")
RESOLVED_COLUMNS = (
    "key",
    "name",
    "first_seen",
    "entered_on",
    "days_to_entry",
    "qid",
    "peak_count",
    "source",
)


def miss_dir(v2_dir: Path) -> Path:
    return universe_dir(v2_dir) / "miss-audit"


def _fold_name(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip().lower())


def load_open(v2_dir: Path) -> dict[str, dict]:
    path = miss_dir(v2_dir) / OPEN_NAME
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as f:
        return {(r.get("key") or "").strip(): r for r in csv.DictReader(f) if (r.get("key") or "").strip()}


def load_resolved(v2_dir: Path) -> list[dict]:
    path = miss_dir(v2_dir) / RESOLVED_NAME
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def update_from_gdelt_names(
    v2_dir: Path,
    *,
    today: date,
    names: list[tuple[str, int]],
    members: dict[str, Member],
    min_articles: int = params.MISS_AUDIT_MIN_ARTICLES,
) -> dict:
    """Ingest high-attention GDELT names; resolve any that now match a member.

    ``names`` is ``(raw_name, article_count)``. Names whose folded form matches
    a universe member's folded name are treated as entered (best-effort until
    W3 resolves strings to QIDs).
    """
    member_by_fold = {_fold_name(m.name): m for m in members.values() if m.name}
    open_rows = load_open(v2_dir)
    resolved = load_resolved(v2_dir)
    resolved_keys = {r.get("key") for r in resolved}
    day = today.isoformat()

    for raw, count in names:
        if count < min_articles:
            continue
        key = _fold_name(raw)
        if not key or key in member_by_fold:
            # Already in the universe (by name): if we were tracking it, resolve.
            if key in open_rows and key in member_by_fold:
                m = member_by_fold[key]
                first = open_rows[key]["first_seen"]
                days = (today - date.fromisoformat(first)).days
                if key not in resolved_keys:
                    resolved.append(
                        {
                            "key": key,
                            "name": open_rows[key]["name"],
                            "first_seen": first,
                            "entered_on": day,
                            "days_to_entry": str(days),
                            "qid": m.qid,
                            "peak_count": open_rows[key]["peak_count"],
                            "source": open_rows[key].get("source", "gdelt-persons"),
                        }
                    )
                    resolved_keys.add(key)
                del open_rows[key]
            continue
        if key in resolved_keys:
            continue
        if key in open_rows:
            row = open_rows[key]
            row["last_seen"] = day
            row["peak_count"] = str(max(int(row.get("peak_count") or 0), int(count)))
        else:
            open_rows[key] = {
                "key": key,
                "name": raw.strip(),
                "first_seen": day,
                "last_seen": day,
                "peak_count": str(int(count)),
                "source": "gdelt-persons",
            }

    # Also resolve open rows whose name now matches a member even without a new signal.
    for key in list(open_rows):
        if key in member_by_fold:
            m = member_by_fold[key]
            first = open_rows[key]["first_seen"]
            days = (today - date.fromisoformat(first)).days
            if key not in resolved_keys:
                resolved.append(
                    {
                        "key": key,
                        "name": open_rows[key]["name"],
                        "first_seen": first,
                        "entered_on": day,
                        "days_to_entry": str(days),
                        "qid": m.qid,
                        "peak_count": open_rows[key]["peak_count"],
                        "source": open_rows[key].get("source", "gdelt-persons"),
                    }
                )
                resolved_keys.add(key)
            del open_rows[key]

    _write_csv(miss_dir(v2_dir) / OPEN_NAME, OPEN_COLUMNS, [open_rows[k] for k in sorted(open_rows)])
    _write_csv(miss_dir(v2_dir) / RESOLVED_NAME, RESOLVED_COLUMNS, resolved)

    summary = {
        "date": day,
        "n_open": len(open_rows),
        "n_resolved": len(resolved),
        "min_articles": min_articles,
        "open": [open_rows[k] for k in sorted(open_rows, key=lambda x: -int(open_rows[x].get("peak_count") or 0))],
        "recent_resolved": resolved[-10:],
    }
    root = miss_dir(v2_dir)
    root.mkdir(parents=True, exist_ok=True)
    _atomic_write_text(root / LATEST_JSON, json.dumps(summary, indent=2, sort_keys=True) + "\n")
    _atomic_write_text(root / LATEST_MD, render_markdown(summary))
    return summary


def render_markdown(summary: dict) -> str:
    lines = [
        "# W1 miss audit: high attention without a Wikipedia article",
        "",
        f"Date: {summary['date']}",
        "",
        "Entry rule D requires a Wikipedia article in any language. This audit",
        "lists platform signals (today: GDELT person-name strings) that clear a",
        f"minimum attention bar ({summary['min_articles']} articles in the day's",
        "sample) but do not yet match anyone in the open universe, and records",
        "how many days it took when they later entered.",
        "",
        f"- Open misses: **{summary['n_open']}**",
        f"- Resolved (now in universe): **{summary['n_resolved']}**",
        "",
        "## Open (highest peak first)",
        "",
        "| name | first_seen | last_seen | peak_count | source |",
        "|---|---|---|---:|---|",
    ]
    for r in summary.get("open") or []:
        lines.append(
            f"| {r.get('name', '')} | {r.get('first_seen', '')} | {r.get('last_seen', '')} | "
            f"{r.get('peak_count', '')} | {r.get('source', '')} |"
        )
    if not summary.get("open"):
        lines.append("| *(none)* | | | | |")
    lines.extend(
        [
            "",
            "## Recently resolved",
            "",
            "| name | first_seen | entered_on | days_to_entry | qid |",
            "|---|---|---|---:|---|",
        ]
    )
    for r in summary.get("recent_resolved") or []:
        lines.append(
            f"| {r.get('name', '')} | {r.get('first_seen', '')} | {r.get('entered_on', '')} | "
            f"{r.get('days_to_entry', '')} | {r.get('qid', '')} |"
        )
    if not summary.get("recent_resolved"):
        lines.append("| *(none)* | | | | |")
    lines.append("")
    return "\n".join(lines)


def _write_csv(path: Path, columns: tuple[str, ...], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = [",".join(columns)]
    for r in rows:
        buf.append(",".join(_csv_escape(str(r.get(c, ""))) for c in columns))
    _atomic_write_text(path, "\n".join(buf) + ("\n" if buf else ""))


def _csv_escape(value: str) -> str:
    if any(ch in value for ch in ',"\n'):
        return '"' + value.replace('"', '""') + '"'
    return value


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
