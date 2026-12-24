class DispatchHeldError(Exception):
    """The destination will not take it yet (bad key, module or device inactive)."""


class DispatchUnavailableError(Exception):
    """Temporary failure: keep retrying, never discard."""


class DispatchRejectedError(Exception):
    """The destination refused the content: retrying would not help."""


class MalformedHl7MessageError(ValueError):
    """Raised when an incoming HL7 payload cannot be parsed safely."""


class UnsupportedMessageTypeError(ValueError):
    """Raised when a profile does not support the received HL7 message type."""
