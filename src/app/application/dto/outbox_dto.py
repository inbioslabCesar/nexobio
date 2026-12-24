from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class DispatchOutboxResultDTO:
    dispatched: int
    retried: int
    dead_lettered: int


@dataclass(frozen=True, slots=True)
class DeadLetterOutboxDetailDTO:
    event_id: str
    topic: str
    attempts: int
    created_at: datetime
    next_attempt_at: datetime
    last_error: str | None
    payload_size: int
    payload_preview: str
    payload_truncated: bool


@dataclass(frozen=True, slots=True)
class RequeueDeadLetterBatchResultDTO:
    profile_id: str | None
    limit: int
    requeued: int


@dataclass(frozen=True, slots=True)
class OutboxAuditActionDTO:
    action_id: str
    action: str
    actor: str
    reason: str | None
    event_id: str | None
    profile_id: str | None
    affected_count: int
    created_at: datetime
