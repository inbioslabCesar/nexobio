from abc import ABC, abstractmethod


class OutboxDispatcher(ABC):
    @abstractmethod
    def dispatch(self, topic: str, payload: str) -> None:
        raise NotImplementedError
