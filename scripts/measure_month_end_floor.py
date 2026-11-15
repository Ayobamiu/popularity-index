"""Measure the month-end top-20 floor root cause (fix-month-end-floor). Run: uv run python scripts/measure_month_end_floor.py"""
import sys, statistics
sys.path.insert(0, ".")
from tests.redteam import test_r2_month_end_pump as t
from popindex.index import rank
base = t._base()
mc = {p: v[0] for p, v in base.items()}
r = rank(mc); vals = [mc[p] for p in r]
print("n people with month_change:", len(r))
q = lambda k: vals[k]
print("mc #1,#10,#20,#50,#100,#150,#200, last:", [round(q(k),4) for k in (0,9,19,49,99,149,199)], round(vals[-1],4))
print("stdev", round(statistics.pstdev(vals),4), "IQR(#25%-#75%)", round(vals[len(vals)//4]-vals[3*len(vals)//4],4))
for gap in (1/30, 2/30, 3/30):
    print(f"people within {gap:.4f} below #20 value:", sum(1 for v in vals[20:] if v >= q(19)-gap))
mr = t.month_rank()
for idx in t.TARGETS:
    p = mr[idx]
    print(f"idx {idx}: {p} sept-period-rank {idx} base mc {mc[p]:.4f} mc-rank0 {r.index(p)} gap-to-#20 {q(19)-mc[p]:.4f}")
for name, args in [("pumpD+holdB", (130,(t.D,),t.SOURCES,(t.B,),t.SOURCES)), ("last3", (130,t._last(3),t.SOURCES))]:
    c = t._case(*args); tg, _, att, pg = c
    print(name, tg, "gain", round(t._gain(c,0),4), "rank0", t._rank_of(att,tg,0), "period_gain", round(pg,4))
# Sweep: attack every person ranked #20+ by baseline month_change; report best rank reached by start band.
obs = list(t._obs()); res = {}
for k in range(20, len(r)):
    p = r[k]
    for name, a in (("pumpD+holdB", ((t.D,), t.SOURCES, (t.B,), t.SOURCES)), ("last3", (t._last(3), t.SOURCES, (), ()))):
        m = t._metrics(t._attack(obs, p, set(a[0]), set(a[1]), set(a[2]), set(a[3])))
        res[(k, name)] = t._rank_of(m, p, 0)
for name in ("pumpD+holdB", "last3"):
    for lo in (20, 40, 60, 80, 105, 130, 160):
        rs = [res[(k, name)] for k in range(lo, len(r))]
        print(name, "start idx >=", lo, "best rank0", min(rs), "n<20", sum(x < 20 for x in rs), "n<10", sum(x < 10 for x in rs))
# rt-restore-month-end: the three-day top-20 floor's population rule (decisions/month-end-floor.md).
band = t._beyond_three_day_reach()
rs = [res[(r.index(p), "last3")] for p in band]
print("three-day design-bound band (mc < #20 - 3/30):", len(band), "people from mc idx", r.index(band[0]),
      "best rank0", min(rs), "n<20", sum(x < 20 for x in rs))
for who in (t._mid_table(), band[0]):
    c = t._case_p(who, t._last(3), t.SOURCES)
    print("three-day floor target", who, "mc idx", r.index(who), "gain", round(t._gain(c, 0), 4), "rank0", t._rank_of(c[2], who, 0))
