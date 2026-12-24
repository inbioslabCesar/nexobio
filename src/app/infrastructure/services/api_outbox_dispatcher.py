import json
from typing import IO
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from app.domain.exceptions import (
    DispatchHeldError,
    DispatchRejectedError,
    DispatchUnavailableError,
)
from app.domain.services.outbox_dispatcher import OutboxDispatcher

_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class _NoRedirect(HTTPRedirectHandler):
    # A followed redirect turns the POST into a GET and would leak the key.
    def redirect_request(
        self, req: Request, fp: IO[bytes], code: int, msg: str, headers: object, newurl: str
    ) -> None:
        return None


class ApiOutboxDispatcher(OutboxDispatcher):
    """Sends the common JSON result to a system that answers {"ok": true}."""

    def __init__(self, url: str, api_key: str, timeout_seconds: float) -> None:
        parts = urlsplit(url)
        if parts.scheme != "https" and parts.hostname not in _LOCAL_HOSTS:
            raise ValueError("the results API must use https")
        self._url = url
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._opener = build_opener(_NoRedirect)

    def dispatch(self, topic: str, payload: str) -> None:
        _ = topic
        request = Request(
            url=self._url,
            data=payload.encode("utf-8"),
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "Accept": "application/json",
                "User-Agent": "NexoBio",
                "X-Lis-Key": self._api_key,
            },
            method="POST",
        )

        try:
            with self._opener.open(request, timeout=self._timeout_seconds) as response:
                body = response.read(65536)
        except HTTPError as exc:
            message = f"destination answered {exc.code}"
            if exc.code in (401, 402, 403):
                raise DispatchHeldError(message) from exc
            if exc.code == 422:
                raise DispatchRejectedError(message) from exc
            raise DispatchUnavailableError(message) from exc
        except (URLError, OSError) as exc:
            raise DispatchUnavailableError("destination unreachable") from exc

        try:
            accepted = json.loads(body)["ok"] is True
        except (ValueError, KeyError, TypeError):
            accepted = False
        if not accepted:
            raise DispatchUnavailableError("destination did not confirm the delivery")
