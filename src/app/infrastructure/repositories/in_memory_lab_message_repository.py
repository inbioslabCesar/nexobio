from dataclasses import replace

from app.domain.entities.lab_message_record import LabMessageRecord
from app.domain.repositories.lab_message_repository import LabMessageRepository


class InMemoryLabMessageRepository(LabMessageRepository):
    def __init__(self) -> None:
        self._records: list[LabMessageRecord] = []

    def save(self, record: LabMessageRecord) -> LabMessageRecord:
        self._records.append(record)
        return record

    def list_recent(self, limit: int) -> list[LabMessageRecord]:
        if limit <= 0:
            return []
        return list(reversed(self._records[-limit:]))

    def list_recent_headers(self, limit: int) -> list[LabMessageRecord]:
        return [replace(record, raw_payload="") for record in self.list_recent(limit)]

    def get_by_id(self, record_id: str) -> LabMessageRecord | None:
        for record in reversed(self._records):
            if record.record_id == record_id:
                return record
        return None

    def find_by_fingerprint(self, fingerprint: str) -> LabMessageRecord | None:
        return next((r for r in self._records if r.fingerprint == fingerprint), None)

    def count(self) -> int:
        return len(self._records)
