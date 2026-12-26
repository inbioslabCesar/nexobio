"""Framing and dialect seen in a capture of a Genrui KT-40. The values are made up."""

import asyncio
import base64

from app.infrastructure.drivers.registry import StaticDriverRegistry
from app.infrastructure.services.simple_hl7_parser import SimpleHl7Parser
from app.infrastructure.transport.async_mllp_server import AsyncMllpServer
from app.infrastructure.transport.mllp_codec import TRAILER, frame_hl7
from app.interfaces.http import api

BITMAP = base64.b64encode(b"BM" + b"\x00" * 30).decode()
RESULT = "\r".join(
    [
        r"MSH|^~\&|Genrui|KT-40|||20240425232509||ORU^R01|2575|P|2.3.1|||||CHA|UTF-8|||",
        "PID|1||1111|||||O",
        "OBR|1||||||20240425232501",
        "OBX|1|NM|^Mid%^||12.3|%|1.0-15.0||||F",
        "OBX|2|NM|^RDW-CV^||19.0|%|11.0-16.0|RH|||F",
        f"OBX|3|ED|^RBCHistogram_BMP^||^Image^BMP^Base64^{BITMAP.encode().hex()}||||||F",
    ]
)


def _prefixed(payload: str) -> bytes:
    block = frame_hl7(payload)
    return len(block).to_bytes(4, "big") + block


def test_reads_the_kt40_dialect() -> None:
    result = StaticDriverRegistry().get("genrui-kt40").extract(SimpleHl7Parser().parse(RESULT))

    assert result.sample_id == "1111"
    mid, rdw, histogram = result.observations
    assert (mid.code, mid.name, mid.value, mid.units) == ("MID%", "Mid%", "12.3", "%")
    assert rdw.code == "RDW_CV"
    assert rdw.flags == ("R", "H")
    assert histogram.image == f"data:image/bmp;base64,{BITMAP}"


def test_length_prefixed_blocks_are_answered_the_same_way() -> None:
    # Padded to 0x1C00 bytes: the prefix then holds the end-of-block byte.
    padding = "\rNTE|" + "A" * (0x1C00 - len(frame_hl7(RESULT)) - 5)
    payloads = [RESULT + padding, RESULT.replace("|2575|", "|2576|")]

    async def exchange() -> list[bytes]:
        api._seed_default_profiles()
        server = AsyncMllpServer("127.0.0.1", 0, api.receive_lab_message_use_case)
        await server.start()
        assert server._server is not None
        port = server._server.sockets[0].getsockname()[1]
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        replies = []
        try:
            for payload in payloads:
                writer.write(_prefixed(payload))
                await writer.drain()
                length = int.from_bytes(await asyncio.wait_for(reader.readexactly(4), 3), "big")
                replies.append(await asyncio.wait_for(reader.readexactly(length), 3))
        finally:
            await asyncio.wait_for(server.stop(), 3)
            writer.close()
        return replies

    assert _prefixed(payloads[0])[:4] == b"\x00\x00\x1c\x00"
    first, second = asyncio.run(exchange())

    header = first[1:].split(b"\r")[0].split(b"|")
    assert header[2:6] == [b"Genrui", b"KT-40", b"", b""]
    assert header[8:12] == [b"ACK^R01", b"2575", b"P", b"2.3.1"]
    assert header[16:18] == [b"CHA", b"UTF-8"]
    assert first.endswith(b"\rMSA|AA|2575|Message accepted|||0|\r" + TRAILER)
    assert b"MSA|AA|2576" in second
