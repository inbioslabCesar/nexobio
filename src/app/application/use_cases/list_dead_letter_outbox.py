from app.domain.entities.outbox_event import OutboxEvent
from app.domain.repositories.outbox_repository import OutboxRepository


class ListDeadLetterOutboxUseCase:
    def __init__(self, repository: OutboxRepository) -> None:
        self._repository = repository

    def execute(self, limit: int) -> list[OutboxEvent]:
        clean_limit = 1 if limit <= 0 else min(limit, 500)
        return self._repository.list_dead_letter(clean_limit)
