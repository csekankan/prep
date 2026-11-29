# How eBay Exports Billion-Scale Graphs from Transactional Graph Databases — Explained
> **Source:** [How We Export Billion-Scale Graphs on Transactional Graph Databases](https://innovation.ebayinc.com/stories/how-we-export-billion-scale-graphs-on-transactional-graph-databases/) · eBay Innovation · Nov 15, 2023
> **Concept:** 06-data-platforms-and-batch-compute
> **Related sources used:**
> - [JanusGraph documentation](https://docs.janusgraph.org/)
> - [FoundationDB developer guide (5-second transactions)](https://apple.github.io/foundationdb/developer-guide.html)
> - [FoundationDB read/write path (why 5 seconds exists)](https://apple.github.io/foundationdb/read-write-path.html)
> - [Apache TinkerPop Gremlin reference (GraphSON, GRYO)](https://tinkerpop.apache.org/docs/current/reference/)
> - [Apache Spark broadcast variables (background reference)](https://spark.apache.org/docs/latest/rdd-programming-guide.html#broadcast-variables)
> - [Guava cache issue #2408](https://github.com/google/guava/issues/2408) and [JanusGraph PR replacing Guava with Caffeine](https://github.com/JanusGraph/janusgraph/pull/3188)
> **Access notes:** Full source text was available locally (cached Markdown). Figures and Table 1 are images in the original post; I recreate their diagrams from the captions/prose, but I cannot recover table values that are not written as text.
> **Reading time:** ~70 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: eBay runs an internal graph database platform called **NuGraph**. It is “cloud-native, scalable and performant,” built on **JanusGraph** with **FoundationDB** (FDB) as its backend storage. Each NuGraph query runs as an FDB **transaction**.

📄 From the source: NuGraph is used for real-time relationship analysis to support business decisions (they mention anomaly detection on purchase transactions and registrations). But as graphs get huge, teams also need to validate data quality, inspect relationship topology, and run full-graph analytics.

📄 From the source: eBay’s largest internal graph has **more than 15 billion vertices** and **24 billion edges**. NuGraph users want to export the whole graph to **HDFS** for further processing.

📄 From the source: the core constraint is FoundationDB’s transactional model: **no queries can run for more than five seconds**, so each transactional query can only touch a small subgraph. That makes “scan the entire graph” (needed for export) impossible via normal online query execution.

📄 From the source: eBay calls out three challenges that appear at tens of billions scale:

1. **Separation of offline export from online query traffic.** Export is inherently a full scan of the backend store, and scanning the same store that serves online transactions would interfere with production traffic.
2. **Supernodes.** They see vertices with **over one million** incoming or outgoing edges. These vertices can span multiple Spark partitions, create huge output files, slow down HDFS writes, and often cause out-of-memory (OOM) in Spark executors.
3. **JVM memory management issues at “billions.”** At hundreds of millions of elements things worked, but at billions, JVM problems appear (Guava cache behavior, GC overhead, etc.).

📄 From the source: their solution is to export from a dedicated **FoundationDB DR (disaster recovery) cluster**, not from the primary. The DR cluster continuously synchronizes data from the primary cluster (used for online traffic), with “a few seconds” lag; for their largest production cluster they report the lag is **no more than 6 seconds**. The primary cluster is hosted in **three datacenters** for high availability; the DR cluster is hosted in **one datacenter**.

📄 From the source: they built a **NuGraph analytics plugin** as a JanusGraph analytics package over FoundationDB. It runs inside **Apache Spark** to scan FoundationDB in parallel and write the exported graph to HDFS.

📄 From the source: on their biggest graph, export takes **3 hours** on a Spark cluster with **380 CPU cores** and **3.7 TB memory**.

📄 From the source: a big chunk of making this work was fixing JVM and framework bottlenecks:

- They reduced total export time from **more than 5 hours** to **3 hours** after mitigations.
- Spark UI showed **>10% GC overhead** for almost every executor before the fix.
- Heap dumps and MAT pointed to **Guava cache** internals as the root cause. Replacing Guava with **Caffeine** removed GC overhead and improved performance by **~3×** on a synthetic graph with **160 million vertices** and **800 million edges**.
- A subtle detail: in JanusGraph 0.6.1, a `VertexCache` had only **16 entries**, but `getIfPresent()` was called **3,018,666,935 times**.
- They optimized TinkerPop’s Spark-based export (CloneVertexProgram) to remove unnecessary shuffles, reducing the job from **three stages to two** and improving by **~1.4×–1.5×**.
- They fixed a Spark UI-triggered OOM: `ObjectWritable.toString()` could generate huge strings/arrays when displaying large collections/maps; they changed it to return a smaller string for collections/maps.

📄 From the source: once the graph is exported to HDFS, teams can do quality checks such as detecting **ghost vertices** (no incoming/outgoing edges) and finding vertices whose degree exceeds a threshold (example threshold: **over one million**). They also discuss pruning edges per vertex to keep transactional latency bounded (example threshold: **100** edges).

📄 From the source: for their buyer-follow-seller graph, the degree distribution follows a power-law-like pattern. They report sample points: **344,599** vertices have degree **10**, **6,058** have degree **100**, and **96** have degree **1,000** (both axes in log scale). They include the power-law form \(Y = kX^{-\alpha}\) and its log transform \(\log(Y)=\log(k)-\alpha\log(X)\).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **NuGraph** | eBay’s internal transactional graph database platform described in the post, built on JanusGraph with FoundationDB as backend storage. |
| **Transactional graph database** | A graph database optimized for low-latency reads/writes on small subgraphs, where each query executes under transactional constraints (here: FoundationDB transactions). |
| **JanusGraph** | Open-source graph database layer that stores graph elements on a pluggable KV backend (FoundationDB here) and integrates with Apache TinkerPop. |
| **Apache TinkerPop** | Open-source graph computing stack that defines Gremlin and common graph abstractions like `VertexProgram` and `StarVertex`. |
| **Gremlin** | TinkerPop’s query/traversal language (used for both transactional traversals and some analytics programming models). |
| **FoundationDB (FDB)** | Distributed transactional key/value store used as NuGraph’s backend storage; the post highlights a ~5-second transaction constraint. |
| **Ordered key/value store** | A KV database where keys are kept sorted, enabling efficient range scans over contiguous key intervals. |
| **Key range** | A contiguous interval \([startKey, endKey)\) in an ordered keyspace; used for partitioning and scanning. |
| **Partition (key-range partition)** | A key range managed as a unit by the storage system; used as the parallel scan unit for export. |
| **Disaster Recovery (DR) cluster** | A separate FoundationDB cluster continuously replicating from the primary cluster, used as the export scan target. |
| **Replication lag** | How far behind the DR cluster is from the primary; the post reports ≤ 6 seconds. |
| **HDFS** | Hadoop Distributed File System, the export destination for graph data and downstream ETL/analytics jobs. |
| **Apache Spark** | Distributed compute framework used to parallelize key-range scans and write per-partition output to HDFS. |
| **Spark executor** | A JVM process on a worker node that runs tasks for partitions. |
| **Spark partition** | A unit of parallel work in Spark (input split → tasks → executors). |
| **InputFormat** | Hadoop/Spark API for describing how an input dataset is split (InputSplits) and read (RecordReader). |
| **InputSplit** | Hadoop abstraction for a slice of input assigned to a task (mapped from backend key ranges here). |
| **RecordReader / VertexReader** | Reader that iterates key/value pairs in one split, reconstructing vertices from them. |
| **Resumable iterator** | A scan strategy that checkpoints progress and restarts new transactions when a transaction times out, resuming from the last processed key. |
| **Checkpoint key** | The “last key scanned” marker used to restart a scan without re-reading from the beginning. |
| **JanusGraph encoding** | JanusGraph stores one logical vertex as a sequence of ordered KV entries (id, properties, edges), not as a single row. |
| **Vertex-aware range alignment** | Adjusting scan range boundaries so a vertex’s KV sequence is not split across partitions (avoids duplicates/partial vertices). |
| **Supernode** | A vertex with extremely high degree (the post cites >1,000,000 edges), which creates skew and correctness/perf issues for partitioned export. |
| **Skew** | Uneven work distribution across partitions, often caused by supernodes (one partition becomes enormous). |
| **StarVertex** | TinkerPop object representing a vertex together with its properties and incident edges; the export unit in the post. |
| **GraphSON** | JSON serialization format for graph elements; the post writes one JSON line per `StarVertex` to HDFS. |
| **GRYO** | TinkerPop binary serialization format mentioned as an alternative output encoding to GraphSON. |
| **GC overhead** | Fraction of executor time spent in garbage collection; Spark UI showed >10% overhead before JVM fixes. |
| **Guava cache** | Java caching library whose LRU implementation caused heavy object churn under high-frequency access in JanusGraph’s `VertexCache`. |
| **Caffeine** | Java caching library used to replace Guava; the post reports GC overhead disappeared and throughput improved (~3× on a synthetic graph). |
| **VertexCache** | JanusGraph deserializer cache mapping long ids to schema vertices; small in size but hit billions of times. |
| **Async-profiler** | JVM profiler used to generate flame graphs and identify GC/allocation bottlenecks. |
| **Eclipse MAT** | Memory Analyzer Tool used to inspect heap dumps and identify dominant retainers. |
| **SparkGraphComputer** | TinkerPop component that runs `VertexProgram`s on Spark; optimized by eBay for CloneVertexProgram. |
| **CloneVertexProgram** | TinkerPop program used for exporting/cloning vertices; optimized to reduce Spark stages/shuffles. |
| **Broadcast variable** | Spark mechanism to distribute read-only data; part of TinkerPop’s implementation discussed in the post. |
| **ObjectWritable** | Hadoop/TinkerPop serialization wrapper; its `toString()` caused OOM by materializing huge collections for UI display. |
| **Ghost vertex** | Vertex with no incoming and outgoing edges; used as a data-quality signal after export. |
| **Power-law distribution** | A degree distribution where most vertices have small degree and a small number have very large degree, modeled as \(Y=kX^{-\alpha}\). |

## TL;DR (5 bullets max)

- **📄 Export from a DR cluster**: eBay exports billion-scale graphs by scanning a **FoundationDB DR cluster** (replicating from the primary with **≤6s lag**) so exports do not interfere with online transactional traffic.
- **📄 Transaction limit drives the design**: FoundationDB transactions can’t exceed **~5 seconds**, so the exporter uses a **resumable iterator** (checkpoint last key, restart transaction) for long scans.
- **📄 Parallel scan via Spark + InputFormat**: a JanusGraph analytics plugin maps **FDB key ranges** (`NuGraphBackendPartition`) to **Spark partitions** and reconstructs **TinkerPop `StarVertex`** objects.
- **📄 Correctness hinges on boundaries**: the plugin performs **vertex-aware range alignment** (don’t split one vertex’s encoded KV rows across partitions) and special-cases **supernodes** (>1M edges).
- **📄 JVM fixes were decisive**: replacing Guava with Caffeine removed GC overhead (~3× on a large synthetic graph), plus TinkerPop optimizations reduced stages and avoided UI-triggered OOMs.

## 1. Prerequisites — concepts you need first

### Transactional graph database

**What it is.** 🧠 Engineering knowledge: A transactional graph DB serves vertex/edge reads and writes with transaction-like guarantees (consistency for a small subgraph), aiming for low latency.

**Why it matters here.** 📄 From the source: NuGraph runs each query as a FoundationDB transaction and cannot exceed ~5 seconds. That blocks full scans.

**How it works (tiny worked example).** 💭 Assumption / hypothetical:

- You add an edge `(:User u1)-[:FOLLOWS]->(:Seller s9)` and set `u1.lastFollowedAt`.
- In one transaction you (1) read `u1`, (2) write an edge record for the out-edge, (3) write the matching in-edge, and (4) update the property.

A “read the whole graph” transaction violates the “small bounded work” assumption and will time out (or overload the system).

### JanusGraph + TinkerPop (and what “StarVertex” means)

**What it is.** 🧠 Engineering knowledge: JanusGraph stores graphs on a KV backend and uses Apache TinkerPop for common graph abstractions (Gremlin, `VertexProgram`, `StarVertex`).

**Why it matters here.** 📄 From the source: the exporter reconstructs `StarVertex` objects from KV rows and writes one JSON line per `StarVertex`.

**How it works (tiny worked example).** 💭 Assumption / hypothetical:

```text
StarVertex(u1)
  properties: { country: "IN" }
  outEdges: [ (FOLLOWS, s9), (FOLLOWS, s7) ]
```

### FoundationDB (FDB) and the “5-second transaction” constraint

**What it is.** 🧠 Engineering knowledge: FoundationDB is a distributed, ordered key/value store with transactional APIs.

**Why it matters here.** 📄 From the source: NuGraph queries are FDB transactions and cannot run longer than ~5 seconds.

**How it works (tiny worked example).** 💭 Assumption / hypothetical:

- Transaction 1 scans keys `[A..M)` and checkpoints `lastKey=M-1`.
- Transaction 2 resumes at `nextKey(lastKey)` and scans `[M..Z)`.

That’s the “resumable iterator” pattern.

### Key ranges and partitioning (ordered KV stores)

**What it is.** 🧠 Engineering knowledge: In an ordered KV store, the keyspace is one sorted list; a key range \([start,end)\) is a contiguous slice.

**Why it matters here.** 📄 From the source: FoundationDB partitions by key ranges, and the exporter maps those ranges to Spark partitions.

**How it works (tiny worked example).** 💭 Assumption / hypothetical: Split `[v/000..v/1000)` into 4 scan ranges:

- P0: `[v/000, v/250)`
- P1: `[v/250, v/500)`
- P2: `[v/500, v/750)`
- P3: `[v/750, v/1000)`

### Spark partitions (InputSplit → tasks → executors)

**What it is.** 🧠 Engineering knowledge: Spark turns input splits into partitions and schedules tasks across executors.

**Why it matters here.** 📄 From the source: the exporter uses Hadoop `InputFormat` so each backend key range becomes an `InputSplit` processed by Spark.

**How it works (tiny worked example).** 💭 Assumption / hypothetical: With 4 partitions and 2 executors, Spark schedules tasks so both executors stay busy (e.g., Exec1 handles P0 then P2; Exec2 handles P1 then P3).

### HDFS (and why “one file per Spark partition” matters)

**What it is.** 🧠 Engineering knowledge: HDFS stores large files across nodes; too many small files increases metadata cost.

**Why it matters here.** 📄 From the source: the exporter writes one HDFS file per Spark partition; supernodes can create huge skewed files.

**How it works (tiny worked example).** 💭 Assumption / hypothetical: 1,000 partitions → ~1,000 output files. If one partition contains a supernode, that one file can dominate runtime.

## 2. The problem

### Context and requirements

- 📄 From the source: NuGraph supports real-time relationship analysis, but at large scale teams need validation, topology checks, and analytics.
- 📄 From the source: customers expect full export to HDFS.

### Why transactional execution fails for full-graph analytics

📄 From the source: each query is an FDB transaction, limited to ~5 seconds. Full scans are infeasible, and scanning the primary interferes with online traffic.

### Challenges called out by the source

📄 From the source: (1) separation from online traffic, (2) supernodes, (3) JVM memory management issues.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Online["Online transactional serving"]
    App["Applications"] --> NG["NuGraph (JanusGraph + TinkerPop API)"]
    NG --> FDBP["FoundationDB primary cluster\n(3 datacenters)"]
  end

  subgraph Export["Offline export + ETL"]
    FDBDR["FoundationDB DR cluster\n(1 datacenter, seconds lag)"]
    Spark["Apache Spark cluster\n(executors)"]
    Plug["NuGraph analytics plugin\n(Hadoop InputFormat + VertexReader)"]
    HDFS["HDFS\n(GraphSON JSON lines)"]
    Down["Downstream Spark jobs\n(stats, DW tables, analytics)"]
  end

  FDBP -->|"DR replication"| FDBDR
  Spark --> Plug
  Plug --> FDBDR
  Plug --> HDFS
  HDFS --> Down
```

📄 From the source: eBay exports by scanning the DR cluster (not the primary), using a Spark job with a custom JanusGraph analytics plugin. The plugin maps backend key-range partitions to Spark partitions, performs long scans by restarting short transactions with checkpoints, reconstructs `StarVertex` objects, and writes them as one JSON line each to HDFS.

## 4. How it works — step by step

### Running example: one vertex laid out as FoundationDB key/value rows

💭 Assumption / hypothetical: A vertex `u1` is encoded as these ordered KV rows:

```text
Key                               Value
v/u1/meta                          {label:"User"}
v/u1/prop/country                  "IN"
v/u1/outE/FOLLOWS/s9               {since:"2026-01-01"}
v/u1/outE/FOLLOWS/s7               {since:"2026-03-04"}
```

### Export flow (numbered)

1. 📄 From the source: primary FDB serves online traffic; DR FDB replicates continuously (≤6s lag reported).
2. 📄 From the source: export scans the DR cluster to avoid interfering with online traffic.
3. 📄 From the source: plugin maps backend key ranges (`NuGraphBackendPartition`) to Spark InputSplits.
4. 📄 From the source: VertexReader reconstructs `StarVertex` objects from KV rows.
5. 📄 From the source: resumable iterator checkpoints last scanned key and restarts a transaction after timeout.
6. 📄 From the source: vertex-aware range alignment prevents splitting a vertex across partitions.
7. 📄 From the source: supernode handling ensures a huge vertex spanning multiple ranges is processed together.
8. 📄 From the source: write GraphSON JSON lines to HDFS (one file per Spark partition).
9. 📄 From the source: downstream Spark jobs compute stats and build DW tables.

### Sequence diagram: scanning one Spark partition across the 5-second limit

```mermaid
sequenceDiagram
  participant Exec as Spark executor
  participant IF as HadoopInputFormat
  participant RR as VertexReader (RecordReader)
  participant FDB as FoundationDB DR
  participant H as HDFS

  Exec->>IF: Request next InputSplit
  IF-->>Exec: InputSplit, keyRange [start,end)
  Exec->>RR: createRecordReader(split)
  loop Scan range until end
    RR->>FDB: Begin transaction
    RR->>FDB: getRange(start,end,limit)
    FDB-->>RR: KV batch
    RR->>RR: Decode KV into StarVertex objects
    RR->>H: Append GraphSON line(s)
    alt Transaction times out (about 5s)
      FDB-->>RR: Timeout, transaction too old
      RR->>RR: checkpoint lastKeyScanned
      RR->>RR: start = nextKey(lastKeyScanned)
    end
  end
  RR-->>Exec: Split complete
```

## 5. Deep dive — internals

### 5.1 DR-based isolation (why export doesn’t touch primary)

In simple terms: **export is a full scan**, and full scans are dangerous for a latency-sensitive transactional cluster, so eBay scans a **separate DR replica** instead.

📄 From the source: backup/restore snapshots were too slow to restore (days). DR replication keeps an always-warm copy.

```mermaid
flowchart TD
  P["Primary FDB cluster\n(serves online queries)"] -->|"continuous replication"| D["DR FDB cluster\n(dedicated for scans)"]
  O["Online traffic"] --> P
  X["Offline export scan"] --> D
```

### 5.2 Plugin architecture (InputFormat, splits, and VertexReader)

In simple terms: the exporter teaches Spark “how to read FoundationDB key ranges” by implementing Hadoop’s `InputFormat` and `RecordReader`.

📄 From the source: the analytics package extends JanusGraph’s `HadoopInputFormat`, and implements `getSplits()` and `createRecordReader()`.

```mermaid
flowchart LR
  A["FoundationDB DR\n(ordered KV store)"] -->|"key-range scan"| B["NuGraph analytics plugin"]
  subgraph B["NuGraph analytics plugin"]
    IF["NuGraphBackendInputFormat\n(getSplits)"]
    RR["VertexReader / RecordReader\n(createRecordReader)"]
    ENC["GraphSON encoder\n(StarVertex to JSON line)"]
    IF --> RR --> ENC
  end
  S["Spark executors"] --> IF
  ENC -->|"HDFS files\n(one per Spark partition)"| H["HDFS"]
```

### 5.3 Resumable iterator (stitching short transactions into a long scan)

In simple terms: FoundationDB forces short transactions, so the exporter runs **many short range reads** and remembers where it left off.

📄 From the source: when the iterator fails due to the five-second limit, it catches the exception, starts a new transaction, and continues from the checkpoint (last key scanned).

Worked example (by hand). 💭 Assumption / hypothetical:

- Your split range is `[v/u0, v/u9)`.
- Txn 1 returns up to `v/u2/...` and times out.
- You checkpoint `lastKey = v/u2/...` and restart at `nextKey(lastKey)`.

```mermaid
flowchart TD
  S["startKey"] --> T1["Txn 1 scan"]
  T1 -->|"ok"| CP1["checkpoint lastKey"]
  T1 -->|"timeout"| CP1
  CP1 --> N1["startKey = nextKey(lastKey)"]
  N1 --> T2["Txn 2 scan"]
  T2 --> E["repeat until endKey"]
```

### 5.4 Vertex-aware range alignment (why backend partitions are not enough)

In simple terms: FoundationDB partitions by key ranges, but JanusGraph stores one vertex as **many KV rows**, so a split can cut a vertex in half.

📄 From the source: the backend store is not aware of vertex-level encoded information; unaligned ranges can split a vertex and cause duplicated vertices.

Worked example (misaligned boundary). 💭 Assumption / hypothetical:

```text
... v/u1/meta
... v/u1/prop/country
--- partition boundary here (bad) ---
... v/u1/outE/FOLLOWS/s9
... v/u1/outE/FOLLOWS/s7
... v/u2/meta
```

Recreated conceptually from Figure 3:

```mermaid
flowchart LR
  KV["... v/u1/* (props+edges) ..."] --> CUT["bad boundary splits one vertex"] --> DUP["duplicate or partial StarVertex"]
  KV --> ALIGN["align boundary to vertex prefix"] --> OK["one complete StarVertex"]
```

### 5.5 Supernodes (one vertex spanning multiple backend partitions)

In simple terms: a supernode can span multiple contiguous key ranges, and to reconstruct one vertex you must scan those ranges together.

📄 From the source: some vertices have over one million edges; these supernodes may span multiple partitions and must be assigned to the same Spark partition.

Recreated conceptually from Figure 4:

```mermaid
flowchart LR
  P1["Backend partition P1"] --> SP["Spark partition (merged)"]
  P2["Backend partition P2"] --> SP
  P3["Backend partition P3"] --> SP
  SP --> V["VertexReader emits one StarVertex"]
```

### 5.6 Output model (one file per Spark partition, one line per vertex)

In simple terms: each Spark partition writes one HDFS file; each `StarVertex` becomes one JSON line.

📄 From the source: “Every StarVertex takes one line in JSON format. One HDFS file contains all StarVertex constructed from one Spark partition.”

Tiny example. 💭 Assumption / hypothetical:

```text
/export/run-2026-11-29/part-00017.json
  {"id":"u1",...}
  {"id":"u2",...}
```

### 5.7 JVM memory management: what broke at “billions”

In simple terms: at billion-scale, tiny per-record inefficiencies become massive (allocation churn, GC overhead, shuffles, etc.).

📄 From the source: they saw high GC overhead, TinkerPop inefficiency, OOM in analytics queries, and high memory footprint in the FDB Java client.

Recreated from Figures 6–8 as a symptom→cause→fix summary:

| Symptom | Evidence in the post | Root cause / fix (from the post) |
|---|---|---|
| High GC overhead | Spark UI showed GC overhead >10% on most executors | Heap dump + MAT pointed to Guava; replace Guava with Caffeine |
| Allocation/GC bottleneck | Async-profiler flame graph indicates GC overhead dominates | Remove allocation hot path (cache change) |
| Dominant retainers | MAT histogram highlights `ConcurrentLinkedQueue` | Guava LocalCache recency queue issue |

### 5.8 Guava LRU cache pathology → Caffeine (3× improvement)

In simple terms: Guava’s LRU bookkeeping created object churn at extreme access frequency; Caffeine avoided it.

📄 From the source: cache had 16 entries, but `getIfPresent()` was called 3,018,666,935 times; replacing with Caffeine removed GC overhead and improved ~3× (synthetic 160M vertices, 800M edges).

Worked example (why “small cache” can still be expensive). 💭 Assumption / hypothetical:

If a cache access allocates just 16 bytes on average, then 3.0B calls allocate about 48GB of garbage (which GC must reclaim).

### 5.9 TinkerPop export inefficiency: reducing shuffles/stages

In simple terms: one fewer shuffle stage can yield a big speedup.

📄 From the source: optimizing `SparkGraphComputer` for `CloneVertexProgram` reduced stages from three to two and improved ~1.4×–1.5×.

Visual (conceptual):

```text
Before: Stage 1 -> Stage 2 (shuffle/join) -> Stage 3
After:  Stage 1 -> Stage 2
```

### 5.10 OOM from UI stringification (`ObjectWritable.toString()`)

In simple terms: debug/UI stringification can materialize huge collections and crash the JVM.

📄 From the source: Spark UI could trigger `ObjectWritable.toString()` on huge collections; they shortened the returned value for collections/maps to avoid OOM.

Visual (conceptual):

```text
Huge Collection<Long> -> toString() -> giant String -> OOM
```

### 5.11 Why exported graphs unlock quality checks and analytics

In simple terms: once the whole graph is on HDFS, you can run full-graph jobs cheaply and repeatedly.

📄 From the source: export enables checking ghost vertices, checking high-degree vertices, and running third-party/open-source graph algorithms.

Worked example: ghost vertices. 💭 Assumption / hypothetical: compute vertices with degree 0 by anti-joining `vertices(id)` against `edges(src,dst)`.

## 6. Scaling & performance math

📄 From the source: biggest graph has 15B vertices and 24B edges, exported in ~3 hours on 380 CPU cores and 3.7TB memory.

### Rough throughput (logical elements)

\[
\text{vertices/sec} = \frac{15\times 10^9}{3\times 3600} \approx 1.39\times 10^6
\]
\[
\text{edges/sec} = \frac{24\times 10^9}{3\times 3600} \approx 2.22\times 10^6
\]

### Per-core back-of-envelope

\[
\text{vertices/sec/core} \approx \frac{1.39\times 10^6}{380} \approx 3.65\times 10^3
\]
\[
\text{edges/sec/core} \approx \frac{2.22\times 10^6}{380} \approx 5.84\times 10^3
\]

### What changes at 10× / 100× (conceptually)

💭 Assumption / hypothetical: scaling up by 10× pushes you into non-linear bottlenecks (skew from supernodes, network saturation, HDFS write throughput, and JVM GC behavior). The post’s JVM fixes are exactly what keeps scaling closer to linear.

## 7. Design decisions & alternatives

### DR replication vs backup/restore snapshots

📄 From the source: backup/restore can take days to restore before export starts; DR stays synced with seconds lag.

| Option | Pros | Cons | When it fits |
|---|---|---|---|
| Scan primary | no extra cluster | risks online SLOs | rarely acceptable |
| Backup/restore then scan | point-in-time snapshot | restore can take days | infrequent export |
| DR cluster scan (their choice) | isolation + always-warm copy | extra infra + lag management | frequent export at huge scale |

### Alternative: continuous CDC to an analytics store

🧠 Engineering knowledge: CDC to Parquet/warehouse avoids repeated full scans, but increases complexity (exactly-once, schema evolution, backfills).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| DR lag spikes | DR lag metric | stale export | pause export; scale DR | alerts; capacity plan |
| Frequent timeouts | retry counters | slow/stuck export | reduce batch size; restart | resumable iterator; tune limits |
| Misaligned boundaries | validation detects duplicates | incorrect export | rerun with alignment fix | vertex-aware alignment |
| Supernode skew/OOM | task skew; executor OOM | job failures | isolate/merge ranges; more memory | supernode detection; streaming |
| GC overhead dominates | GC metrics; profiler | throughput collapse | replace cache; reduce allocations | Caffeine; avoid churn |
| Too many HDFS files | file count metrics | NameNode pressure | compaction | tune partition count |
| UI-triggered OOM | executor logs | crash | apply toString fix | cap debug output |

## 9. Critical evaluation

📄 From the source: the DR design cleanly separates OLTP from export, and eBay upstreamed multiple fixes.

💭 Assumption / hypothetical: the blog does not fully specify snapshot consistency semantics (e.g., export at a specific FDB version). If downstream analytics needs a strict point-in-time snapshot, you must define and enforce that.

## 10. Interview angle (Staff / Principal)

### How to present this design

- Lead with the hard constraint: FDB’s ~5-second transactions make full scans impossible on the online path.
- Explain the main architecture move: scan a DR replica to isolate OLTP.
- Emphasize the correctness challenges: vertex boundary alignment and supernode range merging.
- Close with the performance story: profiling → Guava→Caffeine, fewer shuffles, and avoiding UI OOM.

### Follow-up questions (with model answers)

1. **How do you resume a scan without duplicates/gaps?**
   - 🧠 Engineering knowledge: checkpoint last processed key and resume from `nextKey(lastKey)`; keep decode/output idempotent.

2. **Why isn’t an FDB key range a safe record boundary?**
   - 📄 From the source: JanusGraph encodes one vertex across multiple KV rows; the backend does not know vertex boundaries.

3. **Why are supernodes a correctness issue?**
   - 📄 From the source: one vertex can span multiple partitions; if processed separately you can’t reconstruct the vertex.

4. **Why can a 16-entry cache cause major GC overhead?**
   - 📄 From the source: it was hit billions of times; Guava’s per-access bookkeeping created huge allocations.

### Common mistakes

- Scanning the primary cluster and hoping throttling is enough.
- Ignoring alignment and supernode edge cases.
- Trying to tune GC instead of removing allocation hot paths.

## 11. Key insights & reusable patterns

- Run heavy scans on replicas (DR/followers/snapshots), not on latency-critical primaries.
- Implement long scans as resumable iterators with checkpoints.
- Align partition boundaries to logical record boundaries (not storage boundaries).
- Treat supernodes/skew as first-class.
- At billion scale, tiny per-record inefficiencies dominate.

## 12. Common misconceptions

- “KV range scans equal record scans.” Not when records span multiple KV pairs.
- “Small cache means cheap cache.” Not when each access allocates and you have billions of accesses.

## 13. Revision cheat sheet

- DR isolates export from online traffic.
- FDB transaction limit forces resumable scan with checkpoints.
- Vertex-aware alignment prevents duplicates/partial vertices.
- Supernode handling prevents correctness and skew/OOM issues.
- JVM fixes: Guava→Caffeine, fewer shuffles, avoid huge toString.

## 14. Self-test questions

1. Why can’t NuGraph run a full-graph scan as one query?
<details><summary>Answer</summary>
📄 From the source: queries are FoundationDB transactions and can’t run longer than ~5 seconds, so full scans can’t run as one transaction and are unsafe for online traffic.
</details>

2. What is a resumable iterator checkpoint?
<details><summary>Answer</summary>
📄 From the source: it is the “last key being scanned” used to start a new transaction and continue scanning after a timeout.
</details>

3. What bug does vertex-aware range alignment prevent?
<details><summary>Answer</summary>
It prevents splitting one vertex’s multi-row KV encoding across partitions, which would otherwise produce duplicate or partial decoded vertices.
</details>

4. Why must supernode ranges be assigned to the same Spark partition?
<details><summary>Answer</summary>
📄 From the source: a supernode can span multiple contiguous key ranges, so you must scan those ranges together to reconstruct one vertex correctly.
</details>

5. Name two JVM-related fixes from the post.
<details><summary>Answer</summary>
📄 From the source: replace Guava with Caffeine to remove GC overhead, optimize SparkGraphComputer for CloneVertexProgram to reduce stages, and shrink ObjectWritable.toString to avoid OOM.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | NuGraph built on JanusGraph + FoundationDB; queries are transactions | 📰 retelling; Keywords; §1 prerequisites |
| Intro numbers | Largest graph: >15B vertices, 24B edges | 📰; §6 scaling math |
| Intro result | Export takes 3 hours on 380 cores and 3.7TB memory | 📰; §6 |
| Motivation challenge 1 | Separate offline export from online traffic | 📰; §5.1; failures table |
| Motivation challenge 2 | Supernodes >1M edges cause skew/OOM | 📰; §5.5; failures table |
| Motivation challenge 3 | JVM issues at billion scale | 📰; §5.7–5.10 |
| Key benefits | Export enables ghost vertices + high-degree checks | 📰; §5.11 |
| Solution: snapshot restore drawback | Backup/restore restore time can be days | 📰; §5.1; §7 |
| Solution: DR replication | DR cluster sync lag ≤6s; primary in 3 DCs, DR in 1 | 📰; §3; §5.1 |
| Figure 1 | DR cluster architecture for export | §3 diagram; §5.1 diagram |
| Solution: resumable iterator | Restart txn on timeout; resume from last key | §4 steps; §5.3 |
| Solution: key ranges to Spark partitions | FDB partitions are key ranges; map to Spark partitions | §1 key ranges; §4 steps; §5.2 |
| Figure 2 | Plugin: InputFormat → RecordReader → GraphSON → HDFS | §5.2 diagram |
| Figure 3 | Vertex-aware boundary alignment to avoid duplicates | §5.4 worked example + diagram |
| Figure 4 | Supernode spans partitions; merge into one Spark partition | §5.5 diagram |
| ETL pipeline section + Figure 5 | End-to-end pipeline; downstream stats + DW tables | §3; §4; §5.11 |
| JVM: GC overhead + Figures 6–8 | Spark UI GC >10%; profiler + MAT point to Guava | 📰; §5.7 |
| JVM: Guava→Caffeine fix | Replace Guava with Caffeine; ~3× improvement; 16 entries; 3,018,666,935 calls | 📰; §5.8 |
| JVM: TinkerPop optimization | Reduce stages 3→2; 1.4×–1.5× benefit | 📰; §5.9 |
| JVM: ObjectWritable.toString OOM | Shorten toString for collections/maps | 📰; §5.10 |
| Graph structure analysis | Ghost vertices; prune to threshold 100; power law + sample points | 📰; §5.11 |
| Conclusions | In production since early 2023; techniques: DR isolation, supernodes, JVM fixes | 📰; §11 patterns |

## References

- eBay Innovation. [How We Export Billion-Scale Graphs on Transactional Graph Databases](https://innovation.ebayinc.com/stories/how-we-export-billion-scale-graphs-on-transactional-graph-databases/). Nov 15, 2023.
- JanusGraph docs. [JanusGraph documentation](https://docs.janusgraph.org/).
- FoundationDB docs. [Developer guide (long-running transactions)](https://apple.github.io/foundationdb/developer-guide.html).
- FoundationDB docs. [Read and write path (why 5 seconds exists)](https://apple.github.io/foundationdb/read-write-path.html).
- Apache TinkerPop. [Gremlin reference (GraphSON, GRYO, VertexProgram)](https://tinkerpop.apache.org/docs/current/reference/).
- Apache Spark. [Spark broadcast variables](https://spark.apache.org/docs/latest/rdd-programming-guide.html#broadcast-variables).
- Google Guava issue. [Guava LocalCache recencyQueue memory issue #2408](https://github.com/google/guava/issues/2408).
- JanusGraph PR. [Replace Guava cache with Caffeine](https://github.com/JanusGraph/janusgraph/pull/3188).
- Apache TinkerPop PR. [Optimize CloneVertexProgram through SparkGraphComputer](https://github.com/apache/tinkerpop/pull/1885).
- Apache TinkerPop PR. [Shrink the content of ObjectWritable.toString()](https://github.com/apache/tinkerpop/pull/2050).
