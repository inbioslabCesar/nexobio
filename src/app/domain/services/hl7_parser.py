from abc import ABC, abstractmethod

from app.domain.entities.hl7_message import Hl7Message


class Hl7Parser(ABC):
    @abstractmethod
    def parse(self, payload: str) -> Hl7Message:
        raise NotImplementedError
