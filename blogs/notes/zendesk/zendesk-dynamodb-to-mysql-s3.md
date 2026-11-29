# Moving from DynamoDB to tiered storage with MySQL+S3 — Explained

> **Source:** [Moving from DynamoDB to tiered storage with MySQL+S3](https://zendesk.engineering/moving-from-dynamodb-to-tiered-storage-with-mysql-s3-cb3dc9bf813a) · Zendesk · Nov 9, 2023  
> **Concept:** 05-databases-storage-and-caching  
> **Related sources used:** none  
> **Access notes:** Source was provided via local cache (`sources/cache/zendesk-dynamodb-to-mysql-s3.md`). The original post’s images/graphs were not captured, so diagrams and “graphs” are recreated from the text (structure preserved, exact plotted values not available).  
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Zendesk originally built a feature that **persists an event stream into DynamoDB** so customers can retrieve their logs later. It worked well as a **key/value** use case, but **cost** became the blocker as they scaled.

📄 From the source: They tried lowering DynamoDB costs by switching to **provisioned billing mode**, which reduced cost by **~50%**, but they still couldn’t sustain the trajectory as customer count and data volume grew.

📄 From the source: Cost also grew whenever they needed new query capabilities. Each new “query by another field” required adding **Global Secondary Indices (GSIs)**, which multiplied cost.

📄 From the source: They evaluated alternatives within an AWS-heavy stack:
- **S3**: extremely cheap storage, but limited querying unless using **S3 Select**, and it’s not easy to support **time-windowed streaming** from Kafka directly.
- **Hudi + S3**: already used in their data lake, but it would make data **delayed (~24 hours)** and adds operational complexity to manage/debug.
- **Elasticsearch**: good queryability, but their self-hosted ES on EC2 would be **as expensive as DynamoDB** at their data size.
- **MySQL**: great queryability, but **billions of rows** don’t scale well without **sharding**.

📄 From the source: They chose a **hybrid** approach: write logs from Kafka into **MySQL**, then **periodically upload older rows to S3** and remove them from MySQL. This gives:
- Cheaper-than-Dynamo storage growth (S3 is “dirt cheap”, Aurora MySQL doesn’t scale cost as aggressively as DynamoDB as data grows).
- Easy querying (MySQL is easy; S3 Select is “good too”).
- Reasonable API performance.

📄 From the source: Their workflow (ingestion + tiering) works like this:
1. A Kafka consumer picks up logs in **JSON**.
2. Logs are written to a **MySQL `buffer` table**.
3. **Every hour**, a background job reads the **`metadata` table** to find the **last row** uploaded to S3.
4. The job reads **batches of 10,000** logs from `buffer` and uploads each batch as a file to **S3**.
5. For each uploaded S3 file, the job writes a `metadata` entry recording: the S3 path, the number of logs in the file, the last processed log ID, and the last timestamp included.

📄 From the source: The `metadata` schema (as shown in the post) stores:
- `end_time_ms`: last timestamp in that file
- `file_path`: the S3 object path
- `log_count`: number of logs in the object
- `last_log_id`: the **ULID** of the last processed log

📄 From the source: Upload continues until all `buffer` rows are uploaded **except the last 5 minutes** to avoid issues from **late Kafka deliveries** (ordering issues).

📄 From the source: Another hourly background job deletes data older than **4 hours** from `buffer`, controlling table size.

📄 From the source: Serving reads: when a client queries logs, the system aims to return results quickly by querying **S3** (cheap storage) and **MySQL** (hot buffer) as needed.

📄 From the source: The query path is:
1. Use the requested time window to find relevant S3 files using `metadata` in MySQL.
2. If the caller has **no additional filters** (no user-id, URL, etc.), choose enough S3 files to satisfy the desired result count using `metadata.log_count`.
3. For each chosen S3 file, run an **S3 Select** query filtering by `timestamp` and applying a `LIMIT`. Example:

```sql
SELECT * FROM S3Object s WHERE s."timestamp" >= '%s' AND s."timestamp" < '%s' LIMIT 100
```

4. Run those S3 Select queries **in parallel**.
5. If S3 results are insufficient, fetch more logs from the MySQL `buffer` table.

📄 From the source: Their performance takeaway: S3 Select was “surprisingly fast” given they used **10,000 items per file**; and extremely cheap. They saw most responses around **200–500 ms**, with occasional spikes into **seconds** (not yet optimized; they mention possibly tuning the number of logs per S3 file).

📄 From the source: After building this pipeline, they hit a bottleneck: filtering by fields other than timestamp (e.g., filtering by `user-id`). Without an index, they’d potentially need to **scan all S3 files** in the time window. That is slow and expensive, and it makes parallelization tricky (you can’t easily know which subset of files will contain hits).

📄 From the source: Their first optimization attempt was to **duplicate data in S3**: create extra S3 files partitioned by filterable fields (e.g., per user-id). They also duplicated metadata and added a `file_type` marker. But this quickly became unmanageable due to combinations:
- per user-id
- per url
- per (user-id AND url)
- ...

📄 From the source: They moved to two probabilistic data structures attached to each S3 object’s metadata:
- **Bloom filter**: answers “is this value definitely not in this S3 file?” If “yes”, skip scanning that file. If “no”, it might be present (false positives are possible).
- **Count-Min Sketch (CMS)**: estimates how many times a value occurs in the file. Combined with bloom filters, this helps decide which files to scan to satisfy a page size without scanning everything.

📄 From the source: For queries like “user-id = X”:
1. Read `metadata` rows overlapping the time range.
2. For each metadata row, read the bloom filters and CMS for the requested filter(s) from a table like:

```sql
CREATE TABLE `metadata_bloom_filters` (
  `id` binary(16) NOT NULL,
  `metadata_id` binary(16) NOT NULL,
  `name` varchar(255) DEFAULT NULL, # name of field in log, e.g. "user_id"
  `bloom_filter` text,              # serialized bloom filter
  `count_min_sketch` text,          # serialized count-min sketch
);
```

3. If the bloom filter says “might contain”, add the file to the candidate scan list.
4. Use CMS estimated counts to stop early once the estimated number of matching logs is enough to fill a response page.

📄 From the source: They can have one bloom/CMS per field; for multi-field filtering they check each field’s bloom filter (and can use CMS to rank/prioritize).

📄 From the source: Worst-case behavior remains: bloom filters can produce all false positives and return empty results for a page. Zendesk’s API uses **cursor-based pagination**, so the response includes `has_more` and the client can request the next page (cursor derived from the **last ULID** in the last S3 file scanned). Eventually `has_more=false` when there are no more S3 files in the time window.

📄 From the source: Cost outcome after moving off DynamoDB: their costs were **<20%** of their *provisioned DynamoDB costs*. And **<10% of that 20%** was for combined S3 storage + S3 Select; the remaining **90+%** was Aurora.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| DynamoDB | AWS managed key/value + document database; in this story it was the first store for persisted log events, but it became too expensive as data and indexes grew. |
| Provisioned billing mode | DynamoDB capacity mode where you pre-allocate read/write capacity units; Zendesk used it to cut costs (~50%) compared to their previous approach. |
| Global Secondary Index (GSI) | DynamoDB secondary index that enables queries by a different key; each extra GSI increased Zendesk’s cost for making new fields queryable. |
| Event stream | A continuous sequence of log events produced over time; here, customer logs flowing through Kafka. |
| Kafka | Distributed log / pub-sub; in this system it is the source of truth for log ingestion into storage, and late deliveries can affect ordering. |
| Late delivery | A record arrives later than expected (e.g., due to retries or consumer lag); relevant because Zendesk intentionally keeps the last 5 minutes in MySQL to avoid ordering issues. |
| Tiered storage | Keeping “hot” recent data in a fast store (MySQL) and “cold” older data in a cheaper store (S3), while retaining query access across both. |
| Aurora MySQL | AWS managed MySQL-compatible database; here it holds the “buffer” (hot) logs and metadata needed to query S3 efficiently. |
| Buffer table | The MySQL table holding recently ingested logs before they’re moved to S3; it’s capped by periodic deletes. |
| Metadata table | MySQL table tracking each S3 object: its time coverage, last log ID, and row count; used for query planning and pagination. |
| `end_time_ms` | Metadata column storing the last timestamp included in an S3 file; used to pick objects overlapping a time window. |
| `log_count` | Metadata column storing how many logs are in a given S3 file; used to select “enough” files when there are no extra filters. |
| ULID | Universally Unique Lexicographically Sortable Identifier; a time-sortable ID Zendesk uses as a stable cursor/pagination anchor across files. |
| S3 | AWS object storage; used for cheap, durable storage of older logs as files. |
| S3 object | A single file stored in S3 at some path; here, each object typically contains 10,000 JSON log records (per batch). |
| S3 Select | S3 feature to run a SQL-like query against object contents; here, it’s used to filter logs by timestamp (and potentially other fields) without downloading whole objects. |
| Time-window query | A query scoped to \([start, end)\) timestamps; used to find relevant S3 objects and rows in MySQL. |
| Scan | Reading through object content to find matches; expensive when many objects must be scanned and filters are selective. |
| Bloom filter | Probabilistic set membership structure: can say “definitely not present” (no false negatives) or “maybe present” (false positives possible). |
| False positive | Bloom filter says “maybe present” but the item is not actually present; this can waste S3 Select scans. |
| Count-Min Sketch (CMS) | Probabilistic frequency structure that estimates how many times a key appears; overestimates are possible, and it’s used to prioritize which files to scan. |
| Cursor-based pagination | Pagination by a stable cursor (not by offset); here, the cursor is derived from ULIDs / scanned file ordering and accompanied by `has_more`. |
| `has_more` | Boolean response field telling the client there might be additional matches after this page; useful when probabilistic filters can miss “hits” within scanned files. |
| Hudi | Data-lake table format that supports incremental writes on object storage; rejected here because their pipeline would have ~24h delay and operational complexity. |
| Data lake | Centralized store for analytics/batch; mentioned to contrast “delayed analytics ingestion” vs “low-latency API queries.” |
| Elasticsearch (self-hosted) | Search/index system; rejected here because the required EC2 capacity would be as expensive as DynamoDB at their scale. |
| Sharding | Splitting a dataset across multiple DB instances; noted as the requirement if MySQL were to scale to billions of rows permanently. |
| Background job | Scheduled worker process; here, hourly jobs upload to S3 and delete old buffer rows. |
| “Hot” vs “cold” data | Recent data in MySQL (“hot”) for fast access and ordering safety; older data in S3 (“cold”) for low cost. |
| Parallel S3 Select | Running multiple S3 Select queries at the same time to reduce wall-clock latency when querying multiple objects. |
| Combinatorial explosion | The growth in number of derived S3 files when duplicating data by every filter field and combination of fields; led Zendesk to prefer bloom/CMS. |

## TL;DR (5 bullets max)

- **Zendesk moved log storage from DynamoDB to a tiered design (Aurora MySQL + S3)** to control runaway cost, especially the cost of adding new GSIs for new query fields.  
- **MySQL buffers recent logs**, then hourly jobs **batch-upload 10,000-log files to S3** and write metadata so reads can locate the right objects quickly.  
- **Reads hit S3 via S3 Select in parallel** (typically ~200–500 ms per the post), then fall back to the MySQL buffer if needed.  
- **Filtering by non-timestamp fields** is made practical by attaching **Bloom filters + Count-Min Sketches** per S3 file, reducing the number of objects to scan.  
- Post-migration cost was **<20% of provisioned DynamoDB**, with **S3+S3 Select <10% of that** and **Aurora 90+%** of the new spend.  

## 1. Prerequisites — concepts you need first

### 1.1 DynamoDB GSIs and why they cost money

**What it is:** A DynamoDB **GSI** is a separate index structure that lets you query items by an alternate key (e.g., “find logs by `user_id`”).  
**Why it matters here:** Zendesk’s cost grew whenever they made a new field queryable, because each new GSI duplicates storage and write work.  
**How it works (tiny example):** Suppose your base table is keyed by `(tenant_id, ulid)`. If you also need queries by `(tenant_id, user_id)`, DynamoDB maintains an additional index where each write inserts into both the base table and the index. So write cost and stored bytes rise roughly proportional to the number of indexes.

### 1.2 Tiered storage: hot MySQL + cold S3

**What it is:** Keep recent “hot” records in a database optimized for interactive reads/writes, and older “cold” records in cheaper object storage.  
**Why it matters here:** Zendesk needs low-latency API queries, but cannot afford to keep all historical logs in a high-cost indexed store.  
**How it works (tiny example):** “Last 4 hours” in MySQL, “older than 4 hours” in S3. When a query asks for the last day, the system queries S3 for the first 20 hours and MySQL for the last 4 hours, then merges results.

### 1.3 Kafka ordering, lag, and “late deliveries”

**What it is:** Kafka delivers records in order per partition, but real pipelines often see **late arrivals** due to retries, consumer lag, or rebalances.  
**Why it matters here:** Zendesk avoids uploading the newest 5 minutes to S3 so that “out-of-order” arrivals won’t break a file’s assumed ordering window.  
**How it works (tiny example):** If you cut an S3 file at 12:00:00, but an event with timestamp 11:59:50 arrives at 12:03:00, you risk storing it in a newer file and later queries by time must check both files. Keeping a 5-minute “safety buffer” reduces this.

### 1.4 S3 Select: querying object contents without downloading the whole file

**What it is:** S3 Select runs a SQL-like filter/projection on an object, returning only matching rows (still scanning internally).  
**Why it matters here:** It’s how Zendesk queries “cold” data cheaply and fast enough for an API.  
**How it works (tiny example):** If an object contains newline-delimited JSON, S3 Select can evaluate `WHERE timestamp BETWEEN ... LIMIT 100`, returning only those 100 rows instead of streaming the entire object to the service.

### 1.5 Bloom filter: “definitely not” vs “maybe”

**What it is:** A Bloom filter is a bit-array plus \(k\) hash functions. It supports membership checks with **no false negatives** and **some false positives**.  
**Why it matters here:** It lets Zendesk skip scanning S3 files that definitely don’t contain a requested filter value (like `user_id=42`).  
**How it works (tiny example):**  
Bit array size \(m=16\), \(k=2\) hashes. Insert `user_id=42` hashes to positions 3 and 11 → set those bits. Query `user_id=99` hashes to positions 5 and 11. Because bit 5 is 0, it’s **definitely not present** → skip that file.

### 1.6 Count-Min Sketch: fast frequency estimates

**What it is:** A CMS is a 2D array of counters: \(d\) hash functions each map a key to a column in width \(w\); increment all \(d\) counters on insert; estimate count as the **minimum** of those counters.  
**Why it matters here:** Even if 100 files might contain `user_id=42`, CMS helps estimate which subset likely has enough hits to fill the page without scanning all 100.  
**How it works (tiny example):** If for a given file, CMS estimates `count(user_id=42) ≈ 37`, and you need 100 results total, you may scan the top few files until the summed estimates exceed 100, then stop.

## 2. The problem

📄 From the source: Zendesk needed to persist customer logs from an event stream so customers can query them back later. DynamoDB fit the key/value pattern, but:
- **Cost scaled too fast** with data growth and more customers.
- Reducing cost via provisioned mode helped (~50%), but remained unsustainable.
- Adding queryability by additional fields required **GSIs**, which multiplied cost.

🧠 Engineering knowledge: This is a common pattern: interactive log retrieval wants “search-like” features (filter by user, URL, timestamp). Secondary indexes are what make those queries fast, but indexes are expensive because they duplicate data/compute.

📄 From the source: Alternatives each had a fatal flaw for their constraints:
- S3 alone is cheap but not very queryable and not natural for streaming ingestion.
- Hudi + S3 introduces ~24h delay and operational complexity.
- Self-hosted Elasticsearch would be too expensive.
- MySQL alone would require sharding at billions of rows.

So they needed: **low-ish latency queries** + **cheap long-term retention** + **support for more filters over time** without a GSI-like cost multiplier.

## 3. The solution at a glance

```mermaid
flowchart TD
  K["Kafka (JSON logs)"] --> C["Consumer / ingestion service"]
  C --> B["Aurora MySQL: buffer table (hot ~4h)"]
  C --> M["Aurora MySQL: metadata tables"]

  subgraph Tiering["Hourly tiering jobs"]
    U["Uploader job (hourly)"] -->|read batches of 10,000| B
    U -->|write objects| S["S3 bucket (cold files)"]
    U -->|write per-object metadata| M
    D["Delete job (hourly)"] -->|delete rows older than 4h| B
  end

  API["Log query API"] --> Q["Query planner"]
  Q --> M
  Q -->|parallel S3 Select| S
  Q -->|fallback / newest logs| B
  Q --> API
```

In simple terms: **MySQL is the hot buffer + index of what’s in S3**, and **S3 stores the bulk log payload cheaply**. Queries use MySQL metadata to decide which S3 objects to run S3 Select against, and only hit MySQL buffer for the newest slice or when S3 didn’t return enough rows.

## 4. How it works — step by step

### Running example

💭 Assumption / hypothetical: A customer requests logs for:
- `tenant_id = t_123`
- time range: `[12:00, 13:00)`
- filter: `user_id = 42`
- page size: `limit = 100`
- cursor: empty (first page)

### 4.1 Write path: Kafka → MySQL buffer → S3

1. Consumer reads JSON log events from Kafka.
2. Each log is inserted into MySQL `buffer` with fields like: `(ulid, tenant_id, timestamp_ms, payload_json, user_id, url, ...)`.
3. Hourly uploader job:
   - Reads `metadata` to find `last_log_id` (where it left off).
   - Selects the next 10,000 rows from `buffer` (excluding newest 5 minutes).
   - Writes them to a new S3 object.
   - Inserts a `metadata` row describing that object (path, `log_count=10000`, `end_time_ms`, `last_log_id`).
   - Also stores bloom/CMS blobs in `metadata_bloom_filters` for supported filter fields (e.g., `user_id`).
4. Hourly delete job:
   - Deletes `buffer` rows older than 4 hours.

### 4.2 Read path: MySQL metadata → S3 Select (parallel) → MySQL fallback

1. Query planner fetches `metadata` rows whose time window overlaps `[12:00, 13:00)`.
2. It checks bloom filters for `user_id=42` to discard files that definitely cannot match.
3. It uses CMS estimates to pick a subset of remaining files likely to contain at least 100 matches.
4. It runs S3 Select against those chosen objects in parallel (each query also filters by the requested time window).
5. It merges S3 Select results, sorts/filters according to pagination cursor rules (ULID-based), and returns up to 100 logs plus `has_more`.
6. If fewer than 100 results were returned, it queries MySQL `buffer` for additional matches (this captures newest logs not yet uploaded and guards against empty S3 hits).

### 4.3 Sequence diagram (request lifecycle)

```mermaid
sequenceDiagram
  participant Client as Client
  participant API as Log API
  participant DB as Aurora MySQL
  participant S3 as S3 Select

  Client->>API: GET /logs?start=12:00&end=13:00&user_id=42&limit=100
  API->>DB: Query metadata rows for time window
  DB-->>API: metadata rows + bloom/CMS blobs
  API->>API: Filter candidate files via bloom, choose via CMS
  par S3 Select per file
    API->>S3: Select rows, WHERE timestamp in window, LIMIT 100
    S3-->>API: matching rows
  end
  API->>DB: If needed, query buffer table for remaining hits
  DB-->>API: buffer rows
  API-->>Client: 100 rows + has_more + cursor
```

## 5. Deep dive — internals

### 5.1 Data model: `buffer` and `metadata`

In simple terms: `buffer` stores the newest logs; `metadata` is an “index of S3 objects” so you can find and query the right files fast.

**Recreated schema from the post (metadata):**

```sql
CREATE TABLE `metadata` (
  `id` binary(16) NOT NULL,
  `end_time_ms` bigint(20) DEFAULT NULL,    # last timestamp this file contains
  `file_path` varchar(255) DEFAULT NULL,    # path of S3 file
  `log_count` int(11) DEFAULT NULL,         # count of the logs this S3 file contains
  `last_log_id` binary(16) NOT NULL         # ULID of last log we processed
);
```

🧠 Engineering knowledge: In a production schema you’d typically also include:
- a start time (`start_time_ms`) so you can precisely test overlap with a time window,
- a tenant/customer key (`tenant_id`),
- and something that captures object ordering (e.g., monotonic ULID range).

**Why the design works:** The metadata table allows the query service to decide “which S3 objects matter” without listing S3 or scanning many objects blindly.

**ASCII picture of metadata as an index:**

```
metadata rows (ordered by time / ULID)
┌───────────┬────────────┬──────────┬───────────┬──────────────┐
│ file_path │ end_time   │ log_cnt  │ last_ulid │ (indexes...) │
├───────────┼────────────┼──────────┼───────────┼──────────────┤
│ s3://...1 │ 12:05:00   │ 10000    │ 01HF...A  │ bloom/CMS    │
│ s3://...2 │ 12:10:00   │ 10000    │ 01HF...B  │ bloom/CMS    │
│ ...       │ ...        │ ...      │ ...       │ ...          │
└───────────┴────────────┴──────────┴───────────┴──────────────┘
```

### 5.2 Hourly uploader job: batching 10,000 rows into one S3 object

In simple terms: once per hour, a job copies “old enough” buffer rows into S3 files of 10,000 logs each, and records one metadata row per file.

📄 From the source: uploader job behavior:
- Runs **every hour**.
- Starts from the last uploaded row (`metadata` tells it `last_log_id`).
- Uploads in **batches of 10,000**.
- Stops short of the newest **5 minutes**.

**Pseudocode (behavioral, not Zendesk code):**

```text
uploader_hourly():
  checkpoint = read_last_log_id_from_metadata()
  cutoff_time = now() - 5 minutes

  while true:
    batch = select 10_000 rows from buffer
            where ulid > checkpoint
              and timestamp < cutoff_time
            order by ulid asc
    if batch empty: break

    obj_path = write_batch_to_s3(batch)
    end_time_ms = max(batch.timestamp_ms)
    last_ulid = max(batch.ulid)

    insert into metadata(file_path, end_time_ms, log_count, last_log_id)
      values(obj_path, end_time_ms, len(batch), last_ulid)

    insert bloom/CMS blobs for obj into metadata_bloom_filters
    checkpoint = last_ulid
```

🧠 Engineering knowledge: The “10,000 per file” is an important tuning knob:
- Larger files: fewer S3 objects and fewer metadata rows, but each S3 Select may scan more data and have higher latency variance.
- Smaller files: more parallelism and more precise skipping, but more metadata overhead and more S3 Select requests.

### 5.3 Hourly delete job: keeping the MySQL buffer small

In simple terms: a second hourly job deletes `buffer` rows older than ~4 hours so MySQL doesn’t grow without bound.

📄 From the source: The delete job:
- Runs **every hour**
- Deletes rows older than **4 hours**

**Worked example:** If `buffer` keeps 4 hours, and ingestion is 50k logs/min, then the buffer holds \(\approx 50{,}000 \times 60 \times 4 = 12\) million rows.  
💭 Assumption / hypothetical: The point isn’t the exact number—only that it is bounded and predictable.

### 5.4 Query planning with `log_count` when there are no filters

In simple terms: if the caller only filters by time, the system can pick “enough” S3 files by summing `log_count` instead of scanning everything.

📄 From the source: When no other filters are specified:
- Select enough S3 files to satisfy “number of results we want” using `log_count`.

**Tiny example:** Want 100 logs. Metadata rows show:
- file1: `log_count=10,000`
- file2: `log_count=10,000`

Then scanning one file is enough to find 100 logs (because time filter plus LIMIT). You still might choose 1–2 files depending on the distribution of timestamps within the file.

### 5.5 S3 Select execution: parallel “micro-queries” across objects

In simple terms: the service runs one S3 Select query per chosen S3 object, and does them in parallel to reduce wall-clock latency.

📄 From the source: S3 Select query example:

```sql
SELECT * FROM S3Object s WHERE s."timestamp" >= '%s' AND s."timestamp" < '%s' LIMIT 100
```

**Mermaid sketch of parallelism:**

```mermaid
flowchart LR
  API["Query service"] --> Q1["S3 Select on object A"]
  API --> Q2["S3 Select on object B"]
  API --> Q3["S3 Select on object C"]
  Q1 --> API
  Q2 --> API
  Q3 --> API
```

🧠 Engineering knowledge: Parallelism reduces **p95 latency** when each object has a non-trivial scan cost, but you must cap concurrency to avoid:
- saturating network/CPU,
- hitting S3 request limits,
- and creating “noisy neighbor” effects across tenants.

### 5.6 The “filtering is hard” problem on S3 objects

In simple terms: without an index, filtering by `user_id` over S3 means scanning lots of files you don’t need, which is slow and costs money.

📄 From the source: The hard case:
- If client filters by field besides timestamp (like user-id), you might scan **ALL** S3 files in the time range.
- That makes it hard to decide what to do in parallel (you don’t know which files will match).

**ASCII visualization (recreated):**

```
Time window -> many S3 files
[file1][file2][file3]...[file100]
 user_id=42 might appear sparsely, e.g. 1 hit per file.
 Without indexing, you scan everything to be safe.
```

### 5.7 First attempt: duplicating data per filter field (why it explodes)

In simple terms: making “per-user files” sounds cheap because S3 is cheap, but the number of derived files (and metadata) grows very fast as you add more fields and combinations.

📄 From the source: Their first attempt:
- Keep the “normal” file with all 10,000 logs.
- Also create extra files partitioned by the filterable field (e.g., per user-id).
- Create a `metadata` row per derived file with `file_type`.

📄 From the source: Why it became cumbersome:
- You’d need a file per user-id filter, per url filter, and also per combination (user-id + url + ...).

**Table: why combinations blow up**

| Filter fields supported | Derived “combination” partitions you might need |
|---|---|
| 1 field (`user_id`) | `user_id` |
| 2 fields (`user_id`, `url`) | `user_id`, `url`, `user_id+url` |
| 3 fields (`user_id`, `url`, `status`) | `user_id`, `url`, `status`, `user_id+url`, `user_id+status`, `url+status`, `user_id+url+status` |

🧠 Engineering knowledge: That’s \(2^n - 1\) combinations. Even if S3 storage is cheap, **write amplification** and metadata management can dominate.

### 5.8 Bloom filters per S3 file: skipping guaranteed non-matches

In simple terms: store a compact summary of which values appear in each file, so you can skip files that definitely don’t contain the requested value.

📄 From the source: Bloom filter semantics:
- If it says “definitely not in this file”, you can skip scanning it.
- If it says “maybe”, you must scan (false positives possible).

**Worked bloom filter example (small numbers):**

💭 Assumption / hypothetical: Let \(m=32\) bits, \(k=3\) hashes. Insert `user_id=42`. Bits set: `{2, 9, 25}`.  
Query `user_id=99` maps to `{9, 17, 31}`. Bit 17 is 0 → “definitely not” → skip.

**How this attaches to Zendesk metadata:** each `metadata` row points to one S3 object. The system stores one bloom filter per filterable field for that object.

### 5.9 Count-Min Sketch per S3 file: estimating “how many hits are in here”

In simple terms: bloom filters tell you “which files might match”; CMS tells you “which of those files likely has enough matches” to fill a page.

📄 From the source: CMS is used so:
- You don’t have to scan 100 candidate files just because each might contain 1 match.
- You can stop scanning once estimated counts fill the page size.

**Worked CMS example (toy):**

💭 Assumption / hypothetical: CMS with width \(w=8\), depth \(d=2\). For an object:
- hash1(`user_id=42`) → col 3, counter=40
- hash2(`user_id=42`) → col 6, counter=37  
Estimate is `min(40, 37) = 37`.

If you need 100 results and three objects estimate \([37, 41, 28]\), you scan those three (sum 106) instead of scanning all 100 candidate files.

### 5.10 Schema for bloom/CMS blobs: `metadata_bloom_filters`

In simple terms: there’s a separate table keyed by `metadata_id` storing serialized bloom filters and CMS structures per field name.

📄 From the source: Example schema:

```sql
CREATE TABLE `metadata_bloom_filters` (
  `id` binary(16) NOT NULL,
  `metadata_id` binary(16) NOT NULL,
  `name` varchar(255) DEFAULT NULL, # name of field in log, e.g. "user_id"
  `bloom_filter` text,              # serialized bloom filter
  `count_min_sketch` text,          # serialized count-min sketch
);
```

🧠 Engineering knowledge: Storing these as `text` implies a serialization choice (e.g., Base64 of bytes). In practice you’d care about:
- compression (bloom filters are bit arrays),
- versioning (schema evolution),
- and size limits (row size, read amplification when loading many blobs).

### 5.11 Multi-field filters: combining bloom filters (and CMS)

In simple terms: to support filtering by multiple fields, check each field’s bloom filter; only keep files that pass all “might contain” checks.

📄 From the source: “We can have 1 bloom/count-min sketch for each field… and when we want to filter by multiple fields we just have to check existence in their corresponding bloom filters.”

**Tiny example:** For file F:
- bloom(`user_id=42`) → maybe
- bloom(`url="/checkout"`) → definitely not  
Then the file is excluded without scanning.

### 5.12 Pagination and worst-case false positives: `has_more` with ULID cursor

In simple terms: probabilistic filtering means you can scan a bunch of files and still return 0 hits. Cursor pagination + `has_more` lets the client keep searching without the server doing “hours-long” scans in one request.

📄 From the source:
- Worst case: bloom filters yield all false positives → you may scan many files and return empty results.
- Zendesk uses cursor-based pagination and returns `has_more`.
- Next page cursor is based on the **last ULID** in the last scanned S3 file.
- Eventually `has_more=false` when there are no more files in the time range.

**Response sketch (hypothetical):**

```json
{
  "results": [],
  "has_more": true,
  "next_cursor": "ulid:01HF...B"
}
```

🧠 Engineering knowledge: This is a pragmatic contract: it bounds server work per request, even when data distribution is adversarial.

## 6. Scaling & performance math

💭 Assumption / hypothetical: Suppose a tenant produces 2 million logs/hour. With batches of 10,000 logs per S3 object:
- Objects/hour ≈ \(2{,}000{,}000 / 10{,}000 = 200\)
- Objects/day ≈ \(200 \times 24 = 4{,}800\)

**Metadata size:** 4,800 metadata rows/day/tenant is manageable, but the bloom/CMS blobs could dominate storage and query-time IO if not carefully sized and cached.

**Query concurrency:** If a 1-hour query window overlaps ~200 objects and bloom filters cut it down to 10 candidates:
- Parallel S3 Select queries = 10  
If each takes ~300 ms (in the 200–500 ms range reported), wall-clock could be close to ~300–600 ms plus merge overhead.

**Where the real bottleneck tends to be:**
- If the filter is highly selective, you need good bloom/CMS quality to avoid scanning lots of empty files.
- Spiky latency into seconds (reported) suggests variability in S3 Select scan time, object size/layout, or request concurrency.

**10× / 100× scale thought experiment (what changes):**
- 10× more logs/hour → 10× more objects/hour unless you increase batch size.
- If you increase batch size to reduce object count, each S3 Select scans more bytes and latency variance rises.
- So you likely need: adaptive batch sizing, capped per-request S3 Select fanout, caching of metadata + bloom/CMS in memory, and maybe per-tenant isolation.

📄 From the source: They explicitly call out one key tuning knob: “possibly playing with the number of logs per S3 file.”

## 7. Design decisions & alternatives

### 7.1 Why “MySQL + S3” is a reasonable hybrid

| Option | Strengths | Weaknesses (in this use case) |
|---|---|---|
| DynamoDB | Managed, scalable, low ops; good key/value access | Cost grew unsustainably; new query fields required GSIs which multiplied cost (source). |
| S3 only | Very cheap storage | Limited queryability; awkward for streaming/time-window use without more machinery (source). |
| Hudi + S3 | Structured lake storage, incremental writes | ~24h delay and operational complexity/debuggability (source). |
| Elasticsearch | Great queryability | At their scale would be as expensive as DynamoDB when self-hosted on EC2 (source). |
| MySQL only | Great queryability, simple API patterns | Billions of rows need sharding; expensive if used as the full historical store (source). |
| MySQL + S3 (chosen) | Cheap cold storage + queryable hot layer; metadata makes S3 queryable | Complexity: tiering jobs, metadata correctness, probabilistic indexing, read-path fanout. |

### 7.2 Why probabilistic indexes (bloom/CMS) fit S3 Select

🧠 Engineering knowledge:
- S3 Select still “scans” data within objects; you want to reduce the number of objects you scan.
- Bloom filters are compact and fast; they reduce object fanout.
- CMS adds a “priority ordering” so you can stop early for page size.

This combination gives a **best-effort index** without the storage/cost explosion of “pre-partitioning into many S3 objects per filter combination.”

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Uploader job lags or stops | Missing new `metadata` rows; backlog metrics | Queries rely more on MySQL buffer; S3 coverage incomplete | Restart job; re-run from `last_log_id` | Job health checks; idempotent uploads; alert on lag |
| Delete job runs too aggressively | Sudden drop in buffer row count | Data loss for newest logs not yet uploaded | Restore from Kafka replay if possible | Use safe cutoff (4h); transactional delete; dry-run safeguards |
| Late Kafka deliveries beyond 5 min | Out-of-order timestamps in S3 / buffer overlap | Time-window queries may miss or duplicate | Increase safety window; handle overlaps in query logic | Monitor late arrival distribution; tune cutoff |
| Inconsistent metadata vs S3 objects | 404 on S3 path; metadata points to missing object | Query errors or missing results | Reconcile metadata vs bucket; re-upload | Two-phase commit pattern (write object then metadata); periodic audits |
| Bloom/CMS blobs corrupted or too large | Deserialization errors; slow metadata reads | More scans, worse latency, higher cost | Recompute from object content | Versioned encoding; size limits; checksums |
| Bloom filter false positives dominate | High scan rate; many S3 Selects return 0 rows | Latency spikes and cost increases | Reduce false positive rate by increasing bloom size or lowering items/file | Size bloom for target FPR; cap items/object |
| S3 Select throttling or high latency | Elevated S3 error rates; p95/p99 spikes | Requests slow/fail | Retry with backoff; fall back to MySQL where possible | Concurrency caps; request budgets; circuit breakers |
| Hot tenant overloads query fanout | Per-tenant S3 Select count spikes | Noisy-neighbor effects | Rate limit per tenant; degrade features | Quotas; admission control; caching |

Operationally, the “must have” dashboards are: uploader lag, delete rates, buffer table size, S3 Select latency/error rates, per-request fanout count, and bloom/CMS hit rates (how often bloom says “maybe” vs actual hits).

## 9. Critical evaluation

**Strengths**
- 📄 From the source: Large cost reduction: **<20%** of provisioned DynamoDB costs, with S3+Select a small fraction and Aurora dominating spend.
- Tiered design makes the “hot” footprint bounded (buffer deletes) and the “cold” footprint cheap (S3).
- Bloom + CMS provides an index-like capability without fully indexing everything in a database.

**Weaknesses / hidden assumptions**
- Correctness and UX depend on pagination contracts (`has_more`) when probabilistic filters lead to empty pages.
- S3 Select performance variability (they observe spikes into seconds) can create tail latency risk.
- Metadata tables become a critical dependency; corruption/bugs can make S3 data effectively “invisible.”

**Improvements worth considering (hypothetical)**
- Store additional metadata columns (start time, tenant id, min/max ULID) to tighten object selection.
- Cache bloom/CMS in memory; avoid reading large blobs per request.
- Consider adjusting batch size dynamically based on query patterns (smaller files for high-selectivity fields).

## 10. Interview angle (Staff / Principal)

### 10.1 How to present this design

Frame it as: “We reduced cost by moving from an indexed NoSQL store to tiered storage while preserving query latency via metadata-driven planning and probabilistic indexing.”

Walk through:
- requirements (low-latency API queries + cheap retention),
- constraints (AWS stack, streaming ingestion, cost),
- hybrid architecture (hot buffer + cold objects),
- indexing strategy (metadata + bloom/CMS),
- operational plan (jobs, lag, correctness, tail latency).

### 10.2 Follow-up questions (with answers)

**Q1: Why keep the last 5 minutes in MySQL?**  
<details><summary>Answer</summary>📄 From the source: to avoid ordering issues from late Kafka deliveries. Keeping a small safety window prevents recently arriving older timestamps from being “mis-filed” into older S3 objects and complicating time-window queries.</details>

**Q2: Why is duplicating S3 files per filter field not a good long-term strategy?**  
<details><summary>Answer</summary>📄 From the source: it becomes cumbersome because you need files for each field and combinations of fields. 🧠 Engineering knowledge: combinations grow as \(2^n - 1\), causing write amplification and metadata explosion even if raw storage is cheap.</details>

**Q3: How do bloom filters improve read performance?**  
<details><summary>Answer</summary>📄 From the source: bloom filters let you skip files that definitely do not contain a requested value. That reduces the number of S3 Select scans. False positives still force scans, but you never incorrectly skip a file that truly contains the value.</details>

**Q4: What does Count-Min Sketch add beyond bloom filters?**  
<details><summary>Answer</summary>📄 From the source: it estimates how many matches are in a file, helping you decide how many files to scan to fill a page. Without it, you may have to scan many candidate files because each might contain only a few hits.</details>

**Q5: What are the biggest production risks in this architecture?**  
<details><summary>Answer</summary>Tail latency from S3 Select spikes, metadata correctness (missing or wrong object pointers), and probabilistic-index tuning (false positives increasing fanout). You mitigate these with observability, backpressure, caching, and careful schema/versioning.</details>

**Q6: How would you test correctness end-to-end?**  
<details><summary>Answer</summary>Replay a known Kafka log stream into the system, then run time-window queries and filtered queries and compare against a ground-truth store (e.g., a temporary full MySQL table) across edge cases: late arrivals, duplicates, empty pages from bloom false positives, and pagination continuity via ULID cursors.</details>

### 10.3 Common mistakes

- Ignoring late arrivals and assuming time windows are “clean.”
- Treating bloom/CMS as exact indexes and not planning for empty pages / false positives.
- Allowing unbounded S3 Select fanout per request (cost and latency blowups).
- Not versioning serialized bloom/CMS blobs.

## 11. Key insights & reusable patterns

- **Tiered storage**: keep a small, query-friendly hot layer and offload bulk data to cheap object storage.
- **Metadata-as-index**: store enough per-object metadata in a DB to make object storage queryable.
- **Probabilistic indexing**: bloom filters (skip non-matches) + CMS (estimate counts) is a powerful combo when exact indexes are too expensive.
- **Bounded work per request**: cursor pagination + `has_more` is a practical safety valve when reads are uncertain or expensive.

## 12. Common misconceptions

- “S3 Select makes S3 a database.”  
  It helps, but it still scans object content and has tail latency; you need planning and indexing to bound cost/time.

- “Bloom filters are inaccurate so they’re useless.”  
  Bloom filters are valuable precisely because “definitely not present” is exact (no false negatives); you tune size to control false positives.

- “If we estimate counts with CMS, we always return a full page.”  
  CMS can overestimate, and bloom can false-positive; you still need fallbacks and pagination behavior for empty pages.

## 13. Revision cheat sheet

- **Goal**: cut cost vs DynamoDB + GSIs while keeping API query latency reasonable.  
- **Write path**: Kafka → MySQL `buffer` → hourly batch to S3 (10k/logs object) → write `metadata` (+ bloom/CMS blobs).  
- **Retention**: keep ~4h hot in MySQL, delete older; keep cold in S3.  
- **Read path**: use `metadata` for time window → bloom to skip → CMS to prioritize → parallel S3 Select → MySQL fallback.  
- **Correctness contract**: cursor pagination with ULID cursor + `has_more` handles worst-case false positives / empty pages.  
- **Key numbers (source)**: 10k logs/object, upload hourly, keep last 5 min, delete >4h, typical S3 Select 200–500 ms, cost <20% of provisioned Dynamo, S3+Select <10% of that.  

## 14. Self-test questions

1) Why did adding new query fields increase DynamoDB cost?  
<details><summary>Answer</summary>📄 From the source: because each new query field required adding GSIs, which multiplied cost. GSIs add storage and write work.</details>

2) What does the `metadata` table enable that “raw S3 files” would not?  
<details><summary>Answer</summary>`metadata` acts like an index: you can map a query time window (and filters) to a small set of relevant S3 objects without listing/scanning everything.</details>

3) Why do they avoid uploading the newest 5 minutes to S3?  
<details><summary>Answer</summary>📄 From the source: to prevent ordering issues due to late Kafka deliveries. The “newest 5 minutes” stays in MySQL to absorb late arrivals.</details>

4) How does a bloom filter help, and what is its main downside?  
<details><summary>Answer</summary>It can conclusively say “definitely not present” (so you skip scanning files), but it can produce false positives that cause unnecessary scans.</details>

5) Why is Count-Min Sketch useful for pagination?  
<details><summary>Answer</summary>📄 From the source: it estimates how many matches are in each file, so you can scan fewer files to fill a page. Without it, you may scan many files “just in case” each has only a small number of hits.</details>

6) What does `has_more` protect you from in this design?  
<details><summary>Answer</summary>📄 From the source: worst-case false positives can lead to empty pages even when more data exists later. `has_more` tells the client to continue paging using a ULID-based cursor.</details>

7) What is the most important tuning knob mentioned in the post for S3 Select performance?  
<details><summary>Answer</summary>📄 From the source: the number of logs per S3 file (they used 10,000 and suggest tuning it).</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Moving from DynamoDB to tiered storage with MySQL+S3 | Title + throughout |
| Intro: original DynamoDB design | Persist event-stream into DynamoDB for customers to retrieve | 📰 intro paragraphs |
| Intro: DynamoDB cost | High cost; provisioned mode cut ~50% but unsustainable | 📰 intro + TL;DR + §2 |
| Intro: GSIs multiply costs | Each new query field via GSI increases cost | 📰 + Prereq §1.1 + §2 |
| Diagram: “Data flow with DynamoDB” | Old architecture exists (image) | Recreated in §3 as contrast in narrative (described via chosen design; old one summarized in 📰) |
| Alternatives: S3 | Cheap, limited queryability unless S3 Select; not easy time-windowed streaming | 📰 Alternatives list + §7 table |
| Alternatives: Hudi + S3 | Would delay data 24h; complex to manage/debug | 📰 Alternatives list + §7 table |
| Alternatives: Elasticsearch | Self-hosted ES on EC2; as expensive as DynamoDB | 📰 Alternatives list + §7 table |
| Alternatives: MySQL | Great queryability; billions rows need sharding | 📰 Alternatives list + §7 table |
| Approach: hybrid | Use MySQL to write logs from Kafka + upload to S3 periodically | 📰 Approach + §3 diagram + §4 |
| Advantages: cost | Cheaper than DynamoDB as data grows | TL;DR + §9 |
| Advantages: queryability | Easy in MySQL; S3 Select good too | TL;DR + §4 + §5.5 |
| Advantages: performance | Reasonably performant for API requests | TL;DR + §6 |
| Workflow step: Kafka JSON | Pick up logs from Kafka in JSON | 📰 workflow + §4.1 |
| Workflow step: write buffer | Written to buffer table in MySQL | 📰 + §5.1 |
| Workflow step: hourly upload job | Every hour job uses metadata checkpoint | 📰 + §5.2 |
| Workflow step: batch size | Reads 10,000 logs per batch per file | 📰 + §5.2 + §6 |
| Workflow step: metadata written | Write S3 path, log_count, last_log_id, end_time_ms | 📰 + §5.1 |
| Schema snippet: metadata | SQL schema shown | §5.1 |
| Workflow: stop at last 5 minutes | Don’t upload last 5 minutes to avoid ordering issues | 📰 + §4.1 + Prereq §1.3 |
| Workflow: hourly delete older than 4 hours | Delete data older than 4 hours | 📰 + §5.3 |
| Querying section: graph | Relative performance Aurora vs S3 Select (image) | Discussed qualitatively in 📰 + §6 (no plotted values available) |
| Query path: pick S3 files by time range | Find relevant S3 files via metadata | 📰 Querying + §4.2 |
| Query path: no-filter optimization | Use log_count to pick enough files | 📰 Querying + §5.4 |
| Query path: S3 Select query | Example SQL with timestamp range + LIMIT 100 | 📰 + §5.5 |
| Query path: parallel | S3 Select queries done in parallel | 📰 + §4.3 + §5.5 |
| Query path: MySQL fallback | If not enough from S3, read more from MySQL buffer | 📰 + §4.2 |
| Optimizing: non-timestamp filters hard | Filtering by user-id implies scanning all S3 files | 📰 Optimizing + §5.6 |
| Diagram: “Having to potentially search all S3 files” | Painful file scan (image) | Recreated ASCII sketch in §5.6 |
| First iteration: duplicate S3 data | Create normal file + per-field partitioned files + metadata records | 📰 + §5.7 |
| Combinations problem | Need per-field and per-combination files | 📰 + §5.7 table |
| Bloom filters introduction | “Definitely not in file” vs false positives | 📰 + Prereq §1.5 + §5.8 |
| Count-Min Sketch introduction | Estimated count instead of binary existence | 📰 + Prereq §1.6 + §5.9 |
| Workflow with bloom+CMS | Read metadata rows, load bloom/CMS by field | 📰 + §4.2 + §5.10 |
| Schema snippet: metadata_bloom_filters | SQL schema shown | 📰 + §5.10 |
| Multi-field filtering | One bloom/CMS per field; multi-field checks use corresponding blooms | 📰 + §5.11 |
| Worst-case false positives | Might return empty results | 📰 + §5.12 |
| Cursor-based pagination | Provide has_more; request next page based on last ULID | 📰 + Prereq §1.3/§1.6 context + §5.12 |
| Performance number | S3 Select mostly ~200–500 ms; spikes into seconds | 📰 + TL;DR + §6 |
| Tuning knob | Possibly adjust logs per S3 file | 📰 + §6 |
| Cost results | Costs <20% of provisioned Dynamo; S3+Select <10% of that; Aurora 90+% | 📰 + TL;DR + §9 + cheat sheet |
| Acknowledgements | Thanks collaborators/editors | Omitted as non-technical; primary technical content fully covered |

## References

- Zendesk Engineering — “Moving from DynamoDB to tiered storage with MySQL+S3” (Nov 9, 2023): `https://zendesk.engineering/moving-from-dynamodb-to-tiered-storage-with-mysql-s3-cb3dc9bf813a`
- Burton H. Bloom — “Space/Time Trade-offs in Hash Coding with Allowable Errors” (1970). (Bloom filters)
- Graham Cormode, S. Muthukrishnan — “An Improved Data Stream Summary: The Count-Min Sketch and its Applications” (2005). (Count-Min Sketch)
