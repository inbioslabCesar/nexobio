from datetime import datetime
from typing import cast

from app.domain.entities.equipment import Equipment
from app.domain.repositories.equipment_repository import EquipmentRepository
from app.infrastructure.persistence.postgres import PostgresDatabase


class PostgresEquipmentRepository(EquipmentRepository):
    def __init__(self, db: PostgresDatabase) -> None:
        self._db = db

    def seen(self, equipment: Equipment) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO equipment (
                    equipment_id, profile_id, address, name, first_seen_at, last_seen_at
                ) VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (equipment_id) DO UPDATE SET last_seen_at = EXCLUDED.last_seen_at
                """,
                (
                    equipment.equipment_id,
                    equipment.profile_id,
                    equipment.address,
                    equipment.name,
                    equipment.first_seen_at,
                    equipment.last_seen_at,
                ),
            )

    def list_all(self) -> list[Equipment]:
        with self._db.connection() as conn:
            rows = conn.execute(
                """
                SELECT equipment_id, profile_id, address, name, first_seen_at, last_seen_at
                FROM equipment ORDER BY first_seen_at
                """
            ).fetchall()
        return [
            Equipment(
                equipment_id=cast(str, row[0]),
                profile_id=cast(str, row[1]),
                address=cast(str, row[2]),
                name=cast(str, row[3]),
                first_seen_at=cast(datetime, row[4]),
                last_seen_at=cast(datetime, row[5]),
            )
            for row in rows
        ]
