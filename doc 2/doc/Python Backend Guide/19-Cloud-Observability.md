# Chapter 19 — Cloud and Observability

## What you'll learn
- Twelve-factor configuration with `pydantic-settings`
- Structured logging (stdlib `logging`, `structlog`), request IDs, redaction
- Metrics with Prometheus: counters, gauges, histograms, RED/USE
- Distributed tracing with OpenTelemetry
- Health checks: liveness vs readiness
- Background jobs and message queues: Celery, RQ, Arq, Kafka consumers
- Using cloud services from Python: boto3 (S3, SQS), presigned URLs, serverless
- Feature flags and graceful degradation

> General cloud concepts (IaaS/PaaS/SaaS, regions, autoscaling, managed services) are language-neutral and covered in
> the Java guide's *Chapter 17 Cloud Computing* PDFs and the HLD guide. This chapter covers what you write **in Python**.

---

## 1. Configuration (twelve-factor)

Configuration that changes between environments (database URL, API keys, feature flags) comes from
**environment variables**, never from code.

```python
# config.py
from functools import cache
from pydantic import Field, PostgresDsn, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="ORDERS_", extra="ignore")

    env: str = "dev"
    database_url: PostgresDsn
    db_pool_size: int = Field(10, ge=1, le=100)
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: SecretStr                      # printed as '**********' in logs and repr
    payments_url: str
    request_timeout_s: float = 5.0
    log_level: str = "INFO"

@cache
def get_settings() -> Settings:
    return Settings()                          # validated once at startup; bad config = fail fast
```

```bash
export ORDERS_DATABASE_URL=postgresql://app:pw@db:5432/orders
export ORDERS_JWT_SECRET=$(python -c "import secrets; print(secrets.token_urlsafe(32))")
export ORDERS_PAYMENTS_URL=https://payments.internal
```

- Missing or invalid values crash at startup with a clear error, not at 3 AM on the first request that needs them.
- Use `settings.jwt_secret.get_secret_value()` to read secrets.
- In Kubernetes, settings come from ConfigMaps and Secrets; on AWS from Parameter Store / Secrets Manager.

---

## 2. Logging

### Standard library logging

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger(__name__)      # one logger per module, named after it

log.info("order created id=%s user=%s", 7, 42)   # lazy formatting: args are only formatted if logged
try:
    1 / 0
except ZeroDivisionError:
    log.exception("failed to compute ratio")      # ERROR level + full traceback
```

Levels: `DEBUG` < `INFO` < `WARNING` < `ERROR` < `CRITICAL`. Production usually runs at `INFO`.

### Structured (JSON) logs

Log aggregators (ELK, Loki, Datadog, CloudWatch) search fields, not prose. Log **events with key-value fields**:

```python
# pip install structlog
import logging
import structlog

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,          # include request-scoped fields
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
)
log = structlog.get_logger()

log.info("order_created", order_id=7, user_id=42, total_cents=1999)
# {"order_id": 7, "user_id": 42, "total_cents": 1999, "event": "order_created", "level": "info", "timestamp": "2026-12-06T..."}
```

### Request IDs on every log line

```python
import uuid
import structlog
from fastapi import FastAPI, Request

app = FastAPI()

@app.middleware("http")
async def bind_request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request_id, path=request.url.path)
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response
```

`contextvars` work correctly with asyncio: each request's task sees its own values. Pass the request ID to
downstream services in headers so you can follow one request across services.

### Logging rules

- Log at boundaries: incoming request (once), outgoing calls that fail, business events, errors.
- Never log passwords, tokens, full card numbers, or personal data. Add a redaction processor.
- Don't log inside tight loops. Use metrics for counts.
- Log to **stdout**; let the platform ship logs. Don't write log files inside containers.

---

## 3. Metrics with Prometheus

Metrics are numbers over time: cheap to store, perfect for dashboards and alerts.

| Type | Meaning | Example |
|---|---|---|
| **Counter** | only goes up | `http_requests_total{route, status}` |
| **Gauge** | goes up and down | `queue_depth`, `active_websockets` |
| **Histogram** | distribution in buckets → percentiles | `http_request_duration_seconds` |

```python
# pip install prometheus-client
import time
from fastapi import FastAPI, Request, Response
from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST

REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "route", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Request latency", ["route"],
                    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5))
IN_FLIGHT = Gauge("http_requests_in_flight", "Requests being served")

app = FastAPI()

@app.middleware("http")
async def metrics(request: Request, call_next):
    route = request.scope.get("route")
    path = getattr(route, "path", "unmatched")          # "/orders/{id}", NOT "/orders/123"
    IN_FLIGHT.inc()
    start = time.perf_counter()
    try:
        response = await call_next(request)
    finally:
        IN_FLIGHT.dec()
    LATENCY.labels(path).observe(time.perf_counter() - start)
    REQUESTS.labels(request.method, path, str(response.status_code)).inc()
    return response

@app.get("/metrics")
def metrics_endpoint():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
```

⚠️ **Label cardinality**: never use user IDs, raw URLs, or emails as labels; each unique value creates a new time series and can take down Prometheus.

With multiple Gunicorn/Uvicorn workers, each process has its own counters; use `prometheus_client`'s multiprocess mode, or a library like `prometheus-fastapi-instrumentator`.

### What to measure

- **RED** (for services): **R**ate (requests/s), **E**rrors (error rate), **D**uration (p50/p95/p99 latency).
- **USE** (for resources): **U**tilization, **S**aturation (queue length), **E**rrors.
- Business metrics: orders/min, payment failures, signups.
- **SLOs**: "99.9% of requests under 300 ms over 30 days". Alert on burning error budget, not every spike.

Why percentiles? An **average** of 100 ms can hide 5% of users waiting 3 s. Watch **p99**.

---

## 4. Distributed tracing with OpenTelemetry

A **trace** follows one request across services. It's made of **spans** (timed operations: an HTTP handler,
a DB query, an outgoing call) with parent/child relationships. You see *where* the time went.

```
POST /checkout ──────────────────────────────── 420 ms
  ├─ SELECT cart ──── 12 ms
  ├─ POST payments-service/charge ───────── 350 ms
  │     └─ (payments) INSERT txn ── 8 ms
  └─ redis SET ── 1 ms
```

```bash
pip install opentelemetry-distro opentelemetry-exporter-otlp
opentelemetry-bootstrap -a install       # installs instrumentations for detected libraries (FastAPI, httpx, SQLAlchemy, redis...)
OTEL_SERVICE_NAME=orders OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317 \
  opentelemetry-instrument uvicorn orders.main:app
```

Zero code changes for the basics. Add custom spans for important work:

```python
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

async def calculate_fees(order):
    with tracer.start_as_current_span("calculate_fees") as span:
        span.set_attribute("order.id", order.id)
        ...
```

Trace context travels between services in the W3C `traceparent` header (instrumented HTTP clients add it
automatically). Backends: Jaeger, Grafana Tempo, Honeycomb, Datadog, AWS X-Ray.

**The three pillars together:** metrics tell you *something* is wrong, traces tell you *where*, logs (with the
trace ID) tell you *why*.

---

## 5. Health checks

```python
from fastapi import FastAPI, Response, status

app = FastAPI()
app.state.shutting_down = False

@app.get("/healthz")                     # liveness: is the process alive? (no dependency checks!)
async def liveness():
    return {"status": "ok"}

@app.get("/readyz")                      # readiness: can it serve traffic right now?
async def readiness(response: Response):
    checks = {}
    try:
        async with app.state.sessionmaker() as s:
            await s.execute(text("SELECT 1"))
        checks["db"] = "ok"
    except Exception:
        checks["db"] = "fail"
    if app.state.shutting_down or "fail" in checks.values():
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return checks
```

- **Liveness** failing → the orchestrator **restarts** the container. Never include DB checks here, or a database
  blip restarts every pod at once.
- **Readiness** failing → the load balancer **stops sending traffic** but doesn't restart. During shutdown, fail
  readiness first, wait a few seconds, then stop.
- **Startup probes** give slow-starting apps (loading ML models) time before liveness checks begin.

---

## 6. Background jobs and queues

Work that shouldn't block the HTTP response (emails, reports, image processing, webhooks) goes to a **queue**
and is done by **workers**.

| Tool | Broker | Style |
|---|---|---|
| **Celery** | RabbitMQ / Redis | most popular, feature-rich (retries, schedules, chains), sync workers |
| **RQ** | Redis | simple |
| **Arq** / **SAQ** / **Taskiq** | Redis | asyncio-native |
| **Dramatiq** | RabbitMQ / Redis | simpler Celery alternative |
| Kafka consumer (`aiokafka`, `confluent-kafka`) | Kafka | event streams, high throughput, replay |
| AWS SQS (`boto3`) | SQS | managed queue |

### Celery

```python
# tasks.py
from celery import Celery

app = Celery("orders", broker="redis://localhost:6379/0", backend="redis://localhost:6379/1")
app.conf.task_acks_late = True              # ack after the task finishes: crash → task is redelivered
app.conf.worker_prefetch_multiplier = 1

@app.task(bind=True, autoretry_for=(ConnectionError,), retry_backoff=True, retry_jitter=True, max_retries=5)
def send_receipt(self, order_id: int) -> None:
    ...                                     # must be idempotent: it may run more than once

# producer (in your API):
# send_receipt.delay(order_id=7)
# run a worker:  celery -A tasks worker --concurrency=8 --loglevel=info
# schedules:     celery -A tasks beat
```

### Rules for reliable jobs

- **Idempotent** tasks (at-least-once delivery means duplicates happen): check "already sent?" before sending.
- Pass **IDs**, not big objects; load fresh data in the task.
- Retries with backoff; a **dead-letter queue** for tasks that keep failing.
- Time limits on tasks.
- Enqueue **after** the DB transaction commits (or use the outbox pattern, Chapter 17), so a worker never looks for an order that doesn't exist yet.

### Kafka consumer (asyncio)

```python
import asyncio
import json
from aiokafka import AIOKafkaConsumer

async def consume():
    consumer = AIOKafkaConsumer(
        "orders.created", bootstrap_servers="kafka:9092",
        group_id="billing", enable_auto_commit=False, auto_offset_reset="earliest",
    )
    await consumer.start()
    try:
        async for msg in consumer:
            event = json.loads(msg.value)
            await handle(event)               # idempotent processing
            await consumer.commit()           # commit offset only after success
    finally:
        await consumer.stop()
```

Consumers in the same **group** split partitions between them; ordering is guaranteed only within a partition
(so key messages by `order_id` to keep one order's events in order).

---

## 7. Cloud services from Python (AWS example)

```python
import boto3

s3 = boto3.client("s3")                       # credentials from env vars / IAM role, never hard-coded
s3.upload_file("report.csv", "my-bucket", "reports/2026/12/report.csv")

# Let clients upload directly to S3 without passing big files through your API:
url = s3.generate_presigned_url(
    "put_object",
    Params={"Bucket": "my-bucket", "Key": "uploads/abc.jpg", "ContentType": "image/jpeg"},
    ExpiresIn=300,
)

sqs = boto3.client("sqs")
sqs.send_message(QueueUrl=QUEUE_URL, MessageBody='{"order_id": 7}')
resp = sqs.receive_message(QueueUrl=QUEUE_URL, MaxNumberOfMessages=10, WaitTimeSeconds=20)  # long polling
```

- `boto3` is synchronous; in async apps use `aioboto3` or `asyncio.to_thread`.
- Use **IAM roles** (on EC2/ECS/EKS/Lambda) instead of access keys.
- GCP: `google-cloud-storage`, `google-cloud-pubsub`. Azure: `azure-storage-blob`, `azure-servicebus`.

### Serverless (AWS Lambda)

```python
import json

def handler(event, context):
    body = json.loads(event.get("body") or "{}")
    return {"statusCode": 200, "body": json.dumps({"hello": body.get("name", "world")})}
```

FastAPI apps can run on Lambda via the `mangum` adapter. Watch for cold starts (keep packages small, initialize
clients outside the handler so they're reused) and DB connection limits (use RDS Proxy).

---

## 8. Feature flags and graceful degradation

- **Feature flags** (LaunchDarkly, Unleash, Flagsmith, or a simple DB table) let you deploy code turned off,
  enable it for 1% of users, and turn it off instantly without a redeploy.
- **Graceful degradation**: if recommendations are down, show the page without them. Timeouts + fallbacks + circuit breakers (Chapter 21).
- **Kill switches** for expensive features during incidents.

---

## Common mistakes

- Secrets in code or Docker images.
- Unstructured logs that can't be searched; logging personal data.
- High-cardinality metric labels.
- DB checks in liveness probes.
- Background tasks that aren't idempotent, or are enqueued before the transaction commits.
- Average latency dashboards instead of percentiles.

---

## Practice

1. Add `pydantic-settings` config to your Todo API and make it fail fast when `DATABASE_URL` is missing.
2. Add structlog JSON logging with a request ID middleware; verify every log line in one request shares the ID.
3. Add Prometheus RED metrics and a `/metrics` endpoint; run Prometheus + Grafana with Docker and graph p95 latency.
4. Add OpenTelemetry auto-instrumentation and view a trace in Jaeger (`docker run -p 16686:16686 -p 4317:4317 jaegertracing/all-in-one`).
5. Move "send welcome email" to a Celery (or Arq) task with retries and make it idempotent.

---

## Interview check
- How do you manage configuration and secrets across environments?
- What makes logs useful in production? What is structured logging?
- Counter vs gauge vs histogram? Why p99 instead of average?
- What is distributed tracing and how does context propagate between services?
- Liveness vs readiness probes?
- How do you make background jobs reliable? Why must they be idempotent?
- How do you let users upload large files without sending them through your API?

<details>
<summary>Answers</summary>

**How do you manage configuration and secrets across environments?**
Twelve-factor style: configuration comes from environment variables, validated at startup into a typed settings object (pydantic-settings), with the same image deployed everywhere. Secrets come from a secret manager or Kubernetes Secrets, injected at runtime — never baked into code or images — with per-environment values and rotation.

**What makes logs useful in production? What is structured logging?**
Structured logging means each log line is a machine-parseable event (JSON) with consistent fields: timestamp, level, message, service, request/trace id, user id, durations, error type and stack. This lets the log platform filter and aggregate. Useful logs also log each error once, at the right level, without secrets or PII.

**Counter vs gauge vs histogram? Why p99 instead of average?**
Counter: only goes up (requests, errors) — query rates. Gauge: goes up and down (queue depth, memory, connections). Histogram: a distribution in buckets (latency, sizes), from which you compute percentiles. Averages hide the slow tail: p99 shows what the worst 1% of users experience, and that tail often triggers timeouts and retries.

**What is distributed tracing and how does context propagate between services?**
Tracing follows one request across services as a tree of timed spans, showing where time goes and what failed. Context propagates through headers (W3C `traceparent` with trace id + span id) that each service reads and forwards on outgoing calls and message metadata. OpenTelemetry instrumentation does this automatically.

**Liveness vs readiness probes?**
Liveness: "is the process stuck?" If it fails, the container is restarted, so keep it trivial and don't check dependencies. Readiness: "can it serve traffic now?" If it fails, the pod is removed from the load balancer (during startup, warm-up, shutdown, or a lost DB), but not restarted.

**How do you make background jobs reliable? Why must they be idempotent?**
Use a durable queue or broker with acknowledgements after processing, retries with backoff, a dead-letter queue, timeouts, visibility leases, and monitoring of queue lag. Delivery is at-least-once (crashes and retries cause re-runs), so jobs must be idempotent — dedupe by job id or use upserts — so running twice is harmless.

**How do you let users upload large files without sending them through your API?**
Issue a pre-signed URL (S3/GCS) from your API. The client uploads directly to object storage (multipart for big files), then notifies the API or an object-created event triggers processing. Your servers never carry the bytes, and the URL limits size, type, and expiry.

</details>
