import json
import threading
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.application.use_cases.dispatch_outbox import DispatchOutboxUseCase
from app.application.use_cases.list_lab_messages import ListLabMessagesUseCase
from app.application.use_cases.receive_lab_message import ReceiveLabMessageUseCase
from app.domain.exceptions import (
    DispatchHeldError,
    DispatchRejectedError,
    DispatchUnavailableError,
)
from app.domain.services.sample_code import order_number
from app.infrastructure.drivers.registry import StaticDriverRegistry
from app.infrastructure.repositories.in_memory_equipment_repository import (
    InMemoryEquipmentRepository,
)
from app.infrastructure.repositories.in_memory_lab_message_repository import (
    InMemoryLabMessageRepository,
)
from app.infrastructure.repositories.in_memory_outbox_repository import InMemoryOutboxRepository
from app.infrastructure.services.api_outbox_dispatcher import ApiOutboxDispatcher
from app.infrastructure.services.result_payload import build_result_payload
from app.interfaces.http import api

RUN = "\r".join(
    [
        "MSH|^~\\&|Biotoo|HA-5000|LIS||{stamp}||ORU^R01|9999|P|2.3.1",
        "PID|1||||Name Not Sent",
        "OBR|1||9000001231||Biotoo^HA-5000||19700101000000|19700101000000|20261224002900",
        "OBX|1|NM||WBC||5.43|10^9/L|3.50-9.50||||F",
    ]
)


def _station() -> tuple[ReceiveLabMessageUseCase, dict]:
    api._seed_default_profiles()
    repositories = {
        "messages": InMemoryLabMessageRepository(),
        "outbox": InMemoryOutboxRepository(),
        "equipment": InMemoryEquipmentRepository(),
    }
    base = api.receive_lab_message_use_case
    use_case = ReceiveLabMessageUseCase(
        parser=base._parser,
        ack_builder=base._ack_builder,
        message_repository=repositories["messages"],
        profile_repository=base._profile_repository,
        id_generator=base._id_generator,
        clock=base._clock,
        outbox_repository=repositories["outbox"],
        drivers=StaticDriverRegistry(),
        equipment_repository=repositories["equipment"],
        payload_builder=build_result_payload,
    )
    return use_case, repositories


def test_sample_code_needs_prefix_length_and_check_digit() -> None:
    assert order_number("9000001231") == 123
    for other in ("000013", "9000001232", "8000001231", "900000123", "L000000123"):
        assert order_number(other) is None


def test_repeated_run_is_stored_and_queued_once() -> None:
    use_case, repositories = _station()

    first = use_case.execute(RUN.format(stamp="20261224020000"), "('192.168.50.2', 1)")
    again = use_case.execute(RUN.format(stamp="20261224020500"), "('192.168.50.2', 2)")
    other = use_case.execute(RUN.format(stamp="20261224020000"), "('192.168.50.3', 1)")

    assert "MSA|AA|9999" in again.ack_payload
    assert again.message.record_id == first.message.record_id != other.message.record_id
    assert repositories["messages"].count() == 2
    assert len(repositories["equipment"].list_all()) == 2
    events = repositories["outbox"].list_pending(10, use_case._clock.now())
    assert [e.event_id for e in events] == [first.message.record_id, other.message.record_id]
    payload = json.loads(events[0].payload)
    assert payload["muestra"] == "9000001231" and payload["muestra_valida"] is True
    assert payload["resultados"][0]["codigo"] == "WBC"
    assert "Name Not Sent" not in events[0].payload


class _Failing:
    def __init__(self, error: Exception) -> None:
        self.error = error

    def dispatch(self, topic: str, payload: str) -> None:
        raise self.error


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (DispatchHeldError("402"), "held"),
        (DispatchUnavailableError("down"), "retry"),
        (DispatchRejectedError("422"), "dead_letter"),
        (RuntimeError("other"), "dead_letter"),
    ],
)
def test_outbox_state_depends_on_the_failure(error: Exception, status: str) -> None:
    use_case, repositories = _station()
    use_case.execute(RUN.format(stamp="1"), "('192.168.50.2', 1)")
    dispatch = DispatchOutboxUseCase(
        repository=repositories["outbox"],
        dispatcher=_Failing(error),
        clock=use_case._clock,
        profile_repository=use_case._profile_repository,
        default_transport="api",
    )

    dispatch.execute(limit=10, max_attempts=1, retry_base_seconds=1)

    assert [e.status for e in repositories["outbox"]._events.values()] == [status]


def _answer(status: int, body: bytes) -> ApiOutboxDispatcher:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(status)
            self.send_header("Location", "/login")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.handle_request, daemon=True).start()
    return ApiOutboxDispatcher(f"http://127.0.0.1:{server.server_port}/r", "key", 3)


def test_api_accepts_only_an_explicit_confirmation() -> None:
    _answer(200, b'{"ok": true}').dispatch("t", "{}")

    for status, body, error in (
        (200, b"<html>login</html>", DispatchUnavailableError),
        (302, b"", DispatchUnavailableError),
        (500, b"", DispatchUnavailableError),
        (402, b"", DispatchHeldError),
        (422, b"", DispatchRejectedError),
    ):
        with pytest.raises(error):
            _answer(status, body).dispatch("t", "{}")


def test_api_requires_https_outside_this_computer() -> None:
    with pytest.raises(ValueError):
        ApiOutboxDispatcher("http://example.com/r", "key", 3)


def test_message_list_summarizes_the_result_and_its_delivery() -> None:
    use_case, repositories = _station()
    saved = use_case.execute(RUN.format(stamp="20261224020000"), "('192.168.50.2', 1)")
    listing = ListLabMessagesUseCase(
        repository=repositories["messages"],
        profile_repository=use_case._profile_repository,
        parser=use_case._parser,
        drivers=StaticDriverRegistry(),
        outbox_repository=repositories["outbox"],
    )

    (row,) = listing.execute(10)
    assert (row.kind, row.sample_id, row.results_count, row.abnormal_count) == (
        "patient",
        "9000001231",
        1,
        0,
    )
    assert row.delivery == "waiting"
    assert repositories["outbox"].count_blocked() == 0

    now = use_case._clock.now()
    repositories["outbox"].mark_held(saved.message.record_id, "402", now)
    assert repositories["outbox"].count_blocked() == 1
    repositories["outbox"].mark_sent(saved.message.record_id, now)
    assert listing.execute(10)[0].delivery == "sent"


class _Destination:
    def __init__(self) -> None:
        self.up = False
        self.calls: list[str] = []

    def dispatch(self, topic: str, payload: str) -> None:
        self.calls.append(json.loads(payload)["muestra"])
        if not self.up:
            raise DispatchUnavailableError("down")


def test_a_destination_that_is_down_does_not_delay_the_queue() -> None:
    use_case, repositories = _station()
    outbox = repositories["outbox"]
    destination = _Destination()
    dispatch = DispatchOutboxUseCase(
        repository=outbox,
        dispatcher=destination,
        clock=use_case._clock,
        profile_repository=use_case._profile_repository,
        default_transport="api",
    )

    def receive(sample: str) -> None:
        run = RUN.replace("9000001231", sample).format(stamp="20261224020000")
        use_case.execute(run, "('192.168.50.2', 1)")

    def cycle() -> None:
        dispatch.execute(limit=50, max_attempts=3, retry_base_seconds=600)

    receive("1")
    receive("2")
    cycle()
    assert destination.calls == ["1"]  # one attempt, not one timeout per queued result

    # The result never tried goes before the one already waiting for its retry.
    cycle()
    assert destination.calls == ["1", "2"]
    soon = use_case._clock.now() + timedelta(seconds=31)
    assert len(outbox.list_pending(10, soon)) == 2  # asked again within 30 s

    receive("3")
    destination.up = True
    cycle()
    cycle()
    assert destination.calls[2:] == ["3", "1", "2"]


def test_message_list_reads_each_payload_only_once() -> None:
    use_case, repositories = _station()
    use_case.execute(RUN.format(stamp="20261224020000"), "('192.168.50.2', 1)")
    messages = repositories["messages"]
    reads: list[str] = []
    original = messages.get_by_id

    def counting(record_id: str):
        reads.append(record_id)
        return original(record_id)

    messages.get_by_id = counting
    listing = ListLabMessagesUseCase(
        repository=messages,
        profile_repository=use_case._profile_repository,
        parser=use_case._parser,
        drivers=StaticDriverRegistry(),
        outbox_repository=repositories["outbox"],
    )

    assert listing.execute(10) == listing.execute(10)
    assert len(reads) == 1
