from datetime import UTC, datetime

from app.application.use_cases.receive_lab_message import ReceiveLabMessageUseCase
from app.domain.entities.instrument_profile import InstrumentProfile
from app.domain.services.clock import Clock
from app.infrastructure.repositories.in_memory_instrument_profile_repository import (
    InMemoryInstrumentProfileRepository,
)
from app.infrastructure.repositories.in_memory_lab_message_repository import (
    InMemoryLabMessageRepository,
)
from app.infrastructure.repositories.in_memory_outbox_repository import InMemoryOutboxRepository
from app.infrastructure.services.hl7_ack_builder import Hl7AckBuilder
from app.infrastructure.services.simple_hl7_parser import SimpleHl7Parser
from app.infrastructure.services.uuid_generator import UuidGenerator


class FixedClock(Clock):
    def now(self) -> datetime:
        return datetime(2026, 1, 1, 12, 30, 0, tzinfo=UTC)


def test_receive_lab_message_enqueues_outbox_event() -> None:
    profiles = InMemoryInstrumentProfileRepository(
        initial_profiles=[
            InstrumentProfile(
                profile_id="default-oru",
                name="Default ORU Receiver",
                sender_application=None,
                sender_facility=None,
                hl7_version="2.3.1",
                charset="UNICODE UTF-8",
                supported_message_types=("ORU",),
            )
        ]
    )
    messages = InMemoryLabMessageRepository()
    outbox = InMemoryOutboxRepository()
    id_generator = UuidGenerator()
    clock = FixedClock()

    use_case = ReceiveLabMessageUseCase(
        parser=SimpleHl7Parser(),
        ack_builder=Hl7AckBuilder(id_generator=id_generator, clock=clock),
        message_repository=messages,
        profile_repository=profiles,
        id_generator=id_generator,
        clock=clock,
        outbox_repository=outbox,
    )

    payload = (
        "MSH|^~\\&|Biotoo|HA-5000|LIS||20241125090000||ORU^R01|9999|P|2.3.1\r"
        "PID|3|0025|00000000|035|Li|^|M"
    )
    _ = use_case.execute(raw_payload=payload, source_peer="127.0.0.1:4000")

    assert outbox.count_pending(now=clock.now()) == 1
    pending = outbox.list_pending(limit=10, now=clock.now())
    assert pending[0].topic == "lis.inbound.raw.default-oru"
