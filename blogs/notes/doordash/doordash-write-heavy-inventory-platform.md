# How DoorDash designed a successful write-heavy scalable and reliable inventory platform — Explained

> **Source:** [How DoorDash designed a successful write-heavy scalable and reliable inventory platform](https://careersatdoordash.com/blog/how-doordash-designed-a-successful-write-heavy-scalable-and-reliable-inventory-platform/) · DoorDash · May 10, 2023
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** The article text was provided from a local cached copy (`sources/cache/doordash-write-heavy-inventory-platform.md`). Inline images (Figures 1–8) were not captured, so diagrams/charts below are recreated from the text. The post references other DoorDash articles (DashMart changefeed, Fulfillment CockroachDB scaling) and CockroachDB documentation, but those linked pages were not included in the cached source.
> **Reading time:** ~40 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: DoorDash expanded from restaurant delivery into Convenience and Grocery (CnG). That expansion changed inventory size from **tens of items** to **tens of thousands of items per store**, across **tens of thousands of stores**, with refreshes happening multiple times per day.

📄 From the source: DoorDash uses two related concepts:
- **Inventory**: store-specific items plus store-specific attributes, especially **price** and **availability**.
- **Catalog**: attributes usually shared across all stores of a business.
Customers see a combined view (inventory + catalog).

📄 From the source: Inventory updates reach DoorDash three ways:
- automated ingestion of merchant flat files
- internal operators updating via tools
- “in-the-field” signals from the Dasher app
At this scale, refreshing can involve **more than a billion items/day**.

📄 From the source: The team built a **write-heavy inventory ingestion platform** to process that volume reliably so customers see accurate, fresh sellable items.

📄 From the source: Requirements for the “ideal platform” are high scalability, high reliability (valid updates eventually processed), low latency (short receive-to-customer gap), and high observability (item-level history + explain why an item is not shown).

📄 From the source: Their ingestion system is asynchronous. A **gRPC API controller** receives/validates signals, then most processing happens in **Cadence workflows**. They persist the **raw feed** they received (for observability, troubleshooting, and downstream read use cases, like a merchant-facing inventory manager).

📄 From the source: Processing includes (a) **hydration** (enrich raw inventory with catalog attributes from a sister-team service), (b) **price calculation** using external configuration (example: weighted items like bananas derived from unit price and average weight), (c) an **out-of-stock predictive classification model** trained from historical orders and INF (item-not-found) signals, and (d) **guardrails** that detect and block dangerous errors (example: bananas accidentally priced at $300 instead of $3.00 due to conversion bugs).

📄 From the source: Observability is multi-sink:
- item-level processing details → Kafka → Flink → Snowflake
- store-level aggregated details → CockroachDB table
- input/output payloads → S3

📄 From the source: Cadence provides durability for long-running ingestion: automatic retries (with max-attempt control) and heartbeats (worker liveness signals).

📄 From the source: After an MVP that prioritized correctness, they iterated to remove bottlenecks:
- switched from item-level API calls to a batch API per store update
- optimized CockroachDB tables: natural composite keys, index cleanup, fewer columns via JSONB, TTL on fast-growing tables
- moved dependency reads to store-level batches
- aggregated DB writes
- crucially, rewrote “batched UPSERT statements” into **one multi-row UPSERT**, yielding big improvements: **75%** lower per-item processing time, **99%** lower storage QPS, **50%** lower storage CPU

📄 From the source: Key takeaways: build dashboards early, store data in a shape that matches read/write patterns (they mention menu-as-tree for serving vs item-based for ingestion), batch in API and DB, use async processing with per-unit SLAs (near-real-time is fine for many cases), follow DB best practices, and keep indexes concise.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| CnG | Convenience and Grocery, DoorDash’s line with very large per-store item assortments. |
| Inventory | Store-specific item list plus store-specific attributes like price and availability. |
| Catalog | Shared item attributes used to enrich raw inventory into a customer-facing view. |
| Ingestion pipeline | The async processing path that validates/enriches updates and writes the serving source. |
| Write-heavy | Workload dominated by updates/upserts, often bottlenecked by DB statement overhead and indexes. |
| Cadence | Workflow orchestrator used to run stateful, durable background jobs with retries and heartbeats. |
| Workflow | Durable state machine for multi-step processing that survives crashes and retries safely. |
| Heartbeat | Periodic liveness signal from a worker to Cadence, used to detect stuck/crashed work. |
| gRPC | Schema-driven RPC used by the platform’s controller endpoint. |
| Raw feed | Unmodified merchant payload persisted for replay/troubleshooting and downstream reads. |
| Hydration | Enriching inventory rows with catalog attributes fetched from a separate service. |
| Price calculation | Per-item computation driven by external configuration, especially for weighted items. |
| INF | Item-not-found signal from Dashers when they can’t locate an item in-store. |
| Out-of-stock classifier | Predictive model that estimates availability using historical orders and INF. |
| Guardrails | Best-effort safety checks that detect/block suspicious updates like extreme price spikes. |
| Kafka | Append-only event log used to publish item-level processing details for analytics/forensics. |
| Flink | Stream processing job reading Kafka events and writing derived results to Snowflake. |
| Snowflake | Analytics warehouse used for querying item-level processing history. |
| S3 | Object storage used for raw input and output/debug payload persistence. |
| Menu Service | DoorDash serving system that ultimately provides customer-facing store views. |
| CockroachDB | Distributed SQL database used for high-write ingestion tables and operational aggregates. |
| Natural composite primary key | Primary key built from business identifiers (e.g., merchant+store+item), not auto-increment. |
| Hotspot | A small key-range receiving disproportionate writes, often caused by monotonic keys. |
| JSONB | Column type used to pack multiple frequently updated attributes into one column. |
| TTL | Time-to-live deletion policy for fast-growing tables that don’t need long retention. |
| QPS | Queries per second, used here as a measure of storage request load. |
| JDBI | Java DB access library used as the service’s interface layer to CockroachDB. |
| `@SqlBatch` | JDBI batching feature that can still send many individual statements to the DB. |
| UPSERT | Insert-or-update statement used to apply updates safely (especially under retries). |
| Multi-row UPSERT | One UPSERT statement with many value tuples, reducing parse/plan/exec overhead. |

## TL;DR (5 bullets max)

- **Problem:** CnG inventory updates can exceed **1B items/day**, and freshness/accuracy matters.
- **Architecture:** async ingestion with persisted raw feeds, Cadence workflows, enrichment/pricing/modeling, CockroachDB writes, and multi-sink observability.
- **Scaling rule:** batch at every boundary (API, dependency reads, DB writes).
- **DB work matters:** keys + indexes + column layout + retention determine whether write-heavy workloads survive.
- **Big win:** rewrite to one multi-row UPSERT led to **75%** lower per-item time, **99%** lower storage QPS, **50%** lower storage CPU.

## 1. Prerequisites — concepts you need first

### Batching (core)

**What it is:** Turning “many small operations” into “one larger operation.” You batch network calls, DB statements, and dependency reads.

**Why it matters here:** The blog’s workload is dominated by store refreshes where the caller already has thousands of items. If you keep the unit of work as “one item,” overhead scales linearly with item count and becomes the bottleneck.

**How it works (tiny worked example):**
- 💭 Assumption / hypothetical: One store refresh contains 30,000 items.
- Item-level API: 30,000 RPCs just to deliver the payload.
- Batch API: 1 RPC, then async processing.
- DB: 30,000 single-row UPSERTs vs 1 multi-row UPSERT with 30,000 tuples.

### Durable workflows with Cadence (core)

**What it is:** A workflow engine runs a stateful job as a durable sequence of steps. If a worker crashes, the workflow continues because state is persisted by the orchestrator.

**Why it matters here:** The ingestion pipeline has multiple steps (persist raw feed, hydrate, price, model, guardrails, write) and many dependencies. Doing that synchronously would be fragile and expensive, and failures would force humans to retry.

**How it works (tiny worked example):**
- Start workflow `RefreshStore(SM-123, raw_s3_key)`.
- Step A: bulk fetch catalog/config.
- Step B: compute outputs.
- Step C: write via UPSERT.
- If Step B crashes halfway, Cadence retries/reschedules without losing the job.

### Idempotency via UPSERT (core)

**What it is:** Idempotent steps can be retried safely. In write paths, UPSERT plus stable keys is a common way to make retries safe.

**Why it matters here:** The blog relies on Cadence retries. Without idempotency, retries could create duplicate rows, double-apply changes, or corrupt item state.

**How it works (tiny worked example):**
- Key: `(merchant_id, store_id, item_id)`.
- First attempt writes `price=3.00` for bananas.
- Retry writes the same logical row again.
- With UPSERT on that key, the final state is still exactly one row with `price=3.00`.

### Keys and indexes in write-heavy tables (core)

**What it is:** Primary keys define physical organization and write distribution. Secondary indexes speed reads but add work on every write.

**Why it matters here:** The blog reports DB access was a major bottleneck. They changed from auto-increment keys to natural composite keys, and cleaned up indexes to match real query patterns.

**How it works (tiny worked example):**
- Auto-increment keys are monotonic, which can cause hotspots in distributed SQL.
- Composite keys like `(store_id, item_id)` align with access patterns like “upsert all items for one store” and “read item by store+item.”
- Removing unused indexes reduces write amplification.

### “Batched statements” vs “one SQL statement” (core)

**What it is:** An app can “batch” by sending many SQL statements in one call, but the DB still parses/plans/executes each statement separately. Query rewriting turns many statements into one statement.

**Why it matters here:** The blog’s biggest performance jump comes from rewriting many UPSERT statements into a single multi-row UPSERT.

**How it works (tiny worked example):**
- Before: `UPSERT row1; UPSERT row2; UPSERT row3;` (3 statements).
- After: `UPSERT (row1),(row2),(row3);` (1 statement).
- Fewer statement boundaries → less DB overhead → lower QPS and CPU.

### TTL for fast-growing operational tables (core)

**What it is:** TTL automatically deletes old rows after a retention window.

**Why it matters here:** High-write ingestion systems generate lots of operational/debug rows. If you keep them forever, storage cost and query latency grow until the table becomes a bottleneck.

**How it works (tiny worked example):**
- Keep item-level troubleshooting rows for 14 days.
- Older rows expire automatically, keeping the “hot” working set small.

## 2. The problem

📄 From the source: CnG inventory is huge and refreshed multiple times per day from three sources (merchant files, ops tools, Dasher signals). With tens of thousands of stores and tens of thousands of items/store, the platform can process **>1B items/day**.

📄 From the source: The platform must be scalable, reliable (valid updates eventually processed), low latency (fresh price/availability), and highly observable (item-level history and explainability for “why not shown”).

🧠 Engineering knowledge: At this scale, the default bottlenecks are (a) per-item network fanout and (b) per-item DB statement overhead, magnified by indexes.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Sources
    S1["Merchant flat files"]
    S2["Ops tools"]
    S3["Dasher signals"]
  end
  S1 --> C["API controller (gRPC)"]
  S2 --> C
  S3 --> C
  C --> R["Persist raw feed (S3)"]
  C --> WF["Cadence workflows"]
  WF --> H["Hydration (catalog)"]
  WF --> P["Price calculation (config)"]
  WF --> M["OOS classifier"]
  WF --> G["Guardrails"]
  WF --> DB["CockroachDB"]
  WF --> K["Kafka events"] --> F["Flink"] --> SN["Snowflake"]
  WF --> ST["Store aggregates"] --> DB2["CockroachDB stats"]
  WF --> IO["I/O payloads"] --> S3D["S3 debug"]
  DB --> MS["Menu Service (serving)"]
```

One paragraph: the controller ingests updates and persists raw payloads. Cadence workflows run the multi-step enrichment/validation and write results to CockroachDB. In parallel, the pipeline emits item-level events to analytics and stores store-level aggregates and payloads for operations and troubleshooting.

## 4. How it works — step by step

### Running example

💭 Assumption / hypothetical: Store `SM-123` refresh arrives with 30,000 item rows, including `BANANA_BUNCH` (weighted). The payload is too large to fully process synchronously.

### Flow

1) Controller receives store batch and validates basic structure.
2) Raw payload is persisted (S3) for replay/debug/merchant tooling.
3) A Cadence workflow starts with an S3 pointer.
4) Workflow fetches dependencies in batch (store config + bulk catalog attributes).
5) Workflow hydrates items, calculates prices (weighted items), and computes availability signals (model).
6) Guardrails block dangerous anomalies (e.g., price spikes).
7) Results are written to CockroachDB efficiently (multi-row UPSERT).
8) Observability artifacts are emitted: Kafka→Flink→Snowflake, store aggregates to DB, I/O payloads to S3.

```mermaid
sequenceDiagram
  participant Src as Source
  participant Ctrl as Controller
  participant Obj as S3
  participant Cad as Cadence
  participant Wkr as Worker
  participant Dep as Dep services
  participant CR as CockroachDB
  participant K as Kafka
  participant Fl as Flink
  participant Sn as Snowflake

  Src->>Ctrl: Submit store batch
  Ctrl->>Obj: Persist raw feed
  Ctrl->>Cad: Start workflow (S3 pointer)
  Cad->>Wkr: Run workflow tasks
  Wkr->>Dep: Bulk fetch catalog/config/model inputs
  Wkr->>CR: Multi-row UPSERT writes
  Wkr->>K: Publish item processing events
  K->>Fl: Stream events
  Fl->>Sn: Write item history
  Wkr->>Obj: Persist debug output
```

## 5. Deep dive — internals

### API controller

In simple terms: accept updates fast, do minimal synchronous work, and enqueue durable async processing.

📄 From the source: The controller is gRPC-based and validates signals from merchants, ops, and Dashers.

Worked example (minimal synchronous contract):

| Controller step | Why it’s safe | Why it’s fast |
|---|---|---|
| Validate schema + store identity | prevents garbage work | O(payload scan) |
| Persist raw feed to S3 | durable evidence/replay | offloads heavy processing |
| Start workflow with pointer | decouples ingestion from compute | constant-time enqueue |

### Raw feed persistence

In simple terms: keep the exact input so you can debug “what did we receive?” and replay after fixes.

📄 From the source: Raw input is stored for downstream read use cases (merchant-facing inventory manager) and troubleshooting.

ASCII sketch:

```text
request -> persist raw feed (immutable) -> workflow consumes pointer
```

### Cadence workflows (retries + heartbeats)

In simple terms: workflows turn a multi-step pipeline into a durable state machine.

📄 From the source: Cadence provides retries with max attempts and heartbeats for liveness.

Recreated diagram (durability loop):

```mermaid
flowchart TD
  A["Activity runs"] --> B{Success?}
  B -->|"yes"| C["Next step"]
  B -->|"no"| D["Retry policy"] --> A
  A --> E["Heartbeat"] --> F["Cadence server"]
```

### Hydration (inventory + catalog)

In simple terms: inventory becomes customer-ready only after joining with catalog attributes.

📄 From the source: The pipeline fetches catalog attributes from a dependent service.

Worked example (join shape):

| Item id | Raw inventory | Catalog attrs | Output |
|---|---|---|---|
| `BANANA_BUNCH` | unit price + availability | display name + taxonomy | store item view |

### Price calculation

In simple terms: some items need computed prices, especially weighted items.

📄 From the source: Weighted items derive final price from unit price and average weight.

Worked example:
- unit price: `$1.20/lb`
- avg weight: `2.5 lb`
- final: \(1.20 \times 2.5 = 3.00\)

### Out-of-stock predictive classification

In simple terms: availability is noisy, so a model predicts whether an item is likely in stock.

📄 From the source: The classifier learns from historical orders and INF data.

Worked example (tiny, concrete):

| Feature | Example | Intuition |
|---|---:|---|
| `orders_7d` | 12 | more demand suggests availability exists |\
| `inf_7d` | 3 | more INF suggests item may be missing |\
| `days_since_seen_in_stock` | 2 | staleness reduces confidence |

💭 Assumption / hypothetical: model outputs `P(available)=0.35`. With threshold 0.5, the pipeline marks it out-of-stock as one signal.

```mermaid
flowchart LR
  A["Orders history"] --> B["Feature builder"]
  C["INF events"] --> B
  B --> D["OOS classifier"] --> E["Availability probability"] --> F["Availability signal"]
```

### Guardrails

In simple terms: block updates that are obviously wrong to prevent customer harm.

📄 From the source: Upstream bugs can cause severe price errors (e.g., $3 bananas showing as $300). Guardrails detect and restrict such updates.

Worked example (rule-of-thumb guardrails):

| Guardrail | Example trigger | Action |
|---|---|---|
| Price spike | > 10× previous | block + alert |
| Price drop | < 0.1× previous | block + alert |

### Observability sinks

In simple terms: item-level detail goes to analytics; store-level aggregates go to fast operational tables; payloads go to object storage.

📄 From the source: Kafka→Flink→Snowflake for item-level processing; store aggregates in CockroachDB; input/output payloads in S3.

Recreated diagram (observability fan-out):

```mermaid
flowchart LR
  W["Workflow"] --> E["Item events"] --> K["Kafka"] --> F["Flink"] --> S["Snowflake"]
  W --> A["Store aggregates"] --> D["CockroachDB stats"]
  W --> P["Payloads"] --> O["S3 debug"]
```

### Iterations that removed the bottleneck (API + DB)

In simple terms: as load increased, per-item overhead moved the bottleneck into storage. They removed overhead layer-by-layer.

📄 From the source (API): MVP used item-level calls; they changed to a batch API per store update, persisting payload to S3 and processing asynchronously.

📄 From the source (schema/indexes): optimizations included a natural composite primary key (instead of auto-increment), adding missing indexes/removing unused ones, packing frequently updated columns into JSONB, and setting TTL for fast-growing tables.

📄 From the source (store-level dependency reads): dependencies were fetched in batch at store-level instead of per item.

📄 From the source (DB writes): they first aggregated write requests, then discovered JDBI `@SqlBatch` still produced many item-level statements; they rewrote batches into a single multi-row UPSERT.

Recreated “before vs after” write shape:

```text
Before: UPSERT row1; UPSERT row2; UPSERT row3; ... (many statements)
After:  UPSERT (row1),(row2),(row3),... (one statement)
```

📄 From the source: After enabling multi-row UPSERT rewrite, they observed: **75%** lower per-item processing time, **99%** lower storage QPS, **50%** lower storage CPU.

Recreated trend charts (not to scale):

```text
rewrite enabled |
processing time:  ***** -> **
storage QPS:       ********** -> *
storage CPU:       ****** -> ***
```

## 6. Scaling & performance math

📄 From the source: scale can exceed 1B items/day.

💭 Assumption / hypothetical math: if 1.2B item updates/day are spread evenly, average item updates/sec \(\approx 13.9k\). In practice feeds are bursty, so peaks are much higher. This is why per-item RPC and per-item DB statement overhead becomes the bottleneck.

📄 From the source: the multi-row UPSERT rewrite reduced storage QPS by 99%, consistent with collapsing many item-level statements into far fewer DB statements.

## 7. Design decisions & alternatives

### Why batch API + async workflows

📄 From the source: full-store updates are common and callers already have complete item lists, so batch submission reduces request load, and async processing improves reliability.

🧠 Engineering knowledge: Alternatives (not in the source) include stream-first ingestion (log then materialize) and micro-batching windows; these trade lower latency for higher operational complexity.

### Why natural composite keys + index hygiene

📄 From the source: the primary key change improved query/insert/update patterns and reduced DB load. Indexes were added/removed based on real queries.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Worker crash | missing heartbeats | delayed store refresh | Cadence reschedule | idempotent steps, right heartbeat interval |
| Dependency outage | step error rates | stale inventory | retry/backoff | bulk reads, caching, circuit breakers |
| Bad upstream prices | guardrail triggers | customer harm risk | block + alert | validation, canary feeds |
| DB overload | rising storage QPS/CPU | backlog | throttle concurrency | multi-row UPSERT, index hygiene |
| Payload too large | controller errors | ingestion fails | split batches | size limits + chunking |

📄 From the source: They recommend building an exhaustive metrics dashboard early and establishing an SLA per unit of work (store/item) for async jobs.

## 9. Critical evaluation

Strengths: clear iteration loop (metrics → bottleneck → batch/schema/query fixes), good fit for async workflows, and a strong “batch everywhere” principle.

Risks: batch size “blast radius” (one bad row can poison a batch if you don’t have splitting logic), ML drift for availability classification, and the operational cost of multi-sink observability.

Improvements (🧠): add “split-on-error” for multi-row statements, per-store concurrency caps, and model monitoring tied to customer impact.

## 10. Interview angle (Staff / Principal)

How to pitch: start with the scale driver (>1B items/day), show why per-item RPC/DB doesn’t scale, then walk through throughput multipliers: persisted raw feeds + Cadence + store-level batching + DB schema/index hygiene + multi-row UPSERT rewrite. Close with the measured improvements (75%/99%/50%).

Follow-up questions:

1) <details><summary>How do you choose batch size?</summary>Answer: keep payloads under network/timeout limits, cap per-batch retry cost, and tune with metrics (workflow duration, error rate, DB latency). Split large stores into multiple batches.</details>
2) <details><summary>How do retries stay correct?</summary>Answer: make steps idempotent, persist raw feeds immutably, and use composite keys + UPSERT for writes.</details>
3) <details><summary>Why didn’t JDBI batching fully help?</summary>Answer: it reduced connection overhead but still sent many statements, so DB parse/plan/exec overhead remained. One multi-row statement changes that.</details>
4) <details><summary>What guardrails matter most?</summary>Answer: prevent extreme price/availability anomalies with delta-based thresholds + alerting, because customer harm is immediate.</details>

Common mistakes: confusing “batch request” with “batch statement rewrite,” over-indexing write-heavy tables, and attempting fully synchronous processing under massive load.

## 11. Key insights & reusable patterns

- Persist raw input early; process async.
- Batch API, dependency reads, and DB writes.
- Use business-shaped composite keys; keep indexes minimal.
- Separate item-level forensics (analytics) from store-level operations.

## 12. Common misconceptions

- Batch API alone fixes scaling (it doesn’t if DB writes remain item-level).
- Indexes are free (they amplify writes).
- Merchant signals are always correct (they’re not; hence modeling + guardrails).

## 13. Revision cheat sheet

- Scale driver: **>1B items/day** possible.
- Architecture: controller → raw feed in S3 → Cadence workflows → hydration/pricing/model/guardrails → CockroachDB writes → serving.
- Biggest win: **multi-row UPSERT rewrite** → 75% time, 99% QPS, 50% CPU reductions (reported).

## 14. Self-test questions

1) <details><summary>What makes the workload write-heavy?</summary>Answer: high-frequency inventory refreshes across many stores/items, dominated by upserts/updates.</details>
2) <details><summary>Why persist raw feeds?</summary>Answer: replay, debugging, and downstream read use cases need the exact input.</details>
3) <details><summary>Why do composite keys help here?</summary>Answer: they match query/update predicates and avoid issues like monotonic-key hotspots.</details>
4) <details><summary>Why does one multi-row UPSERT reduce load?</summary>Answer: it collapses many statement boundaries, reducing DB overhead and request volume.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered |
|---|---|---|
| Intro + terminology | Inventory vs catalog and combined customer view | 📰; Keywords |
| Update sources | Merchant files, ops tools, Dasher signals | 📰; §3–§4 |
| Scale | Potentially >1B items/day | 📰; §2; §6 |
| Requirements | scalability, reliability, low latency, observability | 📰; §2 |
| Functional architecture | async pipeline with multiple processing stages | §3 diagram |
| Figure 1 | high-level ingestion pipeline | §3 Mermaid |
| Controller | gRPC entry point validates signals | §5 controller |
| Raw feed persistence | store raw input for reads/debugging | §5 raw feed |
| Hydration | enrich with catalog service | §5 hydration |
| Price calculation | config-driven, weighted items | §5 pricing |
| OOS classification | predictive model from orders + INF | §5 OOS |
| Guardrails | prevent big price errors (bananas $300) | §5 guardrails |
| Observability | Kafka→Flink→Snowflake, aggregates in DB, payloads in S3 | §5 observability |
| Reliability | Cadence retries + heartbeats | 📰; §5 Cadence |
| MVP→iteration | correctness first, then bottlenecks | 📰; §5 iterations |
| Item API→batch API | switch to store-batch request + S3 + async | 📰; §5 iterations |
| DB optimizations | composite keys, index cleanup, JSONB, TTL | 📰; §5 iterations |
| Store-level retrieval | fetch dependencies in batches | 📰; §4; §5 iterations |
| Query aggregation | reduce DB request QPS | §5 iterations |
| JDBI misunderstanding | `@SqlBatch` didn’t become one query | §5 iterations |
| Query rewrite | one multi-row UPSERT | §5 iterations |
| Results | 75% time, 99% QPS, 50% CPU drops | 📰; TL;DR; §5 |
| Conclusion takeaways | dashboards, data shape, batching, async SLA, DB best practices, concise indexes | 📰; §8; §11 |

## References

- DoorDash blog post: *How DoorDash designed a successful write-heavy scalable and reliable inventory platform* (May 10, 2023).
- CockroachDB “primary key best practices” and “performance best practices” docs (linked in original post; URLs not present in cached source).
- DoorDash-referenced internal articles: DashMart CockroachDB changefeed inventory propagation; Fulfillment CockroachDB scaling (titles/URLs not present in cached source).
