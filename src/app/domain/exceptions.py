class MalformedHl7MessageError(ValueError):
    """Raised when an incoming HL7 payload cannot be parsed safely."""


class UnsupportedMessageTypeError(ValueError):
    """Raised when a profile does not support the received HL7 message type."""
