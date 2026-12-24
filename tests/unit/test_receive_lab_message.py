from datetime import UTC, datetime

import pytest

from app.application.use_cases.receive_lab_message import ReceiveLabMessageUseCase
from app.domain.entities.instrument_profile import InstrumentProfile
from app.domain.exceptions import UnsupportedMessageTypeError
from app.domain.services.clock import Clock
from app.infrastructure.repositories.in_memory_instrument_profile_repository import (
    InMemoryInstrumentProfileRepository,
)
from app.infrastructure.repositories.in_memory_lab_message_repository import (
    InMemoryLabMessageRepository,
)
from app.infrastructure.services.hl7_ack_builder import Hl7AckBuilder
from app.infrastructure.services.simple_hl7_parser import SimpleHl7Parser
from app.infrastructure.services.uuid_generator import UuidGenerator


class FixedClock(Clock):
    def now(self) -> datetime:
        return datetime(2026, 1, 1, 12, 30, 0, tzinfo=UTC)


def _build_use_case() -> ReceiveLabMessageUseCase:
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

    parser = SimpleHl7Parser()
    messages = InMemoryLabMessageRepository()
    id_generator = UuidGenerator()
    clock = FixedClock()

    return ReceiveLabMessageUseCase(
        parser=parser,
        ack_builder=Hl7AckBuilder(id_generator=id_generator, clock=clock),
        message_repository=messages,
        profile_repository=profiles,
        id_generator=id_generator,
        clock=clock,
    )


def test_receive_lab_message_success() -> None:
    use_case = _build_use_case()
    payload = (
        "MSH|^~\\&|Biotoo|HA-5000|LIS||20241125090000||ORU^R01|9999|P|2.3.1\r"
        "PID|3|0025|00000000|035|Li|^|M"
    )

    result = use_case.execute(raw_payload=payload, source_peer="127.0.0.1:4000")

    assert result.message.control_id == "9999"
    assert result.message.message_type == "ORU"
    assert result.message.trigger_event == "R01"
    assert "MSA|AA|9999" in result.ack_payload


def test_receive_lab_message_without_matching_profile_raises() -> None:
    use_case = _build_use_case()
    payload = "MSH|^~\\&|Biotoo|HA-5000|LIS||20241125090000||ORM^O01|1|P|2.3.1"

    with pytest.raises(UnsupportedMessageTypeError):
        use_case.execute(raw_payload=payload, source_peer="127.0.0.1:4000")
