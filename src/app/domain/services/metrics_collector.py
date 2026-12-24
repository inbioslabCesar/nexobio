from abc import ABC, abstractmethod

from app.domain.entities.metrics_snapshot import MetricsSnapshot


class MetricsCollector(ABC):
    @abstractmethod
    def record_inbound_received(self, profile_id: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def record_inbound_rejected(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def record_dispatch(
        self,
        outcome: str,
        duration_ms: float,
        profile_id: str,
        transport: str,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    def snapshot(self) -> MetricsSnapshot:
        raise NotImplementedError
