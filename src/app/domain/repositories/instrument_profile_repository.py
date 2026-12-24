from abc import ABC, abstractmethod

from app.domain.entities.instrument_profile import InstrumentProfile


class InstrumentProfileRepository(ABC):
    @abstractmethod
    def add(self, profile: InstrumentProfile) -> None:
        raise NotImplementedError

    @abstractmethod
    def list_all(self) -> list[InstrumentProfile]:
        raise NotImplementedError

    @abstractmethod
    def find_by_id(self, profile_id: str) -> InstrumentProfile | None:
        raise NotImplementedError

    @abstractmethod
    def find_matching(
        self,
        sender_application: str,
        sender_facility: str,
        message_type: str,
    ) -> InstrumentProfile | None:
        raise NotImplementedError
