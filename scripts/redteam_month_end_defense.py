"""R2/A3: point vs 30-day vs 7-day window-mean month_change under the same attacks. See redteam/round2/rt-month-end.md."""
from datetime import date
from tests.redteam._real import load, month_rank, START, END, replace, timedelta
from popindex.index import daily_scores, rank
long=load(date(2026,7,1),END)
D=END; B=END-timedelta(days=30)
SRC=("bluesky","gdelt","hackernews","wikipedia")
def metrics(dl):
    out={}
    for p,d in dl.items():
        g=lambda a,b: sum(d.get(a+timedelta(days=i),0.0) for i in range((b-a).days+1))/((b-a).days+1)
        out[p]=(d.get(D,0)-d.get(B,0), g(D-timedelta(days=29),D)-g(B-timedelta(days=29),B), g(D-timedelta(days=6),D)-g(B-timedelta(days=6),B))
    return out
def attack(obs,t,pd,ps,wd,ws):
    out=[]
    for o in obs:
        if o.person_id==t:
            if o.date in wd and o.source in ws: continue
            if o.date in pd and o.source in ps: o=replace(o,value=o.value*1e6+1e6)
        out.append(o)
    return out
base=metrics(daily_scores(long))
names=("point","mean30","mean7")
for i,n in enumerate(names):
    v=sorted((x[i] for x in base.values()),reverse=True); print(n,"top20 thr %.3f max %.3f"%(v[19],v[0]))
cases=[(f"pumpD {s}",{D},{s},(),()) for s in SRC]+[(f"withholdB {s}",(),(),{B},{s}) for s in SRC]+[
 ("pumpD all",{D},set(SRC),(),()),("withholdB all",(),(),{B},set(SRC)),("pumpD+whB all",{D},set(SRC),{B},set(SRC)),
 ("pump last3 all",{D-timedelta(days=i) for i in range(3)},set(SRC),(),())]
for idx in (80,105,130):
    t=month_rank()[idx]
    for name,*a in cases:
        m=metrics(daily_scores(attack(long,t,*a)))
        row=[]
        for i,n in enumerate(names):
            r={p:x[i] for p,x in m.items()}; rb={p:x[i] for p,x in base.items()}
            row.append(f"{n} {m[t][i]-base[t][i]:+.3f} #{rank(rb).index(t)}->#{rank(r).index(t)}")
        print(idx,name,"\t".join(row),flush=True)
