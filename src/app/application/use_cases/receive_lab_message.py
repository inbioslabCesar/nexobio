import hashlib
import re
from collections.abc import Callable

from app.application.dto.lab_integration_dto import LabMessageDTO, ReceiveLabMessageResultDTO
from app.domain.entities.equipment import Equipment
from app.domain.entities.hl7_message import Hl7Message
from app.domain.entities.instrument_result import InstrumentResult
from app.domain.entities.lab_message_record import LabMessageRecord
from app.domain.entities.outbox_event import OutboxEvent
from app.domain.exceptions import UnsupportedMessageTypeError
from app.domain.repositories.equipment_repository import EquipmentRepository
from app.domain.repositories.instrument_profile_repository import InstrumentProfileRepository
from app.domain.repositories.lab_message_repository import LabMessageRepository
from app.domain.repositories.outbox_repository import OutboxRepository
from app.domain.services.ack_builder import AckBuilder
from app.domain.services.clock import Clock
from app.domain.services.hl7_parser import Hl7Parser
from app.domain.services.id_generator import IdGenerator
from app.domain.services.instrument_driver import InstrumentDriverRegistry
from app.domain.services.metrics_collector import MetricsCollector

PayloadBuilder = Callable[[LabMessageRecord, InstrumentResult, str, str], str]


def _address(source_peer: str) -> str:
    """Host part of the peer, which the server gives as "('192.168.50.2', 58812)"."""
    match = re.match(r"\('([^']+)'", source_peer)
    return match[1] if match else source_peer


def _fingerprint(message: Hl7Message, profile_id: str, address: str) -> str:
    # Of MSH only the type (MSH-9) and the patient/QC mark (MSH-11) count: its
    # timestamp and control ID may change when a run is sent again.
    body = [line for line in message.raw.split("\r") if not line.startswith("MSH")]
    parts = [profile_id, address, message.field("MSH", 9), message.field("MSH", 11), *body]
    return hashlib.sha256("\r".join(parts).encode("utf-8")).hexdigest()


class ReceiveLabMessageUseCase:
    def __init__(
        self,
        parser: Hl7Parser,
        ack_builder: AckBuilder,
        message_repository: LabMessageRepository,
        profile_repository: InstrumentProfileRepository,
        id_generator: IdGenerator,
        clock: Clock,
        outbox_repository: OutboxRepository | None = None,
        outbox_topic: str = "lis.inbound.raw",
        metrics_collector: MetricsCollector | None = None,
        drivers: InstrumentDriverRegistry | None = None,
        equipment_repository: EquipmentRepository | None = None,
        payload_builder: PayloadBuilder | None = None,
        on_queued: Callable[[], None] | None = None,
    ) -> None:
        self._on_queued = on_queued
        self._parser = parser
        self._ack_builder = ack_builder
        self._message_repository = message_repository
        self._profile_repository = profile_repository
        self._id_generator = id_generator
        self._clock = clock
        self._outbox_repository = outbox_repository
        self._outbox_topic = outbox_topic
        self._metrics_collector = metrics_collector
        self._drivers = drivers
        self._equipment_repository = equipment_repository
        self._payload_builder = payload_builder

    def execute(self, raw_payload: str, source_peer: str) -> ReceiveLabMessageResultDTO:
        message = self._parser.parse(raw_payload)

        sender_application = message.field("MSH", 3)
        sender_facility = message.field("MSH", 4)
        message_type = message.field("MSH", 9).split("^")[0] if message.field("MSH", 9) else ""

        profile = self._profile_repository.find_matching(
            sender_application=sender_application,
            sender_facility=sender_facility,
            message_type=message_type,
        )

        if profile is None:
            raise UnsupportedMessageTypeError("no matching instrument profile")

        if profile.supported_message_types and message_type not in profile.supported_message_types:
            raise UnsupportedMessageTypeError(f"message type '{message_type}' is not allowed")

        control_id = message.field("MSH", 10)
        trigger_event = ""
        msh9 = message.field("MSH", 9)
        if msh9:
            parts = msh9.split("^")
            trigger_event = parts[1] if len(parts) > 1 else ""

        address = _address(source_peer)
        fingerprint = _fingerprint(message, profile.profile_id, address)
        now = self._clock.now()
        equipment_id = f"{profile.profile_id}@{address}"
        if self._equipment_repository is not None:
            self._equipment_repository.seen(
                Equipment(
                    equipment_id=equipment_id,
                    profile_id=profile.profile_id,
                    address=address,
                    name=profile.name,
                    first_seen_at=now,
                    last_seen_at=now,
                )
            )

        kind = (
            self._drivers.get(profile.driver).message_kind(message)
            if self._drivers is not None
            else "patient"
        )

        # A repeated run is not stored again, but it still goes through the enqueue
        # below: the first attempt may have failed between saving and queueing.
        saved = (
            self._message_repository.find_by_fingerprint(fingerprint) if kind != "query" else None
        )
        if saved is None:
            saved = self._message_repository.save(
                LabMessageRecord(
                    record_id=self._id_generator.new_id(),
                    profile_id=profile.profile_id,
                    source_peer=source_peer,
                    control_id=control_id,
                    message_type=message_type,
                    trigger_event=trigger_event,
                    received_at=now,
                    raw_payload=raw_payload,
                    fingerprint=fingerprint,
                )
            )
            if self._metrics_collector is not None:
                self._metrics_collector.record_inbound_received(profile.profile_id)

        # Quality control and work-order queries must never be forwarded as patient results.
        if self._outbox_repository is not None and kind == "patient":
            payload = message.raw
            if self._payload_builder is not None and self._drivers is not None:
                result = self._drivers.get(profile.driver).extract(message)
                payload = self._payload_builder(saved, result, equipment_id, profile.driver)
            self._outbox_repository.enqueue(
                OutboxEvent(
                    event_id=saved.record_id,  # one delivery per stored run
                    topic=f"{self._outbox_topic}.{profile.profile_id}",
                    payload=payload,
                    status="pending",
                    attempts=0,
                    next_attempt_at=now,
                    created_at=now,
                    last_error=None,
                    sent_at=None,
                )
            )
            if self._on_queued is not None:
                self._on_queued()

        ack = self._ack_builder.build(message=message, code="AR" if kind == "query" else "AA")

        return ReceiveLabMessageResultDTO(
            message=LabMessageDTO(
                record_id=saved.record_id,
                profile_id=saved.profile_id,
                source_peer=saved.source_peer,
                control_id=saved.control_id,
                message_type=saved.message_type,
                trigger_event=saved.trigger_event,
                received_at=saved.received_at,
            ),
            ack_payload=ack,
        )
