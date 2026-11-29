# Building Netflix’s Distributed Tracing Infrastructure — Explained

> **Source:** [Building Netflix’s Distributed Tracing Infrastructure](https://netflixtechblog.com/building-netflixs-distributed-tracing-infrastructure-bb856c319304) · Netflix · Oct 19, 2020
> **Concept:** 07-observability-and-logging
> **Related sources used:** [Edgar: Solving Mysteries Faster with Observability](https://netflixtechblog.com/edgar-solving-mysteries-faster-with-observability-e1a76302c71f) · Netflix · Sep 2, 2020
> **Access notes:** Full article text was fetched. “Table 1. Timeline of Storage Optimizations” is an image; its rows were transcribed from the image via a browser and are included in 📰. The “Figure 1” Edgar screenshots are images, so equivalent diagrams are recreated from the narrative.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Netflix on-call engineers get member issues like “Why doesn’t Tiger King play on my phone?”, and answering them is hard in a distributed microservices system.
The failure might involve the Netflix app, the CDN, and many backend services.

📄 From the source: Before Edgar, engineers had to manually pull logs and metadata from many systems and then mentally reconstruct what happened in a streaming session.
This was tedious and slow.

📄 From the source: Netflix realized that if they had a stable ID per streaming session, they could “stitch” together the request path.
Distributed tracing could then show:
- Service topology (which services called which)
- Retry and error tags
- Latency measurements for all service calls

📄 From the source: Netflix also wanted to join traces with account metadata and service logs to add context for troubleshooting.
That insight led to Edgar: a troubleshooting experience powered by distributed tracing.

📄 From the source: When they started building Edgar (~4 years before the 2020 post), open-source tracing systems were not mature enough for Netflix’s needs.
They used Netflix-specific libraries to collect traces from Java streaming services as a tactical starting point.

📄 From the source: By 2017, open-source tracing projects like OpenTracing and OpenZipkin were mature enough for Netflix’s polyglot environment.
Netflix chose Zipkin because it integrated well with their Spring Boot based Java runtime environment.

📄 From the source: Netflix’s tracing stack (for Edgar) has three major sections:
- Tracer library instrumentation (in services)
- Stream processing (transport + sampling/filtering)
- Storage (long-term persistence + query)

📄 From the source: Netflix uses:
- Zipkin (instrumentation + trace model)
- B3 HTTP headers (context propagation)
- Mantis (stream processing backbone)
- Cassandra (storage for traces)

📄 From the source: A key adoption concern was operational risk: tracer libraries intercept requests in mission-critical services.
Netflix focused on making tracer integrations efficient and safe across multiple “paved road” runtime environments (especially Java and Node) and also supported non-paved-road environments (Python, NodeJS, Ruby on Rails) using Netflix’s “Freedom & Responsibility” culture model.

📄 From the source: Correct context propagation is essential.
Netflix adopted Zipkin’s B3 header propagation scheme and ensured these headers are passed correctly between services across old and new codebases.

📄 From the source: Netflix’s runtime integrations also inject consistent infrastructure tags (service name, auto-scaling group, container instance identifiers).
Edgar uses these tags to query traces and to join traces with log data.
Consistent tags also enable deep links from Edgar into monitoring and deployment systems.

📄 From the source: The most important infrastructure design question was sampling policy, because sampling controls:
- How many traces are recorded
- How much CPU/memory/network overhead tracer libraries add
- How much stream processing and storage capacity you need

📄 From the source: Netflix wanted traces reliable for troubleshooting.
If you only sample a small percentage, you can’t be sure the exact broken request you care about was recorded.
But collecting too much can degrade service performance and increase infra cost.

📄 From the source: Netflix uses a hybrid head-based sampling approach:
- Record 100% of traces for a configurable set of requests (the “must keep” set)
- Still randomly sample traffic for everything else based on a policy set at the ingestion point
This allows 100% tracing in mission-critical streaming services while collecting minimal traces from auxiliary systems.

📄 From the source: After setting sampling, the next challenge is transporting and processing large volumes of trace data.
Netflix picked Mantis because they needed a scalable, backpressure-aware operational stream processing system.

📄 From the source: Netflix’s trace collection agent sends spans into a Mantis job cluster using the Mantis Publish library.
In Mantis:
- Job 1 buffers spans for a time period so it can collect all spans of a trace
- Job 2 consumes Job 1 output, does tail sampling, and writes traces to storage
Chained jobs let Netflix scale pieces independently.

📄 From the source: Mantis also enables real-time ad-hoc exploration in Raven using MQL (Mantis Query Language).

📄 From the source: Storage was a cost and operability problem.
Netflix started with Elasticsearch because it’s flexible and queryable.
As more services onboarded, volume grew rapidly and Elasticsearch scaling became painful:
- High write rates drove operational burden
- Reads got slower as Elasticsearch built indexes
- High ingestion rate degraded both reads and writes

📄 From the source: Netflix migrated trace storage to Cassandra to handle high ingestion rates.
Using “simple lookup indices” in Cassandra helped maintain acceptable read latency while sustaining heavy writes.

📄 From the source: Netflix did not want storage costs to grow linearly with data volume.
They pursued three cost optimizations:
1. Use cheaper EBS volumes instead of SSD instance stores on EC2
2. Better compression to reduce trace data size
3. Store only “relevant and interesting” traces using simple rules-based filters

📄 From the source: Moving from SSD instance store to EBS was attractive because EBS volumes can be resized without reprovisioning instances.
In 2019, Netflix’s Cloud Database Engineering team benchmarked EBS for this use case and migrated clusters to EBS.

📄 From the source: They optimized Cassandra’s TWCS (Time Window Compaction Strategy) parameters to reduce disk writes and SSTable merge operations, which reduced EBS I/O rate.
This also reduced replication network traffic because SSTable files were created less often than before.

📄 From the source: Enabling Zstd block compression on Cassandra data files reduced trace data size by half.

📄 From the source (Table 1, "Timeline of Storage Optimizations"):

| Year | Storage optimization |
|---|---|
| 2017 | ElasticSearch |
| 2018 | Cassandra on SSD |
| 2019 | Cassandra on EBS |
| 2020 | Add better data compression and rule-based filtering |
| 2021 | Tiered storage |

📄 From the source: With the optimized Cassandra clusters, Netflix reports:
- 71% lower operating cost for clusters
- 35x more data stored than the previous configuration

📄 From the source: Netflix observed that Edgar users explored less than 1% of collected traces.
So Netflix reasoned they could drop traces users won’t care about (reducing write pressure and increasing retention).

📄 From the source: Netflix’s current approach is a simple rule-based filter in the storage Mantis job.
It keeps “interesting traces” for rarely-looked service call paths by inspecting all buffered spans for:
- Warnings
- Errors
- Retry tags
This tail-based sampling reduced trace volume by 20% without impacting user experience.

📄 From the source: Netflix believes there’s an opportunity to use ML-based classification to reduce trace volume further.

📄 From the source: Netflix expects onboarding new Edgar user experiences could require storing 10x current volume.
They’re experimenting with tiered storage and a new data gateway:
- Provides a query interface that hides tiered-store complexity
- Routes ingested data to Cassandra
- Transfers compacted data files from Cassandra to S3
The plan is to retain the last few hours in Cassandra and keep older data in S3 for long-term retention.

📄 From the source: Beyond Edgar, trace data provides secondary benefits:
- **Application health monitoring**: Telltale infers microservice topology from causal trace information and correlates it with Atlas time-series metrics
- **Resiliency engineering**: chaos engineers verify failures are injected correctly during stress tests via the FIT platform
- **Regional evacuation**: Demand Engineering uses traces to improve prescaling correctness by seeing device types calling services during an AWS region evacuation
- **A/B test cost estimation**: Data Science/Product uses A/B-test-name tags in traces to estimate microservice infrastructure cost of running experiments

📄 From the source: Next steps include improving developer experience across runtime environments, improving trace analytics/querying for power users, and building abstractions to correlate metrics + logging + tracing for richer troubleshooting context.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Edgar | Netflix’s self-service troubleshooting UI built on tracing, which correlates trace data with logs/metadata/analysis to explain what failed in a request/session. |
| Distributed tracing | The end-to-end recording of a request’s path across many services using a shared trace ID and many spans. |
| Trace | A collection of spans that together represent one end-to-end request. |
| Span | One timed unit of work (client/server call or internal step) within a trace, with a parent/child relationship to other spans. |
| Trace ID | The identifier that ties all spans for one request together, propagated across service boundaries. |
| Context propagation | Passing trace identifiers (and sampling decisions) across service calls so spans can be linked correctly. |
| B3 headers | Zipkin’s HTTP header format for propagating trace context (trace ID, span ID, sampling flags). |
| Instrumentation | Code added (or auto-injected) into services to create spans and propagate context. |
| Tracer library | A library (e.g., Zipkin) that creates spans and injects/extracts trace context into requests. |
| “Paved road” | Netflix’s preferred, well-supported runtime environments and libraries for building services (e.g., Spring Boot, Node). |
| Polyglot runtimes | Running services in multiple languages/frameworks (Java, Node, Python, Ruby, etc.). |
| Infrastructure tags | Standard key/value metadata added to spans (service name, ASG, container ID) to enable consistent querying and correlation. |
| Auto Scaling Group (ASG) | An AWS concept for managing a group of instances that scale together, used here as a tag for “where did this span run”. |
| Container instance identifier | An identifier for the specific host/container instance that ran the code emitting the span. |
| Sampling | Recording only a subset of traces to reduce overhead and storage cost. |
| Head-based sampling | A sampling decision made early (near the start of the request), then applied to the entire downstream trace. |
| Tail-based sampling | Sampling after seeing the full trace (or a large part of it), often based on whether it contains errors/warnings/retries. |
| Hybrid head-based sampling | Netflix’s approach: force 100% for selected requests while still using random sampling for the rest at ingestion. |
| “Interesting traces” | Traces considered valuable to keep, typically those with error/warning/retry signals or rare call paths, per Netflix’s rules. |
| Stream processing | Processing trace spans as a continuous stream (not batch), enabling scalable transport, buffering, and filtering. |
| Backpressure-aware | A system that can slow producers or buffer safely when downstream consumers can’t keep up, avoiding overload. |
| Mantis | Netflix’s operational stream processing platform used as the “backbone” for transporting and processing trace data. |
| Mantis Publish library | Client library used by Netflix’s trace agent to publish span events into Mantis. |
| Mantis job | A scalable processing unit in Mantis; Netflix chains jobs to buffer traces and then tail-sample/write. |
| Buffering (spans) | Temporarily holding spans so the pipeline can aggregate all spans belonging to a trace before acting on it. |
| Raven | Netflix tooling for real-time ad-hoc exploration of operational data using Mantis queries. |
| MQL | Mantis Query Language used in Raven to explore data in real time. |
| Cassandra | A horizontally scalable wide-column database used for heavy write ingestion and simple lookup indices for reads. |
| Elasticsearch | A search/indexing datastore Netflix initially used for trace storage but found too expensive/slow under high write rates. |
| Indexes (Elasticsearch) | Data structures Elasticsearch builds to speed queries, which can become expensive to maintain at high ingest rates. |
| Lookup indices (Cassandra) | Simple keyed access patterns in Cassandra used to keep read latency acceptable even with heavy writes. |
| EBS | AWS Elastic Block Store, network-attached volumes that can be resized without reprovisioning an EC2 instance. |
| SSD instance store | Local SSD disks attached to an EC2 instance, fast but capacity-limited and not dynamically resizable. |
| EC2 | AWS virtual machines; used here as the compute hosts for Cassandra nodes. |
| TWCS | Cassandra’s Time Window Compaction Strategy, tuned to reduce compaction I/O for time-series-like data. |
| SSTable | Cassandra’s immutable on-disk table format; compaction merges SSTables, causing write/merge I/O. |
| Zstd compression | A compression algorithm; enabling Zstd block compression on Cassandra files reduced trace data size by half at Netflix. |
| Replication network traffic | Cross-node network traffic used to replicate data; reduced when SSTables are created less often (per Netflix). |
| Tail filter rules | Simple rules applied after buffering a full trace to decide whether to store/drop it (errors/warnings/retries). |
| Tiered storage | Storing “hot” recent data in fast storage (Cassandra) and older “cold” data in cheaper storage (S3). |
| Data gateway | A service that abstracts reading/writing across tiered stores so clients query one interface. |
| S3 | AWS object storage used for long-term retention of compacted trace data files. |
| Service topology | The graph of services and calls revealed by traces (who called whom). |
| Retry tag | A span tag indicating a retry occurred, useful for debugging and for “interesting trace” classification. |
| Atlas | Netflix’s time-series metrics system, used with Telltale for correlating traces and metrics. |
| Telltale | Netflix’s application health monitoring system; uses traces to infer topology and correlate with metrics. |
| Chaos engineering | Intentionally injecting failures to learn and harden systems; traces help validate injection correctness. |
| FIT platform | Netflix’s Failure Injection Testing platform used for resiliency stress testing, validated with traces. |
| Regional evacuation | Moving traffic away from an AWS region during an incident; traces help understand demand/device mix. |
| Prescaling | Scaling capacity ahead of a demand shift (e.g., during a region evacuation) using signals like device traffic patterns. |
| A/B test tags | Tags on traces that identify experiment variants, used to estimate infra cost of experiments. |

## TL;DR (5 bullets max)

- **Netflix built Edgar’s tracing backend** by combining Zipkin-style instrumentation (B3 headers), Mantis stream processing, and Cassandra storage to make streaming-session troubleshooting fast and reliable.
- **Sampling policy is the core tradeoff**: they use a hybrid head-based approach (100% for selected requests + random sampling elsewhere) and then tail-sample/filter downstream.
- **Elasticsearch couldn’t keep up** with high write rates and indexing overhead; Netflix migrated to Cassandra with simple lookup indices for heavy ingest.
- **Storage optimizations paid off**: EBS + TWCS tuning + Zstd compression (half size) yielded reported **71% lower cost** and **35x more retention** than their prior configuration.
- **They further reduced volume** by keeping “interesting” traces (errors/warnings/retries), cutting stored trace volume by **20%**, and are exploring tiered Cassandra+S3 storage for 10x growth.

## 1. Prerequisites — concepts you need first

### Traces and spans (what they are, and why they help)

**What it is:** A trace is the “story” of one request; spans are the individual chapters (service calls or internal operations) with timings.
**Why it matters here:** Edgar’s core value is reconstructing a member’s streaming session from traces instead of manual log spelunking.
**How it works (tiny example):** A playback request creates spans like:
- `Edge -> PlaybackAPI` (30 ms)
- `PlaybackAPI -> Auth` (10 ms)
- `PlaybackAPI -> Manifest` (80 ms)
The trace UI can immediately show “Manifest was slow” without opening 10 dashboards.

### Context propagation (how spans become one trace)

**What it is:** Passing trace IDs and span IDs across service boundaries, usually via HTTP headers.
**Why it matters here:** If even one hop drops the headers, the trace breaks into disconnected fragments and you lose causality.
**How it works (tiny example):** Service A calls B and includes `x-b3-traceid`.
B reads that header and uses it so its spans attach to the same trace.

### B3 headers (Zipkin’s propagation format)

**What it is:** A conventional set of HTTP headers (B3) encoding trace and sampling context.
**Why it matters here:** Netflix standardized on B3 so many runtimes can interoperate consistently.
**How it works (tiny example):** An HTTP request might include:
`x-b3-traceid: 463ac35c9f6413ad`, `x-b3-spanid: a2fb4a1d1a96d312`, `x-b3-sampled: 1`.

🧠 Engineering knowledge: the four headers and what each hop does with them:

| Header | Meaning | Changes per hop? |
|---|---|---|
| `X-B3-TraceId` | ID of the whole request tree (64 or 128 bit hex) | No, copied unchanged |
| `X-B3-SpanId` | ID of the current operation | Yes, each hop mints a new one |
| `X-B3-ParentSpanId` | The caller's span ID | Yes, set to the inbound SpanId |
| `X-B3-Sampled` | `1` = record this trace, `0` = don't | No, the first service decides |

Worked hop: the API gateway receives a play request with no headers. It starts trace `463ac35c…` with span `a2fb…` and decides `sampled=1`. When it calls the playback service, it sends TraceId `463ac35c…`, ParentSpanId `a2fb…`, and a new SpanId `b7c9…`. The playback service does the same toward the license service. Edgar later joins all spans sharing TraceId `463ac35c…` into one tree. If a single hop forgets to forward the headers, the tree splits into two disconnected traces.

### Sampling: head vs tail (the reliability vs cost knob)

**What it is:** Choosing which traces to keep so you don’t drown your services and storage systems.
**Why it matters here:** Netflix wants troubleshooting reliability (find the broken request) without harming mission-critical streaming services.
**How it works (tiny example):**
- Head sample at 1%: only 1 in 100 requests is traceable end-to-end.
- Tail sample errors: store the 100% of traces that contain an error tag, drop the rest.

### Stream processing and backpressure (why “just write spans” isn’t enough)

**What it is:** A pipeline that transports spans, aggregates them into traces, and applies filtering, while controlling overload.
**Why it matters here:** Traces arrive as many small span events; you need buffering + scaling + overload safety.
**How it works (tiny example):** If Cassandra slows down, a backpressure-aware system can buffer and/or slow ingestion rather than crashing the producer services.

### Cassandra compaction and compression (why storage cost is tricky)

**What it is:** Cassandra writes immutable SSTables and later compacts (merges) them; compression reduces bytes stored and bytes read/written.
**Why it matters here:** Trace workloads are write-heavy; compaction and I/O can dominate cost.
**How it works (tiny example):** If a 2 KB span record compresses to 1 KB with Zstd, you roughly halve storage and potentially reduce I/O, but you pay CPU to compress/decompress.

## 2. The problem

📄 From the source: Netflix needed to answer per-member, per-session questions (“Why didn’t this title play?”) in a microservices environment.
The request path spans many systems (client app, CDN, backend services).

📄 From the source: The previous troubleshooting workflow was manual and slow:
- Pull logs and metadata from many services
- Try to reconstruct the session by hand
- Hope you assembled enough pieces to see the failure

📄 From the source: Requirements and constraints implied by the post:
- **Functional**: reconstruct a streaming session from a stable ID, show topology/retries/errors/latency, and join with logs/metadata.
- **Non-functional**: safe to deploy in mission-critical services, work across polyglot runtimes, handle large data volume, and keep storage cost manageable.

📄 From the source: The key tension is that traces are most useful when you can reliably find the request you care about, but capturing everything increases overhead and storage cost.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Services["Netflix services (polyglot runtimes)"]
    SVC["Streaming microservices\n(Java, Node, etc.)"]
    TR["Zipkin-compatible tracer\n(B3 propagation + tags)"]
    SVC -->|"instrumentation"| TR
  end

  TR -->|"spans"| AG["Trace collection agent"]
  AG -->|"publish spans"| M1["Mantis job #1\nbuffer spans by trace"]
  M1 -->|"grouped traces/spans"| M2["Mantis job #2\ntail sample + rules filter"]
  M2 -->|"write kept traces"| CAS["Cassandra\n(lookup-based trace store)"]

  CAS -->|"query by tags/time/IDs"| ED["Edgar UI\n(troubleshooting experience)"]

  %% Future direction in the source
  CAS -->|"compacted files (planned)"| S3["S3 (tiered storage)\nlong retention"]
  ED -->|"deep links via consistent tags"| OBS["Monitoring/deploy systems"]
```

In one sentence: Netflix standardized instrumentation (B3 + tags), used Mantis to transport and filter large trace volumes safely, and stored traces in a write-optimized Cassandra design to power Edgar’s “find the exact broken session” workflow at scale.

## 4. How it works — step by step

We’ll trace one concrete example end-to-end:
**Member presses Play on “Tiger King” on a phone, but playback fails**.

### Running example: concrete trace context

💭 Assumption / hypothetical: A trace header set for the request:
- `x-b3-traceid: 463ac35c9f6413ad`
- `x-b3-spanid: a2fb4a1d1a96d312`
- `x-b3-parentspanid: 0000000000000000` (root span)
- `x-b3-sampled: 1` (keep)

### Numbered flow

1. 📄 From the source: The first service hop generates/receives trace context and propagates it via B3 headers.
2. 📄 From the source: Each service creates spans for internal work and downstream calls, adding tags like `service`, `ASG`, and `container_id`.
3. 📄 From the source: Spans are emitted to a trace collection agent, which publishes them into Mantis.
4. 📄 From the source: Mantis job #1 buffers spans for a time window to collect “all spans for a trace” together.
5. 📄 From the source: Mantis job #2 consumes buffered traces/spans and applies:
   - Tail sampling decisions
   - Rules-based filtering for “interesting traces” (errors/warnings/retries)
6. 📄 From the source: Kept traces are written to Cassandra using lookup-friendly indices.
7. 📄 From the source: Edgar queries Cassandra for the trace(s) tied to the streaming session, then joins with log data using consistent tags and identifiers.
8. 📄 From the source: Edgar visualizes the service call graph and highlights errors/retries/latency outliers so on-call engineers can quickly see where playback failed.

### Sequence diagram: request to storage to query

```mermaid
sequenceDiagram
  participant Phone as Phone app
  participant Edge as Edge gateway
  participant Playback as Playback API
  participant Auth as Auth service
  participant Manifest as Manifest service
  participant Agent as Trace agent
  participant Job1 as Mantis job 1
  participant Job2 as Mantis job 2
  participant Cass as Cassandra
  participant Edgar as Edgar UI

  Phone->>Edge: GET /play?title=TigerKing with B3 headers
  Edge->>Playback: Forward request with B3 headers
  Playback->>Auth: Check entitlement with propagated context
  Auth-->>Playback: 200 OK or error tag
  Playback->>Manifest: Fetch manifest
  Manifest-->>Playback: Error or slow response
  Playback-->>Edge: Playback failure response

  Playback->>Agent: Emit spans with tags (service, ASG, container)
  Agent->>Job1: Publish spans stream
  Job1->>Job2: Buffered spans grouped by trace
  Job2->>Cass: Write kept trace records

  Edgar->>Cass: Query trace by session ID and tags
  Cass-->>Edgar: Return spans and topology
```

## 5. Deep dive — internals

### Tracer library integration and safety

In simple terms: Netflix needed tracing libraries that wouldn’t destabilize mission-critical services, while still capturing consistent context across many runtimes.

📄 From the source: Tracer libraries intercept requests, so the first engineer question was “how will it impact our service?”

🧠 Engineering knowledge: The typical overhead risks come from:
- Extra CPU for span creation and serialization
- Extra allocations (GC pressure in managed runtimes)
- Extra network I/O to export spans
- Latency impact if span export is synchronous

🧠 Engineering knowledge: A “safe” tracer integration usually:
- Exports spans asynchronously
- Uses bounded queues (drop or backpressure, but don’t OOM)
- Minimizes per-request allocations
- Has feature flags and gradual rollouts

📄 From the source: Netflix’s integrations also inject standard infra tags.
Those tags are what make later correlation and deep linking feasible.

💭 Assumption / hypothetical: Example span tags emitted by a runtime integration:

| Tag | Example | Why it helps |
|---|---|---|
| `service` | `playback-api` | Filter/query by service ownership. |
| `asg` | `playback-api-prod-usw2-v042` | Tie behavior to deployments and scaling events. |
| `container_id` | `i-0abc123` | Deep link to host/container logs and metrics. |
| `error` | `true` | Make “interesting traces” easy to find. |
| `retry_count` | `2` | Identify unstable dependencies and tail-filter candidates. |

### Context propagation with B3 headers

In simple terms: A trace is only as good as its propagation, so Netflix standardized on B3 and enforced correctness across old and new services.

📄 From the source: Netflix adopted Zipkin’s B3 HTTP header propagation mechanism.

🧠 Engineering knowledge: Propagation has two parts:
- **Extract** incoming context from headers
- **Inject** outgoing context into downstream calls

🧠 Engineering knowledge: The most common failure is “missing injection” in one HTTP client library, which breaks traces at that hop.
Netflix’s emphasis on “paved road” runtime integrations is a practical way to reduce those gaps.

💭 Assumption / hypothetical: A minimal B3 propagation snippet (conceptually):

| Operation | What happens |
|---|---|
| Extract | Read `x-b3-traceid`, `x-b3-spanid`, `x-b3-sampled` from inbound request. |
| Create child span | New `spanid` becomes child of inbound `spanid`. |
| Inject | Add updated B3 headers on outbound request. |

### Sampling policy: why “just sample 1%” breaks troubleshooting

In simple terms: Troubleshooting wants “the exact broken request”, so Netflix combined forced-keep rules with random sampling to manage cost while retaining reliability where it matters.

📄 From the source: Lenient sampling (recording too much) increases resource use and can degrade streaming service performance.
Strict sampling makes traces unreliable for troubleshooting.

📄 From the source: Netflix used a hybrid head-based sampling approach:
- Record 100% for a configurable set of requests
- Randomly sample other traffic

🧠 Engineering knowledge: Why head sampling is operationally attractive:
- One decision early means downstream services don’t need to re-decide
- You avoid partial traces (some spans missing) if the decision propagates

🧠 Engineering knowledge: Why tail sampling complements it:
- Errors are rare, but highly valuable
- You can preferentially store “bad” traces without storing every “good” one

💭 Assumption / hypothetical: Example policy table:

| Request class | Head decision | Tail decision | Result |
|---|---:|---:|---|
| Playback start / manifest | Keep 100% | Keep if error, warning, retry, or rare path | Near-complete coverage for troubleshooting. |
| Auxiliary batch job | Sample 0.1% | Keep only errors | Very low volume, still catches failures. |
| Internal health check | Drop | Drop | Avoid noise and cost. |

### Mantis pipeline: buffering and tail decisions

In simple terms: Spans arrive as a stream, so Netflix used Mantis to buffer spans by trace, then apply tail sampling and write out only what they needed.

📄 From the source: Netflix chose Mantis for backpressure-aware, scalable stream processing.

📄 From the source: Their agent publishes spans into Mantis using the Mantis Publish library.

📄 From the source: Pipeline structure:
- Job 1 buffers spans for a time period to gather all spans for a trace
- Job 2 consumes Job 1 output, tail-samples, and writes to storage

🧠 Engineering knowledge: Buffering is necessary because spans for one trace are produced by many services and arrive out of order.
Without buffering, a “tail” decision might miss a late-arriving error span.

💭 Assumption / hypothetical: A safe buffering design uses:
- A trace key (trace ID) → list of spans
- An expiry timer (flush after \(T\) seconds)
- A max size guard (flush early or drop to prevent unbounded memory)

```mermaid
flowchart TD
  IN["Span stream\n(trace_id, span_id, tags, timestamps)"] --> BUF["Job 1 buffer\nkeyed by trace_id"]
  BUF -->|"flush on timer or completion"| AGG["Trace bundle\n(all spans we saw)"]
  AGG --> DEC["Job 2 decision\nrules + tail sample"]
  DEC -->|"keep"| OUT1["Write to Cassandra"]
  DEC -->|"drop"| OUT2["Discard or downsample stats"]
```

### Cassandra storage: write-heavy, lookup-friendly

In simple terms: Netflix moved from Elasticsearch (index-heavy) to Cassandra (write-friendly) and leaned on simple lookup indices to keep reads fast.

📄 From the source: Elasticsearch became painful under high write rates and indexing overhead, degrading read/write performance.

📄 From the source: Cassandra handled high ingestion rates better, and “simple lookup indices” maintained acceptable read latency.

🧠 Engineering knowledge: Cassandra design starts from query patterns.
For tracing, common access patterns are:
- Fetch trace by trace ID
- Fetch traces for a session/user/service over a short time window

💭 Assumption / hypothetical: A plausible wide-row model:

| Table | Partition key | Clustering | Value |
|---|---|---|---|
| `traces_by_trace_id` | `trace_id` | `span_start_time` | span payloads/tags |
| `trace_ids_by_session_hour` | `(session_id, hour_bucket)` | `start_time` | trace IDs for a session window |
| `trace_ids_by_service_hour` | `(service, hour_bucket)` | `start_time` | trace IDs to support service-centric queries |

🧠 Engineering knowledge: Why “simple lookup indices” matter:
- Cassandra excels at predictable primary-key reads and sequential scans within a partition
- It does poorly with ad-hoc secondary-index searches at high cardinality
So “index” tables are often implemented as explicit primary-key tables, not general-purpose inverted indexes.

### Storage cost optimization: EBS, TWCS, and Zstd

In simple terms: Netflix cut cost by moving Cassandra storage to cheaper, resizable EBS volumes, tuning compaction to reduce I/O, and compressing data to store fewer bytes.

📄 From the source: Netflix switched from SSD instance store to EBS so they could expand capacity without adding nodes.

📄 From the source: Netflix tuned TWCS to reduce SSTable write and merge operations, lowering EBS I/O rate.
This also reduced replication traffic because SSTables were created less often.

📄 From the source: Enabling Zstd block compression reduced trace data file size by half.

📄 From the source: Netflix reports the combined effect: **71% less cost** and **35x more data stored** than before.

🧠 Engineering knowledge: Intuition for why compaction tuning matters:
- Compaction is write amplification: you write data once, then re-write it during merges
- If merges happen too often, storage I/O and costs explode

💭 Assumption / hypothetical: A simplified “write amplification” sketch:

| Scenario | New data written | Compaction rewrites | Total bytes written |
|---|---:|---:|---:|
| Poor TWCS tuning | 1 TB/day | 2 TB/day | 3 TB/day |
| Better TWCS tuning | 1 TB/day | 0.5 TB/day | 1.5 TB/day |

(Numbers above are illustrative only; Netflix does not publish these exact volumes in the post.)

### Rules-based tail filtering: keep what users look at

In simple terms: Netflix noticed most traces are never viewed, so they drop likely-uninteresting traces after they’ve seen the full trace, keeping storage focused on errors and rare paths.

📄 From the source: Edgar users explored less than 1% of collected traces.

📄 From the source: Netflix’s storage Mantis job applies a simple rule-based filter that inspects all buffered spans in a trace for warnings, errors, and retry tags.

📄 From the source: This tail-based approach reduced trace volume by **20%** without impacting user experience.

🧠 Engineering knowledge: Tail filters trade:
- **False negatives**: you might drop a trace a future user would want
- **False positives**: you might keep traces that are “noisy” but not useful

💭 Assumption / hypothetical: Example rules, expressed as pseudocode:

```text
KEEP(trace) if any span has (error == true)
KEEP(trace) if any span has (warning == true)
KEEP(trace) if any span has (retry_count > 0)
KEEP(trace) if call_path is in rare_path_allowlist
DROP(trace) otherwise
```

📄 From the source: Netflix mentions ML-based classification as a future opportunity for more reduction.

### Tiered storage and a data gateway (future direction)

In simple terms: Netflix expects 10x growth, so they are prototyping a gateway that keeps only “hot” recent traces in Cassandra and moves older data to cheap object storage.

📄 From the source: Netflix is experimenting with tiered storage and a data gateway that:
- Abstracts read/write complexity across tiers
- Routes new data to Cassandra
- Transfers compacted Cassandra data files to S3
- Retains last few hours in Cassandra and older data in S3

🧠 Engineering knowledge: A gateway can keep application query logic stable while backend storage evolves.
The hard parts are indexing and query latency on the cold tier (S3), which often requires:
- Precomputed indexes
- Partitioned files
- Caching for common queries

```mermaid
flowchart LR
  Ingest["Ingested traces"] --> GW["Data gateway\n(single query interface)"]
  GW --> Hot["Hot store\nCassandra (hours)"]
  GW --> Cold["Cold store\nS3 (days/weeks)"]
  UI["Edgar queries"] --> GW
```

## 6. Scaling & performance math

💭 Assumption / hypothetical: To reason about why Netflix cared so much about sampling and storage costs, assume:
- \(R = 50{,}000\) traced requests/sec across a set of critical services (peak)
- Average spans per request \(S = 20\)
- Average encoded span size \(B = 700\) bytes after compression (order-of-magnitude)

Then span ingest rate is:
\(R \times S = 50{,}000 \times 20 = 1{,}000{,}000\) spans/sec.

Daily storage written (ignoring compaction overhead) is:
\(1{,}000{,}000 \times 700 \times 86{,}400 \approx 60\) TB/day.

🧠 Engineering knowledge: Even if your assumptions are off by 10x, the point stands:
“Capture everything forever” becomes infeasible quickly, and the main bottlenecks become:
- Tracer overhead in services (CPU/mem/network)
- Stream processing fan-in/buffering cost
- Storage write throughput and compaction I/O

📄 From the source: Netflix’s strategy targets the bottlenecks directly:
- Hybrid head sampling limits overhead where tracing is less valuable
- Tail rules drop low-value traces
- Cassandra replaces Elasticsearch to handle heavy ingest
- TWCS + EBS + Zstd reduces I/O and storage cost dramatically (reported 71% lower cost, 35x retention)

💭 Assumption / hypothetical: What changes at 10x scale (Netflix’s stated concern):
- If the new user experiences require 10x more stored traces, Cassandra-only cost growth is near-linear without further changes.
- Tiering cold traces to S3 can bend the curve by shifting most bytes to cheap storage, but it adds complexity in indexing and query latency.

## 7. Design decisions & alternatives

### Why Zipkin-style instrumentation (and what else could have worked)

📄 From the source: Netflix picked OpenZipkin due to better integration with Spring Boot and readiness by 2017.

🧠 Engineering knowledge: Plausible alternatives and tradeoffs:

| Option | Pros | Cons | When you’d choose it |
|---|---|---|---|
| Zipkin (B3) | Mature ecosystem, simple model, good Java support | Not the “standard” API today | When you want proven instrumentation with low friction. |
| OpenTelemetry | Standardizing traces/metrics/logs, broad vendor support | Migration complexity if you already have Zipkin semantics | When you want an industry standard and unified telemetry. |
| Jaeger | Strong UI and ecosystem | Different propagation formats and integrations | When you want Jaeger’s storage and UI tradeoffs. |

### Why Mantis (and what else could have worked)

📄 From the source: Mantis was chosen for backpressure-aware operational stream processing and scalability.

🧠 Engineering knowledge: Generic alternatives:
- Kafka + stream processing (Flink/Spark Streaming)
- Kinesis + Lambda/managed processing

The key design need is not “a queue”, but the ability to buffer by trace, scale out independently, and protect upstream services from overload (backpressure).

### Why Cassandra over Elasticsearch for traces

📄 From the source: Elasticsearch indexing overhead and performance degradation under high ingest forced a migration.

🧠 Engineering knowledge: Alternatives include:

| Store | Strength | Weakness | Fit for traces |
|---|---|---|---|
| Elasticsearch | Flexible search over tags | Indexing cost, write amplification | Good for low/moderate ingest, expensive at high volume. |
| Cassandra | High write throughput, predictable key lookups | Requires careful data modeling | Strong choice for write-heavy, time-bucketed lookups. |
| Columnar analytics store | Great for aggregate queries | Often not ideal for high-QPS point lookups | Useful for analytics dashboards, not primary troubleshooting UI. |
| Object storage + query engine | Very cheap bytes | Harder to get low latency without indexes | Great as cold tier, not hot tier. |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Tracer overhead too high | Elevated p99 latency, CPU spikes in streaming services | Member playback degradation | Reduce sample policy, disable features, rollback | Performance testing, async export, bounded queues, phased rollout |
| Broken B3 propagation on one hop | Traces fragment, missing spans, “unknown parent” | Edgar graphs misleading, debugging slower | Fix runtime integration, redeploy | Standardized “paved road” libs, automated propagation tests |
| Mantis backpressure or pipeline lag | Consumer lag metrics, publish errors | Delayed trace availability in Edgar | Scale Mantis jobs, increase buffers | Backpressure-aware design, capacity planning, per-stage autoscaling |
| Buffer memory blowup in Job 1 | OOM, restarts, missing traces | Trace loss, noisy pipelines | Reduce buffer window, add caps | Memory guards, partial flush policies, load shedding |
| Cassandra hot partitions | Uneven latency, node overload | Slow Edgar queries and/or ingest | Rebalance, redesign partition keys | Time bucketing, cardinality-aware keys, shard heavy keys |
| Compaction backlog | Rising SSTable count, increased read latency | Higher I/O cost, worse tail latency | Tune TWCS, add capacity | TWCS tuning, compaction monitoring, predictable TTL windows |
| EBS throttling | EBS IOPS/throughput alarms | Higher write latency, timeouts | Increase provisioned IOPS, tune writes | Right-size volumes, reduce write amplification via compaction tuning |
| Tail filter drops a “needed” trace | Support ticket: trace missing | Lower trust in Edgar | Adjust rules, add allowlists | Evaluate false negatives, periodic sampling for baseline coverage |
| Tiered storage gateway complexity | Increased query latency or bugs | User experience regressions | Roll back to hot-only reads | Gradual rollout, caching, clear SLOs, test cold-tier queries |

## 9. Critical evaluation

**Strengths**
- 📄 From the source: Focuses on trust and operational empathy: safe tracer integration in mission-critical services.
- 📄 From the source: Sampling is treated as a first-class policy problem, not an afterthought.
- 📄 From the source: The storage evolution shows pragmatic learning: Elasticsearch was flexible, then Cassandra for sustained ingest, then tiering for 10x growth.

**Risks / hidden assumptions**
- 🧠 Engineering knowledge: Hybrid head-based sampling still requires careful definition of “must keep” request classes.
If that set misses an important troubleshooting case, reliability suffers.
- 🧠 Engineering knowledge: Rules-based “interesting trace” filters can miss non-error performance issues (slow traces without explicit tags).
- 💭 Assumption / hypothetical: Cassandra schemas for trace queries can become complex as user experiences diversify; keeping reads fast may require multiple derived index tables.

**Potential improvements (clearly labeled)**
- 💭 Assumption / hypothetical: Add “slow trace” tail rules (keep traces whose critical path latency exceeds a percentile baseline) to catch performance incidents without explicit errors.
- 💭 Assumption / hypothetical: Use ML classification as Netflix suggests, but with strong guardrails: always keep explicit errors and keep a small random baseline sample to detect drift.

## 10. Interview angle (Staff / Principal)

### How to present this design

Explain the problem as a reliability + productivity story:
“We need to reliably reconstruct a single broken request across microservices, but we can’t afford to trace everything forever. So we standardize propagation, stream-process spans with buffering and tail decisions, and store traces in a write-optimized system with cost controls.”

### Follow-up questions (with answers)

**Q1: Why is context propagation the first thing you standardize?**  
**A:** Because without consistent propagation, your trace graph is fragmented and misleading. The entire system’s value collapses if trace IDs don’t traverse every hop.

**Q2: Head sampling vs tail sampling, which one is “better”?**  
**A:** Neither is universally better. Head sampling is simpler and consistent but can miss rare failures. Tail sampling can preferentially keep errors but requires buffering and can be more complex. Netflix combines both for reliability and cost.

**Q3: Why did Elasticsearch fail for trace storage at scale?**  
**A:** Trace ingest is extremely write-heavy. Elasticsearch indexing builds expensive structures during ingest, which can degrade performance under sustained high write rates. Cassandra trades flexible search for predictable key-based reads and high ingest throughput.

**Q4: How would you design Cassandra keys for trace queries?**  
**A:** Start from query patterns: fetch-by-trace-id and fetch-by-session/time window. Use explicit “index tables” with partition keys that avoid hot spots (e.g., time buckets) and keep partitions bounded.

**Q5: How do you keep tracer overhead from harming production latency?**  
**A:** Async export, bounded buffers, efficient serialization, sampling policies, and staged rollouts. Measure p99 impact and have kill switches.

**Q6: What’s hard about tiered storage (Cassandra + S3)?**  
**A:** Indexing and latency. S3 is cheap but not a low-latency query store. The gateway must maintain indexes, caching, and clear SLOs while hiding tier complexity from users.

### Common mistakes

- Treating sampling as “set it to 1%” without aligning to troubleshooting reliability needs.
- Ignoring propagation correctness across heterogeneous clients and legacy code.
- Picking storage before you understand query patterns.
- Forgetting that compaction/write amplification can dominate Cassandra cost.

## 11. Key insights & reusable patterns

- **Observability ROI depends on trust**: if the trace you need is missing, the tool gets abandoned.
- **Sampling is a product decision as much as a technical one**: what questions must always be answerable?
- **Chained stream-processing stages scale better**: separate buffering/aggregation from filtering/writing so you can scale bottlenecks independently.
- **Cost work is performance work**: compaction tuning, compression, and storage tiering directly affect reliability and retention.

## 12. Common misconceptions

- “Distributed tracing is just logging but with IDs.”  
  It’s more: it encodes causality (parent/child), timing, and cross-service topology.

- “If you use tail sampling, you don’t need head sampling.”  
  Tail sampling still needs buffering and can’t always see “the full trace” in time; head sampling sets consistent end-to-end intent early.

- “Cassandra automatically makes tracing cheap.”  
  Cassandra can ingest well, but compaction, schema design, and hot partitions can make it expensive if mis-tuned.

## 13. Revision cheat sheet

- **Tracing primitives**: trace = spans + shared trace ID, span = timed unit of work with parent/child links.  
- **Propagation**: standardize B3 (or another format) and test it across every runtime/client.  
- **Sampling**: head sampling sets early policy, tail sampling keeps errors/rare paths after buffering.  
- **Pipeline**: agent → stream processor (buffer by trace) → decision (tail rules) → storage.  
- **Storage evolution**: Elasticsearch (flexible) → Cassandra (ingest) → optimize compaction/compression → tier to S3 for 10x.  
- **Cost levers**: reduce bytes (compression), reduce write amp (TWCS), reduce kept traces (filters), move cold data (S3).  

## 14. Self-test questions

1. Why does missing context propagation at one hop break troubleshooting value?
<details><summary>Answer</summary>
Because spans downstream of the broken hop no longer share the same trace ID/parent links, so you can’t reconstruct causality or latency across the full request path.
</details>

2. What is the core tradeoff in sampling for troubleshooting tools like Edgar?
<details><summary>Answer</summary>
Reliability vs cost. You want the exact broken request to be traceable (high reliability), but capturing everything increases overhead in services and storage cost.
</details>

3. Why does tail sampling require buffering spans?
<details><summary>Answer</summary>
Because you can only decide whether a trace is “interesting” after seeing enough spans (e.g., the error span). Spans arrive out of order and from many services.
</details>

4. What made Elasticsearch painful for Netflix’s trace storage use case?
<details><summary>Answer</summary>
High write rates plus indexing overhead increased operational burden and degraded both reads and writes as volume increased.
</details>

5. What does TWCS tuning change in Cassandra, and why does it affect cost?
<details><summary>Answer</summary>
It changes compaction behavior for time-windowed data, reducing SSTable merges and write amplification, which lowers disk I/O and therefore cost, especially on EBS.
</details>

6. Why might a rules-based “keep only errors” filter be dangerous?
<details><summary>Answer</summary>
It can drop performance or correctness issues that don’t manifest as explicit error tags, reducing trust in the tool and making some incidents harder to debug.
</details>

7. What is the operational reason to prefer EBS over SSD instance store for Cassandra nodes?
<details><summary>Answer</summary>
EBS volumes can be resized without reprovisioning the node, letting you expand storage capacity without adding nodes.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + date + author | Building Netflix’s tracing infra for Edgar, Oct 19 2020 | Header; 📰 retelling |
| Tiger King member tweet | Example member issue that on-call must troubleshoot | 📰; §4 running example |
| Motivation / prior state | Engineers sifted metadata/logs across microservices, manual reconstruction | 📰; §2 |
| Need session/request ID | A stable ID lets tracing reconstruct topology/retries/errors/latency | 📰; §2; §4 |
| Join traces with logs/metadata | Traces become thread to add context via joins | 📰; §4; §5 tracer tags |
| Figure 1 caption | “Troubleshooting a session in Edgar” | 📰 (noted as embedded media); diagrams in §3/§4 |
| OSS maturity timeline | Started with Netflix-specific Java tracing, by 2017 OpenTracing/Zipkin matured | 📰 |
| Choose OpenZipkin | Better Spring Boot integrations | §7 (Zipkin decision); 📰 |
| Infra grouped into 3 sections | instrumentation, stream processing, storage | 📰; §3 diagram |
| Instrumentation concern | “how will it impact our service?” | §5 tracer integration and safety |
| Context propagation requirement | Passing request context captures causal relationships | §1 propagation prerequisites; §5 propagation |
| Adopt B3 headers | Use Zipkin B3 header propagation | §1 B3 prerequisite; §5 propagation |
| Paved road runtimes | Support Java/Node paved road + freedom for other runtimes | 📰; §5 tracer integration |
| Infra tags injected | service name, ASG, container instance IDs | 📰; §5 tracer tags table |
| Why sampling matters | Controls recorded/transported/stored volume and service overhead | 📰; §1 sampling; §6 math |
| Heavily sampled unreliable | If sampled too much, you might miss the trace you need | §5 sampling; §2 problem |
| Hybrid head-based sampling | 100% for configurable set, random sampling otherwise | 📰; §5 sampling table |
| Mantis selected | Backpressure-aware scalable processing backbone | 📰; §5 Mantis |
| Agent publishes via Publish lib | Collection agent transports traces to Mantis | 📰; §5 Mantis pipeline |
| Buffer spans in job 1 | Collect all spans for a trace in the first job | §5 Mantis pipeline; diagram |
| Tail sample + write in job 2 | Second job tail samples and writes to storage | §5 Mantis pipeline |
| Raven + MQL | Real-time ad-hoc exploration in Raven with MQL | Keywords table; 📰 |
| Started with Elasticsearch | Flexible model and querying | 📰; §5 Cassandra vs ES |
| Elasticsearch pain | Indexing overhead + high write rate degraded read/write | 📰; §5 storage |
| Migrate to Cassandra | Handle high ingest with acceptable read latency via lookup indices | 📰; §5 Cassandra model |
| Need sub-linear cost | Storage cost must not grow linearly with stored volume | 📰; §6; §9 |
| Optimization strategy list | EBS vs SSD, compression, rules-based filters | 📰; §5 storage optimization |
| EBS resize benefit | Increase capacity without new nodes | 📰; §5 storage optimization |
| 2019 CDE benchmark | CDE benchmarked EBS and migrated clusters | 📰 |
| Table 1. Timeline of Storage Optimizations | 2017 ElasticSearch → 2018 Cassandra SSD → 2019 Cassandra EBS → 2020 compression + rule filtering → 2021 tiered storage | 📰 (table after Zstd paragraph) |
| TWCS tuned | Reduced SSTable writes/merges and EBS I/O | 📰; §5 storage optimization |
| Reduced replication traffic | Fewer SSTables reduced replication network traffic | 📰; keywords; §5 |
| Zstd enabled | Reduced trace file size by half | 📰; §5 storage optimization |
| Reported results | 71% less cost and 35x more data stored | 📰; TL;DR; §5 |
| Users explore <1% traces | Most traces never viewed | 📰; §5 filtering |
| Rules filter definition | “Interesting traces” have warnings/errors/retry tags | 📰; §5 filtering |
| Tail filter benefit | Reduced trace volume by 20% | 📰; TL;DR; §5 |
| ML classification opportunity | Possible future improvement | §5 filtering; §9 improvements |
| 10x future pressure | New experiences might require 10x storage | 📰; §6; §5 tiered storage |
| Tiered storage gateway idea | Query interface, write to Cassandra, move compacted files to S3 | 📰; §5 tiered storage diagram |
| Secondary advantages list | Health monitoring, chaos/FIT, regional evacuation, A/B cost | 📰 (secondary advantages) |
| What’s next list | DX, analytics, correlate metrics/logging/tracing | 📰 final paragraphs; §11 |

## References

- [Building Netflix’s Distributed Tracing Infrastructure](https://netflixtechblog.com/building-netflixs-distributed-tracing-infrastructure-bb856c319304)
- [Edgar: Solving Mysteries Faster with Observability](https://netflixtechblog.com/edgar-solving-mysteries-faster-with-observability-e1a76302c71f)
