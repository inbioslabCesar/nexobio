from abc import ABC, abstractmethod
from datetime import datetime

from app.domain.entities.outbox_audit_action import OutboxAuditAction
from app.domain.entities.outbox_event import OutboxEvent


class OutboxRepository(ABC):
    @abstractmethod
    def enqueue(self, event: OutboxEvent) -> OutboxEvent:
        raise NotImplementedError

    @abstractmethod
    def list_pending(self, limit: int, now: datetime) -> list[OutboxEvent]:
        raise NotImplementedError

    @abstractmethod
    def mark_sent(self, event_id: str, sent_at: datetime) -> None:
        raise NotImplementedError

    @abstractmethod
    def mark_retry(
        self,
        event_id: str,
        attempts: int,
        last_error: str,
        next_attempt_at: datetime,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    def mark_held(self, event_id: str, last_error: str, next_attempt_at: datetime) -> None:
        """Waiting for the destination to allow it. Does not spend retry attempts."""
        raise NotImplementedError

    @abstractmethod
    def mark_dead_letter(self, event_id: str, attempts: int, last_error: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def expedite_retries(self, now: datetime) -> None:
        """Makes every delivery waiting for a retry due now."""
        raise NotImplementedError

    @abstractmethod
    def find_statuses(self, event_ids: list[str]) -> dict[str, str]:
        raise NotImplementedError

    @abstractmethod
    def count_blocked(self) -> int:
        """Events that failed at least once and are still waiting to be delivered."""
        raise NotImplementedError

    @abstractmethod
    def count_pending(self, now: datetime) -> int:
        raise NotImplementedError

    @abstractmethod
    def count_dead_letter(self) -> int:
        raise NotImplementedError

    @abstractmethod
    def list_dead_letter(self, limit: int) -> list[OutboxEvent]:
        raise NotImplementedError

    @abstractmethod
    def requeue_dead_letter(self, event_id: str, now: datetime) -> bool:
        raise NotImplementedError

    @abstractmethod
    def get_dead_letter(self, event_id: str) -> OutboxEvent | None:
        raise NotImplementedError

    @abstractmethod
    def requeue_dead_letter_batch(
        self,
        profile_id: str | None,
        limit: int,
        now: datetime,
    ) -> int:
        raise NotImplementedError

    @abstractmethod
    def append_audit_action(self, action: OutboxAuditAction) -> None:
        raise NotImplementedError

    @abstractmethod
    def list_audit_actions(self, limit: int) -> list[OutboxAuditAction]:
        raise NotImplementedError
