from app.domain.entities.outbox_audit_action import OutboxAuditAction
from app.domain.repositories.outbox_repository import OutboxRepository
from app.domain.services.clock import Clock
from app.domain.services.id_generator import IdGenerator


class RequeueDeadLetterOutboxUseCase:
    def __init__(
        self,
        repository: OutboxRepository,
        clock: Clock,
        id_generator: IdGenerator,
    ) -> None:
        self._repository = repository
        self._clock = clock
        self._id_generator = id_generator

    def execute(self, event_id: str, actor: str, reason: str | None) -> bool:
        clean_event_id = event_id.strip()
        if not clean_event_id:
            raise ValueError("event_id cannot be empty")

        clean_actor = actor.strip()
        if not clean_actor:
            raise ValueError("actor cannot be empty")

        clean_reason = reason.strip() if reason else None
        now = self._clock.now()
        requeued = self._repository.requeue_dead_letter(event_id=clean_event_id, now=now)
        if requeued:
            self._repository.append_audit_action(
                OutboxAuditAction(
                    action_id=self._id_generator.new_id(),
                    action="requeue_single",
                    actor=clean_actor,
                    reason=clean_reason,
                    event_id=clean_event_id,
                    profile_id=None,
                    affected_count=1,
                    created_at=now,
                )
            )

        return requeued
