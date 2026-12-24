from datetime import UTC, datetime

from app.application.use_cases.list_dead_letter_outbox import ListDeadLetterOutboxUseCase
from app.application.use_cases.requeue_dead_letter_outbox import RequeueDeadLetterOutboxUseCase
from app.domain.entities.outbox_event import OutboxEvent
from app.domain.services.clock import Clock
from app.infrastructure.repositories.in_memory_outbox_repository import InMemoryOutboxRepository
from app.infrastructure.services.uuid_generator import UuidGenerator


class FixedClock(Clock):
    def now(self) -> datetime:
        return datetime(2026, 1, 1, 12, 30, 0, tzinfo=UTC)


def _dead_letter_event(event_id: str = "dlq-1") -> OutboxEvent:
    now = datetime(2026, 1, 1, 12, 30, 0, tzinfo=UTC)
    return OutboxEvent(
        event_id=event_id,
        topic="lis.inbound.raw.default-oru",
        payload="MSH|^~\\&|X|Y",
        status="dead_letter",
        attempts=5,
        next_attempt_at=now,
        created_at=now,
        last_error="network down",
        sent_at=None,
    )


def test_list_dead_letter_outbox_returns_recent_items() -> None:
    repo = InMemoryOutboxRepository()
    repo.enqueue(_dead_letter_event("dlq-1"))
    repo.enqueue(_dead_letter_event("dlq-2"))

    use_case = ListDeadLetterOutboxUseCase(repository=repo)
    events = use_case.execute(limit=10)

    assert len(events) == 2
    assert events[0].status == "dead_letter"


def test_requeue_dead_letter_outbox_moves_event_to_pending() -> None:
    repo = InMemoryOutboxRepository()
    event = _dead_letter_event("dlq-1")
    repo.enqueue(event)

    use_case = RequeueDeadLetterOutboxUseCase(
        repository=repo,
        clock=FixedClock(),
        id_generator=UuidGenerator(),
    )
    requeued = use_case.execute(event_id="dlq-1", actor="ops.user", reason="manual retry")

    assert requeued is True
    assert repo.count_dead_letter() == 0
    assert repo.count_pending(now=FixedClock().now()) == 1
    assert len(repo.list_audit_actions(limit=10)) == 1

    pending = repo.list_pending(limit=10, now=FixedClock().now())
    assert len(pending) == 1
    assert pending[0].event_id == "dlq-1"
    assert pending[0].attempts == 0
