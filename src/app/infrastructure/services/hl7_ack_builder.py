from app.domain.entities.hl7_message import Hl7Message
from app.domain.services.ack_builder import AckBuilder
from app.domain.services.clock import Clock
from app.domain.services.id_generator import IdGenerator


class Hl7AckBuilder(AckBuilder):
    def __init__(self, id_generator: IdGenerator, clock: Clock) -> None:
        self._id_generator = id_generator
        self._clock = clock

    def build(self, message: Hl7Message, code: str, text_message: str = "") -> str:
        message_type = message.field("MSH", 9)
        type_parts = message_type.split("^") if message_type else []
        trigger_event = type_parts[1] if len(type_parts) > 1 else ""

        sending_application = message.field("MSH", 3)
        sending_facility = message.field("MSH", 4)
        receiving_application = message.field("MSH", 5)
        receiving_facility = message.field("MSH", 6)
        processing_id = message.field("MSH", 11) or "P"
        version_id = message.field("MSH", 12) or "2.3.1"
        control_id = message.field("MSH", 10)
        encoding_chars = message.field("MSH", 2) or "^~\\&"

        timestamp = self._clock.now().strftime("%Y%m%d%H%M%S")
        ack_control_id = self._id_generator.new_id()

        msh = (
            f"MSH|{encoding_chars}|{receiving_application}|{receiving_facility}|"
            f"{sending_application}|{sending_facility}|{timestamp}||"
            f"ACK^{trigger_event}|{ack_control_id}|{processing_id}|{version_id}"
        )

        if text_message:
            msa = f"MSA|{code}|{control_id}|{text_message}"
        else:
            msa = f"MSA|{code}|{control_id}"

        return "\r".join([msh, msa])
