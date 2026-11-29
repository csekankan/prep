# Uber’s Remote Shuffle Service (RSS) for Spark — Explained

> **Source:** [Uber’s Highly Scalable and Distributed Shuffle as a Service](https://www.uber.com/us/en/blog/ubers-highly-scalable-and-distributed-shuffle-as-a-service/) · Uber Engineering · 2022-07-07  
> **Related sources used:** [uber/RemoteShuffleService README](https://raw.githubusercontent.com/uber/RemoteShuffleService/master/README.md) · [RemoteShuffleService “Server High Level Design”](https://raw.githubusercontent.com/uber/RemoteShuffleService/master/docs/server-high-level-design.md) · [Spark shuffle configuration](https://archive.apache.org/dist/spark/docs/3.4.1/configuration.html) · [Spark `IndexShuffleBlockResolver` source](https://raw.githubusercontent.com/apache/spark/v3.5.7/core/src/main/scala/org/apache/spark/shuffle/IndexShuffleBlockResolver.scala) · [Spark shuffle internals (community writeup)](https://rangareddy.github.io/SparkShuffleInternals/)  
> **Access notes:** Uber blog was fully accessible. GitHub HTML `README.md` rendering via WebFetch was incomplete, but `raw.githubusercontent.com` content was accessible.  
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Uber runs Apache Spark at enormous scale for both offline analytics and ML/AI workloads. The blog frames Spark as Uber’s primary analytics compute engine, running on **10,000+ nodes** in production and consuming **95%+** of their analytics compute resources to process **hundreds of petabytes of data every day**.

**The problem: shuffle is where Spark hurts at this scale.** In Spark, work is split into stages, and a **shuffle** is the all-to-all data transfer between stages. In the default design:

1. **Map tasks write shuffle output to local disk** on the executor host (buffer → spills → merge into final shuffle files).
2. **Reduce tasks pull their partition** by contacting many mapper hosts and reading just the right slice of each mapper’s shuffle file (using an index of byte offsets).

This works well enough at smaller scales, but Uber hit reliability, operational, and hardware limits.

**Why it was hard (their concrete pain).**

1. **SSD wear-out from massive shuffle writes.** Uber’s compute “base servers” had **1 TB SSDs** with **DWPD=1** [disk endurance rating, “disk writes per day”]. With most compute running through Spark, shuffle produced so many writes that SSDs wore out far faster than planned: machines designed for **~3 years** wore out in **~6 months**. They also observed per-host write rates **2–3×** above what the DWPD supported, and the write pattern was uneven across hosts (some apps generate much more shuffle).
2. **Application reliability failures.** Shuffle assumes “machines, networks, and services are available” while reducers fetch. When shuffle services were unavailable on some nodes, shuffles failed and stages/jobs could fail.
3. **Noisy-neighbor “disk full” incidents.** In a shared multi-tenant fleet, a job that writes a lot of shuffle can fill local disks and cause other jobs on the same host to fail with disk-full errors.
4. **Scalability ceiling from fixed local disk sizes.** CPU and memory generations improved faster than disk size. Some workloads wanted to shuffle far more data than could fit reliably on local disks.

**What they tried first (and the measured downside).** They evaluated “remote shuffle storage” approaches:

- **Pluggable shuffle storage via a custom Spark ShuffleManager** writing shuffle to **HDFS or NFS**: Spark job runtime became **2–5×** slower.
- **A streaming server** receiving shuffle streams from executors, backed by HDFS or local storage: job latency increased **1.5–3×**.

Those experiments showed that naive remote writes add too much latency; they needed a design that keeps remote I/O efficient.

**Their key idea: reverse the map-reduce data movement.** Instead of reducers pulling pieces from *many* mapper hosts, Uber makes **mappers push shuffle data to a dedicated shuffle-server fleet**, coordinated so that:

- for any shuffle partition \(P_i\), **all mappers send \(P_i\) to the same RSS server**, and
- the reducer for \(P_i\) then **fetches from exactly one server**.

This is why the blog calls it “reverse MapReduce”: coordination happens on the write side so reads are concentrated and simpler.

**The RSS architecture (three components).**

1. **Client (Spark plugin JAR).** RSS is delivered as a Spark `ShuffleManager` plugin. During **`registerShuffle`**, the Spark driver queries a registry and selects RSS servers, then encodes the server list + partition mapping into the shuffle handle Spark distributes to tasks.
2. **Server (shuffle servers).** A **Netty-based asynchronous streaming server** accepts streams of shuffle data for a partition from many mappers and writes the streams into files on the server’s local disks.
3. **Service Registry.** RSS can plug into different registries (Redis/ZooKeeper/MySQL/etc.). In Uber production, **ZooKeeper** is used as the registry, and only the **Spark driver** queries it (ZooKeeper gets queried only from the driver path).

**Hardware choice (they give exact specs).** Uber runs RSS on dedicated I/O hardware: a **~400-node RSS server cluster** on nodes with **80 vCores**, **384 GB RAM**, and **4×4 TB NVMe SSD** each.

**How a shuffle runs with RSS (end-to-end).**

1. The **driver** queries ZooKeeper for live RSS servers and chooses a set for the shuffle.
2. Spark distributes the shuffle handle.
3. Each **map task** partitions its output and **pushes records** for partition \(P_i\) to the designated RSS server for \(P_i\). The server appends to the partition file.
4. After maps complete, each **reduce task** fetches its partition as a stream from **one** RSS server (instead of fanning out to all mapper hosts).

**Fault tolerance (what happens when servers fail).** The blog notes that even with failsafes, in a production setup of a **~800-node** cluster there’s a high probability of one or more RSS servers becoming unavailable. RSS uses:

- **Replication**: replicate each partition’s shuffle data to multiple RSS servers so reducers can read from a replica if a server dies.
- **Spark-native recovery**: if anomalies persist, RSS clients surface failures as Spark `FetchFailedException`, which triggers stage retries.
- **Replanning on retry**: Uber added a small Spark patch so that on retry it triggers `registerShuffle` again to pick a new list of available RSS servers before rerunning the mapper stage.

**Data lifecycle.** Each RSS server runs a cleanup thread that deletes shuffle data for applications with no shuffle-data access in the last **36 hours**.

**Results (their reported numbers).**

- RSS offloads **~9–10 PB/day** of disk writes to dedicated I/O-optimized shuffle servers.
- SSD wear-out time on the YARN fleet improved from **~3 months** to **~36 months**.
- Container failure rates due to shuffle failures dropped by **almost 95%**.
- RSS handles **~220k applications**, **~80k shuffles**, and **~8–10 PB/day** of data; they cite production shuffles as large as **~40 TB in a single shuffle**.
- Traffic is served by a **~400-node** RSS server cluster in **each** of two data centers, and can be scaled horizontally without service interruption.
- RSS cluster **P99 throughput** is around **2 TB/min** for shuffle data reads and **0.6 TB/min** for shuffle data writes.

**Their lesson.** At very large scale, “shuffle on local executor disks” turns compute nodes into accidental storage nodes (wear, noisy neighbors, and disk ceilings). RSS makes shuffle an explicit, dedicated storage+serving tier with its own capacity planning, failure handling, and hardware profile.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Uber** | The company operating Spark at very large scale and the team that built RSS to make shuffle more reliable and less dependent on compute-node disks. |
| **Apache Spark** | Distributed compute engine Uber uses for analytics and ML pipelines, where “shuffle” is the expensive cross-stage data exchange. |
| **Analytics cluster** | Uber’s large Spark compute fleet used for data warehousing, data science, and AI/ML jobs. |
| **Job / DAG** | A Spark application’s computation graph; Spark splits it into stages and shuffles data between stages. |
| **Stage** | A set of Spark tasks that can run without a shuffle boundary; shuffles separate stages. |
| **Task** | A unit of work within a stage, typically processing one input partition. |
| **Map task / reduce task (Spark terminology)** | Spark’s names for tasks writing shuffle output (map) and tasks reading shuffle partitions (reduce), even though Spark isn’t Hadoop MapReduce. |
| **Shuffle** | The all-to-all data movement that repartitions intermediate data between stages (joins, groupBy, aggregations). |
| **Wide dependency** | A Spark transformation that requires a shuffle (upstream partitions can contribute to many downstream partitions). |
| **Executor** | The Spark worker process on a node that runs tasks and (in default shuffle) writes shuffle output to its local disk. |
| **Driver** | The coordinating Spark process that plans execution; in RSS it also selects shuffle servers during `registerShuffle`. |
| **Local shuffle** | Spark’s default approach where map outputs are written to the mapper host’s local disk and reducers fetch from many mapper hosts. |
| **Pull-based shuffle** | The default data-movement pattern: reducers “pull” pieces from many mapper machines, causing connection fanout and many disk seeks. |
| **External Shuffle Service (ESS)** | Spark’s per-node service that can keep serving shuffle files after executors exit (helps dynamic allocation) but still depends on that node’s local disk. |
| **Dynamic allocation** | Spark feature that adds/removes executors; ESS exists partly so shuffle fetch can succeed even if an executor process is gone. |
| **Sort-based shuffle** | Spark’s common implementation where each map task writes one consolidated data file plus an index of offsets for each reduce partition. |
| **`.data` / `.index` shuffle files** | Spark’s on-disk pair: the data file holds all partitions’ bytes; the index file stores offsets so reducers can seek to their slice. |
| **Spill / merge** | Shuffle write mechanics: when buffers fill, Spark spills to temporary files and later merges them into the final output files. |
| **Random seek I/O** | Reducer reads require many seeks into many mapper files (index lookup + seek + read), which becomes costly at scale. |
| **Apache YARN** | Cluster resource manager Uber runs Spark on top of (alongside Peloton) in the blog’s environment. |
| **Peloton** | Uber’s internal cluster scheduler (mentioned as part of their Spark runtime stack). |
| **Remote Shuffle Service (RSS)** | Uber’s system that moves shuffle storage/serving off executor nodes to a dedicated shuffle-server tier. |
| **Reverse MapReduce** | RSS’s core design: coordinate writes so all mappers for a partition push to one server, letting reducers read from one server. |
| **Partition / shuffle partition** | A numbered bucket \(P_i\) that determines which reducer consumes which subset of records. |
| **Partitioner** | The function that maps each record key to a shuffle partition ID. |
| **ShuffleManager** | Spark’s plugin interface for shuffle implementations; RSS is delivered as a custom ShuffleManager. |
| **Client JAR / plugin** | The RSS client component packaged as a JAR and loaded into Spark so tasks can write/read via RSS. |
| **`spark.shuffle.manager`** | Spark config used to select the shuffle implementation (RSS uses `org.apache.spark.shuffle.RssShuffleManager`). |
| **Shuffle handle** | Metadata Spark passes from driver to tasks describing how to write/read shuffle blocks; RSS encodes partition→server mapping here. |
| **`registerShuffle`** | Spark lifecycle call where the driver “registers” a shuffle; RSS uses it to query the registry and pick servers. |
| **Netty** | Java networking framework used to implement RSS’s high-throughput asynchronous shuffle server. |
| **Asynchronous streaming server** | Server style that accepts many concurrent streams from mappers and serves streaming reads to reducers without blocking per-connection threads. |
| **Service registry** | Shared system tracking which RSS servers are alive/discoverable; RSS can use ZooKeeper/Redis/MySQL, and Uber uses ZooKeeper. |
| **ZooKeeper (ZK)** | Coordination service used at Uber as the RSS registry; servers report liveness and the driver discovers healthy servers. |
| **Liveness / membership** | The “is this server alive?” signal maintained in the registry so the driver can avoid dead servers when planning a shuffle. |
| **Dedicated shuffle server fleet** | A separate cluster of machines running RSS servers, optimized for disk I/O, rather than reusing general-purpose compute nodes. |
| **NVMe SSD** | High-throughput local disks on RSS servers (4×4 TB NVMe per node in the blog) used for sequential shuffle file writes and reads. |
| **SSD DWPD** | “Disk Writes Per Day” endurance rating; Uber cites DWPD=1 on compute-node SSDs as a wear-out bottleneck under heavy shuffle writes. |
| **Noisy neighbor** | Multi-tenant failure mode where one workload fills disks or consumes I/O, causing unrelated jobs on the same host to fail. |
| **Replication factor** | How many RSS servers each partition’s shuffle data is copied to for fault tolerance. |
| **Replica** | A redundant copy of a partition’s shuffle data on another RSS server, used when a server fails. |
| **Task attempt ID** | Identifier for a retry attempt of a Spark task; RSS includes attempt information so reducers can ignore stale/failed attempts’ records. |
| **`FetchFailedException`** | The Spark error used to signal shuffle fetch failures; RSS uses it so Spark’s normal retry logic can recover. |
| **Stage retry** | Spark’s recovery mechanism: rerun failed shuffle map/reduce stages to regenerate or refetch shuffle data. |
| **Cleanup thread / TTL** | RSS background deletion logic that removes shuffle data for applications that haven’t been accessed for 36 hours. |
| **HDFS** | Hadoop Distributed File System; one remote backend Uber tried for shuffle storage via plugins/streaming, but it was slower (2–5× or 1.5–3×). |
| **NFS** | Network File System; another remote backend Uber evaluated for shuffle storage in early experiments. |
| **Object storage shuffle (S3-style)** | Alternative where shuffle is written to object storage (e.g. S3) for decoupling; noted here as often slower/more complex for shuffle access patterns. |
| **P99 throughput** | Tail-performance metric; the blog reports RSS cluster P99 of ~2 TB/min reads and ~0.6 TB/min writes. |

## TL;DR (5 bullets max)

- **Why RSS exists**: Spark’s default shuffle writes intermediate data to executor-local disks, which couples *data availability* to *executor / node health* and causes reliability + disk-wear + “disk full” incidents at very large scale. (📄)
- **Key idea**: Reverse the usual “reducers pull from many mappers” pattern: have *mappers push partitioned shuffle data to dedicated shuffle servers*, so each reducer reads its partition from *one* server. (📄)
- **Architecture**: A Spark `ShuffleManager` plugin (client JAR) + a Netty-based shuffle server cluster + a registry (ZooKeeper at Uber) used by the driver during `registerShuffle`. (📄)
- **Fault tolerance**: Replicate partition data to multiple shuffle servers; track task attempt IDs inside shuffle records so reducers only accept the final successful attempt; on server loss, fail shuffle fetch and trigger Spark stage retry with re-planning. (📄)
- **What to remember**: RSS is really “externalized, multi-tenant shuffle storage + serving” with explicit capacity and isolation; it shifts bottlenecks from *random seeks on many mapper disks* to *sequential append + streaming reads on dedicated I/O nodes*. (🧠)

## 1. Prerequisites — concepts you need first

- **Spark stage / task**
  - 🧠 A Spark job DAG is split into *stages* separated by shuffle boundaries. Tasks in a stage run in parallel over partitions.
- **Shuffle**
  - 🧠 The data movement between stages for wide dependencies (e.g., `groupByKey`, joins). Conceptually “all-to-all”: each map task can produce output for every reduce partition.
- **Map vs reduce (Spark naming)**
  - 📄 For a given shuffle, Spark calls writers “map tasks” and readers “reduce tasks”, even though Spark is not exactly Hadoop MapReduce.
- **Sort-based shuffle files (`.data` + `.index`)**
  - 🧠 In modern Spark, each map task typically writes one consolidated data file and one index file; the index contains offsets so a reducer can seek to “its” slice. (See Spark `IndexShuffleBlockResolver` docs.)
  - 📄 Spark’s `IndexShuffleBlockResolver` explicitly describes: “Data of shuffle blocks from the same map task are stored in a single consolidated data file. The offsets … are stored in a separate index file.” (📄 from Spark source)
- **External Shuffle Service (ESS)**
  - 📄 Spark supports a per-node “external shuffle service” (`spark.shuffle.service.enabled`) that serves shuffle files *after an executor exits*, mainly for dynamic allocation. (📄 from Spark docs)
  - 🧠 ESS still serves data from *the same host that ran the map task*; it doesn’t decouple “compute fleet” from “shuffle storage fleet”.
- **`FetchFailedException`**
  - 🧠 A reducer fails to fetch a shuffle block (node died, disk error, network error). Spark typically re-runs the whole shuffle map stage to regenerate map outputs.
- **ZooKeeper (as registry)**
  - 🧠 A coordination service commonly used for membership / liveness (ephemeral nodes) and small metadata.

## 2. The problem

### Context and requirements (functional + non-functional)

- 📄 Uber runs Spark as the primary analytics engine; shuffle is a dominant, cross-cutting subsystem.
- 📄 Shuffle at Uber scale created:
  - **hardware wear-out** (SSD DWPD exceeded),
  - **application failures** from shuffle unavailability,
  - **noisy-neighbor disk exhaustion**,
  - **scalability limits** because disk capacity doesn’t scale with CPU/memory upgrades.

### Previous architecture and why it broke

- 📄 Uber ran Spark on YARN + Peloton and used Spark’s External Shuffle Service on each compute node.
- 🧠 “Local shuffle” means:
  - Map tasks write intermediate files to the *executor host’s* local disk.
  - Reduce tasks pull their partition segments from *many mapper hosts*.
- 🧠 At very large scale, two pain multipliers show up:
  - **All-to-all fanout**: each reducer contacts many hosts ⇒ lots of concurrent connections and tail latency.
  - **Random I/O amplification**: reducers cause many seeks into mapper hosts’ shuffle data files (index lookup + data reads across many partitions).

### Why the new solution is necessary

- 📄 Uber wanted to:
  - reduce dependency on persistent disks on compute machines,
  - reduce disk wear and disk-full incidents,
  - improve reliability under node failures,
  - make cloud migration easier (stateless-ish compute nodes; disaggregated storage),
  - enable batch + microservice colocation by reducing local disk pressure.

## 3. The solution at a glance

```mermaid
flowchart LR
  D["Spark driver"] -->|"registerShuffle()"| R["Service registry (ZooKeeper at Uber)"]
  D -->|"shuffle handle: partition->server map"| E["Executors (map + reduce tasks)"]

  subgraph RSSC["Remote Shuffle Service (RSS) cluster"]
    S1["Shuffle server node 1\n(Netty + local NVMe)"]
    S2["Shuffle server node 2\n(Netty + local NVMe)"]
    S3["Shuffle server node N\n(Netty + local NVMe)"]
  end

  E -->|"push shuffle records\n(partitionId, attemptId, bytes)"| S1
  E -->|push| S2
  E -->|push| S3

  E -->|fetch partition file stream| S1
  E -->|fetch partition file stream| S2
  E -->|fetch partition file stream| S3
```

- 📄 RSS moves shuffle writes off the executor local disk to a *dedicated shuffle server fleet*. The driver queries a registry, selects servers, and encodes the mapping into a shuffle handle so both map and reduce tasks can push/fetch deterministically.

## 4. How it works — step by step

### Running example (we’ll trace throughout)

💭 Hypothetical Spark job stage boundary:

- Stage A has **3 map tasks**: `M0..M2`
- Shuffle partitions (reduce partitions) are **2**: `P0, P1`
- Stage B has **2 reduce tasks**: `R0 reads P0`, `R1 reads P1`
- Each record has a key `k`; partitioner maps \(k \to P0\) or \(P1\).

We’ll compare:

- **Baseline Spark (local shuffle + pull)**
- **RSS (remote shuffle + “reverse map-reduce”)**

### Baseline: local shuffle write + reducer pull

1. 🧠 Each map task buffers records, spills to local disk, merges spills into final shuffle files.
2. 🧠 For sort-based shuffle, each map task ends up with:
   - `shuffle_<shuffleId>_<mapId>_0.data`
   - `shuffle_<shuffleId>_<mapId>_0.index` containing `numPartitions + 1` offsets (8-byte longs). (📄 from Spark `IndexShuffleBlockResolver`)
3. 🧠 Each reducer needs its partition from *every* map task:
   - `R0` fetches `P0` slice from `M0`, `M1`, `M2` (3 hosts)
   - `R1` fetches `P1` slice from `M0`, `M1`, `M2`
4. 🧠 Failure mode: if a mapper host (or its ESS) is unavailable, reducers throw `FetchFailedException` and Spark retries stages.

### RSS: reverse map-reduce (push by partition)

📄 Uber’s key change: **all mappers for partition `Pi` push to the same RSS server** so reducers fetch partition `Pi` from *one* place.

Numbered flow:

1. 📄 **Driver picks servers**:
   - During `registerShuffle`, driver queries the registry (ZooKeeper at Uber) for live RSS servers.
   - Driver selects servers based on latency / partitions / active connections and encodes mapping into the shuffle handle.
2. 📄 **Map tasks push**:
   - Each map task streams shuffle records to the RSS server for the record’s partition.
   - Each record includes `(partitionId, recordDataBlob)`; Uber also stores task attempt ID per record for correctness under retries. (📄)
3. 📄 **RSS server appends**:
   - Server receives records from multiple mappers concurrently.
   - It appends each record’s blob to a partition-specific file on its local disk. (📄, also in RSS server design doc)
4. 📄 **Reduce tasks fetch**:
   - A reducer connects to the RSS server responsible for its partition and streams the partition file’s records.
   - This replaces “fetch from many mapper disks” with “fetch from one shuffle server”.
5. 📄 **Cleanup**:
   - Uber runs a cleanup thread that deletes expired app shuffle data if not accessed for 36 hours. (📄)

### Sequence diagram (map push + reduce fetch)

```mermaid
sequenceDiagram
  participant Driver as Spark driver
  participant ZK as Registry (ZooKeeper)
  participant M as Mapper task (RSS client)
  participant S as RSS server (Netty)
  participant R as Reducer task (RSS client)

  Driver->>ZK: Query live RSS servers
  ZK-->>Driver: Server list + liveness
  Driver->>Driver: Select servers, build shuffle handle
  Driver-->>M: Send shuffle handle (Spark machinery)
  Driver-->>R: Send shuffle handle (Spark machinery)

  loop for each record
    M->>S: UploadRecord(partitionId, attemptId, bytes)
    S->>S: append(bytes) to file for partitionId
  end

  R->>S: FetchPartition(partitionId)
  S-->>R: Stream partition file records
```

## 5. Deep dive — internals

### 5.1 Spark shuffle internals you need to reason about RSS

- 📄 **Index + data file layout** (Spark sort-based shuffle):
  - “Data … stored in a single consolidated data file. Offsets … stored in a separate index file.” (Spark `IndexShuffleBlockResolver`)
  - Index file length is \((\text{numPartitions}+1)\times 8\) bytes, offsets start with `0` (Spark source).
- 🧠 What this implies:
  - Reducers do small random reads of index + a `seek` into the data file, per `(mapId, reduceId)` pair.
  - At scale, reducers do this across many mappers ⇒ huge fanout + many small I/Os.
- 📄 **External shuffle service**:
  - Spark’s ESS “preserves shuffle files written by executors … so shuffle fetches can continue in the event of executor failure.” (Spark config docs)
  - But ESS still depends on the *node’s local disk*, and the *node’s disk wear / space* is still shared by all workloads.

### 5.2 “Reverse map-reduce”: why it reduces remote latency

- 📄 In the usual pull model, a reducer contacts many mapper hosts to build one partition.
- 📄 With RSS, all mappers for a partition send to one server ⇒ reducer reads partition from one server.
- 🧠 Two performance wins:
  - **Network concurrency drops**: reducer needs far fewer connections.
  - **Disk access becomes more sequential**: RSS server appends to a partition file; reducer streams it. You trade “many hosts doing small random reads” for “one host doing large sequential reads”.
- 🧠 Tradeoff:
  - You create a **hot partition risk**: if partition `P0` is huge/skewed, its server becomes a hotspot.
  - Mitigation approaches (general): increase #partitions, salting/skew handling, or allow partition striping across multiple servers (not described in the blog; treat as potential future work).

### 5.3 RSS components

#### RSS client (Spark plugin)

- 📄 Implemented as a Spark `ShuffleManager` plugin JAR (`spark.shuffle.manager=org.apache.spark.shuffle.RssShuffleManager`). (📄 from README)
- 📄 The driver picks servers during `registerShuffle()` and encodes server list + mapping into the shuffle handle; Spark distributes the handle to tasks.
- 📄 Supports replication: shuffle data for partitions can be replicated to multiple RSS servers.

#### Service registry

- 📄 RSS has an interface so different registries can be used (Redis / ZooKeeper / MySQL, etc.); Uber uses ZooKeeper and only drivers query it.
- 🧠 Why “driver-only queries” matter:
  - ZooKeeper is not great for very high QPS short-lived connections; keeping it on driver path limits load.

#### RSS server

- 📄 Netty-based, asynchronous streaming server.
- 📄 Records contain `partitionId` and data blob; server chooses partition file and appends.
- 📄 Uber runs dedicated I/O hardware; the blog mentions a 400-node RSS cluster and per-node specs (80 vCores, 384GB RAM, 4×4TB NVMe). (📄)
- 🧠 Conceptually, this is like building a “shuffle storage engine”:
  - append-heavy write path,
  - streaming read path,
  - admission control (max connections) and background GC (cleanup thread).

### 5.4 Correctness with task retries (attempt IDs)

Problem:

- 🧠 Spark may retry map tasks (speculation, failures). If a map task attempt partially wrote to RSS and then a later attempt succeeds, reducers must not mix records from both attempts.

Uber’s approach:

- 📄 RSS stores task attempt ID in each shuffle record and “records the final successful task attempt ID”. Reducers accept records for only the final successful attempt and discard others. (📄)

🧠 How to think about it:

- Treat each `(shuffleId, mapId)` as a logical producer.
- Each attempt writes records with `attemptId`.
- Reducer performs **last-writer-wins** filtering based on the attempt that Spark considers successful.

### 5.5 Handling server restarts / server loss

- 📄 **Server restart**:
  - On restart, server “regains the prior state … by reading the shuffle data files persisted onto the local disk.” (📄)
- 📄 **Server busy / transient errors**:
  - Clients retry with exponential backoff; they can re-query ZooKeeper if server connection info changed. (📄)
- 📄 **Server goes down**:
  - Use replication so data can be served from replicas.
  - If anomalies persist, RSS client throws `FetchFailedException` so Spark retries.
  - Uber added a Spark patch: on retry, trigger `registerShuffle` again to pick a new RSS server set. (📄)
  - The open-source issue discussion also describes the flow: throw fetch failed, clear map outputs, re-register shuffle, retry stage. (📄 from GitHub issue #93)

## 6. Scaling & performance math

All numbers below are either from the blog (📄) or explicitly hypothetical (💭).

### 6.1 Disk wear / write amplification (why offloading helps)

- 📄 Uber reports compute base servers had 1TB SSD with DWPD=1 and were wearing out far faster than designed due to shuffle writes; RSS increased wear-out time from ~3 months to ~36 months by offloading 9–10 PB/day to dedicated shuffle servers. (📄)

🧠 Why this is plausible:

- Shuffle writes can dominate total writes because intermediate data can exceed final output size, and spills/merges amplify writes.
- Offloading shuffle to “storage-optimized” servers consolidates write-heavy workload onto hardware designed for it.

### 6.2 Connection fanout reduction (simple model)

💭 Suppose:

- `M` map tasks (distinct mapper hosts) = 2,000
- `R` reducers = 2,000
- Baseline pull: each reducer fetches from every mapper ⇒ connections \(\approx M \times R = 4,000,000\) (in the worst case; batching reduces but doesn’t remove the shape).

With RSS:

- Each reducer fetches from **1** server per partition (plus replicas) ⇒ connections \(\approx R \times \text{replicationFactor}\).
- With replication factor 2: \(2,000 \times 2 = 4,000\).

🧠 This is the core win of “reverse map-reduce”: you trade “all-to-all fetch” for “many-to-one push + one-to-one fetch”.

### 6.3 Throughput and sizing

- 📄 Uber reports RSS handles ~8–10 PB/day and mentions P99 read/write on the RSS cluster around **2 TB/min read** and **0.6 TB/min write** for representative servers. (📄)
- 💭 If a server sustains 2 TB/min read at P99, that’s \(\frac{2\times 1024\ \text{GB}}{60s}\approx 34\ \text{GB/s}\) aggregate (very high; treat as “aggregate across disks / cache / measurement window”). The exact interpretation depends on how they measured (“from filesystem and sent as stream”), but the takeaway is: the dedicated fleet is sized and tuned for extreme I/O.

## 7. Design decisions & alternatives

### 7.1 Alternatives Uber tried (from the blog)

- 📄 **Write shuffle directly to HDFS/NFS via a custom ShuffleManager plugin**: 2–5× slower jobs.
- 📄 **Streaming server with HDFS/local backend**: 1.5–3× slower.
- 📄 **Chosen approach**: streaming writes to dedicated servers + reverse map-reduce mapping to keep performance comparable to local shuffle.

### 7.2 RSS vs ESS vs “shuffle on object storage”

| Option | What it is | Pros | Cons / when it breaks |
|---|---|---|---|
| **Local shuffle + ESS** | Shuffle on executor disks; per-node service serves blocks | Simple; good LAN locality; dynamic allocation support | Still tied to compute disks; noisy neighbor; node loss still hurts if disk fails; huge connection fanout |
| **RSS (dedicated servers)** | Shuffle as a service; push-by-partition | Better isolation; reduces reducer fanout; centralized capacity; easier cloud migration | Hot partitions; shuffle server fleet ops; cross-rack traffic increases; new failure modes (registry, server overload) |
| **Object storage shuffle** | Write shuffle to S3/HDFS directly | Strong decoupling; durability | Latency + throughput often worse; many small objects / seeks; cost; complexity (commit protocols, consistency) |

🧠 Rule of thumb:

- If your primary pain is **reliability / wear / isolation** at huge scale, RSS-like disaggregation makes sense.
- If you’re small/medium scale, ESS + tuning partitions/skew + better disks is often enough.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention / mitigation |
|---|---|---|---|---|
| **Shuffle server overload (“busy”)** | Client timeouts / retry metrics (📄) | Task slowdown / failures | Exponential backoff; pick different server set on retry (📄) | Admission control: cap concurrent connections per server/app (📄); load-aware server selection (📄) |
| **Shuffle server restart** | Connection reset; server restarts | Temporary unavailability | Server reloads state from disk (📄) | Fast restart; store mapping on disk; health checks |
| **Server permanently down** | Registry liveness, fetch failures | Partition fetch fails | Use replication; Spark stage retry + `registerShuffle` to replan (📄) | Replication factor; capacity headroom |
| **ZooKeeper / registry outage** | Driver cannot register shuffle | Jobs fail at shuffle registration | Fail job; retry later | Run registry HA; keep registry QPS low (driver-only) (📄) |
| **Hot partition (skew)** | One server saturated; long tail | Job tail latency | Repartition / skew hints / retry | Skew detection; increase partitions; avoid pathological keys (🧠) |
| **Data leak / disk exhaustion on RSS servers** | Disk usage alerts | Cluster outage risk | Cleanup thread; manual GC | TTL + “no access for 36h” cleanup (📄); quota per app |

## 9. Critical evaluation

- **Strengths**
  - 📄 Removes compute-disk dependency; improves reliability and SSD wear.
  - 🧠 Makes shuffle a “first-class service” with dedicated SLOs and capacity planning.
  - 🧠 Big reduction in reducer fanout and random I/O on compute hosts.
- **Weaknesses / hidden assumptions**
  - 🧠 Assumes network fabric can absorb moving shuffle traffic off-host (more east-west traffic).
  - 🧠 Requires strong multi-tenant isolation controls; otherwise RSS becomes the new noisy neighbor bottleneck.
  - 🧠 Hot partition handling is not deeply discussed; at Uber scale, skew is common.
- **Improvements / questions to ask**
  - 🧠 Does RSS support *stripes* (partition spread across multiple servers) for very large partitions?
  - 🧠 How are files indexed/segmented for streaming reads—single monolithic file vs chunking? (Not detailed; avoid assuming.)
  - 🧠 Exactly-once semantics for shuffle record duplication under retries: they handle via attempt ID filtering, but what about partial writes within an attempt? (Likely handled by Spark’s task semantics + attempt selection; worth probing in code if needed.)

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with the *problem framing*: shuffle is the “tax” under every wide transformation; at huge scale, local-disk shuffle causes reliability and fleet-hardware issues.
- Explain the core insight: reduce fanout by **reversing map-reduce** for remote shuffle.
- Walk through the architecture: Spark plugin, registry, server fleet, replication, cleanup.
- Close with tradeoffs: network + new service ops + hot partitions.

### Follow-up questions with model answers

- **Q: Why not write shuffle to HDFS/S3 directly?**  
  **A:** 📄 Uber tried storage plugins and streaming to HDFS/NFS and saw 1.5–5× slowdowns. 🧠 Shuffle produces many small writes and latency-sensitive fetch patterns; dedicated servers keep sequential disk and low-latency serving.

- **Q: How do you ensure correctness under speculative execution / retries?**  
  **A:** 📄 RSS stores task attempt ID per record and reducers accept only the final successful attempt’s records.

- **Q: What becomes the bottleneck after RSS?**  
  **A:** 🧠 Network fabric and shuffle server disk throughput. Also metadata/control-plane (shuffle registration) if registry queries aren’t constrained to drivers.

- **Q: What’s the “blast radius” of a shuffle server failure?**  
  **A:** 📄 RSS is multi-tenant and serves many Spark apps; replication plus Spark stage retry reduces blast radius, but capacity headroom and failure isolation (e.g., per-app limits) are critical.

### Common mistakes

- Thinking RSS is “just ESS but remote”. It’s a bigger shift: **push-by-partition** + dedicated fleet + registry + new retry semantics.
- Ignoring **skew**: partition-to-server mapping can hotspot.
- Forgetting **operability**: you now own a high-throughput storage/streaming service with SLOs.

## 11. Key insights & reusable patterns

- **Disaggregate compute from shuffle storage** when intermediate-data writes dominate fleet reliability.
- **Reverse fanout**: many-to-one writes to reduce one-to-many reads.
- **Treat “intermediate data” as a product**: admission control, cleanup, replication, and clear failure semantics.

## 12. Common misconceptions

- **“External Shuffle Service solves this already.”**  
  🧠 ESS helps keep shuffle files alive after executors exit, but it still relies on the same host’s local disk and doesn’t address disk wear/noisy neighbor at fleet scale.

- **“Replication means no retries.”**  
  🧠 Replication reduces the probability of fetch failure, but Spark still needs a coherent retry plan when partition replicas are missing or inconsistent.

## 13. Revision cheat sheet

- **Baseline Spark shuffle**: map writes local `.data` + `.index`; reducers fetch from many mappers.
- **RSS**: driver selects servers; mappers push records to server chosen per partition; reducers fetch each partition from one server.
- **Correctness**: per-record attempt ID; reducers filter to successful attempt.
- **Ops**: registry HA, server admission control, cleanup TTL, replication, stage retry with re-register shuffle.

## 14. Self-test questions

1) Why does “reverse map-reduce” reduce reducer-side tail latency?  
<details><summary>Answer</summary>
Because a reducer no longer contacts many mapper hosts (many connections + random seeks). Instead it reads its entire partition from a single RSS server (plus replicas), turning the access pattern into fewer connections and more sequential streaming reads.
</details>

2) What problem does Spark’s External Shuffle Service solve, and what does it *not* solve at Uber scale?  
<details><summary>Answer</summary>
ESS decouples shuffle *file serving* from executor lifetime (helps dynamic allocation / executor exit), but it does not decouple shuffle storage from the compute node’s disk capacity, wear, and noisy-neighbor risk. RSS moves shuffle to a dedicated fleet and changes the data movement pattern.
</details>

3) How does RSS avoid mixing output from different map task attempts?  
<details><summary>Answer</summary>
RSS stores the task attempt ID with records and tracks the final successful attempt; reducers accept only records from that attempt and discard others.
</details>

## References

- 📄 Uber Engineering: [Uber’s Highly Scalable and Distributed Shuffle as a Service](https://www.uber.com/us/en/blog/ubers-highly-scalable-and-distributed-shuffle-as-a-service/)
- 📄 Uber OSS: [uber/RemoteShuffleService README (raw)](https://raw.githubusercontent.com/uber/RemoteShuffleService/master/README.md)
- 📄 Uber OSS: [RemoteShuffleService server design (raw)](https://raw.githubusercontent.com/uber/RemoteShuffleService/master/docs/server-high-level-design.md)
- 📄 Apache Spark: [Spark configuration — shuffle service](https://archive.apache.org/dist/spark/docs/3.4.1/configuration.html)
- 📄 Apache Spark source: [`IndexShuffleBlockResolver`](https://raw.githubusercontent.com/apache/spark/v3.5.7/core/src/main/scala/org/apache/spark/shuffle/IndexShuffleBlockResolver.scala)
- 🧠 Community explainer used for intuition (validate against Spark source): [Spark shuffle internals](https://rangareddy.github.io/SparkShuffleInternals/)
- 📄 Uber OSS issue discussion: [“Can Rss have stage retry when one server is down?”](https://github.com/uber/RemoteShuffleService/issues/93)

