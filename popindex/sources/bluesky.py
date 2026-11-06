"""Bluesky public discussion volume source (snapshot-backed, offline).

Raw pull: daily post counts per person from Bluesky's public AppView
(``app.bsky.feed.searchPosts`` ``hitsTotal``), committed under
``data/snapshots/bluesky.csv.gz``. See ``scripts/refresh_bluesky.py`` for the
fetch recipe and ``data/snapshots/bluesky.meta.json`` for provenance.
"""

from popindex.sources._snapshot import SnapshotSource

SOURCE = SnapshotSource("bluesky")
