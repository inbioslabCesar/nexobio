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
