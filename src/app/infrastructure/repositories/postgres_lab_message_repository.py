from datetime import datetime
from typing import cast

from app.domain.entities.lab_message_record import LabMessageRecord
from app.domain.repositories.lab_message_repository import LabMessageRepository
from app.infrastructure.persistence.postgres import PostgresDatabase


class PostgresLabMessageRepository(LabMessageRepository):
    def __init__(self, db: PostgresDatabase) -> None:
        self._db = db

    def save(self, record: LabMessageRecord) -> LabMessageRecord:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO lab_messages (
                        record_id,
                        profile_id,
                        source_peer,
                        control_id,
                        message_type,
                        trigger_event,
                        received_at,
                        raw_payload,
                        fingerprint
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        record.record_id,
                        record.profile_id,
                        record.source_peer,
                        record.control_id,
                        record.message_type,
                        record.trigger_event,
                        record.received_at,
                        record.raw_payload,
                        record.fingerprint or None,
                    ),
                )
        return record

    def list_recent(self, limit: int) -> list[LabMessageRecord]:
        if limit <= 0:
            return []

        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        record_id,
                        profile_id,
                        source_peer,
                        control_id,
                        message_type,
                        trigger_event,
                        received_at,
                        raw_payload
                    FROM lab_messages
                    ORDER BY received_at DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
                rows = cursor.fetchall()

        return [
            LabMessageRecord(
                record_id=cast(str, row[0]),
                profile_id=cast(str, row[1]),
                source_peer=cast(str, row[2]),
                control_id=cast(str, row[3]),
                message_type=cast(str, row[4]),
                trigger_event=cast(str, row[5]),
                received_at=cast(datetime, row[6]),
                raw_payload=cast(str, row[7]),
            )
            for row in rows
        ]

    def list_recent_headers(self, limit: int) -> list[LabMessageRecord]:
        if limit <= 0:
            return []

        with self._db.connection() as conn:
            rows = conn.execute(
                """
                SELECT record_id, profile_id, source_peer, control_id,
                       message_type, trigger_event, received_at
                FROM lab_messages
                ORDER BY received_at DESC
                LIMIT %s
                """,
                (limit,),
            ).fetchall()

        return [
            LabMessageRecord(
                record_id=cast(str, row[0]),
                profile_id=cast(str, row[1]),
                source_peer=cast(str, row[2]),
                control_id=cast(str, row[3]),
                message_type=cast(str, row[4]),
                trigger_event=cast(str, row[5]),
                received_at=cast(datetime, row[6]),
                raw_payload="",
            )
            for row in rows
        ]

    def get_by_id(self, record_id: str) -> LabMessageRecord | None:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        record_id,
                        profile_id,
                        source_peer,
                        control_id,
                        message_type,
                        trigger_event,
                        received_at,
                        raw_payload
                    FROM lab_messages
                    WHERE record_id = %s
                    LIMIT 1
                    """,
                    (record_id,),
                )
                row = cursor.fetchone()

        if row is None:
            return None

        return LabMessageRecord(
            record_id=cast(str, row[0]),
            profile_id=cast(str, row[1]),
            source_peer=cast(str, row[2]),
            control_id=cast(str, row[3]),
            message_type=cast(str, row[4]),
            trigger_event=cast(str, row[5]),
            received_at=cast(datetime, row[6]),
            raw_payload=cast(str, row[7]),
        )

    def find_by_fingerprint(self, fingerprint: str) -> LabMessageRecord | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT record_id FROM lab_messages WHERE fingerprint = %s LIMIT 1",
                (fingerprint,),
            ).fetchone()
        return self.get_by_id(cast(str, row[0])) if row is not None else None

    def count(self) -> int:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM lab_messages")
                row = cursor.fetchone()

        return int(cast(int, row[0])) if row is not None else 0
