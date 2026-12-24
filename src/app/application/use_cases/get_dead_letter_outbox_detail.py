from app.application.dto.outbox_dto import DeadLetterOutboxDetailDTO
from app.domain.repositories.outbox_repository import OutboxRepository


class GetDeadLetterOutboxDetailUseCase:
    def __init__(self, repository: OutboxRepository) -> None:
        self._repository = repository

    def execute(self, event_id: str, payload_max_chars: int) -> DeadLetterOutboxDetailDTO | None:
        clean_event_id = event_id.strip()
        if not clean_event_id:
            raise ValueError("event_id cannot be empty")

        clean_payload_max_chars = 1 if payload_max_chars <= 0 else min(payload_max_chars, 10000)
        event = self._repository.get_dead_letter(clean_event_id)
        if event is None:
            return None

        payload_preview = event.payload[:clean_payload_max_chars]
        payload_size = len(event.payload)
        payload_truncated = payload_size > clean_payload_max_chars

        return DeadLetterOutboxDetailDTO(
            event_id=event.event_id,
            topic=event.topic,
            attempts=event.attempts,
            created_at=event.created_at,
            next_attempt_at=event.next_attempt_at,
            last_error=event.last_error,
            payload_size=payload_size,
            payload_preview=payload_preview,
            payload_truncated=payload_truncated,
        )
