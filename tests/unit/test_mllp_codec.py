from app.infrastructure.transport.mllp_codec import deframe_mllp, frame_hl7


def test_mllp_codec_roundtrip() -> None:
    payload = "MSH|^~\\&|Biotoo|HA-5000|LIS||20241125090000||ORU^R01|9999|P|2.3.1"

    framed = frame_hl7(payload)
    restored = deframe_mllp(framed)

    assert restored == payload
