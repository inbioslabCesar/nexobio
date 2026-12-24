from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MetricsSnapshot:
    inbound_received_total: int
    inbound_rejected_total: int
    dispatch_sent_total: int
    dispatch_retried_total: int
    dispatch_dead_lettered_total: int
    dispatch_failed_total: int
    dispatch_attempts_total: int
    dispatch_latency_sum_ms: float
    dispatch_latency_avg_ms: float
    dispatch_latency_max_ms: float
    dispatch_latency_bucket_counts: dict[str, int]
    inbound_received_by_profile: dict[str, int]
    dispatch_sent_by_profile: dict[str, int]
    dispatch_retried_by_profile: dict[str, int]
    dispatch_dead_lettered_by_profile: dict[str, int]
    dispatch_outcome_by_transport: dict[str, dict[str, int]]
