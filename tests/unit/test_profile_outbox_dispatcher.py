import socket
import threading

import pytest

from app.domain.entities.instrument_profile import InstrumentProfile
from app.infrastructure.repositories.in_memory_instrument_profile_repository import (
    InMemoryInstrumentProfileRepository,
)
from app.infrastructure.services.profile_outbox_dispatcher import ProfileOutboxDispatcher
from app.infrastructure.transport.mllp_codec import TRAILER, deframe_mllp, frame_hl7


def _start_mllp_ack_server() -> tuple[int, list[str], threading.Thread]:
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = int(server.getsockname()[1])
    received_payloads: list[str] = []

    def _run() -> None:
        try:
            conn, _ = server.accept()
            with conn:
                data = b""
                while not data.endswith(TRAILER):
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    data += chunk

                received_payloads.append(deframe_mllp(data))
                conn.sendall(frame_hl7("MSH|^~\\&|LIS|FAC|INS|LAB||20241125090000||ACK^R01|1|P|2.3.1\rMSA|AA|1"))
        finally:
            server.close()

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    return port, received_payloads, thread


def test_profile_dispatcher_skips_none_transport() -> None:
    repository = InMemoryInstrumentProfileRepository(
        initial_profiles=[
            InstrumentProfile(
                profile_id="p1",
                name="Profile 1",
                sender_application=None,
                sender_facility=None,
                hl7_version="2.3.1",
                charset="UNICODE UTF-8",
                supported_message_types=("ORU",),
                outbound_transport="none",
                outbound_target=None,
                outbound_timeout_seconds=5.0,
            )
        ]
    )

    dispatcher = ProfileOutboxDispatcher(
        profile_repository=repository,
        default_timeout_seconds=5,
        charset="utf-8",
        max_ack_bytes=1024 * 1024,
    )

    dispatcher.dispatch(topic="lis.inbound.raw.p1", payload="MSH|^~\\&|X|Y")


def test_profile_dispatcher_raises_for_missing_profile() -> None:
    repository = InMemoryInstrumentProfileRepository()
    dispatcher = ProfileOutboxDispatcher(
        profile_repository=repository,
        default_timeout_seconds=5,
        charset="utf-8",
        max_ack_bytes=1024 * 1024,
    )

    with pytest.raises(RuntimeError):
        dispatcher.dispatch(topic="lis.inbound.raw.missing", payload="MSH|^~\\&|X|Y")


def test_profile_dispatcher_sends_mllp_when_profile_requires_it() -> None:
    port, received_payloads, thread = _start_mllp_ack_server()
    repository = InMemoryInstrumentProfileRepository(
        initial_profiles=[
            InstrumentProfile(
                profile_id="p2",
                name="Profile 2",
                sender_application=None,
                sender_facility=None,
                hl7_version="2.3.1",
                charset="UNICODE UTF-8",
                supported_message_types=("ORU",),
                outbound_transport="mllp",
                outbound_target=f"127.0.0.1:{port}",
                outbound_timeout_seconds=2.0,
            )
        ]
    )

    dispatcher = ProfileOutboxDispatcher(
        profile_repository=repository,
        default_timeout_seconds=5,
        charset="utf-8",
        max_ack_bytes=1024 * 1024,
    )

    payload = "MSH|^~\\&|Biotoo|HA-5000|LIS||20241125090000||ORU^R01|9999|P|2.3.1"
    dispatcher.dispatch(topic="lis.inbound.raw.p2", payload=payload)
    thread.join(timeout=2)

    assert payload in received_payloads
