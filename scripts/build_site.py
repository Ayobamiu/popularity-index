"""Build the public one-page site into site/ from committed scores.

    uv run python scripts/build_site.py

Reads data/scores/latest.json and history.csv.gz (written by
`python -m popindex update`), the run records in data/v2/runs/, and
`popindex.validate.run()`. Writes plain HTML with a little inline CSS and no
JavaScript, plus the raw data as downloads and status.json. Deterministic for
the same inputs (every time shown comes from the run records, never the
clock), so a day with no new data produces no diff.
"""

from __future__ import annotations

import csv
import gzip
import html
import io
import json
import os
import re
import shutil
import sys
from datetime import date, datetime, time, timedelta, timezone
from math import ceil
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from popindex import storage  # noqa: E402
from popindex.index import rank  # noqa: E402
from popindex.validate import END, START, run as run_validate  # noqa: E402

REPO = "https://github.com/Ayobamiu/popularity-index"
SITE = Path(os.environ.get("POPINDEX_SITE_DIR") or ROOT / "site")
SCORES = ROOT / "data" / "scores"
V2 = ROOT / "data" / "v2"
RUNS = V2 / "runs"
TOP = 20
# When the daily job starts: must match ~/Library/LaunchAgents/org.popindex.update.plist
# (StartCalendarInterval 04:30, the Mac's local time). Shown to readers as "next update".
SCHEDULE_TZ = ZoneInfo("America/Los_Angeles")
SCHEDULE_AT = time(4, 30)

HEADLINE = (
    "The Popularity Index ranks people by the attention the world actually gives them: "
    "no editors, no votes, and no single platform's numbers that money or bots can inflate."
)

# Reader-facing name, kind of attention, and what an outsider can check.
SOURCE_INFO = {
    "wikipedia": ("Wikipedia", "reading (page views)",
                  "Yes: the public pageview file and its sha256 are recorded each day."),
    "gdelt": ("GDELT", "news articles",
              "Yes: the public file and its sha256 are recorded each day."),
    "ccnews": ("Common Crawl News", "news articles",
               "Yes: the public archive files and their sha256 are recorded each day."),
    "hackernews": ("Hacker News", "social posts",
                   "Yes: the id of every item counted is recorded."),
    "mastodon": ("Mastodon (mastodon.social)", "social posts",
                 "Partly: it is the count the server reports. It can be re-requested for about "
                 "a week; after that our saved copy is the only record."),
    "bluesky": ("Bluesky", "social posts",
                "<b>No.</b> It is the count Bluesky's search reports and cannot be independently "
                "checked. It carries about 13% of the weight."),
}
KIND_ORDER = ["reading (page views)", "news articles", "social posts"]

CSS = """
body{font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;max-width:46rem;margin:0 auto;padding:1rem;color:#111;background:#fff}
h1{font-size:1.35rem;margin:.5rem 0}h2{font-size:1.05rem;margin:2rem 0 .5rem}
table{border-collapse:collapse;width:100%}th,td{padding:.3rem .5rem;border-bottom:1px solid #ddd;text-align:left;vertical-align:top}
th{font-weight:600;border-bottom:2px solid #999}.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.status{border:1px solid #999;padding:.5rem .75rem}.muted{color:#555;font-size:.9rem}ul{padding-left:1.2rem}
"""


def e(s: object) -> str:
    return html.escape(str(s), quote=True)


def sources_in_use() -> list[str]:
    """Registered sources that count toward the score (opt-in / unscored ones excluded)."""
    from popindex.sources import registry

    return sorted(
        n for n, s in registry().items()
        if getattr(s, "scored", True) is not False and not getattr(s, "opt_in", False)
    )


def method_definition() -> str:
    text = (ROOT / "METHOD.md").read_text()
    m = re.search(r"^## Definition\n+(.+?)\n\n", text, flags=re.S | re.M)
    return m.group(1).strip() if m else ""


def page(title: str, body: str) -> str:
    return (
        "<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"<title>{e(title)}</title>\n<style>{CSS}</style>\n</head>\n<body>\n{body}</body>\n</html>\n"
    )


def load_runs() -> list[dict]:
    """Finished daily runs, oldest first (progress files and unreadable records skipped)."""
    out = []
    for f in sorted(RUNS.glob("*.json")):
        if f.name.endswith(".progress.json"):
            continue
        try:
            r = json.loads(f.read_text())
        except ValueError:
            continue
        if r.get("finished_at") and not r.get("offline"):
            out.append(r)
    return out


def ts(s: str) -> datetime:
    return datetime.fromisoformat(s).astimezone(timezone.utc)


def first_published(runs: list[dict], day: str) -> datetime | None:
    """When scores for ``day`` were first produced: the first run that output them."""
    for r in runs:
        if (r.get("scores") or {}).get("date") == day:
            return ts(r["finished_at"])
    return None


def next_update(after: datetime, runs: list[dict]) -> datetime:
    """Time the next scheduled run should be done by: next start + the slowest of the last 7 runs, rounded up to 15 min."""
    local = after.astimezone(SCHEDULE_TZ)
    start = datetime.combine(local.date(), SCHEDULE_AT, SCHEDULE_TZ)
    if start <= local:
        start = datetime.combine(local.date() + timedelta(days=1), SCHEDULE_AT, SCHEDULE_TZ)
    took = [(ts(r["finished_at"]) - ts(r["started_at"])).total_seconds() for r in runs[-7:]
            if r.get("started_at")]
    secs = max(took) if took else 2 * 3600
    t = start.astimezone(timezone.utc) + timedelta(seconds=secs)
    q = 15 * 60
    return datetime.fromtimestamp(ceil(t.timestamp() / q) * q, timezone.utc)


def when(t: datetime) -> str:
    return f"{t:%a} {t.day} {t:%b} {t:%Y}, {t:%H:%M} UTC"


def long_day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%a} {d.day} {d:%B} {d:%Y}"


def reported(srcs: list[str], day: str) -> dict[str, bool]:
    """Whether each source has stored counts for ``day``."""
    out = {}
    for s in srcs:
        days = {d for _, d in storage.fold_vintages(s, V2)}
        out[s] = day in days
    return out


def history_ranks(day: date, back: list[int]) -> dict[int, dict[str, int]]:
    """Rank of each person on ``day - k`` for each k in ``back`` (1 = most attention)."""
    want = {(day - timedelta(days=k)).isoformat(): k for k in back}
    scores: dict[int, dict[str, float]] = {k: {} for k in back}
    with gzip.open(SCORES / "history.csv.gz", "rt", newline="") as f:
        for r in csv.DictReader(f):
            k = want.get(r["date"])
            if k is not None:
                scores[k][r["person_id"]] = float(r["score"])
    return {k: {p: i for i, p in enumerate(rank(s), 1)} for k, s in scores.items()}


def move(now: int, before: int | None) -> str:
    if before is None:
        return "new"
    d = before - now
    return "&ndash;" if d == 0 else (f"&#9650;&thinsp;{d}" if d > 0 else f"&#9660;&thinsp;{-d}")


def build() -> None:
    latest = json.loads((SCORES / "latest.json").read_text())
    rows = sorted(latest["rows"], key=lambda r: -r["score"])
    day = latest["date"]
    srcs = sources_in_use()
    v = run_validate()
    runs = load_runs()

    SITE.mkdir(exist_ok=True)

    # Downloads: full ranking with names (full precision), and the full daily history.
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["rank", "person", "person_id", "score", "day_change", "month_change", "date"])
    for i, r in enumerate(rows, 1):
        w.writerow([i, r["person"], r["person_id"], f"{r['score']:.6f}",
                    f"{r['day_change']:.6f}", f"{r['month_change']:.6f}", day])
    (SITE / "ranking.csv").write_text(buf.getvalue())
    shutil.copyfile(SCORES / "history.csv.gz", SITE / "history.csv.gz")
    shutil.copyfile(SCORES / "latest.json", SITE / "latest.json")

    # Freshness: every time comes from the run records, so rebuilding changes nothing.
    published = first_published(runs, day)
    nxt = next_update(published or ts(runs[-1]["finished_at"]), runs) if runs else None
    next_day = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
    rep = reported(srcs, day)
    absent = [SOURCE_INFO.get(s, (s,))[0] for s in srcs if not rep[s]]
    status = {
        "scores_for": day,
        "updated_at": published.isoformat() if published else None,
        "next_update_expected_by": nxt.isoformat() if nxt else None,
        "next_scores_for": next_day,
        "sources_reported": rep,
    }
    (SITE / "status.json").write_text(json.dumps(status, indent=2) + "\n")

    status_bits = [f"Scores for <b>{e(long_day(day))}</b>"]
    if published:
        status_bits.append(f"updated {e(when(published))}")
    if nxt:
        status_bits.append(f"next update expected by {e(when(nxt))} (scores for {e(long_day(next_day))})")
    status_bits.append(
        f"all {len(srcs)} sources reported" if not absent
        else f"<b>{len(srcs) - len(absent)} of {len(srcs)} sources reported</b> (missing: {e(', '.join(absent))})"
    )

    # Top list: 2-decimal score; movement in rank, not in score (daily score moves are mostly noise).
    d0 = date.fromisoformat(day)
    past = history_ranks(d0, [1, 30])
    trs = []
    for i, r in enumerate(rows[:TOP], 1):
        p = r["person_id"]
        trs.append(
            f"<tr><td class=n>{i}</td><td>{e(r['person'])}</td><td class=n>{r['score']:.2f}</td>"
            f"<td class=n>{move(i, past[1].get(p))}</td><td class=n>{move(i, past[30].get(p))}</td></tr>"
        )
    table = (
        "<table><thead><tr><th class=n>#</th><th>Person</th><th class=n>Score</th>"
        "<th class=n>vs yesterday</th><th class=n>vs 30 days ago</th></tr></thead>\n<tbody>\n"
        + "\n".join(trs) + "\n</tbody></table>"
    )

    hits = round(v["event_recall"] * v["n_events"])
    met = "met" if v["yougov_spearman"] >= 0.60 else "not yet met"
    validation = (
        f"<ul><li>Agrees with YouGov's survey rankings at <b>{v['yougov_spearman']:.2f}</b> "
        f"(rank correlation; our own target is 0.60, {met}).</li>"
        f"<li>Picked up <b>{hits} of {v['n_events']}</b> major news events.</li></ul>"
        f"<p class=muted>Checked over {e(START)} to {e(END)} for the {v['n_people']} people YouGov covers. "
        "Neither benchmark is used to compute or tune the score.</p>"
    )

    src_rows = []
    for s in sorted(srcs, key=lambda s: (KIND_ORDER.index(SOURCE_INFO[s][1])
                                          if s in SOURCE_INFO and SOURCE_INFO[s][1] in KIND_ORDER else 9, s)):
        name, kind, check = SOURCE_INFO.get(s, (s, "?", "?"))
        src_rows.append(f"<tr><td>{e(name)}</td><td>{e(kind)}</td><td>{check}</td></tr>")
    sources = (
        "<table><thead><tr><th>Source</th><th>Kind of attention</th><th>Can you check the counts?</th>"
        "</tr></thead>\n<tbody>\n" + "\n".join(src_rows) + "\n</tbody></table>"
        f"<p class=muted>Each kind of attention is a third of the score; sources of the same kind split their "
        f"third. Day-by-day evidence: <a href=\"{REPO}/tree/main/data/v2/evidence\">data/v2/evidence</a>.</p>"
    )

    body = f"""<h1>Popularity Index</h1>
<p>{e(HEADLINE)}</p>
<p class=status>{" &middot; ".join(status_bits)}</p>
<h2>Top {TOP} of {len(rows)} people</h2>
{table}
<p class=muted>Score: 0 to 1, how much attention a person got that day compared with everyone else ranked.
Neighbouring scores a few hundredths apart can swap places from one day to the next.</p>
<h2>How well it matches the real world</h2>
{validation}
<h2>How it works</h2>
<ul><li>Built only from public counts of what people read, what the news writes, and what people post. Nobody votes on or adjusts a score.</li>
<li>On each platform only a person's position against everyone else counts, so fake views can't push the top person higher.</li>
<li>Weights are fixed by rule in advance and never tuned to match a benchmark. Known attacks were tried, fixed and written up.</li></ul>
<p><a href="method.html">Full method</a></p>
<h2>Sources</h2>
{sources}
<h2>Data and code</h2>
<p>Data: <a href="ranking.csv">full ranking (CSV)</a> &middot; <a href="history.csv.gz">daily history (CSV.gz)</a> &middot; <a href="latest.json">latest.json</a> &middot; <a href="status.json">status.json</a> &middot; <a href="archive/">past rankings by date</a></p>
<p>Method: <a href="method.html">method</a> &middot; <a href="{REPO}/blob/main/CHANGELOG.md">changelog</a> &middot; <a href="{REPO}">code</a> &middot; <a href="{REPO}/blob/main/METHOD.md#known-limits-see-redteamreportmd">known limits</a> &middot; <a href="{REPO}/blob/main/redteam/REPORT.md">attacks and fixes</a></p>
"""
    (SITE / "index.html").write_text(page(f"Popularity Index — {day}", body))

    method_body = f"""<p><a href="index.html">&larr; ranking</a></p>
<h1>Method</h1>
<p>Most fame rankings rely on editors choosing who counts, or on a single platform's numbers that money and bots can inflate. The Popularity Index takes neither shortcut. No person votes on or adjusts the score: it is built only from public, free records of what people actually do &mdash; what they read, what is written about someone in the news, and what they post about them. On each platform, a person scores only by where they stand against everyone else, so extra fake views can't lift the person at the top any higher. Each kind of attention (reading, news coverage, social posts) gets an equal share fixed in advance, and platforms of the same kind split that share, so adding a platform or copying one can't buy influence. The weights are set by rule and never tuned to fit any outside benchmark. Deliberate attacks were run against the method and fixed, and each one is documented. All the data and code are public, so anyone can recompute the ranking from the stored counts, and check most of those counts against the public records they came from.</p>
<h2>In one paragraph</h2>
<p>{e(method_definition())}</p>
<p>Sources in use: {e(", ".join(SOURCE_INFO.get(s, (s,))[0] for s in srcs))}. All are free public data; no keys, no paid data.</p>
<p>Full method with every step, the proofs of the properties above, and the known limits: <a href="{REPO}/blob/main/METHOD.md">METHOD.md</a>.<br>
Every method change and who decided it: <a href="{REPO}/tree/main/decisions">decisions/</a>.<br>
Reproduce it: <code>git clone {REPO} &amp;&amp; cd popularity-index &amp;&amp; uv run python -m popindex update</code></p>
"""
    (SITE / "method.html").write_text(page("Popularity Index — method", method_body))
    print(f"site/ built for {day}: {len(rows)} people, {len(srcs)} sources")


if __name__ == "__main__":
    build()
