from app.application.dto.lab_integration_dto import LabMessageDTO
from app.domain.repositories.lab_message_repository import LabMessageRepository


class ListLabMessagesUseCase:
    def __init__(self, repository: LabMessageRepository) -> None:
        self._repository = repository

    def execute(self, limit: int) -> list[LabMessageDTO]:
        clean_limit = 1 if limit <= 0 else min(limit, 500)
        records = self._repository.list_recent(clean_limit)
        return [
            LabMessageDTO(
                record_id=r.record_id,
                profile_id=r.profile_id,
                source_peer=r.source_peer,
                control_id=r.control_id,
                message_type=r.message_type,
                trigger_event=r.trigger_event,
                received_at=r.received_at,
            )
            for r in records
        ]
