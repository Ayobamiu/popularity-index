"""Build the public one-page site into site/ from committed scores.

    uv run python scripts/build_site.py

Reads data/scores/latest.json and history.csv.gz (written by
`python -m popindex update`) and `popindex.validate.run()`. Writes plain HTML
with no CSS or JavaScript, plus the raw data as downloads. Deterministic for
the same inputs, so a day with no new data produces no diff.
"""

from __future__ import annotations

import csv
import gzip
import html
import io
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from popindex.validate import END, START, run as run_validate  # noqa: E402

REPO = "https://github.com/Ayobamiu/popularity-index"
SITE = ROOT / "site"
SCORES = ROOT / "data" / "scores"
TOP = 20
# Say "updated daily" only while the daily job is actually scheduled.
UPDATED_DAILY = True

HEADLINE = (
    "The Popularity Index ranks people by the attention the world actually gives them: "
    "no editors, no votes, and no single platform's numbers that money or bots can inflate."
)


def e(s: object) -> str:
    return html.escape(str(s), quote=True)


def signed(x: float) -> str:
    return f"{x:+.4f}"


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
        f"<title>{e(title)}</title>\n</head>\n<body>\n{body}</body>\n</html>\n"
    )


def build() -> None:
    latest = json.loads((SCORES / "latest.json").read_text())
    rows = sorted(latest["rows"], key=lambda r: -r["score"])
    day = latest["date"]
    srcs = sources_in_use()
    v = run_validate()

    SITE.mkdir(exist_ok=True)

    # Downloads: full ranking with names, and the full daily history.
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["rank", "person", "person_id", "score", "day_change", "month_change", "date"])
    for i, r in enumerate(rows, 1):
        w.writerow([i, r["person"], r["person_id"], f"{r['score']:.6f}",
                    f"{r['day_change']:.6f}", f"{r['month_change']:.6f}", day])
    (SITE / "ranking.csv").write_text(buf.getvalue())
    shutil.copyfile(SCORES / "history.csv.gz", SITE / "history.csv.gz")
    shutil.copyfile(SCORES / "latest.json", SITE / "latest.json")

    # Top list, laid out like the CLI prints it.
    namew = max(len(r["person"]) for r in rows[:TOP]) + 2
    lines = [f"{'#':>3}  {'person':<{namew}}{'score':>7}  {'day':>8}  {'month':>8}"]
    for i, r in enumerate(rows[:TOP], 1):
        lines.append(
            f"{i:>3}  {r['person']:<{namew}}{r['score']:>7.4f}  "
            f"{signed(r['day_change']):>8}  {signed(r['month_change']):>8}"
        )
    table = e("\n".join(lines))

    hits = round(v["event_recall"] * v["n_events"])
    validation = e(
        "checked against outside sources (never used to compute the score):\n"
        f"  YouGov survey rank correlation  {v['yougov_spearman']:.2f}"
        "   (our own target: 0.60" + (", not met)" if v["yougov_spearman"] < 0.60 else ", met)") + "\n"
        f"  major news events detected      {hits} / {v['n_events']}\n"
        f"  checked over {START} .. {END}, {v['n_people']} people with survey data"
    )

    body = f"""<p><b>{e(HEADLINE)}</b></p>
<p>Ranking for {e(day)} &middot; {len(srcs)} sources ({e(", ".join(srcs))}) &middot; {len(rows)} people ranked{" &middot; updated daily" if UPDATED_DAILY else ""}</p>
<pre>{table}</pre>
<p>score: 0 to 1, higher means more attention that day. day / month: change since the day before / since the previous 30 days.</p>
<p><a href="ranking.csv">full ranking (csv)</a> &middot; <a href="history.csv.gz">daily history (csv.gz)</a> &middot; <a href="latest.json">latest.json</a> &middot; <a href="archive/">past rankings by date</a> &middot; <a href="method.html">method</a> &middot; <a href="{REPO}/blob/main/CHANGELOG.md">changelog</a> &middot; <a href="{REPO}">code</a></p>
<hr>
<p>Most fame rankings rely on editors choosing who counts, or on a single platform's numbers that money and bots can inflate. The Popularity Index takes neither shortcut. No person votes on or adjusts the score: it is built only from public, free records of what people actually do &mdash; what they read, what is written about someone in the news, and what they post about them. On each platform, a person scores only by where they stand against everyone else, so extra fake views can't lift the person at the top any higher. Each kind of attention (reading, news coverage, social posts) gets an equal share fixed in advance, and platforms of the same kind split that share, so adding a platform or copying one can't buy influence. The weights are set by rule and never tuned to fit any outside benchmark. Deliberate attacks were run against the method and fixed, and each one is documented. All the data and code are public, so anyone can recompute the ranking from the stored counts, and check most of those counts against the public records they came from.</p>
<pre>{validation}</pre>
<p>Checking the counts: for Wikipedia, GDELT and Common Crawl News, each day records the public file it was counted from and its sha256; for Hacker News, the id of every item counted (<a href="{REPO}/tree/main/data/v2/evidence">evidence</a>). Mastodon's figure is the count mastodon.social reports; it can be re-requested for about a week, then our saved copy is the only record. <b>Bluesky's figure is the count Bluesky's search reports and cannot be independently checked</b>; it carries about 13% of the weight.</p>
<p>known limits: <a href="{REPO}/blob/main/METHOD.md#known-limits-see-redteamreportmd">METHOD.md</a> &middot; attacks and fixes: <a href="{REPO}/blob/main/redteam/REPORT.md">redteam/REPORT.md</a></p>
"""
    (SITE / "index.html").write_text(page(f"Popularity Index — {day}", body))

    method_body = f"""<p><a href="index.html">&larr; ranking</a></p>
<p><b>Method, in one paragraph</b></p>
<p>{e(method_definition())}</p>
<p>Sources in use: {e(", ".join(srcs))}. All are free public APIs; no keys, no paid data.</p>
<p>Full method with every step, the proofs of the properties above, and the known limits: <a href="{REPO}/blob/main/METHOD.md">METHOD.md</a>.<br>
Every method change and who decided it: <a href="{REPO}/tree/main/decisions">decisions/</a>.<br>
Reproduce it: <code>git clone {REPO} &amp;&amp; cd popularity-index &amp;&amp; uv run python -m popindex update</code></p>
"""
    (SITE / "method.html").write_text(page("Popularity Index — method", method_body))
    print(f"site/ built for {day}: {len(rows)} people, {len(srcs)} sources")


if __name__ == "__main__":
    build()
