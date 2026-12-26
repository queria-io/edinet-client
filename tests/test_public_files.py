from unittest.mock import patch

import pytest
from test_xbrl import LABEL, LABELS, make_zip

import edinet_client as edinet
from edinet_client import _http, _taxonomy

PAGES = {
    "index": '<a href="/search/20251111.html">a</a><a href="https://www.fsa.go.jp/search/20260911.html">b</a>',
    "20250000": '<title>2025年版EDINETタクソノミの公表について</title><a href="/search/20250000/1c.zip">',
    "20251111": '<title>2026年版EDINETタクソノミの公表について</title><a href="/search/20251111/1c_Taxonomy.zip">',
    "20260911": '<title>2027年版EDINETタクソノミ（案）の公表について</title><a href="/search/20260911/1c_Taxonomy.zip">',
}
OLD = ("20250000", "https://www.fsa.go.jp/search/20250000/1c.zip")
NEW = ("20251111", "https://www.fsa.go.jp/search/20251111/1c_Taxonomy.zip")


def test_taxonomies_leaves_out_drafts_and_skipped_releases():
    read = []

    def fetch(url, **options):
        read.append(url.rpartition("/")[2].removesuffix(".html"))
        return PAGES[read[-1]].encode()

    with patch.object(_taxonomy, "PAST_PAGES", ("20250000",)), patch.object(_http, "fetch", fetch):
        assert edinet.taxonomies() == [OLD, NEW]
        read.clear()
        assert edinet.taxonomies(skip=["20250000"]) == [NEW]
    assert "20250000" not in read


def test_taxonomy_labels_leaves_out_samples():
    raw = make_zip({"t/taxonomy/jpcrp/2025-11-01/label/jpcrp_lab.xml": LABELS, "t/samples/x_lab.xml": LABELS})
    assert edinet.taxonomy_labels(raw) == [("jpcrp/2025-11-01", "jpcrp_lab.xml", *LABEL)]


def _codelist(columns):
    quoted = [["ダウンロード実行日", "件数"], [f"列{i}" for i in range(columns)], ["E00000", *[""] * (columns - 1)]]
    text = "".join(",".join(f'"{value}"' for value in line) + "\r\n" for line in quoted)
    return make_zip({"EdinetcodeDlInfo.csv": text.encode("cp932")})


def test_companies():
    with patch.object(_http, "fetch", lambda url, **options: _codelist(13)):
        rows = edinet.companies()
    assert rows == [{**dict.fromkeys(edinet.COMPANY_FIELDS), "edinet_code": "E00000"}]


def test_an_added_column_is_an_error():
    with patch.object(_http, "fetch", lambda url, **options: _codelist(14)), pytest.raises(ValueError, match="found 14"):
        edinet.companies()
