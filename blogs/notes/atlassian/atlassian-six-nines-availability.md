# Atlassian Tenant Context Service (TCS) — from multi-region low latency to six nines availability (2019 → 2022) — Explained

> **Source:** [Our not-so-magic journey scaling low latency, multi-region services on AWS](https://www.atlassian.com/blog/atlassian-engineering/aws-scaling-multi-region-low-latency-service) · Atlassian · May 21, 2019; [Here’s how one of Atlassian’s critical services consistently gets above 99.9999% of availability](https://www.atlassian.com/blog/atlassian-engineering/six-nines-availability) · Atlassian · Aug 17, 2022
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** WebFetch/WebSearch were disabled, this note is based on locally saved full-text copies of both posts plus general engineering knowledge (explicitly labeled).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

### 📰 Post 1 (2019) — “Our not-so-magic journey scaling low latency, multi-region services on AWS”

📄 From the source: Atlassian went “all in” on AWS and needed to make many services **stateless**. That immediately creates a hard problem: something still has to “care about state,” especially mapping a customer (their internal term is **tenant**) to where that tenant’s data and serving infrastructure live.

📄 From the source: Jira Cloud had requirements that made the mapping tricky:

- Tenants were grouped into “smallish” groups called **shards** (to reduce blast radius, noisy neighbors, and enable scaling).
- Shards were **globally distributed**.
- Jira was (and remained) effectively **DB-per-tenant** (each tenant had a unique DB; multiple DBs could share one RDS instance). Changing this model during the AWS migration was not feasible.

📄 From the source: A single request like `foo.atlassian.net` needs “who is this tenant?” context in at least two places:

- The **network ingress** needs it to pick the right shard/region for low latency.
- Jira needs it to pick the right backing DB.

📄 From the source: Atlassian decided to centralize this mapping into a **Tenant Context Service (TCS)**, which stores tenant metadata and is called **multiple times per end-user request**. Example context includes routing information and product-specific secrets (like DB credentials), plus “other tenant metadata” like active products and license counts.

📄 From the source: That creates aggressive requirements:

- Extremely high QPS at **lowest possible latency**
- **Global distribution** (all Atlassian Cloud regions)
- **4–5 nines** availability
- Context data must never be **permanently corruptible**
- **Access control** (a caller should only see relevant fields, e.g., Jira should not see Confluence DB creds)
- Mostly **key-value lookups** (separated by tenant)

📄 From the source: The first design used **DynamoDB** and a **CQRS** pattern:

- A **Catalogue Service** owns “source of truth” writes and consistency.
- It publishes records to another service via **Kinesis** to transform the records into **denormalized** views per use case.
- The transformed records go into another Kinesis stream and are ingested by **logically independent TCS deployments** in multiple regions.
- Those TCS deployments write their read-optimized records into regional **DynamoDB tables**, which are served via a REST API.

📄 From the source: This architecture was attractive because:

- The Catalogue Service can be strongly consistent without hurting the read-optimized TCS.
- Catalogue Service has much easier uptime/latency requirements than TCS.
- “Multi-region” becomes “deploy TCS in many regions and read the same input stream.”
- Each use case can output isolated context data (data isolation + less bandwidth).
- Clients can fail over between regions.

📄 From the source: It worked well early, but as load grew they learned four “not magic” lessons:

1) **DynamoDB is not magic.** At a few thousand RPS per region, they saw:
   - occasional 1-second periods where an entire AZ got **5xx** from DynamoDB, then it would happen in another AZ minutes later
   - **slow** responses (10+ ms), breaking higher percentile latency goals  
   DynamoDB was still within its SLA; TCS needed to perform above that. They also lacked immediate visibility into whether the problem was DynamoDB vs DNS vs connection setup.

📄 From the source: They explored two fixes: optimize DynamoDB calls vs **avoid DynamoDB calls** on every request (cache). They avoided network-heavy distributed caches (DAX/Redis/Memcached) because TCS is read-performance obsessed and wanted **node-local caching** to avoid network calls “on as many requests as possible.” But they still needed an invalidation mechanism so “eventual” doesn’t become “very very long time.”

📄 From the source: They implemented node-local caches plus invalidations broadcast via **SNS**. Invalidation latency was longer than a distributed cache, but read performance massively improved and the change enabled them to migrate all customer load to the stateless platform.

2) **Load balancers are not magic.** They had a 5-minute outage in two US regions (all cloud products down in the US for that time). Their ELB metrics showed **zero requests** during the outage; AWS support revealed ELBs died due to **out-of-memory**. ELBs were within SLA; TCS needed more. ELB scale-up can take **1–7 minutes**. Their deployment process replaced the ELB during stack deploys, swapped DNS, and the new ELB wasn’t scaled → it died.  
📄 From the source: Fix: move to a single **ALB** (not cycled by their deploy process). Reliability improved, but p99 latency got worse (~7–10ms → ~20ms). A key difference: ELB used **least-connections** routing; ALB used **strict round-robin**.

3) **Caches are not magic.** They used **Guava Cache** and hit p99 issues due to cache behavior:
   - maintenance amortization (each request does some maintenance)
   - “go cold after TTL”
   - cache stampede (no concurrent miss throttling: 5 concurrent misses ⇒ 5 backend calls)

📄 From the source: They swapped Guava → **Caffeine** (Java 8-era cache). Caffeine added background refresh, a dedicated maintenance executor, and blocks concurrent stale requests. A drop-in replacement improved p99 drastically; then they leveraged additional features for further improvements.

4) **Clients are not magic.** Some internal teams complained TCS was slow/failing, but TCS p99 was <6ms. Client-perceived latency included network + JWT generation (~1–3ms). One client had much higher average due to bad call patterns: sequential region calls, contended Guava caches, exhausted HTTP connection pool.  
📄 From the source: Atlassian solved this “for everyone” by building a **client sidecar**: a separate container running next to the client service, exposing the same API as TCS over localhost, but handling caching and multi-region logic centrally.

📄 From the source: The sidecar goals:

- Long-lived caches (avoid the network)
- Parallel multi-region requests (send to multiple regions and short-circuit first response)
- Easy adoption (same API)

📄 From the source: They extended the invalidation system so sidecars also listen to invalidations. That let them safely set cache TTL “upwards of an hour” while keeping propagation in **low single-digit seconds**, better than “cache for 30 seconds unconditionally.”

📄 From the source: Their then-current state:

- Almost **100% reliability** since introducing the sidecar (remaining failures were things like client node disconnecting from DNS or node death)
- p99 latencies from the client perspective around **~0.7ms**
- More services onboarded each quarter without client load problems
- No source-of-truth corruption or cross-tenant data access

📄 From the source: They also built production chaos automation: turn off regions, add random latency, stop/delay ingestion—and could do it without noticeable client impact.

📄 From the source: Their final lessons: centralize tenant→location mapping, CQRS helps you optimize the right part, and AWS is a foundation not a solution; build robust clients (library/sidecar) to encode the “right” call patterns.

---

### 📰 Post 2 (2022) — “Here’s how … consistently gets above 99.9999% of availability”

📄 From the source: By 2022 the sidecar evolved into a high-performing, resilient **node-local cache**. The sidecars:

- Serve up to **32 billion requests/day**
- Run concurrently across up to **10,800 compute nodes**
- Achieve cache hit ratios generally exceeding **99.5%**

📄 From the source: The team now treats TCS + sidecar like “infrastructure that should never fail” (like DNS/network). They say they’re consistently above **six nines** of availability (>99.9999%).

📄 From the source: The post starts with a recap of the core architecture:

- TCS is a **CQRS** system providing a highly-available, read-optimized view of a tenant metadata **catalogue**.
- Every Atlassian Cloud request needs TCS lookups, often multiple.
- Changes in the catalogue are transformed and ingested into **DynamoDB**; data is served via a REST API.
- TCS uses **L1 in-memory caches** plus **invalidation broadcasting** to make caches long-lived with background refresh.
- Sidecars are “remote extensions” of the web server cache: similar long-lived in-memory caches, but co-located with clients.
- TCS deployments are independently replicated across multiple AWS regions.
- Sidecars talk to multiple parent TCSs, continuously evaluate parent health, and choose which parents to use for requests and invalidation subscriptions.

📄 From the source: With >99.5% cache hit ratios, a parent TCS outage is barely noticeable: only ~0.5% of requests have to go cross-region on cache miss. Sidecars detect faults and “route around them.”

📄 From the source: They’ve defended against regional DynamoDB outages, SNS/SQS slowdown incidents, entire AWS region failures, and operational mistakes, and they run chaos testing in production. But new failure modes emerge at scale, and they describe several improvements:

#### Complete region isolation

📄 From the source: The core idea is **isolation**: a failure of any single parent TCS, AWS service, or entire AWS region must not impact a sidecar’s ability to operate against another region. This must handle fail-fast and the harder case: **fail-slow**.

📄 From the source: On a cache miss, the sidecar sends **duplicate requests**: one to the chosen primary parent TCS and one to a random secondary. This helps:

- evaluate latency/failure profiles continuously and recompute the best primary
- handle failures without first detecting them (fallback already in flight)
- pre-warm other parents’ L1 caches so traffic shifts are smoother

📄 From the source: To isolate fail-slow, sidecars use asynchronous work queues: a cache miss submits tasks to independent queues/thread pools, isolated per parent TCS **down to separate HTTP connection pools**. First response wins.

📄 From the source: They defend the queues/pools with:

- **Load shedding**: drop work that’s no longer needed (another task already completed) or whose TTL expired.
- **Dynamic thread pool sizing**: secondaries tend to consume more resources (more in-flight requests). They cap total secondary thread count to equal the primary’s, intentionally increasing queueing and thus load shedding on secondaries (assuming primary is healthy).

📄 From the source: Server-side region isolation also matters for **invalidation broadcast**, because servers make cross-region publishes. A cross-region outage must not block other regions. They replicate invalidation processing into separate region-specific queues and processing threads. Each target region’s publication is isolated.

#### Scaling invalidation broadcast

📄 From the source: Invalidation messages trigger on DynamoDB record updates. Receivers refresh keys in background until an “expected version” condition is met.

📄 From the source: The initial design used **SNS fanout**:

- each service deployment gets a unique SNS topic
- each compute node gets a unique SQS queue subscribed to that topic
- sidecars register their SNS topics with at least two parent TCSs
- each TCS forwards invalidations to every registered SNS topic; SNS fans out to per-node queues; sidecars consume

📄 From the source: At scale, amplification is huge: one write ⇒ thousands of SQS messages; a thousand writes ⇒ millions. Writes can be bursty and there are multiple redundant TCSs, causing uneven burst loads and cost/throttling incidents (including incidents due to failure to clean up expired SQS queues and delivering redundant messages).

📄 From the source: They batched invalidations: accumulate for up to **1s**, merge, publish one combined event. Average additional delay ~**500ms**, but it stabilized burst traffic and they haven’t had substantial throttling incidents since.

📄 From the source: Costs still grew with the number of queues, so they started moving from SNS fanout to a bespoke fanout via **S3**, continuing to improve it.

#### Least outstanding requests (LOR) and traffic blackholes

📄 From the source: A least-outstanding-requests strategy can balance uneven load, but can create “traffic blackholes” if a node looks fast because it fails instantly (e.g., cannot do outbound traffic, local DNS resolver crashed, or a process accepts traffic but can’t do work). With LOR, one bad node can get nearly all traffic and take down a shard.

📄 From the source: They integrate the sidecar into local health checks: if the sidecar isn’t running, the node can’t serve traffic and should be replaced. They avoid external dependencies in health checks (too sensitive), but sidecars can detect comms loss and discard caches (no invalidations ⇒ cache can’t be trusted). To validate connectivity, they check for specific keys in the sidecar cache; if missing and not reloaded, the node is unhealthy. This helps replace bad nodes before blackholes have impact.

#### CacheKey broadcasting

📄 From the source: For very wide-scaling services (many nodes), per-node request rates are low and cache hit ratios suffer because consecutive requests for a tenant often land on different nodes. Instead of a distributed L2 cache (complex consistency), they made sidecars broadcast their cached **keyspace** within the same service group using the existing fanout mechanism. Recipients pre-load keys if they have memory headroom. This warms new nodes before they serve real traffic and improves hit ratio without sharing full cached content.

#### Encrypted content

📄 From the source: Some TCS content is encrypted (credentials). Atlassian uses **envelope encryption** backed by **AWS KMS** master keys, wraps AWS Encryption SDK via an internal library **Cryptor** (multi-region HA encryption/decryption). Cryptor caches data keys aggressively and proactively routes around KMS/region issues.

📄 From the source: The “basic” approach is: fetch encrypted content via sidecar, then app decrypts with Cryptor each time. But this increases client complexity and makes caching decrypted results hard (invalidations are internal to the sidecar). Encrypted payloads can also be larger, wasting cache memory.

📄 From the source: Their fix: bring Cryptor into the sidecar. Sidecar auto-decrypts at fetch time and caches decrypted data. Clients can provide pluggable `AutoDecryptor` classes that post-process content and perform decryptions under the client IAM role before cache insertion. `AutoDecryptors` can skip decrypting on refresh if the encrypted payload hash didn’t change. Net result: near-zero overhead for encrypted content.

#### gRPC

📄 From the source: Some services still saw occasional latency calling the sidecar REST API, often due to thread/connection constraints in their own apps. Jira Issue Service (JIS) measured stable P50 ~**1ms** but spiky P90. Rather than debug under load, they tried **gRPC** (async HTTP/2 + Protobuf), which improved P50/P90 dramatically. gRPC became the preferred host→sidecar client; they’d like to extend it sidecar→TCS WebServer as ALB support matures.

#### Anomaly detection (poisoned responses)

📄 From the source: In 2019 they had a partial outage where multiple TCS deployments went live with suddenly **empty DynamoDB tables** (caused by a PaaS data migration). TCS returned **404** for tenant resources; 404 is “valid” and got cached, poisoning sidecars. Products progressively went offline in some regions, especially for new nodes with cold caches. No source-of-truth data was lost (CQRS).

📄 From the source: They added server-side defenses:

- don’t allow the query system to start with empty tables unless explicitly expected
- monitor **200 vs 404 ratios** (normally stable); alert on deviation
- in canary deployments, include 200 vs 404 ratio anomalies as rollback criteria

📄 From the source: Sidecar-side defenses:

- regularly fetch “content check” keys that should always exist and should not exist; deviation ⇒ parent untrusted
- compare 200 vs 404 ratios across parents; if one deviates from consensus, it’s suspect (each sidecar must learn its own “normal” due to different access patterns)

📄 From the source: If a parent is deemed untrusted, the sidecar:

- stops using it as primary/secondary
- dumps local caches (could have been poisoned)

📄 From the source: But to regain trust, they still need to evaluate an untrusted parent without using it. They tried sending requests but ignoring untrusted responses unless all are untrusted.

📄 From the source: They discovered a subtle measurement bug: their weighted-moving-average (WMA) algorithms weren’t suited because they needed exact time-window comparisons. Fixing metric collection helped, but ratios were still off: secondaries tracked below primary due to **load shedding**. Primary often answered 200s fast enough that secondary requests were load-shed; 404s tended to be slower and less likely to be load-shed, skewing ratios. Fix: **simulate successful response codes** for load-shed requests (assume discarded request would match the successful one).

📄 From the source: Results (late July 2022, one week):

- Up to **32B** requests/day served by sidecars
- Peak request rate **586,308 RPS** (across all sidecars)
- Sidecars on up to **10,800** nodes concurrently
- Availability > **99.9999%**
- Highest throughput client median response time ~**11μs** at peak (sometimes hundreds of ns)
- Cache hit ratio generally > **99.5%**

📄 From the source: What’s next: replace invalidation broadcast via SNS/SQS fanout with **S3 polling**, extend to additional content types leading to “scaling, sharding, and more scaling.”

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Tenant | Atlassian’s internal term for a customer instance (e.g., `foo.atlassian.net`) whose requests need metadata lookups. |
| Tenant metadata | Key-value-ish data about a tenant needed to route and serve requests (shard location, DB credentials, products, etc.). |
| Shard (Atlassian) | A “smallish group of tenants” used to reduce blast radius/noisy neighbors and help scaling, distributed globally. |
| Stateless service | A service that does not keep tenant-specific state locally and must look it up (e.g., via TCS) per request. |
| Tenant Context Service (TCS) | Atlassian’s globally replicated read-optimized service for tenant→context mappings, called multiple times per request. |
| Blast radius | How much user impact a failure causes, shard grouping reduces the number of tenants affected by a single failure. |
| DB-per-tenant | Architecture where each tenant has a unique database, making tenant→DB mapping a required lookup. |
| CQRS | Pattern where writes go to a “command”/source-of-truth system and reads come from a separate, read-optimized “query” view. |
| Catalogue Service | The write-focused service that owns the source-of-truth tenant metadata and publishes changes downstream. |
| Denormalized view | A transformed record tailored to a specific read use case, often duplicating fields for fast reads. |
| Ingestion worker | Component that reads change streams, transforms records, and writes them to the read store (DynamoDB here). |
| AWS Kinesis | Streaming service used here to carry change records through a transformation pipeline. |
| AWS DynamoDB | Managed NoSQL key-value/document store used as TCS’s regional read store. |
| L1 cache | The closest cache layer to the consumer, here an in-memory cache inside TCS servers and sidecars. |
| Node-local cache | In-memory cache that lives on the same compute node/process as the consumer, avoiding network calls. |
| Cache invalidation | Mechanism to tell caches that a key changed so they can refresh before TTL expiry. |
| AWS SNS | Pub/sub messaging service used here to broadcast invalidation events (and later cache-key broadcasts). |
| AWS SQS | Queue service used here as per-node delivery queues in an SNS fanout pattern. |
| Fanout | One event is replicated to many recipients (e.g., per-node queues). |
| Amplification factor | How a small number of writes becomes a huge number of downstream messages due to fanout. |
| Sidecar | A co-process/container running alongside a service, providing shared functionality via localhost calls. |
| Parallel multi-region requests | Sending the same request to multiple regions at once and using whichever returns first. |
| Fail-fast | A failure mode where requests error quickly (timeouts not consumed). |
| Fail-slow | A failure mode where requests hang/slow down and consume threads/queues, often more dangerous. |
| Load shedding | Dropping queued work that is no longer useful or too old, to protect resources under overload. |
| Thread pool isolation | Separating work by parent TCS so one slow region can’t starve others, even down to HTTP pools. |
| Region isolation | Design property where failures/slowdowns in one region don’t impact operation against other regions. |
| Primary / secondary parent TCS | The “best” parent chosen by a sidecar and a backup parent queried in parallel for misses. |
| Least outstanding requests (LOR) | Load balancing strategy that routes to the backend with the fewest in-flight requests. |
| Traffic blackhole | A node that attracts traffic (appears “fast”) but cannot do useful work, swallowing requests. |
| CacheKey broadcast | Sidecars broadcasting cached key *names* within a service group to pre-warm peer sidecars. |
| Envelope encryption | Encrypt data with a data key, and encrypt that data key with a KMS master key. |
| AWS KMS | Key Management Service, used for master keys; here Cryptor routes around region issues. |
| AWS Encryption SDK | SDK used to implement envelope encryption and decryption flows. |
| Cryptor | Atlassian internal library wrapping the Encryption SDK for multi-region HA + aggressive key caching. |
| Data key caching | Keeping decrypted data keys/materials in memory to avoid repeated KMS calls. |
| `AutoDecryptor` | Pluggable class in the sidecar to decrypt and post-process content before caching. |
| Hash-based refresh skipping | Optimization: don’t re-decrypt on refresh if encrypted payload hash is unchanged. |
| gRPC | High-performance RPC over HTTP/2 with Protobuf; used to reduce tail latency for sidecar access. |
| Protobuf | Binary serialization format used by gRPC, typically faster and smaller than JSON. |
| Canary deployment | Gradual rollout with automated anomaly checks that can abort/rollback the deployment. |
| Poisoned cache | When cached “valid” responses (like 404s) are wrong due to underlying data corruption/emptiness. |
| 200 vs 404 ratio | Signal: stable in normal operation, deviations can indicate empty tables or poisoned behavior. |
| Weighted moving average (WMA) | Smoothing approach used for time series, but can be wrong when comparing exact windows. |
| “Consensus” across parents | Comparing metrics across multiple parent TCSs so a deviating one is marked suspect. |
| Six nines | Availability of 99.9999% (≤ ~31.5 seconds downtime per year, assuming simple definition). |

## TL;DR (5 bullets max)

- **TCS centralizes tenant→location/metadata** so stateless services can route and locate per-tenant resources fast and safely.
- **CQRS + DynamoDB** made reads fast and globally deployable, but real-world tail latency + partial outages forced heavy caching and client-side resiliency.
- **Node-local caches + invalidation broadcasts** removed most DynamoDB calls, enabling sub-millisecond p99s and making cross-region misses rare.
- **Sidecars turned reliability inside out**: instead of “TCS must never fail,” clients route around failures with parallel multi-region calls and isolation.
- **At scale, fanout and poison are the hard problems**: SNS/SQS amplification drove batching and a move toward S3 fanout, while anomaly detection focused on 200/404 ratios and “content check” keys.

## 1. Prerequisites — concepts you need first

### CQRS and materialized (read) views

**What it is:** CQRS splits writes (“commands”) from reads (“queries”). Writes go to a source-of-truth system; reads come from a separate **materialized view** optimized for queries.  
**Why it matters here:** TCS wants very fast reads and global replication, without making every writer pay the same latency/availability bar.  
**How it works (tiny example):**  
💭 Assumption / hypothetical: Suppose tenant `foo` changes its shard from `us-east-1` to `eu-west-2`. Catalogue Service writes the truth (`foo.shard = eu-west-2`) and emits an event `TenantUpdated(foo, v=17)`. A transformer produces the TCS read record `{key:"foo", shard:"eu-west-2", version:17}` and ingestion writes it to DynamoDB. Reads never talk to the write DB, they read the materialized record.

### Cache hit ratio and why it changes the system’s “physics”

**What it is:** Cache hit ratio is the fraction of requests served from fast memory without going to a slower backend.  
**Why it matters here:** With >99.5% hit ratio, only 0.5% of requests pay cross-region/network costs, so region failover becomes cheap.  
**How it works (tiny math):**  
📄 From the source: Peak is 586,308 RPS across sidecars. If hit ratio is 99.5%, miss ratio is 0.5%, so misses are \(586{,}308 \times 0.005 \approx 2{,}932\) RPS—small enough that cross-region misses and duplicate requests are manageable.

**Worked example: why 99.5% hits is a cliff, not a slope**

📄 From the source: TCS lookups happen multiple times per end-user request.  
💭 Assumption / hypothetical: Say a typical end-user request causes 4 sidecar lookups (across components). Let miss ratio be 0.5%.

- Expected “remote parent TCS fetches” per end-user request is \(4 \times 0.005 = 0.02\).  
  That means **only ~1 out of 50** end-user requests triggers *any* parent fetch at all.
- If a parent fetch is cross-region and costs, say, 20ms at p99 (💭), then only ~2% of end-user requests even have a chance to pay that. The rest stay in the microsecond-ish local regime.

Now compare if hit ratio drops to 95% (miss 5%):

- Expected remote fetches per end-user request becomes \(4 \times 0.05 = 0.2\) ⇒ **~1 out of 5** requests hits the network.

This is why the sidecar’s job is not “make it a bit faster,” it’s “make remote calls rare enough that the whole system behaves differently.”

### Cache invalidation vs TTL (and why “eventual” can be too slow)

**What it is:** TTL expires cached entries after time; invalidation proactively tells caches “this key changed.”  
**Why it matters here:** Atlassian wanted hour-long TTLs (to avoid network calls) but still low-second propagation of updates; that requires invalidation.  
**How it works (tiny example):**  
Tenant `foo` rotates DB password. Without invalidation, a 1-hour TTL means up to 1 hour of stale creds. With invalidation, TCS broadcasts `Invalidate(foo, expectedVersion=18)` and caches refresh in background until they see version 18.

### Sidecars as “remote L1 cache”

**What it is:** A sidecar is a co-process/container providing shared capability to the host over localhost.  
**Why it matters here:** It makes robust multi-region calling + caching consistent across many services and tech stacks, without each team re-implementing it.  
**How it works (tiny example):**  
Instead of app → (network) → TCS, you do app → `localhost:port` sidecar. Sidecar answers from memory, and only on miss calls parent TCS(s).

### Fail-slow, queueing, and load shedding

**What it is:** Fail-slow means dependencies respond slowly, consuming threads/queues. Load shedding drops stale/unneeded queued work to protect the system.  
**Why it matters here:** Sidecars issue duplicate requests; without shedding, slow regions would accumulate work and starve healthy ones.  
**How it works (tiny example):**  
Two fetch tasks are enqueued (primary+secondary). If primary returns fast, the secondary task is now useless. If it hasn’t started, drop it (shed) instead of wasting CPU and sockets.

### Region isolation (what it really means in code)

**What it is:** Not “we have multiple regions,” but “a broken region can’t cause global slowdown.”  
**Why it matters here:** Cross-region calls exist for misses and invalidation broadcast; one bad target must not block other targets.  
**How it works (tiny example):**  
If publishing invalidations to `ap-southeast-1` is slow, it must not delay publishing to `us-east-1`. The server uses separate queues/workers per target region so backpressure is per-target.

## 2. The problem

📄 From the source: Atlassian needed a global mapping from **tenant → where/how to serve that tenant** so services could be stateless and still route requests and find the right data.

- **Functional requirements (from the posts)**:
  - Provide tenant metadata for routing and backing resources
  - Support key-value lookup access patterns
  - Enforce product-specific access control to metadata fields

- **Non-functional requirements (from the posts)**:
  - Extremely low latency (called multiple times per end-user request)
  - High QPS (tens of thousands RPS regionally in 2019, then hundreds of thousands RPS fleetwide by 2022)
  - Multi-region deployment, with region failover and isolation
  - Availability target evolving from 4–5 nines to >99.9999%
  - Data correctness: no permanent corruption, no cross-tenant leakage

📄 From the source: “Naively,” DynamoDB + global deployment looks like it should solve this, but the reality was:

- Tail latency from a managed dependency still exists (10+ ms sometimes) and can break p99 objectives.
- “Within SLA” outages (1-second 5xx bursts, ELB scale delays) still hurt you when you sit in the critical path.
- Caches and load balancers have nuanced behaviors that show up at scale (cache stampedes, routing algorithm differences).
- Client implementations vary widely; a central service can look great while clients behave poorly.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph W["Write path (source of truth)"]
    CAT["Catalogue Service\n(source of truth, writes)"]
    K1["Kinesis stream\n(raw updates)"]
    XFORM["Transformer(s)\n(denormalize per use case)"]
    K2["Kinesis stream\n(per-use-case views)"]
    CAT -->|"publish updates"| K1 --> XFORM --> K2
  end

  subgraph R1["Region: us-east-1 (one of many)"]
    ING["Ingestion worker"]
    DDB["DynamoDB table\n(read store)"]
    WEB["TCS WebServer\nREST API + L1 cache"]
    INV["Invalidation broadcaster\n(SNS/SQS or S3 fanout)"]
    K2 --> ING --> DDB
    DDB -->|"read"| WEB
    DDB -->|"update triggers"| INV
  end

  subgraph CL["Client node (many nodes)"]
    APP["Product service\n(Jira, gateway, ...)"]
    SC["TCS sidecar\n(node-local cache)"]
    APP -->|"localhost call"| SC
  end

  SC -->|"miss: parallel fetch"| WEB
  INV -->|"invalidation events"| SC
```

📄 From the source: In short, Atlassian separated **writes** (Catalogue Service) from **reads** (DynamoDB-backed, cache-heavy TCS), then pushed correctness and resiliency further outward into **sidecars** that cache locally and route around regional failures with parallel requests and isolation.

## 4. How it works — step by step

We’ll use one running example throughout: serving a Jira request for tenant `foo.atlassian.net`.

💭 Assumption / hypothetical: `foo` has a TCS record versioned by an integer `v`.

### Running example: what a TCS record “means”

📄 From the source: TCS stores tenant context including routing and resource locations/credentials.

💭 Assumption / hypothetical:

```json
{
  "tenant": "foo.atlassian.net",
  "version": 18,
  "network-ingress": {
    "/": "https://jira-us-east-1.aws.stack",
    "/wiki": "https://confluence-eu-west-2.aws.stack"
  },
  "jira": {
    "db-host": "rds-123.us-east-1.rds.amazonaws.com",
    "db-user": "kurashiki",
    "db-password": "ENCRYPTED_BLOB(...)"
  }
}
```

### Request flow (hit vs miss)

1. **App receives request** for `foo.atlassian.net/...`.
2. **App queries sidecar** over localhost (REST or gRPC) for key `foo`.
3. **Sidecar cache hit (common)**:
   - Sidecar returns cached context in microseconds.
4. **Sidecar cache miss (rare, ~0.5%)**:
   - Sidecar submits two fetch tasks (primary and random secondary parent TCS) into **separate queues/thread pools per parent**.
   - First response wins; sidecar cancels/drops the other if it hasn’t started (load shedding).
   - Sidecar caches the result and returns it to the app.
5. **When tenant metadata changes** (e.g., shard moves or secret rotates):
   - Catalogue Service writes the change, transformation happens, and ingestion updates DynamoDB.
   - DynamoDB update triggers an invalidation broadcast; sidecars receive invalidation and refresh key `foo` in the background until the “expected version” is met.

### Sequence diagram (miss + invalidation)

```mermaid
sequenceDiagram
  participant A as App
  participant S as Sidecar
  participant P as ParentTCS_Primary
  participant Q as ParentTCS_Secondary
  participant I as InvalidationStream

  A->>S: Lookup tenant foo
  alt Cache hit
    S-->>A: Context(foo, v=18)
  else Cache miss
    S->>P: Fetch foo (task in pool P)
    S->>Q: Fetch foo (task in pool Q)
    P-->>S: 200 Context(foo, v=18)
    S-->>A: Context(foo, v=18)
    note over S,Q: Load-shed secondary task if still queued
  end

  I-->>S: Invalidate foo (expected v=19)
  S->>P: Refresh foo until v=19
  P-->>S: 200 Context(foo, v=19)
```

## 5. Deep dive — internals

### Catalogue Service and the “write is harder than read” split (CQRS)

In simple terms: TCS is fast because it is **not** the primary writer. A different service owns correctness and writes; TCS focuses on serving reads quickly from precomputed views.  

📄 From the source: Catalogue Service is the write path; it can enforce strong consistency while TCS remains read-optimized.

**What runs where / stores what:**

- **Catalogue Service**: owns source of truth tenant metadata (write semantics, validation, access rules).
- **Streams + transformers**: carry and reshape changes.
- **Per-region TCS**: ingests transformed views and serves reads.

**Worked example: producing a denormalized view**

💭 Assumption / hypothetical: The source-of-truth record is rich (many fields), but the API gateway only needs `{tenant -> shard endpoint}`. Transformer outputs a smaller view keyed by tenant and tagged as `use_case=gateway_routing`, which becomes its own DynamoDB item/table.

### “Multi-region” by replication, not shared state

In simple terms: each region has its own TCS deployment and read store, so regions can fail independently without taking down the whole system.  

📄 From the source: TCS deployments are “logically independent” across multiple regions and clients can fail over between regions.

```mermaid
flowchart TD
  K["Shared change stream\n(Kinesis)"] --> RUSE["TCS us-east-1\n(DDB + Web)"]
  K --> REU["TCS eu-west-2\n(DDB + Web)"]
  K --> RAP["TCS ap-southeast-2\n(DDB + Web)"]
  note["Each region ingests the same\nlogical updates into its own\nregional DynamoDB table(s)."]
```

🧠 Engineering knowledge: This “replicate derived state” approach avoids cross-region consensus on the read path. The tradeoff is that you must reason carefully about propagation delay, versioning, and anomaly detection.

### DynamoDB “within SLA” is still not good enough for your p99

In simple terms: even if a managed service meets its SLA, your product may still fail because your service sits on the critical path and is called multiple times per request.  

📄 From the source: They saw 1-second 5xx bursts per AZ and 10+ ms responses at a few thousand RPS per region, breaking higher percentile objectives.

**Worked example: tail latency compounds across multiple lookups**

💭 Assumption / hypothetical: Suppose:

- An end-user request triggers 4 TCS lookups.
- Each lookup has a 0.5% chance of being “slow” (>10ms) due to a downstream hiccup (DynamoDB, DNS, connection establishment, etc).

Then the probability the *end-user request* experiences at least one slow lookup is:

\[
1 - (1 - 0.005)^4 \approx 1 - 0.9801 \approx 1.99\%
\]

So a “0.5% slow tail” at the dependency level can show up as **~2% tail** at the request level once you chain multiple calls. This is why Atlassian’s solution is fundamentally “don’t do the remote lookup most of the time.”

**Why caching is the decisive move here**

📄 From the source: They wanted to avoid network calls “on as many requests as possible,” so they preferred node-local caching over a distributed cache (DAX/Redis/Memcached).

🧠 Engineering knowledge: You can think of this as turning a remote dependency into a *control-plane* (updates/invalidation) rather than a *data-plane* (every request). The data-plane becomes memory-local.

### Node-local caching + invalidation broadcasting

In simple terms: instead of “read DynamoDB for every lookup,” TCS and sidecars keep long-lived in-memory entries and refresh them only when told they changed.  

📄 From the source: They used SNS-based invalidations, long-lived caches, and background refresh until an expected version is met.

```mermaid
flowchart LR
  UPD["DynamoDB update\n(key=foo, v=19)"] --> INV["Invalidation event\n(foo, expected v=19)"]
  INV --> C1["Cache node A\nrefresh foo"]
  INV --> C2["Cache node B\nrefresh foo"]
  C1 -->|"background"| DDB["DynamoDB get foo"]
  C2 -->|"background"| DDB
```

**Worked example: why “expected version” matters**

💭 Assumption / hypothetical: A cache receives invalidations out of order: `expected v=19` then `expected v=18`. If it refreshes to v=19 and later sees v=18, it should ignore v=18. Using “refresh until expected version” makes it robust to reordering.

### Load balancers: deployment semantics can be the real failure mode

In simple terms: the load balancer wasn’t “broken,” but the deployment process replaced it, and scale-up time created a window where it couldn’t handle traffic.  

📄 From the source: ELBs died due to OOM after a deploy swapped DNS to an unscaled ELB; ELB scaling can take 1–7 minutes.

```mermaid
sequenceDiagram
  participant D as Deploy system
  participant O as Old ELB (scaled)
  participant N as New ELB (cold)
  participant DNS as DNS
  participant C as Clients

  D->>N: Create new stack, new ELB
  D->>DNS: Swap DNS to New ELB
  C->>N: Traffic arrives at full rate
  note over N: Not scaled yet, OOM
  N-->>C: Drops traffic
  note over N: Scale-up takes 1 to 7 minutes
  N->>C: Recovers after scaling
```

**Why ALB fixed reliability but changed tail latency**

📄 From the source: ELB used least-connections, ALB strict round-robin; their p99 got worse (~7–10ms → ~20ms).

🧠 Engineering knowledge: Least-connections can implicitly steer away from temporarily slow nodes, which can improve tail latency. Round-robin can expose you more directly to slow nodes unless you add other mechanisms (outlier detection, circuit breaking, queue/latency-based load shedding).

### Caffeine vs Guava: tail latency is often cache mechanics

In simple terms: a cache is not just “a map.” Its maintenance policy, refresh behavior, and stampede protection affect p99.  

📄 From the source: Guava had maintenance amortization, TTL coldness, and no concurrent miss throttling. Caffeine added background refresh, a maintenance executor, and blocks concurrent stale requests.

**Worked example: stampede**

💭 Assumption / hypothetical: Key `foo` expires. 100 threads request `foo` in the same millisecond.

- With no stampede protection: 100 backend calls happen.
- With “block on concurrent stale requests”: 1 backend call happens, 99 wait for it.

### Sidecar: turning “client correctness” into shared infrastructure

In simple terms: the sidecar takes the hardest client behaviors (multi-region fallback, caching, connection pooling) and standardizes them across teams.  

📄 From the source: Sidecars run next to clients, expose the same API, use long-lived caches, and issue parallel multi-region requests for misses.

```mermaid
flowchart LR
  APP["Host service"] -->|"localhost"| SC["TCS sidecar\n(cache + routing)"]
  SC -->|"hit"| SC
  SC -->|"miss: parallel"| T1["TCS us-east-1"]
  SC -->|"miss: parallel"| T2["TCS eu-west-2"]
  SC -->|"miss: parallel"| T3["TCS ap-southeast-2"]
```

📄 From the source: Sidecars “constantly re-evaluate” parent health and choose best parent(s) for request traffic and invalidation subscriptions.

### Region isolation in the sidecar (fail-slow is the enemy)

In simple terms: the sidecar treats each parent region as a separately budgeted dependency, with separate queues, pools, and connection pools, so one region going slow can’t starve another.  

📄 From the source: Cache misses submit tasks into independent task queues/thread pools per parent, and the first task to return wins.

**A concrete structure (pseudocode)**

💭 Assumption / hypothetical:

```text
parents = [us-east-1, eu-west-2, ap-southeast-2]
primary = choosePrimary(parents)
secondary = chooseRandom(parents - primary)

enqueue(pool[primary], taskFetch(primary, key))
enqueue(pool[secondary], taskFetch(secondary, key))

winner = waitFirstCompleted([primaryTask, secondaryTask], ttl)
loadShedOtherIfQueued()
return winner
```

📄 From the source: Two key defenses:

- **Load shedding**: drop tasks that are no longer needed or expired.
- **Dynamic sizing**: cap total secondary pools to match primary pool size, forcing queueing and load shedding on secondaries.

🧠 Engineering knowledge: This is similar in spirit to bulkheads in resilience engineering—resource isolation to prevent correlated failure.

### Region isolation in invalidation broadcast (server side)

In simple terms: publishing invalidations to multiple regions is fanout, so one slow target must not block others.  

📄 From the source: The server replicates invalidation data/threads into separate region-specific queues and workers.

```mermaid
flowchart TD
  GEN["Invalidate(foo, v=19)"] --> Q1["Queue: to us-east-1"]
  GEN --> Q2["Queue: to eu-west-2"]
  GEN --> Q3["Queue: to ap-southeast-2"]
  Q1 --> W1["Worker us-east-1\npublish"]
  Q2 --> W2["Worker eu-west-2\npublish"]
  Q3 --> W3["Worker ap-southeast-2\npublish"]
```

### Scaling invalidation broadcast: SNS/SQS fanout, batching, and moving to S3

In simple terms: when you deliver invalidations to “every node,” costs and throttling are driven by message amplification, not by compute.  

📄 From the source: SNS fanout used per-service SNS topics + per-node SQS queues. One write could become thousands of messages; bursts caused cost and throttling incidents.

**Worked example: amplification math**

📄 From the source: “A thousand writes … amplifies into millions of unique SQS messages.”  
💭 Assumption / hypothetical: If a service has 5,000 nodes, one invalidation write becomes ~5,000 SQS messages. If 1,000 writes happen in a burst, that’s ~5 million messages for that one service deployment, times redundant TCS parents.

📄 From the source: Their mitigation: accumulate invalidations in memory for up to **1s**, merge, publish one combined event (average extra delay ~**500ms**), which stabilized burst traffic.

📄 From the source: They’re moving to bespoke fanout via **S3** to reduce SNS/SQS queue lifecycle complexity and cost.

### LOR and traffic blackholes: using sidecars to improve health checks

In simple terms: LOR can accidentally route most traffic to the *worst* node if that node fails instantly and therefore looks “least outstanding.” Sidecars can detect “this node can’t really do work” without making health checks overly sensitive to transient downstream issues.  

📄 From the source: Sidecars discard caches after comms loss (no invalidations ⇒ untrustworthy cache). They verify connectivity by checking specific keys exist and are reloadable.

```mermaid
flowchart LR
  LB["Load balancer\n(LOR)"] --> N1["Node A\nhealthy"]
  LB --> N2["Node B\nblackhole\nfast error pages"]
  N2 -->|"appears least loaded"| LB
  subgraph Fix["Sidecar-based health signal"]
    SC1["Sidecar cache\nmust contain key K"] --> HC["Node health check"]
  end
```

### CacheKey broadcasting: warming peers without full L2 cache complexity

In simple terms: instead of sharing cached *values* (hard consistency), sidecars share cached *keys* (lighter), letting peers pre-load likely-needed entries.  

📄 From the source: Sidecars periodically announce their cache keyspace; recipients may pre-load keys if they have headroom, improving hit rates for wide-scaling services and cold start.

**Worked example: why this helps cold start**

💭 Assumption / hypothetical: A new API gateway node comes up with empty cache. Before it serves traffic, it receives a keyspace broadcast containing the top 5,000 active tenant keys for that deployment and pre-loads them asynchronously. Its first user requests are hits instead of misses.

### Encrypted content: bringing decryption into the cache boundary

In simple terms: decrypting outside the sidecar forces extra client complexity and breaks caching of decrypted results. Decrypting inside the sidecar lets you cache what apps actually need.  

📄 From the source: They use envelope encryption, KMS, and an internal Cryptor library with datakey caching and multi-region resilience.

```mermaid
flowchart LR
  APP["App"] -->|"localhost"| SC["Sidecar"]
  SC -->|"miss"| TCS["Parent TCS"]
  TCS -->|"encrypted payload"| SC
  SC -->|"AutoDecryptor\n(Cryptor + IAM role)"| SC
  SC -->|"cache decrypted"| SC
  SC -->|"return decrypted"| APP
```

📄 From the source: `AutoDecryptor` can skip re-decrypting on refresh if encrypted payload hash is unchanged.

### gRPC: shaving tail latency by changing the client/server transport

In simple terms: switching from REST-over-HTTP/1.1 to gRPC-over-HTTP/2 can reduce latency variance under high concurrency by using long-lived multiplexed connections and efficient serialization.  

📄 From the source: Jira Issue Service saw stable P50 ~1ms but spiky P90 via REST; gRPC improved P50/P90 dramatically and became preferred for host→sidecar calls.

🧠 Engineering knowledge: HTTP/2 multiplexing reduces “connection pool” style bottlenecks and head-of-line blocking at the connection level, and Protobuf reduces per-request serialization overhead.

```mermaid
flowchart LR
  subgraph H1["REST over HTTP/1.1 (common failure mode)"]
    A1["Host app\nmany threads"] --> CP1["Connection pool\n(limit N)"]
    CP1 --> SC1["Sidecar\nREST endpoint"]
    note1["If the pool is exhausted\nthreads queue, P90 spikes."]
  end

  subgraph H2["gRPC over HTTP/2 (typical improvement)"]
    A2["Host app\nmany threads"] --> CH2["One or few long-lived\nHTTP/2 channels"]
    CH2 --> SC2["Sidecar\ngRPC server"]
    note2["Many concurrent RPCs\nmultiplexed on one channel."]
  end
```

### Poisoned responses and anomaly detection: trusting “valid” 404s is dangerous

In simple terms: if 404 is treated as valid and cached, then a broken data store that returns 404 for everything can slowly poison your system, especially with long-lived caches.  

📄 From the source: TCS deployments started with empty DynamoDB tables; 404 responses were cached, causing progressive outages, worst for new nodes.

**Worked example: how the poison spreads even when the system looks “up”**

💭 Assumption / hypothetical:

| Time | What happens | Why it’s bad with long-lived caches |
|---|---|---|
| T0 | A regional TCS starts with an empty table | The service is “healthy” (it answers), but content is wrong |
| T1 | Requests for real tenants return 404 | 404 is a valid code, so alarms may not fire |
| T2 | Sidecars cache the 404s | Now the wrong answer becomes fast and persistent |
| T3 | New nodes come up with cold caches | They fetch from the poisoned region first and fill caches with wrong 404s |
| T4 | Products degrade progressively | Failures spread as caches refresh and as traffic patterns shift |

**Server-side defenses (what to check in canaries)**

📄 From the source: They now prevent starting with empty tables unless explicitly expected, and add 200/404 ratio checks to alerting and canary anomaly detection.

**Sidecar-side defenses: “trust” is computed, not assumed**

📄 From the source: Sidecars fetch content-check keys, compare 200/404 ratios to consensus, and mark parents untrusted; untrusted ⇒ stop using + dump caches.

**Subtle measurement pitfall: load shedding skews ratios**

📄 From the source: Secondaries saw fewer 200s because successful 200 requests were load-shed before completing; 404s were slower and less likely to be shed. Fix: simulate success for load-shed requests to stabilize ratio calculations.

## 6. Scaling & performance math

### How big is “32 billion requests/day”?

📄 From the source: Sidecars served up to 32B requests/day.

\[
32 \times 10^9 \text{ requests/day} \div 86{,}400 \text{ s/day} \approx 370{,}370 \text{ RPS average}
\]

📄 From the source: Peak was 586,308 RPS across all sidecars, so the workload is bursty.

### What does that mean per node?

📄 From the source: Up to 10,800 compute nodes concurrently.

💭 Assumption / hypothetical: If load were evenly spread at peak (it won’t be), per-node would be:

\[
586{,}308 \div 10{,}800 \approx 54.3 \text{ RPS per node}
\]

🧠 Engineering knowledge: The unevenness matters. “Wide scaling” services can have far lower per-node tenant locality, which is exactly why they built CacheKey broadcasting.

### Why duplicate cross-region requests don’t explode traffic

📄 From the source: Hit ratio generally >99.5%. That implies miss ratio <0.5%.

At peak 586k RPS, misses are ~2.9k RPS. If each miss issues two parent requests (primary+secondary), parent traffic from misses is ~5.8k RPS, which is still tiny compared to serving 586k RPS locally.

### The real bottleneck shifts: from DynamoDB latency to broadcast amplification

📄 From the source: The invalidation broadcast system amplifies writes into huge SQS message volumes, and burstiness caused throttling and cost incidents.

💭 Assumption / hypothetical: If your invalidation fanout to a service is 10k nodes, then one write is 10k messages. Your bottleneck becomes:

- per-account/per-API throttles (publish, send message)
- queue/topic lifecycle management overhead
- cost and uneven burst load behavior

📄 From the source: Batching for up to 1s traded ~500ms extra average invalidation delay for massive burst stabilization.

## 7. Design decisions & alternatives

| Problem | Atlassian choice (from posts) | Alternatives | Tradeoffs |
|---|---|---|---|
| Global tenant metadata reads | DynamoDB-backed read store + heavy caching | Build custom KV store, use another managed store, or global SQL | DynamoDB gives high availability and low latency, but “within SLA” still leaves tail risk; caching is required for p99. |
| Read/write separation | CQRS with Catalogue Service | Single service that handles reads+writes | CQRS lets reads be ultra-optimized and globally replicated, but complicates pipelines, versioning, and anomaly detection. |
| Avoiding network on reads | Node-local caches | Distributed caches (Redis/Memcached), DAX | Node-local is fastest and avoids extra network hops, but needs invalidation, refresh logic, and poison defenses. |
| Client resilience | Sidecar co-process | Per-language libraries, direct calls with client code | Sidecar is tech-agnostic and standardizes behavior, but adds an extra local hop and operational component per node. |
| Multi-region failover | Parallel primary+secondary requests | Sequential retry/failover | Parallel is faster and handles fail-fast without detection, but needs resource isolation and load shedding to handle fail-slow. |
| Invalidation delivery | SNS/SQS fanout, then batching, moving toward S3 fanout/polling | Direct polling, Kafka-like logs, per-region caches only | Fanout gives timely invalidation but amplifies writes; batching/polling reduce burst but add delay and complexity. |
| Load balancing | Switch ELB→ALB to avoid deploy cycling | Keep ELB but change deployment, add pre-warming | ALB improved reliability in their deploy setup, but routing differences impacted p99; choice depends on tooling constraints. |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| DynamoDB 5xx bursts in one AZ (~1s) | Increased DynamoDB errors, cache miss failures | Tail latency spikes, errors on misses | Fail over to other region on miss; rely on cache hits | Maximize hit ratio, timeouts, multi-region parents |
| DynamoDB slow responses (10+ ms) | p99 latency metrics | p99 SLO breach | Caching reduces reliance | Node-local caching + invalidations |
| ELB OOM / under-scaled after deploy | “Zero requests to ELB” metric, AWS support data | Full regional outage | Switch to ALB | Don’t replace LB on deploy, pre-scale, canary, safer DNS cutover |
| Cache stampede on expiry | Backend QPS spike, thread saturation | Tail latency and backend overload | Stampede protection (Caffeine) | Background refresh + block concurrent stale requests |
| Fail-slow parent region | Growing queue length, rising response times in that pool | Resource starvation, global latency | Bulkheads: isolated pools; load shedding | Per-parent pools + TTL + dynamic sizing |
| SNS/SQS throttling from bursts | Throttling metrics, delayed invalidations | Stale caches, higher miss rates | Batch invalidations, reduce fanout | 1s accumulation + merge; move to S3 fanout |
| Orphaned SQS queues / redundant delivery | Cost spikes, unexpected traffic | Cost incidents, possible throttling | Cleanup automation | Simplify lifecycle, fewer queues (S3 fanout) |
| Traffic blackhole with LOR | Node returns errors fast, consumes traffic | Shard outage from one node | Remove/replace node | Sidecar-based health signal using cache keys |
| Parent TCS poisoned (empty tables) | 200/404 ratio deviation, content-check keys | Progressive regional outages via cached 404s | Bulk re-ingestion (from source) | Prevent empty-table start; canary checks; sidecar trust+cache dump |
| KMS/region issues for decryption | Cryptor latency/failure observation | Encrypted fields unavailable or slow | Cryptor routes around regions | Multi-region HA decryption, datakey caching |

## 9. Critical evaluation

- **Strength:** The design turns an impossible requirement (“TCS must never fail”) into a practical one (“sidecars must survive regional failure”), by making the hot path memory-local.
- **Strength:** CQRS keeps correctness concentrated (Catalogue Service) while letting reads be aggressively optimized.
- **Risk:** Invalidations become a global control-plane at massive fanout scale; operational complexity and cost can dominate.
- **Risk:** Long-lived caches increase the blast radius of “valid but wrong” responses (poison), requiring sophisticated anomaly detection and trust logic.
- **Hidden assumption:** Sidecar hit ratio stays extremely high. If hit ratio drops, cross-region misses, duplicate requests, and parent load all increase nonlinearly.
- **Improvement idea (🧠 Engineering knowledge):** Consider layered invalidation strategies (per-tenant version vectors, regional logs, or per-deployment aggregation) to reduce per-node messaging, at the cost of more local polling/CPU.

## 10. Interview angle (Staff / Principal)

### How to present this design

Explain it as a journey of moving work off the critical path:

- Start with a global metadata lookup problem created by statelessness and DB-per-tenant.
- Show the CQRS split and why DynamoDB was chosen for reads.
- Show why “managed service SLA” isn’t enough when you are called multiple times per request.
- Explain the decisive shift: node-local caching + invalidation.
- Then explain the real unlock: sidecars + multi-region parallelism + isolation, which enables six nines.

### Follow-up questions (with model answers)

**Q1: Why CQRS instead of a single strongly consistent global store?**  
<details><summary>Answer</summary>
📄 From the source: CQRS let Catalogue Service enforce strong consistency without affecting TCS read performance.  
🧠 Engineering knowledge: A single store that is globally consistent usually makes reads slower (cross-region coordination) or makes availability worse under partitions. CQRS allows asynchronous propagation and aggressive caching, but you must handle staleness and anomalies.
</details>

**Q2: Why not just add Redis/Memcached/DAX in front of DynamoDB?**  
<details><summary>Answer</summary>
📄 From the source: They wanted to avoid network calls “on as many requests as possible,” which pushes you toward node-local caching.  
🧠 Engineering knowledge: A distributed cache adds network hops and becomes another dependency with its own tail latency. Node-local caches can be microsecond-fast, but require invalidation and refresh logic.
</details>

**Q3: What makes fail-slow harder than fail-fast in the sidecar?**  
<details><summary>Answer</summary>
📄 From the source: Slow parents cause task queues and thread pools to fill up, starving other work and consuming CPU.  
🧠 Engineering knowledge: Retries and parallelism amplify fail-slow. You need bulkheads (isolated pools) and load shedding (drop stale work) so slow regions can’t consume shared resources.
</details>

**Q4: Why duplicate requests on cache miss (primary + random secondary)?**  
<details><summary>Answer</summary>
📄 From the source: It avoids needing to detect failure before reacting, continuously evaluates cross-region latency, and pre-warms other parents’ caches.  
🧠 Engineering knowledge: This is “hedged requests.” It reduces tail latency and improves resilience, but must be used only when miss rates are low, and with isolation so it doesn’t cause self-inflicted load.
</details>

**Q5: How did invalidation broadcasting become the bottleneck?**  
<details><summary>Answer</summary>
📄 From the source: SNS/SQS fanout creates huge amplification: writes become thousands of SQS messages per compute node, bursty writes and multiple redundant parents create uneven burst loads, causing throttling and cost incidents.  
🧠 Engineering knowledge: At large fanout, cost and throttling scale with recipients, not with the size of the write. Batching and aggregation become necessary.
</details>

**Q6: How would you defend against “poisoned but valid” responses?**  
<details><summary>Answer</summary>
📄 From the source: Server-side: block starting with empty tables, watch 200/404 ratios, include them in canary anomaly detection. Sidecar-side: content-check keys, consensus 200/404 ratios, mark parent untrusted and dump caches.  
🧠 Engineering knowledge: You need explicit correctness signals because caching can hide outages and slowly spread wrongness.
</details>

### Common mistakes

- Over-optimizing the backend store while ignoring the client behavior (connection pools, sequential retries).
- Treating “multi-region” as a checkbox rather than enforcing **resource isolation** per region.
- Adding parallelism/hedging without load shedding and pool bulkheads (self-amplified fail-slow).
- Underestimating fanout amplification costs and lifecycle complexity for per-node queues.

## 11. Key insights & reusable patterns

- **Move dependencies off the critical path**: transform remote reads into local memory hits, with a control-plane for invalidations.
- **Bulkheads everywhere**: isolate by region/parent so slowdowns don’t become global.
- **Hedged requests + high hit ratio**: when misses are rare, you can spend extra work on misses to slash tail latency.
- **Anomaly detection must match what you cache**: if 404 is cacheable, you must detect “404s for everything.”
- **Scaling isn’t just QPS**: message amplification and operational lifecycle can dominate cost and reliability.

## 12. Common misconceptions

- “If DynamoDB has 5 nines, my service has 5 nines.” (Not if you’re called multiple times per request and you need p99 below what DynamoDB sometimes gives.)
- “Adding a distributed cache always improves reliability.” (It adds dependencies and tail risk unless your hot path becomes node-local.)
- “Multi-region means resilient.” (Not unless fail-slow and cross-region calls are isolated.)
- “If responses are 200/404, everything is fine.” (Valid codes can still be poisoned and must be sanity-checked.)

## 13. Revision cheat sheet

- **TCS goal:** tenant → routing + resource metadata, globally, extremely fast.
- **Core architecture:** Catalogue Service (write truth) → stream/transform → per-region TCS ingest → DynamoDB (read store) → TCS WebServer + L1 cache.
- **Performance unlock:** node-local caches + invalidation broadcast.
- **Reliability unlock:** sidecars as remote L1 caches + multi-region hedged misses + per-parent isolation.
- **Scale pain points:** SNS/SQS fanout amplification, burstiness, cost, poisoned-but-cacheable responses.
- **Key defenses:** batching invalidations, bulkheads/load shedding, content-check keys, 200/404 ratio anomaly detection, canary rollback.

## 14. Self-test questions

1) Why does TCS exist, and what problem does it solve for stateless services?  
<details><summary>Answer</summary>
📄 From the source: It centralizes tenant → location/metadata mapping (routing, DB mapping, product metadata) so many services don’t each maintain global mappings.
</details>

2) What does CQRS buy TCS specifically?  
<details><summary>Answer</summary>
📄 From the source: It isolates strong consistency and complex updates in Catalogue Service, letting TCS focus on read performance and availability.
</details>

3) Why did Atlassian prefer node-local caches over a distributed cache early on?  
<details><summary>Answer</summary>
📄 From the source: They wanted to avoid network calls on as many requests as possible to maximize read performance.
</details>

4) Why can parallel multi-region miss fetches be acceptable at six nines scale?  
<details><summary>Answer</summary>
📄 From the source: Hit ratios exceed 99.5%, so misses are rare; extra work is paid on a tiny fraction of requests.
</details>

5) What is the “amplification factor” in invalidation broadcast, and why is it dangerous?  
<details><summary>Answer</summary>
📄 From the source: One write fans out to thousands of SQS messages (one per compute node); bursty writes and redundancy cause uneven burst load, throttling, and cost incidents.
</details>

6) What failure mode caused poisoned caches, and how did they fix it?  
<details><summary>Answer</summary>
📄 From the source: Empty DynamoDB tables caused 404s that were cached. Fixes included preventing empty-table starts, monitoring 200/404 ratios, content-check keys, marking parents untrusted, and dumping caches.
</details>

7) Why is fail-slow especially problematic for hedged requests?  
<details><summary>Answer</summary>
📄 From the source: Slow parents queue tasks and consume resources; without isolated pools and load shedding, they can starve healthy work and amplify load.
</details>

8) What did CacheKey broadcasting improve and why did they avoid sharing values?  
<details><summary>Answer</summary>
📄 From the source: It improved hit ratios for wide-scaling services and cold start by pre-warming keys. They avoided value sharing due to consistency challenges combined with invalidations.
</details>

## ✅ Source coverage map

### Post 1 (2019) — “Our not-so-magic journey scaling low latency, multi-region services on AWS”

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| The architectural problem | Stateless services still need tenant→state mapping | 📰 Post 1; §2 |
| Jira requirements | Shards, global distribution, DB-per-tenant stays | 📰 Post 1; Keywords; §2 |
| Two decision points | Ingress routing and DB selection both need tenant identity | 📰 Post 1; §4 running example |
| TCS data example | Context includes routing + DB creds + more metadata | 📰 Post 1; §4 JSON example |
| Requirements list | High QPS, low latency, multi-region, 4–5 nines, no corruption, ACLs | 📰 Post 1; §2 |
| First cut | DynamoDB + CQRS | 📰 Post 1; §3 diagram; §5 CQRS |
| Catalogue Service role | Strong consistency isolated from read path | §5 Catalogue Service |
| Kinesis pipeline | Records transformed and fed to regional TCS deployments | §3 diagram; §5 multi-region replication |
| Benefits list | Easier requirements for Catalogue Service; deploy TCS in regions; isolated views; client failover | 📰 Post 1; §7 |
| Lesson 1 | DynamoDB 1s AZ 5xx bursts and 10+ ms slow responses | 📰 Post 1; §5 DynamoDB section; §8 |
| Cache idea | Avoid network calls, prefer node-local caching; invalidation needed | 📰 Post 1; §1 invalidation prereq; §5 caching |
| SNS invalidations | Broadcast invalidations, longer than distributed cache but faster reads | 📰 Post 1; §5 caching+invalidation |
| Lesson 2 outage | 5-minute US outage, ELB OOM; ELB scales 1–7 minutes; deploy swapped ELB | 📰 Post 1; §5 load balancers; §8 |
| ALB swap | ALB not cycled by deploy, improved reliability; p99 got worse (7–10ms → 20ms) | 📰 Post 1; §5 load balancers |
| Routing algorithms | ELB least connections vs ALB round robin | 📰 Post 1; Keywords; §5 load balancers |
| Lesson 3 | Guava cache properties; Caffeine improvements | 📰 Post 1; §5 Caffeine vs Guava |
| Lesson 4 | Client-perceived latency issues due to sequential region calls, cache contention, exhausted pools | 📰 Post 1; §5 sidecar; §8 |
| Client sidecar goals | Long-lived caches, parallel multi-region, easy adoption | 📰 Post 1; §5 sidecar; §4 flow |
| Sidecar invalidation reuse | Clients listen to invalidations; TTL up to hour with low-second propagation | 📰 Post 1; §1 invalidation; §5 sidecar |
| Current state bullets | Almost 100% reliability, p99 ~0.7ms, onboarding growth, no corruption/leakage | 📰 Post 1; §6 math context; §11 |
| Chaos testing | Turn off regions, add latency, stop/delay ingestion without impact | 📰 Post 1; §8 failures; §11 |
| What to remember | Centralize state mapping; CQRS; AWS is foundation; build robust clients | 📰 Post 1; §11; §10 |

### Post 2 (2022) — “Here’s how … consistently gets above 99.9999% of availability”

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Opening scale stats | 32B/day, 10,800 nodes, >99.5% hit ratios | 📰 Post 2; §6 math |
| Availability claim | Consistently above six nines | 📰 Post 2; Keywords; §6 |
| Recap bullets | CQRS, catalogue, DynamoDB, REST API, L1 caches + invalidations, sidecars, multi-region replication | 📰 Post 2; §3 diagram; §5 |
| Sidecar health evaluation | Sidecars continuously choose best parent(s) and invalidation subscriptions | 📰 Post 2; §5 sidecar |
| Cross-region misses | Only ~0.5% misses need cross-region | §1 cache hit ratio prereq; §6 |
| Complete region isolation | Failure of any region/service must not impact sidecar operating against other region | 📰 Post 2; §1 region isolation; §5 |
| Duplicate miss requests | Primary + random secondary; helps evaluation, failover, pre-warm | §5 region isolation in sidecar |
| Fail-slow warning | Fail-slow is most problematic | §1 fail-slow prereq; §5 |
| Isolation mechanics | Separate async queues/thread pools per parent, separate HTTP pools, first wins | §5 region isolation in sidecar |
| Load shedding | Drop tasks no longer needed or TTL expired | §1 load shedding prereq; §5 |
| Dynamic sizing | Cap secondaries’ total threads to primary, increase load shedding | §5 region isolation in sidecar |
| Server invalidation isolation | Region-specific queues and workers for cross-region publishes | §5 invalidation isolation diagram |
| Invalidation recap | Triggered on DynamoDB update; refresh until expected version | §1 invalidation; §4 step-by-step |
| SNS/SQS fanout design | Per-deployment SNS topics, per-node SQS queues, registration, forwarding | §5 scaling invalidation |
| Amplification | Writes amplify into millions of messages; bursty patterns and redundancy | §5 amplification example; §6 bottleneck shift |
| Incidents | Cost incidents from expired queues/redundant messages; throttling from burst loads | §8 failure table; §5 scaling invalidation |
| Batching | Accumulate up to 1s, average +500ms delay, stabilizes bursts | §5 scaling invalidation; §6 |
| Move to S3 | Shift away from SNS fanout toward S3 fanout/polling | 📰 Post 2; §5; §7 |
| LOR blackholes | LOR can route to a bad node that errors fast, causing shard outage | §5 LOR; §8 |
| Sidecar health checks | Verify key presence/reload to detect bad nodes | §5 LOR; §8 |
| CacheKey broadcasting | Sidecars broadcast keyspace, peers pre-load; helps wide scale and cold start | §5 CacheKey broadcasting |
| Encrypted content | Envelope encryption, Cryptor, datakey caching, region resilience | §5 Encrypted content |
| Sidecar decryption | Cryptor moved into sidecar; `AutoDecryptor`; hash-based skipping | §5 Encrypted content; Keywords |
| gRPC | gRPC improves P50/P90 vs REST; preferred host→sidecar | §5 gRPC |
| Anomaly detection incident | Empty DynamoDB tables, cached 404s, progressive outages, under two hours traced | §5 poison/anomaly; §8 |
| Server defenses | Prevent empty table start; monitor 200/404; canary rollback | §5 anomaly defenses |
| Sidecar defenses | Content-check keys; 200/404 consensus; untrusted => dump caches | §5 anomaly defenses |
| WMA bug | WMA not fit for exact time windows | §5 measurement pitfall |
| Ratio skew | Load shedding makes secondaries see fewer 200s | §5 measurement pitfall |
| Fix | Simulate success for load-shed requests | §5 measurement pitfall |
| Results list | 32B/day, 586,308 RPS peak, 10,800 nodes, >99.9999%, 11μs median, >99.5% hits | 📰 Post 2; §6 math |
| What’s next | S3 polling, more content types, more scaling/sharding | 📰 Post 2; §7 |

## References

- [Our not-so-magic journey scaling low latency, multi-region services on AWS](https://www.atlassian.com/blog/atlassian-engineering/aws-scaling-multi-region-low-latency-service)
- [Here’s how one of Atlassian’s critical services consistently gets above 99.9999% of availability](https://www.atlassian.com/blog/atlassian-engineering/six-nines-availability)
- 🧠 Engineering knowledge (unfetched): AWS DynamoDB, SNS, SQS, Kinesis, S3, KMS; Guava Cache and Caffeine; gRPC and HTTP/2
