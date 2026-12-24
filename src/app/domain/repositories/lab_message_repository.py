from abc import ABC, abstractmethod

from app.domain.entities.lab_message_record import LabMessageRecord


class LabMessageRepository(ABC):
    @abstractmethod
    def save(self, record: LabMessageRecord) -> LabMessageRecord:
        raise NotImplementedError

    @abstractmethod
    def list_recent(self, limit: int) -> list[LabMessageRecord]:
        raise NotImplementedError

    @abstractmethod
    def get_by_id(self, record_id: str) -> LabMessageRecord | None:
        raise NotImplementedError

    @abstractmethod
    def find_by_fingerprint(self, fingerprint: str) -> LabMessageRecord | None:
        raise NotImplementedError

    @abstractmethod
    def count(self) -> int:
        raise NotImplementedError
