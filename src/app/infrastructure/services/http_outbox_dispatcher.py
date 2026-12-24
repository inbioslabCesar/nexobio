from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.domain.services.outbox_dispatcher import OutboxDispatcher


class HttpOutboxDispatcher(OutboxDispatcher):
    def __init__(self, endpoint: str, timeout_seconds: float) -> None:
        self._endpoint = endpoint
        self._timeout_seconds = timeout_seconds

    def dispatch(self, topic: str, payload: str) -> None:
        request = Request(
            url=self._endpoint,
            data=payload.encode("utf-8"),
            headers={
                "Content-Type": "application/hl7-v2; charset=utf-8",
                "X-Message-Topic": topic,
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=self._timeout_seconds) as response:
                status_code = int(response.getcode())
                if status_code >= 400:
                    raise RuntimeError(f"dispatch failed with status {status_code}")
        except HTTPError as exc:
            raise RuntimeError(f"dispatch failed with status {exc.code}") from exc
        except URLError as exc:
            raise RuntimeError("dispatch failed due to network error") from exc
