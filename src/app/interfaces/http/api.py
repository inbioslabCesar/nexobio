import asyncio
import json
import logging
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime
from time import perf_counter
from urllib import error, request

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from app.application.use_cases.create_task import CreateTaskUseCase
from app.application.use_cases.dispatch_outbox import DispatchOutboxUseCase
from app.application.use_cases.get_dead_letter_outbox_detail import GetDeadLetterOutboxDetailUseCase
from app.application.use_cases.get_lab_message_detail import GetLabMessageDetailUseCase
from app.application.use_cases.list_dead_letter_outbox import ListDeadLetterOutboxUseCase
from app.application.use_cases.list_lab_messages import ListLabMessagesUseCase
from app.application.use_cases.list_outbox_audit_actions import ListOutboxAuditActionsUseCase
from app.application.use_cases.list_tasks import ListTasksUseCase
from app.application.use_cases.receive_lab_message import ReceiveLabMessageUseCase
from app.application.use_cases.register_instrument_profile import RegisterInstrumentProfileUseCase
from app.application.use_cases.requeue_dead_letter_outbox import RequeueDeadLetterOutboxUseCase
from app.application.use_cases.requeue_dead_letter_outbox_batch import (
    RequeueDeadLetterOutboxBatchUseCase,
)
from app.domain.entities.equipment import Equipment
from app.domain.entities.instrument_profile import InstrumentProfile
from app.domain.repositories.equipment_repository import EquipmentRepository
from app.domain.repositories.instrument_profile_repository import InstrumentProfileRepository
from app.domain.repositories.lab_message_repository import LabMessageRepository
from app.domain.repositories.outbox_repository import OutboxRepository
from app.domain.services.outbox_dispatcher import OutboxDispatcher
from app.infrastructure.drivers.registry import StaticDriverRegistry
from app.infrastructure.persistence.postgres import PostgresDatabase
from app.infrastructure.repositories.in_memory_equipment_repository import (
    InMemoryEquipmentRepository,
)
from app.infrastructure.repositories.in_memory_instrument_profile_repository import (
    InMemoryInstrumentProfileRepository,
)
from app.infrastructure.repositories.in_memory_lab_message_repository import (
    InMemoryLabMessageRepository,
)
from app.infrastructure.repositories.in_memory_outbox_repository import InMemoryOutboxRepository
from app.infrastructure.repositories.in_memory_task_repository import InMemoryTaskRepository
from app.infrastructure.repositories.postgres_equipment_repository import (
    PostgresEquipmentRepository,
)
from app.infrastructure.repositories.postgres_instrument_profile_repository import (
    PostgresInstrumentProfileRepository,
)
from app.infrastructure.repositories.postgres_lab_message_repository import (
    PostgresLabMessageRepository,
)
from app.infrastructure.repositories.postgres_outbox_repository import PostgresOutboxRepository
from app.infrastructure.services.api_outbox_dispatcher import ApiOutboxDispatcher
from app.infrastructure.services.hl7_ack_builder import Hl7AckBuilder
from app.infrastructure.services.http_outbox_dispatcher import HttpOutboxDispatcher
from app.infrastructure.services.in_memory_metrics_collector import InMemoryMetricsCollector
from app.infrastructure.services.noop_outbox_dispatcher import NoopOutboxDispatcher
from app.infrastructure.services.profile_outbox_dispatcher import ProfileOutboxDispatcher
from app.infrastructure.services.result_payload import build_result_payload
from app.infrastructure.services.simple_hl7_parser import SimpleHl7Parser
from app.infrastructure.services.system_clock import SystemClock
from app.infrastructure.services.uuid_generator import UuidGenerator
from app.infrastructure.transport.async_mllp_server import AsyncMllpServer
from app.interfaces.http.schemas.lis_schema import (
    CreateInstrumentProfileRequest,
    DispatchOutboxResponse,
    InstrumentProfileResponse,
    LabMessageDetailResponse,
    LabMessageResponse,
    LisActiveAlertResponse,
    LisGatewayHealthResponse,
    LisMetricsResponse,
    OutboxAuditActionResponse,
    OutboxDeadLetterDetailResponse,
    OutboxDeadLetterItemResponse,
    RequeueDeadLetterBatchRequest,
    RequeueDeadLetterBatchResponse,
    RequeueDeadLetterRequest,
    RequeueDeadLetterResponse,
)
from app.interfaces.http.schemas.task_schema import CreateTaskRequest, TaskResponse


def _is_enabled(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _load_allowed_origins() -> list[str]:
    default_origins = [
        f"http://127.0.0.1:{port}"
        for port in range(5173, 5181)
    ] + [
        f"http://localhost:{port}"
        for port in range(5173, 5181)
    ]

    raw = os.getenv(
        "CORS_ALLOWED_ORIGINS",
        ",".join(default_origins),
    )
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


ALLOWED_ORIGINS = _load_allowed_origins()

MLLP_ENABLED = _is_enabled(os.getenv("MLLP_ENABLED", "false"))
MLLP_HOST = os.getenv("MLLP_HOST", "0.0.0.0")
MLLP_PORT = int(os.getenv("MLLP_PORT", "6661"))
MLLP_READ_TIMEOUT_SECONDS = float(os.getenv("MLLP_READ_TIMEOUT_SECONDS", "0"))
MLLP_MAX_PAYLOAD_BYTES = int(os.getenv("MLLP_MAX_PAYLOAD_BYTES", str(4 * 1024 * 1024)))
MLLP_CHARSET = os.getenv("MLLP_CHARSET", "utf-8")
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
DB_POOL_MAX_SIZE = int(os.getenv("DB_POOL_MAX_SIZE", "10"))
OUTBOX_TRANSPORT = os.getenv("OUTBOX_TRANSPORT", "none").strip().lower()
OUTBOX_HTTP_URL = os.getenv("OUTBOX_HTTP_URL", "").strip()
OUTBOX_API_URL = os.getenv("OUTBOX_API_URL", "").strip()
OUTBOX_API_KEY = os.getenv("OUTBOX_API_KEY", "").strip()
OUTBOX_HOLD_SECONDS = int(os.getenv("OUTBOX_HOLD_SECONDS", "300"))
OUTBOX_HTTP_TIMEOUT_SECONDS = float(os.getenv("OUTBOX_HTTP_TIMEOUT_SECONDS", "5"))
OUTBOX_MAX_ACK_BYTES = int(os.getenv("OUTBOX_MAX_ACK_BYTES", str(1024 * 1024)))
OUTBOX_DISPATCH_INTERVAL_SECONDS = int(os.getenv("OUTBOX_DISPATCH_INTERVAL_SECONDS", "0"))
OUTBOX_BATCH_SIZE = int(os.getenv("OUTBOX_BATCH_SIZE", "50"))
OUTBOX_MAX_ATTEMPTS = int(os.getenv("OUTBOX_MAX_ATTEMPTS", "5"))
OUTBOX_RETRY_BASE_SECONDS = int(os.getenv("OUTBOX_RETRY_BASE_SECONDS", "2"))
METRICS_PROFILE_LABEL_MAX = int(os.getenv("METRICS_PROFILE_LABEL_MAX", "20"))
METRICS_DISPATCH_LATENCY_BUCKETS_MS = os.getenv(
    "METRICS_DISPATCH_LATENCY_BUCKETS_MS",
    "5,10,25,50,100,250,500,1000",
)
OUTBOX_REQUEUE_BATCH_HARD_LIMIT = int(os.getenv("OUTBOX_REQUEUE_BATCH_HARD_LIMIT", "200"))
OUTBOX_OPS_API_KEY = os.getenv("OUTBOX_OPS_API_KEY", "").strip()
OUTBOX_OPS_ALLOWED_ROLES = {
    role.strip().lower()
    for role in os.getenv("OUTBOX_OPS_ALLOWED_ROLES", "admin,supervisor").split(",")
    if role.strip()
}
ALERTMANAGER_URL = os.getenv("ALERTMANAGER_URL", "http://127.0.0.1:9093").strip().rstrip("/")
ALERTMANAGER_TIMEOUT_SECONDS = float(os.getenv("ALERTMANAGER_TIMEOUT_SECONDS", "2"))

api_logger = logging.getLogger("app.api")


def _authorize_sensitive_outbox_operation(
    actor: str,
    x_ops_key: str | None,
    x_ops_role: str | None,
    x_ops_actor: str | None,
) -> None:
    if not OUTBOX_OPS_API_KEY:
        return

    if x_ops_key != OUTBOX_OPS_API_KEY:
        raise HTTPException(status_code=401, detail="invalid operations API key")

    role = x_ops_role.strip().lower() if x_ops_role else ""
    if not role or role not in OUTBOX_OPS_ALLOWED_ROLES:
        raise HTTPException(status_code=403, detail="role is not allowed for this operation")

    header_actor = x_ops_actor.strip() if x_ops_actor else ""
    if not header_actor:
        raise HTTPException(status_code=400, detail="X-Ops-Actor header is required")

    if header_actor != actor.strip():
        raise HTTPException(status_code=400, detail="actor payload must match X-Ops-Actor")


def _parse_latency_buckets_ms(raw: str) -> tuple[float, ...]:
    buckets: list[float] = []
    for chunk in raw.split(","):
        value = chunk.strip()
        if not value:
            continue
        try:
            parsed = float(value)
        except ValueError:
            continue
        if parsed > 0:
            buckets.append(parsed)

    unique_sorted = sorted(set(buckets))
    return tuple(unique_sorted)


def _to_prometheus_metrics() -> str:
    snapshot = metrics_collector.snapshot()
    now = clock.now()
    outbox_pending = outbox_repository.count_pending(now=now)
    outbox_dead_letter = outbox_repository.count_dead_letter()

    lines = [
        "# HELP lis_inbound_received_total Total inbound HL7 messages accepted.",
        "# TYPE lis_inbound_received_total counter",
        f"lis_inbound_received_total {snapshot.inbound_received_total}",
        "# HELP lis_inbound_rejected_total Total inbound HL7 messages rejected.",
        "# TYPE lis_inbound_rejected_total counter",
        f"lis_inbound_rejected_total {snapshot.inbound_rejected_total}",
        "# HELP lis_dispatch_sent_total Total outbox dispatches marked as sent.",
        "# TYPE lis_dispatch_sent_total counter",
        f"lis_dispatch_sent_total {snapshot.dispatch_sent_total}",
        "# HELP lis_dispatch_retried_total Total outbox dispatches marked for retry.",
        "# TYPE lis_dispatch_retried_total counter",
        f"lis_dispatch_retried_total {snapshot.dispatch_retried_total}",
        "# HELP lis_dispatch_dead_lettered_total Total outbox dispatches moved to dead-letter.",
        "# TYPE lis_dispatch_dead_lettered_total counter",
        f"lis_dispatch_dead_lettered_total {snapshot.dispatch_dead_lettered_total}",
        "# HELP lis_dispatch_failed_total Total outbox dispatches failed with unknown outcome.",
        "# TYPE lis_dispatch_failed_total counter",
        f"lis_dispatch_failed_total {snapshot.dispatch_failed_total}",
        "# HELP lis_dispatch_attempts_total Total outbox dispatch attempts.",
        "# TYPE lis_dispatch_attempts_total counter",
        f"lis_dispatch_attempts_total {snapshot.dispatch_attempts_total}",
        "# HELP lis_dispatch_latency_ms Dispatch latency histogram in milliseconds.",
        "# TYPE lis_dispatch_latency_ms histogram",
        "# HELP lis_dispatch_latency_avg_ms Average dispatch latency in milliseconds.",
        "# TYPE lis_dispatch_latency_avg_ms gauge",
        f"lis_dispatch_latency_avg_ms {snapshot.dispatch_latency_avg_ms:.6f}",
        "# HELP lis_dispatch_latency_max_ms Max dispatch latency in milliseconds.",
        "# TYPE lis_dispatch_latency_max_ms gauge",
        f"lis_dispatch_latency_max_ms {snapshot.dispatch_latency_max_ms:.6f}",
        "# HELP lis_outbox_pending_total Pending outbox events ready for dispatch.",
        "# TYPE lis_outbox_pending_total gauge",
        f"lis_outbox_pending_total {outbox_pending}",
        "# HELP lis_outbox_dead_letter_total Outbox events in dead-letter status.",
        "# TYPE lis_outbox_dead_letter_total gauge",
        f"lis_outbox_dead_letter_total {outbox_dead_letter}",
        "# HELP lis_mllp_running MLLP listener state (1 running, 0 stopped).",
        "# TYPE lis_mllp_running gauge",
        f"lis_mllp_running {1 if lis_mllp_server.is_running else 0}",
        "# HELP lis_storage_mode Storage mode for gateway (1 for active mode label).",
        "# TYPE lis_storage_mode gauge",
        f'lis_storage_mode{{mode="{storage_mode}"}} 1',
        "# HELP lis_inbound_received_by_profile_total Inbound accepted messages by profile.",
        "# TYPE lis_inbound_received_by_profile_total counter",
        "# HELP lis_dispatch_sent_by_profile_total Sent dispatches by profile.",
        "# TYPE lis_dispatch_sent_by_profile_total counter",
        "# HELP lis_dispatch_retried_by_profile_total Retried dispatches by profile.",
        "# TYPE lis_dispatch_retried_by_profile_total counter",
        "# HELP lis_dispatch_dead_lettered_by_profile_total Dead-lettered dispatches by profile.",
        "# TYPE lis_dispatch_dead_lettered_by_profile_total counter",
    ]

    bucket_counts = snapshot.dispatch_latency_bucket_counts
    finite_bounds = sorted(
        (key for key in bucket_counts.keys() if key != "+Inf"),
        key=float,
    )
    cumulative = 0
    for bound in finite_bounds:
        cumulative += bucket_counts.get(bound, 0)
        lines.append(f'lis_dispatch_latency_ms_bucket{{le="{bound}"}} {cumulative}')

    cumulative += bucket_counts.get("+Inf", 0)
    lines.append(f'lis_dispatch_latency_ms_bucket{{le="+Inf"}} {cumulative}')
    lines.append(f"lis_dispatch_latency_ms_sum {snapshot.dispatch_latency_sum_ms:.6f}")
    lines.append(f"lis_dispatch_latency_ms_count {snapshot.dispatch_attempts_total}")

    for profile_id, value in snapshot.inbound_received_by_profile.items():
        lines.append(
            f'lis_inbound_received_by_profile_total{{profile_id="{profile_id}"}} {value}'
        )

    for profile_id, value in snapshot.dispatch_sent_by_profile.items():
        lines.append(f'lis_dispatch_sent_by_profile_total{{profile_id="{profile_id}"}} {value}')

    for profile_id, value in snapshot.dispatch_retried_by_profile.items():
        lines.append(
            f'lis_dispatch_retried_by_profile_total{{profile_id="{profile_id}"}} {value}'
        )

    for profile_id, value in snapshot.dispatch_dead_lettered_by_profile.items():
        lines.append(
            f'lis_dispatch_dead_lettered_by_profile_total{{profile_id="{profile_id}"}} {value}'
        )

    lines.extend(
        [
            "# HELP lis_dispatch_total Total outbox dispatch outcomes by transport.",
            "# TYPE lis_dispatch_total counter",
        ]
    )
    for transport, outcomes in sorted(snapshot.dispatch_outcome_by_transport.items()):
        for outcome, value in sorted(outcomes.items()):
            lines.append(
                "lis_dispatch_total"
                f'{{transport="{transport}",outcome="{outcome}"}} {value}'
            )

    return "\n".join(lines) + "\n"


def _get_alertmanager_alerts() -> list[dict[str, object]]:
    request_url = f"{ALERTMANAGER_URL}/api/v2/alerts"
    req = request.Request(request_url, headers={"Accept": "application/json"})

    try:
        with request.urlopen(req, timeout=ALERTMANAGER_TIMEOUT_SECONDS) as response:
            payload = response.read().decode("utf-8")
    except (error.URLError, OSError, TimeoutError, ValueError) as exc:
        api_logger.warning("alertmanager_unavailable: %s", exc)
        return []

    try:
        parsed = json.loads(payload)
    except json.JSONDecodeError:
        return []

    if not isinstance(parsed, list):
        return []

    return [item for item in parsed if isinstance(item, dict)]


def _to_active_alert_response(item: dict[str, object]) -> LisActiveAlertResponse:
    labels_raw = item.get("labels")
    annotations_raw = item.get("annotations")
    status_raw = item.get("status")
    receivers_raw = item.get("receivers")

    labels: dict[str, str] = {}
    if isinstance(labels_raw, dict):
        labels = {str(k): str(v) for k, v in labels_raw.items()}

    annotations: dict[str, str] = {}
    if isinstance(annotations_raw, dict):
        annotations = {str(k): str(v) for k, v in annotations_raw.items()}

    state = "unknown"
    if isinstance(status_raw, dict):
        state = str(status_raw.get("state", "unknown"))

    receiver_names: list[str] = []
    if isinstance(receivers_raw, list):
        for receiver in receivers_raw:
            if not isinstance(receiver, dict):
                continue
            name = receiver.get("name")
            if isinstance(name, str) and name:
                receiver_names.append(name)

    starts_at: datetime | None = None
    starts_at_raw = item.get("startsAt")
    if isinstance(starts_at_raw, str):
        try:
            starts_at = datetime.fromisoformat(starts_at_raw.replace("Z", "+00:00"))
        except ValueError:
            starts_at = None

    ends_at: datetime | None = None
    ends_at_raw = item.get("endsAt")
    if isinstance(ends_at_raw, str):
        try:
            ends_at = datetime.fromisoformat(ends_at_raw.replace("Z", "+00:00"))
        except ValueError:
            ends_at = None

    return LisActiveAlertResponse(
        alertname=labels.get("alertname", "unknown"),
        severity=labels.get("severity", "unknown"),
        state=state,
        fingerprint=str(item.get("fingerprint", "")),
        starts_at=starts_at,
        ends_at=ends_at,
        summary=annotations.get("summary"),
        description=annotations.get("description"),
        labels=labels,
        receiver_names=receiver_names,
    )


task_repository = InMemoryTaskRepository()
id_generator = UuidGenerator()
clock = SystemClock()
hl7_parser = SimpleHl7Parser()
instrument_drivers = StaticDriverRegistry()
metrics_collector = InMemoryMetricsCollector(
    max_profile_labels=METRICS_PROFILE_LABEL_MAX,
    latency_buckets_ms=_parse_latency_buckets_ms(METRICS_DISPATCH_LATENCY_BUCKETS_MS),
)

create_task_use_case = CreateTaskUseCase(repository=task_repository, id_generator=id_generator)
list_tasks_use_case = ListTasksUseCase(repository=task_repository)

storage_mode = "postgres" if DATABASE_URL else "memory"

postgres_db: PostgresDatabase | None = None
profile_repository: InstrumentProfileRepository
lab_message_repository: LabMessageRepository
outbox_repository: OutboxRepository
equipment_repository: EquipmentRepository

if DATABASE_URL:
    postgres_db = PostgresDatabase(dsn=DATABASE_URL, pool_max_size=DB_POOL_MAX_SIZE)
    profile_repository = PostgresInstrumentProfileRepository(db=postgres_db)
    lab_message_repository = PostgresLabMessageRepository(db=postgres_db)
    outbox_repository = PostgresOutboxRepository(db=postgres_db)
    equipment_repository = PostgresEquipmentRepository(db=postgres_db)
else:
    profile_repository = InMemoryInstrumentProfileRepository()
    lab_message_repository = InMemoryLabMessageRepository()
    outbox_repository = InMemoryOutboxRepository()
    equipment_repository = InMemoryEquipmentRepository()


def _default_profiles() -> list[InstrumentProfile]:
    return [
        InstrumentProfile(
            profile_id="default-oru",
            name="Default ORU Receiver",
            sender_application=None,
            sender_facility=None,
            hl7_version="2.3.1",
            charset="UNICODE UTF-8",
            supported_message_types=("ORU",),
            outbound_transport="none",
            outbound_target=None,
            outbound_timeout_seconds=5.0,
            driver="hl7-generic",
        ),
        InstrumentProfile(
            profile_id="hemax53",
            name="Hemax53 (B&E / HEMAX5)",
            sender_application="B&E",
            sender_facility="HEMAX5",
            hl7_version="2.3.1",
            charset="UNICODE UTF-8",
            supported_message_types=("ORU", "ORM"),
            outbound_transport="none",
            outbound_target=None,
            outbound_timeout_seconds=5.0,
            driver="hemax53-hemax5",
        ),
        InstrumentProfile(
            profile_id="hemax53-ha5000",
            name="Hemax53 (Biotoo / HA-5000)",
            sender_application="Biotoo",
            sender_facility="HA-5000",
            hl7_version="2.3.1",
            charset="UNICODE UTF-8",
            supported_message_types=("ORU",),
            outbound_transport="none",
            outbound_target=None,
            outbound_timeout_seconds=5.0,
            driver="hemax53-ha5000",
        ),
        InstrumentProfile(
            profile_id="genrui-kt40",
            name="Genrui KT-40",
            sender_application="Genrui",
            sender_facility="KT-40",
            hl7_version="2.3.1",
            charset="UNICODE UTF-8",
            supported_message_types=("ORU", "ORM"),
            outbound_transport="none",
            outbound_target=None,
            outbound_timeout_seconds=5.0,
            driver="genrui-kt40",
        ),
    ]


def _seed_default_profiles() -> None:
    """Create missing default profiles without overwriting what the operator configured."""
    for profile in _default_profiles():
        existing = profile_repository.find_by_id(profile.profile_id)
        if existing is None:
            profile_repository.add(profile)
        elif not existing.driver:
            profile_repository.add(replace(existing, driver=profile.driver))


def _build_outbox_dispatcher() -> OutboxDispatcher:
    if OUTBOX_TRANSPORT == "profile":
        return ProfileOutboxDispatcher(
            profile_repository=profile_repository,
            default_timeout_seconds=OUTBOX_HTTP_TIMEOUT_SECONDS,
            charset=MLLP_CHARSET,
            max_ack_bytes=OUTBOX_MAX_ACK_BYTES,
        )

    if OUTBOX_TRANSPORT == "api":
        # Fail at start-up rather than silently dropping every result.
        if not OUTBOX_API_URL or not OUTBOX_API_KEY:
            raise RuntimeError("OUTBOX_TRANSPORT=api needs OUTBOX_API_URL and OUTBOX_API_KEY")
        return ApiOutboxDispatcher(
            url=OUTBOX_API_URL,
            api_key=OUTBOX_API_KEY,
            timeout_seconds=OUTBOX_HTTP_TIMEOUT_SECONDS,
        )

    if OUTBOX_TRANSPORT == "http" and OUTBOX_HTTP_URL:
        return HttpOutboxDispatcher(
            endpoint=OUTBOX_HTTP_URL,
            timeout_seconds=OUTBOX_HTTP_TIMEOUT_SECONDS,
        )
    return NoopOutboxDispatcher()


outbox_dispatcher = _build_outbox_dispatcher()
outbox_enabled = (OUTBOX_TRANSPORT == "http" and bool(OUTBOX_HTTP_URL)) or (
    OUTBOX_TRANSPORT in {"profile", "api"}
)

receive_lab_message_use_case = ReceiveLabMessageUseCase(
    parser=hl7_parser,
    drivers=instrument_drivers,
    ack_builder=Hl7AckBuilder(id_generator=id_generator, clock=clock),
    message_repository=lab_message_repository,
    profile_repository=profile_repository,
    id_generator=id_generator,
    clock=clock,
    outbox_repository=outbox_repository,
    metrics_collector=metrics_collector,
    equipment_repository=equipment_repository,
    payload_builder=build_result_payload if OUTBOX_TRANSPORT == "api" else None,
    on_queued=lambda: _wake_outbox(),
)
list_lab_messages_use_case = ListLabMessagesUseCase(
    repository=lab_message_repository,
    profile_repository=profile_repository,
    parser=hl7_parser,
    drivers=instrument_drivers,
    outbox_repository=outbox_repository,
)
get_lab_message_detail_use_case = GetLabMessageDetailUseCase(
    repository=lab_message_repository,
    profile_repository=profile_repository,
    parser=hl7_parser,
    drivers=instrument_drivers,
)
register_profile_use_case = RegisterInstrumentProfileUseCase(repository=profile_repository)
dispatch_outbox_use_case = DispatchOutboxUseCase(
    repository=outbox_repository,
    dispatcher=outbox_dispatcher,
    clock=clock,
    profile_repository=profile_repository,
    default_transport=OUTBOX_TRANSPORT,
    metrics_collector=metrics_collector,
    hold_seconds=OUTBOX_HOLD_SECONDS,
)
list_dead_letter_outbox_use_case = ListDeadLetterOutboxUseCase(repository=outbox_repository)
get_dead_letter_outbox_detail_use_case = GetDeadLetterOutboxDetailUseCase(
    repository=outbox_repository,
)
requeue_dead_letter_outbox_use_case = RequeueDeadLetterOutboxUseCase(
    repository=outbox_repository,
    clock=clock,
    id_generator=id_generator,
)
requeue_dead_letter_outbox_batch_use_case = RequeueDeadLetterOutboxBatchUseCase(
    repository=outbox_repository,
    clock=clock,
    id_generator=id_generator,
)
list_outbox_audit_actions_use_case = ListOutboxAuditActionsUseCase(repository=outbox_repository)

lis_mllp_server = AsyncMllpServer(
    host=MLLP_HOST,
    port=MLLP_PORT,
    receive_use_case=receive_lab_message_use_case,
    read_timeout_seconds=MLLP_READ_TIMEOUT_SECONDS,
    max_payload_bytes=MLLP_MAX_PAYLOAD_BYTES,
    charset=MLLP_CHARSET,
    metrics_collector=metrics_collector,
)


def _dispatch_outbox_once() -> DispatchOutboxResponse:
    result = dispatch_outbox_use_case.execute(
        limit=OUTBOX_BATCH_SIZE,
        max_attempts=OUTBOX_MAX_ATTEMPTS,
        retry_base_seconds=OUTBOX_RETRY_BASE_SECONDS,
    )
    return DispatchOutboxResponse(
        dispatched=result.dispatched,
        retried=result.retried,
        dead_lettered=result.dead_lettered,
    )


# Set while the delivery loop runs, so a new result is sent without waiting for the interval.
_outbox_wake: tuple[asyncio.AbstractEventLoop, asyncio.Event] | None = None


def _wake_outbox() -> None:
    if _outbox_wake is not None:
        loop, event = _outbox_wake
        loop.call_soon_threadsafe(event.set)


async def _outbox_loop(stop_event: asyncio.Event, wake_event: asyncio.Event) -> None:
    while not stop_event.is_set():
        wake_event.clear()
        try:
            result = await asyncio.to_thread(_dispatch_outbox_once)
            # Keep draining a backlog instead of waiting for the next interval.
            if result.dispatched and outbox_repository.count_pending(now=clock.now()):
                wake_event.set()
        except Exception:
            # A database hiccup must not stop deliveries until the next restart.
            api_logger.exception("outbox dispatch cycle failed")
        try:
            # The interval remains as the fallback that retries failed deliveries.
            await asyncio.wait_for(wake_event.wait(), timeout=OUTBOX_DISPATCH_INTERVAL_SECONDS)
        except TimeoutError:
            continue


@asynccontextmanager
async def _lifespan(_: FastAPI) -> AsyncIterator[None]:
    global _outbox_wake
    stop_outbox_event = asyncio.Event()
    outbox_task: asyncio.Task[None] | None = None

    if postgres_db is not None:
        await asyncio.to_thread(postgres_db.open)

    _seed_default_profiles()

    if MLLP_ENABLED:
        await lis_mllp_server.start()

    if outbox_enabled and OUTBOX_DISPATCH_INTERVAL_SECONDS > 0:
        wake_outbox_event = asyncio.Event()
        _outbox_wake = (asyncio.get_running_loop(), wake_outbox_event)
        outbox_task = asyncio.create_task(_outbox_loop(stop_outbox_event, wake_outbox_event))

    try:
        yield
    finally:
        stop_outbox_event.set()
        _wake_outbox()
        _outbox_wake = None
        if outbox_task is not None:
            await outbox_task

        await lis_mllp_server.stop()

        if postgres_db is not None:
            await asyncio.to_thread(postgres_db.close)


app = FastAPI(title="SOLID Python API", version="0.1.0", lifespan=_lifespan)

# Installed package: the built screen is served here, so no second web server is needed.
WEB_DIR = os.getenv("NEXOBIO_WEB_DIR", "").strip()
if WEB_DIR and os.path.isdir(WEB_DIR):
    app.mount("/panel", StaticFiles(directory=WEB_DIR, html=True), name="panel")


@app.middleware("http")
async def correlation_id_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    correlation_id = request.headers.get("X-Correlation-ID", "").strip()
    if not correlation_id:
        correlation_id = id_generator.new_id()

    request.state.correlation_id = correlation_id
    started = perf_counter()
    response = await call_next(request)
    duration_ms = (perf_counter() - started) * 1000

    response.headers["X-Correlation-ID"] = correlation_id
    api_logger.info(
        json.dumps(
            {
                "event": "http_request_completed",
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": round(duration_ms, 2),
                "correlation_id": correlation_id,
            }
        )
    )
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root() -> dict[str, str]:
    return {
        "message": "SOLID Python API running",
        "health": "/health",
        "docs": "/docs",
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/tasks", response_model=TaskResponse, status_code=201)
def create_task(payload: CreateTaskRequest) -> TaskResponse:
    try:
        task = create_task_use_case.execute(payload.title)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return TaskResponse(id=task.id, title=task.title, done=task.done)


@app.get("/tasks", response_model=list[TaskResponse])
def list_tasks() -> list[TaskResponse]:
    tasks = list_tasks_use_case.execute()
    return [TaskResponse(id=t.id, title=t.title, done=t.done) for t in tasks]


@app.get("/integrations/lis/health", response_model=LisGatewayHealthResponse)
def lis_gateway_health() -> LisGatewayHealthResponse:
    now = clock.now()
    return LisGatewayHealthResponse(
        status="ok",
        storage_mode=storage_mode,
        mllp_running=lis_mllp_server.is_running,
        mllp_host=MLLP_HOST,
        mllp_port=MLLP_PORT,
        profiles_count=len(profile_repository.list_all()),
        messages_count=lab_message_repository.count(),
        outbox_pending=outbox_repository.count_pending(now=now),
        outbox_dead_letter=outbox_repository.count_dead_letter(),
        delivery_enabled=outbox_enabled,
        delivery_blocked=outbox_repository.count_blocked(),
    )


@app.get("/integrations/lis/metrics", response_model=LisMetricsResponse)
def lis_gateway_metrics() -> LisMetricsResponse:
    snapshot = metrics_collector.snapshot()
    return LisMetricsResponse(
        inbound_received_total=snapshot.inbound_received_total,
        inbound_rejected_total=snapshot.inbound_rejected_total,
        dispatch_sent_total=snapshot.dispatch_sent_total,
        dispatch_retried_total=snapshot.dispatch_retried_total,
        dispatch_dead_lettered_total=snapshot.dispatch_dead_lettered_total,
        dispatch_failed_total=snapshot.dispatch_failed_total,
        dispatch_attempts_total=snapshot.dispatch_attempts_total,
        dispatch_latency_sum_ms=snapshot.dispatch_latency_sum_ms,
        dispatch_latency_avg_ms=snapshot.dispatch_latency_avg_ms,
        dispatch_latency_max_ms=snapshot.dispatch_latency_max_ms,
        dispatch_latency_bucket_counts=snapshot.dispatch_latency_bucket_counts,
        inbound_received_by_profile=snapshot.inbound_received_by_profile,
        dispatch_sent_by_profile=snapshot.dispatch_sent_by_profile,
        dispatch_retried_by_profile=snapshot.dispatch_retried_by_profile,
        dispatch_dead_lettered_by_profile=snapshot.dispatch_dead_lettered_by_profile,
        dispatch_outcome_by_transport=snapshot.dispatch_outcome_by_transport,
    )


@app.get("/integrations/lis/alerts", response_model=list[LisActiveAlertResponse])
def list_lis_active_alerts(
    limit: int = 50,
    include_suppressed: bool = True,
) -> list[LisActiveAlertResponse]:
    items = _get_alertmanager_alerts()
    alerts = [_to_active_alert_response(item) for item in items]

    if not include_suppressed:
        alerts = [alert for alert in alerts if alert.state == "active"]

    clean_limit = 1 if limit <= 0 else min(limit, 200)
    return alerts[:clean_limit]


@app.get("/metrics", response_class=PlainTextResponse)
def prometheus_metrics() -> PlainTextResponse:
    return PlainTextResponse(
        _to_prometheus_metrics(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


@app.get("/integrations/lis/equipment", response_model=list[Equipment])
def list_lis_equipment() -> list[Equipment]:
    return equipment_repository.list_all()


@app.get("/integrations/lis/messages", response_model=list[LabMessageResponse])
def list_lis_messages(limit: int = 50) -> list[LabMessageResponse]:
    dtos = list_lab_messages_use_case.execute(limit)
    return [
        LabMessageResponse(
            record_id=dto.record_id,
            profile_id=dto.profile_id,
            source_peer=dto.source_peer,
            control_id=dto.control_id,
            message_type=dto.message_type,
            trigger_event=dto.trigger_event,
            received_at=dto.received_at,
            kind=dto.kind,
            sample_id=dto.sample_id,
            results_count=dto.results_count,
            abnormal_count=dto.abnormal_count,
            delivery=dto.delivery,
        )
        for dto in dtos
    ]


@app.get(
    "/integrations/lis/messages/{record_id}",
    response_model=LabMessageDetailResponse,
)
def get_lis_message_detail(
    record_id: str,
    payload_max_chars: int = 4000,
) -> LabMessageDetailResponse:
    try:
        detail = get_lab_message_detail_use_case.execute(
            record_id=record_id,
            payload_max_chars=payload_max_chars,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if detail is None:
        raise HTTPException(status_code=404, detail="message not found")

    return LabMessageDetailResponse(
        record_id=detail.record_id,
        profile_id=detail.profile_id,
        source_peer=detail.source_peer,
        control_id=detail.control_id,
        message_type=detail.message_type,
        trigger_event=detail.trigger_event,
        received_at=detail.received_at,
        payload_size=detail.payload_size,
        payload_preview=detail.payload_preview,
        payload_truncated=detail.payload_truncated,
        result=detail.result,
    )


@app.post("/integrations/lis/profiles", response_model=InstrumentProfileResponse, status_code=201)
def create_lis_profile(payload: CreateInstrumentProfileRequest) -> InstrumentProfileResponse:
    if payload.driver and payload.driver not in instrument_drivers.driver_ids():
        raise HTTPException(
            status_code=400,
            detail=f"driver must be one of: {', '.join(instrument_drivers.driver_ids())}",
        )

    try:
        profile = register_profile_use_case.execute(
            profile_id=payload.profile_id,
            name=payload.name,
            sender_application=payload.sender_application,
            sender_facility=payload.sender_facility,
            hl7_version=payload.hl7_version,
            charset=payload.charset,
            supported_message_types=payload.supported_message_types,
            outbound_transport=payload.outbound_transport,
            outbound_target=payload.outbound_target,
            outbound_timeout_seconds=payload.outbound_timeout_seconds,
            driver=payload.driver,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return InstrumentProfileResponse(
        profile_id=profile.profile_id,
        name=profile.name,
        sender_application=profile.sender_application,
        sender_facility=profile.sender_facility,
        hl7_version=profile.hl7_version,
        charset=profile.charset,
        supported_message_types=list(profile.supported_message_types),
        outbound_transport=profile.outbound_transport,
        outbound_target=profile.outbound_target,
        outbound_timeout_seconds=profile.outbound_timeout_seconds,
        driver=profile.driver,
    )


@app.post("/integrations/lis/outbox/dispatch", response_model=DispatchOutboxResponse)
def dispatch_lis_outbox() -> DispatchOutboxResponse:
    if not outbox_enabled:
        return DispatchOutboxResponse(dispatched=0, retried=0, dead_lettered=0)
    return _dispatch_outbox_once()


@app.get(
    "/integrations/lis/outbox/dead-letter",
    response_model=list[OutboxDeadLetterItemResponse],
)
def list_lis_outbox_dead_letter(limit: int = 50) -> list[OutboxDeadLetterItemResponse]:
    events = list_dead_letter_outbox_use_case.execute(limit=limit)
    return [
        OutboxDeadLetterItemResponse(
            event_id=event.event_id,
            topic=event.topic,
            attempts=event.attempts,
            created_at=event.created_at,
            next_attempt_at=event.next_attempt_at,
            last_error=event.last_error,
        )
        for event in events
    ]


@app.get(
    "/integrations/lis/outbox/dead-letter/{event_id}",
    response_model=OutboxDeadLetterDetailResponse,
)
def get_lis_outbox_dead_letter_detail(
    event_id: str,
    payload_max_chars: int = 2000,
) -> OutboxDeadLetterDetailResponse:
    try:
        detail = get_dead_letter_outbox_detail_use_case.execute(
            event_id=event_id,
            payload_max_chars=payload_max_chars,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if detail is None:
        raise HTTPException(status_code=404, detail="dead-letter event not found")

    return OutboxDeadLetterDetailResponse(
        event_id=detail.event_id,
        topic=detail.topic,
        attempts=detail.attempts,
        created_at=detail.created_at,
        next_attempt_at=detail.next_attempt_at,
        last_error=detail.last_error,
        payload_size=detail.payload_size,
        payload_preview=detail.payload_preview,
        payload_truncated=detail.payload_truncated,
    )


@app.post(
    "/integrations/lis/outbox/requeue/{event_id}",
    response_model=RequeueDeadLetterResponse,
)
def requeue_lis_outbox_dead_letter(
    event_id: str,
    payload: RequeueDeadLetterRequest,
    x_ops_key: str | None = Header(default=None, alias="X-Ops-Key"),
    x_ops_role: str | None = Header(default=None, alias="X-Ops-Role"),
    x_ops_actor: str | None = Header(default=None, alias="X-Ops-Actor"),
) -> RequeueDeadLetterResponse:
    _authorize_sensitive_outbox_operation(
        actor=payload.actor,
        x_ops_key=x_ops_key,
        x_ops_role=x_ops_role,
        x_ops_actor=x_ops_actor,
    )

    try:
        requeued = requeue_dead_letter_outbox_use_case.execute(
            event_id=event_id,
            actor=payload.actor,
            reason=payload.reason,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not requeued:
        raise HTTPException(status_code=404, detail="dead-letter event not found")

    return RequeueDeadLetterResponse(event_id=event_id, requeued=True)


@app.post(
    "/integrations/lis/outbox/requeue-batch",
    response_model=RequeueDeadLetterBatchResponse,
)
def requeue_lis_outbox_dead_letter_batch(
    payload: RequeueDeadLetterBatchRequest,
    x_ops_key: str | None = Header(default=None, alias="X-Ops-Key"),
    x_ops_role: str | None = Header(default=None, alias="X-Ops-Role"),
    x_ops_actor: str | None = Header(default=None, alias="X-Ops-Actor"),
) -> RequeueDeadLetterBatchResponse:
    _authorize_sensitive_outbox_operation(
        actor=payload.actor,
        x_ops_key=x_ops_key,
        x_ops_role=x_ops_role,
        x_ops_actor=x_ops_actor,
    )

    if payload.limit > OUTBOX_REQUEUE_BATCH_HARD_LIMIT:
        raise HTTPException(
            status_code=400,
            detail=(
                f"limit exceeds configured hard cap ({OUTBOX_REQUEUE_BATCH_HARD_LIMIT})"
            ),
        )

    result = requeue_dead_letter_outbox_batch_use_case.execute(
        profile_id=payload.profile_id,
        limit=payload.limit,
        actor=payload.actor,
        reason=payload.reason,
    )
    return RequeueDeadLetterBatchResponse(
        profile_id=result.profile_id,
        limit=result.limit,
        requeued=result.requeued,
    )


@app.get(
    "/integrations/lis/outbox/audit",
    response_model=list[OutboxAuditActionResponse],
)
def list_lis_outbox_audit(limit: int = 100) -> list[OutboxAuditActionResponse]:
    actions = list_outbox_audit_actions_use_case.execute(limit=limit)
    return [
        OutboxAuditActionResponse(
            action_id=item.action_id,
            action=item.action,
            actor=item.actor,
            reason=item.reason,
            event_id=item.event_id,
            profile_id=item.profile_id,
            affected_count=item.affected_count,
            created_at=item.created_at,
        )
        for item in actions
    ]
