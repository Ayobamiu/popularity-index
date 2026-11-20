"""R2/A3 month-end pump sweep on committed data (run: PYTHONPATH=. uv run python scripts/redteam_month_end_sweep.py). See redteam/round2/rt-month-end.md."""
import time, sys
from tests.redteam._real import load, month_rank, PREV, START, END, replace, timedelta
from popindex.index import daily_scores, period_score, rank
t=time.time(); long=load(PREV,END); base=daily_scores(long); print("t",time.time()-t, file=sys.stderr)
D=END; B=END-timedelta(days=30)
SRC=("bluesky","gdelt","hackernews","wikipedia")
def mc(daily): 
    return {p: d.get(D,0.0)-d.get(B,0.0) for p,d in daily.items()}
def attack(obs,t,pump_days,pump_src,wh_days=(),wh_src=()):
    out=[]
    for o in obs:
        if o.person_id==t:
            if o.date in wh_days and o.source in wh_src: continue
            if o.date in pump_days and o.source in pump_src: o=replace(o,value=o.value*1e6+1e6)
        out.append(o)
    return out
bmc=mc(base); bper=period_score(long,START,END)
print("base mc top-20 threshold", sorted(bmc.values(),reverse=True)[19], "max", max(bmc.values()))
dayD={p:d.get(D,0.0) for p,d in base.items()}
print("base daily D top20 thr", sorted(dayD.values(),reverse=True)[19])
cases=[]
for k in (1,2,3):
    days={D-timedelta(days=i) for i in range(k)}
    for s in SRC: cases.append((f"pump last{k} {s}",days,{s},(),()))
    cases.append((f"pump last{k} all",days,set(SRC),(),()))
for s in SRC: cases.append((f"withhold B {s}",set(),set(),{B},{s}))
cases.append(("withhold B all",set(),set(),{B},set(SRC)))
cases.append(("pump D all + withhold B all",{D},set(SRC),{B},set(SRC)))
cases.append(("pump last3 all + withhold B all",{D-timedelta(days=i) for i in range(3)},set(SRC),{B},set(SRC)))
for idx in (80,105,130):
    t=month_rank()[idx]
    for name,pd,ps,wd,ws in cases:
        obs=attack(long,t,pd,ps,wd,ws)
        dl=daily_scores(obs); m=mc(dl)
        dd={p:x.get(D,0.0) for p,x in dl.items()}
        per=period_score(obs,START,END)
        budget=len(pd)*len(ps)+len(wd)*len(ws)
        g=m[t]-bmc[t]
        print(f"{idx}\t{name}\tbudget={budget}\tmc {bmc[t]:+.3f}->{m[t]:+.3f} gain {g:+.3f} per-unit {g/budget:.3f}\tmcrank {rank(bmc).index(t)}->{rank(m).index(t)}\tdayrank {rank(dayD).index(t)}->{rank(dd).index(t)}\tper {per[t]-bper[t]:+.4f} prank {rank(bper).index(t)}->{rank(per).index(t)}", flush=True)
