# Toy check: under v1 METHOD (percentile inside the live universe), can adding
# entries that only exist on one platform reorder two existing people?
import datetime as dt, random
from popindex.types import Observation
from popindex.index import period_score, rank
D = dt.date(2026, 11, 1)
random.seed(0)
base = []
# 40 ordinary people on 3 platforms with correlated values, plus A and B
people = [f"P{i}" for i in range(40)]
for i, p in enumerate(people):
    for s in ("alpha", "beta", "gamma"):
        base.append(Observation(p, s, D, float(1000 + 50 * i + random.randint(0, 40))))
# A strong on alpha, weak on beta; B the reverse; equal on gamma
for s, a, b in (("alpha", 3000, 1500), ("beta", 1500, 3000), ("gamma", 2200, 2200)):
    base.append(Observation("A", s, D, a)); base.append(Observation("B", s, D, b))
def order(obs):
    sc = period_score(obs, D, D)
    return sc["A"], sc["B"], rank(sc).index("A") + 1, rank(sc).index("B") + 1
print("before: score A, B, rank A, rank B =", order(base))
for k in (10, 50, 200):
    spam = [Observation(f"S{j}", "alpha", D, 2000.0) for j in range(k)]  # between B and A on alpha only
    print(f"+{k} alpha-only entries:", order(base + spam))
