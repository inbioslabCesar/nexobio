from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class OutboxAuditAction:
    action_id: str
    action: str
    actor: str
    reason: str | None
    event_id: str | None
    profile_id: str | None
    affected_count: int
    created_at: datetime