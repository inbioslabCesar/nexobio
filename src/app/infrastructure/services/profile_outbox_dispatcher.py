import socket
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.domain.exceptions import MalformedHl7MessageError
from app.domain.repositories.instrument_profile_repository import InstrumentProfileRepository
from app.domain.services.outbox_dispatcher import OutboxDispatcher
from app.infrastructure.transport.mllp_codec import TRAILER, deframe_mllp, frame_hl7


class ProfileOutboxDispatcher(OutboxDispatcher):
    def __init__(
        self,
        profile_repository: InstrumentProfileRepository,
        default_timeout_seconds: float,
        charset: str,
        max_ack_bytes: int,
    ) -> None:
        self._profile_repository = profile_repository
        self._default_timeout_seconds = default_timeout_seconds
        self._charset = charset
        self._max_ack_bytes = max_ack_bytes

    def dispatch(self, topic: str, payload: str) -> None:
        profile_id = self._extract_profile_id(topic)
        if not profile_id:
            raise RuntimeError("outbox topic does not include profile id")

        profile = self._profile_repository.find_by_id(profile_id)
        if profile is None:
            raise RuntimeError(f"profile '{profile_id}' was not found")

        transport = profile.outbound_transport.strip().lower()
        timeout_seconds = (
            profile.outbound_timeout_seconds
            if profile.outbound_timeout_seconds > 0
            else self._default_timeout_seconds
        )
        target = profile.outbound_target.strip() if profile.outbound_target else ""

        if transport == "none":
            return
        if transport == "http":
            self._dispatch_http(
                url=target,
                topic=topic,
                payload=payload,
                timeout_seconds=timeout_seconds,
            )
            return
        if transport == "mllp":
            self._dispatch_mllp(target=target, payload=payload, timeout_seconds=timeout_seconds)
            return

        raise RuntimeError(f"unsupported outbound transport '{transport}'")

    @staticmethod
    def _extract_profile_id(topic: str) -> str:
        prefix = "lis.inbound.raw."
        if not topic.startswith(prefix):
            return ""
        return topic[len(prefix) :]

    def _dispatch_http(self, url: str, topic: str, payload: str, timeout_seconds: float) -> None:
        if not url:
            raise RuntimeError("outbound_target is required for http transport")

        request = Request(
            url=url,
            data=payload.encode(self._charset),
            headers={
                "Content-Type": f"application/hl7-v2; charset={self._charset}",
                "X-Message-Topic": topic,
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=timeout_seconds) as response:
                status_code = int(response.getcode())
                if status_code >= 400:
                    raise RuntimeError(f"dispatch failed with status {status_code}")
        except HTTPError as exc:
            raise RuntimeError(f"dispatch failed with status {exc.code}") from exc
        except URLError as exc:
            raise RuntimeError("dispatch failed due to network error") from exc

    def _dispatch_mllp(self, target: str, payload: str, timeout_seconds: float) -> None:
        host, port = self._parse_host_port(target)
        frame = frame_hl7(payload, encoding=self._charset)

        with socket.create_connection((host, port), timeout=timeout_seconds) as conn:
            conn.settimeout(timeout_seconds)
            conn.sendall(frame)
            ack_frame = self._read_frame(conn)

        try:
            ack = deframe_mllp(ack_frame, encoding=self._charset)
        except MalformedHl7MessageError as exc:
            raise RuntimeError("invalid ACK frame returned by target") from exc

        segments = ack.replace("\n", "\r").split("\r")
        msa = next((s.split("|") for s in segments if s.startswith("MSA|")), None)
        if msa is None:
            raise RuntimeError("target ACK has no MSA segment")
        if msa[1] not in ("AA", "CA"):
            detail = msa[3] if len(msa) > 3 else ""
            raise RuntimeError(f"target rejected the message: {msa[1]} {detail}".strip())

    def _read_frame(self, conn: socket.socket) -> bytes:
        data = b""
        while not data.endswith(TRAILER):
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
            if len(data) > self._max_ack_bytes:
                raise RuntimeError("ack payload too large")

        if not data.endswith(TRAILER):
            raise RuntimeError("target did not return a complete MLLP ACK")

        return data

    @staticmethod
    def _parse_host_port(target: str) -> tuple[str, int]:
        value = target.strip()
        if ":" not in value:
            raise RuntimeError("mllp outbound_target must use host:port format")

        host, raw_port = value.rsplit(":", 1)
        host = host.strip()
        if not host:
            raise RuntimeError("mllp outbound_target host is required")

        try:
            port = int(raw_port)
        except ValueError as exc:
            raise RuntimeError("mllp outbound_target port is invalid") from exc

        if port <= 0 or port > 65535:
            raise RuntimeError("mllp outbound_target port is out of range")

        return host, port
