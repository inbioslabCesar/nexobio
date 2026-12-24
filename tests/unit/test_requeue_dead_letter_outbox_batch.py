from datetime import UTC, datetime

from app.application.use_cases.requeue_dead_letter_outbox_batch import (
    RequeueDeadLetterOutboxBatchUseCase,
)
from app.domain.entities.outbox_event import OutboxEvent
from app.domain.services.clock import Clock
from app.infrastructure.repositories.in_memory_outbox_repository import InMemoryOutboxRepository
from app.infrastructure.services.uuid_generator import UuidGenerator


class FixedClock(Clock):
    def now(self) -> datetime:
        return datetime(2026, 1, 1, 12, 30, 0, tzinfo=UTC)


def test_requeue_dead_letter_batch_filters_by_profile() -> None:
    repo = InMemoryOutboxRepository()
    now = datetime(2026, 1, 1, 12, 30, 0, tzinfo=UTC)

    repo.enqueue(
        OutboxEvent(
            event_id="e1",
            topic="lis.inbound.raw.default-oru",
            payload="MSH|^~\\&|X|Y",
            status="dead_letter",
            attempts=5,
            next_attempt_at=now,
            created_at=now,
            last_error="x",
            sent_at=None,
        )
    )
    repo.enqueue(
        OutboxEvent(
            event_id="e2",
            topic="lis.inbound.raw.hemax53",
            payload="MSH|^~\\&|X|Y",
            status="dead_letter",
            attempts=5,
            next_attempt_at=now,
            created_at=now,
            last_error="x",
            sent_at=None,
        )
    )

    use_case = RequeueDeadLetterOutboxBatchUseCase(
        repository=repo,
        clock=FixedClock(),
        id_generator=UuidGenerator(),
    )
    result = use_case.execute(
        profile_id="default-oru",
        limit=10,
        actor="ops.user",
        reason="batch recover",
    )

    assert result.requeued == 1
    assert repo.count_dead_letter() == 1
    assert repo.count_pending(now=FixedClock().now()) == 1
    assert len(repo.list_audit_actions(limit=10)) == 1

    pending = repo.list_pending(limit=10, now=FixedClock().now())
    assert len(pending) == 1
    assert pending[0].event_id == "e1"
    assert pending[0].attempts == 0
