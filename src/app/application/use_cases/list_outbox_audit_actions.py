from app.application.dto.outbox_dto import OutboxAuditActionDTO
from app.domain.repositories.outbox_repository import OutboxRepository


class ListOutboxAuditActionsUseCase:
    def __init__(self, repository: OutboxRepository) -> None:
        self._repository = repository

    def execute(self, limit: int) -> list[OutboxAuditActionDTO]:
        clean_limit = 1 if limit <= 0 else min(limit, 500)
        actions = self._repository.list_audit_actions(clean_limit)
        return [
            OutboxAuditActionDTO(
                action_id=item.action_id,
                action=item.action,
                actor=item.actor,
                reason=item.reason,
                event_id=item.event_id,
                profile_id=item.profile_id,
                affected_count=item.affected_count,
                created_at=item.created_at,
            )
            for item in actions
        ]
