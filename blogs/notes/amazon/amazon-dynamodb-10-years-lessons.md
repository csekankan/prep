# Lessons learned from 10 years of DynamoDB — Explained

> **Source:** [Lessons learned from 10 years of DynamoDB](https://www.amazon.science/blog/lessons-learned-from-10-years-of-dynamodb) · Amazon Science (AWS) · October 21, 2022
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** [Amazon DynamoDB: A Scalable, Predictably Performant, and Fully Managed NoSQL Database Service (USENIX ATC 2022)](https://www.usenix.org/system/files/atc22-elhemali.pdf) · [Amazon DynamoDB references (Lambros Petrou)](https://www.lambrospetrou.com/articles/dynamodb/)
> **Access notes:** Main source fetched successfully. Related sources fetched successfully.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: This Amazon Science post summarizes “lessons learned” from operating DynamoDB for ~10 years. The lessons are not “features”; they’re *principles* that shaped the architecture as the system scaled and as correctness/availability targets got stricter.

📄 From the source: The authors’ four highlighted lessons are:

- 📄 From the source: **Prefer predictability over absolute efficiency.** Caches can improve performance, but they should not create “bimodality”: radically different behavior/loads for cache hits vs misses. You want the system provisioned for the worst case *all the time*, and you want fallback paths exercised continuously.
- 📄 From the source: **Adapt partitioning to traffic.** Move/reshape data placement as workloads change so customers don’t suffer from “hot partitions” or diluted throughput.
- 📄 From the source: **Continuously verify idle data.** Don’t assume “stored” means “correct.” Scrub/verify data-at-rest to catch bit rot, silent corruption, and even software bugs.
- 📄 From the source: **Availability needs discipline and tools.** Formal proofs, game days (chaos + load tests), upgrade/downgrade tests, and deployment safety mechanisms let you change the system without fearing correctness regressions.

📄 From the source: The post defines a few DynamoDB terms before diving into stories.

- 📄 From the source: A **table** is a collection of **items** (think: rows). An item is a set of **attributes** (columns/fields).
- 📄 From the source: Each item is uniquely identified by its **primary key**.
- 📄 From the source: Tables are split into **partitions** (sub-tables) assigned to **nodes** (VMs on servers).
- 📄 From the source: DynamoDB stores **three copies** of each partition in **different Availability Zones (AZs)**. Those three copies form a **replication group**.
- 📄 From the source: There is a **leader** replica for the group. It replicates customer mutations (writes) and serves **strongly consistent reads**.

📄 From the source: The post shows a high-level architecture: request routers in front, a partition metadata system (routing metadata), and storage nodes across AZs.

### Lesson 1: Predictability over absolute efficiency (caching story)

📄 From the source: DynamoDB uses many metadata caches to reduce latency. A key one is the **routing metadata cache** on the **request routers** (the front-end fleet that receives API calls).

📄 From the source: Original design:

- On a router’s *first request* for a table, it downloaded routing info for the **entire table** and cached it locally.
- Routing config rarely changed, so cache hit rate was ~**99.75%**.

📄 From the source: The downside was the fallback path: on misses, routers would hit the metadata table directly. If caches became ineffective (e.g., cold starts, mass cache invalidation), the metadata table would need to scale instantly from ~**0.25%** of requests to **100%**. That sudden amplification could break the metadata table, which then broke routing, which caused cascading failure across the system.

📄 From the source: The fix was to redesign caches to be *predictable*:

- 📄 From the source: Build **MemDS**, an in-memory datastore that stores routing metadata in a highly compressed form, replicated across a fleet, scaling horizontally to handle incoming metadata traffic.
- 📄 From the source: Deploy a new local cache design where *even cache hits* asynchronously send a request to MemDS. That forces MemDS to see traffic proportional to actual customer traffic (not to misses), continuously exercising the “fallback” path and avoiding load cliffs.

🧠 Engineering knowledge: The key mental model is: “Efficiency” cache designs optimize the *common case* (hits) and ignore the *rare case* (miss storms). “Predictability” designs accept some always-on background cost so the system’s load is smoother and fails less catastrophically.

### Lesson 2: Reshaping partitioning based on traffic (hot partitions and fairness)

📄 From the source: Partitions are the core abstraction DynamoDB uses to scale capacity/performance.

📄 From the source: Early DynamoDB used **provisioned throughput**: customers picked **RCUs** (read capacity units) and **WCUs** (write capacity units). Partitions were assigned to nodes based on storage space and compute capacity, and partitions could be split as a table grew or load increased.

📄 From the source: The early system distributed capacity “evenly” across partitions, which caused two problems:

- 📄 From the source: **Hot partitions**: workloads often hammer a subset of keys/items, so a subset of partitions becomes overloaded.
- 📄 From the source: **Throughput dilution**: splitting a partition to handle load/size can leave child partitions with “meager” allocated capacity (too few keys, capacity caps), making them easy to max out.

📄 From the source: DynamoDB introduced **bursting** and **adaptive capacity** to improve customer experience (and later launched **on-demand tables**).

- 📄 From the source: **Bursting** absorbs short-lived spikes by letting a partition borrow unused throughput from other partitions on the same node (best effort, preserves isolation).
- 📄 From the source: **Adaptive capacity** monitors traffic and repartitions so heavily accessed items move to different nodes.

📄 From the source: But bursting is limited to short spikes and depends on spare node capacity, and adaptive capacity is reactive (it kicks in after throttling).

📄 From the source: DynamoDB replaced adaptive capacity with **global admission control (GAC)**:

- 📄 From the source: It builds on **token buckets**.
- 📄 From the source: Each request router has a local token bucket and periodically replenishes tokens by talking to GAC (every few seconds).
- 📄 From the source: DynamoDB also uses token buckets at the partition level for defense in depth.

🧠 Engineering knowledge: This is “move admission control closer to the front door.” Instead of many storage nodes independently enforcing per-partition caps (which can amplify skew/hotspots), routers can shape load globally and allocate capacity more fairly.

### Lesson 3: Continuous verification (durability isn’t just replication)

📄 From the source: DynamoDB uses **write-ahead logs (WAL)** for durability and crash recovery: record writes before applying them so you can replay after crashes.

📄 From the source: WAL records exist in all three replicas. For higher durability, WALs are periodically archived to **S3** (designed for **11 nines** durability). Each replica retains the most recent unarchived WALs (typically “a few hundred MB”).

📄 From the source: DynamoDB continuously verifies data at rest to catch silent errors (“bit rot”).

📄 From the source: Example: the **scrub process** verifies:

- all three copies in a replication group match, and
- live replicas match a **reference replica built offline** from the archived WAL entries.

📄 From the source: The system does this by computing checksums of live replicas and comparing them against snapshots of the offline reference.

📄 From the source: The authors claim a key operational conclusion: continuous verification is the most reliable protection against hardware failure, silent corruption, *and even software bugs*.

### Lesson 4: Availability (measuring it, testing it, and reducing disruptions)

📄 From the source: DynamoDB runs resilience tests against node/rack/AZ failures. Example: **power-off tests** that randomly power off nodes under simulated realistic traffic; after tests, tools verify data is logically valid and not corrupted.

📄 From the source: Availability has to be measurable. The service targets:

- **99.999%** availability for global tables
- **99.99%** availability for regional tables

📄 From the source: DynamoDB monitors availability at service and table levels and triggers alarms if customer-visible errors cross thresholds. These are **customer-facing alarms (CFAs)**.

📄 From the source: Availability is measured on the client side too, using:

- internal Amazon services sharing their observed DynamoDB API availability metrics, and
- **canary applications** run from every AZ, calling through every public endpoint (measuring what customers would see).

📄 From the source: Reads and writes have different availability constraints:

- 📄 From the source: Write availability depends on leader + a **write quorum** (two out of three replicas in different AZs).
- 📄 From the source: Healing a storage replica can take minutes because it requires copying a **B-tree** (plus WAL).
- 📄 From the source: To avoid durability impact while the full storage replica heals, the leader can quickly add a **log replica** by copying only recent WALs (seconds).

📄 From the source: The post notes that introducing log replicas was a major change, but **Paxos** (formally provable) gave confidence to tweak and experiment. It also states they can run **millions of Paxos groups** in a region with log replicas.

📄 From the source: Eventually, consistent reads can be served by any replica; if the leader fails, others elect a new leader to minimize disruption.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| DynamoDB | AWS’s managed NoSQL database; a distributed key-value/document store with predictable low latency. |
| Table | Collection of items in DynamoDB, like a table in a database (but schema-flexible). |
| Item | A record/row in a table, consisting of attributes. |
| Attribute | A named field in an item (like a column, but per-item flexible). |
| Primary key | The unique identifier of an item; made from a partition key (and optionally a sort key). |
| Partition key | Key whose hash determines which partition stores an item, drives physical placement. |
| Sort key | Optional secondary part of the primary key used to order items with the same partition key. |
| Partition | A shard/sub-table holding a subset of a table’s key range; replicated across AZs. |
| Key range | Contiguous region of the key space assigned to a partition (as described in the related paper). |
| Node | A VM/server instance running DynamoDB components; hosts many partition replicas. |
| Availability Zone (AZ) | Independent datacenter zone within a region; used to reduce correlated failures. |
| Replica | A copy of a partition’s data or logs stored on a different node/AZ. |
| Replication group | The set of replicas for one partition (commonly three across AZs). |
| Leader | The replica coordinating writes and (initially) strongly consistent reads for a replication group. |
| Strongly consistent read | Read that reflects the latest acknowledged writes (subject to the system’s consistency model). |
| Eventually consistent read | Read that may return stale data briefly; can be served by any replica. |
| Request router | Front-end service that authenticates/authorizes and routes requests to the right partition replicas. |
| Routing metadata | Mapping from table keys to the storage nodes/replication group responsible for those keys. |
| Metadata service/table | System component storing routing metadata; risk of becoming a bottleneck during cache failures. |
| Cache hit ratio | Percent of lookups served by cache vs backend (e.g., 99.75% in the blog’s original design). |
| Bimodality | Two very different behavior modes (hit vs miss) that can produce load cliffs and instability. |
| Cascading failure | Failure that spreads when one component overloads and causes dependent components to fail. |
| MemDS | DynamoDB’s in-memory distributed metadata store used to make routing metadata access predictable. |
| Perkle tree | 📄 From related paper: MemDS’s “Patricia + Merkle” hybrid structure for prefix/range lookups. |
| Token bucket | Rate limiting mechanism using “tokens” that accumulate over time and are spent per request. |
| Admission control | System for deciding whether to accept/reject work to protect latency, isolation, and stability. |
| Global admission control (GAC) | Central service vending tokens to routers to control table throughput globally/fairly. |
| RCU / WCU | Provisioned throughput units for reads/writes (defined in the related paper). |
| Bursting | Letting partitions temporarily exceed provisioned throughput using unused capacity on a node. |
| Adaptive capacity | Mechanism to respond to skew by boosting partitions and relocating them (replaced by GAC). |
| Hot partition | A partition receiving disproportionate traffic due to skewed access patterns on certain keys. |
| Throughput dilution | Per-partition capacity shrinking after splits so partitions throttle despite enough table capacity. |
| Split for consumption | 📄 From related paper: splitting partitions based on observed traffic distribution, not just size. |
| Write-ahead log (WAL) | Append-only log persisted before applying changes; enables crash recovery and archiving. |
| S3 archival | Periodically uploading WAL segments to S3 for very high durability (“11 nines”). |
| Scrub | Continuous verification process that checks replicas match each other and an offline reference. |
| Checksum | Hash used to detect corruption in stored/transmitted data and during verification. |
| Bit rot | Silent corruption due to storage medium degradation over time. |
| Customer-facing alarm (CFA) | Alarm triggered when customer-observed availability/error thresholds are exceeded. |
| Canary | Synthetic/realistic client app that continuously probes endpoints to measure user-perceived availability. |
| Write quorum | Minimum replicas (2 of 3) that must persist the WAL record before acknowledging a write. |
| Log replica | Replica that stores recent WAL entries but not the full B-tree, used to quickly restore quorum. |
| Paxos / Multi-Paxos | Consensus protocol used for leader election/replication group agreement (per related paper). |
| Game day | Planned chaos/load testing to validate resilience and operational responses. |
| Formal methods (TLA+) | 📄 From related paper: specifying/model-checking protocols to catch subtle correctness bugs. |

## TL;DR (5 bullets max)

- **DynamoDB optimized for *predictable* performance**, even if that means doing extra work all the time, because load cliffs cause cascading outages.
- **Partitioning is not static**: you must reshape it for real traffic (skew, hot keys), not just for uniform hash assumptions.
- **“Durable” requires continuous verification**: WAL + replication isn’t enough; scrub data-at-rest to catch bit rot and silent divergence.
- **Availability is an operational system property**, measured from the client side (canaries, CFAs) and defended via constant failure testing.
- **Quorum/leader mechanics shape availability**: log replicas and carefully-designed failover reduce write/consistent-read disruptions.

## 1. Prerequisites — concepts you need first

### 1.1 Partitioning (sharding) and why hot keys hurt

**What it is:** Splitting a logical dataset into partitions (shards) so different machines can serve different keys in parallel.

**Why it matters here:** DynamoDB’s “hot partition” problem is just “hot shard” in disguise: a few keys dominate traffic, saturating one partition even if the rest of the fleet is idle.

**How it works (tiny example):** 💭 Suppose 4 partitions each can safely do 1,000 req/s. If requests are uniform, 4,000 req/s is fine. If 80% of traffic hits one key range, one partition gets 3,200 req/s and throttles, even though the other three only see ~267 req/s each.

### 1.2 Replication + quorums (why 2-of-3 is a big deal)

**What it is:** Keeping multiple copies (replicas) of the same data across failure domains (AZs). Using a quorum means you require a minimum number of replicas to agree/persist.

**Why it matters here:** The blog’s write availability depends on keeping a leader and maintaining a 2-of-3 write quorum across AZs.

**How it works (tiny example):** 💭 Three replicas A, B, C. A is leader. A sends a WAL record to B and C. If A and B persist it, that’s 2-of-3, so the write can be acknowledged even if C is slow/unhealthy.

### 1.3 Request routing via metadata (why “where is my key?” is a service)

**What it is:** A mapping from key → partition/replication group → node endpoints. In large systems this mapping changes (splits, migrations, failures).

**Why it matters here:** The caching story is about making metadata lookups stable under cache churn; otherwise routers stampede the metadata service and cascade failures.

**How it works (tiny example):** 💭 Given key `cust#42`, the router needs to know “which partition range contains hash(cust#42)?” and “who is the current leader?” before it can even send the request.

### 1.4 Caches and bimodality (why 99.75% hits can still be dangerous)

**What it is:** A cache saves backend load when it hits; bimodality happens when miss behavior is drastically heavier than hit behavior.

**Why it matters here:** DynamoDB’s original router cache hit ~99.75%, but the miss path required the metadata backend to scale from 0.25% to 100% instantly if caches went cold.

**How it works (tiny example):** 💭 10M req/s total. If cache misses are 0.25%, backend sees 25k req/s. If a cold start makes misses 100%, backend must suddenly handle 10M req/s — a 400× jump.

### 1.5 Token buckets (admission control you can reason about)

**What it is:** A rate limiter where tokens accumulate over time at a refill rate; each request spends tokens. If you run out, you throttle.

**Why it matters here:** GAC is fundamentally token buckets distributed between routers and a central service.

**How it works (tiny example):** 💭 Refill 100 tokens/sec, bucket size 200. You can burst to 200 requests instantly, but sustained rate cannot exceed 100 req/s.

### 1.6 Write-ahead logs (WAL) and crash recovery

**What it is:** Append a durable log record before applying a write to the main data structure. Recovery replays the log.

**Why it matters here:** The durability story (archiving WAL to S3, log replicas, offline rebuilds) all assumes WAL as the ground truth history.

**How it works (tiny example):** 💭 Write “set balance=50” → append WAL entry #123 → fsync → then update the B-tree. Crash after WAL fsync but before B-tree update? Recovery replays #123 and applies it.

### 1.7 Checksums + scrubbing (detecting silent corruption)

**What it is:** A checksum is a hash used to detect accidental corruption. Scrubbing is periodically reading/verifying stored data to catch issues that normal reads might not.

**Why it matters here:** The blog claims continuous verification is the most reliable way to defend durability, including against bugs.

**How it works (tiny example):** 💭 Store (data, checksum). Later, read data and recompute checksum. If they differ, you know the stored bits changed, even if no one noticed during normal reads.

### 1.8 Leader election (why “gray failures” are tricky)

**What it is:** A protocol to decide who acts as leader. Gray failures are partial failures where some nodes can reach each other but not others.

**Why it matters here:** The related paper explains how false leader failure detection can trigger needless elections, which can disrupt availability (because leaders use leases).

**How it works (tiny example):** 💭 Router can’t reach leader, but followers can. If router-induced failover triggers elections, you can flap leadership even though the system is healthy.

## 2. The problem

📄 From the source: DynamoDB must provide stability, availability, and efficiency over time while serving customer workloads that are not “nice” (skewed traffic, spikes, evolving usage).

### Requirements (what DynamoDB must achieve)

- 📄 From the source: **Predictable performance**: avoid surprise latencies/outages caused by bimodal components like caches.
- 📄 From the source: **Elastic scalability**: partitions split/migrate as tables grow or load increases.
- 📄 From the source: **High durability**: WAL + replication + S3 archival + verification; catch silent corruption.
- 📄 From the source: **High availability**: 99.99 (regional) and 99.999 (global tables), measured from customer point of view (CFAs + canaries).
- 🧠 Engineering knowledge: **Multi-tenancy isolation** (from the related paper): co-located partitions from many customers must not become noisy neighbors.

### What broke in earlier designs (and why)

- 📄 From the source: **Metadata cache miss storms** could overload the metadata backend and cause cascading failure.
- 📄 From the source: **Uniform partition capacity assumptions** did not match real workloads, producing hot partitions and throughput dilution.
- 📄 From the source: **Durability threats aren’t just “disk died”**: silent corruption and software bugs exist, so you need continuous verification.
- 📄 From the source: **Keeping availability while evolving** requires operational tooling (proofs/tests/safe deploys), not just “good code.”

## 3. The solution at a glance

```mermaid
flowchart LR
  A[Client app] --> R[Request router fleet]
  R -->|"auth, parse, rate limit"| R

  R -->|"routing metadata lookup"| M[MemDS metadata fleet]
  M -->|"partition membership"| R

  R -->|"token refill (every few seconds)"| G[GAC service]
  G -->|"tokens"| R

  subgraph AZ1["AZ1"]
    S1[Storage node: leader replica]
  end
  subgraph AZ2["AZ2"]
    S2[Storage node: follower replica]
  end
  subgraph AZ3["AZ3"]
    S3[Storage node: follower replica]
  end

  R -->|"PutItem/GetItem"| S1
  S1 -->|"WAL replicate"| S2
  S1 -->|"WAL replicate"| S3

  S1 -->|"archive WAL segments"| O["S3 (WAL archive)"]
  S2 -->|"archive WAL segments"| O
  S3 -->|"archive WAL segments"| O
```

📄 From the source: The blog’s solutions are “shape load and architecture so rare events don’t create load cliffs” (MemDS + cache redesign), “reshape physical partitioning based on actual traffic” (bursting → adaptive → GAC), “verify continuously” (scrub), and “operationally defend availability” (CFAs, canaries, chaos tests, safe deploys).

## 4. How it works — step by step

We’ll trace one running example: an `Orders` table for an e-commerce app.

💭 Assumption / hypothetical: Primary key is composite: partition key `customerId`, sort key `orderId`. Items are ~1 KB. Most customers do a few orders/day, but a handful of “power users” create thousands of orders/hour (skew).

### 4.1 Request flow (numbered)

1. **Client sends request**: `PutItem(Orders, customerId="c42", orderId="o9001", ...)`.
2. **Request router receives** the request (front-end fleet). It authenticates/authorizes, then needs to find where the key lives.
3. **Router gets routing metadata**:
   - 📄 From the source: Router consults its local cache.
   - 📄 From the source: On cache hit, it *still* makes an asynchronous MemDS call (to keep MemDS warm and traffic-proportional).
   - 📄 From related paper: MemDS can answer “which key range/partition contains this key?” using its Perkle tree operations (e.g., floor/ceiling/range).
4. **Router enforces admission control**:
   - 📄 From the source: Router uses local token buckets and refills from GAC every few seconds.
   - 📄 From related paper: Partition-level token buckets remain as defense-in-depth to prevent a single table/app from eating a node.
5. **Router forwards to the partition leader**:
   - 📄 From the source: The leader serves writes and strongly consistent reads.
6. **Leader replicates the write**:
   - 📄 From the source: leader persists the WAL and replicates to other replicas (ack after quorum).
7. **WAL archival happens in background**:
   - 📄 From the source: WAL segments are periodically archived to S3.
8. **Continuous verification runs out of band**:
   - 📄 From the source: scrub checks replica equality + compares to offline reference built from archived WAL.
9. **If a replica becomes unhealthy**:
   - 📄 From the source: instead of waiting minutes to copy the B-tree, the leader can add a log replica in seconds to restore durability quorum quickly.

### 4.2 Sequence diagram (one write path)

```mermaid
sequenceDiagram
  participant App as ClientApp
  participant Router as RequestRouter
  participant MemDS as MemDS
  participant GAC as GAC
  participant Leader as StorageLeader
  participant F1 as StorageFollowerAZ2
  participant F2 as StorageFollowerAZ3

  App->>Router: PutItem(Orders, pk=c42, sk=o9001)
  Router->>MemDS: LookupPartition(pk=c42)
  MemDS-->>Router: PartitionInfo(leader=Leader, replicas=F1,F2)
  Router->>GAC: RefillTokens(table=Orders)
  GAC-->>Router: Tokens(grant)
  Router->>Leader: Forward PutItem
  Leader->>F1: Replicate WAL record
  Leader->>F2: Replicate WAL record
  F1-->>Leader: Ack persisted
  F2-->>Leader: Ack persisted
  Leader-->>Router: Success
  Router-->>App: 200 OK
```

## 5. Deep dive — internals

### 5.1 Routing metadata and MemDS (avoiding cache cliffs)

In simple terms: **DynamoDB treats metadata as a first-class, scalable data plane dependency**, so routers can always fetch routing info without triggering catastrophic load spikes.

📄 From the source: Original router cache design fetched and cached *the whole table’s* routing info on first use. That got 99.75% hits, but made cache-miss storms deadly: metadata backend goes from 0.25% traffic to 100%.

📄 From the source: MemDS changes the shape of the system:

- A replicated in-memory metadata fleet can take traffic proportional to real customer traffic.
- Routers keep MemDS “warm” by sending async requests even on cache hits.

📄 From related paper: MemDS uses a **Perkle tree** (Patricia + Merkle hybrid) supporting prefix and range queries plus `floor` and `ceiling` lookups. That matters because routing is “find the partition range that contains this key,” which is naturally a range query / floor operation.

Worked example (why floor matters):

- 💭 Assume partition boundaries in sorted key space: `[00..49]`, `[50..99]`.
- You need to route key `73`. A `floor(73)` over boundary keys returns `50`, so you pick partition `[50..99]`.

```mermaid
flowchart TD
  K["Key space (sorted)"] --> B["Partition boundaries: 00, 50"]
  B --> F["floor(73) = 50"]
  F --> P["Route to partition 50..99"]
```

Operational takeaway:

- 🧠 Engineering knowledge: The critical property isn’t “caching is fast.” It’s “metadata access has no sudden phase change.” MemDS + async refresh makes the backend load *smooth*, so provisioning and failure behavior are predictable.

### 5.2 Admission control: from partition-local to global (GAC)

In simple terms: **GAC gives DynamoDB a globally consistent way to allocate throughput under skew**, without waiting for throttling to happen first.

📄 From the source: The blog’s story starts with partitioning tied to provisioned capacity (RCUs/WCUs), leading to hot partitions and throughput dilution.

📄 From related paper: The details matter:

- In provisioned mode, DynamoDB capped max throughput per partition and ensured sum of partitions on a node stayed within node limits.
- Splitting could divide throughput, creating dilution under skew.

📄 From related paper: Bursting:

- keeps unused capacity for up to **300 seconds**
- uses multiple token buckets (allocated + burst per partition, plus node-level bucket)

📄 From the source + related paper: Adaptive capacity helped, but it was reactive; GAC centralizes token accounting and vends tokens to routers every few seconds.

Why router-side admission control helps (small numbers):

- 💭 Suppose table capacity is 10,000 writes/sec.
- If admission happens only at partitions, a hot partition might throttle even if total table capacity is unused elsewhere.
- With GAC, routers can be given tokens for the table and spend them on whichever keys are hot, up to partition safety caps (defense-in-depth).

```mermaid
flowchart LR
  App[Clients] --> Router[Request routers]
  Router -->|"spend local tokens"| Admit{Tokens left?}
  Admit -->|yes| Store[Storage leader]
  Admit -->|no| Throttle[Throttle or wait]
  Router -->|"refill request"| GAC[GAC servers]
  GAC -->|"token grant"| Router
```

Design tradeoff:

- 🧠 Engineering knowledge: Central token accounting increases coordination complexity, but if state is ephemeral and sharded (hash ring), you can restart servers without persistent recovery, and you move “fairness logic” to a place that sees the whole table.

### 5.3 Partition splitting based on consumption (traffic-informed reshaping)

In simple terms: **DynamoDB doesn’t just split partitions by size; it can split by observed traffic distribution** so hotspots get separated.

📄 From related paper: “Split for consumption” triggers when consumed throughput crosses a threshold; the split point is chosen based on observed key distribution (proxy for access pattern), and splits complete in minutes.

📄 From related paper: Some workloads won’t benefit:

- a single hot item (can’t split one key),
- sequential key scans (splitting can’t spread a sequential hotspot well).

Worked example:

💭 Suppose partition key values in a range are accessed like:

| Key prefix | Share of requests |
|---|---:|
| `A*` | 70% |
| `B*` | 20% |
| `C*` | 10% |

Splitting in the “middle” of keyspace might still keep `A*` together; splitting based on observed distribution can carve out `A*` to its own partition.

### 5.4 Durability stack: WAL, archival, and reference rebuilds

In simple terms: **DynamoDB treats the WAL as the durable history**, then uses S3 archival plus offline rebuilds as a “golden reference” for verification and restore.

📄 From the source: WAL is stored on all three replicas; WAL is archived periodically to S3 (11 nines).

📄 From the source: Unarchived WAL is a few hundred MB; that’s the “recent window” needed for fast log replicas.

📄 From related paper: The archival pipeline includes correctness checks: manifests, verifying entries belong to the correct table/partition, checksums, and verifying no holes in sequence numbers. Agents on all three replicas also verify already-archived files by downloading and comparing to local WAL.

```mermaid
flowchart TD
  App["Client write"] --> Router["Request router"]
  Router --> Leader["Leader replica"]

  Leader -->|"append WAL entry"| WAL["Write-ahead log (local)"]
  Leader -->|"replicate WAL"| F1["Follower replica (AZ2)"]
  Leader -->|"replicate WAL"| F2["Follower replica (AZ3)"]
  F1 -->|"persist WAL"| Q["Quorum ack (2 of 3)"]
  F2 -->|"persist WAL"| Q

  WAL -->|"periodic upload"| S3["S3 (WAL archive)"]
  WAL -->|"build manifest, verify checksums"| Man["Manifest + integrity checks"]
  Man --> S3

  S3 -->|"offline replay"| Ref["Reference replica (rebuilt)"]
```

Why this matters:

- 🧠 Engineering knowledge: A backup/restore system that relies on “current storage” can reproduce corruption. A system that can rebuild from an independently-verified log history can detect divergence and recover.

### 5.5 Continuous verification (scrub) as defense-in-depth

In simple terms: **Scrubbing turns rare silent corruption into a detected event with a repair path**.

📄 From the source: Scrub verifies:

1) three live replicas match, and  
2) live replicas match an offline reference built from archived WAL.

📄 From related paper: Similar continuous verification is used for global tables too.

What scrub “catches” that normal reads miss:

- 💭 A rarely-read key might be corrupted on disk; if no one reads it, the bug stays latent until it’s too late. Scrub forces reads/verification even for cold data.

Worked example (checksums as the comparison primitive):

💭 Assume scrub computes a checksum over a partition snapshot for each replica, and also has the reference checksum from the offline rebuild:

| Copy | Snapshot checksum | Matches? |
|---|---|---|
| Live replica A (AZ1) | `0xA1B2` | ✅ matches reference |
| Live replica B (AZ2) | `0xA1B2` | ✅ matches reference |
| Live replica C (AZ3) | `0x9FFF` | ❌ mismatch |
| Offline reference (from S3 WAL) | `0xA1B2` | (source of truth) |

Interpretation:

- If only one live replica mismatches the reference, you can treat it as a corrupted copy and repair it from a good copy or by rebuilding.
- If *all* live replicas mismatch the reference, that suggests a systemic issue (e.g., a bug) and you’ve at least detected it before it silently persists.

### 5.6 Availability mechanics: leader leases, log replicas, and gray failures

In simple terms: **Write availability is “leader + quorum,” and disruptions often come from failure detection and repair time**, not just from the initial fault.

📄 From the source: Copying the B-tree to heal a full storage replica takes minutes; adding a log replica takes seconds and restores durability quorum faster.

📄 From related paper: A replication group uses Multi-Paxos for leader election; leader uses a lease and must renew it. Only leader serves writes and strongly consistent reads; any replica can serve eventually consistent reads.

📄 From related paper: Gray failures cause false positives in leader failure detection; a follower considering failover asks other replicas if they can still communicate with leader, and drops the election if they report leader healthy. This reduces spurious elections and thus availability hits.

```mermaid
sequenceDiagram
  participant Leader as Leader(AZ1)
  participant F1 as Follower(AZ2)
  participant F2 as Follower(AZ3)
  participant LogR as LogReplicaNode

  Note over Leader,F2: A storage replica becomes unhealthy
  Leader->>LogR: Add log replica (copy recent WAL only)
  LogR-->>Leader: Log replica ready (seconds)
  Note over Leader,F2: Full storage healing (B-tree copy) can wait

  Note over F1,F2: Gray failure suspicion
  F1->>F2: Can you reach leader?
  F2-->>F1: Yes, leader healthy
  Note over F1: F1 drops failover attempt, avoids spurious election
```

Tiny availability intuition:

- 💭 If leader lease is 2 seconds, then each unnecessary election costs up to ~2 seconds of write/consistent-read unavailability for that partition. Multiply by many partitions and you can noticeably impact table availability metrics.

### 5.7 Measuring availability like customers do (CFAs + canaries)

In simple terms: **If you only measure server-side health, you miss the failures customers feel** (DNS, routing, partial networking, bad endpoints).

📄 From the source: DynamoDB uses internal services and canaries to measure client-side availability; canaries run from every AZ and hit every public endpoint.

📄 From related paper: Availability is calculated per **5-minute interval** as % of requests that succeed; results are aggregated daily and uploaded for analysis.

```mermaid
flowchart LR
  subgraph Clients["Client-side measurement"]
    I["Internal Amazon services"] --> M["Observed success rate"]
    C["Canaries (every AZ)"] --> E["Every public endpoint"]
    E --> M
  end

  M --> CFA["Customer-facing alarms (CFAs)"]
  CFA --> Auto["Auto mitigation"]
  CFA --> Ops["Operator intervention"]

  M --> Trends["Daily aggregation and trend analysis"]
```

Worked example (5-minute availability window):

💭 In a 5-minute interval, if canaries + real clients send 2,000,000 requests and 1,998,000 succeed, then availability for that interval is:

\[
\text{availability} = \frac{1,998,000}{2,000,000} = 99.9\%
\]

## 6. Scaling & performance math

### 6.1 Availability targets → downtime budgets

Let’s convert the blog’s targets into “allowed downtime” (rough intuition).

- **99.99%** availability ⇒ 0.01% downtime.
  - Per year: \(365 \times 24 \times 60 \times 0.0001 \approx 52.56\) minutes/year.
- **99.999%** availability ⇒ 0.001% downtime.
  - Per year: \(365 \times 24 \times 60 \times 0.00001 \approx 5.256\) minutes/year.

📄 From the source: These budgets are why operational discipline matters: a couple of multi-minute events can burn the entire year.

### 6.2 Cache-miss amplification math (why predictability wins)

📄 From the source: Router metadata cache had ~99.75% hit rate.

💭 If DynamoDB sees 20M requests/sec and metadata lookups happen per request:

- Misses at 0.25% ⇒ 50k backend lookups/sec.
- Cold start misses at 100% ⇒ 20M backend lookups/sec.
- Amplification factor: \(20,000,000 / 50,000 = 400\).

That is why “efficient most of the time” can still be unsafe.

### 6.3 Prime Day scale (what “massive” means)

📄 From related paper (abstract): During the 66-hour 2021 Prime Day event, Amazon systems made **trillions** of API calls to DynamoDB, peaking at **89.2 million requests/sec**, with “single-digit millisecond” performance.

💭 Assumption / hypothetical: If peak is 89.2M req/s and each router host can sustain 100k req/s, you’d need ~892 router hosts at peak just for front-end request handling (in reality you provision more for headroom, AZ redundancy, and uneven distribution).

### 6.4 Token refill interval (why “every few seconds” matters)

📄 From the source: routers replenish tokens every few seconds.

Tradeoff intuition:

- If refill interval is too long, routers can “run dry” and cause bursty throttling.
- If it’s too short, you increase coordination traffic and sensitivity to transient issues.

💭 Example: If refill period = 5 seconds and a router is granted 50k tokens per refill, it can admit ~10k req/s average. If traffic spikes to 30k req/s, it burns tokens faster and requests more frequently, but still stays bounded by what GAC vends globally.

## 7. Design decisions & alternatives

| Problem | DynamoDB choice (as described) | Alternative | When the alternative is better |
|---|---|---|---|
| Metadata routing under churn | MemDS + async refresh even on cache hits (predictable load) | Pure local cache + backend only on misses | When backend can safely absorb miss storms or metadata is tiny and static |
| Skewed traffic / hot partitions | GAC (global token buckets) + defense-in-depth partition buckets | Pure partition-local admission control | When workloads are truly uniform and you want to avoid central coordination |
| Short-lived spikes | Bursting (retain unused capacity, token buckets) | Overprovision permanently | When cost is cheap and predicting spikes is hard, but you can tolerate low utilization |
| Durability beyond replication | WAL + S3 archival + scrub vs offline reference | Replication only, periodic backups | When data is not mission-critical or corruption risk is low and ops simplicity dominates |
| Faster quorum healing | Log replicas (copy WAL only) | Full replica rebuild (copy B-tree) | When WAL-only replicas complicate design more than they help availability |
| Confidence in correctness | Formal methods, game days, upgrade/downgrade tests | Traditional testing only | When protocols are simple enough that model checking provides limited marginal value |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Router cache cold start (metadata miss storm) | Spike in metadata backend QPS, increased routing errors | Cascading failure risk | MemDS + async refresh path keeps backend warm | Design for predictable load, provision for steady-state worst-case |
| Hot partition / skewed workload | Throttling metrics, elevated latency on key range | Partial unavailability for certain keys | Split for consumption, repartitioning, GAC token allocation | Choose good partition keys, use adaptive mechanisms |
| Node failure (storage) | Health checks detect replica unhealthy | Replication groups drop to 2 copies | Add log replica in seconds; later rebuild storage replica | Fast detection, automate repair, spread replicas across AZs |
| Bit rot / silent corruption | Scrub checksum mismatches | Potentially incorrect reads, durability risk | Repair from other replica or rebuild from archived WAL | Continuous verification, checksums everywhere |
| Gray failure (partial network) | Canary/client-side errors, peer cross-checks | Spurious leader elections, brief unavailability | Improve failure detection by asking peers about leader health | Client-side measurement, robust failover logic |
| Bad deployment / rollback | CFAs, canaries, error/latency thresholds | Customer-visible errors | Automatic rollback, downgrade tests | Read-write deployments, upgrade/downgrade test suites |
| Dependency impairment (IAM/KMS) | Errors calling dependency, auth failures | Requests fail if auth can’t be checked | Use cached auth results for extended periods | “Statically stable” design, async refresh of cached state |

## 9. Critical evaluation

Strengths:

- **Predictability is a sound North Star**: many outages come from rare-path load cliffs, not from the median case.
- **Defense-in-depth** on correctness: WAL + replication + S3 archival + scrub + checksums reduces “unknown unknowns.”
- **Operational maturity is explicit**: formal methods + game days + rollback testing acknowledge reality of distributed systems.

Weaknesses / risks:

- **Always-on background work costs money**: async refresh traffic to MemDS and constant verification consume resources.
- **Centralized-ish control loops can fail in new ways**: GAC needs to be highly available and resistant to skew/abuse.
- **Complexity tax**: log replicas, leases, Perkle trees, and multi-layer token buckets increase implementation and debugging complexity.

Improvements to consider (general patterns):

- 🧠 Engineering knowledge: Formalize “predictability budgets” (peak-to-average load ratios) as SLOs for internal subsystems, not just customer APIs.
- 🧠 Engineering knowledge: Expand “chaos” from infra faults to “metadata faults” (stale routing, corrupted manifests) to test the exact failure modes described.

## 10. Interview angle (Staff / Principal)

### How to present this in an interview

- Start with the **business goal**: predictable low latency at massive scale, with very tight availability/durability requirements.
- Explain the **core failure mode**: bimodality and load cliffs (especially metadata/routing).
- Walk through **one concrete request** end-to-end, showing where metadata, admission control, replication, and verification happen.
- Highlight **operational practices** as first-class architecture components.

### Follow-up questions (with model answers)

1) **Why is bimodality dangerous even with a 99.75% cache hit rate?**  
<details><summary>Answer</summary>
Because the miss path can require orders-of-magnitude more backend work, and when many routers miss at once (cold start, invalidation), the backend must scale instantly from handling ~0.25% of load to 100%, creating a load cliff that can cascade into outages.
</details>

2) **What problem does GAC solve that adaptive capacity didn’t?**  
<details><summary>Answer</summary>
Adaptive capacity is reactive: it adjusts after throttling has already happened. GAC moves admission control to the routers and allocates tokens globally, so skewed workloads can use table capacity more effectively while still enforcing isolation limits, reducing the “already experienced unavailability” window.
</details>

3) **Why add log replicas instead of always rebuilding full replicas?**  
<details><summary>Answer</summary>
Full replica healing requires copying the B-tree and can take minutes. Log replicas copy only recent WAL entries and can be added in seconds, quickly restoring quorum/durability guarantees while the heavier full rebuild happens later.
</details>

4) **How does continuous verification protect against software bugs, not just hardware?**  
<details><summary>Answer</summary>
If a bug causes a replica to diverge silently, normal reads may not detect it immediately. Scrub compares replicas and compares them to an independently rebuilt reference from archived WAL history, surfacing inconsistencies even when the data is cold or rarely read.
</details>

5) **Why measure availability from the client side?**  
<details><summary>Answer</summary>
Server-side “healthy” can still look broken to customers due to routing, endpoint, DNS, partial network issues, or gray failures. Canaries and customer-facing alarms reflect user-perceived success rates, which is what the SLA actually cares about.
</details>

Common mistakes candidates make:

- Treating caches as “free wins” without discussing rare-path load cliffs.
- Talking about replication without explaining quorum, leader leases, and failure detection.
- Ignoring operations (rollback, chaos tests, measurement) as if architecture alone guarantees availability.

## 11. Key insights & reusable patterns

- **Smooth load beats optimized median latency** when the system must survive cache churn and fleet changes.
- **Move control to where you have global visibility** (routers) but keep **local safety caps** (defense-in-depth).
- **Verification is part of durability**, not an optional background job.
- **Availability is a measurement + response loop** (CFAs, canaries, game days, rollback automation).

## 12. Common misconceptions

- **“Replication means durability.”** Replication helps, but silent corruption can replicate too; you still need verification and repair paths.
- **“High cache hit rate means backend is safe.”** A miss storm can still amplify load massively and take the backend down.
- **“Hot partitions are just bad schema.”** Schema matters, but real workloads change; systems need adaptive mechanisms anyway.
- **“Consensus solves availability.”** Consensus helps correctness, but availability often hinges on failure detection, repair time, and operational discipline.

## 13. Revision cheat sheet

- **Bimodality**: hit path cheap, miss path expensive → miss storms cause load cliffs.
- **MemDS**: metadata service designed to take proportional traffic; routers async-refresh on hits.
- **Hot partitions**: skewed access overwhelms one shard.
- **Bursting**: short spikes, best effort, uses token buckets; retains unused capacity (paper: up to 300s).
- **GAC**: token buckets allocated via central service to routers every few seconds.
- **WAL + S3**: log persisted across replicas, archived to very durable storage.
- **Scrub**: compare live replicas + offline reference rebuilt from archived WAL.
- **Write availability**: leader + 2-of-3 quorum; log replicas restore quorum quickly.
- **Measurement**: CFAs + canaries from every AZ + endpoint.

## 14. Self-test questions

1) Why does “download routing metadata for the entire table on first request” become risky at large scale?  
<details><summary>Answer</summary>
Because routers can stampede the metadata backend during cold starts or cache churn, forcing it to handle traffic proportional to total DynamoDB traffic, which can trigger cascading failures.
</details>

2) What’s the difference between “bursting” and “split for consumption”?  
<details><summary>Answer</summary>
Bursting temporarily borrows unused throughput on a node to absorb short spikes. Split for consumption changes the partitioning (more partitions) based on sustained consumed throughput and observed key distribution.
</details>

3) Why can adaptive capacity still cause user-visible unavailability?  
<details><summary>Answer</summary>
Because it reacts after throttling has already occurred; customers see brief periods of throttling before the system rebalances or boosts capacity.
</details>

4) In a 3-replica group with quorum=2, what failure still causes write unavailability?  
<details><summary>Answer</summary>
If you lose two replicas (or can’t reach them), you can’t form a quorum, so writes can’t be safely acknowledged.
</details>

5) What does an offline reference replica built from archived WAL give you that live replicas alone do not?  
<details><summary>Answer</summary>
An independently reconstructed “ground truth” that can reveal correlated replica divergence or latent bugs, and that supports verification even for cold data.
</details>

6) Why are gray failures particularly harmful for leader-based systems with leases?  
<details><summary>Answer</summary>
They can cause false leader failure detection and spurious leader elections, creating avoidable windows where the new leader must wait for lease expiry before serving writes/consistent reads.
</details>

7) How do canaries complement server-side monitoring?  
<details><summary>Answer</summary>
They measure user-perceived success rates across endpoints and AZs, catching partial network/routing failures that server-side health checks can miss.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Blog intro bullets | Four lessons: predictability, traffic-based partitioning, continuous verification, operational discipline | 📰 plain English; TL;DR; §5 |
| Terminology | Table, item, attributes, primary key, partition, node | 📰 plain English; Keywords; §1.1 |
| Replication | 3 copies across AZs; replication group; leader serves strong reads | 📰 plain English; Keywords; §4-§5.6 |
| Architecture figure | Router, partition metadata system, storage nodes in AZs | §3 diagram; §4 flow; §5.1 |
| Predictability lesson | Avoid bimodality; provision for unexpected | 📰 plain English; §1.4; §6.2 |
| Router cache design | Download entire table routing metadata; cache hit ~99.75% | 📰 plain English; §1.4; §6.2 |
| Miss storm risk | Metadata table scales 0.25% → 100%; cascading failures | 📰 plain English; §1.4; §6.2 |
| MemDS introduced | In-memory datastore; compressed; replicated; horizontal scaling | 📰 plain English; Keywords; §5.1 |
| Async refresh cache | Cache hits still async call MemDS to keep constant backend traffic | 📰 plain English; §4.1; §5.1 |
| Partitioning lesson | Partitions central; split to scale | 📰 plain English; §2; §5.3 |
| Provisioned throughput | RCUs/WCUs; partitions assigned by space/compute | 📰 plain English; Keywords; §5.2 |
| Hot partitions | Skew hits subset of items | 📰 plain English; §1.1; §5.3 |
| Throughput dilution | Splits lead to low allocated capacity per child | 📰 plain English; §5.2 |
| Bursting | Absorb temporal spikes; unused capacity on node | 📰 plain English; §5.2; §5.2 diagram |
| Adaptive capacity | Reactive repartitioning; limitations | 📰 plain English; §5.2 |
| GAC | Token buckets; routers refill every few seconds; partition buckets too | 📰 plain English; Keywords; §5.2; §6.4 |
| Continuous verification lesson | WAL + archive; scrub detects bit rot | 📰 plain English; §1.7; §5.4-§5.5 |
| WAL details | WAL on 3 replicas; archive to S3 (11 nines); unarchived few hundred MB | 📰 plain English; §5.4 |
| Healing times | Copy B-tree minutes; log replica seconds | 📰 plain English; §5.6; §8 |
| Scrub definition | Compare 3 copies + offline reference from archived WAL | 📰 plain English; §5.5 |
| Availability lesson | Power-off tests; measurable availability; CFAs; canaries | 📰 plain English; §5.7; §8 |
| Availability targets | 99.999 global, 99.99 regional | 📰 plain English; §6.1 |
| Client-side measurement | Internal services + canary apps from every AZ and endpoint | 📰 plain English; §5.7 |
| Write vs read availability | Writes need leader + quorum; leader election on failure | 📰 plain English; §5.6 |
| Paxos confidence | Formally provable; millions of Paxos groups | 📰 plain English; Keywords; §5.6 |
| Related paper abstract | Prime Day 66h, trillions calls, 89.2M rps, single-digit ms | §6.3 |
| Related paper MemDS internals | Perkle tree, floor/ceiling, push updates | §5.1 |
| Related paper GAC details | Hash ring, ephemeral state, refill, defense-in-depth | §5.2 |
| Related paper burst details | 300s burst retention, token buckets per partition/node | §5.2 |
| Related paper split for consumption | Split point chosen by observed key distribution; completes in minutes | §5.3 |
| Related paper scrub/checksums | Checksums everywhere; validate archival manifests | §5.4-§5.5 |
| Related paper formal methods | TLA+, model checking replication protocol | Keywords; §8; §11 |

## References

- Somu Perianayagam, Akshat Vig. [Lessons learned from 10 years of DynamoDB](https://www.amazon.science/blog/lessons-learned-from-10-years-of-dynamodb). Amazon Science, 2022.
- Mostafa Elhemali et al. [Amazon DynamoDB: A Scalable, Predictably Performant, and Fully Managed NoSQL Database Service](https://www.usenix.org/system/files/atc22-elhemali.pdf). USENIX ATC, 2022.
- Lambros Petrou. [Amazon DynamoDB references](https://www.lambrospetrou.com/articles/dynamodb/). 2025.
