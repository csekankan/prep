# PostgreSQL Indexes for Columnstore (Hypercore TAM) — Explained

> **Source:** [PostgreSQL indexes for columnstore](https://www.timescale.com/blog/postgresql-indexes-for-columnstore) · TigerData (TimescaleDB) · 2025-03
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** fetched directly from local cache; images not captured, diagrams recreated from text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: TimescaleDB (now Tiger Data) has a “hypercore” storage engine meant for real-time analytics. The high-level idea is hybrid storage: **hot data** lives in a row store to ingest fast, and then as data “cools” (gets older) it is moved into a **column store** that is compressed and optimized for analytics.

📄 From the source: Before this change, moving data into the columnstore came with a painful trade-off: you effectively lost the ability to use normal PostgreSQL indexes (like B-tree or hash) on that compressed columnar data. That made highly selective operations on historical data slow and I/O heavy:

- Looking up one specific record by an ID (for example a UUID) could require scanning a huge amount of compressed data.
- Enforcing uniqueness (unique constraints / primary keys) during backfill inserts into historical chunks could become extremely expensive because conflict checks would need scans + decompression.
- Upserts (insert-or-update) into older data would also degrade for the same reason.

📄 From the source: TimescaleDB 2.18 introduces **Early Access** support for standard PostgreSQL **B-tree** and **hash** indexes in the columnstore, and the benchmarks are dramatic:

- **Point lookup queries** to retrieve a single record: **1,185× faster**.
- **Inserts** when checking unique constraints: **224.3× faster**.
- **Upserts**: **2.6× faster**.
- **Range queries** (example shown is an anomaly-detection filter): **4.5× faster**.

📄 From the source: Concretely, for a point lookup using a hash index on a UUID key, the blog reports **10.9 ms vs. 12,915 ms** (with hypercore TAM + hash index vs without that path), i.e. **1,185× faster**. They also note that in that scenario, a B-tree index was “slightly slower” than hash at **12.57 ms**.

📄 From the source: For uniqueness enforcement during inserts, the blog reports **289,139 ms → 1,289 ms** (**224.3× faster**). For upserts, **24,805 ms → 9,520 ms** (**2.6× faster**). For the anomaly-detection-like query, **63.3 ms → 14 ms** (**4.5× faster**).

📄 From the source: Under the hood, they achieve this by using PostgreSQL’s **pluggable storage interfaces**:

- **IAM (Index Access Method)**: the interface and implementation of index types like B-tree and hash.
- **TAM (Table Access Method)**: the interface between PostgreSQL’s executor and the table storage format.

📄 From the source: The key move is introducing a new **hypercore TAM** for their columnstore so PostgreSQL can build and scan indexes over columnar/compressed data while still using PostgreSQL’s standard IAMs.

📄 From the source: The blog explains why this mattered. Previously, for columnstore they used the default **heap TAM** and stored columnar data via PostgreSQL **TOAST** as “compressed arrays”. Queries then needed a custom scan node (**DecompressChunk**) to turn those opaque compressed values into normal tuples. That made indexing via the heap TAM “not very useful” because an index would effectively be on the compressed representation, not the original values.

📄 From the source: With hypercore TAM, decompression happens “behind the scenes” inside the table access method. That lets PostgreSQL use its normal machinery for:

- Indexing (build + index scans),
- Statistics collection,
- Enforcing constraints,
- Locking tuples “by reference”.

📄 From the source: They still use custom scan nodes for analytical performance optimizations (vectorized filtering and aggregation). But the baseline PostgreSQL sequential scan and index scan nodes can now work directly against the columnstore too.

📄 From the source: The blog then shows how to use it. You create a normal hypertable, set the access method to `hypercore`, configure columnstore parameters (`timescaledb.orderby`, `timescaledb.segmentby`), and add a policy to move chunks older than some interval (example: 1 day) to columnstore. Index creation uses standard PostgreSQL syntax (`CREATE INDEX ... USING hash`, `CREATE UNIQUE INDEX ...`).

📄 From the source: Important operational detail: the access method configured for the hypertable is applied only to **new chunks**. To change the access method for an existing chunk, you `ALTER TABLE` that specific chunk.

📄 From the source: For the benchmark, they generate a **100 million-row** dataset representing an IoT “readings” application. They run each query **20 times** with/without hypercore TAM and take the **average**.

📄 From the source: Finally, the blog gives the guidance: indexes on compressed data are great when you need fast lookups on non-`SEGMENTBY` keys (like UUIDs), when query latency on compressed data is a bottleneck, or when you frequently update backfill historical data and need fast uniqueness enforcement. But it comes with a trade-off: **more storage** due to index structures; and for workloads dominated by aggregations/range scans that already benefit from columnstore min/max indexes or `SEGMENTBY`, indexes may not help much.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| TigerData / TimescaleDB | The company/product name transition noted in the blog, the database is still TimescaleDB but branding is Tiger Data. |
| TimescaleDB | A PostgreSQL extension focused on time-series and real-time analytics, adding hypertables, chunking, compression, and the hypercore engine described here. |
| PostgreSQL | The underlying database system whose executor, planner, and extensibility interfaces (TAM/IAM) are leveraged by hypercore. |
| Hypercore | TimescaleDB’s hybrid storage approach, a rowstore for hot ingestion plus a compressed columnstore for analytics, with automatic “cooling” movement. |
| Row store (row-oriented storage) | Stores full rows together, optimized for point updates/inserts and fetching many columns of a single row. |
| Column store (column-oriented storage) | Stores each column separately, optimized for scanning/aggregating a few columns across many rows, often combined with compression. |
| Hot / cold data | Operational shorthand: hot data is recently written and frequently updated, cold data is older and mostly read/aggregated. |
| Hypertable | TimescaleDB abstraction that partitions a logical table into many physical “chunks” along a time dimension (here: `uploaded_at`). |
| Chunk | A physical partition of a hypertable covering a time range, used for pruning, compression, and policy-based tiering to columnstore. |
| Columnstore policy | A background policy that automatically moves chunks older than an interval (example: 1 day) from rowstore to columnstore. |
| `timescaledb.orderby` | Columnstore configuration that defines an order for the compressed representation (helps compression and predicate pushdown). |
| `timescaledb.segmentby` / `SEGMENTBY` | Columnstore configuration that groups rows by one or more keys into “segments” so queries filtering on that key can skip unrelated segments. |
| Segment (compressed segment) | A group of rows within a compressed chunk that share the same `SEGMENTBY` key(s), compressed together so they can be decompressed independently. |
| Compressed chunk | A chunk that has been converted into columnar, compressed storage; physically different from the rowstore representation. |
| Index | A secondary data structure mapping key values to row locations, used to avoid scanning large portions of the table. |
| B-tree index | PostgreSQL’s default index type, a balanced tree supporting equality and range predicates in \(O(\log n)\) key comparisons. |
| Hash index | An index mapping keys to buckets via a hash function, optimized for equality lookups with amortized \(O(1)\) access, but not ranges. |
| Unique constraint / primary key | Declarative rule enforcing uniqueness; PostgreSQL enforces it via a unique index (commonly B-tree). |
| Point lookup | A highly selective query that fetches one row (or very few rows) by key, e.g. `WHERE metric_uuid = <uuid>`. |
| Range query | A query filtering a column by inequality/range predicates, e.g. `temperature > 52.5`. |
| Partial index | An index built only over rows matching a predicate (e.g. `WHERE temperature > 52.5`), shrinking index size and speeding matching queries. |
| Upsert | `INSERT ... ON CONFLICT DO UPDATE`, which must find conflicts (via a unique index) and then update existing rows. |
| Backfill | Writing late-arriving or re-sent historical data into old time ranges, often requiring deduplication/uniqueness checks. |
| PostgreSQL planner | The component that chooses query execution strategies (sequential scan vs index scan, etc.) based on costs and statistics. |
| PostgreSQL executor | The runtime that executes the chosen plan nodes and calls into TAM/IAM implementations to fetch tuples and index entries. |
| IAM (Index Access Method) | PostgreSQL interface + implementations for index types (B-tree, hash, GIN, BRIN); Timescale uses standard IAMs. |
| TAM (Table Access Method) | PostgreSQL interface + implementations for table storage formats (heap by default); Timescale adds `hypercore` TAM for columnstore. |
| Heap TAM | The default PostgreSQL table access method for row-oriented heap storage. |
| TOAST | PostgreSQL mechanism for storing large values out-of-line; the blog mentions using it to store compressed column arrays under heap TAM. |
| `DecompressChunk` scan node | TimescaleDB’s custom scan node that decompresses columnar data on the fly when the heap TAM path returns opaque compressed values. |
| Tuple locking by reference | PostgreSQL’s need to lock/update rows identified by a table reference (like a TID/CTID); the blog says hypercore TAM supports this. |
| Vectorized filtering / aggregation | Analytical execution optimizations (SIMD-ish processing of batches) mentioned as continuing to use custom scan nodes. |
| Early Access | Feature maturity level called out by the blog for columnstore indexes support. |
| Sparse min/max index | TimescaleDB’s earlier (2.15) columnstore optimization: store min/max per block/segment to skip blocks for range-like predicates. |
| IOPS | Storage I/O operations per second; used in the blog as an intuition for why scan+decompress hurts. |

## TL;DR (5 bullets max)

- **Hypercore TAM lets PostgreSQL build and scan B-tree/hash indexes on compressed columnstore data**, so point lookups and uniqueness checks on “cold” data stop requiring scans + decompression.
- **Benchmarks in the blog**: point lookup **10.9 ms vs 12,915 ms (1,185×)**, inserts with uniqueness **289,139 ms → 1,289 ms (224.3×)**, upserts **24,805 ms → 9,520 ms (2.6×)**, range/anomaly query **63.3 ms → 14 ms (4.5×)**.
- **Mechanism**: use PostgreSQL’s pluggable interfaces — standard **IAMs** (B-tree, hash) + a new **hypercore TAM** that hides decompression behind the table API.
- **Operational model**: use `ALTER TABLE ... SET ACCESS METHOD hypercore` on hypertables; chunks converted to columnstore rebuild indexes; the access method applies only to new chunks unless you alter specific old chunks.
- **Trade-off**: faster selective operations on compressed data, but higher storage usage from index structures; for pure analytics scans, columnstore min/max and `SEGMENTBY` may already be enough.

## 1. Prerequisites — concepts you need first

### Row store vs column store (and why hybrid engines exist)

**What it is (plain words):** A row store keeps each row’s columns together on disk/pages. A column store keeps each column’s values together (often in large compressed runs).

**Why it matters here:** The whole story is “hot rows in rowstore, cold data in columnstore.” Indexing and point lookups feel natural in a row store, but can be awkward in a compressed column store unless the storage layer can fetch and decompress only what’s needed.

**How it works (tiny worked example):**

```text
Example table: readings(metric_uuid, uploaded_at, device_id, temperature)

Row-store page (conceptual):
  [uuidA, t1, 7, 51.2] [uuidB, t2, 7, 49.8] [uuidC, t3, 8, 52.9] ...

Column-store (conceptual):
  metric_uuid:  [uuidA, uuidB, uuidC, ...]
  uploaded_at:  [t1,    t2,    t3,    ...]
  device_id:    [7,     7,     8,     ...]
  temperature:  [51.2,  49.8,  52.9,  ...]
```

If your query is “average temperature per device over a day”, a column store can scan only `device_id` + `temperature` and skip decompressing other columns. If your query is “fetch row where `metric_uuid = uuidB`”, a naïve column store might still need to scan a lot of `metric_uuid` values (and potentially decompress many blocks) unless it has an index-like structure.

### Compressed chunks and segments (why “decompress only the relevant segment” is huge)

**What it is:** TimescaleDB hypertables are partitioned into chunks (time ranges). When a chunk is moved to the columnstore, it is compressed. Within a compressed chunk, rows can be grouped into **segments** based on `SEGMENTBY` keys.

**Why it matters here:** The blog’s key performance claim is that indexes can allow **direct lookups** that only decompress the relevant compressed segment, not the whole chunk.

**How it works (tiny worked example):**

```text
Example: segmentby = location_id

Compressed chunk contains segments:
  segment(location_id=10): rows 0..999 compressed together
  segment(location_id=11): rows 0..1100 compressed together
  segment(location_id=12): rows 0..980 compressed together

Query: WHERE location_id = 11 AND metric_uuid = <uuid>
  -> system can jump to segment(11), then search within it (and maybe index helps skip further)
```

Even if the table is huge (100 million rows in the blog), if each segment is independently decompressible, then “touch 1 segment” vs “touch thousands of segments” can easily be orders of magnitude in CPU time + I/O.

### B-tree vs hash indexes (what each accelerates)

**What it is:** B-trees maintain keys in sorted order in a balanced tree. Hash indexes compute a hash and route lookups to a bucket.

**Why it matters here:** The blog uses a **hash index** for UUID point lookups (`=`) and B-tree/unique indexes for uniqueness enforcement and some range/anomaly queries.

**How it works (tiny worked example):**

```text
Example keys: [10, 20, 30, 40, 50]

B-tree supports:
  WHERE key = 30            -> traverse tree to leaf containing 30
  WHERE key BETWEEN 20 AND 40 -> traverse to 20 then scan leaves until 40

Hash index supports:
  WHERE key = 30 -> bucket(hash(30)) -> find exact matches
  WHERE key > 30 -> not supported efficiently (must scan buckets)
```

So for `WHERE metric_uuid = <uuid>`, hash is a strong fit; for `WHERE temperature > 52.5`, B-tree can help (and a partial B-tree can help even more).

### PostgreSQL’s TAM and IAM interfaces (why “pluggable” is the enabler)

**What it is:** PostgreSQL separates “what an index does” (IAM) from “how table tuples are stored and retrieved” (TAM). Index code calls table code via a stable interface.

**Why it matters here:** The blog’s solution is not “invent a new index.” It’s “make the table access layer for the columnstore look like a normal table to PostgreSQL,” so standard B-tree and hash IAMs can operate on columnstore data.

**How it works (tiny worked example):**

```text
Example interaction when building an index:
  B-tree IAM asks TAM: "give me tuples and their key values"
  TAM implementation decides how to fetch/decompress/interpret stored data
  IAM inserts (key -> tuple reference) into index pages
```

If the TAM returns opaque “compressed blobs” instead of logical column values, the IAM can’t build a meaningful index on the logical values. That’s exactly the pain the blog calls out with the heap TAM + TOAST approach.

### Hypertable partition keys and uniqueness (why you must include the partition key)

**What it is:** Timescale hypertables are partitioned by a time column (and optionally space dimensions). Uniqueness must be enforceable across partitions, so Timescale requires that a unique constraint includes the partition key.

**Why it matters here:** The blog mentions: “a `UNIQUE` constraint on a hypertable must include [the partition key].” If you don’t, you can’t rely on uniqueness checks to be correct.

**How it works (tiny worked example):**

```sql
-- Example: hypertable partitioned by uploaded_at
-- Good: uniqueness includes uploaded_at
CREATE UNIQUE INDEX ON readings(metric_uuid, uploaded_at);

-- Bad (conceptual): uniqueness does NOT include uploaded_at
-- Could allow duplicates across chunks or make enforcement impractical
CREATE UNIQUE INDEX ON readings(metric_uuid);
```

This shapes how the blog defines primary keys and why uniqueness enforcement in compressed chunks matters for inserts/upserts/backfills.

## 2. The problem

📄 From the source: TimescaleDB’s hypercore is meant to avoid “two-database” architectures (OLTP DB + OLAP DB + ETL lag). It wants to ingest fast and query analytics fast in the same PostgreSQL-based system.

**Functional requirements (implied by the blog’s examples):**

- Fast ingestion into a time-partitioned table (`readings`) with late-arriving/backfill data.
- Ability to run analytics scans on compressed historical data (typical columnstore workload).
- Ability to still do “transactional-like” operations on historical data:
  - Look up a single record by ID.
  - Enforce uniqueness quickly (dedupe backfills).
  - Perform upserts into older time ranges.

**Non-functional requirements (made explicit by the benchmark framing):**

- Avoid full-table / full-chunk scans for highly selective queries on cold data.
- Avoid decompressing large amounts of data just to check conflicts or retrieve one row (reduce I/O spikes and CPU).
- Keep compatibility with PostgreSQL semantics (constraints, locking, planner).

**What broke in the old design:**

📄 From the source: Timescale previously made the columnstore work under PostgreSQL’s default heap TAM by storing columnar data in TOAST as “compressed arrays” and then inserting a custom scan node (`DecompressChunk`) in query plans to produce normal tuples.

📄 From the source: The problem is that “indexing this compressed data through the heap TAM is not very useful,” because the heap TAM path only sees opaque compressed values. That blocks standard PostgreSQL IAMs from building/using indexes on the original logical column values.

**Why the new design is necessary:**

📄 From the source: Without indexes on compressed columnstore data, point lookups, uniqueness enforcement, and upserts on cold/historical data become slow because they degrade to scan + filter + decompress patterns. The blog positions this as a major limitation of many columnar/OLAP databases.

## 3. The solution at a glance

**One-paragraph summary:** TimescaleDB 2.18 adds a new table access method, **hypercore TAM**, that makes columnstore storage look like a normal PostgreSQL table to the rest of PostgreSQL. Standard index access methods (B-tree and hash) can then build indexes on logical column values and do index scans. The TAM handles “translate index tuple references into the right compressed segment and decompress just enough to return/update the row,” while Timescale can still use custom vectorized scan nodes for heavy analytics.

```mermaid
flowchart TD
  Q[SQL query] --> P[PostgreSQL planner]
  P --> E[PostgreSQL executor]

  subgraph IAM["Index access method (IAM)"]
    BT["B-tree IAM"]
    H["Hash IAM"]
  end

  subgraph TAM["Table access method (TAM)"]
    Heap["heap TAM (rowstore)"]
    Hyper["hypercore TAM (columnstore + rowstore)"]
  end

  E -->|sequential scan| Heap
  E -->|index scan| IAM
  IAM -->|"TAM API: fetch tuples"| Heap
  IAM -->|"TAM API: fetch tuples"| Hyper

  Hyper --> RS["Rowstore chunks (hot)"]
  Hyper --> CS["Columnstore chunks (cold, compressed)"]
  RS -->|"cooling policy"| CS
```

## 4. How it works — step by step

### Running example: IoT `readings` hypertable with “cooling” to columnstore

📄 From the source: The blog uses a `readings` table representing an IoT workload and moves chunks older than 1 day into the columnstore.

**Schema + hypertable setup (from the source, lightly re-formatted):**

```sql
create table readings (
  metric_uuid uuid default gen_random_uuid(),
  created_at timestamptz not null,
  uploaded_at timestamptz not null,
  location_id integer references locations (location_id),
  device_id integer references devices (device_id),
  temperature float,
  humidity float
);

select create_hypertable(
  'readings',
  by_range('uploaded_at')
);

alter table readings
set access method hypercore
set (
  timescaledb.orderby = 'created_at',
  timescaledb.segmentby = 'location_id'
);

CALL add_columnstore_policy(
  readings,
  interval '1 day'
);
```

### What happens at runtime (numbered flow)

1. **Ingest (hot path)**: New rows for “today” go into **rowstore** chunks (heap-like behavior, fast inserts).
2. **Cooling**: A background policy converts chunks older than 1 day from rowstore into **compressed columnstore** representation.
3. **Index definition**: You create indexes using normal PostgreSQL syntax (hash for UUID lookups, B-tree/unique for constraints).
4. **Chunk conversion + index rebuild**: 📄 From the source: when chunks are converted, indexes “will be rebuilt” for columnstore chunks under hypercore TAM.
5. **Query execution**:
   - If the planner chooses an **index scan**, the IAM searches the index structure and then asks the TAM to fetch matching tuples by reference.
   - Under hypercore TAM, fetching by reference means: locate the right compressed chunk + segment, decompress only what’s needed, return the tuple.
6. **Updates/upserts**: Conflict detection uses the unique index to find the row by reference, then the TAM supports locating/locking/updating it.

### Sequence diagram: point lookup with and without the “indexable columnstore” path

```mermaid
sequenceDiagram
  participant App as Application
  participant Planner as PostgreSQL planner
  participant Exec as PostgreSQL executor
  participant Index as Hash index (IAM)
  participant TAM as hypercore TAM
  participant CS as Columnstore chunk (compressed)

  App->>Planner: SELECT ... WHERE metric_uuid = <uuid>
  Planner->>Exec: choose plan, index scan when available
  Exec->>Index: probe key in hash index
  Index->>TAM: fetch tuple by reference
  TAM->>CS: locate compressed segment for tuple
  CS-->>TAM: decompress minimal data for tuple
  TAM-->>Exec: return tuple
  Exec-->>App: row result
```

## 5. Deep dive — internals

### Why indexes over compressed data are hard in many columnstores

In simple terms: **compression wants big, opaque blocks**, but **indexes want stable, logical keys and row references**. If your execution layer can’t map “key → row” without decompressing everything, you can’t get rowstore-like point lookups on cold data.

| Pressure | What compression wants | What indexing wants |
|---|---|---|
| Layout | Big contiguous blocks for each column | Efficient key search structure |
| Access | Decompress in batches for scans | Jump to a specific row quickly |
| References | Rows aren’t “physical tuples” anymore | Stable tuple identifiers / references |

🧠 Engineering knowledge: Many columnstores solve this with per-block dictionaries, zone maps (min/max), or specialized “late materialization” schemes. The blog’s point is that Timescale can now reuse PostgreSQL’s index ecosystem by making the columnstore table look indexable via TAM.

### The “old” columnstore approach: heap TAM + TOAST + `DecompressChunk`

In simple terms: Timescale previously stored columnar compressed arrays as TOASTed values in a heap table, then inserted a custom scan node to decompress those arrays into normal rows during query execution.

📄 From the source: “To make the heap TAM work with the columnstore, we use PostgreSQL’s TOAST to store columnar data as compressed arrays.”

📄 From the source: “TimescaleDB modifies the PostgreSQL query plan by adding a custom scan node (DecompressChunk) that decompresses the data on the fly.”

```mermaid
flowchart LR
  Q[Query] --> P[Planner]
  P -->|"rewrite plan"| DC[DecompressChunk scan node]
  DC --> Heap[heap TAM]
  Heap --> Toast[TOAST: compressed column arrays]
  DC --> Out[rows to upper plan nodes]
```

📄 From the source: “Indexing this compressed data through the heap TAM is not very useful, as it would index only the compressed values, not the original data.”

🧠 Engineering knowledge: This mismatch happens because an IAM building an index expects to see the logical key values for each row. If the table layer hands it an opaque compressed array, the IAM can only index that blob (which doesn’t match query predicates on logical columns).

### The new approach: hypercore TAM hides decompression behind the TAM API

In simple terms: hypercore TAM makes PostgreSQL believe it’s working with normal tuples, while internally it translates “tuple reference” into “compressed segment + offset” and decompresses only what is required.

📄 From the source: “TimescaleDB 2.18 changes the game by introducing PostgreSQL indexes support in columnstore with the help of a new table access method: hypercore TAM.”

📄 From the source: “The new table access method handles decompression behind the scenes, enabling PostgreSQL to use its standard interfaces for indexing, statistics collection, enforcing constraints, and locking tuples by reference.”

```mermaid
flowchart TD
  IAM[B-tree or hash IAM] -->|"TAM API: build index / fetch tuple"| Hyper[hypercore TAM]
  Hyper -->|hot chunk| Row[Rowstore representation]
  Hyper -->|cold chunk| Col[Columnstore representation]
  Col --> Seg[Compressed segments]
  Hyper -->|returns logical key values| IAM
```

🧠 Engineering knowledge: The crucial contract is: when IAM asks for tuples/keys, the TAM must produce them in the same logical format as heap tables. When IAM produces a “tuple reference” in the index, the TAM must later be able to resolve that reference efficiently back to the stored data for index scans, locking, and updates.

### What “rebuild indexes as chunks convert” implies (and why it’s operationally important)

In simple terms: once a chunk changes physical representation (rowstore → columnstore), the old index entries can’t necessarily point at the same physical locations, so the system must rebuild index data for that chunk.

📄 From the source: “If your hypertable uses hypercore TAM, those indexes will be rebuilt as chunks are converted from the rowstore to the columnstore and used by the PostgreSQL query planner when querying data in both the rowstore and columnstore.”

**Worked operational example (step-by-step):**

```text
Example steps for one chunk:
Step 1: Chunk C1 exists in rowstore. Index I1 is built over row tuples.
Step 2: Columnstore policy converts C1 to compressed segments.
Step 3: Index I1 entries for C1 must now reference (segment_id, row_offset) not heap tuple IDs.
Step 4: Planner can now choose an index scan that hits C1 even though it is compressed.
```

This is why the blog also warns that the access method configured on the hypertable applies only to **new chunks**, and you may need to update existing chunks manually.

### Benchmarks: what exactly was measured

In simple terms: the blog runs the same queries repeatedly on a 100M-row `readings` hypertable, compares “columnstore without hypercore TAM” vs “columnstore with hypercore TAM + indexes”, and reports average times.

📄 From the source: “generated a 100 million-row dataset”

📄 From the source: “ran queries 20 times ... and took the average of all executions.”

| Benchmark case | What changes | Reported result |
|---|---|---|
| Point lookup by UUID | Add `hypercore` TAM + hash index | 1,185× faster, **10.9 ms vs. 12,915 ms** |
| Point lookup by UUID (B-tree) | Use B-tree instead of hash | **12.57 ms** (slightly slower than hash) |
| Insert with uniqueness check | Use B-tree unique index on compressed data | 224.3× faster, **289,139 ms → 1,289 ms** |
| Upsert | Use index to locate conflicts in compressed data | 2.6× faster, **24,805 ms → 9,520 ms** |
| Range/anomaly query | Use partial B-tree index | 4.5× faster, **63.3 ms → 14 ms** |

### How point lookups get 1,185× faster: scan+decompress vs index+targeted-decompress

In simple terms: without an index, the system must search for the UUID by scanning and filtering a large dataset, which can force lots of I/O and decompression. With a hash index + hypercore TAM, it can jump directly to the right compressed segment and decompress only that small slice.

📄 From the source: “Without an index, the query requires scanning and filtering the entire dataset”

📄 From the source: “a hash index on `metric_uuid` allows for a direct lookup, significantly improving performance by decompressing only the relevant data segment.”

**The query (from the source):**

```sql
SELECT
  created_at,
  device_id,
  temperature
FROM readings
WHERE metric_uuid = 'dd19f5d3-d04b-4afc-a78f-9b231fb29e52';
```

**Two execution shapes (conceptual):**

```text
Without index:
  for each compressed segment S in all chunks:
    decompress metric_uuid column for S (and maybe other columns)
    check equality, keep matches

With hash index (hypercore TAM):
  bucket = hash(uuid)
  locate entry -> tuple reference -> (chunk, segment, offset)
  decompress only that segment and materialize one row
```

💭 Assumption / hypothetical: If a full scan touches 10,000 compressed segments and each segment requires at least one I/O + some CPU decompression, shaving that down to “touch ~1 segment” can plausibly yield ~\(10^3\)× improvement, consistent with **10.9 ms vs 12,915 ms** reported.

### Why uniqueness enforcement can dominate inserts (and why 224.3× matters)

In simple terms: `INSERT ... ON CONFLICT DO NOTHING` must check whether a conflicting key exists. Without a usable index on compressed data, the system may need to scan and decompress large amounts of historical data to be sure there is no conflict.

📄 From the source: “Primary constraints are enforced through unique indexes, making conflict checks fast. Without an index, verifying uniqueness would require scanning and decompressing potentially large amounts of data, significantly slowing inserts and consuming excessive IOPS.”

**The conflict-checking pattern (from the source):**

```sql
INSERT INTO readings VALUES (...) ON CONFLICT (device_id, created_at) DO NOTHING;
```

📄 From the source: “Our benchmarks showed 224.3x faster inserts ... from 289,139 ms to 1,289 ms.”

🧠 Engineering knowledge: This is the classic reason rowstores rely on unique indexes for constraint enforcement. The new part here is bringing that behavior to compressed columnstore data without “decompress everything.”

### Upserts: why 2.6× is still meaningful (even if not 1,185×)

In simple terms: an upsert does both conflict detection and, on conflict, an update write path. The update work sets a floor on latency, so you typically see less dramatic speedups than pure lookups.

📄 From the source: “Our benchmarks showed 2.6x faster upserts ... from 24,805 ms to 9,520 ms.”

**The upsert pattern (from the source):**

```sql
INSERT INTO readings VALUES (...)
ON CONFLICT (device_id, created_at)
DO UPDATE SET temperature = EXCLUDED.temperature;
```

🧠 Engineering knowledge: Even with perfect conflict detection, updating a row inside a compressed columnstore can require rewriting a segment or maintaining a delta store, depending on implementation. The blog doesn’t describe those internals, so treat “update cost exists” as general DB knowledge, not a Timescale-specific claim.

### Range/anomaly query: partial B-tree index vs sparse min/max

In simple terms: a sparse min/max index can skip blocks that definitely don’t contain values above a threshold, but a B-tree index can directly enumerate the qualifying rows more precisely. A partial index makes the B-tree smaller by indexing only “interesting” rows.

📄 From the source: “With the existing columnstore sparse min/max index, the query takes 63.3 ms ... and only 14 ms with the B-tree index above, so 4.5x faster.”

**Query + index (from the source):**

```sql
SELECT
  device_id,
  COUNT(temperature)
FROM readings
WHERE temperature > 52.5
GROUP BY device_id;

CREATE INDEX ON readings (temperature) where temperature > 52.5;
```

| Technique | What it does well | What it doesn’t do |
|---|---|---|
| Sparse min/max | Quickly skip blocks that can’t match ranges | Still must scan within candidate blocks |
| B-tree | Quickly locate keys in order and fetch matching tuple refs | Costs storage and maintenance |
| Partial B-tree | Smaller/faster B-tree for a subset predicate | Only helps queries matching predicate |

## 6. Scaling & performance math

📄 From the source: Dataset size is 100,000,000 rows. The blog calls it “relatively small” but “enough to demonstrate the benefits.”

💭 Assumption / hypothetical: Suppose each row (logical) averages 40 bytes for the queried columns (`metric_uuid`, `created_at`, `device_id`, `temperature`) after compression metadata, but stored compressed in columnar form with segments. The exact size isn’t given; we’ll focus on how work scales.

### Why scans explode with scale (even with compression)

💭 Assumption / hypothetical: If a scan must examine all 100M UUIDs to find one UUID:

- Work is \(O(N)\) comparisons plus I/O to read enough blocks to cover the dataset.
- Even if only one column is read, the engine still needs to touch most blocks.

If each compressed segment holds 10,000 rows (hypothetical), then 100M rows is 10,000 segments. If checking a segment requires at least:

- 1 read of the compressed UUID slice, and
- CPU to decompress it,

then a scan is doing “10,000 tiny decompress tasks” just to find one row.

By contrast, with a hash index the work looks closer to:

- 1 index probe (memory + a few index page reads),
- 1 tuple reference resolution to a segment,
- decompress 1 segment (or even smaller unit),
- return 1 row.

That difference in “segments touched” is why the blog can see **12,915 ms → 10.9 ms** for a point lookup (**1,185× faster**).

### Why storage I/O spikes matter (and how indexes change the I/O shape)

💭 Assumption / hypothetical: Suppose a scan touches 10,000 segments and each segment requires 1 random-ish storage read. That’s ~10,000 reads for one query. A hash index path might touch ~10 reads (index pages + one data segment). The ratio of reads alone is ~1,000×, matching the order-of-magnitude speedup reported.

The key engineering idea is: **indexes turn “work proportional to data size” into “work proportional to matches.”**

### What happens at 10× and 100× scale

📄 From the source: The dataset is 100M rows.

💭 Assumption / hypothetical:

- At **10×** (1B rows), scan work scales roughly 10× (more segments to touch). Index work scales with index height and caching; it grows slowly (logarithmically for B-tree, or near-constant for hash with more buckets).
- At **100×** (10B rows), scan cost can become “minutes” if it is I/O bound. Index probes may still be “tens of ms” if the hot index levels fit in memory and only a small data segment is read.

This is why the blog frames the feature as enabling “transactional-style” operations on cold historical data.

## 7. Design decisions & alternatives

### Why a new TAM (hypercore) instead of just improving `DecompressChunk`

In simple terms: a custom scan node can make analytics fast, but **indexing needs the table storage layer to speak the TAM API** so IAMs can build and use indexes without special-case hacks.

| Option | Pros | Cons |
|---|---|---|
| Keep heap TAM + TOAST + `DecompressChunk` | Good analytics path, minimal integration | 📄 From the source: indexing “not very useful” because IAM sees compressed blobs |
| Add hypercore TAM (chosen) | 📄 From the source: enables indexing, stats, constraints, tuple locking via standard PostgreSQL interfaces | More engineering work, careful correctness requirements |

### Indexes vs `SEGMENTBY` vs sparse min/max indexes

📄 From the source: The “when to use” guidance calls out three ways to speed queries on compressed data:

- `SEGMENTBY` can make “queries on the segment key” faster by narrowing to fewer segments.
- Sparse min/max indexes (TimescaleDB 2.15) help range predicates by skipping blocks.
- B-tree/hash indexes help highly selective lookups and constraint enforcement.

| Technique | Best for | Example from the blog |
|---|---|---|
| `SEGMENTBY` | Queries filtering on the segment key | “decompress only relevant segment” idea |
| Sparse min/max | Range predicates with good clustering | Baseline for `temperature > 52.5` at **63.3 ms** |
| Hash index | Equality lookups on non-segment key | UUID point lookup **10.9 ms** |
| B-tree index | Uniqueness + ranges + general | Uniqueness inserts **1,289 ms** and anomaly query **14 ms** |

### Why only B-tree + hash (so far)

📄 From the source: Early Access supports **B-tree and hash** indexes. It also notes PostgreSQL has other IAMs (GIN, BRIN), but they aren’t listed as supported for columnstore here.

🧠 Engineering knowledge: Supporting more IAMs isn’t just “flip a switch.” Each IAM relies on specific tuple visibility, vacuuming, and access patterns. Adding a new TAM must preserve the contracts the IAM expects (especially around HOT updates, visibility maps, and tuple identifiers), so limiting the initial scope reduces risk.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Columnstore policy not moving chunks | Chunks remain rowstore past retention, storage grows | Cold data not compressed, analytics slower/costlier | Fix policy schedule, rerun policy, manually compress/convert chunks | Monitor chunk age distribution and policy jobs |
| Index not applied to old chunks | Queries on old time ranges still scan/decompress | Performance regressions, surprise latencies | 📄 From the source: `ALTER TABLE <chunk> SET ACCESS METHOD hypercore;` then rebuild index | Run migration plan for existing chunks; verify with `EXPLAIN` |
| Index bloat / extra storage | Disk usage spikes | Higher cost, slower writes | Reindex, drop unused indexes | 📄 From the source: consider trade-off, add indexes only where needed |
| Wrong index choice (hash vs B-tree) | `EXPLAIN` shows unexpected plan, slow query persists | Suboptimal performance | Switch index type, add partial index | Use hash for equality-only, B-tree for ranges/uniqueness |
| Early Access feature bugs | Errors, crashes, wrong answers | Correctness risk | Roll back to heap TAM for affected chunks | Stage rollout, test with representative workloads |
| Increased write amplification on compressed updates | Higher CPU/I/O during backfills | Slower ingestion | Batch updates, re-compress periodically | Design ingestion so most updates hit hot rowstore, not cold columnstore |

## 9. Critical evaluation

**Strengths (supported by the blog):**

- 📄 From the source: Unlocks standard PostgreSQL indexes on compressed columnstore data via hypercore TAM.
- 📄 From the source: Huge wins for point lookups and uniqueness checks (reported numbers are extreme).
- 📄 From the source: Preserves ability to use custom vectorized scan nodes for analytics.

**Weaknesses / open questions (not answered by the blog):**

- 💭 Assumption / hypothetical: Index maintenance cost during chunk conversion (build time, CPU) could be non-trivial at large scale.
- 💭 Assumption / hypothetical: Update behavior on compressed columnstore is usually more complex than rowstore (segment rewrites, etc.), so “upserts got 2.6× faster” doesn’t necessarily generalize to all update-heavy workloads.
- 💭 Assumption / hypothetical: Early Access implies API/behavior may change, and operational sharp edges may exist.

**Potential improvements (engineering ideas, not claims about TimescaleDB):**

- Use workload-aware tooling that suggests “index vs segmentby vs min/max” based on observed query shapes.
- Provide guardrails for index count/size on compressed chunks to avoid runaway storage costs.

## 10. Interview angle (Staff / Principal)

### How to present this design succinctly

Explain it as: “We want one database that behaves like OLTP for hot data and OLAP for cold data. The blocker is that compressed columnar storage doesn’t naturally support PostgreSQL’s index ecosystem. The fix is a new TAM that hides decompression and exposes logical tuples, letting standard IAMs build and scan indexes.”

### Follow-up questions (with model answers)

**Q1: Why can’t you just build an index on the compressed representation?**  
**A:** Because predicates are on logical values (`metric_uuid = ...`), not on compressed blobs. Indexing the blob doesn’t preserve ordering/equality semantics of the original values, so it won’t help the planner/executor satisfy the predicate.

**Q2: What’s the key contract the hypercore TAM must satisfy to enable B-tree/hash indexes?**  
**A:** It must expose logical key values when building the index, and later resolve index tuple references back to the correct stored data efficiently, including supporting locking/updating “tuples by reference.”

**Q3: When is a hash index better than a B-tree?**  
**A:** When queries are exact-match equality lookups (`=`) on high-cardinality keys (e.g. UUID). The blog reports **10.9 ms** with hash and **12.57 ms** with B-tree for the same point lookup.

**Q4: Why does uniqueness enforcement get so much faster with an index?**  
**A:** Without an index, proving “no existing row has this key” requires scanning/decompressing lots of data. With a unique B-tree index, the check is a small number of page probes. The blog reports **289,139 ms → 1,289 ms (224.3×)**.

**Q5: What are the trade-offs of adding indexes on compressed columnstore data?**  
**A:** Storage overhead and index maintenance costs. The blog explicitly warns about increased storage usage from additional indexing structures.

**Q6: How would you roll this out safely in production?**  
**A:** Start with a narrow set of tables/queries, validate correctness and plan stability with `EXPLAIN`, monitor disk growth, and gradually expand. Since it’s Early Access, keep a rollback path (e.g. move back to heap TAM for new chunks or disable feature for specific tables).

### Common mistakes

- Assuming indexes always help analytics scans (they often don’t when selectivity is low).
- Adding a unique index that doesn’t include the hypertable partition key (won’t work as intended).
- Forgetting that access method changes apply only to new chunks, leaving old chunks unoptimized.

## 11. Key insights & reusable patterns

- **Expose standard interfaces**: if a system has strong plugin interfaces (like PostgreSQL TAM/IAM), integrating at that boundary can unlock a large ecosystem (indexes, stats, constraints) “for free.”
- **Targeted decompression is the win**: compressed columnstores are fast when they can avoid decompressing irrelevant data; indexes can be a way to make “targeted decompression” work for point lookups and uniqueness checks.
- **Hybrid storage is about workload shapes**: hot path ingestion is different from cold path analytics; treat them as separate physical representations with clear migration policies.

## 12. Common misconceptions

- “Columnstores don’t need indexes.” They often don’t for large scans/aggregations, but they can need them for selective lookups, constraints, and updates on cold data (exactly what this blog targets).
- “Hash indexes are always faster than B-trees.” Hash is great for equality, but B-tree is more general and supports ranges and ordering.
- “Turning on `hypercore` updates everything instantly.” 📄 From the source: it applies only to new chunks unless you alter existing chunks explicitly.

## 13. Revision cheat sheet

- **Problem**: compressed columnstore lost PostgreSQL indexing power → point lookups + uniqueness checks degrade to scan+decompress.
- **Mechanism**: add **hypercore TAM** so standard PostgreSQL **IAMs** (B-tree, hash) can index logical values.
- **Key numbers**: point lookup **10.9 ms vs 12,915 ms**, inserts **289,139 ms → 1,289 ms**, upserts **24,805 ms → 9,520 ms**, range query **63.3 ms → 14 ms**.
- **When to use**: selective lookups on non-`SEGMENTBY` keys, frequent backfills/updates, constraint enforcement on cold data.
- **Trade-off**: more storage due to index structures.

## 14. Self-test questions

1) Why does “heap TAM + TOAST” make normal PostgreSQL indexes on columnstore data ineffective?  
<details><summary>Answer</summary>
Because the table layer exposes compressed blobs rather than logical column values, so IAMs would index compressed representations that don’t match predicates on original values.
</details>

2) What does a TAM do that is essential for index scans?  
<details><summary>Answer</summary>
It resolves index tuple references back into actual tuples, including whatever decompression/translation is needed to materialize the row.
</details>

3) Why does a hypertable unique constraint need to include the partition key?  
<details><summary>Answer</summary>
So uniqueness can be enforced correctly across time partitions/chunks; otherwise duplicates could exist across partitions or enforcement becomes impractical.
</details>

4) In the blog’s benchmark, what were the point lookup times and speedup?  
<details><summary>Answer</summary>
**10.9 ms vs 12,915 ms**, a **1,185×** speedup (hash index with hypercore TAM vs without that path).
</details>

5) What is a partial B-tree index and why did it help the anomaly query?  
<details><summary>Answer</summary>
It indexes only rows matching a predicate (here `temperature > 52.5`), making the index smaller and focused, which reduces work for matching queries.
</details>

6) What is the main downside of adding indexes on compressed columnstore data?  
<details><summary>Answer</summary>
Increased storage usage (and typically maintenance work), explicitly called out by the blog.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro, hypercore hybrid storage | Rowstore for ingestion, columnstore for compressed analytics, data “cools” automatically | 📰 plain English; §1 Row store vs column store |
| Intro, new feature in 2.18 | Early Access B-tree + hash indexes in columnstore | 📰 plain English; §3; §5 hypercore TAM |
| Intro, headline numbers | Up to 1,185× retrieval, 224× inserts | 📰 plain English; TL;DR; §5 Benchmarks table |
| Trade-off statement | Moving to columnstore used to lose indexing | 📰 plain English; §2 The problem |
| “What are B-tree and hash indexes” | B-tree supports ranges + equality, \(O(\log n)\) | §1 B-tree vs hash indexes |
| Hash index description | Exact match, amortized \(O(1)\), no ranges | §1 B-tree vs hash indexes |
| “When are they useful?” | Financial analytics examples for lookups and ranges | 📰 plain English; §7 technique comparison |
| Benchmarks bullet list | 1,185× lookups, 224.3× inserts, 2.6× upserts, 4.5× ranges | 📰 plain English; TL;DR; §5 Benchmarks table |
| Implementation approach | Uses PostgreSQL pluggable IAM and TAM | 📰 plain English; §1 TAM/IAM; §3 diagram |
| TAM/IAM architecture diagram | IAM talks to tables via TAM interface | §3 solution diagram; §5 hypercore TAM explanation |
| Heap TAM details | Heap TAM is default rowstore, Timescale uses it for rowstore | 📰 plain English; §5 old approach |
| TOAST columnstore workaround | Store columnar data as compressed arrays via TOAST | §5 old approach (diagram) |
| `DecompressChunk` plan rewrite | Custom scan node decompresses on the fly | §5 old approach (diagram) |
| Why old indexing failed | Heap TAM path would index compressed values only | §2 problem; §5 old approach |
| Hypercore TAM introduced | New TAM handles decompression behind the scenes | §5 hypercore TAM section |
| Standard scan nodes now usable | Sequential/index scans can operate on columnstore; custom scans remain for analytics | 📰 plain English; §3 summary; §5 hypercore TAM |
| Enabling hypercore TAM SQL | `ALTER TABLE ... SET ACCESS METHOD hypercore` and settings | §4 running example (SQL) |
| Chunk scope warning | Access method applies only to new chunks; can alter chunk directly | 📰 plain English; §8 operations; §5 rebuild implication |
| Creating indexes SQL | `CREATE INDEX ... USING hash`, `CREATE UNIQUE INDEX ...` | §4 (described); §1/§5 (used in discussion) |
| Benchmark setup | 100M rows, IoT dataset | 📰 plain English; §5 Benchmarks; §6 scaling |
| Benchmark method | Run 20 times, take average | 📰 plain English; §5 Benchmarks |
| Point lookup query SQL | `WHERE metric_uuid = <uuid>` | §5 point lookup deep dive |
| Point lookup result numbers | 10.9 ms vs 12,915 ms, B-tree 12.57 ms | 📰 plain English; TL;DR; §5 Benchmarks; §10 Q3 |
| Backfill/dedup explanation | Need uniqueness checks to avoid duplicates | 📰 plain English; §5 uniqueness deep dive |
| Insert conflict SQL | `ON CONFLICT DO NOTHING` | §5 uniqueness deep dive |
| Insert result numbers | 289,139 ms → 1,289 ms (224.3×) | 📰 plain English; TL;DR; §5 Benchmarks; §10 Q4 |
| Upsert explanation + SQL | `ON CONFLICT DO UPDATE` | §5 upsert deep dive |
| Upsert result numbers | 24,805 ms → 9,520 ms (2.6×) | 📰 plain English; TL;DR; §5 Benchmarks |
| Anomaly query SQL | `temperature > 52.5` group by | §5 range/anomaly deep dive |
| Partial index explanation + SQL | Partial B-tree index for threshold | §5 range/anomaly deep dive |
| Range result numbers | 63.3 ms → 14 ms (4.5×) | 📰 plain English; TL;DR; §5 Benchmarks |
| “When to use / not use” bullets | Use for non-SEGMENTBY lookups, bottlenecks, frequent updates; avoid when min/max/segmentby suffice, prioritize compression | 📰 plain English; TL;DR; §7 comparison; §12 misconceptions; §8 ops |
| Conclusion recap | Combines analytics compression with indexed lookups, avoids ETL/multi-DB | 📰 plain English; §11 insights |

## References

- [PostgreSQL indexes for columnstore](https://www.timescale.com/blog/postgresql-indexes-for-columnstore) (TigerData / TimescaleDB, accessed via local cache)
- PostgreSQL documentation (not fetched in this assignment): Table access methods and index access methods, B-tree indexes, hash indexes

