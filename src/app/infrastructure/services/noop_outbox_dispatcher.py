from app.domain.services.outbox_dispatcher import OutboxDispatcher


class NoopOutboxDispatcher(OutboxDispatcher):
    def dispatch(self, topic: str, payload: str) -> None:
        _ = (topic, payload)
