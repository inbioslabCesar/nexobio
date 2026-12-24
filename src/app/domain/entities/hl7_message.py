from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Hl7Segment:
    name: str
    fields: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Hl7Message:
    raw: str
    field_separator: str
    encoding_characters: str
    segments: tuple[Hl7Segment, ...]

    def first(self, segment_name: str) -> Hl7Segment | None:
        for segment in self.segments:
            if segment.name == segment_name:
                return segment
        return None

    def field(self, segment_name: str, position: int) -> str:
        if position <= 0:
            return ""

        segment = self.first(segment_name)
        if segment is None:
            return ""

        if segment_name == "MSH":
            if position == 1:
                return self.field_separator
            index = position - 2
        else:
            index = position - 1

        if index < 0 or index >= len(segment.fields):
            return ""
        return segment.fields[index]
