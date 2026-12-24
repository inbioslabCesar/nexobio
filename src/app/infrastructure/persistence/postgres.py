from collections.abc import Iterator
from contextlib import contextmanager

from psycopg import Connection
from psycopg_pool import ConnectionPool


class PostgresDatabase:
    def __init__(self, dsn: str, pool_max_size: int) -> None:
        self._pool = ConnectionPool(
            conninfo=dsn,
            min_size=1,
            max_size=max(1, pool_max_size),
            kwargs={"autocommit": True},
            open=False,
        )

    def open(self) -> None:
        self._pool.open(wait=True)
        self.ensure_schema()

    def close(self) -> None:
        self._pool.close()

    @contextmanager
    def connection(self) -> Iterator[Connection[tuple[object, ...]]]:
        with self._pool.connection() as conn:
            yield conn

    def ensure_schema(self) -> None:
        with self.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS instrument_profiles (
                        profile_id TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        sender_application TEXT NULL,
                        sender_facility TEXT NULL,
                        hl7_version TEXT NOT NULL,
                        charset TEXT NOT NULL,
                        supported_message_types TEXT NOT NULL,
                        outbound_transport TEXT NOT NULL DEFAULT 'none',
                        outbound_target TEXT NULL,
                        outbound_timeout_seconds DOUBLE PRECISION NOT NULL DEFAULT 5,
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cursor.execute(
                    """
                    ALTER TABLE instrument_profiles
                    ADD COLUMN IF NOT EXISTS outbound_transport TEXT NOT NULL DEFAULT 'none'
                    """
                )
                cursor.execute(
                    """
                    ALTER TABLE instrument_profiles
                    ADD COLUMN IF NOT EXISTS outbound_target TEXT NULL
                    """
                )
                cursor.execute(
                    """
                    ALTER TABLE instrument_profiles
                    ADD COLUMN IF NOT EXISTS outbound_timeout_seconds DOUBLE PRECISION
                    NOT NULL DEFAULT 5
                    """
                )
                cursor.execute(
                    """
                    ALTER TABLE instrument_profiles
                    ADD COLUMN IF NOT EXISTS driver TEXT NOT NULL DEFAULT ''
                    """
                )
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS lab_messages (
                        record_id TEXT PRIMARY KEY,
                        profile_id TEXT NOT NULL,
                        source_peer TEXT NOT NULL,
                        control_id TEXT NOT NULL,
                        message_type TEXT NOT NULL,
                        trigger_event TEXT NOT NULL,
                        received_at TIMESTAMPTZ NOT NULL,
                        raw_payload TEXT NOT NULL
                    )
                    """
                )
                cursor.execute(
                    """
                    ALTER TABLE lab_messages ADD COLUMN IF NOT EXISTS fingerprint TEXT NULL
                    """
                )
                cursor.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_lab_messages_fingerprint
                        ON lab_messages (fingerprint)
                    """
                )
                cursor.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_lab_messages_received
                        ON lab_messages (received_at DESC)
                    """
                )
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS equipment (
                        equipment_id TEXT PRIMARY KEY,
                        profile_id TEXT NOT NULL,
                        address TEXT NOT NULL,
                        name TEXT NOT NULL,
                        first_seen_at TIMESTAMPTZ NOT NULL,
                        last_seen_at TIMESTAMPTZ NOT NULL
                    )
                    """
                )
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS outbox_events (
                        event_id TEXT PRIMARY KEY,
                        topic TEXT NOT NULL,
                        payload TEXT NOT NULL,
                        status TEXT NOT NULL,
                        attempts INTEGER NOT NULL,
                        next_attempt_at TIMESTAMPTZ NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL,
                        last_error TEXT NULL,
                        sent_at TIMESTAMPTZ NULL
                    )
                    """
                )
                cursor.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_outbox_events_pending
                        ON outbox_events (status, next_attempt_at, created_at)
                    """
                )
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS outbox_audit_actions (
                        action_id TEXT PRIMARY KEY,
                        action TEXT NOT NULL,
                        actor TEXT NOT NULL,
                        reason TEXT NULL,
                        event_id TEXT NULL,
                        profile_id TEXT NULL,
                        affected_count INTEGER NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL
                    )
                    """
                )
                cursor.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_outbox_audit_actions_created_at
                        ON outbox_audit_actions (created_at DESC)
                    """
                )
