"""v2 location contract (tag contract-v2). Alongside frozen v1; never edit popindex/types.py.

Approved text: research/v2/W6-location.md §3; decisions/W6-location.md (owner: ``W6: a.``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from popindex.types import Observation


@dataclass(frozen=True)
class LocatedObservation:
    """Raw attention for one person on one source on one day in one country.

    ``location`` is an ISO 3166-1 alpha-2 code, upper case. Separate from v1
    :class:`~popindex.types.Observation` so located rows cannot silently enter
    the global v1 sum (see research/v2/W6-location.md §3 Q5(a)).
    """

    person_id: str
    source: str
    date: date
    value: float
    location: str

    def __post_init__(self) -> None:
        loc = (self.location or "").strip().upper()
        if len(loc) != 2 or not loc.isalpha():
            raise ValueError(f"location must be ISO 3166-1 alpha-2, got {self.location!r}")
        object.__setattr__(self, "location", loc)

    def to_v1(self) -> Observation:
        """Drop location after the caller has summed a region (see popindex.geo)."""
        return Observation(self.person_id, self.source, self.date, self.value)


class LocatedSource(Protocol):
    """Located-only plugin; discovered by :func:`popindex.geo.geo_registry`, never by v1 ``registry()``."""

    name: str
    location_scheme: str  # always "ISO3166-1" for launch sources

    def fetch(self, person_ids: list[str] | None, start: date, end: date) -> list[LocatedObservation]: ...
