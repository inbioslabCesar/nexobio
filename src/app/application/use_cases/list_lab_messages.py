from dataclasses import dataclass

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
_CACHE_LIMIT = 2000


@dataclass(frozen=True, slots=True)
class _Summary:
    kind: str
    sample_id: str
    results_count: int
    abnormal_count: int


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
        # A stored message never changes, so its summary is read from the payload only once.
        self._summaries: dict[str, _Summary] = {}

    def execute(self, limit: int) -> list[LabMessageDTO]:
        clean_limit = 1 if limit <= 0 else min(limit, 500)
        records = self._repository.list_recent_headers(clean_limit)
        statuses = self._outbox_repository.find_statuses([r.record_id for r in records])
        return [self._to_dto(r, statuses.get(r.record_id)) for r in records]

    def _summary(self, record_id: str) -> _Summary:
        cached = self._summaries.get(record_id)
        if cached is not None:
            return cached

        record = self._repository.get_by_id(record_id)
        result: InstrumentResult | None = (
            parse_result(record, self._parser, self._profile_repository, self._drivers)
            if record
            else None
        )
        items = [o for o in result.observations if not o.is_image] if result else []
        summary = _Summary(
            kind=result.kind if result else "",
            sample_id=result.sample_id if result else "",
            results_count=len(items),
            abnormal_count=sum(_is_abnormal(o) for o in items),
        )
        if len(self._summaries) >= _CACHE_LIMIT:
            self._summaries.clear()
        self._summaries[record_id] = summary
        return summary

    def _to_dto(self, record: LabMessageRecord, status: str | None) -> LabMessageDTO:
        summary = self._summary(record.record_id)
        return LabMessageDTO(
            record_id=record.record_id,
            profile_id=record.profile_id,
            source_peer=record.source_peer,
            control_id=record.control_id,
            message_type=record.message_type,
            trigger_event=record.trigger_event,
            received_at=record.received_at,
            kind=summary.kind,
            sample_id=summary.sample_id,
            results_count=summary.results_count,
            abnormal_count=summary.abnormal_count,
            delivery="none" if status is None else _DELIVERY.get(status, "waiting"),
        )
