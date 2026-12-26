"""The EDINET taxonomies the Financial Services Agency publishes every year."""

import io
import re
import zipfile
from collections.abc import Collection
from typing import NamedTuple

from . import _http
from ._xbrl import LABEL_FILES, read_labels

SITE = "https://www.fsa.go.jp"
_PAGE = re.compile(r'href="(?:https://www\.fsa\.go\.jp)?/search/(\d{8})\.html"')
_TITLE = re.compile(r"<title>[^<]*EDINETタクソノミ[^<]*の公表")
_DRAFT = "（案）"
_ZIP = re.compile(r'href="(/search/\d{8}/1c(?:_Taxonomy)?\.zip)"')
_NAMESPACE = re.compile(r"/taxonomy/([^/]+/\d{4}-\d{2}-\d{2})/")
# Older taxonomies, which the index page no longer lists. 20180316 is a revision within a year.
PAST_PAGES = (
    "20140310",
    "20150310",
    "20160314",
    "20170228",
    "20180228",
    "20180316",
    "20190228",
    "20191101",
    "20201110",
)


class Taxonomy(NamedTuple):
    """A published taxonomy: the date of its page (YYYYMMDD) and the URL of its ZIP."""

    release: str
    url: str

    def download(self, **options) -> bytes:
        return _http.fetch(self.url, **options)


class TaxonomyLabel(NamedTuple):
    """A label of a taxonomy.

    ``namespace`` is like ``jppfs/2025-11-01``, a part of the namespace URIs of the filings that
    use this taxonomy. ``file`` tells apart the label files of one namespace.
    """

    namespace: str
    file: str
    element_id: str
    role: str
    lang: str
    label: str


def taxonomies(skip: Collection[str] = (), **options) -> list[Taxonomy]:
    """The published taxonomies from 2014 on, without drafts. Pages of the releases in ``skip`` are not read."""

    def page(name: str) -> str:
        return _http.fetch(f"{SITE}/search/{name}.html", **options).decode("utf-8", "replace")

    releases = sorted({*PAST_PAGES, *_PAGE.findall(page("index"))} - set(skip))
    return [
        Taxonomy(release, SITE + archive.group(1))
        for release in releases
        if (html := page(release))
        and (title := _TITLE.search(html))
        and _DRAFT not in title.group(0)
        and (archive := _ZIP.search(html))
    ]


def taxonomy_labels(raw: bytes) -> list[TaxonomyLabel]:
    """Every label in the ZIP of a taxonomy."""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        return [
            TaxonomyLabel(namespace.group(1), name.rsplit("/", 1)[-1], *label)
            for name in archive.namelist()
            if name.endswith(LABEL_FILES) and (namespace := _NAMESPACE.search(name))
            for label in read_labels(archive.read(name))
        ]
