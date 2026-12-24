from abc import ABC, abstractmethod

from app.domain.entities.equipment import Equipment


class EquipmentRepository(ABC):
    @abstractmethod
    def seen(self, equipment: Equipment) -> None:
        """Register it, or only refresh last_seen_at if it is already known."""
        raise NotImplementedError

    @abstractmethod
    def list_all(self) -> list[Equipment]:
        raise NotImplementedError
