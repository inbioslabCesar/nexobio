from threading import Lock

from app.domain.entities.metrics_snapshot import MetricsSnapshot
from app.domain.services.metrics_collector import MetricsCollector


class InMemoryMetricsCollector(MetricsCollector):
    def __init__(
        self,
        max_profile_labels: int = 20,
        latency_buckets_ms: tuple[float, ...] | None = None,
    ) -> None:
        self._lock = Lock()
        self._max_profile_labels = max(1, max_profile_labels)
        self._latency_buckets_ms = self._clean_buckets(latency_buckets_ms)
        self._inbound_received_total = 0
        self._inbound_rejected_total = 0
        self._dispatch_sent_total = 0
        self._dispatch_retried_total = 0
        self._dispatch_dead_lettered_total = 0
        self._dispatch_failed_total = 0
        self._dispatch_attempts_total = 0
        self._dispatch_latency_total_ms = 0.0
        self._dispatch_latency_max_ms = 0.0
        self._tracked_profiles: set[str] = set()
        self._inbound_received_by_profile: dict[str, int] = {}
        self._dispatch_sent_by_profile: dict[str, int] = {}
        self._dispatch_retried_by_profile: dict[str, int] = {}
        self._dispatch_dead_lettered_by_profile: dict[str, int] = {}
        self._dispatch_outcome_by_transport: dict[str, dict[str, int]] = {}
        self._dispatch_latency_bucket_counts: dict[str, int] = {
            self._bucket_key(boundary): 0 for boundary in self._latency_buckets_ms
        }
        self._dispatch_latency_bucket_counts["+Inf"] = 0

    @staticmethod
    def _clean_buckets(latency_buckets_ms: tuple[float, ...] | None) -> tuple[float, ...]:
        if latency_buckets_ms is None:
            return (5.0, 10.0, 25.0, 50.0, 100.0, 250.0, 500.0, 1000.0)

        unique_sorted = sorted({value for value in latency_buckets_ms if value > 0})
        if not unique_sorted:
            return (5.0, 10.0, 25.0, 50.0, 100.0, 250.0, 500.0, 1000.0)
        return tuple(unique_sorted)

    @staticmethod
    def _bucket_key(boundary: float) -> str:
        return f"{boundary:g}"

    def _normalized_profile_id(self, profile_id: str) -> str:
        clean_profile_id = profile_id.strip() or "__unknown__"
        if clean_profile_id in self._tracked_profiles:
            return clean_profile_id

        if len(self._tracked_profiles) < self._max_profile_labels:
            self._tracked_profiles.add(clean_profile_id)
            return clean_profile_id

        return "__other__"

    @staticmethod
    def _increment(counter: dict[str, int], profile_id: str) -> None:
        counter[profile_id] = counter.get(profile_id, 0) + 1

    def _increment_dispatch_outcome_by_transport(self, transport: str, outcome: str) -> None:
        transport_label = transport.strip().lower() or "unknown"
        outcome_label = outcome.strip().lower() or "unknown"
        outcome_map = self._dispatch_outcome_by_transport.setdefault(transport_label, {})
        outcome_map[outcome_label] = outcome_map.get(outcome_label, 0) + 1

    def record_inbound_received(self, profile_id: str) -> None:
        with self._lock:
            self._inbound_received_total += 1
            label = self._normalized_profile_id(profile_id)
            self._increment(self._inbound_received_by_profile, label)

    def record_inbound_rejected(self) -> None:
        with self._lock:
            self._inbound_rejected_total += 1

    def record_dispatch(
        self,
        outcome: str,
        duration_ms: float,
        profile_id: str,
        transport: str,
    ) -> None:
        with self._lock:
            self._dispatch_attempts_total += 1
            clean_duration = max(duration_ms, 0.0)
            self._dispatch_latency_total_ms += clean_duration
            self._dispatch_latency_max_ms = max(
                self._dispatch_latency_max_ms,
                clean_duration,
            )
            bucket_updated = False
            for boundary in self._latency_buckets_ms:
                if clean_duration <= boundary:
                    key = self._bucket_key(boundary)
                    self._dispatch_latency_bucket_counts[key] += 1
                    bucket_updated = True
                    break

            if not bucket_updated:
                self._dispatch_latency_bucket_counts["+Inf"] += 1

            label = self._normalized_profile_id(profile_id)
            self._increment_dispatch_outcome_by_transport(transport, outcome)

            if outcome == "sent":
                self._dispatch_sent_total += 1
                self._increment(self._dispatch_sent_by_profile, label)
            elif outcome == "retried":
                self._dispatch_retried_total += 1
                self._increment(self._dispatch_retried_by_profile, label)
            elif outcome == "dead_lettered":
                self._dispatch_dead_lettered_total += 1
                self._increment(self._dispatch_dead_lettered_by_profile, label)
            else:
                self._dispatch_failed_total += 1

    def snapshot(self) -> MetricsSnapshot:
        with self._lock:
            avg_ms = (
                self._dispatch_latency_total_ms / self._dispatch_attempts_total
                if self._dispatch_attempts_total > 0
                else 0.0
            )
            return MetricsSnapshot(
                inbound_received_total=self._inbound_received_total,
                inbound_rejected_total=self._inbound_rejected_total,
                dispatch_sent_total=self._dispatch_sent_total,
                dispatch_retried_total=self._dispatch_retried_total,
                dispatch_dead_lettered_total=self._dispatch_dead_lettered_total,
                dispatch_failed_total=self._dispatch_failed_total,
                dispatch_attempts_total=self._dispatch_attempts_total,
                dispatch_latency_sum_ms=self._dispatch_latency_total_ms,
                dispatch_latency_avg_ms=avg_ms,
                dispatch_latency_max_ms=self._dispatch_latency_max_ms,
                dispatch_latency_bucket_counts=dict(self._dispatch_latency_bucket_counts),
                inbound_received_by_profile=dict(self._inbound_received_by_profile),
                dispatch_sent_by_profile=dict(self._dispatch_sent_by_profile),
                dispatch_retried_by_profile=dict(self._dispatch_retried_by_profile),
                dispatch_dead_lettered_by_profile=dict(self._dispatch_dead_lettered_by_profile),
                dispatch_outcome_by_transport={
                    key: dict(value)
                    for key, value in self._dispatch_outcome_by_transport.items()
                },
            )
