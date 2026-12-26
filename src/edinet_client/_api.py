"""The EDINET API v2: the list of filings of a day, and the files of a filing."""

import json
import threading
import time
from dataclasses import dataclass, field
from datetime import date
from urllib.error import HTTPError
from urllib.parse import quote, urlencode

from . import _http

API = "https://api.edinet-fsa.go.jp/api/v2"
# EDINET asks for 3 to 5 seconds between requests.
DEFAULT_INTERVAL = 4.0


class ApiError(RuntimeError):
    """The API answered with an error. EDINET sends most of them with HTTP status 200."""

    def __init__(self, target: str, status: str, message: str | None = None) -> None:
        super().__init__(f"{target}: API status {status}" + (f" ({message})" if message else ""))
        self.status = status


def _status(body: dict) -> tuple[str, str | None]:
    """The status and message of a response: under ``metadata``, or at the top for a rejected key."""
    metadata = body.get("metadata") or {}
    status = metadata.get("status") or body.get("StatusCode") or body.get("statusCode")
    return str(status or ""), metadata.get("message") or body.get("message")


@dataclass
class Client:
    """An API key and the pace of requests. Threads can share one client.

    ``options`` go to the HTTP layer: ``timeout``, ``retries``, ``backoff`` and ``max_wait``.
    """

    api_key: str = field(repr=False)
    interval: float = DEFAULT_INTERVAL
    user_agent: str | None = None
    options: dict = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)
    _next: float = field(default=0.0, init=False, repr=False)

    def _wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            at = max(now, self._next)
            self._next = at + self.interval
        time.sleep(at - now)

    def _get(self, path: str, **params: str) -> bytes | None:
        """The body, or None on HTTP 404."""
        self._wait()
        query = urlencode({**params, "Subscription-Key": self.api_key})
        try:
            # The URL holds the key, so messages name the path only.
            return _http.fetch(f"{API}/{path}?{query}", user_agent=self.user_agent, label=path, **self.options)
        except HTTPError as error:
            if error.code == 404:
                return None
            raise

    def filings(self, day: date | str) -> list[dict]:
        """The filings submitted on ``day`` (a date or YYYY-MM-DD), as the API gives them.

        A day without filings gives an empty list. Raises ``ApiError`` when the API
        reports an error, such as a rejected key.
        """
        target = f"documents.json {day}"
        raw = self._get("documents.json", date=str(day), type="2")
        body = json.loads(raw) if raw is not None else {}
        status, message = ("404", None) if raw is None else _status(body)
        if status == "404":
            return []
        if status != "200":
            raise ApiError(target, status or "unknown", message)
        return body.get("results") or []

    def download(self, doc_id: str, type: int = 1) -> bytes | None:
        """A file of the filing ``doc_id``, or None when EDINET does not have it.

        ``type``: 1 the ZIP with the XBRL, 2 the PDF, 3 the attachments, 4 the English
        documents, 5 the CSV made from the XBRL.
        """
        raw = self._get(f"documents/{quote(doc_id, safe='')}", type=str(type))
        if raw is None or raw.startswith((b"PK", b"%PDF")):
            return raw
        try:
            status, message = _status(json.loads(raw))
        except (ValueError, AttributeError):
            status, message = "unknown", "the response is neither a file nor JSON"
        if status == "404":
            return None
        raise ApiError(doc_id, status or "unknown", message)
