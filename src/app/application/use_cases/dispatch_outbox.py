from datetime import timedelta
from time import perf_counter

from app.application.dto.outbox_dto import DispatchOutboxResultDTO
from app.domain.exceptions import (
    DispatchHeldError,
    DispatchRejectedError,
    DispatchUnavailableError,
)
from app.domain.repositories.instrument_profile_repository import (
    InstrumentProfileRepository,
)
from app.domain.repositories.outbox_repository import OutboxRepository
from app.domain.services.clock import Clock
from app.domain.services.metrics_collector import MetricsCollector
from app.domain.services.outbox_dispatcher import OutboxDispatcher

MAX_BACKOFF_SECONDS = 300
# A destination that is down is asked again soon, so results flow as soon as it returns.
MAX_UNAVAILABLE_BACKOFF_SECONDS = 30


class DispatchOutboxUseCase:
    def __init__(
        self,
        repository: OutboxRepository,
        dispatcher: OutboxDispatcher,
        clock: Clock,
        profile_repository: InstrumentProfileRepository,
        default_transport: str,
        metrics_collector: MetricsCollector | None = None,
        hold_seconds: int = 300,
    ) -> None:
        self._repository = repository
        self._dispatcher = dispatcher
        self._clock = clock
        self._metrics_collector = metrics_collector
        self._hold_seconds = max(1, hold_seconds)
        self._profile_repository = profile_repository
        self._default_transport = default_transport.strip().lower() or "unknown"

    @staticmethod
    def _profile_id_from_topic(topic: str) -> str:
        prefix = "lis.inbound.raw."
        if not topic.startswith(prefix):
            return "__unknown__"
        return topic[len(prefix) :].strip() or "__unknown__"

    def _transport_label_from_topic(self, topic: str) -> str:
        if self._default_transport != "profile":
            return self._default_transport
        profile_id = self._profile_id_from_topic(topic)
        if profile_id == "__unknown__":
            return "unknown"

        profile = self._profile_repository.find_by_id(profile_id)
        if profile is None:
            return "unknown"

        transport = profile.outbound_transport.strip().lower()
        return transport or "unknown"

    def execute(
        self,
        limit: int,
        max_attempts: int,
        retry_base_seconds: int,
    ) -> DispatchOutboxResultDTO:
        clean_limit = 1 if limit <= 0 else min(limit, 500)
        clean_max_attempts = 1 if max_attempts <= 0 else max_attempts
        clean_retry_base_seconds = 1 if retry_base_seconds <= 0 else retry_base_seconds

        now = self._clock.now()
        events = self._repository.list_pending(limit=clean_limit, now=now)

        dispatched = 0
        retried = 0
        dead_lettered = 0

        unreachable: set[str] = set()

        for event in events:
            # One failed attempt is enough to know: do not spend a timeout on every queued result.
            if event.topic in unreachable:
                continue
            started = perf_counter()
            profile_id = self._profile_id_from_topic(event.topic)
            try:
                self._dispatcher.dispatch(topic=event.topic, payload=event.payload)
                self._repository.mark_sent(event_id=event.event_id, sent_at=self._clock.now())
                dispatched += 1
                if self._metrics_collector is not None:
                    self._metrics_collector.record_dispatch(
                        outcome="sent",
                        duration_ms=(perf_counter() - started) * 1000,
                        profile_id=profile_id,
                        transport=self._transport_label_from_topic(event.topic),
                    )
            except DispatchHeldError as exc:
                self._repository.mark_held(
                    event_id=event.event_id,
                    last_error=str(exc)[:1000],
                    next_attempt_at=self._clock.now() + timedelta(seconds=self._hold_seconds),
                )
            except Exception as exc:
                attempts = event.attempts + 1
                error_text = str(exc)[:1000]
                give_up = isinstance(exc, DispatchRejectedError) or (
                    attempts >= clean_max_attempts
                    and not isinstance(exc, DispatchUnavailableError)
                )
                if give_up:
                    self._repository.mark_dead_letter(
                        event_id=event.event_id,
                        attempts=attempts,
                        last_error=error_text,
                    )
                    dead_lettered += 1
                    if self._metrics_collector is not None:
                        self._metrics_collector.record_dispatch(
                            outcome="dead_lettered",
                            duration_ms=(perf_counter() - started) * 1000,
                            profile_id=profile_id,
                            transport=self._transport_label_from_topic(event.topic),
                        )
                    continue

                backoff_seconds = min(
                    clean_retry_base_seconds * (2 ** min(max(attempts - 1, 0), 16)),
                    MAX_UNAVAILABLE_BACKOFF_SECONDS
                    if isinstance(exc, DispatchUnavailableError)
                    else MAX_BACKOFF_SECONDS,
                )
                if isinstance(exc, DispatchUnavailableError):
                    unreachable.add(event.topic)
                self._repository.mark_retry(
                    event_id=event.event_id,
                    attempts=attempts,
                    last_error=error_text,
                    next_attempt_at=self._clock.now() + timedelta(seconds=backoff_seconds),
                )
                retried += 1
                if self._metrics_collector is not None:
                    self._metrics_collector.record_dispatch(
                        outcome="retried",
                        duration_ms=(perf_counter() - started) * 1000,
                        profile_id=profile_id,
                        transport=self._transport_label_from_topic(event.topic),
                    )

        if dispatched:
            # The destination answers again: what was waiting goes now.
            self._repository.expedite_retries(self._clock.now())

        return DispatchOutboxResultDTO(
            dispatched=dispatched,
            retried=retried,
            dead_lettered=dead_lettered,
        )
