"""Prototype type-weight schemes from research/v2/w4-weights.md, for red-team R2 weight gaming only.

NOTHING HERE IS THE INDEX. None of these schemes is approved (decisions/weights.md does not exist
yet), so they live in test code and never touch popindex scoring. Steps 1-2 of METHOD.md (cells,
within-cell percentiles) are reused unchanged from popindex.index; only the weights (Step 3) are
replaced by the candidate schemes, and Steps 4-5 (weighted mean, absent = 0, period = mean of days)
are re-implemented here in a few lines.

Schemes (a scheme maps one day's sources to weights summing to 1):

* ``N``     naive per-platform: every registered source gets one equal vote, no merging.
* ``A``     Option A, fixed type shares set by the owner (illustrative numbers below), renormalised
            over populated types; inside a type, one slot per declared operator, exact copies merged.
* ``B``     Option B (the recommendation), equal share per populated type, one slot per operator,
            exact copies merged.
* ``Bsrc``  Option B but one slot per *source* (exact copies still merged): w4 Question 4 (c)-like,
            i.e. what B looks like if operators are not declared.
* ``Bpin``  B with the populated-type set pinned by the owner (``ACTIVE``): a source that declares a
            type outside the pinned set gets weight 0 until a decision activates that type.
* ``C``     Option C, data-derived: type shares = |first principal component loadings| of the
            people x days type-score matrix (correlation matrix), refit on the scored window.
* ``Cfrz``  C fit once on a given (clean) fitting window and then frozen.

The synthetic world is seeded and offline: 60 people, 30 days, six platforms laid out like the real
registry (one consumption, two news, three social platforms; w4 Question 1 option b).
"""

from __future__ import annotations

import math
import random
from functools import lru_cache

from popindex.index import _cell_percentiles

N_PEOPLE, N_DAYS, SEED = 60, 30, 20261107
PEOPLE = [f"p{i:02d}" for i in range(N_PEOPLE)]

# source -> (declared type, declared operator)
HONEST = {
    "wiki": ("consumption", "wikimedia"),
    "gdelt": ("news", "gdelt"),
    "ccnews": ("news", "commoncrawl"),
    "bluesky": ("social", "bluesky"),
    "hn": ("social", "ycombinator"),
    "mastodon": ("social", "mastodon"),
}
A_SHARES = {"consumption": 0.4, "news": 0.3, "social": 0.2, "engagement": 0.1}  # illustrative, w4 Option A
ACTIVE = frozenset({"consumption", "news", "social"})  # owner-pinned populated types (Bpin)
SCHEMES = ("N", "A", "B", "Bsrc", "Bpin", "C")


# --------------------------------------------------------------------------- world
@lru_cache(maxsize=1)
def _world():
    rng = random.Random(SEED)
    fame = {p: rng.gauss(0, 1) for p in PEOPLE}
    taste = {(s, p): rng.gauss(0, 1) for s in HONEST for p in PEOPLE}  # persistent platform taste
    raw = {}
    for d in range(N_DAYS):
        for s in HONEST:
            raw[(d, s)] = {p: 1000 * math.exp(1.5 * fame[p] + 0.8 * taste[(s, p)] + 0.5 * rng.gauss(0, 1)) for p in PEOPLE}
    return raw


def world():
    """(raw, meta): raw[(day, source)] = {person: count}; meta[source] = (type, operator)."""
    return {k: dict(v) for k, v in _world().items()}, dict(HONEST)


# --------------------------------------------------------------------------- scoring
def percentiles(raw):
    return {k: _cell_percentiles(v) for k, v in raw.items()}


def _slots(srcs, meta, q, d, by):
    """Group a type's sources into slots (by operator or by source), then merge slots whose sources
    have identical percentile maps on day d (exact copies). Returns a list of lists of sources."""
    groups: dict[str, list[str]] = {}
    for s in srcs:
        groups.setdefault(meta[s][1] if by == "operator" else s, []).append(s)
    slots: list[list[str]] = []
    for g in groups.values():
        for slot in slots:
            if any(q[(d, s)] == q[(d, t)] for s in g for t in slot):
                slot.extend(g)
                break
        else:
            slots.append(list(g))
    return slots


def _tree_weights(type_share, meta, q, d, by):
    w = {}
    by_type: dict[str, list[str]] = {}
    for s in sorted(meta):
        by_type.setdefault(meta[s][0], []).append(s)
    for t, srcs in by_type.items():
        share = type_share.get(t, 0.0)
        slots = _slots(srcs, meta, q, d, by)
        for slot in slots:
            for s in slot:
                w[s] = share / len(slots) / len(slot)
    tot = sum(w.values())
    return {s: x / tot for s, x in w.items()}


def type_scores(meta, q, d, by="operator"):
    """Per type: person -> within-type score (slot-weighted mean of percentiles)."""
    types = sorted({m[0] for m in meta.values()})
    out = {}
    for t in types:
        w = _tree_weights({t: 1.0}, {s: m for s, m in meta.items() if m[0] == t}, q, d, by)
        out[t] = {p: sum(w[s] * q[(d, s)].get(p, 0.0) for s in w) for p in PEOPLE}
    return out


def pca_shares(meta, q, days):
    """Option C prototype: |PC1 loadings| of the correlation matrix of type scores over (person, day)."""
    types = sorted({m[0] for m in meta.values()})
    cols = {t: [] for t in types}
    for d in days:
        ts = type_scores(meta, q, d)
        for t in types:
            cols[t].extend(ts[t][p] for p in PEOPLE)
    T = len(types)
    R = [[_pearson(cols[a], cols[b]) for b in types] for a in types]
    v = [1.0] * T
    for _ in range(500):  # power iteration; R is positive here, so PC1 is the Perron vector
        v2 = [sum(R[i][j] * v[j] for j in range(T)) for i in range(T)]
        n = math.sqrt(sum(x * x for x in v2))
        v = [x / n for x in v2]
    tot = sum(abs(x) for x in v)
    return {t: abs(x) / tot for t, x in zip(types, v)}


def _pearson(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    sab = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((y - mb) ** 2 for y in b))
    return sab / (sa * sb)


def day_weights(scheme, meta, q, d, frozen=None):
    populated = {m[0] for m in meta.values()}
    if scheme == "N":
        return {s: 1 / len(meta) for s in meta}
    if scheme == "A":
        return _tree_weights({t: A_SHARES.get(t, 0.0) for t in populated}, meta, q, d, "operator")
    if scheme in ("B", "Bsrc"):
        return _tree_weights({t: 1.0 for t in populated}, meta, q, d, "operator" if scheme == "B" else "source")
    if scheme == "Bpin":
        return _tree_weights({t: 1.0 for t in populated & ACTIVE}, meta, q, d, "operator")
    if scheme in ("C", "Cfrz"):
        shares = frozen if scheme == "Cfrz" else pca_shares(meta, q, range(N_DAYS))
        return _tree_weights(shares, meta, q, d, "operator")
    raise ValueError(scheme)


def evaluate(scheme, raw, meta, frozen=None):
    """Returns (period scores of real people, mean weight per source, mean weight per type)."""
    q = percentiles(raw)
    if scheme == "C":  # fit once per evaluation (refit on the scored window), not once per day
        frozen, scheme = pca_shares(meta, q, range(N_DAYS)), "Cfrz"
    score = {p: 0.0 for p in PEOPLE}
    wsum: dict[str, float] = {s: 0.0 for s in meta}
    for d in range(N_DAYS):
        w = day_weights(scheme, meta, q, d, frozen)
        for s, x in w.items():
            wsum[s] += x / N_DAYS
        for p in PEOPLE:
            score[p] += sum(x * q[(d, s)].get(p, 0.0) for s, x in w.items()) / N_DAYS
    tw: dict[str, float] = {}
    for s, x in wsum.items():
        tw[meta[s][0]] = tw.get(meta[s][0], 0.0) + x
    return score, wsum, tw


def rank_of(score, person):
    """0-based rank (0 = most attention), ties by person id, as popindex.index.rank."""
    return sorted(score, key=lambda p: (-score[p], p)).index(person)


# --------------------------------------------------------------------------- attacker
@lru_cache(maxsize=1)
def client():
    """The attacker's client: the mid-table person (ranks 25-35 under B) strongest on mastodon,
    the platform the attacker operates or colludes with."""
    raw, meta = world()
    score, _, _ = evaluate("B", raw, meta)
    order = sorted(score, key=lambda p: (-score[p], p))
    q = percentiles(raw)
    mid = order[25:36]
    return max(mid, key=lambda p: (sum(q[(d, "mastodon")][p] for d in range(N_DAYS)), p))


def add_fakes(raw, meta, k, typ="social", template="mastodon", boost=True, noise=0.3, operator=None, tag="fake"):
    """k fake sources that copy `template`'s counts with independent lognormal noise (so they look
    like real, independent platforms and are never exact copies) and, if `boost`, put the client
    on top. Each declares `typ` and its own operator unless `operator` is given."""
    rng = random.Random(f"{SEED}-{tag}-{typ}-{template}-{k}-{noise}")
    raw, meta, c = dict(raw), dict(meta), client()
    for i in range(k):
        name = f"{tag}{i}"
        meta[name] = (typ, operator or f"{tag}-op{i}")
        for d in range(N_DAYS):
            v = {p: x * math.exp(noise * rng.gauss(0, 1)) for p, x in raw[(d, template)].items()}
            if boost:
                v[c] = 10 * max(v.values())
            raw[(d, name)] = v
    return raw, meta


def mirror(raw, meta, k, template="mastodon"):
    """k exact copies of `template` (a copied platform), each under its own new operator."""
    return add_fakes(raw, meta, k, template=template, boost=False, noise=0.0, tag="mirror")


def relabel(raw, meta, source, typ):
    meta = dict(meta)
    meta[source] = (typ, meta[source][1])
    return raw, meta


def split(raw, meta, source, k, same_operator, noise=0.4, favour=True):
    """Split `source` into k shards (e.g. per-instance / per-language): each person's count is
    divided among shards by persistent person-specific shares plus fresh daily noise, so shards are
    not exact copies. The original source is removed. With `favour`, the operator lists the client
    with their full count in every shard (a "global" account visible on every instance)."""
    rng = random.Random(f"{SEED}-split-{source}-{k}")
    share = {p: [math.exp(rng.gauss(0, 1)) for _ in range(k)] for p in PEOPLE}
    raw, meta = dict(raw), dict(meta)
    typ, op = meta.pop(source)
    for i in range(k):
        name = f"{source}_{i}"
        meta[name] = (typ, op if same_operator else f"{op}-shard{i}")
        for d in range(N_DAYS):
            raw[(d, name)] = {
                p: x * share[p][i] / sum(share[p]) * math.exp(noise * rng.gauss(0, 1)) for p, x in raw[(d, source)].items()
            }
            if favour:
                raw[(d, name)][client()] = raw[(d, source)][client()]
    for d in range(N_DAYS):
        del raw[(d, source)]
    return raw, meta


def consensus_fakes(raw, meta, k, typ="social", noise=0.3):
    """Fakes aimed at Option C: each copies the cross-type consensus (mean percentile over the
    honest consumption and news platforms) with noise, client on top, declared `typ`. Raising the
    attacked type's correlation with the other types raises its PC1 loading."""
    rng = random.Random(f"{SEED}-cons-{typ}-{k}")
    q = percentiles({kk: v for kk, v in raw.items() if kk[1] in HONEST})
    others = [s for s, m in HONEST.items() if m[0] != typ]
    raw, meta, c = dict(raw), dict(meta), client()
    for i in range(k):
        name = f"cons{i}"
        meta[name] = (typ, f"cons-op{i}")
        for d in range(N_DAYS):
            v = {p: math.exp(4 * sum(q[(d, s)][p] for s in others) / len(others) + noise * rng.gauss(0, 1)) for p in PEOPLE}
            v[c] = 10 * max(v.values())
            raw[(d, name)] = v
    return raw, meta


def noise_fakes(raw, meta, k, typ="news"):
    """Fakes aimed at Option C from the other side: k sources declared `typ` (a rival type) whose
    order is pure noise, unrelated to anyone's attention. They lower the rival type's correlation
    with the other types, so a data-derived scheme moves weight away from it."""
    rng = random.Random(f"{SEED}-noise-{typ}-{k}")
    raw, meta = dict(raw), dict(meta)
    for i in range(k):
        name = f"noise{i}"
        meta[name] = (typ, f"noise-op{i}")
        for d in range(N_DAYS):
            raw[(d, name)] = {p: rng.random() for p in PEOPLE}
    return raw, meta


def outcome(scheme, raw, meta, frozen=None):
    """(client rank, client score, weight per type, total weight of non-honest sources)."""
    score, ws, tw = evaluate(scheme, raw, meta, frozen)
    c = client()
    return rank_of(score, c), score[c], tw, sum(x for s, x in ws.items() if s not in HONEST)
