"""Measure month-end (option B) re-test variants on the live index (redteam/round2/rt-retest-fixes.md)."""

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from popindex.index import month_changes, period_score, rank  # noqa: E402
from tests.redteam._real import END, START, load, month_rank, replace  # noqa: E402

SOURCES = ("bluesky", "gdelt", "hackernews", "wikipedia")
D = END
obs = load(date(2026, 7, 1), END)
base_mc = month_changes(obs, D)
base_p = period_score(obs, START, END)


def attack(target, pump=(), hold=()):
    out = []
    for o in obs:
        if o.person_id == target and o.source in SOURCES:
            if o.date in hold:
                continue
            if o.date in pump:
                o = replace(o, value=o.value * 1e6 + 1e6)
        out.append(o)
    return out


def days(a, b):
    return {D - timedelta(days=i) for i in range(a, b + 1)}


def show(label, idx, pump=(), hold=()):
    t = month_rank()[idx]
    att = attack(t, set(pump), set(hold))
    mc = month_changes(att, D)
    p = period_score(att, START, END)
    print(f"{label} idx={idx}: mc gain {mc[t] - base_mc[t]:+.4f} (base {base_mc[t]:+.4f}) mc rank {rank(base_mc).index(t)}->{rank(mc).index(t)}"
          f" period gain {p[t] - base_p[t]:+.4f} period rank {idx}->{rank(p).index(t)}")


for idx in (80, 105, 130):
    for k in (1, 3, 7, 15, 30):
        show(f"M1 pump last {k} days", idx, pump=days(0, k - 1))
for idx in (105,):
    show("M2a pump D-29 (first day of recent window)", idx, pump=days(29, 29))
    show("M2b pump D-30 (last day of previous window)", idx, pump=days(30, 30))
    show("M2c pump D-59 (first day of previous window)", idx, pump=days(59, 59))
    show("M2d pump D-60 (just before previous window)", idx, pump=days(60, 60))
    show("M2e pump D-60..D-89 (memory before previous window)", idx, pump=days(60, 89))
for idx in (80, 105, 130):
    show("M3 withhold whole previous window", idx, hold=days(30, 59))
    show("M3b withhold last 7 days of previous window", idx, hold=days(30, 36))
    show("M4 pump last 3 + withhold prev last 3", idx, pump=days(0, 2), hold=days(30, 32))
