from datetime import UTC, datetime

from app.application.use_cases.dispatch_outbox import DispatchOutboxUseCase
from app.domain.entities.outbox_event import OutboxEvent
from app.domain.services.clock import Clock
from app.domain.services.outbox_dispatcher import OutboxDispatcher
from app.infrastructure.repositories.in_memory_instrument_profile_repository import (
    InMemoryInstrumentProfileRepository,
)
from app.infrastructure.repositories.in_memory_outbox_repository import InMemoryOutboxRepository


class FixedClock(Clock):
    def now(self) -> datetime:
        return datetime(2026, 1, 1, 12, 30, 0, tzinfo=UTC)


class OkDispatcher(OutboxDispatcher):
    def dispatch(self, topic: str, payload: str) -> None:
        _ = (topic, payload)


class FailDispatcher(OutboxDispatcher):
    def dispatch(self, topic: str, payload: str) -> None:
        _ = (topic, payload)
        raise RuntimeError("network down")


def _event(event_id: str = "event-1") -> OutboxEvent:
    now = datetime(2026, 1, 1, 12, 30, 0, tzinfo=UTC)
    return OutboxEvent(
        event_id=event_id,
        topic="lis.inbound.raw",
        payload="MSH|^~\\&|X|Y",
        status="pending",
        attempts=0,
        next_attempt_at=now,
        created_at=now,
        last_error=None,
        sent_at=None,
    )


def test_dispatch_outbox_marks_sent() -> None:
    repo = InMemoryOutboxRepository()
    repo.enqueue(_event())

    use_case = DispatchOutboxUseCase(
        repository=repo,
        dispatcher=OkDispatcher(),
        clock=FixedClock(),
        profile_repository=InMemoryInstrumentProfileRepository(),
        default_transport="http",
    )
    result = use_case.execute(limit=10, max_attempts=3, retry_base_seconds=2)

    assert result.dispatched == 1
    assert result.retried == 0
    assert result.dead_lettered == 0
    assert repo.count_pending(now=FixedClock().now()) == 0


def test_dispatch_outbox_retries_when_dispatch_fails() -> None:
    repo = InMemoryOutboxRepository()
    repo.enqueue(_event())

    use_case = DispatchOutboxUseCase(
        repository=repo,
        dispatcher=FailDispatcher(),
        clock=FixedClock(),
        profile_repository=InMemoryInstrumentProfileRepository(),
        default_transport="http",
    )
    result = use_case.execute(limit=10, max_attempts=3, retry_base_seconds=2)

    assert result.dispatched == 0
    assert result.retried == 1
    assert result.dead_lettered == 0
    assert repo.count_pending(now=FixedClock().now()) == 0


def test_dispatch_outbox_moves_to_dead_letter() -> None:
    repo = InMemoryOutboxRepository()
    event = _event()
    repo.enqueue(event)
    repo.mark_retry(
        event_id=event.event_id,
        attempts=2,
        last_error="older error",
        next_attempt_at=FixedClock().now(),
    )

    use_case = DispatchOutboxUseCase(
        repository=repo,
        dispatcher=FailDispatcher(),
        clock=FixedClock(),
        profile_repository=InMemoryInstrumentProfileRepository(),
        default_transport="http",
    )
    result = use_case.execute(limit=10, max_attempts=3, retry_base_seconds=2)

    assert result.dispatched == 0
    assert result.retried == 0
    assert result.dead_lettered == 1
    assert repo.count_dead_letter() == 1
