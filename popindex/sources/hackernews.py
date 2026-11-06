"""Hacker News discussion-volume source (snapshot-backed, offline).

Raw pull: daily mention counts per person from Hacker News stories+comments
(Algolia HN API), committed under ``data/snapshots/hackernews.csv.gz``. See
``scripts/refresh_hackernews.py`` for the fetch recipe and
``data/snapshots/hackernews.meta.json`` for provenance.
"""

from popindex.sources._snapshot import SnapshotSource

SOURCE = SnapshotSource("hackernews")
