from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class LabMessageRecord:
    record_id: str
    profile_id: str
    source_peer: str
    control_id: str
    message_type: str
    trigger_event: str
    received_at: datetime
    raw_payload: str
    fingerprint: str = ""  # same run sent twice gives the same value
