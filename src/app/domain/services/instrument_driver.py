from abc import ABC, abstractmethod

from app.domain.entities.hl7_message import Hl7Message
from app.domain.entities.instrument_result import InstrumentResult, MessageKind


class InstrumentDriver(ABC):
    """Translates the dialect of one analyzer model into the common result model."""

    driver_id: str

    @abstractmethod
    def message_kind(self, message: Hl7Message) -> MessageKind:
        raise NotImplementedError

    @abstractmethod
    def extract(self, message: Hl7Message) -> InstrumentResult:
        raise NotImplementedError


class InstrumentDriverRegistry(ABC):
    @abstractmethod
    def get(self, driver_id: str) -> InstrumentDriver:
        """Return the driver, falling back to the generic one when unknown or empty."""
        raise NotImplementedError

    @abstractmethod
    def driver_ids(self) -> tuple[str, ...]:
        raise NotImplementedError
