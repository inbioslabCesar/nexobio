# Solid Python Starter

Proyecto base en Python con arquitectura limpia y enfoque SOLID.

## Uso como plantilla

Este repositorio ya esta listo para clonarse y reutilizarse como base de nuevos proyectos.

### Setup rapido en una maquina nueva (Windows)

```powershell
git clone <TU_REPO>
cd timereal
"C:\Users\inbio\AppData\Local\Programs\Python\Python312\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .[dev]
Copy-Item .env.example .env
.\.venv\Scripts\pre-commit.exe install
```

### Crear proyecto nuevo en 1 comando

Desde este repositorio puedes generar otro proyecto base asi:

```powershell
.\scripts\bootstrap-new-project.ps1 -ProjectName mi-nuevo-proyecto -DestinationRoot "C:\laragon\www"
```

Si ya tienes repo nuevo en GitHub y quieres dejarlo conectado y subirlo en un paso:

```powershell
.\scripts\bootstrap-new-project.ps1 -ProjectName mi-nuevo-proyecto -DestinationRoot "C:\laragon\www" -NewRepoUrl "https://github.com/tu-org/tu-repo.git" -PushToNewRemote
```

### Comandos de calidad

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check src tests
.\.venv\Scripts\python.exe -m mypy src
```

## Estructura

```text
src/app/
  domain/          # Entidades y contratos (abstracciones)
  application/     # Casos de uso
  infrastructure/  # Implementaciones concretas (repos, servicios)
  interfaces/      # Adaptadores de entrada/salida (HTTP)
  main.py          # Punto de entrada
```

## Principios SOLID aplicados

1. S (Single Responsibility): cada clase tiene una responsabilidad concreta.
2. O (Open/Closed): los casos de uso trabajan contra interfaces y aceptan nuevas implementaciones.
3. L (Liskov Substitution): cualquier implementación de repositorio se puede intercambiar sin romper reglas.
4. I (Interface Segregation): interfaces pequeñas (`TaskRepository`, `IdGenerator`).
5. D (Dependency Inversion): `CreateTaskUseCase` depende de abstracciones, no de clases concretas.

## Levantar proyecto

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --app-dir src
```

## Gateway HL7/MLLP (intermediario de laboratorio)

El backend ahora incluye un gateway de integracion HL7 v2.x por MLLP pensado para equipos de laboratorio y perfiles configurables por instrumento.

Variables de entorno principales:

1. `MLLP_ENABLED=true` para levantar el listener MLLP junto con la API.
2. `MLLP_HOST=0.0.0.0` host de escucha.
3. `MLLP_PORT=6661` puerto de escucha.
4. `MLLP_READ_TIMEOUT_SECONDS=10` timeout de lectura por frame.
5. `MLLP_MAX_PAYLOAD_BYTES=4194304` limite de frame para proteger memoria.
6. `MLLP_CHARSET=utf-8` codificacion de transporte.
7. `DATABASE_URL=postgresql://user:pass@host:5432/dbname` activa persistencia real en PostgreSQL.
8. `DB_POOL_MAX_SIZE=10` controla el tamano maximo del pool de conexiones.
9. `OUTBOX_TRANSPORT=none|http|profile` define el conector saliente para despacho.
10. `OUTBOX_HTTP_URL=http://...` endpoint destino para despacho HTTP (si aplica).
11. `OUTBOX_MAX_ACK_BYTES=1048576` limite de ACK esperado al despachar por MLLP.
12. `OUTBOX_DISPATCH_INTERVAL_SECONDS=0` loop en background (0 para solo despacho manual).
13. `OUTBOX_MAX_ATTEMPTS=5` y `OUTBOX_RETRY_BASE_SECONDS=2` para reintentos con backoff exponencial.
14. `METRICS_PROFILE_LABEL_MAX=20` limite de series por `profile_id` para metricas etiquetadas.
15. `METRICS_DISPATCH_LATENCY_BUCKETS_MS=5,10,25,...` buckets en ms para histograma Prometheus de latencia.
16. `OUTBOX_REQUEUE_BATCH_HARD_LIMIT=200` limite duro para requeue por lote.
17. `OUTBOX_OPS_API_KEY=<clave>` habilita autorizacion para operaciones sensibles de requeue.
18. `OUTBOX_OPS_ALLOWED_ROLES=admin,supervisor` define roles permitidos.

Endpoints operativos:

1. `GET /integrations/lis/health` estado del gateway y conteos.
2. `GET /integrations/lis/metrics` metricas operativas (inbound, retries, DLQ, latencia dispatch).
3. `GET /integrations/lis/alerts` proxy de alertas activas/suprimidas desde Alertmanager.
4. `GET /integrations/lis/messages?limit=50` trazas recientes recibidas.
5. `POST /integrations/lis/profiles` alta/actualizacion de perfiles por equipo.
6. `POST /integrations/lis/outbox/dispatch` dispara un lote manual de despacho outbox.
7. `GET /integrations/lis/outbox/dead-letter?limit=50` lista eventos en DLQ.
8. `POST /integrations/lis/outbox/requeue/{event_id}` reencola manualmente un evento dead-letter.
9. `GET /integrations/lis/outbox/dead-letter/{event_id}?payload_max_chars=2000` inspecciona detalle con preview truncado.
10. `POST /integrations/lis/outbox/requeue-batch` reencola por lote (global o filtrado por `profile_id`).
11. `GET /integrations/lis/outbox/audit?limit=100` historial de acciones operativas de requeue.
12. `GET /metrics` endpoint de scrape Prometheus (formato exposition `0.0.4`).

Campos operativos para requeue:

1. `actor` (obligatorio) para registrar quien ejecuta la accion.
2. `reason` (opcional) para registrar por que se hizo requeue.

Headers de autorizacion (cuando `OUTBOX_OPS_API_KEY` esta configurado):

1. `X-Ops-Key`: debe coincidir con `OUTBOX_OPS_API_KEY`.
2. `X-Ops-Role`: debe estar en `OUTBOX_OPS_ALLOWED_ROLES`.
3. `X-Ops-Actor`: debe coincidir exactamente con `actor` del payload.

Observabilidad HTTP:

1. Puedes enviar `X-Correlation-ID` por request para trazabilidad extremo a extremo.
2. Si no lo envias, el backend genera uno y lo devuelve en la respuesta.
3. Prometheus puede scrapear `GET /metrics` para dashboards y alertas.
4. Si hay mas perfiles que `METRICS_PROFILE_LABEL_MAX`, el exceso se agrega al bucket `profile_id="__other__"`.
5. La latencia de dispatch tambien se expone como histograma (`lis_dispatch_latency_ms_bucket/sum/count`).
6. Los outcomes de dispatch se exponen por transporte en `lis_dispatch_total{transport,outcome}`.

Reglas de alerta Prometheus:

1. Archivo recomendado: `monitoring/prometheus-alerts.yml`.
2. Incluye alertas base para:
  - DLQ detectado (`LisGatewayDispatchDeadLetterSpike`).
  - tasa de retry alta por transporte (`LisGatewayDispatchRetryRateHigh`).
  - latencia p95 alta de dispatch (`LisGatewayDispatchLatencyP95High`).
  - ausencia de actividad de dispatch (`LisGatewayNoDispatchActivity`).
3. Ajusta umbrales (`0.25`, `800ms`, ventanas `5m/10m/30m`) segun tu volumen real.
4. Carga el archivo en Prometheus via `rule_files` y reinicia/reload de configuracion.
5. Config de scrape local incluida en `monitoring/prometheus.yml` (job `lis-gateway` -> `api:8000/metrics`).
6. Alertmanager base incluido en `monitoring/alertmanager.yml`.

Levantar stack con monitoreo en local:

```powershell
docker compose --profile monitoring up --build
```

Levantar stack de produccion con monitoreo:

```powershell
docker compose -f docker-compose.prod.yml --profile monitoring up --build -d
```

URLs utiles:

1. API: `http://127.0.0.1:8000`
2. Prometheus UI: `http://127.0.0.1:9090`
3. Alertmanager UI: `http://127.0.0.1:9093`

Notas de Alertmanager:

1. La configuracion base usa receiver `default` sin destinos externos (modo seguro para local).
2. Para notificaciones reales agrega integraciones al receiver (`slack_configs`, `email_configs`, `webhook_configs`).
3. Incluye ruteo por severidad (`critical`, `warning`, `info`) con webhook de pruebas local en `alert-webhook:8080`.
4. El receptor de pruebas queda publicado en `http://127.0.0.1:19093` para inspeccion manual.
5. Puedes reemplazar esas URLs por tu canal real (Slack, correo, webhook interno).
6. Plantillas de mensaje versionadas en `monitoring/alertmanager-templates.tmpl`.

Prueba manual end-to-end de alertas:

1. Levanta monitoreo: `docker compose --profile monitoring up -d --no-deps prometheus alertmanager alert-webhook`.
2. Envia una alerta de prueba: `./scripts/send-test-alert.ps1 -Severity warning`.
3. Revisa webhook recibido: `docker logs solid-python-alert-webhook --tail 100`.
4. Verifica tambien en UI Alertmanager (`http://127.0.0.1:9093/#/alerts`).

Configuracion por perfil para salida (`POST /integrations/lis/profiles`):

1. `outbound_transport`: `none`, `http` o `mllp`.
2. `outbound_target`: URL HTTP o `host:port` para MLLP.
3. `outbound_timeout_seconds`: timeout por despacho.

Diseno del core:

1. Parser HL7 desacoplado por interfaz (`Hl7Parser`).
2. Constructor de ACK desacoplado (`AckBuilder`).
3. Repositorios por abstraccion para permitir cambio a DB real sin tocar casos de uso.
4. Servidor MLLP asincrono con limites de payload para evitar cuelgues.
5. Persistencia intercambiable (`memory` o `postgres`) sin cambios en casos de uso.
6. Patron outbox con estados `pending/retry/sent/dead_letter` para resiliencia y trazabilidad.
7. En modo `OUTBOX_TRANSPORT=profile`, cada mensaje se enruta por el `profile_id` asociado y puede despacharse por HTTP o MLLP segun perfil.

Config CORS (backend):

1. Define `CORS_ALLOWED_ORIGINS` en `.env` como lista separada por comas.
2. Ejemplo: `CORS_ALLOWED_ORIGINS=http://127.0.0.1:5173,http://localhost:5173`
3. Si no defines la variable, el backend permite por defecto `127.0.0.1` y `localhost` entre puertos `5173` y `5180` (rango comun de Vite al buscar puertos libres).

Simulacion HL7 para pruebas locales:

1. Mensaje unico por MLLP: `./scripts/send-test-hl7.ps1`
2. Lote de carga por MLLP: `./scripts/send-test-hl7-batch.ps1 -Count 200 -DelayMs 10 -ApiBaseUrl http://127.0.0.1:8000`
3. El script batch reporta throughput (msg/s), conteo de ACK (`AA/AE/AR`) y snapshot de `health/messages` al finalizar.

## Testing

```powershell
.\.venv\Scripts\Activate.ps1
pytest
```

## Levantar con Docker

```powershell
docker compose up --build
```

Modo produccion (sin reload y con imagen mas liviana):

```powershell
docker compose -f docker-compose.prod.yml up --build -d
```

Ver estado incluyendo health:

```powershell
docker compose -f docker-compose.prod.yml ps
```

Endpoints:

1. API: http://127.0.0.1:8000
2. Swagger: http://127.0.0.1:8000/docs

Para detener:

```powershell
docker compose down
```

Para detener modo produccion:

```powershell
docker compose -f docker-compose.prod.yml down
```

## Extras de productividad incluidos

1. Hooks de pre-commit en [.pre-commit-config.yaml](.pre-commit-config.yaml).
2. Tareas de VS Code en [.vscode/tasks.json](.vscode/tasks.json).
3. CI de GitHub Actions en [.github/workflows/ci.yml](.github/workflows/ci.yml).
4. Lock de dependencias reproducible en [requirements.lock](requirements.lock).
5. Contenedorizacion con [Dockerfile](Dockerfile), [docker-compose.yml](docker-compose.yml), [docker-compose.prod.yml](docker-compose.prod.yml) y [.dockerignore](.dockerignore).
6. Hardening de produccion: contenedor no-root + healthcheck + restart policy.

## Frontend base SOLID

Se agrego una base frontend en [frontend](frontend) con React + TypeScript + Vite y arquitectura por capas.

Comandos:

```powershell
cd frontend
npm install
npm run dev
```

URL local por defecto: http://127.0.0.1:5173

## Analyzer drivers

Each instrument profile names a `driver` that maps one analyzer dialect to a common result model
(`GET /integrations/lis/messages/{record_id}` returns it in `result`). Profiles are matched by
MSH-3 and MSH-4; the catch-all profile only applies when no specific one matches.

| Driver | Sends (MSH-3 / MSH-4) |
|---|---|
| `hemax53-hemax5` | B&E / HEMAX5 |
| `hemax53-ha5000` | Biotoo / HA-5000 |
| `hl7-generic` | any other HL7 2.3.1 sender |

To add another HL7 analyzer, add its field map in `src/app/infrastructure/drivers/registry.py` and
register a profile that uses it. Analyzers that speak ASTM, serial or DICOM are not supported yet:
they need a new transport and parser.

## Sending results to a LIS API

Set `OUTBOX_TRANSPORT=api` to send each patient run as brand-independent JSON.

| Variable | Meaning |
| --- | --- |
| `OUTBOX_API_URL` | Endpoint; `https` is required unless it is on this computer |
| `OUTBOX_API_KEY` | Sent in the `X-Lis-Key` header |
| `OUTBOX_DISPATCH_INTERVAL_SECONDS` | Must be above 0 to send automatically |
| `OUTBOX_HOLD_SECONDS` | Wait before retrying a held result (default 300) |

The destination answers `{"ok": true}` to confirm. `401`, `402` or `403` keep the result
on hold, `422` moves it to dead letter, and anything else is retried without limit.

The payload has no patient name or document. `muestra_valida` is true when the sample ID
is an order code: `9`, the order number in 8 digits and a Luhn check digit.

A run sent twice by the analyzer is stored and delivered once. `GET /integrations/lis/equipment`
lists the analyzers seen, one per model and network address, so give each a fixed IP.
