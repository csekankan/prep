# How Discord Stores Trillions of Messages — Explained
> **Source:** [How Discord Stores Trillions of Messages](https://discord.com/blog/how-discord-stores-trillions-of-messages) · Discord · March 6, 2023
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** [Apache Cassandra Documentation — Architecture](https://cassandra.apache.org/doc/latest/cassandra/architecture/index.html), [ScyllaDB (repost) — How Discord Stores Trillions of Messages with ScyllaDB](https://www.scylladb.com/discord-scylladb-blog-video/)
> **Access notes:** The Discord page fetch missed the inline CQL schema snippet (“the CQL statement above”). The identical snippet was retrieved from the ScyllaDB repost.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced
## 📰 The blog in plain English (read this instead of the original)
📄 From the source: In 2017, Discord described how it stored **billions** of messages, after migrating from MongoDB to Cassandra for scalability, fault tolerance, and lower operational burden.
📄 From the source: By early 2022, Discord’s main messages cluster (named `cassandra-messages`) had grown to **177 Cassandra nodes** storing **trillions of messages**. Instead of “low maintenance”, it became **high toil**:
- On-call was paged frequently.
- Latency became unpredictable.
- Routine maintenance (especially compaction) became too expensive to run often enough.
📄 From the source: Discord’s message table is designed so that:
- IDs are **Snowflakes** (64-bit IDs that are chronologically sortable).
- Messages are **partitioned** by `(channel_id, bucket)`, where `bucket` is a **fixed time window**.
- Inside each partition, rows are ordered by `message_id` (descending).
📄 From the source (schema snippet):
```sql
CREATE TABLE messages (
   channel_id bigint,
   bucket int,
   message_id bigint,
   author_id bigint,
   content text,
   PRIMARY KEY ((channel_id, bucket), message_id)
) WITH CLUSTERING ORDER BY (message_id DESC);
```
📄 From the source: This partitioning has an ugly edge case. A private channel with a few friends produces far fewer messages than a huge server channel with hundreds of thousands of people. When a “big channel + bucket” gets hammered by reads, that single partition becomes a **hot partition**.
📄 From the source: Cassandra writes were not the main pain. Writes are append-heavy and flow through:
- a **commit log** (durability log), then
- a **memtable** (in-memory structure), which
- eventually flushes to disk as **SSTables**.
📄 From the source: Reads were the real cost. Reads must consult the memtable and potentially **multiple SSTables** on disk (and as SSTables pile up, read cost rises). When a partition gets hot, Cassandra will accept **unbounded concurrency** and try to keep up; instead, latency grows, queues grow, and the node falls behind.
📄 From the source: Worse, hot partitions could spill into broader user impact:
- Discord used **quorum** for reads and writes (a consistency level where multiple replicas must respond).
- If the replicas that own the hot partition slow down, many other queries involving those replicas get slower too.
📄 From the source: Maintenance compounded the pain. Discord often fell behind on **compactions** (background work that merges SSTables so reads get cheaper). When compaction fell behind:
- reads got more expensive, and
- latency cascaded further because nodes tried to compact while also serving traffic.
📄 From the source: Discord developed an operational routine they nicknamed the **“gossip dance”**:
- take a node out of rotation (stop serving traffic),
- let it compact,
- bring it back so it can receive **hints** (hinted handoff),
- repeat until compaction backlogs were cleared.
📄 From the source: Cassandra being JVM-based also hurt. Discord spent significant time tuning the JVM heap and garbage collector because **GC pauses** caused latency spikes. In bad cases, operators had to manually reboot and nurse nodes back to health.
📄 From the source: Discord had multiple Cassandra clusters, not just messages, and saw similar problems. They had long been intrigued by **ScyllaDB**, which is Cassandra-compatible but written in C++ and uses a **shard-per-core** architecture for stronger workload isolation.
📄 From the source: Discord experimented with ScyllaDB, saw improvements, and by 2020 had migrated every Cassandra-based database to ScyllaDB except the biggest and hardest one: the messages cluster.
📄 From the source: Why did messages lag behind? Mainly:
- it was enormous (trillions of rows, ~200 nodes), so migration risk/effort was high, and
- they wanted more production experience with ScyllaDB before moving the crown jewel.
📄 From the source: They also needed one ScyllaDB feature improved first: **reverse queries**. Discord needed to scan rows “in the opposite direction” of the table’s clustering order in some cases (example given: scanning messages in ascending order). Early tests showed reverse query performance wasn’t sufficient. The ScyllaDB team prioritized and implemented performant reverse queries, removing the last database blocker.
📄 From the source: Discord also believed that swapping databases alone wouldn’t solve everything. Hot partitions and overload can happen anywhere, so they invested in a layer **upstream** of the database to protect it.
📄 From the source: They built **data services**: thin intermediary services between their API monolith and their database clusters:
- One **gRPC endpoint per database query**.
- Intentionally **no business logic**.
- Implemented in **Rust** (fast + safe concurrency) using the **Tokio** async ecosystem and Cassandra/ScyllaDB drivers.
📄 From the source: The killer feature of data services is **request coalescing**:
- If multiple users request the same row at the same time, the service performs **one** DB query.
- The first request starts a worker task.
- Later requests “subscribe” to the in-flight task and receive the same result.
📄 From the source: Data services are made more effective via **consistent hash-based routing**:
- Each data-service call includes a routing key.
- For messages, the routing key is `channel_id`.
- All requests for the same `channel_id` land on the same data-service instance, increasing the chance of coalescing and smoothing bursts.
📄 From the source: With data services + routing, Discord could dramatically reduce DB traffic spikes from events like a big `@everyone` announcement. This bought them time: Cassandra got hit less often, and they could prepare the ScyllaDB migration more safely.
📄 From the source: Migration requirements were clear:
- migrate **trillions** of messages,
- with **no downtime**,
- and quickly (because they were still firefighting Cassandra).
📄 From the source: They provisioned a fresh ScyllaDB cluster using a “**super-disk storage topology**”:
- Use **local SSDs** for speed.
- Use **RAID mirroring** to a **persistent disk** for durability.
This aims to combine fast attached storage with the safety of persistent storage.
📄 From the source: Their first migration plan was time-sliced:
- Dual-write new messages to Cassandra and ScyllaDB starting at a cutover time.
- Backfill older (“historical”) data behind that point.
📄 From the source: They tried ScyllaDB’s Spark-based migrator, tuned it, and got an estimated time-to-completion of **three months**. Too slow.
📄 From the source: Discord realized they already had a fast Rust “data service library” and extended it for large-scale migration:
- Read token ranges from a database,
- checkpoint progress locally in **SQLite**,
- “firehose” data into ScyllaDB.
📄 From the source: The Rust migrator improved the estimate to **nine days**. That was fast enough to ditch the complicated time-sliced plan and just migrate everything and “flip the switch”.
📄 From the source: The Rust migrator ran at up to **3.2 million messages per second**.
📄 From the source: Near the end it got stuck at **99.9999%** because the last token ranges contained **gigantic ranges of tombstones** that were never compacted away in Cassandra. Their migrator timed out reading them.
📄 From the source: They compacted that token range in Cassandra, and seconds later the migration finished.
📄 From the source: They validated correctness automatically by sending a small percentage of reads to **both** databases and comparing results.
📄 From the source: In May 2022 they cut over: ScyllaDB became the primary. They celebrated.
📄 From the source: Several months later ScyllaDB was “quiet and well-behaved”:
- They reduced from **177 Cassandra nodes** to **72 ScyllaDB nodes**.
- Each ScyllaDB node had **9 TB** disk, up from **~4 TB** average per Cassandra node.
- Tail latency improved:
  - Historical fetch p99: Cassandra **40–125 ms**, ScyllaDB **15 ms**
  - Insert p99: Cassandra **5–70 ms**, ScyllaDB **steady 5 ms**
📄 From the source: With renewed confidence, they unlocked new product use cases.
📄 From the source: At the end of 2022 during the World Cup final, message send traffic spiked visibly in graphs. Despite “way up” traffic, Discord’s message platform (data services + ScyllaDB) “wasn’t breaking a sweat.”

## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| Discord | A large real-time communication platform whose “messages” workload is a huge, append-heavy dataset with bursty reads. |
| Message | A row in the messages table keyed by channel and time bucket, storing content and metadata. |
| Cassandra | Apache Cassandra, a distributed wide-column database using LSM-tree-style storage with SSTables and compaction. |
| ScyllaDB | A Cassandra-compatible database written in C++ with a shard-per-core design, used by Discord as the replacement for Cassandra. |
| `cassandra-messages` | Discord’s main messages database cluster name (historically Cassandra, later migrated). |
| CQL | Cassandra Query Language, SQL-like language used to define tables and query Cassandra/ScyllaDB. |
| Partition key | The key that determines which nodes hold a row/partition; here the compound `(channel_id, bucket)`. |
| Clustering key | The key that orders rows within a partition; here `message_id` with descending clustering order. |
| Bucket | A fixed time window grouping messages to bound partition sizes; computed from time/Snowflake ID. |
| Channel | A conversation stream; the dominant access key for reading/writing messages. |
| Snowflake ID | A 64-bit ID that encodes time so IDs sort chronologically (Discord uses these for all IDs). |
| Replication factor (RF) | Number of replicas stored for each partition; the blog examples use 3 replicas. |
| Quorum consistency | Reads/writes that require responses from a majority of replicas, trading latency for stronger consistency. |
| Hot partition | A single partition receiving disproportionate read traffic, causing overload and latency cascades. |
| Commit log | Append-only durability log for writes; Cassandra writes hit the commit log before being acknowledged. |
| Memtable | In-memory write buffer; later flushed to disk as SSTables. |
| SSTable | Sorted String Table, immutable on-disk file storing flushed data; multiple SSTables must be consulted during reads. |
| Read amplification | A read needing multiple disk structures (memtable + many SSTables), increasing latency/cost. |
| Compaction | Background process that merges SSTables, removes overwritten/deleted data, and reduces read amplification. |
| Compaction backlog | Compactions falling behind, increasing SSTable counts and read cost, further stressing nodes. |
| Tombstone | A marker representing a deletion/overwrite; must be compacted away after a grace period. |
| Hinted handoff (hints) | Mechanism where a node temporarily stores writes intended for an unavailable replica and replays later. |
| Gossip | Cluster membership/state exchange protocol used by Cassandra; also part of Discord’s “gossip dance” ops routine. |
| “Gossip dance” | Discord’s ops pattern of removing nodes to compact, re-adding to catch up on hints, repeating until healthy. |
| JVM / garbage collection (GC) | Cassandra runs on the JVM; GC pauses can cause latency spikes, increasing operational toil. |
| Tail latency / p99 | The 99th percentile latency; Discord reports p99 improvements after migration. |
| Workload isolation | Preventing one hot workload from starving other work; ScyllaDB’s shard-per-core promises stronger isolation. |
| Shard-per-core | ScyllaDB design where each CPU core runs an independent shard with its own memory/queues, reducing global contention. |
| Reverse query | Querying rows in the opposite direction of clustering order; historically a performance weak spot Discord needed fixed. |
| API monolith | Discord’s main application server layer that implements business logic and calls storage layers. |
| Data services | Discord’s thin Rust microservices between the monolith and DB, with one RPC per DB query and no business logic. |
| gRPC | RPC framework used by data services to expose DB queries to the monolith. |
| Rust | Language used for data services and the custom migrator, valued for safety and concurrency. |
| Tokio | Rust async runtime used to implement high-concurrency I/O in data services. |
| Request coalescing | Combining many identical in-flight reads into one DB request, then fanning out the result. |
| Consistent hashing | Routing technique used so requests for the same key go to the same service instance, improving cache/coalescing. |
| Routing key | The value used for consistent-hash routing; for messages, `channel_id`. |
| Dual-write | Writing new data to both old (Cassandra) and new (ScyllaDB) systems during migration. |
| Spark migrator | ScyllaDB’s Spark-based migration tooling; Discord found it too slow for their needs. |
| Token range | A contiguous range in the partitioner token space; used to divide the dataset for parallel migration. |
| SQLite checkpoint | Local lightweight database used by the Rust migrator to persist progress across crashes/restarts. |
| “Firehose” | Rapidly streaming data from Cassandra to ScyllaDB in bulk. |
| Local SSD | Fast directly-attached storage used to improve read/write latency and throughput. |
| RAID mirror | Redundant disk configuration; Discord used mirroring to a persistent disk to improve durability. |
| Persistent disk | More durable network/remote or managed disk used as a durability target in their “super-disk” design. |
## TL;DR (5 bullets max)
- **Discord’s Cassandra messages cluster hit high toil at “trillions of rows” scale** due to hot partitions, compaction backlogs, quorum-induced latency blast radius, and JVM GC pauses.
- **They mitigated hot-read spikes before changing databases** by building Rust “data services” with request coalescing + consistent-hash routing by `channel_id`.
- **They migrated to ScyllaDB with no downtime** using dual-writes, a custom Rust token-range migrator (up to **3.2M msgs/s**), and online read-compare validation.
- **The “last 0.0001%” was tombstones**: un-compacted tombstone-heavy ranges caused timeouts until they compacted that range in Cassandra.
- **After cutover: 177 → 72 nodes, 9TB/node, and big p99 wins** (historical fetch p99 **40–125ms → 15ms**, insert p99 **5–70ms → 5ms**).

## 1. Prerequisites — concepts you need first
### 1.1 Partitions, hot partitions, and “blast radius”
**What it is:** In Cassandra/Scylla, a **partition** is a group of rows that share the same partition key. A **hot partition** is one partition getting far more traffic than others.
**Why it matters here:** Discord partitions by `(channel_id, bucket)`. A huge public channel in an active time bucket can concentrate reads into one partition and overload the replicas that own it.
**How it works (tiny example):**
- Suppose RF=3. Partition `((channel=42, bucket=9001))` lives on replicas A, B, C.
- A big `@everyone` ping causes 30,000 clients to load “last 50 messages” at once.
- If those requests hit A/B/C with high concurrency, queueing and disk reads spike, and **all other partitions on A/B/C** may slow too (that’s the blast radius).
### 1.2 LSM-tree storage: why writes are cheap and reads are “variable”
**What it is:** Cassandra/Scylla use an LSM-tree-like design: writes go to an in-memory structure and get flushed to immutable files; reads may need to consult many files.
**Why it matters here:** Discord’s pain was read tail latency and compaction backlog—both are tightly tied to read amplification in LSM systems.
**How it works (tiny example):**
- You write key `k` three times over an hour. Each write may land in a different SSTable after flushes.
- A read for `k` may need to check memtable + SSTable1 + SSTable2 + SSTable3 to find the newest version.
- Compaction later merges those SSTables so the read becomes “memtable + one SSTable”.
### 1.3 Quorum consistency: \(N, R, W\) in one minute
**What it is:** With replication factor \(N\), a write waits for \(W\) replicas and a read waits for \(R\) replicas. “Quorum” typically means \(R = W = \lfloor N/2 \rfloor + 1\).
**Why it matters here:** Discord used quorum for both reads and writes. When one replica is slow, quorum can cause requests to wait for a majority, expanding the impact of a single hot partition or slow node.
**How it works (tiny example):**
- \(N=3\) (replicas A, B, C). Quorum means \(R=W=2\).
- If A is overloaded by a hot partition, a read must still get **2** responses. Many reads will wait on B+C (fine) but others may pick A+B and stall until timeouts/retries kick in.
### 1.4 Tombstones and compaction: “deleted data still costs”
**What it is:** In LSM stores, deletes are written as **tombstones** (markers). Tombstones persist until compaction can safely drop them.
**Why it matters here:** Discord’s migration got stuck at 99.9999% because “last token ranges” were dominated by tombstones that were never compacted away—reads timed out traversing them.
**How it works (tiny example):**
- You delete 10M rows in a partition. Cassandra writes 10M tombstones.
- Until compaction merges SSTables and drops tombstones (after a safety/grace window), reading ranges may require scanning many tombstones—slow and timeout-prone.
### 1.5 Snowflake IDs and “time bucketing”
**What it is:** A Snowflake-like ID encodes time in high bits, so sorting by ID sorts by time. A “bucket” groups messages into fixed windows (Discord uses a “static time window”).
**Why it matters here:** Discord can compute `bucket` and order by `message_id` without storing separate timestamps or secondary indexes, and can keep partitions bounded.
**How it works (tiny example):**
- Let `bucket = floor(timestamp_ms / (10 days))` (💭 example; Discord says static window, and 10 days is common in writeups).
- A message with `message_id = snowflake(timestamp=2026-11-29T10:00Z, …)` lands in the bucket for that 10-day window.
- “Fetch recent messages” becomes: query partition `(channel_id, bucket)` and take the first N rows in clustering order (DESC).
### 1.6 Request coalescing: turning 10,000 identical reads into 1
**What it is:** If many clients request the same row/partition range at the same time, you run the DB query once and share the result among all requesters.
**Why it matters here:** This is Discord’s key upstream protection against bursty read spikes that would otherwise hot-spot a partition.
**How it works (tiny example):**
- Data service receives requests `get_messages(channel=42, bucket=9001, limit=50)`.
- First request creates an “in-flight” entry keyed by `(42,9001,50)`.
- Next 9,999 requests subscribe to the same future/promise.
- DB is hit once; 10,000 responses return.
### 1.7 Consistent-hash routing: making coalescing actually work
**What it is:** A routing layer maps a key (like `channel_id`) to a stable service instance; adding/removing instances only moves a fraction of keys.
**Why it matters here:** If requests for the same channel are spread randomly across data-service instances, coalescing effectiveness collapses. Routing all channel traffic to one instance increases the chance requests overlap in time.
**How it works (tiny example):**
- You have 100 instances. Hash ring routes `channel_id=42` to instance #17.
- All monolith calls for channel 42 go to #17, so in-flight coalescing state stays local and effective.
## 2. The problem
📄 From the source: Discord’s original goal in moving to Cassandra was to get a database that scaled, tolerated failures, and remained relatively low maintenance as the dataset grew.
📄 From the source: The reality by 2022 was the opposite for the messages cluster:
- **Scale**: 12 nodes in 2017 → **177 nodes** with **trillions** of messages by early 2022.
- **Unpredictable latency**: hot partitions caused node overload and wide latency impact.
- **Operational toil**: compaction backlogs, “gossip dance”, and heavy JVM tuning just to keep the system stable.
📄 From the source: The most important underlying forces were:
- **Skewed access patterns**: different channels produce and attract vastly different traffic.
- **LSM read amplification**: reads become expensive as SSTables accumulate.
- **Quorum blast radius**: quorum consistency can turn a single slow replica into end-user-visible latency spikes.
- **Maintenance interference**: compaction and GC pauses compete with foreground read/write traffic.
📄 From the source: Discord needed a design that:
- reduced hot partition impact,
- reduced maintenance-induced outages/paging,
- improved tail latency,
- and could be migrated to with **no downtime**.
## 3. The solution at a glance
```mermaid
flowchart LR
  U["Clients (mobile/desktop/web)"] -->|HTTPS| M["API monolith"]
  M -->|"gRPC: messages queries"| DS["Rust data services"]
  DS -->|CQL read/write| CASS["Cassandra (old)"]
  DS -->|CQL read/write| SCY["ScyllaDB (new)"]
  subgraph DSBOX["Data service instance"]
    COAL["In-flight map\n(request coalescing)"]
    COAL --- TOK["Tokio tasks\n(worker per unique query)"]
  end
  ROUTE["Consistent-hash router\n(key = channel_id)"] --> DS
  M --> ROUTE
  MIG["Rust migrator\n(token ranges + SQLite checkpoints)"]
  CASS -->|scan ranges| MIG
  MIG -->|bulk write| SCY
  OBS["Metrics + tracing\n(p99, compaction, tombstones)"] --- DS
  OBS --- CASS
  OBS --- SCY
```
📄 From the source: Discord’s solution had two major pieces:
- **Shield the database** with Rust “data services” that coalesce identical requests and route by `channel_id` to improve coalescing.
- **Move to ScyllaDB** (Cassandra-compatible but C++ and shard-per-core) with a no-downtime migration: dual writes, fast Rust backfill by token ranges, and online validation via read-compare.
## 4. How it works — step by step
We’ll use one running example end-to-end.
💭 Assumption / hypothetical (example data): Channel `C=4242` is a huge server channel. The current bucket is `B=9011` (a 10-day-ish window). A new message has `message_id=771234567890123456` (Snowflake-like).
### 4.1 Writes (sending a message)
1. Client sends “post message” to the API monolith.
2. Monolith calls the messages data service: `InsertMessage(channel_id=C, bucket=B, message_id=..., author_id=..., content=...)`.
3. Data service writes to Cassandra and/or ScyllaDB depending on migration state:
   - During dual-write: write to both.
   - After cutover: write only to ScyllaDB.
4. DB acks at quorum (📄 from the source: Discord used quorum), then monolith returns success to the client.
### 4.2 Reads (opening the channel to load the last 50 messages)
1. Client opens channel `C`.
2. Monolith calls: `GetRecentMessages(channel_id=C, bucket=B, limit=50)`.
3. Router sends the RPC to the data-service instance assigned to `channel_id=C` (consistent-hash routing).
4. Data service checks an “in-flight” map keyed by the query parameters.
   - If missing: create a worker task to query the DB.
   - If present: subscribe to the existing worker task (request coalescing).
5. Worker task issues a CQL query like “select the latest 50 rows from partition `(C,B)` ordered by `message_id DESC`”.
6. Result is returned to all subscribers.
### 4.3 Step-by-step sequence diagram (read coalescing)
```mermaid
sequenceDiagram
  participant CliA as Client A
  participant CliB as Client B
  participant Mon as API monolith
  participant Rou as Router
  participant Svc as Rust data service
  participant DB as ScyllaDB
  CliA->>Mon: Open channel C, load recent
  Mon->>Rou: Route key = channel_id C
  Rou->>Svc: GetRecentMessages(C,B,50)
  Svc->>Svc: Check in-flight map, miss
  Svc->>DB: SELECT ... WHERE channel_id=C AND bucket=B LIMIT 50
  CliB->>Mon: Open channel C, load recent
  Mon->>Rou: Route key = channel_id C
  Rou->>Svc: GetRecentMessages(C,B,50)
  Svc->>Svc: Check in-flight map, hit
  Svc->>Svc: Subscribe to worker task
  DB-->>Svc: Rows (50 messages)
  Svc-->>Rou: Response payload
  Rou-->>Mon: Response payload
  Mon-->>CliA: Render messages
  Mon-->>CliB: Render messages
```
### 4.4 Migration (token-range firehose)
📄 From the source: Discord’s custom Rust migrator did:
1. Read “token ranges” to migrate.
2. Checkpoint progress locally via SQLite.
3. Stream the data into ScyllaDB as fast as possible.
💭 Assumption / hypothetical (shape of the loop):
- A “range task” might be `(token_start, token_end)`.
- The migrator reads partitions whose token falls in that range from Cassandra, then writes the same rows into ScyllaDB.
- After finishing, it records `(token_start, token_end, done=true)` in SQLite so a crash/restart can resume.
## 5. Deep dive — internals
### 5.1 Data model: why `(channel_id, bucket)` is a big deal
In simple terms: Discord chose a schema that makes “fetch recent messages in a channel” fast and naturally ordered, but it concentrates load when a channel is extremely popular.
📄 From the source: Minimal schema:
```sql
PRIMARY KEY ((channel_id, bucket), message_id)
WITH CLUSTERING ORDER BY (message_id DESC)
```
🧠 Engineering knowledge: This is a classic Cassandra modeling trick:
- **Partition key**: `(channel_id, bucket)` keeps related rows colocated for efficient range reads.
- **Clustering key**: `message_id DESC` means “latest messages first” without a secondary index.
Worked example (bounded partitions):
- Without `bucket`, the partition would be all messages ever sent in a channel. For a channel that lasts years, that partition becomes enormous and slow to read/repair/compact.
- With a time window bucket, each partition is limited to “messages in this channel during this time slice”, which bounds size and improves compaction behavior.
Visual sketch:
```text
Partition key: (channel_id=4242, bucket=9011)
  message_id (DESC)  author_id  content
  77123...999        12         "goal!!!"
  77123...998        34         "no way"
  ...
```
### 5.2 Cassandra/Scylla write path: why it usually scales nicely
In simple terms: writes are append-heavy and mostly sequential I/O, so the database can ingest huge write rates—until other background work (compaction) steals the same resources.
📄 From the source: Cassandra writes go to commit log + memtable, then memtables flush to disk as SSTables.
🧠 Engineering knowledge (simplified write flow):
1. Append the mutation to the **commit log** (sequential write for durability).
2. Apply it to the **memtable** (in-memory structure).
3. When memtable fills, flush it to an immutable **SSTable** on disk.
4. Later, **compaction** merges SSTables and discards obsolete data.
One small diagram:
```mermaid
flowchart TD
  W["Write (mutation)"] --> CL["Commit log (append)"]
  W --> MT["Memtable (RAM)"]
  MT -->|flush| SS["SSTable (disk)"]
  SS -->|compaction merges| SS2["Fewer SSTables\n(lower read amp)"]
```
### 5.3 Read path and read amplification: where tail latency comes from
In simple terms: reading “one logical row” can require checking many physical files, and the number of files grows when compaction falls behind.
📄 From the source: Reads need to query the memtable and potentially multiple SSTables.
🧠 Engineering knowledge: A typical read does:
- Determine which replica nodes own the partition.
- On each replica: consult memtable + SSTables to find the latest versions of requested clustering rows.
- Merge results and reconcile based on timestamps/versioning.
Worked example (why “more SSTables” hurts):
- If a partition’s rows are spread across 30 SSTables, a range read may touch metadata/index structures for many SSTables and perform more random I/O.
- Even with optimizations (indexes, Bloom filters), the overhead adds up and is highly variable, producing p99/p999 spikes.
### 5.4 Hot partitions + quorum = latency cascades
In simple terms: a popular partition makes a few nodes very busy; quorum forces many requests to wait for multiple busy nodes, spreading user impact.
📄 From the source: Hot partitions increased latency on a node as it fell further behind, and quorum reads/writes caused broader impact across queries to the affected replicas.
🧠 Engineering knowledge: “Unbounded concurrency” is especially dangerous in async/high-connection systems:
- As concurrency increases, per-request latency rises (queueing).
- Rising latency increases the number of in-flight requests (Little’s law: \(L = \lambda W\)).
- More in-flight requests increase memory usage and scheduling overhead, making latency worse (positive feedback loop).
💭 Assumption / hypothetical (numbers to make it concrete):
- A node can serve 10k reads/sec at 10ms p50.
- A hot partition spike pushes it to 50k concurrent reads; p99 jumps to 500ms.
- With quorum, clients retry/time out and send more reads, making the spike longer and wider.
One “latency cascade” sketch:
```text
Hot channel partition
  -> replicas A/B/C overloaded
  -> p99 rises, timeouts/retries begin
  -> retries increase concurrency
  -> more queueing + more timeouts (feedback loop)
  -> other partitions on A/B/C get slower too (blast radius)
```
💭 Assumption / hypothetical (Little’s law in one table, \(L = \lambda W\)):
| Load (\(\lambda\)) | Latency (\(W\)) | In-flight (\(L\)) |
|---:|---:|---:|
| 10k req/s | 10 ms | 100 |
| 10k req/s | 100 ms | 1,000 |
| 10k req/s | 500 ms | 5,000 |
### 5.5 Compaction backlogs: why “maintenance” becomes production traffic
In simple terms: compaction is required for good read performance, but it competes with real traffic for CPU and disk, so falling behind creates a vicious cycle.
📄 From the source: Discord often fell behind on compactions, reads became more expensive, and latency cascaded as nodes tried to compact.
🧠 Engineering knowledge: Compaction costs:
- **I/O bandwidth** (read old SSTables, write new SSTables),
- **CPU** (merge/sort),
- **disk space** temporarily (old + new exist at once),
- and increases pressure on caches.
When compaction falls behind:
- SSTable count rises → read amplification rises.
- Read amplification raises latency → more concurrency → more pressure.
- Operators reduce compaction to keep latency down → compaction backlog worsens.
Vicious-cycle diagram:
```mermaid
flowchart LR
  SST["More SSTables"] --> RA["Higher read amplification"]
  RA --> LAT["Higher p99 latency"]
  LAT --> INFL["More in-flight requests"]
  INFL --> RES["More CPU + disk pressure"]
  RES --> COMP["Less compaction progress"]
  COMP --> SST
```
### 5.6 Tombstones: why “the last 0.0001%” can dominate time
In simple terms: tombstones are necessary for correctness in an eventually-consistent replicated LSM system, but tombstone-heavy ranges can be extremely expensive to scan.
📄 From the source: The migrator timed out reading last token ranges due to gigantic ranges of tombstones never compacted away; compacting that token range fixed it.
🧠 Engineering knowledge (why tombstones persist):
- Replicas may be down temporarily; deletes must remain long enough for all replicas to learn about them.
- Compaction can only drop tombstones after a grace period and when it is safe relative to replica repair semantics.
Tiny worked example:
- Partition has 1M live rows + 50M tombstones due to heavy churn.
- A range scan that must examine clustering keys may step through tombstone markers to prove “no live row here”.
- If tombstones span many SSTables, the scan cost grows multiplicatively.
### 5.7 JVM GC and why “written in C++” mattered
In simple terms: Cassandra’s JVM garbage collector can pause the process, which looks like random latency spikes and sometimes “node wedged” behavior, creating on-call pain.
📄 From the source: Discord had GC pauses severe enough that operators sometimes manually rebooted/babysat nodes.
🧠 Engineering knowledge: GC problems become acute when:
- there’s high allocation rate (many concurrent requests),
- large heap sizes (more work per GC),
- and latency-sensitive workloads (p99 matters).
Important nuance: C++ doesn’t magically remove memory problems; it shifts them (fragmentation, leaks, allocator contention). But removing stop-the-world GC pauses can reduce one major latency source.
Visualizing a GC pause as a latency spike:
```text
time  ------------------------------------------------------------>
work  req req req req req |--- stop-the-world GC (250ms) ---| req req
queue             small   |             huge                | draining
```
💭 Assumption / hypothetical (why a 250ms pause can explode in-flight work):
- If the node is receiving 10k req/s and stops for 250ms, it “misses” ~2,500 requests worth of work.
- Those requests either queue (higher latency) or time out and retry (more load), extending the tail.
### 5.8 ScyllaDB’s shard-per-core and “workload isolation”
In simple terms: ScyllaDB tries to avoid global bottlenecks by running one independent “shard” per CPU core, each with its own queues and memory, so a hotspot is less likely to stall unrelated work.
📄 From the source: Discord was attracted to ScyllaDB’s stronger workload isolation via shard-per-core architecture and GC-free operation (C++).
🧠 Engineering knowledge (high-level picture):
- Each core handles a subset of partitions (by token ranges).
- Requests are routed to the owning shard, reducing lock contention.
- Backpressure can be applied per shard/queue, preventing one shard from consuming all resources.
Sketch:
```text
Node
  Core 0 -> Shard 0 -> tokens [0..T0)
  Core 1 -> Shard 1 -> tokens [T0..T1)
  ...
  Core N -> Shard N -> tokens [TN-1..TN)
```
### 5.9 Reverse queries: why “opposite order” can be hard
In simple terms: if your storage layout is optimized for descending scans, ascending scans can become expensive unless the engine has specific support.
📄 From the source: Discord found reverse query performance insufficient; ScyllaDB implemented performant reverse queries, unblocking migration.
🧠 Engineering knowledge (why it’s tricky):
- SSTables store data in sorted order, but range reads benefit from forward iteration and predictable access.
- Reverse scans may need different index traversal patterns and can cause more random I/O or less effective caching.
- If the engine must “seek backwards” repeatedly across SSTables, tail latency can spike.
Worked example (why “reverse” changes access patterns):
Assume the partition is clustered by `message_id DESC`:
| Stored order (DESC) | Meaning |
|---|---|
| 105 | newest |
| 104 |  |
| 103 |  |
| 102 |  |
| 101 | oldest |
- A “newest-first” scan reads 105 → 104 → 103 (forward through the stored order).
- An “oldest-first” scan needs 101 → 102 → 103, which is the reverse direction, often requiring different index traversal and prefetch behavior.
### 5.10 Data services: “one RPC per query” as an intentional architecture
In simple terms: Discord built a small, boring layer that turns “DB access” into a controlled API surface where they can add performance controls (coalescing, routing) without mixing in product logic.
📄 From the source: Data services sit between the API monolith and DB clusters, are Rust-based, and intentionally contain no business logic.
Why this is powerful (🧠 engineering knowledge):
- **Centralized performance policies**: coalescing, concurrency limits, timeouts, retries, tracing.
- **Smaller blast radius**: DB driver settings live in one place; app teams call gRPC.
- **Easier migrations**: switch backing DB behind the service while preserving a stable API.
“One RPC per query” flow:
```mermaid
flowchart LR
  Mon["API monolith\n(business logic)"] -->|"gRPC: GetRecentMessages"| Svc["Data service\n(no business logic)"]
  Svc -->|"CQL query"| DB["Cassandra/ScyllaDB"]
  Svc -->|"coalesce + timeouts + tracing"| Svc
```
### 5.11 Request coalescing internals: a concrete pattern
In simple terms: keep a map of “queries in progress”, so identical requests can share the same future.
📄 From the source: First request spins up a worker task; later requests subscribe; one DB query serves many callers.
🧠 Engineering knowledge (typical implementation shape in async Rust-like systems):
- Key: normalized query parameters (channel, bucket, page size, cursor).
- Value: a shared handle (broadcast channel or shared future).
- Lifecycle: insert on first request, remove when complete (success or failure).
Worked example (pseudo-logic, language-agnostic):
```text
if inflight.contains(key):
  return inflight[key].subscribe()
else:
  handle = spawn_worker_query(key)
  inflight[key] = handle
  return handle.subscribe()
```
Operational caution (🧠 engineering knowledge):
- Ensure failures propagate correctly (so subscribers don’t hang).
- Bound memory: evict long-running entries; cap subscribers.
- Ensure coalescing key is not too broad (avoid returning wrong data) and not too narrow (miss coalescing).
### 5.12 Consistent hash routing: why “channel_id” is a good routing key
In simple terms: to coalesce effectively, all requests for a given channel must land on the same instance, otherwise in-flight state fragments.
📄 From the source: Discord routes by channel ID so all requests for the same channel go to the same data-service instance.
🧠 Engineering knowledge: Channel ID works well because:
- It matches partitioning and locality in the DB schema.
- It maps to user experience (people read the same hot channels simultaneously).
- It keeps coalescing state aligned with the hottest access patterns.
Consistent-hash intuition (ASCII ring):
```text
hash ring (service instances)
  [S1]----[S2]----[S3]
    \              /
     \            /
      ----[S4]----
channel_id=4242 hashes to a point between S2 and S3
=> route to the next clockwise node, say S3
```
### 5.13 “Super-disk storage topology”: what it implies operationally
In simple terms: Discord tried to combine local SSD speed with persistent-disk durability by mirroring.
📄 From the source: Local SSDs for speed, RAID mirror to persistent disk for durability.
🧠 Engineering knowledge: This kind of design raises questions you must answer:
- What fails when the node dies (local SSD lost) vs when persistent disk fails?
- How do you rebuild a node: from persistent mirror, from replicas, or both?
- What are the write amplification and throughput impacts of mirroring?
The key architectural idea remains: **use fast media for the “hot” path**, and keep an independent durable copy for recovery.
💭 Assumption / hypothetical (failure-mode table you should reason through):
| What fails? | Local SSD copy | Persistent mirror | What you likely do |
|---|---|---|---|
| Node power loss | lost | intact | reattach mirror or rebuild from replicas |
| Local SSD dies | lost | intact | rebuild local from mirror, then rejoin |
| Persistent disk dies | intact | lost | rely on replicas, recreate mirror |
| Silent corruption | unknown | unknown | detect via checksums + replica repair |
Simple topology sketch:
```text
Scylla node
  local SSD (fast)
    mirrored via RAID
  persistent disk (durable)
```
### 5.14 The Rust migrator: token ranges + checkpoints = resumable bulk copy
In simple terms: Discord avoided a slow generic tool by writing a very direct, resumable, parallel bulk copier.
📄 From the source: Reads token ranges from a database, checkpoints locally via SQLite, and firehoses into ScyllaDB. Achieved up to 3.2M messages/sec and reduced estimate to 9 days.
🧠 Engineering knowledge: Why token ranges are the right unit:
- Token ranges partition the keyspace roughly evenly (depending on partitioner and data distribution).
- They allow parallel work without overlap.
- They map naturally onto which nodes own which ranges.
🧠 Engineering knowledge: Why checkpoints matter:
- Bulk migrations run for days.
- Machines reboot, processes crash, deployments happen.
- A local durable checkpoint prevents restarting from zero.
💭 Assumption / hypothetical (what the SQLite checkpoint might look like):
```sql
CREATE TABLE ranges (
  token_start text,
  token_end   text,
  status      text,   -- "todo" | "in_progress" | "done"
  updated_at  text
);
```
State machine sketch:
```text
todo -> in_progress -> done
  ^         |
  |         v
  +---- crashed (resume by rereading SQLite)
```
### 5.15 Online validation: “read a little from both and compare”
In simple terms: you don’t need to stop the world to validate a migration; you can continuously sample and compare results.
📄 From the source: Discord validated by sending a small percentage of reads to both databases and comparing results.
🧠 Engineering knowledge: A robust compare needs:
- Deterministic serialization (avoid comparing unstable fields).
- Normalization (ordering, whitespace) for message content.
- Handling of “known differences” (e.g., TTL expirations, slightly different timestamp semantics) explicitly, not accidentally.
Validation flow (sampled read-compare):
```mermaid
flowchart TD
  Q["Monolith issues read"] --> S["Sampler (small %)"]
  S -->|most reads| P["Primary DB"]
  S -->|sampled reads| A["Read from Cassandra"]
  S -->|sampled reads| B["Read from ScyllaDB"]
  A --> CMP["Compare normalized results"]
  B --> CMP
  CMP --> OK["match: record success metric"]
  CMP --> BAD["mismatch: alert + log diff"]
```
💭 Assumption / hypothetical (example of normalization):
```text
Cassandra: {"content":"hi  ", "author_id":7}
Scylla:    {"content":"hi",   "author_id":7}
Normalize: trim whitespace in content before compare
```
## 6. Scaling & performance math
All math here is illustrative; only numbers labeled 📄 come from the blog.

### 6.1 Migration throughput reality check
📄 From the source: peak migration speed was **3.2 million messages/second**. 📄 The estimate was **nine days**.

💭 Assumption / hypothetical (compute moved rows if sustained, just to sanity-check scale):
- \(3.2 \times 10^6\) msgs/sec × \(9\) days × \(86{,}400\) sec/day
- \(= 3.2 \times 10^6 \times 777{,}600 \approx 2.49 \times 10^{12}\) messages
That is **~2.5 trillion messages**, consistent with “trillions of messages”.
### 6.2 Node count reduction and disk sizing
📄 From the source: 177 Cassandra nodes → 72 ScyllaDB nodes.
📄 From the source: ScyllaDB nodes have 9 TB disk each; Cassandra nodes averaged ~4 TB.

💭 Assumption / hypothetical (raw disk totals, not accounting for replication/overhead):
- Cassandra raw: \(177 \times 4\text{ TB} \approx 708\text{ TB}\)
- Scylla raw: \(72 \times 9\text{ TB} = 648\text{ TB}\)
These are surprisingly close. It suggests the migration was not just “more disk”; it was **more efficient use of hardware + better performance per node**, plus possible compaction/tombstone cleanup effects.
### 6.3 Tail latency deltas (what p99 improvements imply)
📄 From the source:
- Historical fetch p99: Cassandra 40–125ms → ScyllaDB 15ms
- Insert p99: Cassandra 5–70ms → ScyllaDB steady 5ms

🧠 Engineering knowledge: Large p99 variance (like “40–125ms”) often indicates:
- periodic interference (GC pauses, compaction spikes),
- variable read amplification (SSTable counts),
- and overload episodes (hot partitions).
A steadier p99 after migration suggests improved isolation and/or less interference from those factors, helped by both Scylla internals and the upstream data-service shielding.

### 6.4 What changes at 10× and 100×
🧠 Engineering knowledge: At 10× users/messages, the first failure mode is rarely “disk full”; it’s usually:
- hot partitions getting hotter (skew increases),
- tail latency spikes from overload,
- compaction falling behind,
- and operational load (toil) exploding.
Discord’s two-layer approach scales better:
- Data services cap and shape traffic before it hits the DB.
- The DB engine change reduces “maintenance instability” (GC, compaction interference) and improves isolation.

## 7. Design decisions & alternatives
### 7.1 Why add a data-service layer instead of calling the DB directly?
| Option | Pros | Cons | When to pick |
|---|---|---|---|
| Direct DB access from monolith | Fewer moving parts | Hard to enforce uniform timeouts/coalescing/routing; driver config spread across app; migration is harder | Small org, low scale, low concurrency |
| Data services (Discord’s choice) | Central place for coalescing, routing, retries, tracing, migration switches | More services to run; must maintain RPC contracts; possible added hop latency | Large scale + bursty traffic + need to migrate/iterate storage safely |
| Sidecar library/shared client | Fewer deployables than microservices | Harder to isolate resource usage; still couples app and storage details | Moderate scale with strong platform team |

📄 From the source: Discord also leaned into Rust + Tokio for safe high concurrency and good driver support.
### 7.2 Cassandra vs ScyllaDB vs “something else”

| Choice | Why it could work | Why it might not | Fit for Discord messages |
|---|---|---|---|
| Cassandra | Proven at scale; wide ecosystem | JVM/GC issues; compaction pain; operational toil at extreme scale | 📄 Didn’t meet Discord’s “low maintenance” goal at trillion-row scale |
| ScyllaDB | Cassandra-compatible; shard-per-core isolation; no JVM GC | Different operational pitfalls; vendor/feature differences | 📄 Chosen, delivered node+latency improvements |
| DynamoDB / Bigtable (managed) | Offload ops to cloud provider | Data model/queries may not map; cost at trillions scale; vendor lock-in | Possibly viable, but migration + cost uncertainty is huge |
| Relational (Postgres/MySQL) | Strong transactions and SQL | Doesn’t scale as simply for this access pattern; sharding complexity | Poor fit for append+range reads at trillions of rows |
| Object storage + index (lakehouse style) | Cheap storage; batch analytics | Hard for low-latency interactive reads | Not suitable for “open channel, load recent” latency needs |
🧠 Engineering knowledge: Discord’s workload is a classic “time-ordered events per key” problem. Cassandra-like stores are a natural match—so the main question is operational stability and tail-latency behavior at scale.

## 8. Failure scenarios & operations
| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Hot partition spike (viral channel) | p99/p999 latency, queue depth, per-partition metrics | Slow channel loads, potential wider latency due to quorum replicas | Data services coalesce, shed load, or rate-limit; temporarily reduce quorum if safe | Coalescing + routing by channel; per-key concurrency limits; caching |
| Compaction backlog | SSTable count, compaction pending tasks, disk I/O saturation | Read amplification grows; latency becomes spiky | Temporarily remove node (Discord’s “gossip dance”); tune compaction throughput | Ensure capacity headroom; compaction strategy tuning; avoid tombstone-heavy patterns |
| GC pause / JVM pressure (Cassandra) | GC logs, stop-the-world durations, heap usage | Latency spikes, timeouts, node instability | Heap/GC tuning; restart node | Move off JVM (📄 Discord’s motivation); reduce allocation; isolate workloads |
| Tombstone-heavy range | High tombstone ratio metrics; timeouts on scans | Range reads time out (📄 blocked migration completion) | Force compaction for the range (📄 Discord compacted last range) | Monitor tombstone ratios; run repairs/compaction; avoid excessive deletes |
| Replica down / hinted handoff backlog | Node-down alerts; hints queue size | Quorum operations slow; risk of inconsistency if prolonged | Bring node back, replay hints; replace node | Capacity + failure-domain planning; proactive node health |
| Data service instance overload | CPU/mem saturation; high inflight map size | Added hop latency; coalescing may degrade | Autoscale; restart; shed | Bound inflight map; circuit breakers; routing ring health checks |
| Migrator crash mid-run | Process restarts; missing progress | Migration stalls/extends | Resume from SQLite checkpoint (📄) | Checkpointing; idempotent writes; backpressure |
| Incorrect migration (data mismatch) | Read-compare mismatches | Corrupt user data, trust loss | Roll back reads to old DB; re-migrate range | Online compare + sampling (📄); checksums; canary cutover |
## 9. Critical evaluation
Strengths:
- 📄 **Two-layer fix**: mitigate hot partitions (data services) and reduce DB engine pain (ScyllaDB).
- 📄 **No-downtime migration** with validation and an impressive throughput improvement (3 months → 9 days).
- 📄 **Measured wins**: large node reduction and big p99 improvements.
Weaknesses / hidden assumptions:
- 💭 Assumption / hypothetical: Coalescing helps most when many requests are identical. If requests vary (different cursors, filters, auth), coalescing hit rate drops.
- Data services add operational surface area (deploys, incidents, scaling) even if business-logic-free.
- ScyllaDB changes failure modes; you trade “JVM GC pain” for different performance/operational pitfalls.
Improvements to consider (🧠 engineering knowledge):
- Add explicit **per-partition concurrency limits** in data services (not just coalescing), so a single hot key can’t exhaust resources.
- Add multi-layer caching (short TTL) for extremely hot channels to reduce DB reads further.
- Make tombstone ratio a first-class SLO signal; build automation to trigger targeted compaction/repair before it blocks migrations or hurts p99.
## 10. Interview angle (Staff / Principal)
### How to present this design in an interview

Tell it as a sequence of “constraints → failure mode → mitigation → migration plan → measurable results”:
- Constraint: trillions of time-ordered messages, low-latency reads, high burstiness.
- Failure mode: hot partitions + LSM read amplification + compaction backlog + quorum blast radius + JVM GC.
- Mitigation: request coalescing + consistent-hash routing, then engine migration to ScyllaDB.
- Migration plan: dual-write, token-range backfill with checkpoints, online read-compare, cutover.
- Results: node reduction + p99 improvements + less on-call toil.
### Follow-up questions (with answers)
1) **Why did hot partitions affect the whole cluster, not just one channel?**  
<details><summary>Answer</summary>
📄 From the source: A hot partition overloads the replicas that own it. With quorum reads/writes, many unrelated queries that need those replicas also see increased latency. 🧠 Engineering knowledge: overload increases queues and reduces effective throughput for all partitions served by that node.
</details>
2) **Why is compaction so central to performance in Cassandra-like systems?**  
<details><summary>Answer</summary>
📄 From the source: reads consult multiple SSTables; compaction reduces SSTable count and makes reads cheaper. 🧠 Engineering knowledge: compaction also removes overwritten versions and tombstones and keeps read amplification bounded.
</details>
3) **How does request coalescing differ from caching?**  
<details><summary>Answer</summary>
🧠 Engineering knowledge: caching serves repeated requests over time from stored results; coalescing serves repeated requests *at the same time* by sharing one in-flight query. Coalescing avoids stale-data complexity and works even when cache hit rates are low, but only helps when concurrency overlaps.
</details>
4) **What makes token ranges a good unit of work for migration?**  
<details><summary>Answer</summary>
📄 From the source: Discord’s migrator reads token ranges and checkpoints them. 🧠 Engineering knowledge: token ranges partition the keyspace and allow parallel, resumable processing with minimal overlap.
</details>
5) **Why did tombstones block migration completion?**  
<details><summary>Answer</summary>
📄 From the source: the last token ranges contained gigantic tombstone ranges not compacted away, causing read timeouts. 🧠 Engineering knowledge: tombstones can make scans expensive because the engine must process them to determine which rows are live.
</details>
6) **If ScyllaDB is “Cassandra-compatible”, why did reverse queries matter?**  
<details><summary>Answer</summary>
📄 From the source: Discord found reverse query performance insufficient and needed it improved. 🧠 Engineering knowledge: compatibility covers APIs and semantics, but performance characteristics depend on engine internals; reverse iteration needs special optimization.
</details>
Common mistakes candidates make:
- Blaming everything on the database and ignoring upstream shaping (Discord’s biggest “new idea” is arguably data services).
- Treating p99 as an afterthought; here p99 is the product.
- Proposing “just add shards” without addressing skew (hot partitions) and maintenance interference (compaction/GC).
## 11. Key insights & reusable patterns
- **Don’t only scale the database—scale the access layer.** Put concurrency shaping, coalescing, and routing where you can iterate quickly.
- **LSM systems trade write simplicity for read variability.** If your product cares about tail latency, compaction and tombstones are first-class design concerns.
- **Migrations succeed on resumability and validation.** Token-range work units + checkpoints + continuous read-compare is a strong recipe.
- **The last fraction of a percent can dominate timelines.** Tombstones and compaction debt show up as “99.9999% stuck”.
## 12. Common misconceptions
- “Cassandra writes are free.”  
They’re usually cheaper than reads, but compaction and disk bandwidth are still finite, and write patterns can create tombstones and compaction debt.
- “If you pick quorum you’re safe from performance blast radius.”  
Quorum improves consistency properties, but it can *increase* latency sensitivity to a slow replica under load.
- “Switching databases solves hot partitions.”  
📄 From the source: Discord explicitly did upstream work because hot partitions can still happen in ScyllaDB.
- “Coalescing is the same as caching.”  
Coalescing is about deduplicating concurrent requests; caching is about serving later requests from stored results.

## 13. Revision cheat sheet
- **Schema**: `PRIMARY KEY ((channel_id, bucket), message_id)` and `CLUSTERING ORDER BY message_id DESC`
- **Root causes**: hot partitions + read amplification + compaction backlog + quorum blast radius + GC pauses
- **Mitigations**: Rust data services + request coalescing + consistent-hash routing by `channel_id`
- **Migration**: dual-write + token-range backfill + SQLite checkpoints + online read-compare
- **Gotcha**: tombstones can dominate the tail and block “last 0.0001%”
- **Outcomes**: 177→72 nodes, 9TB/node, p99 improvements (historical fetch 40–125ms→15ms, insert 5–70ms→5ms)
## 14. Self-test questions
1) Why does adding a time bucket help Cassandra partitions?  
<details><summary>Answer</summary>
It bounds partition size so a channel doesn’t become one endlessly growing partition. Smaller partitions reduce compaction/repair costs and keep range reads more predictable.
</details>
2) In an LSM system, what causes read amplification to worsen over time?  
<details><summary>Answer</summary>
More SSTables accumulate when memtables flush and compaction can’t keep up. Reads then consult more SSTables to find the newest versions and reconcile tombstones.
</details>
3) What’s the relationship between hot partitions and quorum latency?  
<details><summary>Answer</summary>
A hot partition overloads its replicas. Quorum reads/writes require responses from multiple replicas, so slow replicas can slow many requests and amplify impact beyond the hot channel.
</details>
4) What does request coalescing protect: the database, the service, or both?  
<details><summary>Answer</summary>
Both. It reduces DB query volume during bursts and reduces duplicated work inside the service by sharing one in-flight query among many callers.
</details>
5) Why do tombstones exist instead of immediately deleting data on disk?  
<details><summary>Answer</summary>
Deletes must be replicated safely in an eventually consistent system. Tombstones persist long enough for replicas to converge, and are removed later during compaction when safe.
</details>
6) Why did Discord checkpoint migration progress in SQLite?  
<details><summary>Answer</summary>
Bulk migrations run for days and failures happen. A local durable checkpoint lets the migrator resume token ranges without restarting from the beginning.
</details>
7) Why might “reverse queries” be slower than forward queries?  
<details><summary>Answer</summary>
Storage and indexes are often optimized for forward iteration in sorted files. Reverse iteration can require different index traversals and less sequential access, increasing I/O and CPU.
</details>
8) What did Discord do to validate the migration without downtime?  
<details><summary>Answer</summary>
They sent a small percentage of reads to both databases and compared results automatically, while continuing to serve production traffic.
</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro (2017 post) | Discord previously wrote about storing billions and moved MongoDB→Cassandra | Plain English intro; Problem §2 |
| Goal for Cassandra | Wanted scalable, fault-tolerant, low maintenance DB | Plain English; Problem §2 |
| `cassandra-messages` stats | 2017: 12 nodes, billions msgs | Plain English |
| Growth + toil | Early 2022: 177 nodes, trillions msgs, high toil, unpredictable latency | Plain English; Problem §2 |
| Minimal message schema | Table with partition `(channel_id,bucket)` and clustering `message_id DESC` | Plain English + Deep dive §5.1 |
| Snowflakes | IDs are Snowflakes and sortable | Plain English; Prereq §1.5 |
| Bucketing | Bucket is a static time window | Plain English; Prereq §1.5; Deep dive §5.1 |
| Skewed channels | Small friend channels vs huge servers differ by orders of magnitude | Plain English; Prereq §1.1; Problem §2 |
| Write path | Writes appended to commit log + memtable then flush | Plain English; Deep dive §5.2 |
| Read cost | Reads consult memtable + multiple SSTables | Plain English; Deep dive §5.3 |
| Hot partition definition | Concurrent reads hotspot a partition | Plain English; Prereq §1.1; Deep dive §5.4 |
| Cluster-wide latency | Hot partition affects node and other queries | Plain English; Deep dive §5.4 |
| Quorum choice | Discord reads/writes at quorum, causing broader impact | Plain English; Prereq §1.3 |
| Compactions | Falling behind on compactions made reads expensive and caused cascades | Plain English; Deep dive §5.5 |
| “Gossip dance” | Remove node to compact, re-add to pick up hints, repeat | Plain English; Keywords; Failure table |
| GC tuning | Tuning JVM GC/heap due to pauses causing latency | Plain English; Deep dive §5.7 |
| Multiple clusters | Other Cassandra clusters had similar issues | Plain English |
| Scylla interest | Mentioned being intrigued by Scylla, promises (perf, repairs, isolation, no GC) | Plain English; Deep dive §5.8 |
| GC-free motivation | Cassandra GC was major toil source | Plain English; Deep dive §5.7 |
| Migration history | By 2020 migrated all but messages to Scylla | Plain English |
| Why messages last | Cluster too big and wanted more Scylla experience | Plain English |
| Reverse queries | Needed reverse query perf improvements; Scylla implemented them | Plain English; Deep dive §5.9 |
| Upstream investment | Database swap alone not enough; hot partitions still possible | Plain English; Misconceptions |
| Data services | Built Rust intermediary services, 1 gRPC per query, no business logic | Plain English; Deep dive §5.10 |
| Coalescing | Coalesce concurrent requests into one DB query | Plain English; Prereq §1.6; Deep dive §5.11 |
| Consistent hashing | Route by channel ID to improve coalescing | Plain English; Prereq §1.7; Deep dive §5.12 |
| Migration requirements | Trillions, no downtime, quickly | Plain English; Problem §2 |
| Super-disk topology | Local SSD speed + RAID mirror to persistent disk | Plain English; Deep dive §5.13 |
| Time-based plan | Dual-write new and migrate historical behind, initially | Plain English |
| Spark migrator estimate | Scylla Spark migrator estimated 3 months | Plain English; Scaling math §6.1 |
| Rewrite migrator | Extended Rust library in an afternoon | Plain English; Deep dive §5.14 |
| Rust migrator design | Token ranges, SQLite checkpoints, firehose to Scylla | Plain English; Deep dive §5.14 |
| Improved estimate | New estimate 9 days | Plain English; Scaling math §6.1 |
| Peak speed | Migrated up to 3.2M/sec | Plain English; Scaling math §6.1 |
| 99.9999% stuck | Tombstone-heavy ranges timed out reads | Plain English; Deep dive §5.6 |
| Fix | Compacted that token range and migration completed | Plain English; Failure table |
| Validation | Sampled reads to both DBs and compared | Plain English; Deep dive §5.15 |
| Cutover | Switched primary to ScyllaDB in May 2022 | Plain English |
| Post-migration nodes | 177 Cassandra nodes → 72 ScyllaDB nodes | Plain English; Scaling math §6.2 |
| Disk per node | Scylla 9TB vs Cassandra avg 4TB | Plain English; Scaling math §6.2 |
| Latency wins | Historical fetch p99 40–125ms → 15ms; inserts 5–70ms → 5ms | Plain English; TL;DR; Scaling math §6.3 |
| World Cup story | Spikes map to match events; system handled it | Plain English |

## References

- Discord engineering blog: [How Discord Stores Trillions of Messages](https://discord.com/blog/how-discord-stores-trillions-of-messages)
- Apache Cassandra docs: [Architecture | Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/cassandra/architecture/index.html)
- ScyllaDB repost: [How Discord Stores Trillions of Messages with ScyllaDB](https://www.scylladb.com/discord-scylladb-blog-video/)
