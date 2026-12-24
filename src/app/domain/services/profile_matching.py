from collections.abc import Iterable

from app.domain.entities.instrument_profile import InstrumentProfile


def select_profile(
    profiles: Iterable[InstrumentProfile],
    sender_application: str,
    sender_facility: str,
    message_type: str,
) -> InstrumentProfile | None:
    """Pick the most specific matching profile; a catch-all only wins when nothing else does."""
    candidates = [
        profile
        for profile in profiles
        if profile.sender_application in (None, "", sender_application)
        and profile.sender_facility in (None, "", sender_facility)
        and (
            not profile.supported_message_types or message_type in profile.supported_message_types
        )
    ]
    if not candidates:
        return None
    # max() keeps the first of equally specific profiles, so repository order breaks ties.
    return max(
        candidates,
        key=lambda profile: bool(profile.sender_application) + bool(profile.sender_facility),
    )
