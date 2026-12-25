# edinet-client

Download filings from [EDINET](https://disclosure2.edinet-fsa.go.jp/), Japan's corporate disclosure system, in Python, and read every value of their XBRL as written.

```bash
pip install edinet-client
```

Python 3.11 or later. No dependencies.

```python
import edinet_client as edinet

client = edinet.Client(api_key)
reports = [f for f in client.filings("2026-06-26") if f["docTypeCode"] == "120" and f["xbrlFlag"] == "1"]
filing = edinet.read_filing(client.download(reports[0]["docID"]))
sales = [(f.context_id, f.value) for f in filing.facts if f.element_id == "jppfs_cor:NetSales"]
```

The API key is free: see the [EDINET API guide](https://disclosure2dl.edinet-fsa.go.jp/guide/static/disclosure/WZEK0110.html). `Client` waits 4 seconds between requests; change it with `interval`.

| Function | Returns |
|---|---|
| `client.filings(day)` | the filings submitted on a day |
| `client.download(doc_id, type=1)` | the ZIP with the XBRL, or the PDF (2), attachments (3), English documents (4) or CSV (5) |
| `read_filing(zip)` | the values, contexts, namespaces and the company's own labels |
| `companies()`, `funds()` | the EDINET code list and the fund code list |
| `taxonomies()`, `taxonomy_labels(zip)` | the yearly taxonomies, and the names of their elements |

Only the first two need an API key.

## Development

```bash
uv sync
uv run pytest
```

## Release

Raise `version` in `pyproject.toml` with `uv version <version>` in the pull request. Merging it uploads that version to PyPI and creates the GitHub release. A merge that keeps the version releases nothing.

## License

MIT
