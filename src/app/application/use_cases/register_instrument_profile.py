from app.domain.entities.instrument_profile import InstrumentProfile
from app.domain.repositories.instrument_profile_repository import InstrumentProfileRepository


class RegisterInstrumentProfileUseCase:
    def __init__(self, repository: InstrumentProfileRepository) -> None:
        self._repository = repository

    def execute(
        self,
        profile_id: str,
        name: str,
        sender_application: str | None,
        sender_facility: str | None,
        hl7_version: str,
        charset: str,
        supported_message_types: list[str],
        outbound_transport: str = "none",
        outbound_target: str | None = None,
        outbound_timeout_seconds: float = 5.0,
        driver: str = "",
    ) -> InstrumentProfile:
        clean_profile_id = profile_id.strip()
        clean_name = name.strip()
        if not clean_profile_id:
            raise ValueError("profile_id cannot be empty")
        if not clean_name:
            raise ValueError("name cannot be empty")

        clean_outbound_transport = (
            outbound_transport.strip().lower() if outbound_transport else "none"
        )
        if clean_outbound_transport not in {"none", "http", "mllp"}:
            raise ValueError("outbound_transport must be one of: none, http, mllp")

        clean_outbound_target = outbound_target.strip() if outbound_target else None
        if clean_outbound_transport != "none" and not clean_outbound_target:
            raise ValueError("outbound_target is required when outbound_transport is enabled")

        clean_outbound_timeout_seconds = float(outbound_timeout_seconds)
        if clean_outbound_timeout_seconds <= 0:
            raise ValueError("outbound_timeout_seconds must be greater than 0")

        profile = InstrumentProfile(
            profile_id=clean_profile_id,
            name=clean_name,
            sender_application=sender_application.strip() if sender_application else None,
            sender_facility=sender_facility.strip() if sender_facility else None,
            hl7_version=hl7_version.strip() or "2.3.1",
            charset=charset.strip() or "UNICODE UTF-8",
            supported_message_types=tuple(t.strip() for t in supported_message_types if t.strip()),
            outbound_transport=clean_outbound_transport,
            outbound_target=clean_outbound_target,
            outbound_timeout_seconds=clean_outbound_timeout_seconds,
            driver=driver.strip(),
        )
        self._repository.add(profile)
        return profile
