from dataclasses import replace
from datetime import datetime

from app.domain.entities.outbox_audit_action import OutboxAuditAction
from app.domain.entities.outbox_event import OutboxEvent
from app.domain.repositories.outbox_repository import OutboxRepository


class InMemoryOutboxRepository(OutboxRepository):
    def __init__(self) -> None:
        self._events: dict[str, OutboxEvent] = {}
        self._audit_actions: list[OutboxAuditAction] = []

    def enqueue(self, event: OutboxEvent) -> OutboxEvent:
        return self._events.setdefault(event.event_id, event)

    def list_pending(self, limit: int, now: datetime) -> list[OutboxEvent]:
        if limit <= 0:
            return []

        pending = [
            event
            for event in self._events.values()
            if event.status in {"pending", "retry", "held"} and event.next_attempt_at <= now
        ]
        # Never-tried results first, so a backlog does not delay the one just received.
        pending.sort(key=lambda event: (event.attempts, event.created_at))
        return pending[:limit]

    def mark_sent(self, event_id: str, sent_at: datetime) -> None:
        event = self._events.get(event_id)
        if event is None:
            return

        self._events[event_id] = replace(
            event,
            status="sent",
            sent_at=sent_at,
            last_error=None,
        )

    def mark_retry(
        self,
        event_id: str,
        attempts: int,
        last_error: str,
        next_attempt_at: datetime,
    ) -> None:
        event = self._events.get(event_id)
        if event is None:
            return

        self._events[event_id] = replace(
            event,
            status="retry",
            attempts=attempts,
            last_error=last_error,
            next_attempt_at=next_attempt_at,
        )

    def mark_held(self, event_id: str, last_error: str, next_attempt_at: datetime) -> None:
        event = self._events.get(event_id)
        if event is None:
            return

        self._events[event_id] = replace(
            event,
            status="held",
            last_error=last_error,
            next_attempt_at=next_attempt_at,
        )

    def mark_dead_letter(self, event_id: str, attempts: int, last_error: str) -> None:
        event = self._events.get(event_id)
        if event is None:
            return

        self._events[event_id] = replace(
            event,
            status="dead_letter",
            attempts=attempts,
            last_error=last_error,
        )

    def expedite_retries(self, now: datetime) -> None:
        for event_id, event in self._events.items():
            if event.status == "retry" and event.next_attempt_at > now:
                self._events[event_id] = replace(event, next_attempt_at=now)

    def find_statuses(self, event_ids: list[str]) -> dict[str, str]:
        return {i: self._events[i].status for i in event_ids if i in self._events}

    def count_blocked(self) -> int:
        return sum(event.status in {"retry", "held"} for event in self._events.values())

    def count_pending(self, now: datetime) -> int:
        return sum(
            1
            for event in self._events.values()
            if event.status in {"pending", "retry", "held"} and event.next_attempt_at <= now
        )

    def count_dead_letter(self) -> int:
        return sum(1 for event in self._events.values() if event.status == "dead_letter")

    def list_dead_letter(self, limit: int) -> list[OutboxEvent]:
        if limit <= 0:
            return []

        dead = [event for event in self._events.values() if event.status == "dead_letter"]
        dead.sort(key=lambda event: event.created_at, reverse=True)
        return dead[:limit]

    def requeue_dead_letter(self, event_id: str, now: datetime) -> bool:
        event = self._events.get(event_id)
        if event is None or event.status != "dead_letter":
            return False

        self._events[event_id] = replace(
            event,
            status="pending",
            attempts=0,
            next_attempt_at=now,
            last_error=None,
            sent_at=None,
        )
        return True

    def get_dead_letter(self, event_id: str) -> OutboxEvent | None:
        event = self._events.get(event_id)
        if event is None or event.status != "dead_letter":
            return None
        return event

    def requeue_dead_letter_batch(
        self,
        profile_id: str | None,
        limit: int,
        now: datetime,
    ) -> int:
        if limit <= 0:
            return 0

        expected_topic = f"lis.inbound.raw.{profile_id}" if profile_id else None
        candidates = [
            event
            for event in self._events.values()
            if event.status == "dead_letter"
            and (expected_topic is None or event.topic == expected_topic)
        ]
        candidates.sort(key=lambda event: event.created_at)

        requeued = 0
        for event in candidates[:limit]:
            self._events[event.event_id] = replace(
                event,
                status="pending",
                attempts=0,
                next_attempt_at=now,
                last_error=None,
                sent_at=None,
            )
            requeued += 1

        return requeued

    def append_audit_action(self, action: OutboxAuditAction) -> None:
        self._audit_actions.append(action)

    def list_audit_actions(self, limit: int) -> list[OutboxAuditAction]:
        if limit <= 0:
            return []

        return list(reversed(self._audit_actions[-limit:]))
