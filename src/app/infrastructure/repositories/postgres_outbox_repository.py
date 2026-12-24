from datetime import datetime
from typing import cast

from app.domain.entities.outbox_audit_action import OutboxAuditAction
from app.domain.entities.outbox_event import OutboxEvent
from app.domain.repositories.outbox_repository import OutboxRepository
from app.infrastructure.persistence.postgres import PostgresDatabase


class PostgresOutboxRepository(OutboxRepository):
    def __init__(self, db: PostgresDatabase) -> None:
        self._db = db

    def enqueue(self, event: OutboxEvent) -> OutboxEvent:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO outbox_events (
                        event_id,
                        topic,
                        payload,
                        status,
                        attempts,
                        next_attempt_at,
                        created_at,
                        last_error,
                        sent_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (event_id) DO NOTHING
                    """,
                    (
                        event.event_id,
                        event.topic,
                        event.payload,
                        event.status,
                        event.attempts,
                        event.next_attempt_at,
                        event.created_at,
                        event.last_error,
                        event.sent_at,
                    ),
                )
        return event

    def list_pending(self, limit: int, now: datetime) -> list[OutboxEvent]:
        if limit <= 0:
            return []

        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        event_id,
                        topic,
                        payload,
                        status,
                        attempts,
                        next_attempt_at,
                        created_at,
                        last_error,
                        sent_at
                    FROM outbox_events
                    WHERE status IN ('pending', 'retry', 'held')
                      AND next_attempt_at <= %s
                    ORDER BY attempts ASC, created_at ASC
                    LIMIT %s
                    """,
                    (now, limit),
                )
                rows = cursor.fetchall()

        return [
            OutboxEvent(
                event_id=cast(str, row[0]),
                topic=cast(str, row[1]),
                payload=cast(str, row[2]),
                status=cast(str, row[3]),
                attempts=cast(int, row[4]),
                next_attempt_at=cast(datetime, row[5]),
                created_at=cast(datetime, row[6]),
                last_error=cast(str | None, row[7]),
                sent_at=cast(datetime | None, row[8]),
            )
            for row in rows
        ]

    def mark_sent(self, event_id: str, sent_at: datetime) -> None:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE outbox_events
                    SET status = 'sent',
                        sent_at = %s,
                        last_error = NULL
                    WHERE event_id = %s
                    """,
                    (sent_at, event_id),
                )

    def mark_retry(
        self,
        event_id: str,
        attempts: int,
        last_error: str,
        next_attempt_at: datetime,
    ) -> None:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE outbox_events
                    SET status = 'retry',
                        attempts = %s,
                        last_error = %s,
                        next_attempt_at = %s
                    WHERE event_id = %s
                    """,
                    (attempts, last_error, next_attempt_at, event_id),
                )

    def mark_held(self, event_id: str, last_error: str, next_attempt_at: datetime) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                UPDATE outbox_events
                SET status = 'held', last_error = %s, next_attempt_at = %s
                WHERE event_id = %s
                """,
                (last_error, next_attempt_at, event_id),
            )

    def mark_dead_letter(self, event_id: str, attempts: int, last_error: str) -> None:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE outbox_events
                    SET status = 'dead_letter',
                        attempts = %s,
                        last_error = %s
                    WHERE event_id = %s
                    """,
                    (attempts, last_error, event_id),
                )

    def expedite_retries(self, now: datetime) -> None:
        with self._db.connection() as conn:
            conn.execute(
                "UPDATE outbox_events SET next_attempt_at = %s "
                "WHERE status = 'retry' AND next_attempt_at > %s",
                (now, now),
            )

    def find_statuses(self, event_ids: list[str]) -> dict[str, str]:
        if not event_ids:
            return {}
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT event_id, status FROM outbox_events WHERE event_id = ANY(%s)",
                (event_ids,),
            ).fetchall()
        return {cast(str, row[0]): cast(str, row[1]) for row in rows}

    def count_blocked(self) -> int:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT count(*) FROM outbox_events WHERE status IN ('retry', 'held')"
            ).fetchone()
        return cast(int, row[0]) if row else 0

    def count_pending(self, now: datetime) -> int:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT COUNT(*)
                    FROM outbox_events
                    WHERE status IN ('pending', 'retry', 'held')
                      AND next_attempt_at <= %s
                    """,
                    (now,),
                )
                row = cursor.fetchone()

        return int(cast(int, row[0])) if row is not None else 0

    def count_dead_letter(self) -> int:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT COUNT(*)
                    FROM outbox_events
                    WHERE status = 'dead_letter'
                    """
                )
                row = cursor.fetchone()

        return int(cast(int, row[0])) if row is not None else 0

    def list_dead_letter(self, limit: int) -> list[OutboxEvent]:
        if limit <= 0:
            return []

        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        event_id,
                        topic,
                        payload,
                        status,
                        attempts,
                        next_attempt_at,
                        created_at,
                        last_error,
                        sent_at
                    FROM outbox_events
                    WHERE status = 'dead_letter'
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
                rows = cursor.fetchall()

        return [
            OutboxEvent(
                event_id=cast(str, row[0]),
                topic=cast(str, row[1]),
                payload=cast(str, row[2]),
                status=cast(str, row[3]),
                attempts=cast(int, row[4]),
                next_attempt_at=cast(datetime, row[5]),
                created_at=cast(datetime, row[6]),
                last_error=cast(str | None, row[7]),
                sent_at=cast(datetime | None, row[8]),
            )
            for row in rows
        ]

    def requeue_dead_letter(self, event_id: str, now: datetime) -> bool:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE outbox_events
                    SET status = 'pending',
                        attempts = 0,
                        next_attempt_at = %s,
                        last_error = NULL,
                        sent_at = NULL
                    WHERE event_id = %s
                      AND status = 'dead_letter'
                    """,
                    (now, event_id),
                )
                return cursor.rowcount > 0

    def get_dead_letter(self, event_id: str) -> OutboxEvent | None:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        event_id,
                        topic,
                        payload,
                        status,
                        attempts,
                        next_attempt_at,
                        created_at,
                        last_error,
                        sent_at
                    FROM outbox_events
                    WHERE status = 'dead_letter'
                      AND event_id = %s
                    """,
                    (event_id,),
                )
                row = cursor.fetchone()

        if row is None:
            return None

        return OutboxEvent(
            event_id=cast(str, row[0]),
            topic=cast(str, row[1]),
            payload=cast(str, row[2]),
            status=cast(str, row[3]),
            attempts=cast(int, row[4]),
            next_attempt_at=cast(datetime, row[5]),
            created_at=cast(datetime, row[6]),
            last_error=cast(str | None, row[7]),
            sent_at=cast(datetime | None, row[8]),
        )

    def requeue_dead_letter_batch(
        self,
        profile_id: str | None,
        limit: int,
        now: datetime,
    ) -> int:
        if limit <= 0:
            return 0

        topic_filter = f"lis.inbound.raw.{profile_id}" if profile_id else None

        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    WITH candidates AS (
                        SELECT event_id
                        FROM outbox_events
                        WHERE status = 'dead_letter'
                          AND (%s::text IS NULL OR topic = %s)
                        ORDER BY created_at ASC
                        LIMIT %s
                    )
                    UPDATE outbox_events AS target
                    SET status = 'pending',
                        attempts = 0,
                        next_attempt_at = %s,
                        last_error = NULL,
                        sent_at = NULL
                    FROM candidates
                    WHERE target.event_id = candidates.event_id
                    RETURNING target.event_id
                    """,
                    (topic_filter, topic_filter, limit, now),
                )
                rows = cursor.fetchall()

        return len(rows)

    def append_audit_action(self, action: OutboxAuditAction) -> None:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO outbox_audit_actions (
                        action_id,
                        action,
                        actor,
                        reason,
                        event_id,
                        profile_id,
                        affected_count,
                        created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        action.action_id,
                        action.action,
                        action.actor,
                        action.reason,
                        action.event_id,
                        action.profile_id,
                        action.affected_count,
                        action.created_at,
                    ),
                )

    def list_audit_actions(self, limit: int) -> list[OutboxAuditAction]:
        if limit <= 0:
            return []

        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        action_id,
                        action,
                        actor,
                        reason,
                        event_id,
                        profile_id,
                        affected_count,
                        created_at
                    FROM outbox_audit_actions
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
                rows = cursor.fetchall()

        return [
            OutboxAuditAction(
                action_id=cast(str, row[0]),
                action=cast(str, row[1]),
                actor=cast(str, row[2]),
                reason=cast(str | None, row[3]),
                event_id=cast(str | None, row[4]),
                profile_id=cast(str | None, row[5]),
                affected_count=cast(int, row[6]),
                created_at=cast(datetime, row[7]),
            )
            for row in rows
        ]
