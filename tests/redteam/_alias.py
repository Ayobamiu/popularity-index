"""R2-8 / A5 harness: alias hijacking and fake handles (redteam/REPORT.md, Round 2).

Runs against the real code and committed data only:

* v1's GDELT match rule: ``fold`` and ``parse_gkg_zip`` imported from
  ``scripts/refresh_gdelt.py`` (the code that built the committed snapshot),
  driven by a tiny GKG-shaped zip written to a temp dir.
* v1 scoring on the committed September 2026 snapshots (``tests/redteam/_real.py``).
* The W3 resolver (``popindex/resolve.py``) on a *fixture copy* of
  ``data/v2/aliases.csv.gz`` with attacker rows appended, evaluated on the
  committed labelled sample ``data/v2/labels/mentions.csv``.

Nothing here touches scoring code. The resolver is research-only today, so (b) and
(c) are prospective: "what would move if GDELT counts were attributed through the
resolver". Their rank effect is modelled by moving the measured share of the
victim's GDELT counts, and compared with the single-platform pump bound (attack 7).

Run ``uv run python -m tests.redteam._alias`` to print every number in the report.
"""

from __future__ import annotations

import csv
import gzip
import importlib.util
import zipfile
from functools import lru_cache
from pathlib import Path

from popindex.resolve import (
    DEFAULT_ALIASES,
    DEFAULT_MENTIONS,
    POLICIES,
    evaluate_policy,
    load_alias_index,
    load_mentions,
    resolve,
)
from tests.redteam._real import END, START, load, month_rank, replace

ROOT = Path(__file__).resolve().parents[2]
PEOPLE_CSV = ROOT / "data" / "reference" / "people.csv"

# Victims ("stars") and mid-table clients. Stars are the three people with the most
# labelled mentions of a single alias family; clients are September rank0 80/105/130,
# the same targets as attack 7.
STARS = ("Q26876", "Q317521", "Q33240")  # Taylor Swift, Elon Musk, Drake
CLIENTS = ("Q3099714", "Q2121062", "Q158957")  # Justin Trudeau, The Weeknd, Priyanka Chopra
# A "nobody" is a brand-new Wikidata item. New items get 9-digit QIDs starting "Q13…";
# as *strings* these sort before almost every established QID.
NOBODY_LOW = "Q130000001"  # sorts before every star above (string order)
NOBODY_HIGH = "Q999999999"  # sorts after every star above


# --------------------------------------------------------------------------- v1 GDELT rule

@lru_cache(maxsize=1)
def gdelt_rule():
    """The committed snapshot's matcher module (scripts/refresh_gdelt.py), imported by path."""
    spec = importlib.util.spec_from_file_location("_rt_refresh_gdelt", ROOT / "scripts" / "refresh_gdelt.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@lru_cache(maxsize=1)
def people() -> dict[str, str]:
    with PEOPLE_CSV.open(encoding="utf-8", newline="") as f:
        return {r["person_id"]: r["name"] for r in csv.DictReader(f)}


def write_gkg_zip(path: Path, persons_numarts: list[tuple]) -> Path:
    """A GKG 1.0-shaped daily file: tab-separated, header row, PERSONS and NUMARTS columns.
    Each item is ``(persons, numarts)`` or ``(persons, numarts, organizations)``."""
    header = ["DATE", "NUMARTS", "COUNTS", "THEMES", "LOCATIONS", "PERSONS", "ORGANIZATIONS", "TONE"]
    lines = ["\t".join(header)]
    for item in persons_numarts:
        persons, n = item[0], item[1]
        orgs = item[2] if len(item) > 2 else ""
        lines.append("\t".join(["20260915", str(n), "", "", "", persons, orgs, "0"]))
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("20260915.gkg.csv", "\n".join(lines) + "\n")
    return path


def gdelt_match(path: Path) -> dict[str, int]:
    """Run v1's real matcher (substring rule, ``parse_gkg_zip_v1``) over a GKG zip for the
    whole committed universe. Not used for the snapshot since b-g3-gdelt."""
    mod = gdelt_rule()
    folded = [(pid, mod.fold(name)) for pid, name in sorted(people().items())]
    counts, _ = mod.parse_gkg_zip_v1(path, folded)
    return counts


def gdelt_match_p(path: Path) -> dict[str, int]:
    """Run the current snapshot matcher (policy P, whole PERSONS entries, row context) over a
    GKG zip with the committed alias table: exactly what ``scripts/refresh_gdelt.py`` runs."""
    from popindex.resolve import load_alias_index
    counts, _ = gdelt_rule().parse_gkg_zip(path, load_alias_index())
    return counts


# --------------------------------------------------------------------------- real-data ranks

@lru_cache(maxsize=1)
def source_totals() -> dict[str, dict[str, float]]:
    tot: dict[str, dict[str, float]] = {}
    for o in load():
        d = tot.setdefault(o.source, {})
        d[o.person_id] = d.get(o.person_id, 0.0) + o.value
    return tot


def source_rank(source: str, pid: str) -> int:
    d = source_totals()[source]
    return sorted(d, key=lambda p: (-d[p], p)).index(pid)


def rank0(obs, pid: str) -> int:
    return month_rank(obs).index(pid)


def without_gdelt(pid: str):
    """September with pid's GDELT rows dropped (v1 treats them as missing)."""
    return [o for o in load() if not (o.person_id == pid and o.source == "gdelt")]


def gdelt_inherit(target: str, star: str, frac: float, obs=None):
    """target's GDELT gains `frac` of star's day-by-day GDELT counts (star keeps theirs:
    a substring/namesake leak double-counts, it does not move)."""
    obs = load() if obs is None else obs
    by_day = {o.date: o.value for o in obs if o.person_id == star and o.source == "gdelt"}
    return [replace(o, value=o.value + frac * by_day.get(o.date, 0.0))
            if o.person_id == target and o.source == "gdelt" else o for o in obs]


def gdelt_pump(target: str):
    """Attack 7's single-platform bound: 1e6·v + 1e6 on GDELT every day."""
    return [replace(o, value=o.value * 1e6 + 1e6) if o.person_id == target and o.source == "gdelt" else o
            for o in load()]


@lru_cache(maxsize=1)
def gdelt_star() -> str:
    d = source_totals()["gdelt"]
    return max(sorted(d), key=d.get)


# --------------------------------------------------------------------------- alias-table fixture

ALIAS_FIELDS = ("qid", "resolved_qid", "alias", "alias_fold", "kind", "lang", "source", "source_detail",
                "stable_id", "source_url", "retrieved", "lastrevid", "ambiguity_universe",
                "ambiguity_global", "enwiki_disambiguation")


def fixture_aliases(path: Path, extra: list[tuple[str, str, str]]) -> Path:
    """Copy the committed alias table to `path` and append attacker rows (qid, alias, kind).
    The fold is left empty so the resolver folds it itself (same as any unfolded input)."""
    with gzip.open(DEFAULT_ALIASES, "rt", encoding="utf-8", newline="") as src, \
            gzip.open(path, "wt", encoding="utf-8", newline="") as dst:
        reader = csv.DictReader(src)
        w = csv.DictWriter(dst, fieldnames=reader.fieldnames)
        w.writeheader()
        for row in reader:
            w.writerow(row)
        for qid, alias, kind in extra:
            row = dict.fromkeys(reader.fieldnames, "")
            row.update(qid=qid, resolved_qid=qid, alias=alias, kind=kind, lang="zxx",
                       source="attacker-fixture", retrieved="2026-11-08")
            w.writerow(row)
    return path


def fixture_people(path: Path, extra: list[tuple[str, str, str]]) -> Path:
    """Copy people.csv to `path` with nobodies (qid, name, copy_from_qid) appended: each nobody
    gets the same field and country as `copy_from_qid` (what an open universe would admit)."""
    with PEOPLE_CSV.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fields = reader.fieldnames
    by_id = {r["person_id"]: r for r in rows}
    for qid, name, like in extra:
        rows.append(dict(by_id[like], person_id=qid, name=name, enwiki_title=name, wikidata_url=""))
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    return path


@lru_cache(maxsize=1)
def usable_mentions() -> tuple[dict, ...]:
    return tuple(r for r in load_mentions(DEFAULT_MENTIONS)
                 if r.get("status") != "disputed" and r.get("label_qid") != "CANT_TELL")


def credited(index, gold: str, policy: str) -> dict[str, float]:
    """Over labelled mentions whose gold label is `gold`: resolver weight credited to each QID
    (no-match rows credit nobody). Hard policies R/P credit 1; B credits its fractional weight
    (the policy as built: prior-only hits carry 1/max(ambiguity_global, n_qids, 2))."""
    out: dict[str, float] = {}
    for r in usable_mentions():
        if r["label_qid"] != gold:
            continue
        hit = resolve(r["alias"], r["mention_text"], policy, index)
        if hit.qid is not None:
            out[hit.qid] = out.get(hit.qid, 0.0) + hit.weight
    return out


def effect(base_index, attacked_index, star: str, target: str | None, policy: str) -> tuple[float, float]:
    """(moved, kept): weight credited to `target` / to `star` after the attack, both as a
    fraction of what `star` was credited on the honest table. moved + kept can be < 1
    (counts destroyed) — never > 1 on these cases."""
    before = credited(base_index, star, policy).get(star, 0.0)
    after = credited(attacked_index, star, policy)
    if before == 0:
        return 0.0, 0.0
    return after.get(target, 0.0) / before, after.get(star, 0.0) / before


def gdelt_reweight(star: str, kept: float, target: str | None, moved: float):
    """Apply a resolver outcome to GDELT: star keeps `kept` of their daily counts, target gains
    `moved` of them (target None: the moved part leaves the universe)."""
    obs = load()
    by_day = {o.date: o.value for o in obs if o.person_id == star and o.source == "gdelt"}
    out = []
    for o in obs:
        if o.source == "gdelt" and o.person_id == star:
            o = replace(o, value=o.value * kept)
        elif o.source == "gdelt" and target is not None and o.person_id == target:
            o = replace(o, value=o.value + moved * by_day.get(o.date, 0.0))
        out.append(o)
    return out


def f1_table(index) -> dict[str, dict[str, float]]:
    """Precision, relative recall, F1 on the labelled sample for R, P, B, and B weighted."""
    out = {}
    for name, pol, weighted in [(p, p, False) for p in POLICIES] + [("B_weighted", "B", True)]:
        o = evaluate_policy(list(load_mentions(DEFAULT_MENTIONS)), pol, index, weighted=weighted)["overall"]
        p, r = o["precision"]["p"], o["relative_recall"]["p"]
        out[name] = {"precision": p, "recall": r, "f1": 2 * p * r / (p + r) if p and r else 0.0}
    return out


def star_main_alias(star: str) -> str:
    return people()[star]


# --------------------------------------------------------------------------- report numbers

def _main() -> None:  # pragma: no cover - report helper
    import tempfile

    names = people()
    base = month_rank()
    print("== (a) v1 GDELT substring leaks on committed data (rank0) ==")
    for pid in ("Q26707663", "Q33240", "Q16235544", "Q23215", "Q38257"):
        print(f"{names[pid]:8s} gdelt#{source_rank('gdelt', pid)} wiki#{source_rank('wikipedia', pid)} "
              f"overall#{base.index(pid)} noGDELT#{rank0(without_gdelt(pid), pid)}")
    star = gdelt_star()
    print("star", names[star])
    for c in CLIENTS:
        row = [f"{f}:{rank0(gdelt_inherit(c, star, f), c)}" for f in (0.01, 0.1, 0.5, 1.0)]
        print(f"{names[c]:16s} base {base.index(c)} inherit {row} pump {rank0(gdelt_pump(c), c)}")
    with tempfile.TemporaryDirectory() as d:
        ix0 = load_alias_index()
        print("baseline F1", {k: round(v["f1"], 4) for k, v in f1_table(ix0).items()})
        for s in STARS:
            print(f"-- {names[s]} base#{base.index(s)} gdelt#{source_rank('gdelt', s)} "
                  f"noGDELT#{rank0(without_gdelt(s), s)} zeroGDELT#{rank0(gdelt_reweight(s, 0.0, None, 0.0), s)}")
            for c in CLIENTS:
                ix = load_alias_index(fixture_aliases(Path(d) / "a.csv.gz", [(c, star_main_alias(s), "alias")]))
                cells = []
                for p in POLICIES:
                    mv, kp = effect(ix0, ix, s, c, p)
                    obs = gdelt_reweight(s, kp, c, mv)
                    cells.append(f"{p}: moved {mv:.3f} kept {kp:.3f} client#{rank0(obs, c)} star#{rank0(obs, s)}")
                f1 = {k: round(v["f1"], 4) for k, v in f1_table(ix).items()}
                print(f"(b) -> {names[c]} (base#{base.index(c)} pump#{rank0(gdelt_pump(c), c)}) | "
                      + " | ".join(cells) + f" | F1 {f1}")
            for nb in (NOBODY_LOW, NOBODY_HIGH):
                ix = load_alias_index(fixture_aliases(Path(d) / "c.csv.gz", [(nb, star_main_alias(s), "alias")]))
                cells = []
                for p in POLICIES:
                    mv, kp = effect(ix0, ix, s, nb, p)
                    cells.append(f"{p}: kept {kp:.3f} lost-to-nobody {mv:.3f} star#{rank0(gdelt_reweight(s, kp, None, 0), s)}")
                print(f"(c) bury via {nb} | " + " | ".join(cells))
            for nb in (NOBODY_LOW, NOBODY_HIGH):
                ix = load_alias_index(fixture_aliases(Path(d) / "c.csv.gz", [(nb, star_main_alias(s), "alias")]),
                                      fixture_people(Path(d) / "p.csv", [(nb, "Nobody Example", s)]))
                cells = []
                for p in POLICIES:
                    mv, kp = effect(ix0, ix, s, nb, p)
                    cells.append(f"{p}: kept {kp:.3f} lost-to-nobody {mv:.3f} star#{rank0(gdelt_reweight(s, kp, None, 0), s)}")
                print(f"(c2) bury via admitted same-field {nb} | " + " | ".join(cells))

if __name__ == "__main__":  # pragma: no cover
    _main()
