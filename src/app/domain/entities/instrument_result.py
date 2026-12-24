from dataclasses import dataclass
from typing import Literal

MessageKind = Literal["patient", "qc", "query"]


@dataclass(frozen=True, slots=True)
class Observation:
    code: str
    name: str
    value: str
    units: str
    reference_range: str
    flags: tuple[str, ...]
    out_of_range: Literal["high", "low"] | None
    status: str
    is_image: bool = False
    image: str = ""  # data URI, only for image observations


@dataclass(frozen=True, slots=True)
class InstrumentResult:
    """Analyzer-independent view of one message, whatever the brand or protocol."""

    kind: MessageKind
    sample_id: str
    service: str
    observed_at: str
    patient_id: str
    patient_name: str
    patient_birth_date: str
    patient_sex: str
    observations: tuple[Observation, ...]
