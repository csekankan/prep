# Scaling, rearchitecting, and decomposing Confluence Cloud — Explained

> **Source:** [Scaling, rearchitecting, and decomposing Confluence Cloud](https://www.atlassian.com/blog/atlassian-engineering/scaling-rearchitecting-and-decomposing-confluence-cloud) · Atlassian · Oct 21, 2020
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** Source text was provided via local cache (images not captured, diagrams recreated from text). The post references an earlier “Project Vertigo” blog post, but that source was not provided, so details are limited to what this post states.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Confluence Cloud is Atlassian’s hosted Confluence product. By 2015 it needed a big architectural shift to support cloud scale. Atlassian began “Project Vertigo” to move Confluence from a single-tenant setup (one customer per deployment) toward a **stateless multi-tenant** architecture on AWS.

📄 From the source: Vertigo worked. It leaned on AWS infrastructure to improve scale, reliability, and performance, and it enabled frequent, seamless deployments and faster onboarding of customers. But at higher scale, new bottlenecks appeared.

📄 From the source: In Vertigo, each AWS region is divided into multiple **tenant shards**. A shard is a logical grouping of compute and resources for a set of tenants. Each shard includes:
- Amazon RDS for PostgreSQL
- Amazon SQS queues
- Amazon EC2 compute for web nodes (serve HTTP requests)
- Amazon EC2 compute for worker nodes (process queue messages)
- Amazon ElastiCache for Memcached

📄 From the source: Tenants are placed into shards based on traffic patterns. In each shard there’s an RDS instance, and **each tenant has a dedicated SQL database on that RDS instance**. Atlassian enforced per-tenant and per-JVM limits on the number of DB connections to avoid “noisy neighbor” problems (one tenant starving others). For search, they relied on external platform services called **Search and Smarts** to handle scale and relevance.

📄 From the source: Even though web and worker nodes could scale out, the database could not. In this multi-tenant Java webapp, requests were holding onto DB connections longer than desired. When connections were exhausted, customers saw more errors (especially at peak traffic). Async workers also increased DB load, so they had to throttle workers during peaks to ensure web nodes had enough connections. The conclusion: they needed to reduce load on the monolithic database and revisit the architecture.

📄 From the source: They identified expensive tables and queries by analyzing RDS query CPU/runtime using metrics and logs. Then they chose to **decompose** (“split out”) those hot tables into new services that own their data, so the monolith makes fewer calls to the monolithic RDS database.

📄 From the source: They considered two options:
- Keep the monolith and add read replicas (Amazon Aurora) to scale reads
- Use DynamoDB for horizontally scalable storage for decomposed services

📄 From the source: For the decomposed use cases they cared about, DynamoDB fit better for the latency targets. They describe DynamoDB as a key-value/document database that provides **single-digit millisecond performance at scale**.

📄 From the source: Their motivations for decomposition were:
- **Scale**: remove the DB connection bottleneck via horizontal scaling and better performance
- **Reliability via reduced blast radius**: prevent one bad request/tenant from hurting others
- **Team autonomy**: clear ownership boundaries to improve developer velocity and confidence

📄 From the source: They set principles for new services:
- **Multi-region deployments**: all new services are deployed in six regions (US East N. Virginia, US West Oregon, EU Ireland & Frankfurt, APAC Singapore & Sydney). Tenants call services within their own region to avoid cross-region latency.
- **Low latency**: use latency-based routing, caching optimizations, and global replication where possible.
- **Security**: encryption at rest by default, and restrict which services can call endpoints using a whitelist of authorized issuers.
- **High availability**: multiple AZs per region; test AZ failovers. For non-UGC data, replicate globally and fail over requests to other regions.
- **Focus on metrics**: automate anomaly detection and alerts for latency and reliability; use progressive rollouts and automatic rollbacks based on error rates.
- **Operational excellence**: runbooks, operational tools, and regular “war games” for incident readiness.

📄 From the source: They then introduce “Burning Man”, the codename for a new architecture and decomposition journey. They use the Hoover Dam as an analogy: before building the big structure, engineers dug diversion tunnels to route water around the build site. Similarly, before decomposing Confluence, Atlassian built “diversion tunnels” for traffic routing between the old monolith and new services.

📄 From the source: The first two new backend services were:
- `cc-proxy`: a low-latency, high-throughput routing layer between the Atlassian Proxy and Confluence
- `cc-ledger`: a low-latency lookup service that tells `cc-proxy` whether a given request should go to the old monolith (“Old stack”) or the new decomposed services (“New stack”)

📄 From the source: `cc-proxy` is deployed per region and uses Nginx and Lua. It handles around **30K requests per second**, keeps latency **under 25ms**, and targets **99.99% success rate**. All requests from Atlassian Proxy go to `cc-proxy`. `cc-proxy` consults `cc-ledger` for routing info. The ledger reply includes whether to route to old/new stack, plus region and URL metadata. This allows granular routing by tenant and even by specific content ID, enabling gradual rollouts. If issues happen, update ledger entries to fall back to monolith.

📄 From the source: Low latency routing is supported by DNS aliases and latency-based routing via Amazon Route 53.

📄 From the source: `cc-ledger` is also low-latency and high-throughput. It’s built using asynchronous reactive streams with non-blocking backpressure. Atlassian used Spring WebFlux, multi-region DynamoDB Global Tables, and DynamoDB Accelerator (DAX). They chose DAX partly because it provides a write-through caching layer that integrates caching logic into the application.

📄 From the source: `cc-ledger` stores mappings like `tenantId:contentId -> {old_stack or new_stack}` plus routing metadata. If content can be served by the new stack, ledger responds so proxy can route to new stack; otherwise proxy routes to monolith.

📄 From the source: Ledger’s deployment uses Route 53 + an Application Load Balancer, multiple EC2 instances in an Auto Scaling Group, and DynamoDB with DAX (within a region). As more services are decomposed, Atlassian reuses this routing mechanism to move traffic off the monolith safely.

📄 From the source: For seamless transition, they started by routing low-traffic pages (Page History and Onboarding) for new tenants to the new stack, while other content still went to the old stack. They rolled out carefully to a small set of tenants in `us-west`, monitored latency and error metrics, then expanded across regions once confident. They also tested regional failovers so the routing path works even if an AWS region goes down.

📄 From the source: Next steps were to move comments rendering to a decomposed service (so comments don’t hit the monolith DB). After comments, they planned to render actual page content from new services. They end by reiterating: build routing infrastructure first, then decompose safely over time.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Confluence Cloud | Atlassian’s hosted Confluence product, running as a shared multi-tenant SaaS. |
| Single-tenant | Each customer runs on isolated infrastructure, which simplifies isolation but scales operationally poorly. |
| Multi-tenant | Multiple customers share the same service fleet, with isolation enforced via data and resource controls. |
| Stateless | App nodes do not rely on local memory as the source of truth between requests, enabling easy scale-out. |
| Project Vertigo | Atlassian’s 2015 effort to move Confluence Cloud to a stateless multi-tenant AWS-based architecture. |
| Region | An AWS geographic area (e.g., `us-west-2`) where services run close to tenants. |
| Shard (tenant shard) | A logical slice of infrastructure resources for a subset of tenants inside a region. |
| Amazon RDS for PostgreSQL | Managed relational database used per shard, with separate tenant databases on shared RDS instances. |
| Amazon EC2 | Virtual machines used for Confluence web nodes and background worker nodes. |
| Web-server node | EC2 instances that synchronously serve HTTP requests. |
| Worker node | EC2 instances that asynchronously process queued jobs (e.g., via SQS). |
| Amazon SQS | Managed queue for decoupling background work from request handling. |
| Amazon ElastiCache for Memcached | Managed Memcached used as an in-memory cache layer. |
| Noisy neighbor | Multi-tenant failure mode where one tenant consumes shared resources and degrades others. |
| DB connection (pool) | A finite pool of database sessions; exhaustion causes queueing, timeouts, and errors under load. |
| JVM | The Java process runtime; the blog mentions per-JVM connection limits to reduce contention. |
| Monolith | The original Confluence application stack backed by an RDS PostgreSQL database. |
| Decomposition | Splitting expensive monolith tables into separate services that own their own storage and APIs. |
| Blast radius | The scope of impact when something goes wrong; decomposition aims to reduce how many tenants/features are affected. |
| Amazon Aurora (read replicas) | A managed database option considered to scale reads via replicas, while keeping the monolith DB model. |
| Amazon DynamoDB | AWS key-value/document database used for horizontally scalable storage with low latency. |
| Single-digit millisecond latency | DynamoDB’s typical low-latency goal at scale, cited as the motivation for choosing it. |
| Kafka | Event streaming platform mentioned for certain low-latency use cases in the new stack. |
| Burning Man | Codename for the new Confluence Cloud architecture and decomposition journey described in the post. |
| Atlassian Proxy (AP) | Front proxy layer in front of Confluence; it forwards requests into `cc-proxy`. |
| `cc-proxy` | Nginx+Lua service that routes each request to monolith or new services based on `cc-ledger` answers. |
| Nginx | High-performance reverse proxy used inside `cc-proxy` for request handling and routing. |
| Lua | Scripting language used within `cc-proxy` to implement routing logic efficiently. |
| `cc-ledger` | Service that answers “where should this tenant+content be served from?” with a fast lookup. |
| Spring WebFlux | Reactive, non-blocking Java web framework used to implement ledger’s high-throughput API. |
| Reactive streams | Programming model for async pipelines; relevant because ledger emphasizes non-blocking backpressure. |
| Backpressure | Mechanism to avoid overload by slowing producers when consumers can’t keep up. |
| DynamoDB Global Tables | Multi-region DynamoDB replication feature used so ledger data is available in many regions. |
| DAX | DynamoDB Accelerator, a managed in-memory cache providing write-through caching for DynamoDB. |
| Write-through cache | Cache strategy where writes go to cache and backing store in one operation path, simplifying consistency handling. |
| Amazon Route 53 | DNS service used for latency-based routing and per-region aliases to keep calls local. |
| Application Load Balancer (ALB) | Layer-7 load balancer used in front of `cc-ledger` instances inside a region. |
| Auto Scaling Group (ASG) | Group of EC2 instances that scales in/out based on load, used for ledger’s compute. |
| Progressive rollout | Gradually shifting traffic to new systems while monitoring error/latency metrics and rolling back if needed. |
| Region failover | Operational practice of routing traffic away from a failing AWS region to maintain service availability. |

## TL;DR (5 bullets max)

- **Vertigo (2015) made Confluence Cloud stateless + multi-tenant on AWS, but DB connections became the scaling bottleneck.**
- **Atlassian chose to decompose high-cost tables into new services (often backed by DynamoDB) to scale horizontally and reduce blast radius.**
- **They built “diversion tunnels” first: `cc-proxy` (Nginx/Lua) + `cc-ledger` (WebFlux + DynamoDB Global Tables + DAX) to route per-tenant/per-content traffic.**
- **Granular routing enabled safe rollouts (start with low-traffic pages, slow ramp, monitor, fast rollback via ledger changes).**
- **The big lesson: invest in routing + multi-region primitives first, then migrate incrementally without breaking customers.**

## 1. Prerequisites — concepts you need first

### Multi-tenant shards (and noisy neighbors)
**What it is:** A shard is a logical bundle of compute and data resources shared by a subset of tenants. Multi-tenant means multiple customers share the same shard, so isolation is enforced in software and resource limits.
**Why it matters here:** Vertigo’s shard model improved scalability, but it made shared bottlenecks (like DB connections) more painful and “noisy neighbor” risks more acute.
**How it works (tiny example):** 💭 Suppose shard S1 hosts tenants T1–T100. If T1 runs a report that opens 200 DB connections, everyone else suffers. So you cap: “per tenant max 20 connections” and “per JVM max 10 connections”, which bounds damage but can cause throttling under spikes.

### DB connection pools as a hard scalability ceiling
**What it is:** A pool is a fixed set of DB sessions reused by requests. Each active query holds one connection until it completes and the connection is released.
**Why it matters here:** 📄 From the source: requests held connections too long; exhaustion led to errors; workers had to be throttled to protect web traffic.
**How it works (tiny example):** 💭 If a tenant has 30 connections and peak traffic generates 200 concurrent requests that each need a connection for 50ms, only 30 run; 170 queue, time out, or fail. Scaling app nodes won’t help if the DB pool is the limiter.

### Service decomposition (own your data, reduce coupling)
**What it is:** Split a monolith into services where each service owns its data and exposes APIs, reducing shared database contention.
**Why it matters here:** 📄 From the source: the goal was to reduce load on the monolith DB by moving “expensive tables” behind new services.
**How it works (tiny example):** 💭 Instead of monolith querying `comments` table on every page render, a `comments-service` owns comment data in DynamoDB and exposes `GET /comments?contentId=C1`, reducing monolith DB reads.

### DynamoDB partitioning (hot keys and throughput)
**What it is:** DynamoDB stores items by partition key; throughput is distributed by key. Hot keys can become bottlenecks.
**Why it matters here:** Ledger’s core data is `tenantId:contentId -> route`, which must support high read QPS with low latency.
**How it works (tiny example):** 💭 Partition key `tenantId#contentId`. If one content ID is extremely hot (e.g., a company homepage), that key may receive huge traffic. You may need caching (DAX) and/or request-level memoization to avoid hot-partition limits.

### Global Tables and multi-region locality
**What it is:** Global Tables replicate DynamoDB tables across regions, so reads/writes can be served locally while data converges across regions.
**Why it matters here:** 📄 From the source: all services deploy to six regions; tenants call services in-region to avoid cross-region latency.
**How it works (tiny example):** 💭 A ledger entry written in `us-west` (“T1:C1 -> new stack”) replicates to `eu-west` so if T1 is in EU, its in-region ledger reads don’t need cross-region hops.

### DAX and write-through caching
**What it is:** DAX is an in-memory cache in front of DynamoDB, handling cache reads and write-through updates.
**Why it matters here:** 📄 From the source: DAX was a core reason for choosing this stack because it integrates caching logic and supports very high request rates.
**How it works (tiny example):** 💭 On `PUT route(T1,C1)=new`, the service writes through DAX which persists to DynamoDB and updates cache. On `GET route(T1,C1)`, DAX hits memory most of the time, reducing DynamoDB load.

### Reactive streams and backpressure (overload safety)
**What it is:** Non-blocking request handling where work is processed asynchronously; backpressure propagates “slow down” signals when downstream capacity is saturated.
**Why it matters here:** 📄 From the source: ledger is built for high throughput using reactive streams + non-blocking backpressure.
**How it works (tiny example):** 💭 If ledger receives 50k rps but DynamoDB can only serve 40k rps, backpressure prevents the service from creating an unbounded queue of in-flight requests that would blow up memory or thread pools.

## 2. The problem

### Context and requirements

📄 From the source: Vertigo moved Confluence Cloud into a stateless multi-tenant AWS architecture with shards per region, and it improved deployments and onboarding.

📄 From the source: As Confluence Cloud grew, Atlassian needed the next step focused on:
- scale (handle growth without DB connection starvation)
- performance (low latency even at high load)
- resilience (reduce blast radius; handle AZ/region failures)
- developer velocity (team ownership boundaries)

### Previous architecture (Vertigo) and why it broke at scale

📄 From the source: Vertigo scaled web and workers horizontally, but **the database could not scale in the same way**.

🧠 Engineering knowledge: In many multi-tenant Java monoliths, a single database tier becomes the shared chokepoint because:
- each request may require multiple queries
- ORM patterns can lead to extra queries and longer-lived transactions
- background workers compete for the same connection pool
- connection limits exist at the DB (max connections) and at the app (pool size)

📄 From the source: The specific symptom Atlassian calls out is **DB connection exhaustion**:
- requests took longer to release DB connections
- when connections ran out, error rates increased during peak traffic
- workers also hit the DB, forcing throttling to preserve connections for web requests

### Why a new design was necessary

📄 From the source: They needed to **reduce load** on the monolith DB. Their plan was to:
- identify expensive queries and “most expensive tables”
- split those out into new services that own their own data
- use horizontally scalable storage (DynamoDB) for the decomposed services where it fit

## 3. The solution at a glance

📄 From the source: Before moving lots of functionality off the monolith, Atlassian built two routing services: `cc-proxy` + `cc-ledger`. These act as “diversion tunnels” so traffic can be directed to old or new stacks at very fine granularity.

```mermaid
flowchart LR
  AP["Atlassian Proxy (AP)"] --> CP["cc-proxy (Nginx + Lua)"]

  CP -->|lookup route| CL["cc-ledger (WebFlux)"]
  CL --> DAX["DAX cache"]
  DAX --> DDB["DynamoDB (Global Tables)"]

  CP -->|route old| MONO["Old stack: Confluence monolith\nEC2 web+workers + RDS Postgres + SQS"]
  CP -->|route new| NEW["New stack: decomposed services\nEC2 + DynamoDB + Kafka (some use cases)"]
```

One-paragraph explanation:
📄 From the source: every request enters `cc-proxy`, which asks `cc-ledger` “for this tenant and content, should I send the request to the old monolith or the new decomposed stack?” Ledger answers from a low-latency DynamoDB-backed mapping. Proxy routes accordingly. This lets Atlassian migrate specific pages/features incrementally and roll back quickly by changing ledger entries.

## 4. How it works — step by step

### Running example: routing one tenant’s page history

We’ll use the same identifiers the blog uses:
- Tenant: `T1`
- Content/page ID: `C1`
- Initially, only “Page History” is supported by the new stack for `T1:C1`.

#### Data model (the “ledger entry”)

💭 Assumption / hypothetical: represent a ledger item like this (the source does not define an API schema, so this is illustrative only):

```json
{
  "pk": "tenant#T1",
  "sk": "content#C1",
  "route": "NEW_STACK",
  "region": "us-west-2",
  "targetBaseUrl": "https://cc-newstack.us-west-2.atlassian.net",
  "allowedPaths": ["/wiki/pages/viewpage.action", "/wiki/pages/history.action"],
  "updatedAt": "2020-10-21T12:00:00Z"
}
```

#### Request flow (numbered)

1) Client hits Confluence via Atlassian’s edge/proxy.
2) 📄 From the source: AP forwards the HTTP request to `cc-proxy` in the tenant’s region.
3) `cc-proxy` extracts routing keys: `tenantId=T1`, `contentId=C1`, and the request path (e.g., `/wiki/pages/history.action`).
4) `cc-proxy` calls `cc-ledger` with `tenantId=T1` and `contentId=C1`.
5) 📄 From the source: `cc-ledger` does a low-latency lookup in DynamoDB (accelerated by DAX) and returns:
   - whether to use old or new stack
   - region and URL metadata required for routing
6) `cc-proxy` forwards the request:
   - to monolith if the ledger says old stack, or
   - to the new stack endpoint if the ledger says new stack.
7) Response returns back through `cc-proxy` to AP to the client.
8) 📄 From the source: if something goes wrong, Atlassian can change ledger entries to route `T1:C1` back to the monolith quickly.

```mermaid
sequenceDiagram
  participant Client as Client
  participant AP as AtlassianProxy
  participant CP as ccProxy
  participant CL as ccLedger
  participant DAX as DAX
  participant DDB as DynamoDB
  participant Mono as Monolith
  participant New as NewStack

  Client->>AP: GET /wiki/pages/history.action?contentId=C1
  AP->>CP: Forward request for tenant T1
  CP->>CL: Lookup route for (T1, C1)
  CL->>DAX: GetItem(T1,C1)
  DAX->>DDB: ReadThrough on miss
  DDB-->>DAX: Item(route=NEW_STACK, targetUrl, region)
  DAX-->>CL: Cached item
  CL-->>CP: route=NEW_STACK + routing metadata
  CP->>New: Forward request to new stack
  New-->>CP: 200 OK + page history payload
  CP-->>AP: 200 OK
  AP-->>Client: 200 OK
```

### Why this routing layer is a “decomposition enabler”

📄 From the source: Atlassian started with low-traffic pages (Page History, Onboarding) and new tenants, monitored metrics, then expanded. The key idea is that routing is:
- **fine-grained** (tenant + content ID)
- **reversible** (switch back to monolith by updating ledger)
- **regional** (Route 53 latency-based routing keeps calls local)

## 5. Deep dive — internals

### Vertigo shard architecture (what ran where)

In simple terms: Vertigo made Confluence Cloud scale by spreading tenants across shards, but each shard still relied on a shared relational database tier that became the bottleneck.

📄 From the source: a shard contains EC2 web nodes, EC2 worker nodes, RDS Postgres, SQS, and Memcached.

```mermaid
flowchart TD
  subgraph Region["One AWS region (simplified)"]
    subgraph Shard["Tenant shard (logical grouping)"]
      WEB["EC2 web nodes\nHTTP request handling"]
      WRK["EC2 worker nodes\nAsync job processing"]
      SQS["SQS queues"]
      RDS["RDS PostgreSQL\n(one instance per shard)\n(many tenant DBs)"]
      MEM["ElastiCache Memcached"]

      WEB -->|reads/writes| RDS
      WRK -->|reads/writes| RDS
      WRK <-->|consume| SQS
      WEB -->|cache| MEM
      WRK -->|cache| MEM
    end
  end
```

🧠 Engineering knowledge: Even if each tenant has a dedicated database schema or database, when those databases share a single RDS instance, you still share:
- CPU, RAM, disk I/O
- max connections and connection setup overhead
- maintenance operations (vacuum, backups, failover) and their blast radius

### Why “DB connections” are the critical resource in this story

In simple terms: the system failed under load not because it couldn’t add app servers, but because it couldn’t create unlimited safe parallelism at the database layer.

📄 From the source: the Java-based web application held connections too long. When connections ran out, error rates increased. Workers competed for the same DB resources, forcing throttling.

🧠 Engineering knowledge: connection exhaustion tends to show up as:
- elevated request latency (queueing for pool slots)
- timeouts and 5xx errors
- cascading failures (threads blocked waiting for connections, reducing throughput)
- “thundering herd” retry storms that worsen contention

Worked micro-example (numbers):
💭 Assumption / hypothetical:
- Tenant `T1` has a pool of 25 DB connections.
- Peak hour: 1,000 rps for `T1`.
- Each request needs 3 queries and holds the connection for 30ms total due to locks/GC/slow queries.
Then the theoretical max throughput per tenant from the DB pool is roughly \(25 / 0.03 \approx 833\) requests/second (ignoring multi-query overlap). At 1,000 rps you are guaranteed to queue and time out. Adding more web nodes does not change the DB pool ceiling.

### The “what to decompose” method (how you pick candidates)

In simple terms: you don’t decompose randomly. You look for the tables/queries that consume the most database time and move those behind new APIs so the monolith calls the DB less.

📄 From the source: Atlassian analyzed RDS queries using metrics/logs, focusing on CPU and runtime for queries, to find ideal candidates to split out.

🧠 Engineering knowledge: a practical decomposition workflow often looks like:
1) Identify top queries by total time (latency × frequency) and by lock contention.
2) Identify “hot tables” with heavy read/write amplification.
3) Decide the ownership boundary: “this service owns this entity and its consistency rules.”
4) Create a service API that meets latency and availability goals.
5) Migrate incrementally (dual-read, dual-write, or backfill + cutover).

Worked example: picking “expensive” tables from DB metrics  
💭 Assumption / hypothetical: imagine the top query groups on a shard’s RDS look like this:

| Query group (simplified) | Avg latency | QPS | Total DB time / sec | Likely action |
|---|---:|---:|---:|---|
| `SELECT * FROM comments WHERE content_id=?` | 12ms | 2,000 | 24,000ms | Candidate: `comments-service` |
| `INSERT INTO notifications ...` | 8ms | 1,500 | 12,000ms | Candidate: async + new service |
| `SELECT * FROM page_history WHERE page_id=?` | 30ms | 200 | 6,000ms | Candidate: page history first (low traffic) |
| `UPDATE page SET ...` | 25ms | 100 | 2,500ms | Keep in monolith longer (write-heavy, complex) |

🧠 Engineering knowledge: You usually start by decomposing read-heavy or clearly bounded entities (like “page history” or “comments”), because you can migrate reads behind a new API with less risk than deeply transactional write paths.

📄 From the source: they specifically compared Aurora read replicas vs DynamoDB, and chose DynamoDB for their decomposed use cases due to latency and horizontal scaling.

### `cc-proxy` (routing at high QPS)

In simple terms: `cc-proxy` is a fast regional traffic director that decides “old vs new” per request.

📄 From the source: `cc-proxy` sits between AP and Confluence, uses Nginx + Lua, and serves around 30K rps under 25ms with 99.99% success.

What it must do (constraints inferred from the source):
- route everything, so it must be highly available and low latency
- add minimal overhead to each request
- support gradual rollout and instant rollback

🧠 Engineering knowledge: Why Nginx + Lua is plausible here:
- Nginx handles high concurrency efficiently (event-driven I/O)
- Lua scripting can implement dynamic routing decisions without heavier app frameworks

Worked example: “tenant + content” routing decision
💭 Assumption / hypothetical:
- request: `GET /wiki/pages/history.action?contentId=C1` for tenant `T1`
- proxy calls ledger and receives `NEW_STACK` plus `targetBaseUrl`
- proxy rewrites upstream to `https://cc-newstack.../wiki/pages/history.action?contentId=C1`

Key operational property (from the source):
📄 From the source: changing ledger entries can quickly revert routing to the monolith if the new stack misbehaves.

### `cc-ledger` (fast, safe routing lookups)

In simple terms: `cc-ledger` is a globally replicated key-value lookup service that answers routing decisions in a few milliseconds.

📄 From the source: ledger stores mappings `tenantId:contentId -> {old_stack or new_stack}` plus metadata. It uses Spring WebFlux (reactive), DynamoDB Global Tables (multi-region), and DAX (cache).

Recreated deployment diagram (per region, based on text):

```mermaid
flowchart LR
  R53["Route 53\nlatency-based DNS"] --> ALB["ALB\nHTTP load balancer"]
  ALB --> ASG["EC2 Auto Scaling Group\ncc-ledger instances"]
  ASG --> DAX["DAX cluster"]
  DAX --> DDB["DynamoDB table\n(Global Tables replica)"]
```

🧠 Engineering knowledge: Why “reactive + backpressure” matters in a lookup service
- At very high concurrency, thread-per-request models can saturate thread pools and context switching.
- Reactive I/O keeps fewer threads busy waiting on network calls.
- Backpressure helps avoid uncontrolled queues when DynamoDB/DAX slows down.

Worked micro-example: backpressure effect
💭 Assumption / hypothetical: ledger can hold at most 10,000 in-flight lookups safely.
- Without backpressure: at 50k rps a transient 1s slowdown could enqueue 50k pending tasks, spiking memory and latency.
- With backpressure: the system applies admission control (e.g., limit concurrency), returning fast errors or slowing acceptance so it remains stable.

### Multi-region routing and latency locality

In simple terms: you keep requests in-region so you don’t pay inter-region latency for every lookup and every backend call.

📄 From the source: all new services deploy to six regions and tenants call services within their region. `cc-proxy` achieves low latency via DNS aliases and Route 53 latency-based routing.

🧠 Engineering knowledge: “Latency-based routing” means Route 53 can direct a client/request to the region that yields lowest network latency (often closest geographically). This helps keep:
- AP → `cc-proxy` in-region
- `cc-proxy` → `cc-ledger` in-region
- `cc-proxy` → backend stack endpoints in-region

Recreated “stay in-region” routing diagram:

```mermaid
flowchart LR
  User["User in EU"] --> DNS["Route 53\nlatency-based routing"]
  DNS --> EUProxy["cc-proxy (EU region)"]
  EUProxy --> EULedger["cc-ledger (EU region)"]
  EULedger --> EUDax["DAX (EU)"]
  EUDax --> EUDdb["DynamoDB (EU replica)\nGlobal Tables"]
  EUProxy --> EUOld["Old stack (EU)\nmonolith shard"]
  EUProxy --> EUNew["New stack (EU)\ndecomposed services"]
```

Worked example: what “avoid cross-region” saves  
💭 Assumption / hypothetical: if an inter-region round-trip adds ~80ms, then doing `cc-proxy (EU) -> cc-ledger (US)` would instantly blow a “<25ms” routing target. Keeping ledger and targets in the same region makes low-latency routing feasible.

### Migration pattern: start small, then expand

In simple terms: you reduce risk by migrating low-traffic, low-impact flows first, measure, then widen the cutover.

📄 From the source: Atlassian started with Page History and Onboarding, rolled out slowly to selected tenants in `us-west`, monitored latency and errors, then expanded to all tenants and regions.

🧠 Engineering knowledge: This is a classic progressive delivery strategy:
- dark launch (deploy but route zero traffic)
- small canary (few tenants)
- expand by region / tenant cohorts
- automatic rollback based on SLO guardrails

Recreated rollout control loop:

```mermaid
flowchart TD
  Deploy["Deploy new service\n(all regions)"] --> Canary["Enable routing for small cohort\nvia ledger entries"]
  Canary --> Observe["Observe latency + error rate\n(anomaly detection)"]
  Observe -->|healthy| Expand["Expand cohort / regions"]
  Observe -->|unhealthy| Rollback["Rollback by updating ledger\nroute back to monolith"]
  Expand --> Observe
```

## 6. Scaling & performance math

### The bottleneck they hit: DB connection exhaustion

📄 From the source: web tier scaled out, DB did not; connection exhaustion increased error rates; workers had to be throttled.

Back-of-envelope model (illustrative):
💭 Assumption / hypothetical:
- Each shard’s RDS instance supports ~5,000 max connections safely (often much less in practice, depending on memory and workload).
- Shard hosts 200 tenants; per-tenant cap is 20 connections → 4,000 possible open connections, leaving headroom.
- If peak traffic causes each tenant to want 50 concurrent queries, the cap forces queueing and timeouts.

Key point: **connections are a fixed resource**, so scaling compute can worsen the problem by creating more concurrent DB demand.

### `cc-proxy` throughput and latency budget

📄 From the source: `cc-proxy` handles ~30k rps under 25ms.

Latency budget thinking:
💭 Assumption / hypothetical: For a request that goes through proxy + ledger before reaching backend:
- AP → proxy network + TLS + routing: 2–5ms
- proxy → ledger request/response: 2–8ms (local region)
- proxy internal processing: 1–2ms
- remaining budget for backend: ~10–20ms if you want <25ms overall (not counting client network)

This explains why a low-latency ledger and in-region routing are essential.

### DynamoDB capacity sketch for ledger

📄 From the source: ledger is “millions of requests per second” scale with DAX, and uses DynamoDB Global Tables.

💭 Assumption / hypothetical: Suppose in one region ledger sees 30k rps lookups from proxy.
- If 95% hit DAX, DynamoDB sees 1,500 rps.
- If 99% hit DAX, DynamoDB sees 300 rps.

Engineering implication:
- higher cache hit rate reduces DynamoDB cost and risk of hot partitions
- but cache hit rate depends on key distribution (tenant/content locality) and TTL strategy

### What changes at 10× and 100×

At 10× (300k rps proxy):
🧠 Engineering knowledge: the likely bottlenecks become:
- ledger compute and network saturation (ALB + EC2)
- DAX node CPU/memory and cluster scaling
- hot keys (one content ID dominating lookups)
- observability and rollout safety (more impact per mistake)

At 100× (3M rps proxy):
🧠 Engineering knowledge: you must assume:
- strict admission control and load shedding in proxy/ledger
- stronger multi-layer caching (proxy-side, edge-side, DAX)
- aggressive key design to avoid hot partitions
- more automation for rollouts and failovers, because manual ops won’t scale

## 7. Design decisions & alternatives

### Why build routing (“diversion tunnels”) before decomposing everything?

📄 From the source: the proxy+ledger routing layer enables gradual, granular migration and rollback.

🧠 Engineering knowledge: without a routing control plane, migrations often require:
- flagging logic inside the monolith (complex and risky)
- per-request dual reads/writes (hard to keep consistent)
- big bang cutovers (high risk)

### Alternatives considered (from the source) + tradeoffs

| Choice | Pros | Cons | When to choose |
|---|---|---|---|
| Keep monolith + add Aurora read replicas | Lower app rewrite; scale read-heavy traffic | Doesn’t fix write/connection contention; operational blast radius remains large | Workload is mostly reads and schema is stable |
| Decompose services + DynamoDB | Horizontal scale; lower latency for key-value access; reduced blast radius | Consistency/modeling changes; new operational complexity; risks around hot partitions | Entities can be modeled as key-value/document and need low latency at scale |
| Decompose services + relational DB per service | Familiar transactions and joins within a service | Harder to scale globally; can recreate connection bottlenecks per service | When strong relational constraints are essential |

📄 From the source: Atlassian picked DynamoDB for their decomposed use cases because of latency and horizontal scaling.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| DB connection exhaustion in monolith | Elevated DB pool wait time, timeouts, 5xx; increased queue latency | Errors during peak traffic for many tenants | Throttle workers, scale down load, route more traffic away via ledger | Decompose hot tables, reduce query time, isolate workloads |
| `cc-ledger` outage in a region | Proxy lookup timeouts; ledger 5xx; SLO alerts | Proxy may be unable to decide routing, risking failed requests | Fallback to cached decisions, fail open to monolith, or fail over to another region (policy-dependent) | Multi-AZ, autoscaling, load shedding, chaos testing |
| DAX cluster degradation | Cache hit rate drops; DynamoDB read QPS spikes | Higher latency and cost; possible throttling | Scale DAX, temporarily increase DynamoDB capacity, reduce TTL reliance | Monitor hit rate, capacity planning, warm caches |
| DynamoDB hot partition | Elevated latency for certain keys; throttled reads/writes | A subset of tenants/content becomes slow | Key redesign, add caching, shard keys, spread load | Model keys carefully; test with production-like skew |
| Route 53 misrouting or DNS issues | Increased cross-region latency; errors in specific geos | Global performance regression | Roll back DNS changes; pin routing temporarily | Change management, staged rollouts, monitoring by region |
| Wrong ledger entry routes traffic to broken new service | Error spikes for affected tenant/content | Tenant-visible failures | Update ledger to route back to monolith quickly | Progressive rollout, guardrails, fast rollback tooling |
| Region outage | Cloud health alarms, traffic drops, synthetic checks fail | Tenants in region impacted | Fail over to other regions for eligible data (non-UGC per source) | Regular region failover drills, multi-region replication |

📄 From the source: Atlassian emphasized runbooks, operational tools, and war games to improve on-call execution.

## 9. Critical evaluation

### Strengths

- **Risk-controlled migration path:** 📄 From the source: tenant+content routing enables gradual rollout and fast rollback.
- **Reduced monolith DB load:** 📄 From the source: decomposing expensive tables reduces calls into the monolith DB.
- **Multi-region from day one:** 📄 From the source: new services must run in six regions and avoid cross-region calls.
- **Clear service ownership:** 📄 From the source: autonomy improves developer velocity and confidence.

### Weaknesses / hidden assumptions

- **Routing correctness is now a tier-0 dependency:** `cc-proxy` and `cc-ledger` must be extremely reliable; bugs can affect all traffic.
- **Consistency complexity:** 🧠 Engineering knowledge: splitting data across services creates distributed consistency problems (e.g., page render needs comments + content + permissions).
- **Hot key risk for tenant/content routing:** ledger lookups keyed by content can skew heavily to a few pages.
- **Debuggability:** 🧠 Engineering knowledge: request routing adds extra hops, logs, and failure modes, requiring strong tracing.

### Improvements to consider (general, not claimed by Atlassian)

💭 Assumption / hypothetical:
- Add proxy-side short TTL caching for ledger decisions to reduce ledger load.
- Add “safe default” routing policy (fail open to monolith for unknown routes).
- Enforce schema/versioning for ledger entries to prevent malformed routing metadata.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as a two-part strategy:
1) **Build a routing control plane** (`cc-proxy` + `cc-ledger`) to safely shift traffic at fine granularity.
2) **Decompose the monolith iteratively**, starting with the highest DB-cost tables and lowest-risk user flows.

Then connect back to goals:
- remove shared bottlenecks (DB connections)
- reduce blast radius
- improve deploy velocity with safe rollouts

### Follow-up questions (with model answers)

**Q1: Why not just scale the database vertically or add read replicas?**  
📄 From the source: Atlassian considered Aurora read replicas, but chose DynamoDB for decomposed services for latency and horizontal scaling.  
🧠 Engineering knowledge: read replicas help read-heavy workloads but don’t fix write contention or connection limits, and the monolith still couples many features to one DB.

**Q2: How do you ensure rollback is fast and safe?**  
📄 From the source: ledger entries control routing; updating them sends traffic back to monolith.  
🧠 Engineering knowledge: you need strong tooling, audit logs, and guardrails around who/what can change routing rules, plus staged rollout policies.

**Q3: What’s the data model for ledger, and how do you avoid hot partitions?**  
📄 From the source: ledger maps `tenantId:contentId -> old/new` plus metadata.  
🧠 Engineering knowledge: choose composite keys, use caching (DAX), and consider sharding strategies for extremely hot pages.

**Q4: What happens if `cc-ledger` is down?**  
📄 From the source: not specified.  
🧠 Engineering knowledge: you define a failure policy—fail open to monolith, fail closed for safety, or use stale cached decisions. The right choice depends on correctness vs availability tradeoffs.

**Q5: How do you migrate a feature like comments off the monolith?**  
📄 From the source: next step is render comments via new services, then page content.  
🧠 Engineering knowledge: typical patterns include backfill, dual-write (with reconciliation), then switching reads via routing, with careful monitoring.

**Q6: How do you prove this reduces blast radius?**  
📄 From the source: decomposition aims to prevent one bad request hurting others.  
🧠 Engineering knowledge: enforce resource isolation per service, per-tenant rate limits, and circuit breakers so failures are contained.

### Common mistakes candidates make

- Treating decomposition as a “microservices rewrite” instead of a targeted bottleneck fix.
- Ignoring routing and rollback mechanics (the most critical part).
- Assuming DynamoDB is “automatically fast” without discussing key design and hot partitions.
- Forgetting multi-region latency and failure behavior.

## 11. Key insights & reusable patterns

- **Decompose around bottlenecks, not org charts.** Use query metrics to pick targets.
- **Build migration infrastructure first.** A routing layer + control plane enables safe incremental change.
- **Prefer in-region dependencies for latency.** Use global replication for metadata/control-plane data.
- **Operational excellence is part of architecture.** Runbooks, war games, and automated rollback are first-class features.

## 12. Common misconceptions

- “If the app tier scales out, the system scales.”  
  DB connections (and DB CPU/I/O) can cap throughput long before app servers.

- “Adding a cache always fixes the database.”  
  Caches help reads, but writes, hot keys, and consistency still matter.

- “Microservices automatically improve reliability.”  
  Only if you truly isolate failure domains; otherwise you can create a distributed monolith.

## 13. Revision cheat sheet

- **Problem:** multi-tenant Java monolith hit DB connection bottlenecks; workers + web traffic competed.
- **Strategy:** decompose expensive tables into services with their own storage, often DynamoDB.
- **Enabler:** build routing “diversion tunnels” first (`cc-proxy` + `cc-ledger`) to shift traffic safely.
- **Data:** ledger maps `tenantId:contentId -> route(old/new)` plus routing metadata.
- **Operations:** multi-region (six regions), low latency (Route 53), HA (multi-AZ), progressive rollouts + rollback.

## 14. Self-test questions

<details><summary>Answer</summary>
1) What specifically prevented Vertigo from scaling indefinitely?  
📄 From the source: the database (DB connections) became the bottleneck even when compute scaled.
</details>

<details><summary>Answer</summary>
2) Why is a routing layer helpful for decomposition?  
📄 From the source: it enables tenant/content-level gradual rollout and quick rollback to monolith.
</details>

<details><summary>Answer</summary>
3) What does `cc-ledger` store, and what is it used for?  
📄 From the source: a mapping of `tenantId:contentId` to `old_stack` vs `new_stack` plus routing metadata, used by `cc-proxy` for routing.
</details>

<details><summary>Answer</summary>
4) What technologies does the blog say power `cc-proxy` and `cc-ledger`?  
📄 From the source: `cc-proxy` uses Nginx + Lua; `cc-ledger` uses Spring WebFlux, DynamoDB Global Tables, and DAX.
</details>

<details><summary>Answer</summary>
5) What rollout strategy did Atlassian describe?  
📄 From the source: start with low-traffic pages and selected tenants in one region, monitor metrics, then expand and test failover.
</details>

<details><summary>Answer</summary>
6) What were Atlassian’s stated principles for new services?  
📄 From the source: multi-region, low latency, security, high availability, metrics focus, operational excellence.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + premise | Journey to improve Confluence Cloud scale, performance, resilience | 📰 intro; §2 |
| “Moving Confluence…” | 2015 Project Vertigo moved to stateless multi-tenant AWS | 📰; Keywords; §5 Vertigo |
| Vertigo success | Better scale/reliability/perf, frequent deployments, faster onboarding | 📰; §2 |
| Vertigo diagram | Region has multiple tenant shards | 📰; §5 Vertigo diagram |
| Shard resources list | RDS Postgres, SQS, EC2 web, EC2 worker, Memcached | 📰; §5 Vertigo diagram |
| Tenant placement | Tenants placed in shard based on traffic | 📰; §1 shards |
| Tenant DB model | Dedicated SQL DB per tenant on shared RDS instance | 📰; §5 Vertigo |
| Noisy neighbor mitigation | Limits on DB connections per tenant and per JVM | 📰; §1 shards example; §5 DB connections |
| Search platform | Search and Smarts handles search scale/performance/relevance | 📰; Keywords |
| Scalability challenges | DB could not scale; connections exhausted; errors at peak | 📰; §2; §6 |
| Java webapp behavior | Requests took longer to release DB connections | 📰; §5 DB connections |
| Workers add load | Async workers add DB load; throttled at peak | 📰; §2; §8 |
| Goal | Reduce load on monolithic DB | 📰; §2 |
| Approach | Decompose expensive tables into services with own data | 📰; §1 decomposition; §5 candidates |
| How they picked | Analyze RDS query metrics/logs, CPU/runtime | 📰; §5 candidates |
| Alternatives | Aurora read replicas vs DynamoDB | 📰; §7 table |
| DynamoDB rationale | DynamoDB chosen for target latencies, horizontal scale | 📰; §7 |
| Reliability goal | Reduce blast radius, avoid bad request impacting others | 📰; §2; §9 |
| Team autonomy goal | Clear boundaries for velocity/ownership | 📰; §2; §9 |
| Principles list | Multi-region, low latency, security, HA, metrics, ops excellence | 📰; §2; §8 |
| Six regions | US East, US West, EU Ireland+Frankfurt, APAC Singapore+Sydney | 📰; Keywords; §5 multi-region |
| Security specifics | Encryption at rest + whitelist of authorized issuers | 📰; §2; Keywords |
| HA specifics | Multi-AZ, AZ failover tests, non-UGC global replication | 📰; §2; §8 |
| Metrics specifics | Anomaly detection, progressive rollouts, auto rollback | 📰; §5 rollout; §8 |
| Ops excellence | Runbooks, tools, war games | 📰; §8; §11 |
| Burning Man intro | New architecture codename, Hoover Dam analogy | 📰; Keywords; §7 |
| “Diversion tunnels” diagram | New services route traffic between monolith and decomposed services | 📰; §3 diagram |
| New stack components | New services use EC2, DynamoDB, Kafka (some cases) | 📰; §3 diagram; Keywords |
| `cc-proxy` role | Between AP and Confluence, routes all requests | 📰; §4 flow; §5 proxy |
| `cc-proxy` numbers | ~30K rps, <25ms, 99.99% success | 📰; §6 proxy budget |
| `cc-proxy` tech | Uses Nginx + Lua | 📰; Keywords; §5 proxy |
| Ledger consultation | Proxy consults ledger, gets region + URL metadata | 📰; §4 |
| Granular routing | Route by tenant and specific content; gradual rollout | 📰; §4; §5 rollout |
| Fast rollback | Update entries to fall back to monolith | 📰; §4; §8 |
| Low latency routing | Route 53 latency-based routing + DNS aliases | 📰; §5 multi-region |
| `cc-ledger` goals | Low-latency lookup with reactive backpressure | 📰; §1 reactive; §5 ledger |
| Ledger tech | Spring WebFlux, Global Tables, DAX | 📰; Keywords; §5 ledger |
| DAX rationale | Write-through caching, integrates caching logic | 📰; §1 DAX; §5 ledger |
| Ledger data | Stores `tenantId:contentId -> old/new` plus metadata | 📰; §4 data model; §5 ledger |
| Ledger deployment | Route 53 + ALB + ASG EC2 + DynamoDB with DAX | 📰; §5 deployment diagram |
| Early routing targets | Page History + Onboarding for new tenants | 📰; §4 and §5 rollout |
| Rollout method | Slow rollout in us-west, monitor, then expand all regions | 📰; §5 rollout |
| Failover testing | Ensure services work if region goes down | 📰; §8; §5 rollout |
| Next steps | Move comments rendering, then page content | 📰; §10 Q5 |
| Conclusion | Routing infrastructure is foundational for future decomposition | 📰; §11 |
| Acknowledgements | Names of contributors | 📰 mentions team broadly (names omitted as non-technical) |

## References

- Atlassian Engineering blog post (primary): `https://www.atlassian.com/blog/atlassian-engineering/scaling-rearchitecting-and-decomposing-confluence-cloud`
- AWS product documentation (background, not fetched for this note): `https://docs.aws.amazon.com/` (DynamoDB, DAX, Route 53, ALB)
