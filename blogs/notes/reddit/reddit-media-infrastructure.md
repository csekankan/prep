# Evolving Reddit's Media Infrastructure — Explained

> **Source:** [Evolving Reddit's Media Infrastructure](https://www.reddit.com/r/RedditEng/comments/1k4o2mc/evolving_reddits_media_infrastructure/) · Reddit · n.d. (shown as “2y ago” in the cached copy)
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** [Reddit Media Metadata Store — Explained](reddit-media-metadata-store.md)
> **Access notes:** Used the locally cached full text (`sources/cache/reddit-media-infrastructure.md`). The original post’s images were not captured, so diagrams below are recreated from the text. The post references “P0 Media Safety Detection” but that companion source was not available locally. No evidence this post is part of a numbered series.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Reddit’s media use cases expanded far beyond “image/video posts”. Media now shows up in feeds, comments, chat, notifications, ads, previews, safety, ML/ranking, developer platform apps, and data APIs. As that happened, the old architecture (media logic embedded in a large Python monolith) started to hold teams back.

📄 From the source: In the monolith era, there were **no dedicated media APIs** beyond basic metadata retrieval. Media processing and business logic lived inside post submission and viewing flows. That made the system hard to change because “media” wasn’t a clean subsystem—you had to touch post code paths and all their dependencies.

📄 From the source: Media metadata was also **fragmented across multiple databases** with different data models:
- Postgres
- Cassandra
- Redis

📄 From the source: Worse, even similar user experiences could have totally different backend workflows. Example: “image-only post” and “rich-text post containing an image” were implemented as different workflows with different data models, stored in different databases.

📄 From the source: This fragmentation created problems in four big areas:
- **Maintainability & developer experience**: lots of dependencies, hard to test, hard to iterate.
- **Reliability**: monolith instability could break media workflows even when media itself wasn’t the cause.
- **Performance**: hard to measure and optimize.
- **Observability**: limited visibility into where time was spent and what was failing.

📄 From the source: Reddit decided to build a **purpose-built Media platform** with:
- Simple, unified **CRUD APIs** for media
- **Event-driven integration points** for async workflows
- A **single database-backed data model** for metadata (goal: one source of truth)
- Better **security and safety integration**
- Better **performance and observability**
- A platform that helps product teams ship without having to become “media experts”

📄 From the source: The Media platform’s components are:
- **API layer**: auth + validation, then either serve immediately or enqueue async work
- **Queueing system**: Redis-based queues coordinate async media processing tasks
- **Workers**: separate Kubernetes deployments consuming queued tasks
- **Database & cache**: a single Postgres metadata DB with read replicas + a Redis cache
- **Sub-systems**: workers may forward tasks to specialized engines (example: video processing)
- **JIT delivery services**: e.g., media packager and image optimizer; Media Service controls them via URL parameters
- Integrations with core infra services: **Auth service** and **Thing service** for permission validation

📄 From the source: They executed the transition in four broad stages (with parallel workstreams):

1) **Define**
- Build a decoupled system where the Media layer primarily cares about a `media_id`.
- Media handles processing and serving media based on that ID.

2) **Consolidate**
- Migrate read + write paths from other services into the media platform.
- Read paths were especially widespread, so they focused on “critical paths” first to get end-to-end functionality.
- They accepted that some monolith issues would carry over temporarily to keep momentum.

📄 From the source: They started with three “key use cases”:
- **API activation**: read APIs started as pass-through to legacy, while write APIs were prepared with dual-writes and DB migrations.
- **Metadata consolidation**: remove a DB tightly coupled to the monolith (dual-write was too costly), so they prioritized migrations to eliminate that dependency.
- **Video post creation**: video streaming improvements were blocked by monolith challenges, so they added a new media-platform API for video processing.

📄 From the source: Once those were done, the platform had enough usage and momentum that they could work with other teams to migrate the remaining use cases.

3) **Streamline**
- Even after the monolith was mostly removed from critical paths, there were still two DBs and some legacy APIs to deprecate.
- At this stage, migrations were more tractable because most remaining work was scoped within the media service itself.
- Goal example: get to a single “media metadata store” via further migrations.

4) **Optimize / expand**
- Ongoing: add capabilities and continuously optimize as new requirements show up.

📄 From the source: The blog calls out key lessons (“challenges and takeaways”):
- **Start with quick wins**: move fast, even if early steps are temporary.
  - Media metadata was spread across 3 DBs and was “tough”.
  - They chose to kill the Cassandra dependency first because it was the most closely coupled with the legacy monolith.
  - To get the platform working quickly, they migrated Cassandra data into an existing Redis store first (instead of building the final DB first).
  - Later, they built the Postgres Media Metadata Store and migrated data from Postgres and Redis into it.
  - The consolidation required **three major database migrations**.
- **Rethink workflows from the ground up**: monolith workflows were tightly coupled, e.g. post ID generation during media processing, which required redesign for a modular platform.
- **Alpha launches to surface unknowns**: legacy services had tightly coupled logic, poor documentation, and limited testing. They ran alpha launches at low traffic to find unknown issues and iterate.
- **Avoid overly fragmented microservices**: a separate video-post service existed earlier; during this effort they consolidated it back into the main post service. Start broader, decompose later.

📄 From the source: Reported outcomes:
- **3–5x faster APIs**, using Golang and a more performant DB.
- **p99 read latency improved to 20–40ms**, from **100–130ms** in legacy systems.
- New use cases can be onboarded in **days**, not weeks.
  - Example: Growth team experiments on new video formats saved “several weeks” vs monolith integration.
- Expanded **JIT image optimization**: create + cache thumbnails at the CDN layer dynamically, replacing pre-generating thumbnails and pushing them to cloud storage.
- Built **end-to-end observability** for tracking media creation bottlenecks (helps planning + proactive fixes).
- Minimal disruption despite high-risk scope.
- Better reliability by isolating media workflows from monolith issues.

📄 From the source: Future work includes streamlining APIs for newer use cases (ML training/inference, synchronous AI features), storage efficiency, and further delivery performance optimizations.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Monolith | A single large service (here, a Python codebase) that owns many product workflows, where media logic was embedded inside post flows. |
| Media workflow | The end-to-end steps to create, process, store metadata for, and deliver an image/video across product surfaces (posts, comments, chat, ads). |
| Media platform | Reddit’s purpose-built set of services for media CRUD, async processing, metadata management, and delivery optimization. |
| CRUD APIs | Create/Read/Update/Delete endpoints for media resources, designed to be simple building blocks. |
| Event-driven integration | A design where other systems react to media events (created, processed, safety-checked) rather than calling deep synchronous code paths. |
| `media_id` | A stable identifier the platform uses as the primary handle for processing and serving media, decoupled from post IDs. |
| Metadata | Data about media (ownership, type, processing status, sizes, safety results, delivery parameters), stored separately from the binary bytes. |
| Data model | The schema/shape of stored metadata and how workflows read/write it. |
| Postgres | The single relational DB chosen for consolidated media metadata storage (with read replicas for scale). |
| Read replica | A secondary DB copy that serves read queries, reducing load on the primary writer. |
| Cassandra | A distributed wide-column store used in legacy workflows; later removed as a dependency. |
| Redis | An in-memory data store used here both for caching metadata and as the backing for queues coordinating async tasks. |
| Pass-through mode | Read APIs that exist in the new platform but simply forward the read to legacy systems while migrations are underway. |
| Dual-write | Writing the same logical update to both the legacy store and the new store during migrations to keep them in sync. |
| Database migration | Moving data and/or write responsibility from one store/system to another, usually staged to reduce risk. |
| Async processing | Work done later by background workers (e.g., transcode video, generate renditions), not in the request thread. |
| Queue | A buffer holding tasks so workers can process them reliably and at controlled concurrency. |
| Worker | A background process that consumes queued tasks and runs media processing steps. |
| Kubernetes deployment | A managed set of worker pods/instances, scaled and rolled out independently. |
| Video processing engine | A specialized subsystem that performs video-specific operations (transcoding, packaging), invoked by workers. |
| JIT delivery | “Just-in-time” transformation at request time (e.g., resize/optimize an image) rather than precomputing all variants. |
| Image optimizer | A service that transforms images (resize, recompress) based on URL parameters, typically in front of or alongside a CDN. |
| Media packager | A service that packages video streams for delivery (e.g., segmenting and serving streaming formats). |
| CDN caching | Caching at content delivery network edges so repeated requests for the same derived thumbnail/variant are served quickly. |
| URL parameters (delivery control) | Query params used to specify delivery transforms (size, format), controlled/validated by the Media Service. |
| Auth service | Core infra component validating caller identity. |
| Thing service | Reddit core service used for permission validation on Reddit “things” (posts, comments, etc.). |
| Safety checks | Automated checks that classify or validate media for policy enforcement and secure delivery. |
| Observability | Metrics, logs, traces that explain latency/bottlenecks and failures across the end-to-end workflow. |
| p99 latency | The 99th percentile request latency, useful for tail behavior and user experience. |
| Alpha launch | A low-traffic rollout intended to surface unknown coupling/bugs early with limited blast radius. |
| Overly fragmented microservices | Splitting into too many tiny services too early, increasing coordination and complexity without clear boundaries. |

## TL;DR (5 bullets max)

- **Reddit moved media out of a Python monolith into a dedicated Media platform** with unified CRUD APIs, async processing via Redis queues + Kubernetes workers, and consolidated metadata in Postgres.
- **The key abstraction is `media_id`**: media processing and delivery are driven by this ID (not by post-type-specific, tightly coupled monolith workflows).
- **They migrated in stages**: pass-through reads + dual-write writes, then kill the most coupled legacy DB (Cassandra) first, then unify metadata into a single Postgres store via multiple migrations.
- **Results reported**: **3–5x faster APIs** and **p99 reads 20–40ms vs 100–130ms**, plus faster onboarding of new media use cases and better observability.
- **A big lesson**: move fast with “quick wins”, but avoid microservice over-fragmentation; start broad, decompose later.

## 1. Prerequisites — concepts you need first

### 1.1 Resource IDs and why `media_id` is a big deal

**What it is:** A resource ID is a stable pointer to an entity. Here, `media_id` is the platform’s stable pointer to “the media object + its lifecycle”.

**Why it matters here:** The blog’s central decoupling move is “Media only cares about `media_id`”. That breaks the old “post type decides media workflow” coupling.

**How it works (tiny example):**
- Client uploads an image → gets back `media_id = m_123`.
- A post body stores `m_123`, not “image bytes” and not “which legacy DB table to read”.
- Any surface (post, comment, chat) can render by resolving `m_123` to delivery URLs and status.

### 1.2 Async queues and workers (why requests don’t do everything)

**What it is:** Instead of doing expensive work in the request path, you enqueue a job and process it later with workers.

**Why it matters here:** Media work (transcoding, safety scanning, variant generation) is often too slow/unreliable for a synchronous request. The new platform uses Redis queues + workers.

**How it works (tiny example):**
- API receives “create media” request.
- Writes initial metadata row `status = pending`.
- Enqueues job `ProcessMedia(m_123)`.
- Worker dequeues and updates metadata to `status = ready` with derived renditions.

### 1.3 Dual-writes: how to migrate without stopping the world

**What it is:** During migration, you write to both the old and new systems so either read path can work.

**Why it matters here:** The blog explicitly says: write APIs were prepared with dual-writes and DB migration while reads were pass-through at first.

**How it works (tiny example):**
- Old write: `legacy_db.update(media_for_post, ...)`
- New write: `media_metadata_store.upsert(media_id, ...)`
- If either write fails, you must decide policy (fail request, retry, or reconcile later).

### 1.4 Read replicas + caching: why “single Postgres” can still scale

**What it is:** A primary DB handles writes; replicas serve reads. A cache absorbs hot reads.

**Why it matters here:** The new platform centralizes metadata into one Postgres DB, but still needs to handle high read volume across many product surfaces.

**How it works (tiny example):**
- Most requests are “resolve `media_id` to URLs/status”.
- Cache key: `media:m_123` → metadata JSON.
- On miss: read from replica; update cache.

### 1.5 Tail latency (p99) and why it’s a better success metric than average

**What it is:** \(p99\) is the latency under which 99% of requests complete.

**Why it matters here:** The blog reports p99 improvements (100–130ms → 20–40ms). That’s a “feel” improvement users notice, especially on mobile networks.

**How it works (tiny example):**
- If 1% of requests stall on a slow legacy DB call, average might look fine but users still see stalls.
- Fixing tail means removing high-variance dependencies (like monolith contention and multi-DB joins).

### 1.6 JIT delivery + CDN caching: why thumbnails are generated “on demand”

**What it is:** Derived assets (thumbnails, resized images) are produced when first requested, then cached at the CDN edge.

**Why it matters here:** The blog says they expanded JIT image optimization to dynamically create and cache thumbnails at the CDN, replacing pre-generation + upload to storage.

**How it works (tiny example):**
- First request: `GET /image/m_123?width=240&format=webp` → optimizer generates thumbnail, returns it, CDN caches.
- Next request: CDN serves cached variant, no optimizer compute.

## 2. The problem

📄 From the source: Reddit’s media needs expanded to many product surfaces and internal consumers (safety, ML, APIs). The existing “media in the monolith” approach couldn’t keep up.

### Requirements (functional)

📄 From the source:
- Support diverse media workflows consistently across posts, comments, feeds, chat, ads, etc.
- Provide simple **CRUD APIs** for media operations.
- Provide **integration points** for internal workflows (safety actioning, data APIs).
- Integrate with safety checks and security best practices.

### Requirements (non-functional)

📄 From the source:
- **Scalability** for future use cases
- **Simplified data model** powered by a single database
- **Consolidation** and shared resources across services
- **Reliability** and isolation from unrelated monolith issues
- **Performance** improvements and easier measurement
- **Observability** to find bottlenecks
- Better **developer experience** for integration + testing

### What broke in the old architecture

📄 From the source:
- Media logic embedded inside post submission/view flows, no dedicated media APIs.
- Metadata scattered across Postgres, Cassandra, Redis, and multiple tables.
- Different post types used different workflows and different DBs (hard to reason about).
- Hard to test and iterate because you touched many dependencies.
- Limited observability; monolith stability impacted media even when media wasn’t at fault.

🧠 Engineering knowledge: The “multi-DB, workflow-specific” pattern often leads to:
- More network hops and tail latency variance
- More failure modes (any dependency outage breaks the flow)
- More schema drift (each workflow stores “its version” of metadata)
- Hard migrations (no single owner boundary)

## 3. The solution at a glance

📄 From the source: Reddit built a new Media platform with a dedicated API layer, Redis queues, Kubernetes workers, a single Postgres metadata store (plus replicas), Redis cache, and JIT delivery services (image optimizer, media packager).

```mermaid
flowchart LR
  C[Clients, other services] -->|CRUD + reads| API["Media API layer (auth, validation)"]

  API -->|sync read| Cache["Redis cache"]
  Cache -->|miss| RDB["Postgres read replica(s)"]
  API -->|metadata writes| WDB["Postgres primary (metadata)"]

  API -->|enqueue async tasks| Q["Redis queues"]
  Q --> W["Workers (Kubernetes deployments)"]

  W -->|update metadata| WDB
  W -->|forward tasks| VPE["Video processing engine"]
  W -->|run safety checks| SAFE["Safety layer (integration)"]

  C -->|deliver media| CDN["CDN"]
  CDN -->|cache miss| IMG["Image optimizer (JIT)"]
  CDN -->|cache miss| PKG["Media packager (JIT)"]
  IMG --> ORIG["Media origin storage/serve (not detailed in source)"]
  PKG --> ORIG

  API -->|permission check| AUTH["Auth service"]
  API -->|permission check| THING["Thing service"]
```

One-paragraph explanation:

📄 From the source: The platform makes media a first-class resource. Callers create media and get a `media_id`. The API either serves fast reads (often from cache/replicas) or enqueues background processing. Workers run processing pipelines and update metadata in a single Postgres store. Delivery is optimized via JIT transform services whose parameters are controlled by the media service and cached at the CDN edge.

## 4. How it works — step by step

Running example: “Image in a comment”

💭 Assumption / hypothetical: A user writes a comment with an embedded image. The client wants to show a 240px thumbnail in comment threads, and a 1080px version on tap.

### Step-by-step flow

1) **Upload/create media**
- Client calls `POST /media` with an upload reference.
- Media API authenticates, validates, and creates a new media record.
- API returns `media_id = m_123`.

2) **Enqueue processing**
- API enqueues tasks like `ProcessImage(m_123)` and `RunSafetyChecks(m_123)`.

3) **Workers process**
- A worker dequeues `ProcessImage(m_123)` and produces derived renditions (formats/sizes).
- Worker updates metadata in Postgres, e.g. `status = ready`, sets delivery parameters.

4) **Comment is stored referencing `media_id`**
- Comment body stores `m_123` (or a token that resolves to it).
- This keeps comment/post workflows from needing media-specific DB tables.

5) **Read path: resolve metadata**
- Rendering service calls `GET /media/m_123` (or batch endpoint) to get URLs/status.
- Media API serves from Redis cache or Postgres read replicas.

6) **Delivery: JIT thumbnail at CDN**
- UI requests `https://.../image/m_123?width=240&format=webp` (exact URL shape not in source).
- CDN checks cache; on miss calls image optimizer.
- Image optimizer generates the 240px variant and returns it; CDN caches it.

### Sequence diagram (simplified)

```mermaid
sequenceDiagram
  participant U as User client
  participant M as Media API
  participant Q as Redis queue
  participant W as Worker
  participant DB as Postgres metadata
  participant CDN as CDN
  participant IO as Image optimizer

  U->>M: POST /media (upload ref)
  M->>DB: Insert media row (status pending)
  M-->>U: 200 media_id=m_123
  M->>Q: Enqueue ProcessImage(m_123)
  Q-->>W: Dequeue ProcessImage(m_123)
  W->>DB: Update media row (status ready, renditions)

  U->>M: GET /media/m_123
  M->>DB: Read metadata (replica or cache-backed)
  M-->>U: URLs and status

  U->>CDN: GET image variant (m_123, width=240)
  CDN->>IO: Cache miss, generate variant
  IO-->>CDN: 240px webp bytes
  CDN-->>U: Cached thumbnail response
```

## 5. Deep dive — internals

### 5.1 API layer (auth, validation, sync vs async split)

In simple terms: The API layer is the front door. It rejects bad/unauthorized requests, serves fast reads, and turns slow work into queued jobs.

📄 From the source: The API layer handles authentication and request validation before either serving the request or enqueueing it for async processing.

Worked example: endpoint shapes (illustrative)

💭 Assumption / hypothetical:

| Endpoint | Sync vs async | What it returns |
|---|---:|---|
| `POST /media` | sync | `media_id`, initial status |
| `GET /media/{media_id}` | sync | metadata and delivery info |
| `POST /media/{media_id}/process` | async | ack, enqueued job id |

🧠 Engineering knowledge: A common design is to keep “create” synchronous but minimal (store intent + return ID), and push all heavy computation into async tasks to keep tail latency low and isolate failures.

### 5.2 Redis queues (coordination for async media processing)

In simple terms: The queue is the “to-do list” for background processing. It smooths bursts and prevents request threads from doing heavy work.

📄 From the source: Reddit uses Redis-based queues to coordinate async media processing tasks.

ASCII sketch (why queues help):

```
traffic spike
  |
  v
API threads   --->  [ Redis queue backlog ]  --->  N workers (autoscaled)
fast returns         absorbs burst                 process at steady rate
```

🧠 Engineering knowledge: Even if Redis is used, you still need:
- **Idempotent workers** (a job may be retried)
- **Visibility** (queue depth, processing time)
- **Backpressure** (don’t enqueue infinitely if downstream is unhealthy)

### 5.3 Workers as separate Kubernetes deployments

In simple terms: Workers are separate services you can scale independently, so video-heavy days don’t require scaling your entire API tier.

📄 From the source: Workers are separate Kubernetes deployments that pick up queued processing tasks.

Worked example: scaling knobs (illustrative)

💭 Assumption / hypothetical:
- Image processing worker: CPU-bound, scale by CPU utilization.
- Video processing worker: CPU + GPU bound (if used), scale by queue depth and runtime.
- Safety scan worker: external dependency bound, scale by concurrency limits and timeouts.

🧠 Engineering knowledge: Running workers separately also improves reliability: if a new processing step crashes workers, your read APIs can remain healthy.

### 5.4 Metadata storage: single Postgres + read replicas + Redis cache

In simple terms: Put media metadata in one “home” database so every workflow reads the same truth, and scale reads with replicas and cache.

📄 From the source: A single Postgres DB with read replicas plus a Redis cache handles all metadata.

Concrete schema sketch (illustrative)

💭 Assumption / hypothetical:

| Column | Type | Example | Why it exists |
|---|---|---|---|
| `media_id` | text (pk) | `m_123` | stable ID for all workflows |
| `owner_thing_id` | text | `t1_comment_9abc` | permission checks |
| `media_type` | enum | `image` | routing to pipelines |
| `status` | enum | `pending/ready/failed` | async lifecycle |
| `renditions` | jsonb | `{240w: url1, 1080w: url2}` | delivery URLs/params |
| `safety_state` | enum | `unknown/allowed/blocked` | policy enforcement |
| `created_at` | timestamp | `...` | auditing + TTL decisions |

🧠 Engineering knowledge: Consolidating metadata typically reduces tail latency because you avoid “read from Postgres, then Cassandra, then Redis” patterns that amplify variance and failure probability.

### 5.5 Sub-systems: video processing and other specialized engines

In simple terms: Not every media type is the same. Video needs specialized processing, so workers can forward tasks to a dedicated engine.

📄 From the source: Queue workers forward requests to separate processing engines like video processing.

ASCII pipeline (illustrative):

```
ProcessVideo(m_777)
  -> validate inputs
  -> forward to video engine (transcode, segment, package)
  -> update metadata (playback URLs, manifests)
```

📄 From the source: Video post creation was a priority, and the media platform introduced a new API to handle video processing because monolith issues blocked progress.

### 5.6 JIT delivery services: image optimizer + media packager

In simple terms: Instead of storing every possible thumbnail/variant, generate the variant when first requested, cache it at the CDN, and control transforms via safe parameters.

📄 From the source: The media platform includes JIT delivery services like a media packager and image optimizer, controlled via URL parameters.

Recreated diagram (JIT thumbnail path)

```mermaid
flowchart LR
  V[Viewer] -->|GET variant URL| CDN["CDN edge cache"]
  CDN -->|cache miss| OPT["Image optimizer (JIT)"]
  OPT -->|fetch original| ORIG["Origin media bytes (not detailed)"]
  OPT -->|return derived bytes| CDN
  CDN -->|cache hit on repeat| V
```

📄 From the source: This replaced pre-generating thumbnails and pushing them to cloud storage.

🧠 Engineering knowledge: The hard part in JIT systems is avoiding unbounded variant explosion. Usually you:
- Limit allowed sizes/formats
- Canonicalize parameters (so multiple equivalent URLs map to one cache key)
- Apply rate limits on optimizer endpoints

### 5.7 Integration with Auth service and Thing service

In simple terms: Media access needs permission checks. Rather than reinventing authorization, the Media platform calls core infra for identity and permissions.

📄 From the source: The media platform integrates with core infra services for authentication and permission validation (Auth Svc and Thing Service).

Worked example (illustrative):

💭 Assumption / hypothetical:
- Caller asks for `GET /media/m_123`
- Media API looks up `owner_thing_id`
- Media API asks Thing service: “can this user view the thing”
- Only then returns delivery URLs

### 5.8 Safety and security integration

In simple terms: Media is a high-risk input surface. The platform needs to make it easy to plug in safety checks and enforce results consistently.

📄 From the source: One requirement was streamlined integration of safety checks (example mentioned: “P0 Media Safety Detection”).

🧠 Engineering knowledge: A common pattern is to treat safety checks as part of the media lifecycle:
- `pending` → `scanning` → `allowed` or `blocked`
- delivery endpoints consult `safety_state` before serving

## 6. Scaling & performance math

📄 From the source: p99 read latency improved from 100–130ms to 20–40ms, and APIs are 3–5x faster.

### 6.1 Translate the reported numbers into “capacity”

💭 Assumption / hypothetical: For a read-heavy API, with fixed CPU per request, throughput scales roughly inversely with latency.

- Legacy p99: ~115ms midpoint (between 100 and 130)
- New p99: ~30ms midpoint (between 20 and 40)
- Ratio: \(115 / 30 \approx 3.8\times\)

This aligns with the blog’s “3–5x faster” statement.

### 6.2 Why p99 likely improved (what bottleneck was removed)

🧠 Engineering knowledge: Tail latency often comes from variance across many dependencies. The old design had:
- Multiple DB systems and tables
- Tightly coupled monolith workflows
- Hard-to-measure performance

📄 From the source: The new design uses a more performant language (Golang) and a more performant DB setup, plus consolidated metadata and better observability.

Likely tail-latency wins (reasoned, not claimed as Reddit-specific internals):
- Fewer network calls per request (single metadata store vs multi-store scatter)
- More stable dependency graph (isolation from monolith)
- Better cache hit rates with a unified cache key (`media_id`)
- More predictable query paths (one schema)

### 6.3 What changes at 10x and 100x scale

💭 Assumption / hypothetical:
- Today: 50k QPS reads of media metadata across surfaces
- 10x: 500k QPS
- 100x: 5M QPS

At those scales, the likely bottlenecks shift to:
- **Cache throughput and eviction** (Redis sizing, hot-key patterns)
- **Replica lag** (stale reads if replicas can’t keep up)
- **Queue backlog** for processing spikes (viral posts, high video uploads)
- **JIT optimizer compute** and cache-miss rates at CDN

Mitigations (general):
- Batch read APIs (resolve many `media_id`s per call)
- Shard caches or use caching tiers
- Use rate limits and parameter canonicalization on JIT services
- Autoscale workers based on queue depth and processing time

## 7. Design decisions & alternatives

### 7.1 Why a single Postgres metadata store (plus replicas) vs “best DB per workflow”

📄 From the source: A key requirement was a simplified data model powered by a single database, consolidating metadata management.

Comparison (generalized):

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Single Postgres metadata store + cache | Single source of truth, simpler reasoning, simpler API, fewer failure modes | Write scaling limits without careful design, schema migrations need rigor | Many workflows share the same metadata and need consistent semantics |
| Polyglot persistence (Cassandra + Postgres + Redis) | Can optimize per access pattern | More operational overhead, more inconsistency, harder migrations, worse tail latency | Strongly divergent access patterns and clear boundaries per domain |

### 7.2 Redis queues vs a dedicated queue system

📄 From the source: Redis-based queues coordinate async processing today.

🧠 Engineering knowledge: Redis queues can be pragmatic when you want low latency and simplicity, but you must design around:
- Persistence guarantees (depending on configuration)
- Visibility into in-flight tasks
- Exactly-once vs at-least-once semantics (usually at-least-once)

Alternatives (no claim Reddit uses them):
- Kafka for durable event logs + consumer groups
- SQS/PubSub for managed queues

### 7.3 “Quick wins” migration strategy vs “big bang rewrite”

📄 From the source: They started with pass-through reads and dual-writes, accepting some legacy issues initially to keep momentum.

Tradeoff:
- Quick wins reduce time-to-value and surface unknown coupling earlier.
- Big bang rewrites can reduce temporary complexity, but they’re high risk and often stall.

### 7.4 Avoiding overly fragmented microservices

📄 From the source: They consolidated a separate video-post service back into the main post service for simplicity.

🧠 Engineering knowledge: Splitting too early causes:
- Cross-service transactions and consistency issues
- More on-call burden and deployments
- Slower experimentation due to coordination costs

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Redis queue outage | Queue depth metrics flatline, enqueue errors | New media processing stalls, uploads may stay “pending” | Fail open/closed per policy, retry enqueues, restore Redis | HA Redis, backoff retries, circuit breakers |
| Worker crash loop | Kubernetes restarts, error logs | Backlog grows, processing SLA violated | Roll back deploy, drain queue, replay jobs | Canary releases, idempotent jobs, good test coverage |
| Postgres primary overload | DB CPU/latency metrics | Metadata writes slow, create flows degrade | Throttle writes, scale DB, optimize indexes | Capacity planning, batching, write-path efficiency |
| Replica lag | Replication lag metrics | Stale reads (status says pending when ready) | Route some reads to primary, reduce write bursts | Monitor lag, tune replication, cache strategies |
| Cache stampede | Sudden spike in DB reads on cache miss | DB overload, p99 spikes | Request coalescing, short-term throttling | TTL jitter, singleflight, warmed caches |
| Dual-write divergence during migration | Reconciliation jobs find mismatches | Users see inconsistent behavior between legacy/new reads | Repair data, rerun migration step | Checksums, backfills, “read-your-writes” routing during cutover |
| Safety system dependency slow | Timeouts, error rate | Media stays unapproved or delayed | Async safety pipeline, fallback policies | Timeouts, retries, bulkheads, observability |
| JIT optimizer parameter abuse | Unusual cardinality in URLs, CDN miss rate spikes | Cost explosion, latency spikes | Rate limit, block abusive params | Canonicalize params, allowlists, WAF rules |

📄 From the source: They built end-to-end observability to track media creation bottlenecks and performed alpha launches at low traffic to surface unknowns.

## 9. Critical evaluation

Strengths (grounded in the blog):
- 📄 From the source: Clear boundary around `media_id` decouples media from post-type workflows.
- 📄 From the source: Consolidated metadata reduces operational fragmentation.
- 📄 From the source: Staged migration strategy (pass-through, dual-write, targeted deprecations) reduced disruption.
- 📄 From the source: JIT optimization pushes work to edge caching and improves flexibility.

Potential weaknesses / hidden assumptions (reasoned):
- 🧠 Engineering knowledge: Redis queues can be a limiting factor for durability and operational semantics if the system needs strong guarantees.
- 🧠 Engineering knowledge: A single Postgres metadata store can become a hotspot if schema/indexing and write amplification aren’t managed.
- 🧠 Engineering knowledge: URL-parameter-driven delivery needs careful security and caching discipline (avoid variant explosion).

Improvements to consider (hypothetical):
- 💭 Assumption / hypothetical: Move from Redis queues to a more durable queue/log if job loss becomes a concern.
- 💭 Assumption / hypothetical: Add first-class batch APIs for metadata reads to reduce per-media overhead across feeds and comment threads.

## 10. Interview angle (Staff / Principal)

How to present this design:
- Start with the problem: media spread across workflows and DBs, hard to ship, poor observability.
- Present the core abstraction: `media_id` decouples media lifecycle from post IDs and post types.
- Explain the staged migration: pass-through reads, dual-write writes, kill highest-coupling dependency first (Cassandra), then converge metadata into one store.
- Close with measurable outcomes: 3–5x faster, p99 20–40ms, faster onboarding of new use cases.

Follow-up questions (with model answers):

1) **Q: Why not keep media “inside posts” if it worked before?**  
   **A:** Because media became a cross-cutting capability used by many surfaces and internal systems. Embedding it in post workflows creates tight coupling, inconsistent data models, and makes iteration hard. A dedicated platform gives a single API and metadata model.

2) **Q: How do you migrate without breaking users?**  
   **A:** Stage it. Start with pass-through reads so clients can integrate early. Use dual-writes on writes while backfilling data. Cut over critical paths first, then deprecate legacy APIs and DBs once confidence is high.

3) **Q: What’s hard about dual-writes?**  
   **A:** Handling partial failure and consistency. You need idempotency, retries, reconciliation, and a clear policy for what to do if one write fails. You also need a strategy for reads during migration.

4) **Q: Why do queues help reliability?**  
   **A:** They isolate request latency from heavy/variable processing and allow retries. If processing fails, you can retry the job without making the client wait or holding request threads hostage.

5) **Q: How would you prevent JIT thumbnail “variant explosion”?**  
   **A:** Allowlist sizes/formats, canonicalize parameters, apply rate limits, and ensure cache keys are normalized so equivalent requests map to the same cached object.

6) **Q: What metrics would you track to ensure the platform is healthy?**  
   **A:** p99 latency for metadata reads, error rates, cache hit rate, DB replica lag, queue depth and age, worker success/retry rates, safety pipeline time, and CDN cache hit ratio for JIT variants.

Common mistakes candidates make:
- Treating “microservices” as the goal instead of drawing a clean boundary and reducing coupling.
- Proposing a big bang rewrite instead of staged migration with measurable milestones.
- Ignoring tail latency and failure modes in multi-dependency architectures.

## 11. Key insights & reusable patterns

- **Use a stable ID to decouple workflows** (`media_id` vs post-type-specific media logic).
- **Start with integration-friendly APIs**, hide legacy complexity behind them, and streamline later.
- **Migrate by killing the most coupled dependency first**, even if intermediate steps are “temporary”.
- **Treat observability as a feature**: you can’t optimize what you can’t measure.
- **Avoid service over-fragmentation**: start broad, then split once boundaries are proven.

## 12. Common misconceptions

- “A single DB can’t scale” → A single logical metadata DB can scale with replicas, caching, batching, and careful schema/index design. The trade is operational simplicity vs horizontal write scaling.
- “JIT means slower” → JIT can be faster for most users if the CDN caches derived assets; the first request pays the compute cost, repeats are fast.
- “Dual-writes are easy” → Dual-writes are deceptively hard; reconciliation, idempotency, and partial failure handling are the real work.

## 13. Revision cheat sheet

- **Old state:** media logic inside Python monolith, metadata split across Postgres/Cassandra/Redis, inconsistent workflows per post type.
- **New platform:** Media CRUD APIs + `media_id`, Redis queues + Kubernetes workers, single Postgres metadata store + replicas, Redis cache, JIT image optimizer/packager.
- **Migration stages:** Define (`media_id`) → Consolidate (pass-through reads, dual-write writes, early key use cases) → Streamline (single metadata store, deprecate legacy) → Optimize (ongoing).
- **Outcomes:** 3–5x faster, p99 20–40ms vs 100–130ms, faster onboarding, better observability, improved reliability.

## 14. Self-test questions

1) Why does introducing a `media_id` reduce coupling?  
<details><summary>Answer</summary>
Because workflows across posts/comments/chat can reference a single media resource without embedding media processing logic and schema decisions inside each product workflow. The platform owns the lifecycle keyed by `media_id`.
</details>

2) What problem do pass-through reads solve during migration?  
<details><summary>Answer</summary>
They let clients integrate with the new API surface immediately while the platform still reads from legacy stores. This decouples “client adoption” from “data migration completion”.
</details>

3) What are the two most common risks of dual-writes?  
<details><summary>Answer</summary>
Partial failures (one write succeeds, one fails) and divergence over time, requiring reconciliation/backfills and careful read routing during cutover.
</details>

4) Why is p99 a better metric than average latency here?  
<details><summary>Answer</summary>
Because user experience is dominated by tail behavior, and multi-dependency systems often have a small fraction of requests that get much slower due to contention or slow downstream calls.
</details>

5) How can JIT optimization both reduce storage cost and improve iteration speed?  
<details><summary>Answer</summary>
You don’t need to precompute and store every thumbnail variant. You can add new sizes/formats by changing the optimizer logic and rely on CDN caching for popular variants.
</details>

6) What does “avoid overly fragmented microservices” mean in practice?  
<details><summary>Answer</summary>
Don’t split a system into many tiny services before boundaries are proven. Start with a broader service that owns a cohesive domain, then split along clear seams once requirements stabilize.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| TL;DR | Move beyond monolith to media platform, 3–5x faster APIs, better iteration and reliability, powers many features | 📰 plain English; TL;DR bullets; §§2–4 |
| Background | Media use cases expanded across product and internal systems | 📰 plain English; §2 |
| Background | Media stack originally part of Python monolith, hard to innovate | 📰 plain English; §2 |
| Background | Metadata scattered across multiple DBs and models, workflows differ by post type | 📰 plain English; §2 |
| Media workflows in monolith: API | No dedicated media APIs beyond basic metadata retrieval | 📰 plain English; §2 |
| Media workflows in monolith: Metadata | Post-coupled model, four tables across Postgres/Cassandra/Redis | 📰 plain English; Keywords; §2 |
| Media workflows in monolith: Maintainability | Dependencies made testing/iteration hard | 📰 plain English; §2 |
| Media workflows in monolith: Reliability/perf/obs | Observability limited, perf hard to measure, monolith stability impacted media | 📰 plain English; §2; §9 |
| Towards unified platform | Platform provides CRUD APIs + event-driven integration | 📰 plain English; Keywords; §3 |
| Requirements list | Scalability, simplified single DB model, consolidation, safety/security, teams focus on innovation, dev experience | §2 requirements; TL;DR |
| Components list: API layer | Auth/validation, serve or enqueue | §5.1 |
| Components list: Queues | Redis queues coordinate async tasks | §5.2 |
| Components list: Workers | Kubernetes deployments process queued tasks | §5.3 |
| Components list: DB/cache | Single Postgres + replicas + Redis cache for metadata | §5.4 |
| Components list: Sub-systems | Workers forward to video processing engine | §5.5 |
| Components list: JIT services | Media packager + image optimizer controlled via URL params | §5.6 |
| Components list: integrations | Uses Auth service + Thing service for permission validation | §5.7 |
| Execution overview | Four stages, parallel workstreams, expose simple APIs early, hide complexity behind APIs | 📰 plain English; §3; §7.3 |
| Define | Decouple media around `media_id` | Prereq 1.1; §4; §11 |
| Consolidate | Migrate read/write paths, prioritize critical paths, accept some issues temporarily | 📰 plain English; §7.3 |
| Consolidate: API activation | Pass-through reads, dual-writes and migration for writes | Prereq 1.3; coverage rows; §10 |
| Consolidate: metadata consolidation | Remove DB tightly coupled to monolith, dual-write too costly | 📰 plain English; §7; §10 |
| Consolidate: video post creation | Add new API for video processing, monolith blocked progress | 📰 plain English; §5.5 |
| Streamline | Deprecate remaining DBs and legacy APIs, reach single metadata store | 📰 plain English; §13 cheat sheet |
| Takeaway: quick wins | Move fast, temporary solutions, build metadata store, three migrations, kill Cassandra first, intermediate Redis | 📰 plain English; §7.3; Keywords |
| Takeaway: rethink workflows | Redesign tightly coupled monolith workflows, e.g. post ID generation during processing | 📰 plain English; §2; §10 |
| Takeaway: alpha launches | Low traffic rollout to surface unknowns, track dependencies with designs | 📰 plain English; §8; §10 |
| Takeaway: avoid fragmentation | Consolidate narrow video service back into main post service | §7.4; §10; §11 |
| Outcomes: 3–5x faster | Faster APIs with Golang + performant DB | TL;DR; §6 |
| Outcomes: p99 20–40ms | Tail latency improved vs 100–130ms legacy | TL;DR; §6 |
| Outcomes: days vs weeks | Faster onboarding; Growth video format experiments saved weeks | 📰 plain English; TL;DR |
| Outcomes: JIT optimization | CDN-layer dynamic thumbnails replace pre-generation to storage | Prereq 1.6; §5.6 |
| Outcomes: observability | End-to-end observability for bottlenecks | §8; §11 |
| Outcomes: minimal disruption | Most work caused minimal service disruption | 📰 plain English; §7.3 |
| Outcomes: reliability | Isolate media workflows from monolith dependencies | TL;DR; §9 |
| Future work | Streamline APIs for ML and AI synchronous features, storage efficiency, delivery perf | 📰 plain English; §9 |

## References

- [Evolving Reddit's Media Infrastructure](https://www.reddit.com/r/RedditEng/comments/1k4o2mc/evolving_reddits_media_infrastructure/)
- [Reddit Media Metadata Store — Explained](reddit-media-metadata-store.md)

