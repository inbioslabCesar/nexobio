from app.domain.exceptions import MalformedHl7MessageError

SB = b"\x0b"
EB = b"\x1c"
CR = b"\x0d"
TRAILER = EB + CR


def frame_hl7(payload: str, encoding: str = "utf-8") -> bytes:
    return SB + payload.encode(encoding) + TRAILER


def deframe_mllp(frame: bytes, encoding: str = "utf-8") -> str:
    if not frame.startswith(SB):
        raise MalformedHl7MessageError("MLLP frame has no start block")
    # Some analyzers (Hemax 53) close the block with EB only, without the final CR.
    if frame.endswith(TRAILER):
        body = frame[len(SB) : -len(TRAILER)]
    elif frame.endswith(EB):
        body = frame[len(SB) : -len(EB)]
    else:
        raise MalformedHl7MessageError("MLLP frame has invalid trailer")

    try:
        return body.decode(encoding)
    except UnicodeDecodeError as exc:
        raise MalformedHl7MessageError("payload encoding is invalid") from exc
