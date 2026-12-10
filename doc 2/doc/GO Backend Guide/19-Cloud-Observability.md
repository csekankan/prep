# Chapter 19 — Cloud and Observability

## What you'll learn
- Cloud basics: IaaS, PaaS, serverless, containers, Kubernetes, explained simply
- The **12-factor** rules for cloud-friendly services
- **Observability**: structured logs, metrics, traces
- Health checks, readiness, graceful shutdown in Kubernetes
- Object storage, queues, managed databases
- Serverless Go (AWS Lambda)

---

## 1. The cloud in plain words

"The cloud" = renting computers and managed services from a provider (AWS, Google Cloud, Azure) instead of owning servers.

| Model | You manage | Provider manages | Example |
|---|---|---|---|
| **IaaS** | OS, runtime, app | hardware, network | AWS EC2 virtual machines |
| **PaaS** | your app | servers, OS, scaling | Google Cloud Run, Heroku |
| **Serverless functions** | your function | everything else; you pay per call | AWS Lambda |
| **Managed services** | your data/config | the software itself | RDS (Postgres), S3 (files), SQS (queues) |

**Containers** (Chapter 20) package your app with everything it needs. **Kubernetes** runs many containers across many
machines: restarting crashed ones, scaling up and down, rolling out new versions.

---

## 2. The 12-factor app (the important rules)

1. **Config in environment variables**, not in code.
2. **Stateless processes**: don't keep sessions or uploads on the local disk or in memory. Use Redis, a database, or S3.
   Any copy of the service must be able to handle any request.
3. **Logs to stdout**: the platform collects them.
4. **Fast startup and graceful shutdown**: handle `SIGTERM` (Chapter 10).
5. **Backing services as attached resources**: the DB/queue is just a URL in config.
6. **Same build everywhere**: one image promoted from staging to production.

Go fits this well: a single small binary that starts in milliseconds.

---

## 3. Observability: understanding a running system

When something breaks at 3 AM you need to answer "what is happening and why?" Three signals:

| Signal | Answers | Example |
|---|---|---|
| **Logs** | what happened to *this* request? | `order 123 payment failed: card declined` |
| **Metrics** | how is the system doing *overall*? | requests/sec, error rate, p99 latency, memory |
| **Traces** | where did time go *across services*? | API 120ms → orders 20ms → payments 95ms |

### Structured logging with `log/slog`

Structured logs are key-value pairs (usually JSON), so they can be searched and filtered ("all errors for user 42").

```go
package main

import (
	"log/slog"
	"os"
)

func main() {
	logger := slog.New(slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{Level: slog.LevelInfo}))
	slog.SetDefault(logger)

	slog.Info("order placed", "order_id", 123, "user_id", "u-42", "amount", 49900)
	slog.Error("payment failed", "order_id", 124, "err", "card declined")

	reqLog := logger.With("request_id", "abc-123") // attach fields to every line from this request
	reqLog.Info("fetching user")
}
```

Output:

```json
{"time":"2026-12-06T10:00:00Z","level":"INFO","msg":"order placed","order_id":123,"user_id":"u-42","amount":49900}
{"time":"2026-12-06T10:00:00Z","level":"ERROR","msg":"payment failed","order_id":124,"err":"card declined"}
{"time":"2026-12-06T10:00:00Z","level":"INFO","msg":"fetching user","request_id":"abc-123"}
```

Logging rules:
- Include a **request ID** in every log line (middleware adds it to the context).
- Levels: DEBUG (development), INFO (important events), WARN (unexpected but handled), ERROR (needs attention).
- Never log secrets or personal data (Chapter 14).
- Don't log every successful request at high traffic; use metrics for that.

### Metrics with Prometheus

**Prometheus** periodically scrapes a `/metrics` endpoint from your service. The main metric types:
- **Counter**: only goes up (total requests, total errors).
- **Gauge**: goes up and down (active connections, queue length).
- **Histogram**: distribution of values (request durations), from which you get percentiles.

```go
import (
	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promauto"
	"github.com/prometheus/client_golang/prometheus/promhttp"
)

var (
	httpRequests = promauto.NewCounterVec(prometheus.CounterOpts{
		Name: "http_requests_total", Help: "HTTP requests",
	}, []string{"route", "status"})

	httpDuration = promauto.NewHistogramVec(prometheus.HistogramOpts{
		Name: "http_request_duration_seconds", Help: "Request latency",
		Buckets: prometheus.DefBuckets,
	}, []string{"route"})
)

func metricsMiddleware(route string, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		rec := &statusRecorder{ResponseWriter: w, status: 200}
		next.ServeHTTP(rec, r)
		httpDuration.WithLabelValues(route).Observe(time.Since(start).Seconds())
		httpRequests.WithLabelValues(route, strconv.Itoa(rec.status)).Inc()
	})
}

// mux.Handle("GET /metrics", promhttp.Handler())
```

The Go client also exports runtime metrics automatically: goroutines, memory, GC pauses.

**What to measure (the "RED" method for every service):** **R**ate (requests/sec), **E**rrors (failed requests/sec),
**D**uration (latency percentiles).

**Percentiles:** p50 = the median request; p99 = 99% of requests are faster than this. Averages hide slow requests,
so alert on p99.

⚠️ Never use unbounded values (user IDs, full URLs) as metric labels; each unique value creates a new time series and
can overload Prometheus.

### Distributed tracing with OpenTelemetry

A **trace** follows one request through many services. Each step is a **span** with a start time, duration and
attributes. A trace ID travels between services in HTTP headers (`traceparent`).

```go
import "go.opentelemetry.io/otel"

var tracer = otel.Tracer("orders")

func (s *Service) Place(ctx context.Context, o Order) error {
	ctx, span := tracer.Start(ctx, "Service.Place")
	defer span.End()

	if err := s.repo.Create(ctx, &o); err != nil { // pass ctx so child spans connect
		span.RecordError(err)
		return err
	}
	return nil
}
```

Use the instrumentation packages (`otelhttp` for HTTP servers/clients, plus database and gRPC integrations) so most
spans are created automatically. Traces are viewed in Jaeger, Grafana Tempo, Honeycomb, Datadog, etc.

---

## 4. Health checks and Kubernetes probes

```go
mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
	w.WriteHeader(http.StatusOK) // liveness: "the process is alive"
})

mux.HandleFunc("GET /readyz", func(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), time.Second)
	defer cancel()
	if err := db.PingContext(ctx); err != nil { // readiness: "I can serve traffic"
		http.Error(w, "db unavailable", http.StatusServiceUnavailable)
		return
	}
	w.WriteHeader(http.StatusOK)
})
```

- **Liveness** failing → Kubernetes **restarts** the container. Keep it simple (don't check the DB here, or a DB outage restarts every pod).
- **Readiness** failing → Kubernetes stops **sending traffic** to that pod until it recovers.

Graceful shutdown in Kubernetes: on `SIGTERM`, mark readiness as failing, wait a few seconds so the load balancer
notices, then `srv.Shutdown(ctx)`.

```yaml
# Kubernetes Deployment excerpt
containers:
  - name: api
    image: registry.example.com/shop-api:1.4.2
    ports: [{ containerPort: 8080 }]
    env:
      - { name: DATABASE_URL, valueFrom: { secretKeyRef: { name: db, key: url } } }
      - { name: GOMEMLIMIT, value: "450MiB" }
    resources:
      requests: { cpu: "250m", memory: "256Mi" }
      limits:   { cpu: "1",    memory: "512Mi" }
    livenessProbe:  { httpGet: { path: /healthz, port: 8080 }, periodSeconds: 10 }
    readinessProbe: { httpGet: { path: /readyz,  port: 8080 }, periodSeconds: 5 }
```

Scaling: the **Horizontal Pod Autoscaler** adds or removes pods based on CPU or custom metrics. This only works if
the service is **stateless**.

---

## 5. Common cloud building blocks from Go

### Object storage (S3)

Store files (uploads, reports, backups) in object storage, not on the server's disk.

```go
import (
	"github.com/aws/aws-sdk-go-v2/config"
	"github.com/aws/aws-sdk-go-v2/service/s3"
)

cfg, _ := config.LoadDefaultConfig(ctx) // credentials from the environment / IAM role, never hard-coded
client := s3.NewFromConfig(cfg)
_, err := client.PutObject(ctx, &s3.PutObjectInput{
	Bucket: aws.String("shop-invoices"),
	Key:    aws.String("2026/12/inv-123.pdf"),
	Body:   file, // an io.Reader: streamed (Chapter 07)
})
```

**Pre-signed URLs** let browsers upload or download directly to S3 for a limited time; your server never handles the bytes.

### Queues (SQS, Pub/Sub, RabbitMQ)

Move slow work (emails, video processing, reports) out of the request path: the API puts a message on a queue and
returns immediately; worker processes consume and process it, with retries and a **dead-letter queue** for messages
that keep failing.

### Managed databases and caches

RDS / Cloud SQL (Postgres), ElastiCache / Memorystore (Redis). The provider handles backups, patching and failover.

---

## 6. Serverless Go (AWS Lambda)

```go
package main

import (
	"context"

	"github.com/aws/aws-lambda-go/lambda"
)

type Request struct {
	Name string `json:"name"`
}

type Response struct {
	Message string `json:"message"`
}

func handler(ctx context.Context, req Request) (Response, error) {
	return Response{Message: "Hello " + req.Name}, nil
}

func main() { lambda.Start(handler) }
```

Build for Lambda: `GOOS=linux GOARCH=arm64 CGO_ENABLED=0 go build -o bootstrap .` and deploy the `bootstrap` binary
(runtime `provided.al2023`). Go's fast startup gives low cold-start latency.

Serverless is good for spiky or event-driven workloads (file uploaded → resize image). It's less ideal for
long-lived connections (WebSockets) or steady high traffic, where containers are often cheaper.

---

## 7. Alerts and on-call basics

- Alert on **symptoms users feel** (error rate > 1%, p99 > 500 ms), not on every CPU spike.
- **SLO** (service level objective): e.g. "99.9% of requests succeed in under 300 ms over 30 days". The remaining 0.1% is your **error budget**.
- Every alert needs a **runbook**: what it means and what to check first.
- Dashboards: RED metrics per service, plus saturation (CPU, memory, DB pool usage, queue depth).

---

## Practice

1. Add `slog` JSON logging with a request-ID middleware to your books API.
2. Add Prometheus metrics (request count, latency histogram, in-flight requests gauge) and view `/metrics`.
3. Add `/healthz` and `/readyz` endpoints; make readiness fail while shutting down.
4. Run Prometheus and Grafana with Docker Compose and graph your p99 latency.
5. Write a Lambda function that receives an S3 "object created" event and logs the file name and size.

---

## Interview check
- IaaS vs PaaS vs serverless?
- What does "stateless" mean, and why is it required for horizontal scaling?
- Logs vs metrics vs traces: what is each best for?
- Why alert on p99 instead of the average?
- Liveness vs readiness probes?
- How do you handle graceful shutdown in Kubernetes?
- Why use a queue between an API and slow work?
