"""Outside validation of the Popularity Index (SPEC.md "Validation").

Two checks, both on real committed data, always offline and deterministic:

1. Survey agreement: Spearman correlation between our period scores over the full
   reference window and YouGov fame % (``data/reference/yougov.csv``).
2. Known events: fraction of documented events (``data/reference/events.csv``)
   where the person's daily score spikes within +-3 days (see ``is_spike`` and
   METHOD.md "Validation").

All observations come from ``popindex.sources.registry()`` via ``fetch()``,
which reads the committed snapshots under ``data/snapshots/``.
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from statistics import median

from popindex.index import daily_scores, period_score
from popindex.sources import registry

ROOT = Path(__file__).resolve().parents[1]
REFERENCE_DIR = ROOT / "data" / "reference"

# Full reference window (parsed from data/reference/WINDOW when possible).
_FALLBACK_START, _FALLBACK_END = date(2025, 1, 1), date(2026, 10, 31)


def _read_window() -> tuple[date, date]:
    try:
        text = (REFERENCE_DIR / "WINDOW").read_text()
    except OSError:
        return _FALLBACK_START, _FALLBACK_END
    m = re.search(r"(\d{4}-\d{2}-\d{2})\.\.(\d{4}-\d{2}-\d{2})", text)
    if not m:
        return _FALLBACK_START, _FALLBACK_END
    return date.fromisoformat(m.group(1)), date.fromisoformat(m.group(2))


START, END = _read_window()

# Spike rule (defined up-front; see METHOD.md "Validation: event spikes").
SPIKE_RADIUS_DAYS = 3  # event window is [d-3, d+3]
SPIKE_BASELINE_DAYS = 30  # baseline is the 30 days before the event window
SPIKE_MARGIN = 0.03  # window max must clear the baseline median by this much


def spearman(xs: list[float], ys: list[float]) -> float:
    """Spearman rank correlation (Pearson of average ranks; ties share a rank)."""
    assert len(xs) == len(ys) and len(xs) >= 2

    def ranks(vs: list[float]) -> list[float]:
        order = sorted(range(len(vs)), key=lambda i: (vs[i], i))
        out = [0.0] * len(vs)
        i = 0
        while i < len(vs):
            j = i
            while j + 1 < len(vs) and vs[order[j + 1]] == vs[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1  # 1-based average rank of the tie block
            for k in range(i, j + 1):
                out[order[k]] = avg
            i = j + 1
        return out

    rx, ry = ranks(list(xs)), ranks(list(ys))
    n = len(rx)
    mx, my = sum(rx) / n, sum(ry) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    vx = sum((a - mx) ** 2 for a in rx)
    vy = sum((b - my) ** 2 for b in ry)
    return cov / (vx * vy) ** 0.5 if vx > 0 and vy > 0 else 0.0


def is_spike(days: dict[date, float], event: date) -> bool:
    """True when the daily score spikes around ``event``.

    The highest daily score in [event-3, event+3] must exceed the median daily
    score over the trailing 30 days before that window ([event-33, event-4],
    clipped to the reference window) by more than ``SPIKE_MARGIN``. Days with
    no score count as 0, exactly as ``period_score`` treats days a person
    appears nowhere. A flat series has max == median and always fails.
    """
    peak = max(
        (days.get(event + timedelta(days=k), 0.0) for k in range(-SPIKE_RADIUS_DAYS, SPIKE_RADIUS_DAYS + 1)),
        default=0.0,
    )
    baseline = [
        days.get(day, 0.0)
        for k in range(SPIKE_RADIUS_DAYS + 1, SPIKE_RADIUS_DAYS + 1 + SPIKE_BASELINE_DAYS)
        if START <= (day := event - timedelta(days=k)) <= END
    ]
    if not baseline:
        return False
    return peak > median(baseline) + SPIKE_MARGIN


def _read_csv(name: str) -> list[dict[str, str]]:
    with (REFERENCE_DIR / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def run(offline: bool = True) -> dict:
    """Run outside validation; returns n_people, yougov_spearman, n_events, event_recall.

    The four v1 keys stay computed on ``events.csv`` exactly as before. When
    ``events_v2.csv`` is present, also report ``event_recall_primary`` and
    ``event_recall_per_field`` on that frozen expanded set (W7 M2 diagnostics;
    see ``research/v2/W7-preregistration.md`` §3).

    ``offline`` is accepted for interface compatibility; the registry sources
    read committed snapshots, so validation is offline by construction.
    """
    del offline  # snapshots are offline by construction; nothing to switch.
    sources = registry()
    obs = []
    for name in sorted(sources):
        obs.extend(sources[name].fetch(None, START, END))

    scores = period_score(obs, START, END)
    fame = {r["person_id"]: float(r["fame_pct"]) for r in _read_csv("yougov.csv")}
    common = [p for p in fame if p in scores]
    rho = spearman([scores[p] for p in common], [fame[p] for p in common]) if len(common) >= 2 else 0.0

    daily = daily_scores(obs)
    events = _read_csv("events.csv")
    hits = sum(is_spike(daily.get(e["person_id"], {}), date.fromisoformat(e["date"])) for e in events)

    out: dict = {
        "n_people": len(common),
        "yougov_spearman": rho,
        "n_events": len(events),
        "event_recall": hits / len(events) if events else 0.0,
    }

    # W7 §3 extras: primary / per-field recall on the expanded frozen set.
    # Measured on the frozen file as committed; selection-rule status (E3-E7)
    # is reported separately by popindex.check_events, never fixed here.
    events_v2_path = REFERENCE_DIR / "events_v2.csv"
    if events_v2_path.exists():
        people = {r["person_id"]: r for r in _read_csv("people.csv")}
        events_v2 = _read_csv("events_v2.csv")
        if events_v2:
            primary_hits = primary_n = 0
            field_hits: Counter[str] = Counter()
            field_n: Counter[str] = Counter()
            for e in events_v2:
                pid = e["person_id"]
                hit = is_spike(daily.get(pid, {}), date.fromisoformat(e["date"]))
                field = people.get(pid, {}).get("field", "unknown")
                field_n[field] += 1
                if hit:
                    field_hits[field] += 1
                if (e.get("subject_role") or "").strip() == "primary":
                    primary_n += 1
                    if hit:
                        primary_hits += 1
            out["event_recall_primary"] = (primary_hits / primary_n) if primary_n else 0.0
            out["event_recall_per_field"] = {
                f: (field_hits[f] / field_n[f] if field_n[f] else 0.0) for f in sorted(field_n)
            }

    return out
