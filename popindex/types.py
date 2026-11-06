"""Frozen contract (tag contract-v1). Do not edit; see SPEC.md."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol


@dataclass(frozen=True)
class Observation:
    """Raw attention for one person on one source on one day (pageviews, mentions, plays...)."""

    person_id: str
    source: str
    date: date
    value: float


class Source(Protocol):
    name: str

    def fetch(self, person_ids: list[str], start: date, end: date) -> list[Observation]: ...
