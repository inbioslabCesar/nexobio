from typing import cast

from app.domain.entities.instrument_profile import InstrumentProfile
from app.domain.repositories.instrument_profile_repository import InstrumentProfileRepository
from app.infrastructure.persistence.postgres import PostgresDatabase


class PostgresInstrumentProfileRepository(InstrumentProfileRepository):
    def __init__(self, db: PostgresDatabase) -> None:
        self._db = db

    def add(self, profile: InstrumentProfile) -> None:
        supported_message_types = ",".join(profile.supported_message_types)
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO instrument_profiles (
                        profile_id,
                        name,
                        sender_application,
                        sender_facility,
                        hl7_version,
                        charset,
                        supported_message_types,
                        outbound_transport,
                        outbound_target,
                        outbound_timeout_seconds,
                        updated_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                    ON CONFLICT (profile_id) DO UPDATE SET
                        name = EXCLUDED.name,
                        sender_application = EXCLUDED.sender_application,
                        sender_facility = EXCLUDED.sender_facility,
                        hl7_version = EXCLUDED.hl7_version,
                        charset = EXCLUDED.charset,
                        supported_message_types = EXCLUDED.supported_message_types,
                        outbound_transport = EXCLUDED.outbound_transport,
                        outbound_target = EXCLUDED.outbound_target,
                        outbound_timeout_seconds = EXCLUDED.outbound_timeout_seconds,
                        updated_at = NOW()
                    """,
                    (
                        profile.profile_id,
                        profile.name,
                        profile.sender_application,
                        profile.sender_facility,
                        profile.hl7_version,
                        profile.charset,
                        supported_message_types,
                        profile.outbound_transport,
                        profile.outbound_target,
                        profile.outbound_timeout_seconds,
                    ),
                )

    def list_all(self) -> list[InstrumentProfile]:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        profile_id,
                        name,
                        sender_application,
                        sender_facility,
                        hl7_version,
                        charset,
                        supported_message_types,
                        outbound_transport,
                        outbound_target,
                        outbound_timeout_seconds
                    FROM instrument_profiles
                    ORDER BY profile_id
                    """
                )
                rows = cursor.fetchall()

        return [
            InstrumentProfile(
                profile_id=cast(str, row[0]),
                name=cast(str, row[1]),
                sender_application=cast(str | None, row[2]),
                sender_facility=cast(str | None, row[3]),
                hl7_version=cast(str, row[4]),
                charset=cast(str, row[5]),
                supported_message_types=tuple(
                    value for value in cast(str, row[6]).split(",") if value
                ),
                outbound_transport=cast(str, row[7]),
                outbound_target=cast(str | None, row[8]),
                outbound_timeout_seconds=cast(float, row[9]),
            )
            for row in rows
        ]

    def find_by_id(self, profile_id: str) -> InstrumentProfile | None:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        profile_id,
                        name,
                        sender_application,
                        sender_facility,
                        hl7_version,
                        charset,
                        supported_message_types,
                        outbound_transport,
                        outbound_target,
                        outbound_timeout_seconds
                    FROM instrument_profiles
                    WHERE profile_id = %s
                    """,
                    (profile_id,),
                )
                row = cursor.fetchone()

        if row is None:
            return None

        return InstrumentProfile(
            profile_id=cast(str, row[0]),
            name=cast(str, row[1]),
            sender_application=cast(str | None, row[2]),
            sender_facility=cast(str | None, row[3]),
            hl7_version=cast(str, row[4]),
            charset=cast(str, row[5]),
            supported_message_types=tuple(value for value in cast(str, row[6]).split(",") if value),
            outbound_transport=cast(str, row[7]),
            outbound_target=cast(str | None, row[8]),
            outbound_timeout_seconds=cast(float, row[9]),
        )

    def find_matching(
        self,
        sender_application: str,
        sender_facility: str,
        message_type: str,
    ) -> InstrumentProfile | None:
        with self._db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        profile_id,
                        name,
                        sender_application,
                        sender_facility,
                        hl7_version,
                        charset,
                        supported_message_types,
                        outbound_transport,
                        outbound_target,
                        outbound_timeout_seconds
                    FROM instrument_profiles
                    ORDER BY updated_at DESC
                    """
                )
                rows = cursor.fetchall()

        for row in rows:
            supported_types = tuple(value for value in cast(str, row[6]).split(",") if value)
            profile = InstrumentProfile(
                profile_id=cast(str, row[0]),
                name=cast(str, row[1]),
                sender_application=cast(str | None, row[2]),
                sender_facility=cast(str | None, row[3]),
                hl7_version=cast(str, row[4]),
                charset=cast(str, row[5]),
                supported_message_types=supported_types,
                outbound_transport=cast(str, row[7]),
                outbound_target=cast(str | None, row[8]),
                outbound_timeout_seconds=cast(float, row[9]),
            )
            app_ok = profile.sender_application in (None, "", sender_application)
            facility_ok = profile.sender_facility in (None, "", sender_facility)
            type_ok = not supported_types or message_type in supported_types
            if app_ok and facility_ok and type_ok:
                return profile

        return None
