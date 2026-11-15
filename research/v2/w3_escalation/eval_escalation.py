"""W3 escalation eval: P vs cheaper middle options vs an L-style linker.

Research-only (task r-w3-escalate). Reads the labelled sample
``data/v2/labels/mentions.csv``, the alias table via ``popindex.resolve`` and the
Wikidata cache written by ``fetch_wikidata.py``. Offline and deterministic.
Writes ``research/v2/results/w3-escalation-eval.{json,md}``. Does not touch
scoring code or P's pinned parameters.

    uv run python research/v2/w3_escalation/eval_escalation.py

Options measured
----------------
P   Pinned policy P (``popindex.resolve``, parameters_sha256 unchanged).
P-C2  P with research C2 as written: an alias is unique only if no *other*
    Wikidata item (among the top-20 ``wbsearchentities`` hits) carries it as
    its exact English label or alias. Otherwise identical to P (same context
    terms). Mechanical: it fills the sparse ``ambiguity_global`` column, it
    does not tune anything.
M1  P with research C3 as written: context terms also include the English
    labels of the person's one-hop Wikidata items (occupation P106, member of
    P463, team P54, party P102, record label P264, spouse/partner/family,
    notable work P800, nickname/pseudonym, citizenship P27, position P39,
    sport P641, genre P136) and the words of their Wikidata description.
    Mechanical: no term was chosen by looking at the labels.
M2  M1 plus a name-boundary rule applied before every route (also "unique"):
    a single-word alias must appear capitalised as written (accents folded, case kept)
    and must not be glued to a neighbouring capitalised word that turns it
    into a longer name, unless that longer name is itself an alias of the same
    person. **Designed after reading P's errors on this same sample**, so its
    numbers are optimistic.
L   L-style linker proxy (OpenTapioca-like: candidate generation over all of
    Wikidata + popularity prior + context compatibility). Candidates = top-20
    ``wbsearchentities`` hits for the alias plus the index candidates. Score =
    number of the candidate's context features (one-hop labels, description
    words, other label words; index people also get P's terms) found in the
    text; ties broken by sitelink count (popularity prior). Same name-boundary
    gate as M2. The mention is credited to an index person only if that person
    wins. A real pinned model (OpenTapioca, ReFinED) could not be run: see the
    results file. Also designed after reading P's errors.

Recall is reported two ways:
* ``recall_all``  - denominator = every usable row whose label is a QID (the
  resolver-eval definition behind the 0.50 figure);
* ``recall_index`` - denominator = rows whose labelled QID is a candidate of the
  alias in the alias table, i.e. mentions of an index person by that name.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from popindex import resolve as R  # noqa: E402
from popindex.names.aliases import fold_alias  # noqa: E402

CACHE = Path(__file__).with_name("wikidata_cache.json")
OUT_JSON = ROOT / "research/v2/results/w3-escalation-eval.json"
OUT_MD = ROOT / "research/v2/results/w3-escalation-eval.md"

STOP = {
    "the", "and", "from", "with", "born", "known", "also", "former", "united", "states",
    "american", "british", "who", "for", "was", "his", "her", "this", "that", "into",
    "of", "in", "a", "an", "an", "by", "on", "to", "or", "at", "as",
}
OPTIONS = ("P", "P-C2", "M1", "M2", "L")


def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9][a-z0-9'&.-]+", fold_alias(s)) if len(w) >= 4 and w not in STOP}


def _strip_accents_keep_case(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


class Env:
    def __init__(self) -> None:
        self.idx = R.load_alias_index()
        c = json.loads(CACHE.read_text(encoding="utf-8"))
        self.search: dict[str, list[str]] = c["search"]
        self.facts: dict[str, dict] = c["facts"]
        self.hop_labels: dict[str, str] = c["hop_labels"]
        self.retrieved = c["retrieved"]
        # alias folds per QID (to accept "Prince Harry", "Tiger Woods" ...)
        self.folds_by_qid: dict[str, set[str]] = {}
        for fold, info in self.idx.folds.items():
            for q in info.qids:
                self.folds_by_qid.setdefault(q, set()).add(fold)

    def hop_terms(self, qid: str) -> set[str]:
        f = self.facts.get(qid, {})
        out = set()
        for h in f.get("hops", []):
            lab = h[5:] if h.startswith("TEXT:") else self.hop_labels.get(h, "")
            lab = fold_alias(lab)
            if len(lab) >= 3 and lab not in STOP:
                out.add(lab)
        return out | _words(f.get("description", ""))

    def features(self, qid: str, alias_fold: str) -> set[str]:
        f = self.facts.get(qid, {})
        feats = self.hop_terms(qid) | (_words(f.get("label", "")) - set(alias_fold.split()))
        p = self.idx.people.get(qid)
        if p is not None:
            feats |= set(p.context_folds)
        return feats


def has(text_fold: str, term: str) -> bool:
    return R._text_has_term(text_fold, term)  # same matcher P uses


def name_gate(env: Env, alias: str, text: str, qids: tuple[str, ...]) -> bool:
    """True if some occurrence of ``alias`` is a standalone, capitalised name.

    Applies to single-word aliases only (mononyms, nicknames, surnames); a
    multi-word alias is already a full name and passes.
    """
    if len(alias.split()) > 1:
        return True
    t = _strip_accents_keep_case(text)
    a = _strip_accents_keep_case(alias)
    ok_long = set().union(*(env.folds_by_qid.get(q, set()) for q in qids)) if qids else set()
    for m in re.finditer(rf"(?<![\w-]){re.escape(a)}(?![\w-])", t):
        before = re.search(r"([A-Z][\w'.]*)\s+$", t[: m.start()])
        after = re.match(r"\s+([A-Z][\w'.]*)", t[m.end():])
        longer = []
        if before and not t[: m.start()].rstrip().endswith((":", ".", "—", "-", "|", "!", "?")):
            longer.append(before.group(1) + " " + a)
        if after:
            longer.append(a + " " + after.group(1))
        if not longer or any(fold_alias(x) in ok_long for x in longer):
            return True
    return False


def run_option(env: Env, opt: str, alias: str, text: str) -> str | None:
    idx = env.idx
    cands = idx.candidates(alias)
    if not cands:
        return None
    if opt == "P":
        hit = R.resolve(alias, text, "P", idx)
        return hit.qid if hit.weight == 1.0 else None
    if opt == "P-C2":
        af = fold_alias(alias)
        others = [q for q in env.search.get(alias, []) if q not in cands and (
            fold_alias(env.facts.get(q, {}).get("label", "")) == af
            or af in {fold_alias(x) for x in env.facts.get(q, {}).get("aliases", [])})]
        if idx.is_unique(alias) and not others:
            return cands[0]
        ctx = R.context_match_qids(idx, alias, text)
        return ctx[0] if len(ctx) == 1 else None
    if opt in ("M2", "L") and not name_gate(env, alias, text, cands):
        return None
    tf = fold_alias(text)
    af = fold_alias(alias)
    if opt in ("M1", "M2"):
        if idx.is_unique(alias):
            return cands[0]
        ctx = [q for q in cands
               if any(has(tf, t) for t in set(idx.people[q].context_folds) | env.hop_terms(q))]
        return ctx[0] if len(ctx) == 1 else None
    # L: whole-Wikidata competition
    pool = list(dict.fromkeys(list(env.search.get(alias, [])) + list(cands)))
    best, best_key = None, None
    for q in pool:
        score = sum(1 for t in env.features(q, af) if has(tf, t))
        key = (score, env.facts.get(q, {}).get("sitelinks", 0))
        if best_key is None or key > best_key:
            best, best_key = q, key
    return best if best in cands else None


def cell(pairs: list[tuple[str | None, str]], index_gold: list[bool]) -> dict:
    pred_n = sum(1 for p, _ in pairs if p)
    tp = sum(1 for p, g in pairs if p and p == g)
    gold_all = sum(1 for _, g in pairs if R._is_qid(g))
    gold_idx = sum(index_gold)
    tp_idx = sum(1 for (p, g), ig in zip(pairs, index_gold) if ig and p == g)
    def w(k: int, n: int) -> dict:
        ci = R.wilson_interval(k, n)
        return {"p": (k / n) if n else None, "k": k, "n": n, "low": ci["low"], "high": ci["high"]}
    return {"precision": w(tp, pred_n), "recall_all": w(tp, gold_all), "recall_index": w(tp_idx, gold_idx)}


def main() -> int:
    env = Env()
    rows = [r for r in R.load_mentions() if r.get("status") != "disputed" and r["label_qid"] != "CANT_TELL"]
    preds = {o: [run_option(env, o, r["alias"], r["mention_text"]) for r in rows] for o in OPTIONS}
    index_gold = [r["label_qid"] in env.idx.candidates(r["alias"]) for r in rows]
    slices = {"overall": lambda r: True}
    for s in ("ambiguous", "unambiguous"):
        slices[f"stratum={s}"] = lambda r, s=s: r["ambiguity_stratum"] == s
    for s in sorted({r["source"] for r in rows}):
        slices[f"ambiguous, source={s}"] = lambda r, s=s: r["ambiguity_stratum"] == "ambiguous" and r["source"] == s
    results: dict = {}
    for o in OPTIONS:
        results[o] = {}
        for name, f in slices.items():
            ii = [i for i, r in enumerate(rows) if f(r)]
            results[o][name] = cell([(preds[o][i], rows[i]["label_qid"]) for i in ii], [index_gold[i] for i in ii])
    changes = {
        o: [{"id": r["mention_id"], "alias": r["alias"], "source": r["source"], "gold": r["label_qid"],
             "P": preds["P"][i], o: preds[o][i]}
            for i, r in enumerate(rows) if preds[o][i] != preds["P"][i]]
        for o in OPTIONS if o != "P"
    }
    out = {
        "n_usable": len(rows),
        "wikidata_retrieved": env.retrieved,
        "p_parameters_sha256": R.parameters_sha256(R.policy_parameters()),
        "results": results,
        "changes_vs_P": changes,
    }
    OUT_JSON.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    OUT_MD.write_text(render(out), encoding="utf-8")
    print(render(out))
    return 0


def _f(c: dict) -> str:
    if c["p"] is None:
        return "n/a"
    return f"{100*c['p']:.1f}% [{100*c['low']:.1f}, {100*c['high']:.1f}] ({c['k']}/{c['n']})"


def render(out: dict) -> str:
    L = ["# W3 escalation eval: P vs middle options vs L-style linker", "",
         "Generated by `research/v2/w3_escalation/eval_escalation.py` (research only, not wired into scoring).",
         f"Usable labelled mentions: {out['n_usable']} (CANT_TELL held out). Wikidata facts retrieved "
         f"{out['wikidata_retrieved']}. P's `parameters_sha256` = `{out['p_parameters_sha256']}` (unchanged).",
         "Intervals: 95% Wilson. `recall_all` = denominator of every row labelled with a QID (the resolver-eval "
         "definition); `recall_index` = rows whose labelled QID is the index person the alias points to.", ""]
    for o in OPTIONS:
        L += [f"## {o}", "", "| slice | precision | recall_all | recall_index |", "|---|---|---|---|"]
        for name, c in out["results"][o].items():
            L.append(f"| {name} | {_f(c['precision'])} | {_f(c['recall_all'])} | {_f(c['recall_index'])} |")
        L.append("")
    L += ["## Mentions whose outcome differs from P", ""]
    for o, ch in out["changes_vs_P"].items():
        L.append(f"### {o} ({len(ch)} rows)")
        L.append("")
        for c in ch:
            mark = "fixed" if c[o] == c["gold"] else ("broke" if c["P"] == c["gold"] else "changed, still wrong")
            L.append(f"- {c['id']} {c['source']} `{c['alias']}` gold={c['gold']} P={c['P']} {o}={c[o]} ({mark})")
        L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    raise SystemExit(main())
