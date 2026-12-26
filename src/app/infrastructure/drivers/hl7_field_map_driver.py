import base64
import binascii
import re
from dataclasses import dataclass
from typing import Literal

from app.domain.entities.hl7_message import Hl7Message, Hl7Segment
from app.domain.entities.instrument_result import InstrumentResult, MessageKind, Observation
from app.domain.services.instrument_driver import InstrumentDriver

_QC_SERVICE_CODES = {"00003", "00004", "00005", "00006", "00007", "00008"}
_FLAG_ALIASES = {"↑": ("H",), "↓": ("L",), "RH": ("R", "H"), "RL": ("R", "L")}
_RANGE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*-\s*(-?\d+(?:\.\d+)?)\s*$")

# The type is taken from the content: the Hemax 53 labels its BMP files as "png".
_IMAGE_SIGNATURES = {b"BM": "image/bmp", b"\x89PNG": "image/png", b"\xff\xd8\xff": "image/jpeg"}


@dataclass(frozen=True, slots=True)
class Hl7FieldMap:
    """HL7 field positions of one analyzer dialect. The defaults are standard HL7 2.3.1."""

    value: int = 5
    units: int = 6
    reference_range: int = 7
    flags: int = 8
    status: int = 11
    name: int | None = None  # None: the name is the second component of OBX-3
    sample_id: int = 3
    service: int = 4
    observed_at: int = 7
    patient_id: int = 3
    sample_id_segment: str = "OBR"
    # Upper case with "_" for "-", so the same test has one code across analyzers.
    normalize_codes: bool = False


class Hl7FieldMapDriver(InstrumentDriver):
    def __init__(self, driver_id: str, field_map: Hl7FieldMap) -> None:
        self.driver_id = driver_id
        self._map = field_map

    def message_kind(self, message: Hl7Message) -> MessageKind:
        if message.field("MSH", 9).split("^")[0] == "ORM":
            return "query"
        service_code = message.field("OBR", 4).split("^")[0]
        if message.field("MSH", 11) == "Q" or service_code in _QC_SERVICE_CODES:
            return "qc"
        return "patient"

    def extract(self, message: Hl7Message) -> InstrumentResult:
        fields = self._map
        return InstrumentResult(
            kind=self.message_kind(message),
            sample_id=self._text(message.field(fields.sample_id_segment, fields.sample_id)),
            service=self._text(message.field("OBR", fields.service)),
            observed_at=message.field("OBR", fields.observed_at),
            patient_id=self._text(message.field("PID", fields.patient_id)),
            patient_name=self._text(message.field("PID", 5)),
            patient_birth_date=message.field("PID", 7),
            patient_sex=message.field("PID", 8),
            observations=tuple(
                self._observation(segment) for segment in message.segments if segment.name == "OBX"
            ),
        )

    def _observation(self, segment: Hl7Segment) -> Observation:
        def at(position: int) -> str:
            return segment.fields[position - 1] if position <= len(segment.fields) else ""

        identifier = at(3).split("^")
        name = at(self._map.name) if self._map.name is not None else ""
        name = name or (identifier[1] if len(identifier) > 1 else "")
        is_image = at(2) == "ED"
        value = "" if is_image else self._text(at(self._map.value))
        reference_range = at(self._map.reference_range)

        code = identifier[0] or name
        if self._map.normalize_codes:
            code = code.upper().replace("-", "_")

        return Observation(
            code=code,
            name=name or identifier[0],
            value=value,
            units=at(self._map.units).replace("10*", "10^"),
            reference_range=reference_range,
            flags=tuple(
                expanded
                for flag in at(self._map.flags).split("~")
                if flag.strip()
                for expanded in _FLAG_ALIASES.get(flag.strip(), (flag.strip().upper(),))
            ),
            out_of_range=self._out_of_range(value, reference_range),
            status=at(self._map.status),
            is_image=is_image,
            image=self._image(at(5)) if is_image else "",
        )

    @staticmethod
    def _image(encapsulated: str) -> str:
        """Turn an ED value (source^type^subtype^encoding^data) into a data URI."""
        parts = encapsulated.split("^")
        if len(parts) < 5 or parts[3].lower() != "base64":
            return ""
        data = parts[4]
        mime_type = Hl7FieldMapDriver._image_type(data)
        if not mime_type:
            # Genrui sends the base64 text written again as hexadecimal.
            try:
                data = bytes.fromhex(data).decode("ascii")
            except ValueError:
                return ""
            mime_type = Hl7FieldMapDriver._image_type(data)
        return f"data:{mime_type};base64,{data}" if mime_type else ""

    @staticmethod
    def _image_type(data: str) -> str:
        try:
            content = base64.b64decode(data, validate=True)
        except (binascii.Error, ValueError):
            return ""
        for signature, mime_type in _IMAGE_SIGNATURES.items():
            if content.startswith(signature):
                return mime_type
        return ""

    @staticmethod
    def _out_of_range(value: str, reference_range: str) -> Literal["high", "low"] | None:
        limits = _RANGE.match(reference_range)
        if limits is None:
            return None
        try:
            number = float(value)
        except ValueError:
            return None
        if number < float(limits[1]):
            return "low"
        if number > float(limits[2]):
            return "high"
        return None

    @staticmethod
    def _text(raw: str) -> str:
        """Join components with spaces and resolve HL7 escape sequences."""
        text = " ".join(part for part in raw.split("^") if part)
        for sequence, char in (("F", "|"), ("S", "^"), ("T", "&"), ("R", "~"), ("E", "\\")):
            text = text.replace(f"\\{sequence}\\", char)
        return text
