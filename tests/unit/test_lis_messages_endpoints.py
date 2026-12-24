from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.domain.entities.lab_message_record import LabMessageRecord
from app.interfaces.http.api import app, lab_message_repository


def _message_record(
    record_id: str = "msg-api-1",
    payload: str = "MSH|^~\\&|LAB|HOSP",
) -> LabMessageRecord:
    return LabMessageRecord(
        record_id=record_id,
        profile_id="default-oru",
        source_peer="127.0.0.1:9000",
        control_id=f"ctrl-{record_id}",
        message_type="ORU",
        trigger_event="R01",
        received_at=datetime(2026, 1, 1, 12, 30, 0, tzinfo=UTC),
        raw_payload=payload,
    )


def test_list_lis_messages_endpoint_returns_saved_items() -> None:
    lab_message_repository.save(_message_record(record_id="msg-api-list"))
    client = TestClient(app)

    response = client.get("/integrations/lis/messages?limit=10")

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert any(item["record_id"] == "msg-api-list" for item in body)


def test_get_lis_message_detail_endpoint_returns_payload_preview() -> None:
    payload = "MSH|^~\\&|LAB|HOSP|SEG|VALUE"
    lab_message_repository.save(_message_record(record_id="msg-api-detail", payload=payload))
    client = TestClient(app)

    response = client.get("/integrations/lis/messages/msg-api-detail?payload_max_chars=4")

    assert response.status_code == 200
    body = response.json()
    assert body["record_id"] == "msg-api-detail"
    assert body["payload_preview"] == payload[:4]
    assert body["payload_truncated"] is True


def test_get_lis_message_detail_endpoint_returns_404_when_missing() -> None:
    client = TestClient(app)

    response = client.get("/integrations/lis/messages/does-not-exist")

    assert response.status_code == 404
