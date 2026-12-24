from app.infrastructure.services.in_memory_metrics_collector import InMemoryMetricsCollector


def test_metrics_collector_caps_profile_cardinality_with_other_bucket() -> None:
    collector = InMemoryMetricsCollector(max_profile_labels=2)

    collector.record_inbound_received("p1")
    collector.record_inbound_received("p2")
    collector.record_inbound_received("p3")

    collector.record_dispatch(
        outcome="sent",
        duration_ms=1.0,
        profile_id="p1",
        transport="http",
    )
    collector.record_dispatch(
        outcome="sent",
        duration_ms=1.0,
        profile_id="p2",
        transport="http",
    )
    collector.record_dispatch(
        outcome="sent",
        duration_ms=1.0,
        profile_id="p3",
        transport="mllp",
    )

    snapshot = collector.snapshot()

    assert snapshot.inbound_received_total == 3
    assert snapshot.inbound_received_by_profile.get("p1") == 1
    assert snapshot.inbound_received_by_profile.get("p2") == 1
    assert snapshot.inbound_received_by_profile.get("__other__") == 1

    assert snapshot.dispatch_sent_total == 3
    assert snapshot.dispatch_sent_by_profile.get("p1") == 1
    assert snapshot.dispatch_sent_by_profile.get("p2") == 1
    assert snapshot.dispatch_sent_by_profile.get("__other__") == 1
    assert snapshot.dispatch_outcome_by_transport.get("http", {}).get("sent") == 2
    assert snapshot.dispatch_outcome_by_transport.get("mllp", {}).get("sent") == 1


def test_metrics_collector_updates_latency_histogram_buckets() -> None:
    collector = InMemoryMetricsCollector(
        max_profile_labels=2,
        latency_buckets_ms=(10.0, 50.0),
    )

    collector.record_dispatch(
        outcome="sent",
        duration_ms=5.0,
        profile_id="p1",
        transport="http",
    )
    collector.record_dispatch(
        outcome="sent",
        duration_ms=25.0,
        profile_id="p1",
        transport="http",
    )
    collector.record_dispatch(
        outcome="sent",
        duration_ms=70.0,
        profile_id="p1",
        transport="http",
    )

    snapshot = collector.snapshot()

    assert snapshot.dispatch_latency_bucket_counts.get("10") == 1
    assert snapshot.dispatch_latency_bucket_counts.get("50") == 1
    assert snapshot.dispatch_latency_bucket_counts.get("+Inf") == 1
    assert snapshot.dispatch_latency_sum_ms > 0
