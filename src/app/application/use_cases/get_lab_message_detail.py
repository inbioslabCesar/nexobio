from app.application.dto.lab_integration_dto import LabMessageDetailDTO
from app.domain.repositories.lab_message_repository import LabMessageRepository


class GetLabMessageDetailUseCase:
    def __init__(self, repository: LabMessageRepository) -> None:
        self._repository = repository

    def execute(self, record_id: str, payload_max_chars: int = 4000) -> LabMessageDetailDTO | None:
        clean_record_id = record_id.strip()
        if not clean_record_id:
            raise ValueError("record_id is required")

        clean_limit = max(1, min(payload_max_chars, 200_000))
        record = self._repository.get_by_id(clean_record_id)
        if record is None:
            return None

        payload = record.raw_payload
        preview = payload[:clean_limit]

        return LabMessageDetailDTO(
            record_id=record.record_id,
            profile_id=record.profile_id,
            source_peer=record.source_peer,
            control_id=record.control_id,
            message_type=record.message_type,
            trigger_event=record.trigger_event,
            received_at=record.received_at,
            payload_size=len(payload),
            payload_preview=preview,
            payload_truncated=len(payload) > clean_limit,
        )
