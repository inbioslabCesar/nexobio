from fastapi.testclient import TestClient

from app.interfaces.http.api import app


def test_metrics_endpoint_returns_operational_counters() -> None:
    client = TestClient(app)

    response = client.get("/integrations/lis/metrics")

    assert response.status_code == 200
    body = response.json()
    assert "inbound_received_total" in body
    assert "dispatch_attempts_total" in body
    assert "dispatch_latency_avg_ms" in body
    assert "dispatch_latency_sum_ms" in body
    assert "dispatch_latency_bucket_counts" in body
    assert "dispatch_outcome_by_transport" in body


def test_correlation_id_is_echoed_when_provided() -> None:
    client = TestClient(app)

    response = client.get("/health", headers={"X-Correlation-ID": "corr-123"})

    assert response.status_code == 200
    assert response.headers.get("X-Correlation-ID") == "corr-123"


def test_correlation_id_is_generated_when_missing() -> None:
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert bool(response.headers.get("X-Correlation-ID"))


def test_prometheus_metrics_endpoint_exposes_expected_format() -> None:
    client = TestClient(app)

    response = client.get("/metrics")

    assert response.status_code == 200
    content_type = response.headers.get("content-type", "")
    assert "text/plain" in content_type
    assert "version=0.0.4" in content_type

    body = response.text
    assert "# TYPE lis_inbound_received_total counter" in body
    assert "lis_inbound_received_total" in body
    assert "lis_dispatch_latency_avg_ms" in body
    assert "lis_outbox_dead_letter_total" in body
    assert "lis_inbound_received_by_profile_total" in body
    assert "lis_dispatch_sent_by_profile_total" in body
    assert "# TYPE lis_dispatch_latency_ms histogram" in body
    assert "lis_dispatch_latency_ms_bucket{le=\"+Inf\"}" in body
    assert "lis_dispatch_latency_ms_sum" in body
    assert "lis_dispatch_latency_ms_count" in body
    assert "lis_dispatch_total" in body


def test_alerts_endpoint_returns_list_even_when_alertmanager_is_unavailable() -> None:
    client = TestClient(app)

    response = client.get("/integrations/lis/alerts?limit=10")

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
