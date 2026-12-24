import asyncio

from app.infrastructure.transport.async_mllp_server import AsyncMllpServer
from app.infrastructure.transport.mllp_codec import TRAILER, frame_hl7
from app.interfaces.http import api

MESSAGE = "MSH|^~\\&|B&E|HEMAX5|||20080508145844||ORU^R01|7|P|2.3.1"


async def _exchange(payloads: list[str], max_payload_bytes: int = 4096) -> list[bytes]:
    api._seed_default_profiles()
    server = AsyncMllpServer(
        "127.0.0.1", 0, api.receive_lab_message_use_case, max_payload_bytes=max_payload_bytes
    )
    await server.start()
    assert server._server is not None
    port = server._server.sockets[0].getsockname()[1]
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    replies = []
    try:
        for payload in payloads:
            writer.write(frame_hl7(payload))
            await writer.drain()
            replies.append(await asyncio.wait_for(reader.readuntil(TRAILER), 3))
    finally:
        # Stop while the analyzer is still connected: shutdown must not hang.
        await asyncio.wait_for(server.stop(), 3)
        writer.close()
    return replies


def test_one_connection_serves_several_samples() -> None:
    replies = asyncio.run(_exchange([MESSAGE, MESSAGE.replace("|7|", "|8|")]))

    assert b"MSA|AA|7" in replies[0]
    assert b"MSA|AA|8" in replies[1]


def test_oversize_frame_is_answered_with_rejection() -> None:
    replies = asyncio.run(_exchange([MESSAGE + "\rOBX|" + "A" * 5000], max_payload_bytes=1024))

    assert b"MSA|AR|" in replies[0]


def test_error_reply_carries_the_control_id() -> None:
    replies = asyncio.run(_exchange([MESSAGE.replace("ORU^R01", "ADT^A01").replace("B&E", "X")]))

    assert b"MSA|AR|7|" in replies[0]


def test_accepts_frames_closed_without_cr_and_crlf_segments() -> None:
    """What a real Hemax 53 sends: CR+LF between segments and EB without the final CR."""

    async def exchange() -> list[bytes]:
        api._seed_default_profiles()
        server = AsyncMllpServer("127.0.0.1", 0, api.receive_lab_message_use_case)
        await server.start()
        assert server._server is not None
        port = server._server.sockets[0].getsockname()[1]
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        replies = []
        try:
            for control_id, trailer in (("11", b"\x1c"), ("12", b"\x1c\r"), ("13", b"\x1c")):
                header = f"MSH|^~\\&|Biotoo|HA-5000|LIS||2026||ORU^R01|{control_id}|P|2.3.1"
                payload = header + "\r\nOBX|1|NM||WBC||5.43|10^9/L|3.50-9.50||||F\r\n"
                writer.write(b"\x0b" + payload.encode() + trailer)
                await writer.drain()
                replies.append(await asyncio.wait_for(reader.readuntil(TRAILER), 3))
        finally:
            await asyncio.wait_for(server.stop(), 3)
            writer.close()
        return replies

    replies = asyncio.run(exchange())

    for control_id, reply in zip(("11", "12", "13"), replies, strict=True):
        assert f"MSA|AA|{control_id}".encode() in reply
