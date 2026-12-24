from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class InstrumentProfile:
    profile_id: str
    name: str
    sender_application: str | None
    sender_facility: str | None
    hl7_version: str
    charset: str
    supported_message_types: tuple[str, ...]
    outbound_transport: str = "none"
    outbound_target: str | None = None
    outbound_timeout_seconds: float = 5.0
    driver: str = ""
