"""Common Crawl News (CC-NEWS) source (W2 candidate 2, free and keyless).

Route
    Monthly file list ``https://data.commoncrawl.org/crawl-data/CC-NEWS/{YYYY}/{MM}/warc.paths.gz``
    and the WARC files it names, ``https://data.commoncrawl.org/{path}`` (public HTTPS, no key, no
    login; https://commoncrawl.org/blog/news-dataset-available,
    https://commoncrawl.org/get-started). Each file is a gzipped WARC of about 1 GB holding news
    articles fetched in one crawl slice; the name carries the slice's start time,
    ``CC-NEWS-YYYYMMDDHHMMSS-NNNNN.warc.gz``. About 10 new files appear per day.

Value stored
    For each person and UTC day: the number of distinct article URLs (``WARC-Target-URI`` of an
    HTTP-200 HTML ``response`` record whose ``WARC-Date`` falls on that day) whose page contains
    the person's full name. Days are assigned by ``WARC-Date`` (fetch time), so a day never changes
    once its files are published (no late-data rewrites, W5).

Uniform name rule
    The ``name`` from data/reference/people.csv, NFC-normalised and lower-cased, matched as a whole
    phrase (no letter or digit directly before or after) in the raw page bytes (HTML included,
    ASCII letters lower-cased). The same rule for everyone, the same "quoted full name" rule as
    the GDELT source, with no per-person tuning. Known limits, applied alike to everyone: a name
    written with HTML entities (``Beyonc&eacute;``), in another encoding than UTF-8, or with
    upper-case non-ASCII letters (``BEYONCÉ``) is not matched.

Policy P (decisions/w3-names.md, decisions/w3-context-sources.md)
    After a whole-phrase hit, the live scan attributes the article through
    ``popindex.names.policy.attribute``: unique aliases count directly; ambiguous aliases need
    exactly one candidate's fixed context term in the same document. When ``<article>`` /
    ``<main>`` is present, matching and context both use only that element's inner HTML
    (stripped); otherwise each alias span gets a fixed ±``CONTEXT_WINDOW`` character window
    built from that span. Only URL hashes are stored, never page text. The committed
    2026-11-05 snapshot stays on the v1 matcher (no page text in summaries); new days use
    this path.

Terms
    Common Crawl terms of use (effective 2024-03-07), https://commoncrawl.org/terms-of-use: a
    non-exclusive licence to access and use the service "for the purpose of enabling a new wave of
    innovation, education and research"; users must respect third-party rights in the crawled
    content. No clause limits automated access or computing statistics. We store only daily
    counts and short URL hashes, never article text.

Rate limits and politeness
    Files are read sequentially with one HTTP stream at a time and a descriptive User-Agent without
    personal contact data. The service returns HTTP 503 "Slow Down" when overloaded
    (https://commoncrawl.org/blog/oct-nov-2023-performance-issues); we back off exponentially on
    503/429/5xx and network errors.

Caching / resume
    Each scanned WARC file yields one small JSON summary,
    ``<cache>/<YYYY>/<MM>/<file stem>.json``: per UTC day, the number of HTML responses and, per
    person, the sorted 16-hex-digit SHA-1 prefixes of matching URLs. A killed run resumes at the
    next unscanned file. Daily counts are the number of distinct hashes per person and day across
    all files that touch that day, so one URL fetched twice counts once. The default cache is
    ``.popindex-cache/ccnews-raw`` (``POPINDEX_CCNEWS_CACHE``); the committed snapshot's summaries
    live in ``data/raw/ccnews/``.

Coverage and limits
    English and non-English news sites crawled by Common Crawl (daily since 2016). Bandwidth is the
    cost: about 10 GB per day of news. A day is complete once the first file starting on the next
    day is listed, because a slice that starts before midnight spills into the next day.

Offline use
    ``fetch()`` reads only the committed snapshot (``data/snapshots/ccnews.csv.gz``). Only
    ``fetch_latest()`` (the daily update's hook, used when not ``--offline``) touches the network.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import multiprocessing
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import BinaryIO, Callable, Iterable, Iterator

from popindex.names import policy
from popindex.sources._snapshot import SnapshotSource
from popindex.types import Observation

ROOT = Path(__file__).resolve().parents[2]
PEOPLE = ROOT / "data" / "reference" / "people.csv"
BASE = "https://data.commoncrawl.org/"
PATHS_URL = BASE + "crawl-data/CC-NEWS/{year:04d}/{month:02d}/warc.paths.gz"
USER_AGENT = "popindex/0.2 (Popularity Index research; daily public news mention counts)"
DEFAULT_CACHE = ROOT / ".popindex-cache" / "ccnews-raw"
_NAME_RE = re.compile(r"CC-NEWS-(\d{14})-\d+\.warc\.gz$")
# Delegated (decisions/w3-context-sources.md): ±500 chars when no <article>/<main>.
CONTEXT_WINDOW = 500
MATCHER_ID = "P-ccnews-v1"
_ARTICLE_RE = re.compile(
    rb"<(article|main)\b[^>]*>(.*?)</\1>",
    re.IGNORECASE | re.DOTALL,
)
_TAG_RE = re.compile(rb"<[^>]+>")


# --------------------------------------------------------------------------- names and matching
def phrase(name: str) -> str:
    """Uniform rule: NFC, lower-cased, whitespace collapsed."""
    return " ".join(unicodedata.normalize("NFC", name).lower().split())


def load_people(path: Path = PEOPLE) -> dict[str, str]:
    with path.open(newline="", encoding="utf-8") as f:
        return {row["person_id"]: row["name"] for row in csv.DictReader(f)}


_WORD = rb"[\w\x80-\xff]"  # ASCII letter/digit/underscore or any byte of a non-ASCII char


def _trie_pattern(words: Iterable[bytes]) -> bytes:
    """A regex equivalent to ``w1|w2|...`` compiled as a prefix trie (several times faster)."""
    trie: dict = {}
    for w in words:
        node = trie
        for c in w:
            node = node.setdefault(c, {})
        node[None] = True

    def build(node: dict) -> bytes:
        kids = sorted((c, v) for c, v in node.items() if c is not None)
        if not kids:
            return b""
        parts = [re.escape(bytes([c])) + build(v) for c, v in kids]
        body = parts[0] if len(parts) == 1 else b"(?:" + b"|".join(parts) + b")"
        return b"(?:" + body + b")?" if None in node else body

    return build(trie)


class Matcher:
    """Find which people's full names occur as whole phrases in a lower-cased UTF-8 page.

    Matching is on bytes: the page is lower-cased with ``bytes.lower()`` (ASCII letters only) and
    each name is the UTF-8 of ``phrase(name)``. A match needs no letter, digit, underscore or
    non-ASCII byte directly before or after it.
    """

    def __init__(self, people: dict[str, str]):
        by_phrase: dict[bytes, list[str]] = defaultdict(list)
        self.names: dict[str, str] = dict(people)
        for pid, name in people.items():
            p = phrase(name)
            if p:
                by_phrase[p.encode("utf-8")].append(pid)
        self.by_phrase = dict(by_phrase)
        self._re = (re.compile(rb"(?<!" + _WORD + rb")" + _trie_pattern(self.by_phrase)
                               + rb"(?!" + _WORD + rb")") if self.by_phrase else None)

    def find(self, text: bytes | str) -> set[str]:
        if self._re is None:
            return set()
        if isinstance(text, str):
            text = text.encode("utf-8")
        text = text.lower()
        found: set[str] = set()
        pos = 0
        while True:
            m = self._re.search(text, pos)
            if m is None:
                break
            found.update(self.by_phrase[m.group(0)])
            pos = m.start() + 1  # a name starting inside a match still counts (longest wins at a position)
        return found

    def find_spans(self, text: bytes) -> list[tuple[str, int, int]]:
        """``(person_id, start, end)`` for each whole-phrase hit in lower-cased ``text``."""
        if self._re is None:
            return []
        text = text.lower()
        out: list[tuple[str, int, int]] = []
        pos = 0
        while True:
            m = self._re.search(text, pos)
            if m is None:
                break
            for pid in self.by_phrase[m.group(0)]:
                out.append((pid, m.start(), m.end()))
            pos = m.start() + 1
        return out


def strip_html(html: bytes) -> str:
    """HTML to plain text for P's context rule (tags removed, whitespace collapsed)."""
    text = _TAG_RE.sub(b" ", html)
    return " ".join(text.decode("utf-8", "replace").split())


def _article_inner(html: bytes) -> bytes | None:
    """Inner bytes of the first ``<article>`` / ``<main>`` element, else None."""
    m = _ARTICLE_RE.search(html)
    return None if m is None else m.group(2)


def context_window_from_span(html: bytes, alias_start: int, alias_end: int) -> str:
    """±``CONTEXT_WINDOW`` plain characters around this matched span (no article/main).

    ``alias_start``/``alias_end`` are byte offsets into ``html`` (the same buffer
    ``Matcher.find_spans`` searched, typically lower-cased). The window is built
    from *this* span — not from the first ``find(alias)`` on the stripped page —
    so a later occurrence next to a context term is not ignored.
    """
    plain = strip_html(html)
    # Prefix length maps the byte span into stripped text; refine locally for
    # whitespace-collapse drift at the cut.
    at = len(strip_html(html[:alias_start]))
    alias = html[alias_start:alias_end].decode("utf-8", "replace")
    plain_lower = plain.lower()
    alias_lower = alias.lower()
    lo_s = max(0, at - 20)
    hi_s = min(len(plain_lower), at + len(alias_lower) + 20)
    rel = plain_lower.find(alias_lower, lo_s, hi_s)
    if rel >= 0:
        at = rel
    lo = max(0, at - CONTEXT_WINDOW)
    hi = min(len(plain), at + len(alias_lower) + CONTEXT_WINDOW)
    return plain[lo:hi]


def context_text(html: bytes, alias_start: int, alias_end: int) -> str:
    """P context document for one alias hit (decisions/w3-context-sources.md).

    When ``<article>`` / ``<main>`` is present, callers should match only inside
    that element and use its stripped text (see :func:`attribute_page`). This
    helper returns that block if present, else the ±``CONTEXT_WINDOW`` window
    around the given span.
    """
    inner = _article_inner(html)
    if inner is not None:
        return strip_html(inner)
    return context_window_from_span(html, alias_start, alias_end)


def attribute_page(
    html: bytes,
    matcher: Matcher,
    index: policy.AliasIndex | None = None,
) -> set[str]:
    """Person IDs this HTML page counts for under policy P (each at most once).

    When ``<article>`` / ``<main>`` exists, whole-phrase matching and context both
    run only on that element's inner HTML (an alias outside the block cannot
    borrow a context term from inside it). Otherwise each whole-phrase span gets
    its own ±``CONTEXT_WINDOW`` window; any span that attributes credits the person.
    """
    index = index or policy.load_index()
    if isinstance(html, str):
        html = html.encode("utf-8")
    credited: set[str] = set()

    inner = _article_inner(html)
    if inner is not None:
        ctx = strip_html(inner)
        for pid, _start, _end in matcher.find_spans(inner):
            if pid in credited:
                continue
            name = matcher.names.get(pid, "")
            if not name:
                continue
            if policy.attribute(name, ctx, index) == pid:
                credited.add(pid)
        return credited

    # No article/main: try every span; window is centred on that span.
    lower = html.lower()
    for pid, start, end in matcher.find_spans(lower):
        if pid in credited:
            continue
        name = matcher.names.get(pid, "")
        if not name:
            continue
        ctx = context_window_from_span(lower, start, end)
        if policy.attribute(name, ctx, index) == pid:
            credited.add(pid)
    return credited


def url_hash(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]


# --------------------------------------------------------------------------- WARC reading
def iter_records(stream: BinaryIO) -> Iterator[tuple[dict[str, str], bytes]]:
    """``(warc_headers, block)`` for every record of an (already decompressed) WARC stream."""
    while True:
        line = stream.readline()
        if not line:
            return
        if not line.strip():
            continue
        if not line.startswith(b"WARC/"):
            raise ValueError(f"not a WARC record header: {line[:40]!r}")
        headers: dict[str, str] = {}
        while True:
            h = stream.readline()
            if not h or not h.strip():
                break
            k, _, v = h.decode("utf-8", "replace").partition(":")
            headers[k.strip().lower()] = v.strip()
        n = int(headers.get("content-length", "0"))
        block = stream.read(n)
        if len(block) < n:
            return  # truncated tail
        yield headers, block


def html_payload(block: bytes) -> bytes | None:
    """The body of an HTTP 200 text/html response block, else None."""
    head, sep, body = block.partition(b"\r\n\r\n")
    if not sep:
        return None
    lines = head.split(b"\r\n")
    status = lines[0].split(b" ", 2)
    if len(status) < 2 or status[1] != b"200":
        return None
    for h in lines[1:]:
        k, _, v = h.partition(b":")
        if k.strip().lower() == b"content-type":
            return body if b"html" in v.lower() else None
    return None


def scan(
    stream: BinaryIO,
    matcher: Matcher,
    index: policy.AliasIndex | None = None,
    use_policy: bool = True,
) -> dict:
    """Per-file summary: ``{"days": {day: {"html": n, "hits": {pid: [url hashes]}}}}``.

    When ``use_policy`` is true (live path), each page is attributed through
    :func:`attribute_page` (policy P). Pass ``use_policy=False`` only for
    reproducing the v1 committed-day matcher in offline fixtures.
    """
    index = (index or policy.load_index()) if use_policy else None
    days: dict[str, dict] = {}
    for headers, block in iter_records(stream):
        if headers.get("warc-type") != "response":
            continue
        body = html_payload(block)
        if body is None:
            continue
        day = headers.get("warc-date", "")[:10]
        url = headers.get("warc-target-uri", "")
        if len(day) != 10 or not url:
            continue
        slot = days.setdefault(day, {"html": 0, "hits": defaultdict(set)})
        slot["html"] += 1
        hits = attribute_page(body, matcher, index) if use_policy else matcher.find(body)
        if not hits:
            continue
        h = url_hash(url)
        for pid in hits:
            slot["hits"][pid].add(h)
    return {
        "days": {
            d: {"html": s["html"], "hits": {p: sorted(v) for p, v in sorted(s["hits"].items())}}
            for d, s in sorted(days.items())
        }
    }


# --------------------------------------------------------------------------- file lists
def file_start(path: str) -> datetime:
    m = _NAME_RE.search(path)
    if not m:
        raise ValueError(f"unexpected CC-NEWS file name: {path}")
    return datetime.strptime(m.group(1), "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)


def files_for_day(paths: Iterable[str], day: date) -> list[str] | None:
    """Files holding records of ``day``: the last file starting before it plus all starting on it.

    None when the day is not complete yet (no file starting after it is listed).
    """
    ordered = sorted(paths, key=file_start)
    start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    if not any(file_start(p) >= end for p in ordered):
        return None
    before = [p for p in ordered if file_start(p) < start]
    on = [p for p in ordered if start <= file_start(p) < end]
    return before[-1:] + on


def _months(start: date, end: date) -> list[tuple[int, int]]:
    out, y, m = [], start.year, start.month
    while (y, m) <= (end.year, end.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


# --------------------------------------------------------------------------- network
def _open(url: str) -> BinaryIO:
    """Open a URL for streaming with a descriptive UA, backing off on 429/5xx and network errors."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(7):
        try:
            return urllib.request.urlopen(req, timeout=120)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise FileNotFoundError(url) from e
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(min(2 ** attempt * 5, 300))
    raise RuntimeError(f"giving up on {url}")


def list_paths(year: int, month: int, opener: Callable[[str], BinaryIO] = _open) -> list[str]:
    try:
        with opener(PATHS_URL.format(year=year, month=month)) as resp:
            data = gzip.decompress(resp.read()).decode("utf-8")
    except FileNotFoundError:
        return []  # month not started yet
    return [p.strip() for p in data.splitlines() if p.strip()]


def summary_path(cache_dir: Path, path: str) -> Path:
    start = file_start(path)
    name = Path(path).name.removesuffix(".warc.gz")
    return Path(cache_dir) / f"{start.year:04d}" / f"{start.month:02d}" / f"{name}.json"


class _HashingReader:
    """Pass-through stream that records the size and sha256 of the bytes read (the .warc.gz)."""

    def __init__(self, f: BinaryIO):
        self.f, self.h, self.n = f, hashlib.sha256(), 0

    def read(self, size: int = -1) -> bytes:
        b = self.f.read(size)
        self.h.update(b)
        self.n += len(b)
        return b


def scan_file(path: str, cache_dir: Path, matcher: Matcher,
              opener: Callable[[str], BinaryIO] = _open, attempts: int = 3) -> dict:
    """Cached per-file summary; streams and scans the WARC only when no summary exists."""
    out = summary_path(cache_dir, path)
    if out.exists():
        return json.loads(out.read_text(encoding="utf-8"))
    for attempt in range(attempts):
        try:
            with opener(BASE + path) as resp:
                tee = _HashingReader(resp)
                with gzip.GzipFile(fileobj=tee) as raw:
                    summary = scan(io.BufferedReader(raw, 1 << 20), matcher)
                while tee.read(1 << 20):  # hash any bytes after the last gzip member
                    pass
            break
        except (OSError, EOFError, ValueError):  # dropped stream / corrupt member: rescan
            if attempt == attempts - 1:
                raise
            time.sleep(10 * (attempt + 1))
    summary = {"file": path, "retrieved": datetime.now(timezone.utc).date().isoformat(),
               "bytes": tee.n, "sha256": tee.h.hexdigest(), **summary}
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(summary, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, out)
    return summary


def day_counts(summaries: Iterable[dict], day: date, person_ids: Iterable[str]) -> list[Observation]:
    """Distinct matching URLs per person on ``day`` across the given file summaries (0 if none)."""
    key = day.isoformat()
    hashes: dict[str, set[str]] = defaultdict(set)
    seen = False
    for s in summaries:
        slot = s["days"].get(key)
        if slot is None:
            continue
        seen = True
        for pid, hs in slot["hits"].items():
            hashes[pid].update(hs)
    if not seen:
        return []
    return [Observation(pid, "ccnews", day, float(len(hashes.get(pid, ()))))
            for pid in sorted(person_ids)]


def pull_days(start: date, end: date, cache_dir: Path, people: dict[str, str] | None = None,
              opener: Callable[[str], BinaryIO] = _open,
              log: Callable[[str], None] = lambda _m: None) -> list[Observation]:
    """Observations for every complete day in ``[start, end]`` (resumable via the cache)."""
    people = load_people() if people is None else people
    matcher = Matcher(people)
    # A day's first file can start on the previous day (previous month at a month start).
    paths: list[str] = []
    for y, m in _months(start - timedelta(days=1), end + timedelta(days=1)):
        paths += list_paths(y, m, opener)
    # Scan every uncached file the range needs, in parallel: one WARC per process.
    # Scanning is CPU-bound (~1 core per stream), so this scales with cores until
    # the network is the limit. Each file writes its own summary, so resume is unchanged.
    needed: list[str] = []
    day = start
    while day <= end:
        files = files_for_day(paths, day)
        if files is None:
            break
        needed += [p for p in files if p not in needed]
        day += timedelta(days=1)
    todo = [p for p in needed if not summary_path(cache_dir, p).exists()]
    workers = min(len(todo), WORKERS)
    if workers > 1 and opener is _open:
        log(f"scanning {len(todo)} files with {workers} processes")
        ctx = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(workers, mp_context=ctx, initializer=_init_worker,
                                 initargs=(people,)) as ex:
            for p in ex.map(_scan_in_worker, todo, [str(cache_dir)] * len(todo)):
                log(f"scanned {p}")
    obs: list[Observation] = []
    day = start
    while day <= end:
        files = files_for_day(paths, day)
        if files is None:
            break
        summaries = []
        for i, p in enumerate(files):
            log(f"{day} file {i + 1}/{len(files)} {p}")
            summaries.append(scan_file(p, cache_dir, matcher, opener))
        obs += day_counts(summaries, day, people)
        day += timedelta(days=1)
    return obs


WORKERS = int(os.environ.get("POPINDEX_CCNEWS_WORKERS") or max(1, min(6, (os.cpu_count() or 2) - 2)))
_WORKER_MATCHER: "Matcher | None" = None


def _init_worker(people: dict[str, str]) -> None:
    global _WORKER_MATCHER
    _WORKER_MATCHER = Matcher(people)


def _scan_in_worker(path: str, cache_dir: str) -> str:
    assert _WORKER_MATCHER is not None
    scan_file(path, Path(cache_dir), _WORKER_MATCHER)
    return path


class CCNewsSource(SnapshotSource):
    """Snapshot-backed for ``fetch()``; live (cached) for the daily update's ``fetch_latest()``."""

    def __init__(self, cache_dir: Path | None = None, opener: Callable[[str], BinaryIO] = _open,
                 today: Callable[[], date] | None = None, **kw):
        super().__init__("ccnews", lag_days=2, **kw)
        self.cache_dir = Path(cache_dir) if cache_dir is not None else Path(
            os.environ.get("POPINDEX_CCNEWS_CACHE") or DEFAULT_CACHE)
        self._opener = opener
        self._today = today or (lambda: datetime.now(timezone.utc).date())

    def latest_available(self) -> date | None:
        snap = super().latest_available()
        live = self._today() - timedelta(days=self.lag_days)
        return max(d for d in (snap, live) if d is not None)

    def evidence(self, day: date) -> dict | None:
        """The public WARC files the day's counts were read from (committed by the updater).

        Built from the per-file summaries already cached. ``bytes`` and
        ``sha256`` are recorded for files scanned since 2026-12-01 (null before).
        """
        snap_end = super().latest_available()
        if snap_end is not None and day <= snap_end:
            return None
        found: dict[str, Path] = {}
        prev = day - timedelta(days=1)
        for y, m in sorted({(prev.year, prev.month), (day.year, day.month)}):
            for f in (self.cache_dir / f"{y:04d}" / f"{m:02d}").glob("CC-NEWS-*.json"):
                found[f"crawl-data/CC-NEWS/{y:04d}/{m:02d}/{f.stem}.warc.gz"] = f
        # The updater asks only for days that produced values, so the day was complete
        # and every file it needs was scanned: the last one starting before it plus all
        # starting on it (files_for_day without the completeness test).
        start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
        ordered = sorted(found, key=file_start)
        before = [p for p in ordered if file_start(p) < start]
        on = [p for p in ordered if start <= file_start(p) < start + timedelta(days=1)]
        files = before[-1:] + on
        if not on:
            return None
        out, html = [], 0
        for p in files:
            s = json.loads(found[p].read_text(encoding="utf-8"))
            slot = s["days"].get(day.isoformat()) or {}
            html += slot.get("html", 0)
            out.append({"url": BASE + s.get("file", p), "bytes": s.get("bytes"),
                        "sha256": s.get("sha256"), "html_pages_on_day": slot.get("html", 0)})
        return {"source": "ccnews", "day": day.isoformat(), "files": out,
                "html_pages_on_day": html,
                "check": "download each file, compare sha256, and count distinct article URLs "
                         "of the day naming each person under policy P (popindex/sources/ccnews.py)"}

    def fetch_latest(self, person_ids, start: date, end: date) -> list[Observation]:
        snap_end = super().latest_available()
        out: list[Observation] = []
        if snap_end is not None and start <= snap_end:
            out += self._fetch_v1(person_ids, start, min(end, snap_end))
            start = snap_end + timedelta(days=1)
        if start <= end:
            wanted = None if person_ids is None else set(person_ids)
            out += [o for o in pull_days(start, end, self.cache_dir, opener=self._opener)
                    if wanted is None or o.person_id in wanted]
        out.sort(key=lambda o: (o.date, o.person_id))
        return out


SOURCE = CCNewsSource()
