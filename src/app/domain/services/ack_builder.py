from abc import ABC, abstractmethod

from app.domain.entities.hl7_message import Hl7Message


class AckBuilder(ABC):
    @abstractmethod
    def build(self, message: Hl7Message, code: str, text_message: str = "") -> str:
        raise NotImplementedError
