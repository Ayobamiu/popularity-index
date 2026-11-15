"""GDELT GKG row matching under approved policy P (decisions/w3-context-gdelt.md).

One GKG row describes one article. A person is credited with the row's NUMARTS
when one of their aliases (the committed W3 alias table,
``data/v2/aliases.csv.gz``) equals a **whole entry** of the row's PERSONS list
after folding (lowercase, diacritics stripped), and
:func:`popindex.names.policy.attribute_document` attributes that alias to them.
For an ambiguous alias the context document is the row's PERSONS +
ORGANIZATIONS fields (GKG 1.0 daily files have no ALLNAMES; themes are not
used). A substring of a longer entry never matches ("lisa" does not match the
entry "lisa murkowski"). Only counts are produced; no row text is stored.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

from popindex.names import policy
from popindex.names.aliases import fold_alias

PERSONS_FIELD = "PERSONS"
CONTEXT_FIELDS: tuple[str, ...] = ("PERSONS", "ORGANIZATIONS")
MATCHER_ID = "P-whole-entry-v1"


def entries(field: str) -> list[str]:
    """Folded, stripped, de-duplicated entries of a ';'-separated GKG list."""
    seen: dict[str, None] = {}
    for raw in field.split(";"):
        e = " ".join(fold_alias(raw).split())
        if e:
            seen.setdefault(e, None)
    return list(seen)


def row_qids(fields: dict[str, str], index: policy.AliasIndex) -> frozenset[str]:
    """People one GKG row counts for (each at most once)."""
    found = [e for e in entries(fields.get(PERSONS_FIELD, "")) if e in index.folds]
    if not found:
        return frozenset()
    context = " ; ".join(fields.get(f, "") for f in CONTEXT_FIELDS)
    return policy.attribute_document(found, context, index)


def parse_gkg_zip(path: Path, index: policy.AliasIndex) -> tuple[dict[str, int], int]:
    """(QID -> summed NUMARTS, n_rows) for one GKG 1.0 daily zip under P."""
    counts: dict[str, int] = {}
    n_rows = 0
    with zipfile.ZipFile(path) as z:
        with z.open(z.namelist()[0]) as f:
            header = f.readline().decode("utf-8", "replace").rstrip("\r\n").split("\t")
            col = {name: header.index(name) for name in (PERSONS_FIELD, "NUMARTS", *CONTEXT_FIELDS)
                   if name in header}
            pi, ni = col[PERSONS_FIELD], col["NUMARTS"]
            for line in f:
                parts = line.decode("utf-8", "replace").rstrip("\r\n").split("\t")
                if len(parts) <= pi:
                    continue
                n_rows += 1
                if not parts[pi]:
                    continue
                fields = {name: (parts[i] if i < len(parts) else "") for name, i in col.items()}
                qids = row_qids(fields, index)
                if not qids:
                    continue
                try:
                    numarts = int(parts[ni])
                except ValueError:
                    numarts = 1
                for q in qids:
                    counts[q] = counts.get(q, 0) + numarts
    return counts, n_rows
