# Handling billions of rows in PostgreSQL — Explained

> **Source:** [Handling billions of rows in PostgreSQL](https://www.timescale.com/blog/handling-billions-of-rows-in-postgresql) · TigerData (Timescale) · 2025-01 (month shown in cached image URL)
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** fetched directly; images not captured, diagrams recreated from text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: TimescaleDB is now Tiger Data (TigerData). The post’s goal is practical: show how to handle *very* large PostgreSQL tables (billions of rows) without the table becoming too big and without analytical queries becoming painfully slow.

📄 From the source: The blog claims the main issues at “billions of rows” are:
- Data complexity (many rows, many time ranges, many aggregates).
- Storage footprint (the table + index can become huge).
- Performance issues for complex/analytical queries.

📄 From the source: Their proposed solution is to use two Timescale-on-Postgres features:
- **Columnstore / compression** (reduce bytes read by scanning compressed columnar data).
- **Chunk-skipping indexes** (skip whole partitions, called “chunks”, using metadata).

📄 From the source: They run two benchmark tracks on **Timescale Cloud** (a managed Postgres + Timescale service) with instance details:
- Instance type: “Time series”
- CPU: 4 cores
- RAM: 16 GB

📄 From the source: Methodology:
- Load a large dataset into a “normal” Postgres heap table (uncompressed) and record table size and query times.
- Load the same dataset into a Timescale hypertable with compression enabled and compare size + query times.

### Track A: Benchmarking an uncompressed heap table (1B rows)

📄 From the source: Step 1, create a heap table named `sensors_uncompressed`:

```SQL
CREATE TABLE sensors_uncompressed (
  sensor_id INTEGER, 
  ts TIMESTAMPTZ NOT NULL, 
  value REAL
);
```

📄 From the source: Step 2, create an index on `(sensor_id, ts DESC)`:

```SQL
CREATE INDEX sensors_ts_idx_uncompressed ON sensors_uncompressed (sensor_id, ts DESC);
```

📄 From the source: Step 3, ingest **one billion rows** using `timescaledb-parallel-copy` reading a gzipped CSV from an AWS S3 bucket:

```SQL
curl https://ts-devrel.s3.amazonaws.com/sensors.csv.gz |gunzip | timescaledb-parallel-copy -batch-size 5000 -connection $DATABASE_URI -table sensors_uncompressed -workers 4 -split '\t' 
```

📄 From the source: After ingesting **1,000,000,000 rows**, they report:
- Time to ingest: **49 min 12 sec**
- Total table size (data + index): **101 GB**

📄 From the source: Step 4, run “scaled aggregate queries” and record execution time.

📄 From the source: Query 1 is a point-ish lookup by `sensor_id` and a tight time window:

```SQL
SELECT * FROM sensors_uncompressed 
WHERE sensor_id = 0 
AND ts >= '2023-12-21 07:15:00'::timestamp 
AND ts <= '2023-12-21 07:16:00'::timestamp;
Execution Time: 38 ms
```

📄 From the source: Query 2 computes per-sensor daily max/min across a day and sorts results:

```SQL
SELECT sensor_id, DATE_TRUNC('day', ts) AS day, MAX(value) AS max_value, MIN(value) AS min_value 
FROM sensors_uncompressed 
WHERE ts >= DATE '2023-12-21' AND ts < DATE '2023-12-22'
GROUP BY sensor_id, DATE_TRUNC('day', ts) 
ORDER BY sensor_id, day;
Execution Time: 6 min 31 sec
```

📄 From the source: Query 3 scans a time window, sorts by `value DESC`, and takes `LIMIT 5`:

```SQL
SELECT sensor_id, ts, value 
FROM sensors_uncompressed 
WHERE ts >= '2023-12-21 07:15:00' 
AND ts < '2023-12-21 07:20:00' 
ORDER BY value DESC 
LIMIT 5;
Execution Time: 6 min 24 sec
```

### Track B: Benchmarking a compressed hypertable (1B rows)

📄 From the source: Next, they build a compressed hypertable (Timescale’s partitioned “hypertable” abstraction) named `sensors_compressed`.

📄 From the source: Step 1, create the table:

```SQL
CREATE TABLE sensors_compressed (
  sensor_id INTEGER, 
  ts TIMESTAMPTZ NOT NULL, 
  value REAL
);
```

📄 From the source: Step 2, create an index:

```SQL
CREATE INDEX sensors_ts_idx_compressed ON sensors_compressed (sensor_id, ts DESC);
```

📄 From the source: Step 3, convert it to a hypertable partitioned by `ts` with **1-hour chunks**:

```SQL
SELECT create_hypertable('sensors_compressed', by_range('ts', INTERVAL '1 hour'));
```

📄 From the source: Step 4, enable Timescale “columnstore / compression”, and segment compressed data by `sensor_id`:

```SQL
ALTER TABLE sensors_compressed SET (timescaledb.compress, timescaledb.compress_segmentby = 'sensor_id');
```

📄 From the source: Step 5, add a compression policy to compress data older than **24 hours**:

```SQL
SELECT add_compression_policy('sensors_compressed', INTERVAL '24 hour');
```

📄 From the source: Step 6, ingest data (same S3 dataset, same parallel copy utility; note a different env var name in the connection string):

```SQL
curl https://ts-devrel.s3.amazonaws.com/sensors.csv.gz |gunzip | timescaledb-parallel-copy -batch-size 5000 -connection $CONNECTION_STRING -table sensors_compressed -workers 4 -split '\t' 
```

📄 From the source: After ingesting **1,000,000,000 rows** into the hypertable with compression enabled:
- Time to ingest: **1 hr 03 mins 21**
- Total table size (data + index): **5.5 GB**

📄 From the source: Step 7, run the same queries on `sensors_compressed`.

📄 From the source: Query 1:

```SQL
SELECT * FROM sensors_compressed 
WHERE sensor_id = 0 
AND ts >= '2023-12-21 07:15:00'::timestamp 
AND ts <= '2023-12-21 07:16:00'::timestamp;
Execution Time: 20 ms
```

📄 From the source: Query 2:

```SQL
SELECT sensor_id, DATE_TRUNC('day', ts) AS day, MAX(value) AS max_value, MIN(value) AS min_value 
FROM sensors_compressed 
WHERE ts >= DATE '2023-12-21' AND ts < DATE '2023-12-22'
GROUP BY sensor_id, DATE_TRUNC('day', ts) 
ORDER BY sensor_id, day;
Execution Time: 5 min 
```

📄 From the source: Query 3:

```SQL
SELECT sensor_id, ts, value 
FROM sensors_compressed 
WHERE ts >= '2023-12-21 07:15:00' 
AND ts < '2023-12-21 07:20:00' 
ORDER BY value DESC 
LIMIT 5;
Execution Time: 4.4 sec
```

📄 From the source: The post’s “Key takeaways” compare compressed vs uncompressed:
- Storage reduced by **~95%**.
- Aggregate query 1 is **47.37% faster** on the compressed table.
- Aggregate query 2 is **23% faster** on the compressed table.
- Aggregate query 3 is **98.83% faster** on the compressed table.

📄 From the source: The blog then moves to a second performance technique: **chunk-skipping indexes** (available as of TimescaleDB **2.16.0**).

### Track C: Chunk-skipping indexes (on a different table)

📄 From the source: The post’s motivation: partitioning only helps if queries filter by the partition key(s). If you filter by a *different* column, vanilla Postgres can’t easily exclude partitions without additional metadata about that other column.

📄 From the source: Chunk-skipping indexes “use metadata to dynamically prune and exclude partitions (chunks) during planning or execution”.

📄 From the source: They define a sample table `product_orders`:

```SQL
CREATE TABLE product_orders (
	order_id serial,
	order_date timestamptz,
	customer_id int,
	product_id int,
	quantity int,
	order_total float,
	shipping_address text,
	payment_status text,
	order_status text 
);
```

📄 From the source: Convert it to a hypertable partitioned by `order_date` with **4-day chunks**:

```SQL
SELECT create_hypertable('product_orders', 'order_date', chunk_time_interval=>'4 day'::interval);
```

📄 From the source: Ingest **50 million** rows of dummy data using `generate_series`, one order per minute starting from **Jan 1, 2023**, with random-ish fields and some fixed strings:

```SQL
WITH time_series AS (
    SELECT generate_series(
        '2023-01-01 00:00:00'::timestamptz,
        '2023-01-01 00:00:00'::timestamptz + interval '50000000 minutes',
        '1 minute'::interval
    ) AS order_date
)
INSERT INTO product_orders (
    order_date, customer_id, product_id, quantity, order_total, 
    shipping_address, payment_status, order_status
)
SELECT
    Order_date,
    (random() * 1000)::int + 1 AS customer_id,
    (random() * 100)::int + 1 AS product_id,
    (random() * 10 + 1)::int AS quantity,
    (random() * 500 + 10)::float AS order_total,
    '123 Example St, Example City' AS shipping_address,
    CASE WHEN random() > 0.1 THEN 'Completed' ELSE 'Pending' END AS
Payment_status,
    CASE WHEN random() > 0.2 THEN 'Shipped' ELSE 'Pending' END AS
Order_status
FROM time_series;
```

📄 From the source: With **no index on `order_id`**, a lookup by `order_id = 50000000` took ~42 seconds:

```SQL
tsbd=> # select * from product_orders where order_id = 50000000;
order_id | order_date | customer_id | product_id | quantity | order_total | shipping_address | payment_status | order_status
----------+------------------------+-------------+------------+----------+-------------------+------------------------------+----------------+--------------
50000000 | 2117-01-24 12:33:00+00 | 515 | 14 | 9 | 61.00540537187403 | 123 Example St, Example City | Completed | Shipped
(1 row)
Time: 42049.154 ms (00:42.049)
```

📄 From the source: Add a B-tree index on `order_id`:

```SQL
create index order_id on product_orders (order_id);
```

📄 From the source: With the B-tree index, the same lookup dropped to ~9.7 seconds:

```SQL
tsdb=> select * from product_orders where order_id = 50000000;
order_id | order_date | customer_id | product_id | quantity | order_total | shipping_address | payment_status | order_status
----------+------------------------+-------------+------------+----------+-------------------+------------------------------+----------------+--------------
50000000 | 2117-01-24 12:33:00+00 | 515 | 14 | 9 | 61.00540537187403 | 123 Example St, Example City | Completed | Shipped
(1 row)
Time: 9684.318 ms (00:09.684)
```

📄 From the source: Enable compression and chunk-skipping on the hypertable:

```SQL
ALTER TABLE product_orders  SET (timescaledb.compress);
SELECT compress_chunk(show_chunks('product_orders'));
SELECT enable_chunk_skipping('product_orders', 'order_id');
```

📄 From the source: After that, the same lookup ran in **304 ms**:

```SQL
select * from product_orders where order_id = 50000000;
order_id | order_date | customer_id | product_id | quantity | order_total | shipping_address | payment_status | order_status
----------+------------------------+-------------+------------+----------+-------------------+------------------------------+----------------+--------------
50000000 | 2117-01-24 12:33:00+00 | 515 | 14 | 9 | 61.00540537187403 | 123 Example St, Example City | Completed | Shipped
(1 row)
Time: 304.133 ms
```

📄 From the source: They summarize the `order_id` lookup improvements in a table:

| Query Optimization Method | Execution Time | Performance Improvement (vs. No Index) |
| --- | --- | --- |
| No Index | 42,049 ms (≈42 sec) | Baseline |
| With B-tree Index | 9,684 ms (≈9.7 sec) | 77% faster |
| With Chunk-Skipping Index + Columnstore (Compression) | 304 ms (0.3 sec) | 99.28% faster |

📄 From the source: Final conclusion: hypertables, columnstore, and chunk-skipping indexes together can improve storage and performance for time-series / event / analytics workloads.

🧠 Engineering knowledge: The two techniques in the post help with two distinct bottlenecks:
- **Compression/columnar layouts** reduce *bytes read* for scans and aggregations. That’s usually the limiting factor for analytics: you’re I/O bound (disk or page cache bandwidth), not CPU bound.
- **Chunk skipping** reduces *the amount of data you even consider scanning* by pruning whole chunks using per-chunk metadata. That helps especially when your filter is on a non-partition column, but you still want “partition-like pruning”.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
| --- | --- |
| TigerData / TimescaleDB | A PostgreSQL extension / platform (TimescaleDB) and the company (now TigerData) focused on scaling Postgres for time-series style data. |
| Timescale Cloud | Managed hosting for Postgres + Timescale features; the benchmarks in the blog run here. |
| PostgreSQL heap table | Postgres’s default table storage format: rows stored in heap pages on disk. |
| Row | One record in a relational table (e.g., one sensor reading). |
| `TIMESTAMPTZ` | Timestamp with time zone in Postgres; used for time-series-like columns. |
| B-tree index | The default Postgres index type; good for equality/range predicates and ordered scans. |
| Composite index | Index with multiple columns (e.g., `(sensor_id, ts DESC)`), used to support multi-column filters/orderings. |
| Hypertable | Timescale abstraction: a logical table automatically partitioned into many physical chunks (usually by time). |
| Chunk | A physical partition of a hypertable (often time-ranged); queries can prune chunks. |
| Chunk time interval | The time range covered by each chunk (e.g., 1 hour for `sensors_compressed`, 4 days for `product_orders`). |
| Partitioning | Splitting a logical table into smaller physical tables based on a key (time in this post). |
| Chunk pruning | Excluding chunks that cannot match a query predicate, based on chunk boundaries and metadata. |
| Columnstore | Column-oriented storage layout (values grouped by column) that improves compression and scan efficiency for analytics. |
| Compression (Timescale) | Timescale feature that stores older chunks in a compressed columnar form. |
| `timescaledb.compress_segmentby` | Timescale compression setting: group compressed data by one or more columns (here `sensor_id`) to improve locality for queries that filter on that column. |
| Compression policy | An automated rule to compress data older than some threshold (here 24 hours). |
| `add_compression_policy` | Timescale function that configures automated compression of chunks based on age. |
| `compress_chunk` | Timescale function that compresses one or more chunks immediately. |
| `show_chunks` | Timescale function returning chunk names for a hypertable. |
| Chunk-skipping index | Timescale feature (2.16.0+) that builds per-chunk metadata for a column and uses it to skip chunks for queries on that column. |
| Metadata (per chunk) | Small summaries (for example min/max) stored per chunk and used to decide if a chunk can contain matching rows. |
| Query planner | Postgres component that picks an execution strategy (scan vs index, joins, sorts) from available stats/indexes. |
| Query execution | Running the chosen plan: reading pages, filtering, aggregating, sorting, returning rows. |
| Disk I/O | Reading/writing data pages; often the dominant cost for large scans. |
| Working set | The subset of data frequently accessed; if it fits in memory/page cache, queries are faster. |
| `timescaledb-parallel-copy` | CLI tool that parallelizes Postgres `COPY` for bulk ingest into TimescaleDB. |
| `generate_series` | Postgres set-returning function used here to generate synthetic timestamps for bulk data generation. |
| `DATE_TRUNC` | Postgres function that rounds timestamps to a coarser granularity (here day) for grouping. |
| `LIMIT` | SQL clause to return only the first N rows; when combined with `ORDER BY`, it can drive “top-N” strategies. |

## TL;DR (5 bullets max)

- **TigerData/Timescale’s compression (columnstore)** shrank a 1B-row table from **101 GB → 5.5 GB** and improved query times, especially a “top-N by value” query (**6m24s → 4.4s**).
- **Hypertables** partition time-series-like tables into chunks, enabling chunk pruning for time filters.
- **Chunk-skipping indexes (TimescaleDB 2.16.0+)** add per-chunk metadata for non-time columns so queries can skip irrelevant chunks.
- In the blog’s `product_orders` demo, a lookup by `order_id` went from **~42s (no index) → ~9.7s (B-tree) → 304ms (chunk-skipping + compression)**.
- These techniques mainly win by **reducing I/O**: fewer bytes scanned and fewer chunks touched.

## 1. Prerequisites — concepts you need first

### 1.1 Heap tables and why “big tables” are slow

**What it is:** A Postgres heap table stores rows in heap pages (typically 8 KB). A sequential scan reads many pages and filters rows.

**Why it matters here:** The blog’s slow queries (minutes) are the classic symptom of “scan lots of pages, then aggregate/sort”.

**How it works (tiny example):** Suppose a table has 1,000,000 pages. If your query must read most pages to find matches, performance is limited by page read bandwidth, even if the filter matches only a few rows.

### 1.2 B-tree indexes (and what they can’t do alone)

**What it is:** A B-tree index stores keys in sorted order, allowing logarithmic lookup for equality and fast ordered scans.

**Why it matters here:** In `product_orders`, adding a B-tree on `order_id` helped, but the blog still saw ~9.7 seconds — because “index points to heap tuples” can still cause lots of random I/O at scale.

**How it works (tiny example):** An equality predicate `order_id = 50_000_000` finds a few index entries quickly, but then must fetch heap pages for the rows. If those heap pages are not in cache and are spread across disk, it’s slow.

### 1.3 Partitioning and pruning (chunks in Timescale)

**What it is:** Partitioning splits a big table into smaller physical tables based on a key (here time). Pruning means skipping partitions that cannot match based on the predicate.

**Why it matters here:** Timescale hypertables automatically create time-based partitions (“chunks”) so time predicates can touch fewer chunks.

**How it works (tiny example):** If chunks cover 1-hour ranges and you query a 5-minute window, only 1 chunk should be relevant instead of scanning a day’s worth of data.

### 1.4 Columnar storage and compression (why it helps analytics)

**What it is:** Columnar storage groups values by column, enabling better compression and letting queries read only the columns they need.

**Why it matters here:** The blog’s largest speedups come from reducing bytes scanned (and from better “top-N” behavior on compressed data).

**How it works (tiny example):** If a query needs only `ts` and `value`, a columnar format can avoid reading `shipping_address` entirely, and compress `value` and `ts` efficiently.

### 1.5 Chunk metadata (the key idea behind chunk-skipping)

**What it is:** Per-chunk summaries such as `min(order_id)` and `max(order_id)` (or other metadata) let the engine decide whether a chunk can contain matches.

**Why it matters here:** It’s how you can prune by a non-partition column (`order_id`) even though the table is partitioned by `order_date`.

**How it works (tiny example):** If a chunk’s `order_id` range is `[10_000, 20_000]`, then `order_id = 50_000_000` cannot be in that chunk → skip it without scanning.

### 1.6 Top-N queries and why compression can amplify wins

**What it is:** Queries like `ORDER BY value DESC LIMIT 5` aim to find only a few extreme rows.

**Why it matters here:** The blog’s Query 3 went from minutes to seconds, suggesting the compressed layout and metadata reduce work dramatically.

**How it works (tiny example):** If data is stored with an order that makes “large values” more clustered (or allows skipping blocks), a “top 5” query can stop early or scan far less data than a full sort would.

## 2. The problem

📄 From the source: At billions of rows, a straightforward Postgres table can become:
- **Huge** (example: **101 GB** including index for the 1B-row `sensors_uncompressed`).
- **Slow** for analytical workloads (example: Query 2 and Query 3 take **~6+ minutes** on the uncompressed table).

🧠 Engineering knowledge: Even if you have indexes, many analytics queries still need to touch a large fraction of the table:
- Aggregations often require scanning many rows.
- Sorts (`ORDER BY`) can require large memory/disk temp space.
- If your predicate isn’t selective or isn’t aligned with partitioning, you can’t prune much.

📄 From the source: The blog’s requirement is practical “developer ergonomics”: keep Postgres, but add capabilities to make it easier to scale.

## 3. The solution at a glance

```mermaid
flowchart LR
  A["Bulk ingest<br/>1B sensor rows"] --> B["Uncompressed heap table<br/>Postgres pages + B-tree index"]
  A --> C["Hypertable<br/>(time-partitioned chunks)"]
  C --> D["Compression policy<br/>(older than 24h)"]
  D --> E["Compressed columnstore chunks<br/>(segmentby sensor_id)"]
  E --> F["Analytical queries<br/>less data read"]
  C --> G["Chunk-skipping index metadata<br/>(per chunk, for order_id)"]
  G --> H["Queries on non-time columns<br/>skip irrelevant chunks"]
```

In one sentence: Timescale keeps Postgres SQL and semantics, but stores time-partitioned data in chunks, compresses older chunks into a columnar representation for scan-heavy analytics, and optionally builds per-chunk metadata for non-partition columns so queries can skip chunks instead of scanning them.

## 4. How it works — step by step

We’ll use one running example throughout: a sensor table with rows like:

```SQL
-- One reading
-- sensor_id=7, ts=2023-12-21 07:15:12Z, value=12.3
```

### 4.1 The compressed-hypertable flow (as used in the blog)

1. **Ingest** raw rows into the hypertable `sensors_compressed` (bulk copy).
2. **Chunking**: Timescale routes each row into a time chunk based on `ts` (1-hour chunk interval in the blog).
3. **Compression policy**: once chunks are older than 24 hours, Timescale compresses them into a columnar layout, grouped by `sensor_id`.
4. **Query execution**:
   - Time filters prune by chunk boundaries (only chunks overlapping the time range).
   - Columnar compressed chunks allow reading fewer bytes and fewer columns.
   - Aggregations and top-N queries often run faster because less data is read and processed.

### 4.2 The chunk-skipping flow (as used in the blog)

1. Create a hypertable (`product_orders`) partitioned by time (`order_date`, 4-day chunks).
2. Compress chunks and enable a chunk-skipping index on a non-time column (`order_id`).
3. On a lookup `WHERE order_id = 50000000`, the engine consults chunk metadata for `order_id` and skips chunks whose metadata proves they cannot contain the value.

```mermaid
sequenceDiagram
  participant App as App
  participant PG as Postgres+Timescale
  participant CM as Chunk metadata
  participant CK as Candidate chunks
  participant CS as Chunk scans

  App->>PG: SELECT ... WHERE order_id = 50000000
  PG->>CM: Read per-chunk metadata for order_id
  CM-->>PG: Ranges/summaries per chunk
  PG->>CK: Keep only chunks that might match
  CK-->>PG: Small subset of chunks
  PG->>CS: Scan/seek within remaining chunks
  CS-->>PG: Return matching row
  PG-->>App: 1 row
```

## 5. Deep dive — internals

### 5.1 Hypertables and chunking

In simple terms: a hypertable is one logical table that Timescale stores as many physical chunk tables, each covering a time range.

📄 From the source: `sensors_compressed` uses 1-hour chunks:

```SQL
SELECT create_hypertable('sensors_compressed', by_range('ts', INTERVAL '1 hour'));
```

📄 From the source: `product_orders` uses 4-day chunks:

```SQL
SELECT create_hypertable('product_orders', 'order_date', chunk_time_interval=>'4 day'::interval);
```

🧠 Engineering knowledge: Chunk interval choice is a tradeoff:
- Smaller chunks → more partitions, better pruning granularity, but higher metadata/management overhead.
- Larger chunks → fewer partitions, lower overhead, but worse pruning granularity and potentially worse compression locality.

Worked example (chunk boundaries): if you have 1-hour chunks, then a query between `07:15` and `07:16` intersects only the `07:00–08:00` chunk.

### 5.2 Timescale compression (columnstore) on hypertables

In simple terms: Timescale can store older chunks in a compressed, columnar format so scans read fewer bytes.

📄 From the source: Compression is enabled via table storage parameters and a policy:

```SQL
ALTER TABLE sensors_compressed SET (timescaledb.compress, timescaledb.compress_segmentby = 'sensor_id');
```

```SQL
SELECT add_compression_policy('sensors_compressed', INTERVAL '24 hour');
```

🧠 Engineering knowledge: Two key ideas to understand:
- **Segmenting (`compress_segmentby`)** groups values by a column (here `sensor_id`). If most queries filter by `sensor_id`, that grouping reduces the amount of compressed data that must be decompressed/scanned.
- **Columnar layout** can skip reading unused columns (e.g., you might not need `value` for some queries, or you might not need wide text columns in other schemas).

Concrete “bytes read” intuition:
- The uncompressed benchmark reports **101 GB** total size.
- The compressed benchmark reports **5.5 GB** total size.
- Even if query CPU stayed the same, reducing the storage footprint usually improves cache hit rates and reduces I/O.

### 5.3 Why Query 1 improved modestly, but Query 3 improved massively

In simple terms: Query 1 is already selective (sensor_id + 1-minute window), so it doesn’t need to read much data; Query 3 is scan + sort heavy, so compression and pruning can change the game.

📄 From the source: Observed times:
- Query 1: **38 ms → 20 ms**
- Query 2: **6m31s → 5m**
- Query 3: **6m24s → 4.4s**

🧠 Engineering knowledge:
- Query 1 likely benefits mostly from better cache locality / smaller bytes, but it already touches a small slice. That limits possible speedup.
- Query 2 still needs to aggregate a full day’s worth of data. Compression helps, but you still have to do a lot of group-by work.
- Query 3 does an `ORDER BY value DESC LIMIT 5`. On huge datasets, this can be dominated by reading and comparing many values. If the compressed format (and/or chunking) reduces how much must be scanned and sorted, you can see outsized gains.

Concrete intuition table (why the speedups differ):

| Query | Shape | Dominant work (typical) | Why compression/chunking helps |
| --- | --- | --- | --- |
| Query 1 | `sensor_id` + 1-minute window | Few page reads, already selective | Less to save, so speedup is modest. |
| Query 2 | 1-day aggregate grouped by sensor | Scan lots of rows + group-by | Fewer bytes scanned, but grouping still costs a lot. |
| Query 3 | 5-minute window, `ORDER BY value DESC LIMIT 5` | Scan many values + sort/top-N | Reduces bytes and work for ordering, so speedup can be huge. |

### 5.4 Chunk-skipping indexes: pruning using metadata on non-time columns

In simple terms: chunk-skipping indexes let Timescale skip chunks even when your filter is not on the time partition key, by using per-chunk metadata.

📄 From the source: The blog frames the problem this way: if you can’t filter by partitioning columns, Postgres can’t exclude partitions “without the metadata of the non-partitioned columns”.

📄 From the source: The SQL sequence to enable chunk skipping in their demo:

```SQL
ALTER TABLE product_orders  SET (timescaledb.compress);
SELECT compress_chunk(show_chunks('product_orders'));
SELECT enable_chunk_skipping('product_orders', 'order_id');
```

🧠 Engineering knowledge: A good mental model is “per-chunk zone maps”:
- For each chunk and each chunk-skipping-enabled column, store small summaries (often min/max or similar).
- When a query includes `order_id = X` or `order_id BETWEEN A AND B`, the planner/executor can skip chunks whose summaries prove there is no match.

Worked example (fake numbers):
- Chunk 1 has `order_id` in `[1, 10_000_000]`
- Chunk 2 has `order_id` in `[10_000_001, 20_000_000]`
- …
- Query `order_id = 50_000_000` skips all chunks except the one whose range includes 50,000,000.

This matches the blog’s observed jump from ~9.7 seconds (B-tree only) to 304 ms (chunk-skipping + compression), because fewer chunks are touched and fewer pages are read.

### 5.5 What the `product_orders` benchmark is really demonstrating

In simple terms: it’s a “filter by non-time column on a time-partitioned table” case, which is exactly where chunk-skipping is supposed to help.

📄 From the source: Benchmark results for `order_id = 50000000`:

| Method | Time |
| --- | --- |
| No index | 42,049.154 ms |
| B-tree index on `order_id` | 9,684.318 ms |
| Chunk-skipping + compression | 304.133 ms |

🧠 Engineering knowledge: Why B-tree might still be seconds at this scale:
- If the B-tree index is large and the access pattern is cold, index page reads and heap fetches are random I/O heavy.
- On a hypertable, data is spread across many chunks; you might still do work across chunks depending on execution strategy and caching.
- Chunk skipping reduces *how many chunks participate* in the query, cutting down the scope before doing any detailed lookup.

## 6. Scaling & performance math

### 6.1 Storage reduction math (from the blog’s numbers)

📄 From the source:
- Uncompressed total size: **101 GB**
- Compressed total size: **5.5 GB**

Compression ratio:
\[
\text{ratio} = \frac{101}{5.5} \approx 18.36\times
\]

Percent reduction:
\[
\text{reduction} = 1 - \frac{5.5}{101} \approx 94.55\% \ (\text{~95% as stated})
\]

### 6.2 Query speedup math (from the blog’s numbers)

💭 Assumption / hypothetical: The “Execution Time” values are comparable single-run measurements on the same instance shape (4 cores, 16 GB) under similar caching conditions, as presented in the blog.

Query 3 speedup:
- Uncompressed: **6 min 24 sec** \(= 384 \text{ sec}\)
- Compressed: **4.4 sec**
\[
\text{speedup} \approx \frac{384}{4.4} \approx 87.3\times
\]

Query 1 speedup:
- 38 ms → 20 ms \(= 1.9\times\)

### 6.3 Chunk-skipping speedup math (from the blog’s numbers)

No index vs chunk skipping:
- 42,049 ms → 304 ms
\[
\text{speedup} \approx \frac{42049}{304} \approx 138.3\times
\]

B-tree vs chunk skipping:
- 9,684 ms → 304 ms
\[
\text{speedup} \approx \frac{9684}{304} \approx 31.9\times
\]

### 6.4 What changes at 10x / 100x scale

🧠 Engineering knowledge:
- If you scale from 1B → 10B rows, you must assume the uncompressed approach becomes dominated by I/O and maintenance overhead unless you shard or compress.
- Compression tends to become *more* valuable with scale, because the raw uncompressed footprint stops fitting in memory/page cache.
- Chunk skipping becomes more valuable as the number of chunks grows, as long as metadata is selective for your query patterns.

## 7. Design decisions & alternatives

### 7.1 Why these features (hypertables + compression + chunk skipping)?

📄 From the source: The blog’s thesis is that “these challenges can all be solved” by enabling columnstore/compression and chunk-skipping indexes, while staying on Postgres.

🧠 Engineering knowledge: They target three levers:
- **Layout** (row vs column; compressed vs not)
- **Partitioning** (time chunking)
- **Pruning** (time pruning + non-time pruning via metadata)

### 7.2 Alternatives (and when to choose them)

| Approach | What it gives you | When it’s a good fit | Tradeoffs |
| --- | --- | --- | --- |
| Plain Postgres heap + B-tree indexes | Familiar, flexible | OLTP-ish workloads, selective lookups, moderate size | At extreme scale, scans/sorts can be slow; storage grows fast. |
| Declarative partitioning (vanilla Postgres) | Time partitioning & pruning | You can manage partitions yourself; no extension | Operational overhead; fewer specialized features than Timescale. |
| BRIN indexes (Postgres) | Very small “range” index for correlation | Columns correlated with physical order (often time) | Not as strong as B-tree for point lookups; still requires scanning ranges. |
| Materialized views / rollups | Pre-aggregated answers | Dashboards, repeated aggregate queries | Freshness/latency tradeoff; ETL/refresh complexity. |
| Separate analytics system (columnar DW) | Massive scan performance | Pure analytics, long retention, large scans | Data movement, dual systems, operational complexity. |
| Sharding (e.g., Citus or app-level) | Horizontal scaling | You truly outgrow a single node | Complexity (rebalancing, distributed queries). |

## 8. Failure scenarios & operations

| Failure / pitfall | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Chunk interval too small (too many chunks) | Many chunk tables; planning overhead | Slower planning, more metadata overhead | Increase chunk interval, re-chunk (migration) | Choose chunk interval based on ingestion rate and query window sizes. |
| Chunk interval too large (coarse pruning) | Queries touch many rows/chunks | Slower scans | Reduce chunk interval (migration) | Start with intervals aligned to common time filters. |
| Compression policy too aggressive | Hot queries hit compressed chunks | Latency spikes due to decompression | Relax policy threshold | Compress only “cold” data; validate hot/cold split. |
| Compression hurts some OLTP patterns | More CPU decompression | Slower point writes/updates on cold data | Keep hot data uncompressed | Separate hot vs cold tables or policies. |
| Chunk skipping not selective | Still scans many chunks | Limited improvement | Re-evaluate column choice | Enable chunk skipping on columns that correlate with chunk-level ranges. |
| Skew / correlation mismatch | Metadata ranges overlap widely | Pruning ineffective | Reconsider partitioning key(s) | Partition on a key that matches query filters when possible. |
| Bulk ingest overwhelms instance | High CPU/I/O, backpressure | Ingest times explode | Throttle ingest, increase resources | Batch sizes, parallelism tuned; monitor I/O and WAL. |

## 9. Critical evaluation

Strengths (from the blog’s demonstrated results):
- 📄 From the source: Very large storage reduction (**101 GB → 5.5 GB**) on 1B rows.
- 📄 From the source: Very large improvement on a top-N query (**6m24s → 4.4s**).
- 📄 From the source: Demonstrates a realistic pain point: filtering by a non-partition column on a time-partitioned table, and how metadata pruning can help (**~42s → 304ms**).

Limitations / missing context (what the blog doesn’t show):
- 🧠 Engineering knowledge: No distribution of runtimes (p50/p95), cache-warm vs cache-cold runs, or concurrency effects. Single “Execution Time” numbers can be misleading.
- 🧠 Engineering knowledge: Compression and chunk skipping can change write-path costs and operational complexity (policies, maintenance, background jobs).
- 🧠 Engineering knowledge: Query 3’s massive improvement likely depends on physical layout and how much data must be scanned/sorted; the blog doesn’t show query plans (`EXPLAIN (ANALYZE, BUFFERS)`), so root-cause attribution is incomplete.

Improvements you’d ask for in a production evaluation:
- Run `EXPLAIN (ANALYZE, BUFFERS)` for each query before/after.
- Measure storage separately: table heap vs indexes vs TOAST vs metadata.
- Measure ingestion under concurrent query load.
- Test additional query patterns (joins, different time ranges, different sensor selectivity).

## 10. Interview angle (Staff / Principal)

### 10.1 How to present this design

Explain it as “three layers of pruning + fewer bytes”:
- **Time chunking** prunes by time range.
- **Compression/columnar** reduces bytes scanned for analytics.
- **Chunk-skipping** adds pruning for non-time predicates by using metadata.

### 10.2 Follow-up questions (with model answers)

**Q1: Why does compression help query performance?**  
<details><summary>Answer</summary>
Compression reduces the storage footprint, which reduces bytes read from disk/page cache. Columnar layouts also allow reading only needed columns. For scan-heavy analytics, I/O is often the bottleneck, so fewer bytes means faster queries.
</details>

**Q2: Why is a B-tree index not enough for the `order_id` lookup in the blog’s demo?**  
<details><summary>Answer</summary>
A B-tree can find matching keys fast, but fetching the corresponding rows can still trigger expensive random I/O across many heap pages/chunks, especially if the working set doesn’t fit in cache. Chunk skipping prunes whole chunks before doing detailed work, which can cut I/O dramatically.
</details>

**Q3: How do you choose a chunk interval?**  
<details><summary>Answer</summary>
Pick an interval that matches typical query time windows and ingestion rate: you want pruning granularity (small enough chunks) without creating so many chunks that planning/metadata overhead dominates. You validate by measuring: number of chunks touched per common query and operational overhead.
</details>

**Q4: What makes chunk skipping effective (or ineffective)?**  
<details><summary>Answer</summary>
It’s effective when per-chunk metadata is selective for your queries (e.g., the filtered column has ranges per chunk that exclude most chunks). It’s ineffective when every chunk’s metadata range overlaps the query predicate, forcing scans anyway.
</details>

**Q5: Why did Query 1 see a smaller improvement than Query 3 in the blog?**  
<details><summary>Answer</summary>
Query 1 is already selective (single sensor, 1-minute window), so it likely reads little data even uncompressed; there’s less room to improve. Query 3 is scan+sort heavy; reducing bytes scanned and improving locality/pruning can produce outsized gains.
</details>

**Q6: What operational risks would you flag before adopting this in production?**  
<details><summary>Answer</summary>
Compression policies and background jobs can affect latency; wrong chunk interval can cause planning overhead; query patterns might not align with partitioning/metadata; and you need careful monitoring (I/O, CPU, chunk compression backlog) and rollback strategies.
</details>

### 10.3 Common mistakes

- Assuming “partitioning alone” speeds up all queries (it mostly helps when predicates align with partition keys).
- Enabling compression without validating the hot/cold boundary and workload mix.
- Interpreting single benchmark runs as production truth without plans/variance.

## 11. Key insights & reusable patterns

- **Pattern: prune early, prune often.** Use partition boundaries, then metadata, then indexes.
- **Pattern: separate hot vs cold data.** Keep recent data optimized for writes; compress older data for reads.
- **Pattern: optimize for bytes read.** On analytics, the fastest query is the one that reads the fewest bytes.

## 12. Common misconceptions

- “Compression always slows queries down.”  
  Often false for analytics: decompression CPU can be cheaper than disk I/O saved.

- “If I have a B-tree index, point lookups are always fast.”  
  Not always: at scale, heap fetches and cache misses dominate, and partition/chunk layout matters.

- “Partitioning makes non-partition predicates fast.”  
  Only if you can prune partitions, which requires either filtering by the partition key or having additional metadata (like chunk skipping).

## 13. Revision cheat sheet

- **Hypertable**: logical table → many time chunks.
- **Chunk interval**: controls pruning granularity vs overhead.
- **Compression policy**: compress chunks older than some age (keep hot data uncompressed).
- **Segmentby**: choose columns that are commonly filtered (e.g., `sensor_id`).
- **Chunk-skipping**: add metadata pruning for non-time columns (e.g., `order_id`).
- **Benchmark sanity**: always capture `EXPLAIN (ANALYZE, BUFFERS)` + variance.

## 14. Self-test questions

1) Why might a 1B-row uncompressed table be 101 GB in the blog’s benchmark, but only 5.5 GB when compressed?  
<details><summary>Answer</summary>
Compression stores repeated/similar values more compactly, and columnar layouts compress better than row layouts. The reported numbers imply ~18× compression (101/5.5).
</details>

2) What query patterns benefit the most from time-based chunking?  
<details><summary>Answer</summary>
Queries with time predicates (e.g., “last 5 minutes”, “one day range”) because they can prune chunks whose time ranges don’t overlap the predicate.
</details>

3) Why does chunk skipping matter if the table is already partitioned by time?  
<details><summary>Answer</summary>
Because some queries filter by non-time columns. Chunk skipping adds metadata so those predicates can still prune chunks, even when they don’t filter by time.
</details>

4) In the blog’s `product_orders` example, what are the three measured states and their times?  
<details><summary>Answer</summary>
No index: 42,049 ms. B-tree on `order_id`: 9,684 ms. Chunk-skipping + compression: 304 ms.
</details>

5) What’s a simple way to tell whether you’re I/O bound on a large analytical query?  
<details><summary>Answer</summary>
Use `EXPLAIN (ANALYZE, BUFFERS)` and system metrics: if you’re reading lots of blocks and waiting on storage/page cache misses while CPU is not saturated, you’re likely I/O bound.
</details>

6) What’s one risk of compressing data too early?  
<details><summary>Answer</summary>
If recent/hot data is compressed but frequently queried or updated, decompression and compressed storage may increase latency or CPU, hurting interactive workloads.
</details>

7) What’s one risk of choosing a chunk interval that is too small?  
<details><summary>Answer</summary>
Too many chunks increases metadata and planning overhead, can slow planning, and increases operational complexity.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
| --- | --- | --- |
| Intro | Billions of rows cause complexity, storage, performance issues | 📰 intro; §2 |
| Claim | Columnstore + chunk-skipping solve these challenges | 📰 intro; §3 |
| Methodology | Compare uncompressed vs compressed table | 📰 methodology; §3 |
| Timescale Cloud description | Managed Postgres with time-series features | 📰 intro (Timescale Cloud) |
| Instance details | 4 cores, 16 GB, “Time series” instance | 📰 instance details |
| Uncompressed Step 1 | `CREATE TABLE sensors_uncompressed ...` | 📰 Track A; SQL block |
| Uncompressed Step 2 | `CREATE INDEX ... (sensor_id, ts DESC)` | 📰 Track A; SQL block |
| Uncompressed Step 3 | Ingest via `timescaledb-parallel-copy` from S3 | 📰 Track A; SQL block |
| Uncompressed stats | 1B rows, ingest 49m12s, size 101 GB | 📰 Track A; §6.1 |
| Uncompressed Query 1 | SQL + execution time 38 ms | 📰 Track A; Query 1 |
| Uncompressed Query 2 | SQL + execution time 6m31s | 📰 Track A; Query 2 |
| Uncompressed Query 3 | SQL + execution time 6m24s | 📰 Track A; Query 3 |
| Compressed Step 1 | `CREATE TABLE sensors_compressed ...` | 📰 Track B; SQL block |
| Compressed Step 2 | `CREATE INDEX ...` | 📰 Track B; SQL block |
| Compressed Step 3 | `create_hypertable ... 1 hour` | 📰 Track B; SQL block; §5.1 |
| Compressed Step 4 | Enable compression + `compress_segmentby='sensor_id'` | 📰 Track B; §5.2 |
| Compressed Step 5 | Compression policy 24 hours | 📰 Track B; §5.2 |
| Compressed Step 6 | Ingest via `timescaledb-parallel-copy` | 📰 Track B; SQL block |
| Compressed stats | 1B rows, ingest 1h03m21s, size 5.5 GB | 📰 Track B; §6.1 |
| Compressed Query 1 | SQL + execution time 20 ms | 📰 Track B; Query 1 |
| Compressed Query 2 | SQL + execution time 5 min | 📰 Track B; Query 2 |
| Compressed Query 3 | SQL + execution time 4.4 sec | 📰 Track B; Query 3 |
| Key takeaways | ~95% storage reduction; Q1 47.37% faster; Q2 23% faster; Q3 98.83% faster | 📰 key takeaways; §6 |
| Chunk-skipping intro | Feature in TimescaleDB 2.16.0; use metadata to prune chunks | 📰 Track C; §5.4 |
| Explanation | Partitioning helps only when filtering by partition key(s) | 📰 Track C; §1.3; §5.4 |
| `product_orders` schema | Create table with order fields | 📰 Track C; SQL block |
| Hypertable conversion | Partition by `order_date` with 4-day chunks | 📰 Track C; SQL block |
| Ingest query | Generate 50M rows, 1/min from Jan 1 2023 | 📰 Track C; SQL block |
| No-index lookup | `order_id=50000000` takes 42,049 ms | 📰 Track C; SQL block; §5.5 |
| Add B-tree index | `create index order_id ...` | 📰 Track C; SQL block |
| B-tree lookup | Execution time 9,684 ms | 📰 Track C; SQL block; §5.5 |
| Enable chunk skipping | Compress, compress chunks, enable chunk skipping | 📰 Track C; SQL block; §5.4 |
| Post-chunk-skip lookup | Execution time 304 ms | 📰 Track C; SQL block; §5.5 |
| Optimization summary table | No index vs B-tree vs chunk skipping results | 📰 Track C; table; §5.5 |
| Conclusion bullets | Hypertables + columnstore + chunk skipping improve performance and storage | 📰 conclusion; TL;DR; §11 |
| Call to action | “Sign up for a free Timescale Cloud account” | 📰 conclusion (noted as source conclusion) |

## References

- Related note (not read/edited for this assignment): `notes/tigerdata/tigerdata-postgres-partitioning-hypertables.md`
