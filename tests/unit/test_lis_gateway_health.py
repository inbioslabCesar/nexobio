from fastapi.testclient import TestClient

from app.interfaces.http.api import app


def test_lis_gateway_health_endpoint_returns_status() -> None:
    client = TestClient(app)

    response = client.get("/integrations/lis/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "mllp_running" in body
    assert "profiles_count" in body
