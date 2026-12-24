from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Equipment:
    """One physical analyzer, told apart by its model profile and network address."""

    equipment_id: str
    profile_id: str
    address: str
    name: str
    first_seen_at: datetime
    last_seen_at: datetime
