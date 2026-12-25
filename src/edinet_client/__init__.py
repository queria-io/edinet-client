"""Download filings from EDINET, Japan's corporate disclosure system, and read their XBRL.

``Client`` lists and downloads filings. ``companies`` and ``funds`` read the code lists, and
``taxonomies`` finds the yearly taxonomies; these need no API key. ``read_filing`` and
``taxonomy_labels`` turn the ZIP files into rows, with values as they are written in the XBRL.
"""

from ._api import ApiError, Client
from ._codelist import COMPANY_FIELDS, FUND_FIELDS, companies, funds
from ._taxonomy import Taxonomy, TaxonomyLabel, taxonomies, taxonomy_labels
from ._xbrl import Context, Fact, Filing, Label, read_filing, read_instance, read_labels

__all__ = [
    "COMPANY_FIELDS",
    "FUND_FIELDS",
    "ApiError",
    "Client",
    "Context",
    "Fact",
    "Filing",
    "Label",
    "Taxonomy",
    "TaxonomyLabel",
    "companies",
    "funds",
    "read_filing",
    "read_instance",
    "read_labels",
    "taxonomies",
    "taxonomy_labels",
]
