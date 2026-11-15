"""R2-8 follow-up: stolen real handles on a social source.

R2-8 (b) measured fake/lookalike aliases; the labelled sample has no handle
mentions, so appending a real handle moved nothing there. This file measures
(1) that live Bluesky still queries ``people.csv`` names (a stolen Wikidata
handle does not retarget the committed refresh), and (2) how much September
rank would transfer if a handle-keyed social counter attributed the victim's
Bluesky counts to the client (account takeover vs double-count leak).
"""

from __future__ import annotations

import gzip
import csv
from pathlib import Path

import pytest

from popindex.resolve import DEFAULT_ALIASES, load_alias_index
from tests.redteam._alias import STARS, CLIENTS, effect, fixture_aliases

TAYLOR, MUSK, _DRAKE = STARS
_TRUDEAU, WEEKND, _CHOPRA = CLIENTS
from tests.redteam._real import load, month_rank, replace, START, END
from popindex.index import period_score

ROOT = Path(__file__).resolve().parents[2]
# Real X handle for Taylor Swift from the committed alias table (P2002).
SWIFT_HANDLE = "taylorswift13"
# Bluesky / Instagram-style fold also present for Swift.
SWIFT_HANDLE_FOLD = "taylorswift"


def _real_handle(qid: str, detail: str = "P2002") -> str:
    with gzip.open(DEFAULT_ALIASES, "rt", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["qid"] == qid and row["kind"] == "handle" and row["source_detail"] == detail:
                return row["alias"]
    raise AssertionError(f"no {detail} handle for {qid}")


def test_committed_table_has_victims_real_handles():
    assert _real_handle(TAYLOR, "P2002") == SWIFT_HANDLE
    assert _real_handle(TAYLOR, "P2003").lower() == SWIFT_HANDLE_FOLD
    assert _real_handle(MUSK, "P2002")  # Elon Musk has an X handle in the table


def test_stolen_real_handle_on_alias_table_moves_nothing_under_p(tmp_path):
    """Appending Swift's real X handle to The Weeknd: policy P moves 0 on the labelled sample
    (no handle mentions). Same measured gap as R2-8 (b); pinned so a later handle-aware
    sample would fail this test on purpose."""
    base = load_alias_index(DEFAULT_ALIASES)
    path = fixture_aliases(tmp_path / "stolen.csv.gz", [(WEEKND, SWIFT_HANDLE, "handle")])
    ix = load_alias_index(path)
    fold = ix.folds.get("taylorswift13")
    assert fold is not None and WEEKND in fold.qids and TAYLOR in fold.qids
    moved, kept = effect(base, ix, TAYLOR, WEEKND, "P")
    assert (moved, kept) == pytest.approx((0.0, 1.0), abs=1e-9)
    # Decided policy only; R/B are not used for scoring.


def test_live_bluesky_refresh_queries_people_csv_name_not_handles():
    """Live path: scripts/refresh_bluesky.py searches the quoted people.csv name.
    Stealing a Wikidata handle cannot retarget that query without a method change."""
    src = (ROOT / "scripts" / "refresh_bluesky.py").read_text(encoding="utf-8")
    assert "searchPosts" in src
    assert "people.csv" in src
    assert "quoted full 'name'" in src
    assert "P2002" not in src and "alias_fold" not in src


def _bluesky_takeover(star: str, client: str):
    """Account takeover: client's bluesky += star's daily bluesky; star's bluesky → 0."""
    obs = load()
    by_day = {o.date: o.value for o in obs if o.person_id == star and o.source == "bluesky"}
    out = []
    for o in obs:
        if o.source == "bluesky" and o.person_id == star:
            out.append(replace(o, value=0.0))
        elif o.source == "bluesky" and o.person_id == client:
            out.append(replace(o, value=o.value + by_day.get(o.date, 0.0)))
        else:
            out.append(o)
    return out


def _bluesky_double(star: str, client: str):
    """Impersonation leak: client gains star's bluesky; star keeps theirs."""
    obs = load()
    by_day = {o.date: o.value for o in obs if o.person_id == star and o.source == "bluesky"}
    return [
        replace(o, value=o.value + by_day.get(o.date, 0.0))
        if o.source == "bluesky" and o.person_id == client
        else o
        for o in obs
    ]


def test_handle_keyed_bluesky_takeover_rank_transfer():
    """Prospective: if Bluesky were keyed by the stolen handle, takeover moves The Weeknd
    #100 → #74 (1-based) and drops Swift #4 → #51. Live name-search is unaffected (see above).
    Re-pinned for GDELT under policy P (b-g3-gdelt); was Weeknd #109 → #93."""
    base = month_rank()
    assert base.index(WEEKND) + 1 == 100
    assert base.index(TAYLOR) + 1 == 4
    att = month_rank(_bluesky_takeover(TAYLOR, WEEKND))
    assert att.index(WEEKND) + 1 == 74
    assert att.index(TAYLOR) + 1 == 51
    # Score gain is bounded by one platform's 0.25 weight slot.
    s0 = period_score(load(), START, END)
    s1 = period_score(_bluesky_takeover(TAYLOR, WEEKND), START, END)
    assert 0.05 < s1[WEEKND] - s0[WEEKND] < 0.25


def test_handle_keyed_bluesky_double_count_and_musk_bound():
    """Double-count leak (client gains, star keeps): Weeknd #100 → #74 on Swift;
    Musk takeover lands Weeknd at #73 (measured ceiling near the bluesky pump).
    Re-pinned for GDELT under policy P (b-g3-gdelt); was #109 → #93 and #93."""
    base = month_rank()
    d_swift = month_rank(_bluesky_double(TAYLOR, WEEKND))
    assert d_swift.index(WEEKND) + 1 == 74
    assert d_swift.index(TAYLOR) + 1 == 4  # star keeps
    t_musk = month_rank(_bluesky_takeover(MUSK, WEEKND))
    assert t_musk.index(WEEKND) + 1 == 73
    assert t_musk.index(MUSK) + 1 == 22  # was 23 before b-g3-gdelt
    # Single-platform bluesky pump bound (attack-7 style) is #72 (was #90 before b-g3-gdelt) — stolen-handle
    # transfer stays inside that bound.
    pumped = [
        replace(o, value=o.value * 1e6 + 1e6)
        if o.source == "bluesky" and o.person_id == WEEKND
        else o
        for o in load()
    ]
    assert month_rank(pumped).index(WEEKND) + 1 == 72
    assert t_musk.index(WEEKND) >= month_rank(pumped).index(WEEKND)
