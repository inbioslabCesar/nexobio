from app.application.dto.lab_integration_dto import LabMessageDTO
from app.domain.entities.instrument_result import InstrumentResult, Observation
from app.domain.entities.lab_message_record import LabMessageRecord
from app.domain.repositories.instrument_profile_repository import InstrumentProfileRepository
from app.domain.repositories.lab_message_repository import LabMessageRepository
from app.domain.repositories.outbox_repository import OutboxRepository
from app.domain.services.hl7_parser import Hl7Parser
from app.domain.services.instrument_driver import InstrumentDriverRegistry
from app.domain.services.result_parsing import parse_result

_DELIVERY = {"sent": "sent", "dead_letter": "failed"}


def _is_abnormal(item: Observation) -> bool:
    return item.out_of_range is not None or any(flag != "N" for flag in item.flags)


class ListLabMessagesUseCase:
    def __init__(
        self,
        repository: LabMessageRepository,
        profile_repository: InstrumentProfileRepository,
        parser: Hl7Parser,
        drivers: InstrumentDriverRegistry,
        outbox_repository: OutboxRepository,
    ) -> None:
        self._repository = repository
        self._profile_repository = profile_repository
        self._parser = parser
        self._drivers = drivers
        self._outbox_repository = outbox_repository

    def execute(self, limit: int) -> list[LabMessageDTO]:
        clean_limit = 1 if limit <= 0 else min(limit, 500)
        records = self._repository.list_recent(clean_limit)
        statuses = self._outbox_repository.find_statuses([r.record_id for r in records])
        return [self._summarize(r, statuses.get(r.record_id)) for r in records]

    def _summarize(self, record: LabMessageRecord, status: str | None) -> LabMessageDTO:
        result: InstrumentResult | None = parse_result(
            record, self._parser, self._profile_repository, self._drivers
        )
        items = [o for o in result.observations if not o.is_image] if result else []
        return LabMessageDTO(
            record_id=record.record_id,
            profile_id=record.profile_id,
            source_peer=record.source_peer,
            control_id=record.control_id,
            message_type=record.message_type,
            trigger_event=record.trigger_event,
            received_at=record.received_at,
            kind=result.kind if result else "",
            sample_id=result.sample_id if result else "",
            results_count=len(items),
            abnormal_count=sum(_is_abnormal(o) for o in items),
            delivery="none" if status is None else _DELIVERY.get(status, "waiting"),
        )
