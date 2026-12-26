import asyncio
import logging
import socket
from datetime import UTC, datetime

from app.application.use_cases.receive_lab_message import ReceiveLabMessageUseCase
from app.domain.exceptions import MalformedHl7MessageError, UnsupportedMessageTypeError
from app.domain.services.metrics_collector import MetricsCollector
from app.infrastructure.transport.mllp_codec import CR, EB, deframe_mllp, frame_hl7

logger = logging.getLogger("app.mllp")


class AsyncMllpServer:
    def __init__(
        self,
        host: str,
        port: int,
        receive_use_case: ReceiveLabMessageUseCase,
        read_timeout_seconds: float = 0,
        max_payload_bytes: int = 4 * 1024 * 1024,
        charset: str = "utf-8",
        metrics_collector: MetricsCollector | None = None,
    ) -> None:
        self._host = host
        self._port = port
        self._receive_use_case = receive_use_case
        self._read_timeout_seconds = read_timeout_seconds
        self._max_payload_bytes = max_payload_bytes
        self._charset = charset
        self._metrics_collector = metrics_collector
        self._server: asyncio.AbstractServer | None = None
        self._clients: set[asyncio.StreamWriter] = set()

    @property
    def is_running(self) -> bool:
        return self._server is not None

    async def start(self) -> None:
        if self._server is not None:
            return

        self._server = await asyncio.start_server(
            self._handle_client,
            self._host,
            self._port,
            limit=self._max_payload_bytes,
        )

    async def stop(self) -> None:
        if self._server is None:
            return

        self._server.close()
        for client in tuple(self._clients):
            client.close()
        await self._server.wait_closed()
        self._server = None

    async def _handle_client(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        peer = writer.get_extra_info("peername")
        source_peer = str(peer) if peer is not None else "unknown"

        # Analyzers keep one connection open between samples; keepalive reaps dead peers.
        client_socket = writer.get_extra_info("socket")
        if client_socket is not None:
            client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        self._clients.add(writer)

        prefixed = False

        def reply(ack: str) -> None:
            if not prefixed:
                writer.write(frame_hl7(ack, self._charset))
                return
            # Answer in the same framing and style the analyzer used.
            block = frame_hl7(self._like_sender(ack, self._header(frame)), self._charset)
            writer.write(len(block).to_bytes(4, "big") + block)

        try:
            while True:
                try:
                    frame, prefixed = await asyncio.wait_for(
                        self._read_frame(reader),
                        timeout=self._read_timeout_seconds or None,
                    )
                except TimeoutError:
                    break
                except asyncio.IncompleteReadError:
                    break
                except asyncio.LimitOverrunError:
                    logger.error("mllp_frame_too_large peer=%s", source_peer)
                    ack = self._error_ack("AR", "frame exceeds max payload size")
                    reply(ack)
                    await writer.drain()
                    break

                if len(frame) > self._max_payload_bytes:
                    ack = self._error_ack("AR", "frame exceeds max payload size")
                    reply(ack)
                    await writer.drain()
                    continue

                try:
                    raw_payload = deframe_mllp(frame=frame, encoding=self._charset)
                    # Storing runs in a thread so other analyzers and the screen are not held up.
                    result = await asyncio.to_thread(
                        self._receive_use_case.execute,
                        raw_payload=raw_payload,
                        source_peer=source_peer,
                    )
                    ack = result.ack_payload
                except (MalformedHl7MessageError, UnsupportedMessageTypeError) as exc:
                    if self._metrics_collector is not None:
                        self._metrics_collector.record_inbound_rejected()
                    logger.warning("mllp_message_rejected peer=%s reason=%s", source_peer, exc)
                    ack = self._error_ack("AR", str(exc), self._control_id(frame))
                except Exception:
                    if self._metrics_collector is not None:
                        self._metrics_collector.record_inbound_rejected()
                    logger.exception("mllp_processing_failed peer=%s", source_peer)
                    control_id = self._control_id(frame)
                    ack = self._error_ack("AE", "internal processing error", control_id)

                reply(ack)
                await writer.drain()
        finally:
            self._clients.discard(writer)
            writer.close()
            await writer.wait_closed()

    async def _read_frame(self, reader: asyncio.StreamReader) -> tuple[bytes, bool]:
        """Next block up to EB, and whether it came with a length prefix.

        Genrui analyzers put a 4-byte big-endian length before each MLLP block. Its
        first byte is zero for any size we accept, which plain MLLP never starts with.
        """
        first = await reader.readexactly(1)
        # The CR that may follow EB is left over from the previous block.
        while first in (b"\r", b"\n"):
            first = await reader.readexactly(1)

        if first == b"\x00":
            length = int.from_bytes(first + await reader.readexactly(3), "big")
            if length > self._max_payload_bytes:
                raise asyncio.LimitOverrunError("frame exceeds max payload size", 0)
            block = await reader.readexactly(length)
            return block.rstrip(CR), True

        if first == EB:
            return first, False
        return first + await reader.readuntil(EB), False

    @staticmethod
    def _like_sender(ack: str, incoming: list[str]) -> str:
        """The reply a Genrui KT-40 accepts, verified on the device.

        Its own sender and trailing header fields, its control ID, an accepted text
        in MSA and every segment ended by CR.
        """
        header, *segments = ack.split("\r")
        fields = header.split("|")
        if len(incoming) > 11:
            fields = [*fields[:2], *incoming[2:4], "", "", *fields[6:12], *incoming[12:]]
            fields[9] = incoming[9]  # MSH-10
        segments = [
            f"{segment}|Message accepted|||0|" if segment.startswith("MSA|AA|") else segment
            for segment in segments
        ]
        return "\r".join(["|".join(fields), *segments, ""])

    def _header(self, frame: bytes) -> list[str]:
        """MSH fields of a received block, so MSH-n is at index n - 1."""
        header = frame[1:].decode(self._charset, errors="replace").split("\r")[0]
        return header.rstrip("\n\x1c").split("|")

    def _control_id(self, frame: bytes) -> str:
        """Best-effort MSH-10, so the analyzer can tell which message failed."""
        fields = self._header(frame)
        return fields[9] if len(fields) > 9 and fields[9] else "UNKNOWN"

    def _error_ack(self, code: str, text: str, control_id: str = "UNKNOWN") -> str:
        timestamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
        safe_text = text.replace("\r", " ").replace("\n", " ")
        return (
            f"MSH|^~\\&|LIS_GATEWAY|NEXOBIO|||{timestamp}||ACK|ERROR|P|2.3.1\r"
            f"MSA|{code}|{control_id}|{safe_text}"
        )
