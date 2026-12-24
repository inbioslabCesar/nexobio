from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.domain.entities.outbox_event import OutboxEvent
from app.interfaces.http import api as api_module
from app.interfaces.http.api import app, outbox_repository


def _dead_letter_event(event_id: str = "dlq-api-1") -> OutboxEvent:
    now = datetime(2026, 1, 1, 12, 30, 0, tzinfo=UTC)
    return OutboxEvent(
        event_id=event_id,
        topic="lis.inbound.raw.default-oru",
        payload="MSH|^~\\&|X|Y",
        status="dead_letter",
        attempts=5,
        next_attempt_at=now,
        created_at=now,
        last_error="network down",
        sent_at=None,
    )


def test_list_dead_letter_endpoint_returns_items() -> None:
    outbox_repository.enqueue(_dead_letter_event("dlq-api-list"))
    client = TestClient(app)

    response = client.get("/integrations/lis/outbox/dead-letter?limit=10")

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert any(item["event_id"] == "dlq-api-list" for item in body)


def test_requeue_dead_letter_endpoint_requeues_event() -> None:
    outbox_repository.enqueue(_dead_letter_event("dlq-api-requeue"))
    client = TestClient(app)

    response = client.post(
        "/integrations/lis/outbox/requeue/dlq-api-requeue",
        json={"actor": "ops.user", "reason": "manual retry"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["event_id"] == "dlq-api-requeue"
    assert body["requeued"] is True


def test_get_dead_letter_detail_endpoint_returns_preview() -> None:
    outbox_repository.enqueue(_dead_letter_event("dlq-api-detail"))
    client = TestClient(app)

    response = client.get(
        "/integrations/lis/outbox/dead-letter/dlq-api-detail?payload_max_chars=4"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["event_id"] == "dlq-api-detail"
    assert body["payload_preview"] == "MSH|"
    assert body["payload_truncated"] is True


def test_requeue_dead_letter_batch_endpoint_filters_by_profile() -> None:
    outbox_repository.enqueue(_dead_letter_event("dlq-api-batch-1"))
    outbox_repository.enqueue(
        OutboxEvent(
            event_id="dlq-api-batch-2",
            topic="lis.inbound.raw.hemax53",
            payload="MSH|^~\\&|X|Y",
            status="dead_letter",
            attempts=5,
            next_attempt_at=datetime(2026, 1, 1, 12, 30, 0, tzinfo=UTC),
            created_at=datetime(2026, 1, 1, 12, 30, 0, tzinfo=UTC),
            last_error="network down",
            sent_at=None,
        )
    )

    client = TestClient(app)
    response = client.post(
        "/integrations/lis/outbox/requeue-batch",
        json={
            "profile_id": "default-oru",
            "limit": 10,
            "actor": "ops.user",
            "reason": "recover queue",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["profile_id"] == "default-oru"
    assert body["requeued"] >= 1


def test_outbox_audit_endpoint_returns_requeue_actions() -> None:
    outbox_repository.enqueue(_dead_letter_event("dlq-api-audit"))
    client = TestClient(app)

    _ = client.post(
        "/integrations/lis/outbox/requeue/dlq-api-audit",
        json={"actor": "ops.user", "reason": "manual retry"},
    )
    response = client.get("/integrations/lis/outbox/audit?limit=20")

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert any(item["action"] == "requeue_single" for item in body)


def test_requeue_endpoint_rejects_when_api_key_is_invalid() -> None:
    old_key = api_module.OUTBOX_OPS_API_KEY
    old_roles = set(api_module.OUTBOX_OPS_ALLOWED_ROLES)
    api_module.OUTBOX_OPS_API_KEY = "secret-key"
    api_module.OUTBOX_OPS_ALLOWED_ROLES = {"admin"}

    try:
        outbox_repository.enqueue(_dead_letter_event("dlq-api-auth-key"))
        client = TestClient(app)
        response = client.post(
            "/integrations/lis/outbox/requeue/dlq-api-auth-key",
            json={"actor": "ops.user", "reason": "manual retry"},
            headers={
                "X-Ops-Key": "wrong-key",
                "X-Ops-Role": "admin",
                "X-Ops-Actor": "ops.user",
            },
        )

        assert response.status_code == 401
    finally:
        api_module.OUTBOX_OPS_API_KEY = old_key
        api_module.OUTBOX_OPS_ALLOWED_ROLES = old_roles


def test_requeue_endpoint_rejects_when_role_not_allowed() -> None:
    old_key = api_module.OUTBOX_OPS_API_KEY
    old_roles = set(api_module.OUTBOX_OPS_ALLOWED_ROLES)
    api_module.OUTBOX_OPS_API_KEY = "secret-key"
    api_module.OUTBOX_OPS_ALLOWED_ROLES = {"admin"}

    try:
        outbox_repository.enqueue(_dead_letter_event("dlq-api-auth-role"))
        client = TestClient(app)
        response = client.post(
            "/integrations/lis/outbox/requeue/dlq-api-auth-role",
            json={"actor": "ops.user", "reason": "manual retry"},
            headers={
                "X-Ops-Key": "secret-key",
                "X-Ops-Role": "viewer",
                "X-Ops-Actor": "ops.user",
            },
        )

        assert response.status_code == 403
    finally:
        api_module.OUTBOX_OPS_API_KEY = old_key
        api_module.OUTBOX_OPS_ALLOWED_ROLES = old_roles


def test_requeue_endpoint_rejects_when_actor_header_mismatch() -> None:
    old_key = api_module.OUTBOX_OPS_API_KEY
    old_roles = set(api_module.OUTBOX_OPS_ALLOWED_ROLES)
    api_module.OUTBOX_OPS_API_KEY = "secret-key"
    api_module.OUTBOX_OPS_ALLOWED_ROLES = {"admin"}

    try:
        outbox_repository.enqueue(_dead_letter_event("dlq-api-auth-actor"))
        client = TestClient(app)
        response = client.post(
            "/integrations/lis/outbox/requeue/dlq-api-auth-actor",
            json={"actor": "ops.user", "reason": "manual retry"},
            headers={
                "X-Ops-Key": "secret-key",
                "X-Ops-Role": "admin",
                "X-Ops-Actor": "other.user",
            },
        )

        assert response.status_code == 400
    finally:
        api_module.OUTBOX_OPS_API_KEY = old_key
        api_module.OUTBOX_OPS_ALLOWED_ROLES = old_roles


def test_requeue_batch_endpoint_accepts_valid_authorization_headers() -> None:
    old_key = api_module.OUTBOX_OPS_API_KEY
    old_roles = set(api_module.OUTBOX_OPS_ALLOWED_ROLES)
    api_module.OUTBOX_OPS_API_KEY = "secret-key"
    api_module.OUTBOX_OPS_ALLOWED_ROLES = {"admin", "supervisor"}

    try:
        outbox_repository.enqueue(_dead_letter_event("dlq-api-auth-ok"))
        client = TestClient(app)
        response = client.post(
            "/integrations/lis/outbox/requeue-batch",
            json={
                "profile_id": "default-oru",
                "limit": 1,
                "actor": "ops.user",
                "reason": "batch recover",
            },
            headers={
                "X-Ops-Key": "secret-key",
                "X-Ops-Role": "supervisor",
                "X-Ops-Actor": "ops.user",
            },
        )

        assert response.status_code == 200
    finally:
        api_module.OUTBOX_OPS_API_KEY = old_key
        api_module.OUTBOX_OPS_ALLOWED_ROLES = old_roles
