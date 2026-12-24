import re

from app.domain.entities.hl7_message import Hl7Message, Hl7Segment
from app.domain.exceptions import MalformedHl7MessageError
from app.domain.services.hl7_parser import Hl7Parser


class SimpleHl7Parser(Hl7Parser):
    def parse(self, payload: str) -> Hl7Message:
        clean = payload.strip("\r\n")
        if not clean:
            raise MalformedHl7MessageError("payload is empty")

        # HL7 separates segments with CR; some analyzers send CR+LF.
        raw_segments = [seg for seg in re.split(r"[\r\n]+", clean) if seg]
        if not raw_segments:
            raise MalformedHl7MessageError("payload has no segments")

        msh = raw_segments[0]
        if not msh.startswith("MSH") or len(msh) < 4:
            raise MalformedHl7MessageError("payload must start with MSH")

        field_separator = msh[3]
        parts = msh.split(field_separator)
        if len(parts) < 2:
            raise MalformedHl7MessageError("MSH has no encoding characters")

        encoding_characters = parts[1]
        if len(encoding_characters) < 4:
            raise MalformedHl7MessageError("invalid MSH-2 encoding characters")

        segments: list[Hl7Segment] = []
        for raw_segment in raw_segments:
            chunks = raw_segment.split(field_separator)
            name = chunks[0].strip()
            if len(name) != 3:
                raise MalformedHl7MessageError(f"invalid segment name '{name}'")
            segments.append(Hl7Segment(name=name, fields=tuple(chunks[1:])))

        return Hl7Message(
            raw="\r".join(raw_segments),
            field_separator=field_separator,
            encoding_characters=encoding_characters,
            segments=tuple(segments),
        )
