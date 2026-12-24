from app.domain.entities.instrument_profile import InstrumentProfile
from app.domain.repositories.instrument_profile_repository import InstrumentProfileRepository
from app.domain.services.profile_matching import select_profile


class InMemoryInstrumentProfileRepository(InstrumentProfileRepository):
    def __init__(self, initial_profiles: list[InstrumentProfile] | None = None) -> None:
        self._profiles: list[InstrumentProfile] = list(initial_profiles or [])

    def add(self, profile: InstrumentProfile) -> None:
        self._profiles = [p for p in self._profiles if p.profile_id != profile.profile_id]
        self._profiles.append(profile)

    def list_all(self) -> list[InstrumentProfile]:
        return list(self._profiles)

    def find_by_id(self, profile_id: str) -> InstrumentProfile | None:
        for profile in self._profiles:
            if profile.profile_id == profile_id:
                return profile
        return None

    def find_matching(
        self,
        sender_application: str,
        sender_facility: str,
        message_type: str,
    ) -> InstrumentProfile | None:
        return select_profile(
            self._profiles, sender_application, sender_facility, message_type
        )
