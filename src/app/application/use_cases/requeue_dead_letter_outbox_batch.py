from app.application.dto.outbox_dto import RequeueDeadLetterBatchResultDTO
from app.domain.entities.outbox_audit_action import OutboxAuditAction
from app.domain.repositories.outbox_repository import OutboxRepository
from app.domain.services.clock import Clock
from app.domain.services.id_generator import IdGenerator


class RequeueDeadLetterOutboxBatchUseCase:
    def __init__(
        self,
        repository: OutboxRepository,
        clock: Clock,
        id_generator: IdGenerator,
    ) -> None:
        self._repository = repository
        self._clock = clock
        self._id_generator = id_generator

    def execute(
        self,
        profile_id: str | None,
        limit: int,
        actor: str,
        reason: str | None,
    ) -> RequeueDeadLetterBatchResultDTO:
        clean_limit = 1 if limit <= 0 else min(limit, 500)
        clean_profile_id = profile_id.strip() if profile_id else None
        if clean_profile_id == "":
            clean_profile_id = None

        clean_actor = actor.strip()
        if not clean_actor:
            raise ValueError("actor cannot be empty")

        clean_reason = reason.strip() if reason else None
        now = self._clock.now()

        requeued = self._repository.requeue_dead_letter_batch(
            profile_id=clean_profile_id,
            limit=clean_limit,
            now=now,
        )

        self._repository.append_audit_action(
            OutboxAuditAction(
                action_id=self._id_generator.new_id(),
                action="requeue_batch",
                actor=clean_actor,
                reason=clean_reason,
                event_id=None,
                profile_id=clean_profile_id,
                affected_count=requeued,
                created_at=now,
            )
        )

        return RequeueDeadLetterBatchResultDTO(
            profile_id=clean_profile_id,
            limit=clean_limit,
            requeued=requeued,
        )
