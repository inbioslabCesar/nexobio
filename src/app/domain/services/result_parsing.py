from app.domain.entities.instrument_result import InstrumentResult
from app.domain.entities.lab_message_record import LabMessageRecord
from app.domain.exceptions import MalformedHl7MessageError
from app.domain.repositories.instrument_profile_repository import InstrumentProfileRepository
from app.domain.services.hl7_parser import Hl7Parser
from app.domain.services.instrument_driver import InstrumentDriverRegistry


def parse_result(
    record: LabMessageRecord,
    parser: Hl7Parser,
    profiles: InstrumentProfileRepository,
    drivers: InstrumentDriverRegistry,
) -> InstrumentResult | None:
    """Reads a stored message with the driver of its profile."""
    try:
        message = parser.parse(record.raw_payload)
    except MalformedHl7MessageError:
        return None
    profile = profiles.find_by_id(record.profile_id)
    return drivers.get(profile.driver if profile else "").extract(message)
