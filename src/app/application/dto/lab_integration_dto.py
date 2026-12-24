from dataclasses import dataclass
from datetime import datetime

from app.domain.entities.instrument_result import InstrumentResult


@dataclass(frozen=True, slots=True)
class LabMessageDTO:
    record_id: str
    profile_id: str
    source_peer: str
    control_id: str
    message_type: str
    trigger_event: str
    received_at: datetime


@dataclass(frozen=True, slots=True)
class ReceiveLabMessageResultDTO:
    message: LabMessageDTO
    ack_payload: str


@dataclass(frozen=True, slots=True)
class LabMessageDetailDTO:
    record_id: str
    profile_id: str
    source_peer: str
    control_id: str
    message_type: str
    trigger_event: str
    received_at: datetime
    payload_size: int
    payload_preview: str
    payload_truncated: bool
    result: InstrumentResult | None = None
