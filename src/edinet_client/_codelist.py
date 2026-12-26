"""The EDINET code list (companies and other filers) and the fund code list."""

import csv
import io
import zipfile

from . import _http

CODELISTS = "https://disclosure2dl.edinet-fsa.go.jp/searchdocument/codelist"

# In the order of the columns, whose headers are Japanese.
COMPANY_FIELDS = (
    "edinet_code",
    "submitter_type",
    "listing_status",
    "consolidated",
    "capital",
    "fiscal_year_end",
    "filer_name",
    "filer_name_en",
    "filer_name_kana",
    "address",
    "industry",
    "sec_code",
    "corporate_number",
)
FUND_FIELDS = (
    "fund_code",
    "sec_code",
    "fund_name",
    "fund_name_kana",
    "security_type",
    "specified_period_1",
    "specified_period_2",
    "edinet_code",
    "issuer_name",
)


def _rows(raw: bytes, csv_name: str, fields: tuple[str, ...]) -> list[dict[str, str | None]]:
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        text = archive.read(csv_name).decode("cp932")
    # The first line holds the date and the count, the second the headers.
    _, header, *lines = csv.reader(io.StringIO(text))
    if len(header) != len(fields):
        raise ValueError(f"{csv_name}: expected {len(fields)} columns, found {len(header)}: {header}")
    return [dict(zip(fields, (value or None for value in line), strict=True)) for line in lines if line]


def companies(**options) -> list[dict[str, str | None]]:
    """Every filer with an EDINET code, with the keys of ``COMPANY_FIELDS``."""
    return _rows(_http.fetch(f"{CODELISTS}/Edinetcode.zip", **options), "EdinetcodeDlInfo.csv", COMPANY_FIELDS)


def funds(**options) -> list[dict[str, str | None]]:
    """Every fund with a fund code, with the keys of ``FUND_FIELDS``."""
    return _rows(_http.fetch(f"{CODELISTS}/Fundcode.zip", **options), "FundcodeDlInfo.csv", FUND_FIELDS)
