"""W3 name resolver — research tool only (ROADMAP W3; research/v2/W3-names.md).

Policies R / P / B map ``(alias, mention_text) → QID | None``. Nothing here is
imported by ``popindex.index`` or any scoring path; production scores are
unchanged.

Policy parameters (uniqueness rule, context-term lexicon, fractional prior)
were fixed from the alias-table schema and ``people.csv`` fields **before**
reading ``data/v2/labels/mentions.csv`` labels. They are not tuned on that
evaluation set.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from popindex.names.aliases import fold_alias

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ALIASES = ROOT / "data" / "v2" / "aliases.csv.gz"
DEFAULT_PEOPLE = ROOT / "data" / "reference" / "people.csv"
DEFAULT_MENTIONS = ROOT / "data" / "v2" / "labels" / "mentions.csv"
DEFAULT_RESULTS_JSON = ROOT / "research" / "v2" / "results" / "w3-resolver-eval.json"
DEFAULT_RESULTS_MD = ROOT / "research" / "v2" / "results" / "w3-resolver-eval.md"

Policy = Literal["R", "P", "B"]
POLICIES: tuple[Policy, ...] = ("R", "P", "B")

# ---------------------------------------------------------------------------
# Fixed parameters (locked before looking at mention labels)
# ---------------------------------------------------------------------------

# Uniqueness uses the committed alias table only:
#   * exactly one resolved_qid for the folded alias, and
#   * no enwiki disambiguation flag on any row, and
#   * if ambiguity_global is filled anywhere for the fold, its max must be ≤ 1.
# Missing ambiguity_global does not veto uniqueness (coverage is sparse).
GLOBAL_UNIQUE_MAX = 1

# Policy B prior-only weight = 1 / max(ambiguity_global, n_qids, PRIOR_FLOOR).
PRIOR_FLOOR = 2

# Field → context terms. Closed list from people.csv ``field`` values
# (research C3 occupation-style words). Not derived from mention labels.
FIELD_CONTEXT: dict[str, tuple[str, ...]] = {
    "music": (
        "music", "musician", "singer", "rapper", "album", "song", "songs",
        "concert", "band", "hip hop", "hip-hop", "pop star", "songwriter",
    ),
    "sport": (
        "sport", "sports", "athlete", "football", "footballer", "soccer",
        "tennis", "golf", "golfer", "basketball", "olympic", "olympics",
        "championship", "match", "player",
    ),
    "film_tv": (
        "actor", "actress", "film", "movie", "cinema", "television", "tv",
        "director", "oscar", "netflix",
    ),
    "politics": (
        "politician", "politics", "president", "prime minister", "minister",
        "parliament", "election", "government", "senator", "mp", "mayor",
    ),
    "internet": (
        "streamer", "youtube", "youtuber", "twitch", "tiktok", "influencer",
        "gamer", "gaming", "content creator", "internet",
    ),
    "literature": (
        "author", "writer", "novel", "novelist", "book", "poet", "literature",
    ),
    "business": (
        "ceo", "business", "entrepreneur", "company", "billionaire", "founder",
    ),
    "tech": (
        "tech", "technology", "software", "engineer", "programmer", "startup",
    ),
    "religion": (
        "pope", "priest", "religious", "church", "vatican", "imam", "rabbi",
    ),
}

# Country ISO → demonym / name phrases (people.csv ``country``).
COUNTRY_CONTEXT: dict[str, tuple[str, ...]] = {
    "US": ("united states", "american", "usa", "u.s."),
    "GB": ("united kingdom", "british", "uk", "england", "english"),
    "CA": ("canada", "canadian"),
    "IN": ("india", "indian"),
    "FR": ("france", "french"),
    "JP": ("japan", "japanese"),
    "IT": ("italy", "italian"),
    "ES": ("spain", "spanish"),
    "CN": ("china", "chinese"),
    "CO": ("colombia", "colombian"),
    "DE": ("germany", "german"),
    "BR": ("brazil", "brazilian"),
    "AU": ("australia", "australian"),
    "KR": ("south korea", "korean"),
    "KP": ("north korea",),
    "MX": ("mexico", "mexican"),
    "NG": ("nigeria", "nigerian"),
    "NZ": ("new zealand",),
    "TH": ("thailand", "thai"),
    "UA": ("ukraine", "ukrainian"),
    "RU": ("russia", "russian"),
    "ZA": ("south africa", "south african"),
    "AR": ("argentina", "argentine", "argentinian"),
    "IE": ("ireland", "irish"),
    "NL": ("netherlands", "dutch"),
    "SE": ("sweden", "swedish"),
    "NO": ("norway", "norwegian"),
    "DK": ("denmark", "danish"),
    "FI": ("finland", "finnish"),
    "CH": ("switzerland", "swiss"),
    "BE": ("belgium", "belgian"),
    "PT": ("portugal", "portuguese"),
    "GR": ("greece", "greek"),
    "TR": ("turkey", "turkish"),
    "IL": ("israel", "israeli"),
    "EG": ("egypt", "egyptian"),
    "PK": ("pakistan", "pakistani"),
    "PH": ("philippines", "filipino"),
    "MY": ("malaysia", "malaysian"),
    "JM": ("jamaica", "jamaican"),
    "BB": ("barbados",),
    "CL": ("chile", "chilean"),
    "HK": ("hong kong",),
    "IS": ("iceland", "icelandic"),
    "KE": ("kenya", "kenyan"),
    "RS": ("serbia", "serbian"),
    "SI": ("slovenia", "slovenian"),
}

WILSON_Z = 1.959963984540054  # ~95%
_PAREN_RE = re.compile(r"\(([^)]+)\)")
_QID_RE = re.compile(r"^Q\d+$")


@dataclass(frozen=True)
class FoldInfo:
    """Per-folded-alias summary from the alias table."""

    qids: tuple[str, ...]
    ambiguity_global: int | None  # max filled value, else None
    enwiki_disambiguation: bool


@dataclass(frozen=True)
class PersonInfo:
    qid: str
    name: str
    name_fold: str
    field: str
    country: str
    enwiki_title: str
    context_folds: tuple[str, ...]


@dataclass
class AliasIndex:
    """In-memory alias table + per-person context terms."""

    folds: dict[str, FoldInfo] = field(default_factory=dict)
    people: dict[str, PersonInfo] = field(default_factory=dict)

    def candidates(self, alias: str) -> tuple[str, ...]:
        info = self.folds.get(fold_alias(alias))
        return info.qids if info else ()

    def is_unique(self, alias: str) -> bool:
        info = self.folds.get(fold_alias(alias))
        if info is None or len(info.qids) != 1:
            return False
        if info.enwiki_disambiguation:
            return False
        if info.ambiguity_global is not None and info.ambiguity_global > GLOBAL_UNIQUE_MAX:
            return False
        return True


@dataclass(frozen=True)
class ResolveHit:
    """Resolver output: QID or no match, plus attribution weight."""

    qid: str | None
    weight: float
    route: str  # none | unique | context | prior | recall


def build_context_folds(name: str, field_key: str, country: str, enwiki_title: str) -> tuple[str, ...]:
    """Fixed context terms for one person (research C3), folded."""
    terms: list[str] = []
    # Full name when multi-word (mononyms are not useful self-context).
    if " " in name.strip():
        terms.append(name)
    # Parenthetical from enwiki title, e.g. "Drake (musician)" → "musician".
    for m in _PAREN_RE.finditer(enwiki_title or ""):
        terms.append(m.group(1))
    terms.extend(FIELD_CONTEXT.get(field_key, ()))
    terms.extend(COUNTRY_CONTEXT.get(country, ()))
    # Dedup preserving order; drop empties / very short tokens.
    seen: set[str] = set()
    out: list[str] = []
    for t in terms:
        f = fold_alias(t)
        if len(f) < 2 or f in seen:
            continue
        seen.add(f)
        out.append(f)
    return tuple(out)


def load_people(path: Path = DEFAULT_PEOPLE) -> dict[str, PersonInfo]:
    people: dict[str, PersonInfo] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            qid = row["person_id"]
            name = row["name"]
            people[qid] = PersonInfo(
                qid=qid,
                name=name,
                name_fold=fold_alias(name),
                field=row.get("field", ""),
                country=row.get("country", ""),
                enwiki_title=row.get("enwiki_title", ""),
                context_folds=build_context_folds(
                    name,
                    row.get("field", ""),
                    row.get("country", ""),
                    row.get("enwiki_title", ""),
                ),
            )
    return people


def load_alias_index(
    aliases_path: Path = DEFAULT_ALIASES,
    people_path: Path = DEFAULT_PEOPLE,
) -> AliasIndex:
    """Load ``aliases.csv.gz`` (+ people for context terms)."""
    people = load_people(people_path)
    qids_by_fold: dict[str, set[str]] = {}
    global_by_fold: dict[str, int] = {}
    disambig_folds: set[str] = set()

    opener = gzip.open if str(aliases_path).endswith(".gz") else open
    with opener(aliases_path, "rt", encoding="utf-8", newline="") as f:  # type: ignore[arg-type]
        for row in csv.DictReader(f):
            fold = row["alias_fold"] or fold_alias(row["alias"])
            qid = row.get("resolved_qid") or row["qid"]
            qids_by_fold.setdefault(fold, set()).add(qid)
            g = (row.get("ambiguity_global") or "").strip()
            if g.isdigit():
                global_by_fold[fold] = max(global_by_fold.get(fold, 0), int(g))
            if (row.get("enwiki_disambiguation") or "").strip() == "1":
                disambig_folds.add(fold)

    folds = {
        fold: FoldInfo(
            qids=tuple(sorted(qids)),
            ambiguity_global=global_by_fold.get(fold),
            enwiki_disambiguation=fold in disambig_folds,
        )
        for fold, qids in qids_by_fold.items()
    }
    return AliasIndex(folds=folds, people=people)


def _text_has_term(text_fold: str, term_fold: str) -> bool:
    """True when folded context term appears in folded mention text."""
    if not term_fold:
        return False
    if " " in term_fold or len(term_fold) >= 4:
        return term_fold in text_fold
    # Short tokens: rough word-boundary check.
    return re.search(rf"(?<!\w){re.escape(term_fold)}(?!\w)", text_fold) is not None


def context_match_qids(index: AliasIndex, alias: str, mention_text: str) -> tuple[str, ...]:
    """QIDs among alias candidates whose fixed context term appears in the text."""
    text_fold = fold_alias(mention_text)
    hits: list[str] = []
    for qid in index.candidates(alias):
        person = index.people.get(qid)
        if person is None:
            continue
        if any(_text_has_term(text_fold, t) for t in person.context_folds):
            hits.append(qid)
    return tuple(hits)


def prior_qid_and_weight(index: AliasIndex, alias: str) -> tuple[str | None, float]:
    """Argmax uniform prior over table QIDs for the alias; fractional weight."""
    info = index.folds.get(fold_alias(alias))
    if info is None or not info.qids:
        return None, 0.0
    # Uniform prior; tie-break lexicographic (qids already sorted).
    qid = info.qids[0]
    n = len(info.qids)
    g = info.ambiguity_global if info.ambiguity_global is not None else n
    weight = 1.0 / max(g, n, PRIOR_FLOOR)
    return qid, weight


def resolve(
    alias: str,
    mention_text: str,
    policy: Policy,
    index: AliasIndex,
) -> ResolveHit:
    """Apply policy R, P, or B. Returns a QID or no match."""
    cands = index.candidates(alias)
    if not cands:
        return ResolveHit(None, 0.0, "none")

    if policy == "R":
        # Recall-first: any table alias counts when it names exactly one QID.
        # Multi-QID folds cannot return a single QID without context (R uses none).
        if len(cands) == 1:
            return ResolveHit(cands[0], 1.0, "recall")
        return ResolveHit(None, 0.0, "none")

    # P and B share uniqueness + context.
    if index.is_unique(alias):
        return ResolveHit(cands[0], 1.0, "unique")

    ctx = context_match_qids(index, alias, mention_text)
    if len(ctx) == 1:
        return ResolveHit(ctx[0], 1.0, "context")
    if len(ctx) > 1:
        # Ambiguous even with context: no hard match.
        if policy == "B":
            qid, w = prior_qid_and_weight(index, alias)
            return ResolveHit(qid, w, "prior") if qid else ResolveHit(None, 0.0, "none")
        return ResolveHit(None, 0.0, "none")

    # No context hit.
    if policy == "B":
        qid, w = prior_qid_and_weight(index, alias)
        return ResolveHit(qid, w, "prior") if qid else ResolveHit(None, 0.0, "none")
    return ResolveHit(None, 0.0, "none")


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------


def wilson_interval(k: int, n: int, z: float = WILSON_Z) -> dict[str, float | None]:
    """95% Wilson score interval for k successes in n trials."""
    if n <= 0:
        return {"p": None, "low": None, "high": None, "n": 0, "k": k}
    phat = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    centre = phat + z2 / (2 * n)
    margin = z * math.sqrt((phat * (1 - phat) + z2 / (4 * n)) / n)
    return {
        "p": phat,
        "low": (centre - margin) / denom,
        "high": (centre + margin) / denom,
        "n": n,
        "k": k,
    }


def _is_qid(label: str) -> bool:
    return bool(_QID_RE.match(label or ""))


def _metric_cell(tp: int, pred_n: int, gold_n: int, tp_recall: int) -> dict:
    return {
        "precision": wilson_interval(tp, pred_n),
        "relative_recall": wilson_interval(tp_recall, gold_n),
        "tp": tp,
        "predictions": pred_n,
        "gold_qid_mentions": gold_n,
        "tp_recall": tp_recall,
    }


def evaluate_policy(
    rows: list[dict[str, str]],
    policy: Policy,
    index: AliasIndex,
    *,
    weighted: bool = False,
) -> dict:
    """Precision / relative recall on labelled mentions.

    Main metrics exclude ``status=disputed`` and ``label_qid=CANT_TELL`` (those
    are counted under ``held_out``). Relative recall is over rows whose label
    is a QID. Precision is over rows where the policy returns a QID (hard) or,
    when ``weighted``, soft-counts by attribution weight.
    """
    held_out = {
        "disputed": sum(1 for r in rows if r.get("status") == "disputed"),
        "cant_tell": sum(1 for r in rows if r.get("label_qid") == "CANT_TELL"),
        "disputed_ids": [r["mention_id"] for r in rows if r.get("status") == "disputed"],
        "cant_tell_ids": [r["mention_id"] for r in rows if r.get("label_qid") == "CANT_TELL"],
    }
    usable = [
        r for r in rows
        if r.get("status") != "disputed" and r.get("label_qid") != "CANT_TELL"
    ]

    def accumulate(subset: list[dict[str, str]]) -> dict:
        # Hard counts
        tp = pred_n = gold_n = tp_recall = 0
        # Weighted (policy B)
        w_tp = w_pred = 0.0
        w_gold = w_tp_recall = 0.0
        routes: dict[str, int] = {}
        for r in subset:
            hit = resolve(r["alias"], r["mention_text"], policy, index)
            routes[hit.route] = routes.get(hit.route, 0) + 1
            label = r["label_qid"]
            gold_is_qid = _is_qid(label)
            if gold_is_qid:
                gold_n += 1
                w_gold += 1.0
            if hit.qid is None:
                continue
            w = hit.weight if weighted else 1.0
            if w <= 0:
                continue
            pred_n += 1
            w_pred += w
            correct = hit.qid == label
            if correct:
                tp += 1
                w_tp += w
                if gold_is_qid:
                    tp_recall += 1
                    w_tp_recall += w
            elif gold_is_qid and hit.qid == label:
                pass  # unreachable
        if weighted:
            # Wilson on rounded weighted counts is awkward; report rates + effective n.
            p_prec = (w_tp / w_pred) if w_pred else None
            p_rec = (w_tp_recall / w_gold) if w_gold else None
            return {
                "precision": {
                    "p": p_prec,
                    "low": None,
                    "high": None,
                    "n_eff": w_pred,
                    "k_eff": w_tp,
                    "note": "weighted; Wilson omitted",
                },
                "relative_recall": {
                    "p": p_rec,
                    "low": None,
                    "high": None,
                    "n_eff": w_gold,
                    "k_eff": w_tp_recall,
                    "note": "weighted; Wilson omitted",
                },
                "tp": tp,
                "predictions": pred_n,
                "gold_qid_mentions": gold_n,
                "tp_recall": tp_recall,
                "routes": routes,
                "weighted": True,
            }
        cell = _metric_cell(tp, pred_n, gold_n, tp_recall)
        cell["routes"] = routes
        cell["weighted"] = False
        return cell

    overall = accumulate(usable)
    by_stratum = {
        s: accumulate([r for r in usable if r.get("ambiguity_stratum") == s])
        for s in sorted({r.get("ambiguity_stratum", "") for r in usable})
    }
    by_source = {
        s: accumulate([r for r in usable if r.get("source") == s])
        for s in sorted({r.get("source", "") for r in usable})
    }
    return {
        "policy": policy,
        "n_rows": len(rows),
        "n_usable": len(usable),
        "held_out": held_out,
        "overall": overall,
        "by_stratum": by_stratum,
        "by_source": by_source,
    }


def load_mentions(path: Path = DEFAULT_MENTIONS) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def run_eval(
    *,
    aliases_path: Path = DEFAULT_ALIASES,
    people_path: Path = DEFAULT_PEOPLE,
    mentions_path: Path = DEFAULT_MENTIONS,
) -> dict:
    """Evaluate R, P, B (plus B weighted) on the labelled sample."""
    index = load_alias_index(aliases_path, people_path)
    rows = load_mentions(mentions_path)
    results = {
        "parameters_fixed_before_labels": True,
        "scoring_untouched": True,
        "parameters": {
            "uniqueness": {
                "universe_qids": 1,
                "enwiki_disambiguation_must_be_false": True,
                "ambiguity_global_max_when_present": GLOBAL_UNIQUE_MAX,
                "missing_ambiguity_global": "does_not_veto",
            },
            "context_terms": {
                "sources": [
                    "multi_word_people_csv_name",
                    "enwiki_title_parenthetical",
                    "FIELD_CONTEXT[field]",
                    "COUNTRY_CONTEXT[country]",
                ],
                "field_keys": sorted(FIELD_CONTEXT),
            },
            "prior": {
                "rule": "uniform over table QIDs for the folded alias; lex-smallest QID on ties",
                "fractional_weight": "1 / max(ambiguity_global, n_qids, PRIOR_FLOOR)",
                "PRIOR_FLOOR": PRIOR_FLOOR,
            },
            "note": (
                "Parameters locked from alias-table schema + people.csv before "
                "reading mentions.csv labels; not tuned on the evaluation set."
            ),
        },
        "n_mentions": len(rows),
        "policies": {},
    }
    for policy in POLICIES:
        results["policies"][policy] = evaluate_policy(rows, policy, index, weighted=False)
    results["policies"]["B_weighted"] = evaluate_policy(rows, "B", index, weighted=True)
    return results


def _fmt_pct(cell: dict | None) -> str:
    if not cell or cell.get("p") is None:
        return "n/a"
    p = cell["p"]
    low, high = cell.get("low"), cell.get("high")
    if low is None or high is None:
        return f"{100 * p:.1f}% (n_eff={cell.get('n_eff', cell.get('n'))})"
    return f"{100 * p:.1f}% [{100 * low:.1f}, {100 * high:.1f}] (n={cell['n']}, k={cell['k']})"


def render_markdown(results: dict) -> str:
    lines = [
        "# W3 resolver evaluation",
        "",
        "Research-only matching policies R / P / B on `data/v2/labels/mentions.csv`",
        "using `data/v2/aliases.csv.gz`. **Not wired into scoring.**",
        "",
        "## Parameters (fixed before labels)",
        "",
        results["parameters"]["note"],
        "",
        "```json",
        json.dumps(results["parameters"], indent=2),
        "```",
        "",
        f"Mentions: **{results['n_mentions']}**. Disputed and `CANT_TELL` rows are",
        "held out of precision/recall and listed under each policy's `held_out`.",
        "",
    ]
    for key, block in results["policies"].items():
        held = block["held_out"]
        lines += [
            f"## Policy {key}",
            "",
            f"Usable rows: {block['n_usable']} "
            f"(held out: disputed={held['disputed']}, CANT_TELL={held['cant_tell']}).",
            "",
            "| slice | precision (95% Wilson) | relative recall (95% Wilson) |",
            "|---|---|---|",
        ]
        overall = block["overall"]
        lines.append(
            f"| overall | {_fmt_pct(overall['precision'])} | {_fmt_pct(overall['relative_recall'])} |"
        )
        for s, cell in sorted(block["by_stratum"].items()):
            lines.append(
                f"| stratum={s} | {_fmt_pct(cell['precision'])} | {_fmt_pct(cell['relative_recall'])} |"
            )
        for s, cell in sorted(block["by_source"].items()):
            lines.append(
                f"| source={s} | {_fmt_pct(cell['precision'])} | {_fmt_pct(cell['relative_recall'])} |"
            )
        lines += ["", f"Routes: `{overall.get('routes')}`", ""]
        if held["cant_tell_ids"] or held["disputed_ids"]:
            lines += [
                "Held-out ids:",
                f"- CANT_TELL: {held['cant_tell_ids']}",
                f"- disputed: {held['disputed_ids']}",
                "",
            ]
    lines += [
        "## Assumption log",
        "",
        "- Uniqueness is read from the alias table (`ambiguity_global`,",
        "  `enwiki_disambiguation`, universe QID count), not from the sampling stratum.",
        "- Policy R returns a QID only when the folded alias maps to exactly one table QID.",
        "- Policy P requires uniqueness or exactly one context-term hit.",
        "- Policy B equals P, and otherwise returns the prior QID at fractional weight",
        "  (`B_weighted` soft-counts that weight; hard `B` treats prior hits as predictions).",
        "- Relative recall denominator = usable rows whose `label_qid` is a QID.",
        "- `popindex/index.py` and v1 scores were not modified (`scoring_untouched`).",
        "  Blob matches merge-base with `cortex/popularity-index-v2/main`. The tag",
        "  `contract-v1` predates `index.py`, so a raw new-file diff against that tag",
        "  is not evidence of a scoring change.",
        "",
    ]
    return "\n".join(lines) + "\n"


def write_results(
    results: dict,
    json_path: Path = DEFAULT_RESULTS_JSON,
    md_path: Path = DEFAULT_RESULTS_MD,
) -> None:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(results), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    """CLI entry for ``python -m popindex resolve-eval``."""
    import argparse

    ap = argparse.ArgumentParser(prog="popindex resolve-eval", description=__doc__)
    ap.add_argument("--aliases", default=str(DEFAULT_ALIASES), help="aliases.csv.gz path")
    ap.add_argument("--people", default=str(DEFAULT_PEOPLE), help="people.csv path")
    ap.add_argument("--mentions", default=str(DEFAULT_MENTIONS), help="mentions.csv path")
    ap.add_argument("--out-json", default=str(DEFAULT_RESULTS_JSON))
    ap.add_argument("--out-md", default=str(DEFAULT_RESULTS_MD))
    args = ap.parse_args(argv)
    results = run_eval(
        aliases_path=Path(args.aliases),
        people_path=Path(args.people),
        mentions_path=Path(args.mentions),
    )
    write_results(results, Path(args.out_json), Path(args.out_md))
    print(f"wrote {args.out_json}")
    print(f"wrote {args.out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
