import asyncio
from datetime import UTC, datetime

from app.application.use_cases.receive_lab_message import ReceiveLabMessageUseCase
from app.domain.exceptions import MalformedHl7MessageError, UnsupportedMessageTypeError
from app.domain.services.metrics_collector import MetricsCollector
from app.infrastructure.transport.mllp_codec import TRAILER, deframe_mllp, frame_hl7


class AsyncMllpServer:
    def __init__(
        self,
        host: str,
        port: int,
        receive_use_case: ReceiveLabMessageUseCase,
        read_timeout_seconds: float = 10.0,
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
        await self._server.wait_closed()
        self._server = None

    async def _handle_client(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        peer = writer.get_extra_info("peername")
        source_peer = str(peer) if peer is not None else "unknown"

        try:
            while True:
                try:
                    frame = await asyncio.wait_for(
                        reader.readuntil(TRAILER),
                        timeout=self._read_timeout_seconds,
                    )
                except TimeoutError:
                    break
                except asyncio.IncompleteReadError:
                    break

                if len(frame) > self._max_payload_bytes:
                    ack = self._error_ack("AR", "frame exceeds max payload size")
                    writer.write(frame_hl7(ack, self._charset))
                    await writer.drain()
                    continue

                try:
                    raw_payload = deframe_mllp(frame=frame, encoding=self._charset)
                    result = self._receive_use_case.execute(
                        raw_payload=raw_payload,
                        source_peer=source_peer,
                    )
                    ack = result.ack_payload
                except (MalformedHl7MessageError, UnsupportedMessageTypeError) as exc:
                    if self._metrics_collector is not None:
                        self._metrics_collector.record_inbound_rejected()
                    ack = self._error_ack("AR", str(exc))
                except Exception:
                    if self._metrics_collector is not None:
                        self._metrics_collector.record_inbound_rejected()
                    ack = self._error_ack("AE", "internal processing error")

                writer.write(frame_hl7(ack, self._charset))
                await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    def _error_ack(self, code: str, text: str) -> str:
        timestamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
        safe_text = text.replace("\r", " ").replace("\n", " ")
        return (
            f"MSH|^~\\&|LIS_GATEWAY|NEXOBIO|||{timestamp}||ACK|ERROR|P|2.3.1\r"
            f"MSA|{code}|UNKNOWN|{safe_text}"
        )
