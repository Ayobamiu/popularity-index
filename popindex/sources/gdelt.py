"""GDELT DOC 2.0 news-mention volume source (snapshot-backed, offline).

Raw pull: daily article counts per person from the GDELT DOC 2.0 API
(``mode=timelinevolraw``), committed under ``data/snapshots/gdelt.csv.gz``.
See ``scripts/refresh_gdelt.py`` for the fetch recipe and
``data/snapshots/gdelt.meta.json`` for provenance.
"""

from popindex.sources._snapshot import SnapshotSource

SOURCE = SnapshotSource("gdelt")
