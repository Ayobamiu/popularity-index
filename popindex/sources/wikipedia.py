"""Wikipedia pageviews source (snapshot-backed, offline).

Daily per-person pageview counts summed across language editions, fetched from
the Wikimedia REST API. See scripts/refresh_wikipedia.py for the fetch recipe
and data/snapshots/wikipedia.meta.json for provenance.
"""

from popindex.sources._snapshot import SnapshotSource

SOURCE = SnapshotSource("wikipedia")
