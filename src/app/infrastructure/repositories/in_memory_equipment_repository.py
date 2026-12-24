from dataclasses import replace

from app.domain.entities.equipment import Equipment
from app.domain.repositories.equipment_repository import EquipmentRepository


class InMemoryEquipmentRepository(EquipmentRepository):
    def __init__(self) -> None:
        self._items: dict[str, Equipment] = {}

    def seen(self, equipment: Equipment) -> None:
        known = self._items.get(equipment.equipment_id)
        self._items[equipment.equipment_id] = (
            equipment if known is None else replace(known, last_seen_at=equipment.last_seen_at)
        )

    def list_all(self) -> list[Equipment]:
        return sorted(self._items.values(), key=lambda item: item.first_seen_at)
