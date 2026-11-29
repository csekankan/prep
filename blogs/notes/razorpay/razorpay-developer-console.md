# The Making of Developer-Console — Explained

> **Source:** [The Making of Developer-Console](https://engineering.razorpay.com/the-making-of-developer-console-978018ce2aed) · Razorpay · Aug 31, 2023
> **Concept:** 11-developer-productivity
> **Related sources used:** none
> **Access notes:** Medium-hosted, fetched directly; images not captured, diagrams recreated from text. Some code blocks in the post were images, so this note restates their intent and provides equivalent pseudocode.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Razorpay is an API-first company. External developers (and merchants integrating via SDKs/servers) send a very high volume of API requests, across many product areas (orders, payments, refunds, settlements). Webhooks (callbacks Razorpay sends to your server) also generate lots of traffic.

📄 From the source: When an integration breaks, developers need to debug. The author argues it is much easier if developers can see *every* request they made to Razorpay plus the response Razorpay returned, in one place, with status codes and success/failure rates.

📄 From the source: Razorpay built a “Developer Console” logging dashboard to provide:
- Debugging/troubleshooting: inspect request/response history to distinguish server-side vs client/network issues.
- Support ticket reduction: create support tickets from the console, with the ticket auto-attaching rich request context (payment + merchant details) to reduce back-and-forth.
- Business insights: use log data to observe traffic volume and failure rates.

📄 From the source: The post is *not* a full “build from scratch” guide. It focuses on the logging infrastructure choices and challenges.

📄 From the source: The core idea is to collect logs at a single choke point: Razorpay’s API Gateway layer called **EDGE**. Every request hits EDGE first, EDGE forwards to upstream services, and the response flows back through EDGE to the client. If you capture request + response at the gateway, you avoid per-service log instrumentation.

📄 From the source: EDGE is built on **Kong OSS**. Kong supports custom plugins with lifecycle phases. Razorpay wrote a custom plugin that:
- Captures request URL, headers, body.
- Captures response headers and response body.
- Emits one consolidated JSON “log record” per request/response to a log file.

📄 From the source: Capturing response bodies is tricky on legacy Kong versions:
- Newer Kong can use `enable_buffering` (buffer in memory, then log in `log` phase).
- Legacy Kong had issues with `enable_buffering` for certain request types, so Razorpay used the `body_filter` phase to capture the response stream in chunks and concatenate it.

📄 From the source: Those logs land in container log files (typically under `/var/log/containers` in the pod/node environment). Next, Razorpay needed to forward those logs to a backend service.

📄 From the source: They used a log aggregator/forwarder that tails the files and forwards to a Kafka topic. Their chosen tool is **Fluent Bit**, run as a Kubernetes **DaemonSet** so there’s an agent on each node where EDGE pods run. Fluent Bit reads the log file path configured via a **ConfigMap** and outputs to Kafka using native Kafka output support.

📄 From the source: Once logs are in Kafka, the backend “micro-service” consumes and stores them.

📄 From the source: For storage, the key requirement is fast search across many fields (status codes, headers, routes, values inside request/response bodies). Razorpay evaluated search-oriented databases (Elasticsearch, MongoDB, Solr) and chose Elasticsearch (specifically **OpenSearch**, Amazon’s managed fork), because they need:
- Fast search (milliseconds) over recent data
- Horizontal scaling
- Full-text search + filtering
- Time-series/logging friendliness

📄 From the source: Retention requirement: show the last **7 days** of logs, around **~50 GB/day**.

📄 From the source: The blog proposes a log document structure roughly like:
- MerchantID
- Mode (“test”/“live”)
- RequestID
- Request (route id/name, method, header JSON, body JSON)
- Response (header JSON, body JSON)

📄 From the source: The desired search experience is “search anywhere”. Example: the blog shows an order create request with amount **₹885** and the requirement that searching for “885” (or “Mr. Lorem”) should find matching logs.

📄 From the source: They mapped “fixed schema” fields as **keyword** (exact match): merchant id, mode, request id, route id/name, method. For bodies/headers, they initially considered mapping as `object` with dynamic subfields, because the JSON schema varies across endpoints.

📄 From the source: That approach hit **mapping explosion**: dynamic mapping creates a field per JSON key path. With lots of diverse payloads, the number of fields can exceed index limits, causing OOM and blocking writes. Elasticsearch has a default limit of **2000 fields** per index; their index grew to **12000 fields**, causing failures.

📄 From the source: Their fix: flatten request/response JSON bodies into a string and store it as **text** (full-text indexed) instead of “object with dynamic fields”. This keeps “search anywhere in payload” (substring-like token search) while preventing field explosion. They note text fields are analyzed and aren’t great for complex aggregations, but their use case is mostly searching.

📄 From the source: With flattened storage, they need a parser:
- During ingestion: convert JSON structs to flattened string (the blog mentions `json.Marshal`).
- During retrieval: convert it back when rendering in the UI (the blog mentions `json.Unmarshal`).

📄 From the source: Because they only keep 7 days, they also built DB maintenance:
- Periodically create a new time-based index
- Periodically delete older indices
- Use an Elasticsearch/OpenSearch **alias** (for example, alias `logs`) so search queries don’t need to know concrete index names like `logs-2023-4-6`

📄 From the source: Maintenance is a Go job triggered by a scheduled Kubernetes cron (CronJob). It calls “create index”, “delete index”, and “update alias” APIs.

📄 From the source: Finally they build the dashboard:
- Dashboard calls a backend API which wraps OpenSearch search requests (written in Go)
- The search uses: time range filter, merchant_id, mode, and a query string
- Results are sorted by timestamp desc and paginated

📄 From the source: They add an optimization for ingestion: bulk insertions.
- Writing one log per OpenSearch request causes lots of network calls.
- They introduce a bulk ingestion worker implemented with Go **goroutines** + **channels**:
  - Accept logs quickly and enqueue into a channel
  - A worker batches messages until a count or timeout
  - Flush in one OpenSearch Bulk API request
  - This increases effective insertion rate by reducing round trips.

📄 From the source: The post closes by thanking the team and linking reference material (Kong, Fluent Bit, OpenSearch, Elasticsearch docs, and notes about Kong buffering issues).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Developer Console / Developer-Console | Razorpay’s external-facing dashboard that lets developers search and inspect their API request/response logs and related webhook events. |
| Log record | One structured “event” containing the request metadata and the response metadata captured at the gateway for a single API call. |
| EDGE | Razorpay’s API gateway layer (built on Kong OSS) that receives all external API requests first and routes them to internal upstream services. |
| API gateway | A reverse proxy layer in front of services that handles routing, auth, rate limiting, and (here) centralized logging/observability. |
| Upstream service | The internal Razorpay service that actually implements an API endpoint after EDGE forwards the request to it. |
| Kong OSS | Open-source API gateway built on NGINX + Lua, with a plugin system and request/response lifecycle phases. |
| Kong plugin | Custom code that runs inside Kong at specific phases (access, header_filter, body_filter, log) to inspect/modify traffic. |
| Kong phases | Hook points during request/response processing where plugins can run (rewrite/access before upstream, filters during response, log at end). |
| `enable_buffering` | Kong setting that buffers request/response bodies in memory, making full bodies available in later phases. |
| `body_filter` phase | Kong phase that streams response body chunks; can be used to capture/concatenate the response incrementally without full buffering. |
| PII | Personally Identifiable Information; data governance concern when logging request/response bodies. |
| Allowlist (headers) | Logging only a predefined set of “safe” headers rather than logging all headers. |
| Log forwarder / aggregator | Agent that reads log files and ships them elsewhere (here: to Kafka). |
| Fluent Bit | Lightweight log collector/forwarder used as a Kubernetes DaemonSet to tail container log files and output them to Kafka. |
| Kubernetes DaemonSet | Kubernetes controller that runs one pod per node (used so log collection runs on every node hosting EDGE pods). |
| ConfigMap | Kubernetes object for storing config; used to pass Fluent Bit input/output config (paths, brokers, topics). |
| Kafka | Distributed log/queue used here as a buffering layer between log collection (EDGE) and log ingestion (backend service). |
| Topic | Kafka stream where Fluent Bit publishes log messages and the microservice consumes them. |
| Consumer lag | When consumers fall behind producers in Kafka; relevant for log ingestion backpressure. |
| OpenSearch | Amazon-managed search engine compatible with Elasticsearch APIs; Razorpay uses it as “Elasticsearch” for log storage/search. |
| Elasticsearch index | A logical collection of documents and inverted indices; here, time-sliced log indices (daily) are used. |
| Inverted index | Search data structure mapping tokens → documents; why “text” fields enable fast substring-like search. |
| Mapping | Elasticsearch/OpenSearch schema describing field types (keyword/text/object) and how they are indexed. |
| `keyword` field | Mapping for exact-match fields (IDs, enums); not analyzed into tokens. |
| `text` field | Mapping for full-text search fields; analyzed into tokens; enables query-time text matching. |
| `object` field | Mapping for JSON objects; dynamic mapping may create subfields for nested keys. |
| Dynamic mapping | Automatic field creation based on incoming JSON keys; convenient but risky for unbounded schemas. |
| Mapping explosion | Uncontrolled growth of mapping fields due to dynamic keys, leading to OOM or “too many fields” write failures. |
| Field limit (2000) | Default Elasticsearch per-index total field limit; exceeding it blocks writes. |
| Flattening | Converting nested JSON objects into a single string (or a bounded schema) to avoid dynamic field creation. |
| Alias | A stable name that can point to one or more indices (e.g., `logs`) so queries don’t hardcode time-based index names. |
| Index rollover (time-based) | Creating new indices periodically (e.g., daily) to manage retention and performance. |
| Kubernetes CronJob | Scheduled job in Kubernetes; used to run periodic index creation/deletion and alias updates. |
| Bulk API / bulk insertion | OpenSearch/Elasticsearch API that ingests many documents per request, reducing network round trips. |
| Goroutine | Lightweight Go thread; used to run background batching/flush workers. |
| Channel | Go concurrency primitive (typed queue) for passing log records from API handlers to batching workers. |
| Query DSL / `query_string` | Elasticsearch search query format; `query_string` performs text queries over analyzed fields. |

## TL;DR (5 bullets max)

- **Capture at the gateway:** Razorpay logs request + response at **EDGE** (Kong) so every API call is captured consistently without per-service instrumentation.
- **Ship via log pipeline:** Logs go to files → **Fluent Bit DaemonSet** → **Kafka topic** → ingestion microservice.
- **Search-first storage:** Logs are stored in **OpenSearch (Elasticsearch APIs)** with mappings tuned for fast search over last **7 days (~50GB/day)**.
- **Avoid mapping explosion:** Dynamic `object` mapping for arbitrary JSON blew up to **12000 fields** (limit ~2000), so they **flattened payloads into `text`**.
- **Batch ingestion:** A Go channel + goroutine “bulk worker” flushes logs in batches to cut round trips and increase ingestion throughput.

## 1. Prerequisites — concepts you need first

### API gateways and why “log there” works
**What it is:** An API gateway is a reverse proxy that sits between clients and internal services, terminating connections and forwarding requests.
**Why it matters here:** If all traffic flows through the gateway, it’s the only place you need to instrument to see *all* requests/responses.
**How it works (tiny example):** Client calls `POST /v1/orders` → gateway routes to `orders-service` → service returns `200` → gateway returns it to client. A gateway plugin can capture both directions because it sees the full round trip.

### Kong plugin phases (access vs body_filter)
**What it is:** Kong runs plugins at multiple lifecycle phases while processing requests and responses.
**Why it matters here:** Request headers/body are easiest earlier (`access`), but response body capture may require streaming (`body_filter`) when buffering is unreliable.
**How it works (tiny example):** In `access`, store request body in `ctx`. In `body_filter`, append each response chunk to `ctx.buf`. In `log`, emit one JSON record built from `ctx`.

### Kubernetes DaemonSet vs CronJob (why both show up)
**What it is:** DaemonSet runs one pod per node; CronJob runs a scheduled job.
**Why it matters here:** You want Fluent Bit *everywhere logs exist* (DaemonSet), and index maintenance *periodically* (CronJob).
**How it works (tiny example):** DaemonSet `fluent-bit` tails `/var/log/containers/*.log` on each node. CronJob `logs-index-maintainer` runs daily to create tomorrow’s index and delete old ones.

### Kafka as a buffer between “collect” and “ingest”
**What it is:** Kafka is an append-only distributed log where producers publish messages and consumers read them.
**Why it matters here:** Log volume spikes; Kafka absorbs bursts and lets the microservice ingest at a sustainable rate.
**How it works (tiny example):** Fluent Bit publishes 50k msgs/sec to topic `edge-logs`. Consumers process at 30k/sec; lag grows temporarily but can be scaled by adding consumers/partitions.

### Elasticsearch/OpenSearch indexing (keyword vs text)
**What it is:** Search engines build inverted indices. Field mapping decides whether a value is tokenized/analyzed (`text`) or stored for exact match (`keyword`).
**Why it matters here:** IDs need exact match filters; payloads need “search anywhere” behavior.
**How it works (tiny example):**
- `merchant_id: "ABC"` as `keyword` matches only `"ABC"`.
- `payload_text: "amount 885 Mr Lorem"` as `text` can match query `"885"` quickly via inverted index.

### Mapping explosion (why dynamic JSON is dangerous)
**What it is:** Dynamic mapping creates new fields for new JSON keys (including nested paths).
**Why it matters here:** Arbitrary request/response bodies can introduce unbounded keys, ballooning field count and breaking writes.
**How it works (tiny example):** Payloads with keys `notes.details`, `notes.customer`, `notes.invoice` each create new fields; across thousands of different keys you can exceed limits (2000+) and crash/lock the index.

### Go goroutines + channels for batching (bulk ingestion)
**What it is:** Channels pass messages safely between goroutines; a background goroutine can batch messages and flush them.
**Why it matters here:** Bulk indexing reduces per-document overhead (network + parsing) and increases throughput.
**How it works (tiny example):** `chan Log` receives logs; worker accumulates 500 logs or waits 200ms, then sends one Bulk API call with 500 items.

## 2. The problem

📄 From the source: Razorpay needed a central console for external developers to:
- Inspect request/response history across many API products and services
- Debug failures by looking at status codes and server responses
- Reduce support ticket back-and-forth by attaching request context automatically
- Provide basic insights (traffic and failures) from logs

📄 From the source: The key constraints are implied by the system:
- **High write throughput:** “huge load of API requests each day (each second)”.
- **Wide schema variety:** many endpoints/services → many different request/response shapes.
- **Fast search UX:** “typically within milliseconds”, and search should match values deep inside payloads.
- **Data governance:** request/response may include sensitive fields and PII; logging must filter.
- **Bounded retention:** last 7 days, ~50GB/day.

📄 From the source: Instrumenting every upstream service independently does not scale. Razorpay wanted one scalable way to capture all requests with a consistent format.

## 3. The solution at a glance

In simple terms: **Log once at the gateway, ship logs through a standard pipeline, index them in a search engine, and build a dashboard that queries by merchant/time + free-text.**

```mermaid
flowchart LR
  Dev["External developer system"] -->|HTTPS API call| Edge["EDGE (Kong API gateway)"]
  Edge -->|forward request| Up["Upstream Razorpay service"]
  Up -->|response| Edge

  Edge -->|custom Kong plugin writes JSON logs| LogFile["Container log file (node/pod filesystem)"]
  LogFile -->|tail| FB["Fluent Bit (DaemonSet)"]
  FB -->|produce| K["Kafka topic (edge logs)"]
  K -->|consume| Ingest["Developer-Console ingestion service (Go)"]
  Ingest -->|bulk index| OS["OpenSearch index alias: logs"]

  UI["Developer Console UI"] -->|search API| Ingest
  Ingest -->|query| OS
  Ingest -->|results| UI
```

## 4. How it works — step by step

Running example (used throughout): A developer creates an order for **₹885** and later searches the console for **“885”** to debug why a payment failed downstream.

### 4.1 End-to-end flow (numbered)

1. **Developer calls Razorpay API**
   - `POST /v1/orders`
   - Body includes `{ "amount": 885, "currency": "INR", "notes": { "Details": "Order create for Mr. Lorem" } }`

2. **EDGE receives the request**
   - EDGE terminates TLS and runs Kong plugins.
   - The Developer-Console logging plugin runs in `access` phase and captures:
     - route metadata (route id/name), method
     - request headers (allowlisted)
     - request body (with size limits)

3. **EDGE forwards to the upstream service**
   - Kong routes to the internal orders service.

4. **Upstream returns a response**
   - Example: `200 OK` with JSON body containing the created order id.

5. **EDGE captures the response**
   - Plugin captures response headers.
   - For legacy Kong, plugin uses `body_filter` to capture response body chunks and concatenate them.

6. **Plugin emits a single log record**
   - Encodes request+response fields into one JSON object.
   - Writes it to a container log file.

7. **Fluent Bit ships the log**
   - Fluent Bit tails the log file on that node.
   - It forwards the JSON record to a Kafka topic.

8. **Ingestion service consumes from Kafka**
   - Parses the record, applies additional sensitive-data filtering on bodies.
   - Normalizes and prepares an OpenSearch document.

9. **Ingestion service indexes into OpenSearch**
   - Uses bulk ingestion worker to batch documents.
   - Writes into the current daily index via alias `logs` (or writes to a concrete index and keeps alias updated).

10. **Developer uses the dashboard search**
   - UI calls a backend endpoint like `GET /logs/search?query=885&from=...&to=...&mode=live`
   - Backend runs an OpenSearch query: range filter on timestamp, exact match on `merchant_id` and `mode`, and text query on the flattened payload text.
   - Results show the request, response, status code, and metadata for debugging.

### 4.2 Sequence diagram (same running example)

```mermaid
sequenceDiagram
  participant D as Developer
  participant E as EDGE (Kong)
  participant U as Upstream service
  participant F as Fluent Bit
  participant K as Kafka
  participant S as Ingestion service (Go)
  participant O as OpenSearch
  participant C as Developer Console UI

  D->>E: POST /v1/orders (amount=885)
  E->>E: Plugin captures request (access phase)
  E->>U: Forward request
  U->>E: 200 OK + JSON response
  E->>E: Plugin captures response (body_filter chunks)
  E->>E: Write JSON log record to file
  F->>K: Forward log record
  K->>S: Consume log record
  S->>S: Sanitize, flatten payload text
  S->>O: Bulk index document
  C->>S: Search logs query=885
  S->>O: Query alias logs (range + filters + text)
  O->>S: Hits (matching request/response)
  S->>C: Render log details
```

## 5. Deep dive — internals

### 5.1 Capturing logs at EDGE (Kong plugin)

In simple terms: **Because EDGE sees every request and every response, a Kong plugin can build one “log record” per call and write it out without touching upstream services.**

📄 From the source: Request and response parts are accessible in different Kong phases.

#### What gets captured (data model)

📄 From the source: The record contains merchant id, mode (test/live), request id, route metadata, method, headers, and bodies.

Worked example (one log record shape):

```json
{
  "merchant_id": "ABCDefgh123456",
  "mode": "live",
  "request_id": "req_29QQoUBi66xm2f",
  "request": {
    "route_id": "route_123",
    "route_name": "order_create",
    "method": "POST",
    "headers": { "content-type": "application/json" },
    "body": { "amount": 885, "currency": "INR" }
  },
  "response": {
    "status": 200,
    "headers": { "content-type": "application/json" },
    "body": { "id": "order_9A33XWu170gUtm", "amount": 885 }
  },
  "timestamp": 1680795000
}
```

💭 Assumption / hypothetical: The exact field names and request_id format above are illustrative; the source describes the fields but does not provide a full canonical schema.

#### Request headers and body capture

📄 From the source: Request headers are accessible in many phases via `kong.request.get_headers()`.

🧠 Engineering knowledge: A simplified Lua sketch of the described approach:

```lua
-- access phase
local ctx = ngx.ctx
ctx.req_headers = kong.request.get_headers()
ctx.req_body = kong.request.get_body()  -- size-limited in practice
```

📄 From the source: Request bodies are captured in the `access` phase using `kong.request.get_body(request_mime_type)` (the post’s exact code is truncated in the cached text because it was shown as an image).

#### Response headers and body capture (legacy-safe approach)

📄 From the source: Response headers are accessible via `kong.response.get_headers()` in exit/header_filter/body_filter/log.

📄 From the source: Response body capture differs by Kong version:
- Newer versions can use `enable_buffering` and capture in `log`.
- Legacy versions had issues, so Razorpay used `body_filter` to capture streaming chunks.

🧠 Engineering knowledge: A minimal “chunk concatenation” sketch:

```lua
-- body_filter phase
local ctx = ngx.ctx
local chunk = ngx.arg[1]
ctx.resp_buf = (ctx.resp_buf or "") .. (chunk or "")
```

At the end (in `log` phase), the plugin can assemble all captured parts into one JSON string and write to the gateway’s log output.

#### Where logs land

📄 From the source: The consolidated JSON log is written to a file; in Kubernetes environments, container logs typically reside under `/var/log/containers` and can be tailed by agents.

### 5.2 Sensitive data handling (two-stage filtering)

In simple terms: **Don’t log everything. Filter early at the gateway (headers), then filter again in the ingestion service (payload) before it becomes searchable/stored.**

📄 From the source: Razorpay:
- Allowlisted only specific request/response headers to log, filtering out sensitive headers.
- Filters remaining sensitive information in request/response bodies later at the microservice stage (especially payment-related data).

Table: where to filter what

| Data type | Risk | Filter stage | Why |
|---|---|---|---|
| Headers | Tokens, auth, cookies | EDGE plugin | Avoid leaking secrets into any downstream pipeline. |
| Bodies | Payment data, PII | Ingestion service | Centralize redaction with business logic and evolving policies. |

🧠 Engineering knowledge: In practice, body redaction often uses:
- JSONPath-like rules (remove `card.number`, `upi.vpa`, etc.)
- Hashing/tokenization for fields needed for correlation
- Size limits (cap body capture to avoid huge payloads)

### 5.3 Log forwarding: Fluent Bit DaemonSet → Kafka

In simple terms: **Fluent Bit runs on every node, tails the EDGE log files, and publishes each JSON record to Kafka so the ingestion service can consume reliably and independently of gateway load.**

📄 From the source: Fluent Bit is “super fast and lightweight”, and is deployed as a DaemonSet so it runs on each node where EDGE pods run.

Architecture sketch (node-local collection):

```mermaid
flowchart TD
  subgraph N["Kubernetes node"]
    EP["EDGE pod(s)"] --> LF["/var/log/containers/...edge....log"]
    FB["fluent-bit (DaemonSet pod)"] -->|tail input| LF
  end
  FB -->|"Kafka output"| KT["Kafka topic"]
```

📄 From the source: Fluent Bit configuration is typically expressed via YAML manifests:
- `[INPUT]` points at the log file path(s).
- `[OUTPUT]` specifies Kafka brokers and topic.

🧠 Engineering knowledge: Why Kafka helps:
- Buffers bursts (decouple gateway from indexing throughput)
- Provides retry and durability semantics (depending on broker config)
- Enables multiple consumers (indexing, analytics, alerting) from the same stream

### 5.4 Storage decision: OpenSearch + mapping for logs

In simple terms: **Logs are stored in OpenSearch because it is optimized for fast text search, but you must design mappings carefully or the index can break under diverse payloads.**

📄 From the source: They considered Elasticsearch, MongoDB, Solr; picked Elasticsearch/OpenSearch because of:
- Fast search across large volumes
- Horizontal scaling
- Full-text search + filtering
- Good fit for time-series logs
- Requirement: last 7 days of logs, ~50GB/day

#### Document structure (from the post)

📄 From the source: Log structure:

```text
Log: {
  MerchantID: <string>
  Mode: "test"/"live"
  RequestID: <string>
  Request: { RouteID, RouteName, Method, Body, Header }
  Response: { Body, Header }
}
```

#### Mapping strategy (keyword vs object vs text)

📄 From the source: They mapped these fields as `keyword` (exact match):
- MerchantID
- Mode
- RequestID
- Request.RouteID
- Request.RouteName
- Request.Method

📄 From the source: Bodies/headers were initially treated as JSON (`object`) with dynamic mapping to make all nested keys searchable.

### 5.5 Mapping explosion: what happened and why

In simple terms: **Dynamic mapping turns every new JSON key into a new field. With “arbitrary payloads”, field count grows without bound until the index refuses writes.**

📄 From the source: Too many fields cause memory issues and can block writes with:
- “Limit of total fields [2000] in index … has been exceeded”
- Default limit ~2000 fields per index
- Their field count grew to **12000**

📄 From the source: They illustrate with a car “details” object: every nested key becomes `details.engine`, `details.mpg.city`, etc.

Worked example (dynamic mapping field growth):

| Incoming JSON key path | Field created |
|---|---|
| `details.engine` | `details.engine` |
| `details.safety.airbags` | `details.safety.airbags` |
| `details.mpg.city` | `details.mpg.city` |

🧠 Engineering knowledge: Why this can become catastrophic:
- Each field adds mapping metadata stored in cluster state (must be propagated to nodes).
- Many fields increase memory usage for field data structures.
- When writes are blocked, you lose ingestion continuity and must reindex/recover.

### 5.6 Fix: flatten payload JSON into `text`

In simple terms: **Instead of indexing an unbounded JSON schema, convert the whole payload into a searchable string and index that as `text`.**

📄 From the source: Their custom implementation:
- Flatten entire request/response bodies with a custom parser in the microservice.
- Store flattened representation as `text`.
- Use `json.Marshal` / `json.Unmarshal` (Go) for converting between structs and JSON strings.

What “flattened text” can look like (one approach):

```text
route_name=order_create method=POST amount=885 currency=INR notes.Details="Order create for Mr. Lorem"
response.status=200 response.id=order_9A33XWu170gUtm
```

🧠 Engineering knowledge: The big tradeoff:
- **Pros:** bounded mapping size, still searchable by token/value.
- **Cons:** you lose structured queries/aggregations over arbitrary nested keys, and tokenization can change matching behavior (e.g., numeric tokenization, punctuation, stopwords).

### 5.7 Index maintenance: time-based indices + alias

In simple terms: **Use one index per time slice (e.g., per day). Delete old indices to enforce retention. Keep a stable alias so queries don’t change.**

📄 From the source: Because they only need 7 days, they:
- Periodically create new indices
- Periodically delete older indices
- Use an alias so multiple indices can be queried via one name (example in source: alias `logs` covers `logs-2023-4-6`, `logs-2023-4-7`)

Recreated diagram (alias update):

```mermaid
flowchart LR
  Q["Search query: index=logs (alias)"] --> A["Alias logs"]
  A --> I1["logs-2023-4-06"]
  A --> I2["logs-2023-4-07"]
  A --> I3["logs-2023-4-08"]
  M["Maintenance job (CronJob)"] -->|"Create index"| I3
  M -->|"Delete old index"| I1
  M -->|"Update alias membership"| A
```

📄 From the source: Maintenance is a Go job triggered by a scheduled Kubernetes cron, calling OpenSearch APIs: Create Index, Delete Index, Update Alias.

### 5.8 Dashboard search: query pattern and response

In simple terms: **The UI calls a backend search API. The backend translates it into a range filter + exact-match filters + text query against OpenSearch.**

📄 From the source: Sample search request (curl) includes:
- `range` on `timestamp`
- `term` on `merchant_id`
- `term` on `mode`
- `query_string` with a query like `pay_ARFZ234J4231`
- sort by timestamp desc
- pagination via `from` and `size`

Example (restated in simplified JSON):

```json
{
  "from": 0,
  "size": 25,
  "query": {
    "bool": {
      "must": [
        { "range": { "timestamp": { "gte": 1680791285, "lte": 1680802085 } } },
        { "term": { "merchant_id": "ABCDefgh123456" } },
        { "term": { "mode": "live" } },
        { "query_string": { "query": "885" } }
      ]
    }
  },
  "sort": { "timestamp": "desc" }
}
```

📄 From the source: The wrapper for OpenSearch calls is written in Go, and the frontend calls the search API to fetch results.

### 5.9 Bulk insertions in Go (goroutines + channels)

In simple terms: **Don’t index one document per HTTP request. Queue logs, batch them, flush with the Bulk API on size or time thresholds.**

📄 From the source: Disadvantages of one-log-per-call indexing: slower insertion, more network traffic, inefficient resource use, scaling problems.

📄 From the source: Their bulk ingestion design:
1. Accept logs and pass to an “ingestion worker” rather than inserting directly.
2. Worker pushes logs onto a channel.
3. A concurrent worker reads, batches until count or timeout, then writes one bulk call.

🧠 Engineering knowledge: Equivalent Go-like pseudocode (captures the described behavior):

```go
type BulkWorker struct {
  ch chan LogDoc
  flushEvery time.Duration
  maxBatch int
}

func (w *BulkWorker) Start() {
  go func() {
    batch := make([]LogDoc, 0, w.maxBatch)
    timer := time.NewTimer(w.flushEvery)
    for {
      select {
      case doc := <-w.ch:
        batch = append(batch, doc)
        if len(batch) >= w.maxBatch {
          flushBulk(batch)
          batch = batch[:0]
          reset(timer, w.flushEvery)
        }
      case <-timer.C:
        if len(batch) > 0 {
          flushBulk(batch)
          batch = batch[:0]
        }
        reset(timer, w.flushEvery)
      }
    }
  }()
}
```

📄 From the source: They note “optimal bulk size” depends on hardware and document size; you start with a reasonable value, monitor, and tune.

## 6. Scaling & performance math

📄 From the source: Retention is 7 days, volume is ~50GB/day. The system has two dominant cost centers:
- **Ingestion path** (gateway logging → shipping → indexing)
- **Search path** (interactive queries returning in milliseconds)

### 6.1 How many log documents per second?

💭 Assumption / hypothetical: Average stored log record size after JSON + metadata is ~2 KB (requests with headers/bodies vary widely).

- Daily volume: \(50 \text{ GB/day} \approx 50 \times 1024^3 \approx 5.37 \times 10^{10}\) bytes
- Docs/day: \(5.37 \times 10^{10} / 2000 \approx 2.68 \times 10^{7}\) docs/day
- Average docs/sec: \(2.68 \times 10^{7} / 86400 \approx 310\) docs/sec

💭 Assumption / hypothetical: Peak can be 10–100× average (traffic has diurnal spikes + bursts), so you might need to tolerate **3k–30k docs/sec** on the ingestion pipeline.

### 6.2 Why bulk insertion matters (back-of-envelope)

💭 Assumption / hypothetical: Indexing one doc per HTTP request costs ~5–15 ms end-to-end (network + parsing + ingestion overhead) even if OpenSearch is fast.

- At 3k docs/sec, per-doc indexing would require 3k requests/sec sustained to OpenSearch, which becomes an overhead bottleneck.
- With bulk of 500 docs/request, the request rate drops to \(3000/500 = 6\) requests/sec, shifting the bottleneck from network overhead to actual indexing throughput.

📄 From the source: This is the motivation for their goroutine/channel bulk worker.

### 6.3 Search performance: why mapping design dominates

🧠 Engineering knowledge: For interactive search, the bottleneck is usually:
- The number of documents scanned (reduced by time range + merchant_id filters)
- The cost of query parsing and scoring (text queries)
- Disk IO/cache hit rate (hot shards vs cold segments)

📄 From the source: Their query pattern includes:
- Merchant_id and mode filters (narrow a lot)
- Time range (narrow to recent window)
- Query string over the flattened text (search anywhere)

The flattening approach keeps mapping small and stable, which reduces cluster-state churn and avoids write blocks (mapping explosion), preserving indexing throughput.

### 6.4 What changes at 10× and 100×?

At 10× volume (~500GB/day):
- **Ingestion:** Kafka partitions and consumer parallelism become critical; OpenSearch indexing capacity must scale horizontally (more data nodes, more shards).
- **Storage:** 7-day retention becomes ~3.5TB raw; index overhead may inflate beyond that (hypothetically 1.5–3×).
- **Ops:** Index maintenance must handle more shards/indices; deletion and alias updates must be carefully ordered.

At 100× volume (~5TB/day):
- **Cost:** Search clusters become very expensive; consider sampling, tiered storage (hot/warm/cold), or compressing payload storage (keep only metadata searchable; store full payload in object storage).
- **UI:** Most users don’t need full body search across all logs; you may introduce default filters and guardrails.

## 7. Design decisions & alternatives

### 7.1 Centralize capture at the gateway vs instrument every service

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Gateway logging (EDGE) | Single choke point, uniform schema, no per-service work | Gateway overhead, response-body capture complexity | Most traffic passes through gateway; you can afford small overhead and need consistent coverage |
| Service-level logging | Full app context, less gateway complexity | Hard to standardize; many teams; gaps | When services are heterogeneous, gateway does not see all traffic, or you need deep app context |

📄 From the source: Razorpay chose gateway logging to handle request variety efficiently.

### 7.2 Database choice for searchable logs

| Option | Pros | Cons | Fit for this use case |
|---|---|---|---|
| OpenSearch / Elasticsearch | Fast text search, filtering, time-series patterns | Operational complexity, mapping pitfalls | **Chosen**: fast search within milliseconds over recent data |
| MongoDB | Flexible schema, good for document storage | Not optimized for full-text log search at this scale | Possible for smaller volumes or metadata-only search |
| Solr | Mature search engine | Less common in modern managed setups | Potential alternative if you already run Solr |

📄 From the source: OpenSearch (AWS-managed) was chosen for managed support.

### 7.3 Handling arbitrary JSON payload search

| Approach | How it works | Pros | Cons |
|---|---|---|---|
| Dynamic `object` mapping | Index each JSON key path as a field | Structured queries per key | **Mapping explosion** with unbounded keys |
| Flatten to `text` (chosen) | Convert payload to a string, index as text | Stable mapping, simple “search anywhere” | Weaker structure/aggregations, tokenization quirks |
| Store full JSON but disable dynamic fields | Keep JSON as stored `_source`, index only selected keys | Controlled mapping | Limited search coverage unless you preselect keys |
| Hybrid: metadata fields + raw payload in object storage | Index key metadata in OpenSearch, store full payload elsewhere | Lower cost, stable mappings | Two systems, more complexity to fetch raw payload |

📄 From the source: Razorpay chose flatten-to-text to fix their production mapping explosion.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Kong plugin adds latency | Gateway p95 latency rises, CPU increases | Client-facing slowdown | Roll back plugin version, reduce capture scope | Benchmark plugin, cap body size, sample logs |
| Response body capture breaks on certain requests | Missing/partial response in logs | Debugging gaps | Patch plugin phase logic or upgrade Kong | Prefer `enable_buffering` on safe versions, add tests per content type |
| Fluent Bit can’t read log path | Fluent Bit error logs, drop counters | Missing logs | Fix ConfigMap, restart DaemonSet | Use health checks, alert on drop rate |
| Kafka broker outage | Producer errors, topic unavailable | Logs can’t be shipped; backlog in file or drops | Restore brokers, replay from files if possible | Multi-broker cluster, retries, local buffering |
| Consumer lag grows unbounded | Lag metrics spike | Console becomes “stale” | Scale consumers/partitions, increase bulk flush | Backpressure control, autoscaling on lag |
| OpenSearch write rejects / disk full | Indexing errors, cluster red health | Drops or delayed logs | Add capacity, reduce retention, throttle | ILM-like retention, shard sizing, monitoring |
| Mapping explosion returns | Index write blocks, field count grows | Ingestion stops | Reindex with safe mapping | Disable dynamic mapping, flatten payloads (chosen) |
| CronJob maintenance fails | Old indices not deleted | Storage/cost blowup, slow search | Fix job, run manual cleanup | Alerts on index count/age, idempotent job logic |
| Alias update goes wrong | Queries miss indices | Missing logs in UI | Repoint alias, validate membership | Two-phase alias updates, unit tests, canary checks |
| Sensitive data leak | Security audits, anomalous data found | Compliance incident | Purge indices, rotate secrets | Header allowlists, body redaction rules, access controls |

## 9. Critical evaluation

Strengths:
- **Leverages a natural choke point:** EDGE is the right place to capture standardized request/response logs.
- **Pragmatic fix for mapping explosion:** flattening avoids a common Elasticsearch failure mode for arbitrary JSON.
- **Operationally sane retention:** time-based indices + alias fit “last 7 days” access patterns.
- **Throughput-aware ingestion:** bulk indexing with goroutines/channels matches Go’s strengths.

Weaknesses / hidden assumptions:
- **Capturing full bodies is expensive:** large payloads can increase gateway memory/CPU and log volume dramatically.
- **Flatten-to-text changes query semantics:** searching “885” works, but exact key/value queries and aggregations are harder.
- **PII redaction must be perfect:** mistakes become searchable and widely replicated.
- **Kafka + OpenSearch adds operational surface area:** multiple systems to observe and scale.

Improvements (generic, not Razorpay-specific):
- Add **payload size caps** and **sampling** (store full body only for errors, store metadata for successes).
- Use **tiered storage**: keep searchable metadata in OpenSearch; store full payload in cheaper object storage.
- Add **schema-aware “known fields” extraction**: index a small set of high-value keys (amount, payment_id) as keywords for exact filtering.
- Make maintenance job **idempotent** and validate alias membership before/after updates.

## 10. Interview angle (Staff / Principal)

How to present this design:
- Start with the user problem: “external developers need to debug integrations without filing tickets”.
- Identify constraints: huge traffic, diverse payloads, fast search, privacy.
- Propose the architecture: gateway capture → log pipeline → search storage → dashboard.
- Highlight the key engineering challenge: mapping explosion, and how you mitigated it.

Follow-up questions (with model answers):

1) **Why log at the gateway rather than in every service?**  
<details><summary>Answer</summary>Because it guarantees coverage and consistency: the gateway sees every request/response. It avoids per-team instrumentation drift. The tradeoff is added gateway overhead and complexity capturing response bodies safely.</details>

2) **How do you prevent PII leakage in searchable logs?**  
<details><summary>Answer</summary>Filter in layers: allowlist safe headers at the gateway, then apply body redaction in the ingestion service before indexing. Add access control, audit trails, retention limits, and automated scanning for sensitive patterns.</details>

3) **What caused mapping explosion and how would you detect it early?**  
<details><summary>Answer</summary>Dynamic mapping creates a new field for each new JSON key path. Diverse payloads create many keys, growing mappings until limits are hit. Detect via monitoring field counts per index, cluster-state size, and write errors like “total fields exceeded”.</details>

4) **What are tradeoffs of flattening JSON into text?**  
<details><summary>Answer</summary>You preserve “search anywhere” and keep mappings bounded, but lose structured queries and aggregations on arbitrary keys. Tokenization can cause surprises. A hybrid approach indexes a small stable schema as keywords and stores raw JSON separately.</details>

5) **How does Kafka help, and what if Kafka is down?**  
<details><summary>Answer</summary>Kafka buffers bursts, decouples producers from consumers, and supports replay. If Kafka is down, you either buffer locally (file tailing backlog) or drop logs. You mitigate via multi-broker HA, retries, and alerting on producer errors.</details>

6) **How would you scale search latency as data grows?**  
<details><summary>Answer</summary>Constrain queries with time ranges and merchant_id filters, optimize shard sizing, use hot/warm tiers, and reduce payload indexing. Cache frequent queries and paginate. Consider precomputing aggregates outside OpenSearch if needed.</details>

Common mistakes:
- Treating arbitrary JSON as dynamically mapped objects without field-count monitoring.
- Indexing full request/response bodies with no size caps or redaction plan.
- Building the UI before validating ingestion durability and retention mechanics.

## 11. Key insights & reusable patterns

- **Choke-point instrumentation:** logging at the gateway is a powerful pattern when traffic routes centrally.
- **Decouple with a log pipeline:** file tailer → queue → consumer is a standard “log shipping” architecture.
- **Mapping is production-critical:** schema mistakes can take down indexing; treat mapping as code with tests.
- **Bounded retention simplifies everything:** daily indices + alias + scheduled deletion is easy to reason about.
- **Batching wins at scale:** bulk APIs plus concurrency primitives turn network overhead into throughput.

## 12. Common misconceptions

- “Dynamic mapping is safe for logs.” It’s safe only when payload schemas are bounded; otherwise field counts explode.
- “Text fields are just strings.” Text fields are analyzed into tokens; matching differs from exact substring or exact value matching.
- “Capturing response bodies is trivial.” Streaming responses, compression, and legacy proxy behavior make it subtle.
- “If it’s in OpenSearch, it’s fine to store.” Searchability multiplies the blast radius of sensitive data leaks.

## 13. Revision cheat sheet

- **Capture point:** EDGE (Kong gateway) plugin logs request + response.
- **Forwarding:** log file → Fluent Bit DaemonSet → Kafka.
- **Storage:** OpenSearch indices for last 7 days (~50GB/day), queried via alias.
- **Mapping:** keyword for stable IDs, flatten payload to text to avoid mapping explosion.
- **Ops:** CronJob creates new index, deletes old, updates alias.
- **Performance:** bulk ingestion with goroutines + channels.

## 14. Self-test questions

1) Why is the API gateway a good place to capture logs for a developer console?  
<details><summary>Answer</summary>Because it’s a single choke point that sees every request and response, enabling consistent capture without per-service instrumentation.</details>

2) What problem does `body_filter` solve compared to `enable_buffering`?  
<details><summary>Answer</summary>`body_filter` can capture response bodies as a stream of chunks without requiring full buffering in memory, which can be unreliable/problematic on some legacy Kong versions.</details>

3) What is mapping explosion and what symptom did Razorpay see?  
<details><summary>Answer</summary>Mapping explosion is uncontrolled growth in the number of indexed fields due to dynamic JSON keys. Symptom: exceeding the total field limit (default ~2000) and write failures; the source reports field count growing to ~12000.</details>

4) Why does flattening JSON into a `text` field prevent mapping explosion?  
<details><summary>Answer</summary>Because you stop creating new fields for each JSON key path; instead, you index one bounded field containing searchable text, so the mapping remains stable.</details>

5) How do aliases help with time-based indices?  
<details><summary>Answer</summary>An alias provides a stable name (like `logs`) that can point to multiple daily indices, so queries don’t need to hardcode specific index names and maintenance can add/remove indices transparently.</details>

6) Why do bulk insertions improve ingestion throughput?  
<details><summary>Answer</summary>They reduce per-document network round trips and request overhead by indexing many documents in one request, shifting costs to the indexing engine rather than HTTP overhead.</details>

7) Name two places where you should apply sensitive-data filtering.  
<details><summary>Answer</summary>At the gateway (allowlist headers, avoid secrets) and at ingestion before indexing (redact payment/PII fields in bodies).</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Need for a central logging console | High API + webhook traffic; need central console | 📰 plain English; §2 |
| Benefit 1: Debugging and troubleshooting | View request/response history to triage client/network vs server | 📰; §2; §4 |
| Benefit 2: Support ticket reduction | One-click ticket with rich request context | 📰; §2; §4 (UI flow) |
| Benefit 3: Business insights | Use logs for traffic/failure insights | 📰; §2 |
| “Not comprehensive guide” note | Focus on logging infra/tools/concepts | 📰 intro |
| The Building blocks (architecture image) | Overall architecture diagram | §3 (Mermaid), §4 sequence |
| Collecting the Logs | Need detailed request/response (headers/payload/status) | 📰; §5.1 |
| “Huge variety of requests” problem | Instrumenting per-service doesn’t scale | 📰; §2; §7.1 |
| Use API Gateway Layer | Centralize capture at EDGE | 📰; §5.1; §7.1 |
| EDGE definition | Central point, routes to upstream, returns response | 📰; §3; §4 |
| EDGE is Kong OSS | Built on Kong, customizable with plugins | 📰; Keywords; §5.1 |
| Custom plugin exists | Plugin captures and logs req/resp | 📰; §5.1 |
| Request headers access | `kong.request.get_headers()` and phases list | 📰; §5.1 |
| Request body in access phase | Use `kong.request.get_body(...)` in access | 📰; §5.1 |
| Response headers access | `kong.response.get_headers()` in listed phases | 📰; §5.1 |
| Response body is challenging | Buffering vs legacy limitations | 📰; §5.1; §1 (Kong phases) |
| Newer Kong enable_buffering | Buffering allows capture in log phase | 📰; §5.1; Keywords |
| Legacy workaround: body_filter | Capture body chunks and concatenate | 📰; §5.1; §1 |
| “Log file in /var/log/containers” | Logs reside in container log files | 📰; §5.1 |
| Removing Sensitive Information | Allowlist headers; body redaction in microservice | 📰; §5.2; Failure table |
| Forwarding the Logs | Use log forwarder to Kafka, then consume | 📰; §5.3; §4 steps |
| Fluent-bit intro | Lightweight; deploy as DaemonSet | 📰; §5.3; Keywords |
| DaemonSet rationale | Agent on each node with EDGE pods | 📰; §1 (prereq); §5.3 |
| Fluent-bit setup | ConfigMap INPUT path; OUTPUT broker/topic | 📰; §5.3 |
| Storing the Logs | Need DB with fast search (milliseconds) across fields | 📰; §5.4; §2 |
| Candidate DBs | Elasticsearch, MongoDB, Solr | 📰; §5.4; §7.2 |
| 7 days + 50GB/day requirement | Retain 7 days of logs, ~50GB/day | 📰; §5.4; §6 |
| Choose Elasticsearch | Fast search, distributed scaling, time-series fit | 📰; §5.4 |
| OpenSearch note | Use OpenSearch managed by AWS, call it ES | 📰; Keywords; §5.4 |
| Mapping ElasticSearch | Need mapping matching log structure | 📰; §5.4 |
| Log format snippet | MerchantID/mode/requestID/request/response structure | 📰; §5.4 |
| Search requirement example | Search for “885” or “Mr. Lorem” should match | 📰; §4 running example; §5.4 |
| Keyword mapping fields | MerchantID/mode/requestID/route/method keyword | 📰; §5.4 |
| Bodies/headers dynamic mapping | Object mapping for unknown JSON | 📰; §5.4 |
| Mapping Explosion section | Too many fields cause OOM/write blocks | 📰; §5.5 |
| Car details example | Nested keys create many fields | 📰; §5.5 |
| Default limit 2000 fields | Field limit exceeded error shown | 📰; §5.5 |
| “Our case 12000 fields” | Their index hit 12000 fields | 📰; §5.5; Self-test Q3 |
| Fix: custom flattened structure | Flatten and store as text mapping | 📰; §5.6 |
| Text field notes | Analyzed, good for substring search; not for complex aggs | 📰; §5.6; Keywords |
| Parser requirement | Convert structs to flattened string and back | 📰; §5.6 |
| json.Marshal/unMarshal mention | Use Go JSON marshalling | 📰; §5.6 |
| DB Maintenance image | Need periodic deletion/creation | 📰; §5.7 |
| Alias explanation | Alias `logs` covers multiple daily indices | 📰; §5.7; Self-test Q5 |
| Cron-triggered Go job | CronJob runs maintenance calling ES APIs | 📰; §5.7 |
| Building Dashboard section | Use ES APIs; wrapper in Go; frontend calls search | 📰; §5.8 |
| Sample search curl | Bool must: range, term, query_string; sort desc; size 25 | 📰; §5.8 |
| Dashboard search flow image | UI → backend → ES query → results | §3 diagram; §4 sequence; §5.8 |
| Further Optimizations | Add performance improvements for high traffic | 📰; §5.9; §6 |
| Bulk insertion motivation | One-call-per-log disadvantages | 📰; §5.9 |
| Bulk insertion design steps | Ingestion worker, channel, goroutine, flush count/timeout | 📰; §5.9; §1 (Go batching) |
| Bulk size tuning note | Choose bulk size by monitoring and adjusting | 📰; §5.9 |
| Wrapping Up | Customer-first; thanks team; hiring | 📰 closing; (team details omitted from deep dive as non-technical) |
| References list | Kong, plugins, buffering issues, Fluent Bit, OpenSearch/ES docs | References |

## References

📄 From the source: The blog references (not fetched as part of this assignment):
- Kong and Kong plugin documentation
- Kong buffering issue trackers (two links)
- Fluent Bit documentation and Kubernetes deployment manual
- OpenSearch documentation
- Elasticsearch documentation for `object` field type, REST APIs, aliases, create/delete index, and alias update APIs
