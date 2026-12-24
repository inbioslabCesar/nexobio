"""Messages taken from the manufacturer manuals."""

import base64
from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.drivers.hl7_field_map_driver import Hl7FieldMap, Hl7FieldMapDriver
from app.infrastructure.services.simple_hl7_parser import SimpleHl7Parser
from app.interfaces.http import api
from app.interfaces.http.api import app

HEMAX5 = "\r".join(
    [
        r"MSH|^~\&|B&E|HEMAX5|||20080508145844||ORU^R01|3|P|2.3.1||||0||ASCII|||",
        "PID|1||||DOE^JANE|||F",
        "OBR|1|000000|1|B&E^HEMAX5||20080508104349|20200508104349",
        "OBX|3|NM|704|BasCount|0.11|10^9/L|0.00-0.10|H|||F||0.11|||||",
        "OBX|32|NM|6690|WBC|17.33|10*9/L|5.10-15.20|H|||F||17.33|||||",
        "OBX|33|ED|12003|WBC Histogram.BMP|BMP^QUJD|||N|||F||0|||||",
    ]
)

HA5000 = "\r".join(
    [
        r"MSH|^~\&|Biotoo|HA-5000|LIS||20180904194500||ORU^R01|9999|P|2.3.1||||||UNICODE",
        "PID|3|0025|00000000|035|Li|^||M",
        "OBR|1||000009||Biotoo^HA-5000||20241125090000|20241125100000|20241125105100|",
        "OBX|1|NM||WBC||9.86|10^9/L|6.00-17.00||||F|||||IOUT|administrator|",
        "OBX|23|NM||PCT||0.60|%|0.09-0.58|↑|||F|||||OUT|administrator|",
    ]
)


def _receive(payload: str) -> tuple[str, str]:
    api._seed_default_profiles()
    received = api.receive_lab_message_use_case.execute(raw_payload=payload, source_peer="test")
    return received.message.record_id, received.ack_payload


def _detail(record_id: str) -> dict[str, Any]:
    response = TestClient(app).get(f"/integrations/lis/messages/{record_id}")
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def _pending() -> int:
    return api.outbox_repository.count_pending(now=api.clock.now())


def test_hemax5_dialect_is_routed_and_parsed() -> None:
    detail = _detail(_receive(HEMAX5)[0])

    assert detail["profile_id"] == "hemax53"
    assert detail["result"]["sample_id"] == "1"
    assert detail["result"]["patient_name"] == "DOE JANE"
    basophils, wbc, histogram = detail["result"]["observations"]
    assert (basophils["name"], basophils["value"]) == ("BasCount", "0.11")
    assert (wbc["code"], wbc["value"], wbc["units"]) == ("6690", "17.33", "10^9/L")
    assert wbc["flags"] == ["H"]
    assert wbc["out_of_range"] == "high"
    assert histogram["is_image"] is True
    assert histogram["value"] == ""


def test_ha5000_dialect_uses_its_own_field_positions() -> None:
    detail = _detail(_receive(HA5000)[0])

    assert detail["profile_id"] == "hemax53-ha5000"
    assert detail["result"]["sample_id"] == "000009"
    assert detail["result"]["patient_id"] == "0025"
    wbc, pct = detail["result"]["observations"]
    assert (wbc["name"], wbc["value"], wbc["units"]) == ("WBC", "9.86", "10^9/L")
    assert (wbc["reference_range"], wbc["status"]) == ("6.00-17.00", "F")
    assert pct["flags"] == ["H"]


@pytest.mark.parametrize(
    "payload",
    [
        HEMAX5.replace("|3|P|2.3.1", "|5|Q|2.3.1"),
        HEMAX5.replace("B&E^HEMAX5||", "00003^LJ QCR^99MRC||"),
    ],
)
def test_quality_control_is_stored_but_not_forwarded(payload: str) -> None:
    before = _pending()

    record_id, ack = _receive(payload)

    assert "MSA|AA|" in ack
    assert _pending() == before
    assert _detail(record_id)["result"]["kind"] == "qc"


def test_work_order_query_is_rejected_with_orr_and_not_forwarded() -> None:
    before = _pending()

    _, ack = _receive(
        "MSH|^~\\&|B&E|HEMAX5|||20081120174836||ORM^O01|4|P|2.3.1\rORC|RF||SampleID1||IP"
    )

    assert "||ORR^O02|" in ack
    assert "MSA|AR|4" in ack
    assert _pending() == before


def test_seeding_keeps_operator_configuration() -> None:
    api._seed_default_profiles()
    original = api.profile_repository.find_by_id("hemax53")
    assert original is not None
    api.profile_repository.add(replace(original, outbound_target="10.0.0.5:6000"))
    try:
        api._seed_default_profiles()
        current = api.profile_repository.find_by_id("hemax53")
        assert current is not None
        assert current.outbound_target == "10.0.0.5:6000"
    finally:
        api.profile_repository.add(original)


def test_ack_control_id_fits_the_twenty_character_limit() -> None:
    ack = _receive(HEMAX5)[1]

    assert 0 < len(ack.split("\r")[0].split("|")[9]) <= 20


def test_extracts_embedded_images_by_their_real_type() -> None:
    bitmap = base64.b64encode(b"BM" + bytes(20)).decode()
    message = SimpleHl7Parser().parse(
        "MSH|^~\\&|Biotoo|HA-5000|LIS||2026||ORU^R01|1|P|2.3.1\r"
        f"OBX|30|ED|RBCHistogram||HA-5000^Image^png^Base64^{bitmap}||||||F\r"
        "OBX|31|ED|Broken||HA-5000^Image^png^Base64^not base64!||||||F"
    )

    images = Hl7FieldMapDriver("test", Hl7FieldMap()).extract(message).observations

    assert images[0].image == f"data:image/bmp;base64,{bitmap}"
    assert images[0].value == ""
    assert images[1].image == ""
