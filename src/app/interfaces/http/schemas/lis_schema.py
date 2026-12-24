from datetime import datetime

from pydantic import BaseModel, Field

from app.domain.entities.instrument_result import InstrumentResult


class CreateInstrumentProfileRequest(BaseModel):
    profile_id: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=120)
    sender_application: str | None = Field(default=None, max_length=180)
    sender_facility: str | None = Field(default=None, max_length=180)
    hl7_version: str = Field(default="2.3.1", max_length=20)
    charset: str = Field(default="UNICODE UTF-8", max_length=40)
    supported_message_types: list[str] = Field(default_factory=list)
    outbound_transport: str = Field(default="none", max_length=20)
    outbound_target: str | None = Field(default=None, max_length=250)
    outbound_timeout_seconds: float = Field(default=5.0, gt=0)
    driver: str = Field(default="", max_length=60)


class InstrumentProfileResponse(BaseModel):
    profile_id: str
    name: str
    sender_application: str | None
    sender_facility: str | None
    hl7_version: str
    charset: str
    supported_message_types: list[str]
    outbound_transport: str
    outbound_target: str | None
    outbound_timeout_seconds: float
    driver: str


class LabMessageResponse(BaseModel):
    record_id: str
    profile_id: str
    source_peer: str
    control_id: str
    message_type: str
    trigger_event: str
    received_at: datetime
    kind: str = ""
    sample_id: str = ""
    results_count: int = 0
    abnormal_count: int = 0
    delivery: str = "none"


class LabMessageDetailResponse(BaseModel):
    record_id: str
    profile_id: str
    source_peer: str
    control_id: str
    message_type: str
    trigger_event: str
    received_at: datetime
    payload_size: int
    payload_preview: str
    payload_truncated: bool
    result: InstrumentResult | None


class LisGatewayHealthResponse(BaseModel):
    status: str
    storage_mode: str
    mllp_running: bool
    mllp_host: str
    mllp_port: int
    profiles_count: int
    messages_count: int
    outbox_pending: int
    outbox_dead_letter: int
    delivery_enabled: bool = False
    delivery_blocked: int = 0


class DispatchOutboxResponse(BaseModel):
    dispatched: int
    retried: int
    dead_lettered: int


class OutboxDeadLetterItemResponse(BaseModel):
    event_id: str
    topic: str
    attempts: int
    created_at: datetime
    next_attempt_at: datetime
    last_error: str | None


class RequeueDeadLetterResponse(BaseModel):
    event_id: str
    requeued: bool


class RequeueDeadLetterRequest(BaseModel):
    actor: str = Field(min_length=1, max_length=120)
    reason: str | None = Field(default=None, max_length=300)


class OutboxDeadLetterDetailResponse(BaseModel):
    event_id: str
    topic: str
    attempts: int
    created_at: datetime
    next_attempt_at: datetime
    last_error: str | None
    payload_size: int
    payload_preview: str
    payload_truncated: bool


class RequeueDeadLetterBatchRequest(BaseModel):
    profile_id: str | None = Field(default=None, max_length=120)
    limit: int = Field(default=100, ge=1, le=500)
    actor: str = Field(min_length=1, max_length=120)
    reason: str | None = Field(default=None, max_length=300)


class RequeueDeadLetterBatchResponse(BaseModel):
    profile_id: str | None
    limit: int
    requeued: int


class OutboxAuditActionResponse(BaseModel):
    action_id: str
    action: str
    actor: str
    reason: str | None
    event_id: str | None
    profile_id: str | None
    affected_count: int
    created_at: datetime


class LisMetricsResponse(BaseModel):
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


class LisActiveAlertResponse(BaseModel):
    alertname: str
    severity: str
    state: str
    fingerprint: str
    starts_at: datetime | None
    ends_at: datetime | None
    summary: str | None
    description: str | None
    labels: dict[str, str]
    receiver_names: list[str]
