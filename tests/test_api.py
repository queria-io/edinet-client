import json
from email.message import Message
from unittest.mock import patch
from urllib.error import HTTPError

import pytest

import edinet_client as edinet
from edinet_client import _http


def _client(*bodies, sent=None):
    """A client whose requests answer with each body in turn."""
    remaining = list(bodies)

    def fetch(url, **options):
        (sent if sent is not None else []).append((url, options))
        body = remaining.pop(0)
        if isinstance(body, Exception):
            raise body
        return body if isinstance(body, bytes) else json.dumps(body).encode()

    return edinet.Client("secret", interval=0, user_agent="test/1"), patch.object(_http, "fetch", fetch)


def _error(code):
    return HTTPError("https://example.com", code, "", Message(), None)


def test_filings():
    sent = []
    client, answers = _client({"metadata": {"status": "200"}, "results": [{"docID": "S1"}]}, sent=sent)
    with answers:
        assert client.filings("2026-06-26") == [{"docID": "S1"}]
    url, options = sent[0]
    assert url.startswith("https://api.edinet-fsa.go.jp/api/v2/documents.json?date=2026-06-26&type=2&")
    assert options["label"] == "documents.json"
    assert options["user_agent"] == "test/1"


def test_a_day_without_filings():
    client, answers = _client({"metadata": {"status": "404"}}, _error(404))
    with answers:
        assert [client.filings("2026-06-27"), client.filings("2026-06-28")] == [[], []]


def test_a_rejected_key_is_an_error():
    # This is what EDINET sends, with HTTP status 200.
    rejected = {"StatusCode": 401, "message": "Access denied due to invalid subscription key."}
    client, answers = _client(rejected, rejected)
    with answers:
        with pytest.raises(edinet.ApiError, match="401 .Access denied") as error:
            client.filings("2026-06-26")
        assert error.value.status == "401"
        with pytest.raises(edinet.ApiError, match="S1: API status 401"):
            client.download("S1")


def test_an_answer_without_a_status_is_an_error():
    client, answers = _client({})
    with answers, pytest.raises(edinet.ApiError, match="unknown"):
        client.filings("2026-06-26")


def test_download():
    client, answers = _client(b"PK..", b"%PDF-1.7", {"metadata": {"status": "404"}}, _error(404))
    with answers:
        assert [client.download("S1"), client.download("S1", type=2)] == [b"PK..", b"%PDF-1.7"]
        assert [client.download("S2"), client.download("S3")] == [None, None]


def test_download_does_not_return_an_error_page():
    client, answers = _client({"metadata": {"status": "429"}}, b"<html>", _error(400))
    with answers:
        with pytest.raises(edinet.ApiError, match="429"):
            client.download("S1")
        with pytest.raises(edinet.ApiError, match="neither a file nor JSON"):
            client.download("S1")
        with pytest.raises(HTTPError):
            client.download("S1")


def test_the_key_stays_out_of_messages():
    assert "secret" not in repr(edinet.Client("secret"))


def test_the_document_id_is_escaped_in_the_url():
    sent = []
    client, answers = _client(b"PK", sent=sent)
    with answers:
        client.download("S1 /Ａ\n")
    assert sent[0][0].startswith("https://api.edinet-fsa.go.jp/api/v2/documents/S1%20%2F%EF%BC%A1%0A?type=1&")


def test_requests_are_spaced():
    client = edinet.Client("secret", interval=4)
    slept = []
    with (
        patch.object(_http, "fetch", lambda *a, **k: b"PK"),
        patch("time.monotonic", lambda: 100.0),
        patch("time.sleep", slept.append),
    ):
        client.download("S1")
        client.download("S2")
        client.download("S3")
    assert slept == [0, 4, 8]
