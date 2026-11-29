# Modernizing Logging at Uber with CLP (Parts I–II) — Explained

> **Source:** [Reducing Logging Cost by Two Orders of Magnitude using CLP](https://www.uber.com/us/en/blog/reducing-logging-cost-by-two-orders-of-magnitude-using-clp/) · Uber · September 29, 2022 · [Modernizing Logging at Uber with CLP (Part II)](https://www.uber.com/en-IN/blog/modernizing-logging-with-clp-ii/) · Uber · June 27, 2024
> **Concept:** 07-observability-and-logging
> **Related sources used:** none
> **Access notes:** All parts fetched successfully.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

This note covers a 2-part story about how Uber modernized **unstructured log** retention, search, and *viewing* using **CLP (Compressed Log Processor)**.

### Part I (2022): “Reduce logging cost by ~\(10^2\)×” by compressing *as logs are written*

📄 From the source:
- **Scale + retention ask:** Spark runs **250,000+ jobs/day** and can generate **up to 200 TB/day** at INFO; users wanted **3 days → 1 month** retention, but raw HDFS retention would cost “millions/year.”
- **Operational trigger:** SSDs were burning out, attributed to **SSD write amplification** from prolonged small writes; a short-term mitigation was reducing verbosity **INFO → WARN**.
- **Approach:** compress inside **Log4j** using CLP’s log-aware structure (timestamp + log type + variables) instead of raw text compression.
- **Two-phase redesign:** CLP was batch-oriented, so Uber split it into **Phase 1** (streaming IR + zstd, low memory) and **Phase 2** (offline dictionaries + columnar CLP).
- **Write behavior:** buffer compressed output and write **4 MB** chunks (≈ **400+ MB** uncompressed at their ratio).
- **Float encoding:** custom 32-bit “printed-float” encoding to avoid IEEE-754’s slow and not text-lossless conversions; fallback to dictionary when not representable.
- **Reported results:** **169×** compression; costs (storage-only, per source) **$180k/year for 3 days**, **$1.8M/year for 1 month**, **$10k/year for 1 month** with Phase 1; restore **WARN → INFO**, retention **10×**; **5.38 PB → 31.4 TB** in 30 days; full CLP prototype **2.16×** zstd and **2.28×** gzip.

### Part II (2024): “End-to-end log management” = search + log viewing + analytics + scalable ingestion

📄 From the source:
- **Thesis:** search/aggregation isn’t enough—debugging needs **file-like viewing** around errors. Part II builds on the Phase 1/2 split and reiterates **169:1** and **10× retention**.
- **Viewer:** a serverless browser viewer over compressed logs (Monaco) with pagination, log-level filtering, substring/regex search, multi-line events, timestamp-synced side-by-side view, permanent links, and prettification/colorization.
- **Analytics:** C++ core + Python/Go/Java bindings expose structured fields (epoch timestamp, log type, variables, message) for RCA + ML workflows.
- **Storage move:** HDFS limits (file counts/NameNode pressure, access friction) drove a move to **object storage**.
- **Freshness policy:** rotate at **16 MB** compressed; upload with per-level **soft/hard deadlines** (example \(S=10\)s, \(H=300\)s) to bound staleness without per-event uploads.
- **Findability + adoption:** tagging via keys/metadata/DB; initial Java integration for Spark/Log4j, then broader rollout via **FFI** to the C++ core.
- **Impact + roadmap:** retention at **30 days**; Python analytics downloads **141,880**; Python logging plugin downloads **4,845** (last 6 months); next steps include collection outside containers (reduce OOM loss), migrating **cold logs**, and structured-log work for an **OSDI ’24** paper.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| CLP (Compressed Log Processor) | A log-specific compression + search approach that parses log text into structured components, deduplicates repeated strings with dictionaries, and compresses columns efficiently while enabling search without decompressing entire files. |
| Unstructured logs | Free-text log messages where most information lives in a single string with embedded variable values, useful for reconstructing execution flow during debugging. |
| Semi-structured logs | Logs that are still largely text, but may have partial structure (e.g., consistent prefixes or embedded JSON) and can benefit from parsing. |
| Structured logs | Logs that are already in a database-friendly schema (often JSON) and behave more like independent events/metrics than a narrative sequence. |
| Log type (template) | The static text portion of a log message after extracting variables, e.g., `"INFO Task <id> assigned to container <id>"`. |
| Variable values | The dynamic fields inside a log type (IDs, durations, counts) that change per message. |
| Dictionary variables | Repetitive string variables that CLP stores in a dictionary (deduplicated) and references by ID in the compressed table. |
| Non-dictionary variables | Values CLP encodes directly in compact binary (timestamps deltas, integers, floats), instead of storing in a dictionary. |
| Dictionary | A mapping from repeated strings (log types, common IDs) to compact integer IDs so the main data can store IDs instead of long strings. |
| Columnar compression | Compressing data column-by-column (all timestamps together, all log-type IDs together) so repetition is adjacent and general-purpose compressors work better. |
| Zstandard (zstd) | A general-purpose compression algorithm CLP uses as a building block, but CLP reshapes log data so zstd can find much more repetition. |
| Gzip | Another general-purpose compressor used as a baseline for comparison in the sources. |
| Sliding window (LZ-style) | A mechanism in many compressors where repetition is only detected within a recent byte window; logs interleave templates and variables, which breaks long repeated spans. |
| Search without full decompression | The ability to answer many queries by scanning dictionaries/metadata and only decompressing matching parts, rather than inflating entire files. |
| Log4j | The Java logging framework used by Spark at Uber; Uber integrated Phase 1 compression as a Log4j appender. |
| Log appender | A plugin point in logging frameworks that controls where/how log events are written (file, socket, custom compression stream). |
| Spark executor | A process that runs Spark tasks; many executors across a job generate large volumes of logs. |
| YARN | Resource manager Uber used for Spark containers; also provides log aggregation and uploads logs after job completion. |
| Log aggregation | Collecting per-container/per-host logs and storing them centrally (e.g., in HDFS or object storage). |
| HDFS | Hadoop Distributed File System; the original backend for aggregated logs, which struggled with huge counts of small files. |
| NameNode | HDFS metadata service that can become a bottleneck when tracking massive numbers of files (each file adds metadata state). |
| Object storage | Storage like S3/GCS, modeled as a flat key-value store of objects, scaling to billions of objects with lifecycle/ACL features. |
| Key (object name) | The object storage identifier; Uber uses stable filesystem-like paths as keys to preserve a familiar browsing experience. |
| SSD write amplification | When many small random writes cause the SSD to write much more internally than the user wrote, increasing wear and failures. |
| Streaming compression | Compressing as data arrives, with bounded memory, rather than buffering a whole file/batch before compressing. |
| Phase 1 (Uber CLP) | Uber’s streaming parse+encode+zstd stage producing compressed intermediate representation (IR) per JVM/host. |
| Intermediate representation (IR) | A binary encoding of a parsed log message (typed payloads) designed to be streamed through zstd without building dictionaries. |
| Phase 2 (Uber CLP) | Offline stage that aggregates multiple Phase-1 streams and completes dictionary + columnar CLP format for higher compression and faster search. |
| Monaco editor | The browser text editor behind VS Code; used to build a high-performance log viewer UI. |
| Serverless log viewer | A web viewer that reads compressed logs from storage and decompresses/render them on demand, without running a dedicated per-user server. |
| Smart pagination | Viewer technique to render only slices of huge logs to keep browser memory bounded while still enabling search/navigation. |
| Multi-line event | A log event like a stack trace that spans multiple lines but should be treated as a single logical event. |
| Permanent link | A stable URL/anchor that points to a specific log event inside a specific compressed log file for sharing/collaboration. |
| Regex search | Searching using regular expressions, useful for variable patterns; the viewer supports this across pages. |
| Soft deadline \(S\) | A configurable delay after which a rotated/compressed log chunk should be uploaded, but it can be postponed if new logs arrive. |
| Hard deadline \(H\) | A maximum delay guaranteeing the log chunk will be uploaded by \(T+H\) even if new logs keep arriving. |
| Rotation (16 MB) | Splitting large log streams into fixed-size compressed objects; Uber rotates at 16 MB compressed to fit object-store constraints. |
| Tagging | Attaching identifiers (service/job/user/time range) to log objects so UI/search can narrow to relevant files quickly. |
| FFI (Foreign Function Interface) | A way to call C++ from Java/Python/Go, used to reuse CLP’s core library across ecosystems. |
| ClickHouse | A columnar DB Uber uses for many structured logs, but the sources argue it’s not a good fit for cost-effective full retention of unstructured Spark logs. |
| Elasticsearch / Lucene | Indexing-based search systems; the sources cite cost/scale issues for unstructured logs at Uber scale. |
| “Cold logs” | Logs that do not need near-real-time indexed search; a good fit for CLP’s compressed storage + fast-enough search + viewing. |
| OOM (out-of-memory) | A container crash scenario that can lose app-emitted logs; Part II suggests collecting outside containers to reduce this loss. |

## TL;DR (5 bullets max)

- **Uber reduced Spark log storage costs by ~\(10^2\)×** by compressing logs *inside Log4j* with CLP-inspired parsing + encoding, achieving **169× compression** (Phase 1).
- **They split CLP into a streaming Phase 1 and offline Phase 2** to keep appender memory small and distribute CPU-heavy parsing across hosts.
- **They built an end-to-end experience**: object-store ingestion, tagging, a Monaco-based browser log viewer (pagination, multi-line events, permanent links), and analytics libraries (C++ core + language bindings).
- **They made uploads “near-real-time” on object storage** with rotation at **16 MB** and a per-level **soft/hard deadline** policy (example \(S=10\)s, \(H=300\)s).
- **CLP is positioned as complementary** to indexed observability stacks: migrate “cold” unstructured logs to CLP; keep hot/structured logs in indexing/DB systems.

## 1. Prerequisites — concepts you need first

### Unstructured vs structured logs
**What it is:** Unstructured logs are mostly free text, structured logs are records with fields (often JSON).  
**Why it matters here:** CLP’s big win comes from *discovering structure inside unstructured logs* (templates + variables) and compressing/searching it efficiently.  
**How it works (tiny example):**  
Given: `INFO Task 7 assigned to container c-19, took 0.335 seconds`  
Treat as: `log_type = "INFO Task <int> assigned to container <str>, took <float> seconds"` + variables `[7, "c-19", 0.335]`.

### Dictionary encoding (dedup) and why it helps search
**What it is:** Replace repeated strings with integer IDs stored in a dictionary.  
**Why it matters here:** CLP uses dictionaries for log types and repetitive variables; searching for a phrase can become “search dictionary IDs first.”  
**How it works (tiny example):**  
Dictionary: `{42: "permission denied"}`.  
Rows store `msg_type_id=42` instead of the whole string, and queries scan IDs.

### Columnar layout in plain English
**What it is:** Store “all timestamps together,” “all log-type IDs together,” etc.  
**Why it matters here:** CLP’s full format compresses columns much better and enables query patterns like “scan timestamps only.”  
**How it works (tiny example):**  
Instead of storing rows like:
`[(1700, A), (1701, A), (1710, B), (1711, A)]`  
store columns like:
- `timestamps = [1700, 1701, 1710, 1711]`
- `types = [A, A, B, A]`

Then compression and queries get easier:
- **Compression:** identical or similar values become adjacent. `A, A` compresses well; small timestamp deltas like `+1, +9, +1` compress well.
- **Filtering:** to answer “show events between 1700–1702,” you can scan only `timestamps` first, then fetch the corresponding rows’ type/variables.

💭 Assumption / hypothetical: If 90% of your queries start with a time window, scanning a single timestamp column is much cheaper than inflating full text for every line.

### SSD write amplification (why small writes kill drives)
**What it is:** Flash SSDs write in pages/blocks; many small writes can force extra internal copying/erasing.  
**Why it matters here:** Uber attributes SSD burnouts to small, prolonged log writes; compressing + buffering into larger aligned writes reduces amplification.  
**How it works (tiny example):**  
If the app writes 4 KB repeatedly, the SSD may rewrite much more than 4 KB internally; if the app writes 4 MB sequential chunks, internal rewriting is lower.

### Object storage vs HDFS for logs
**What it is:** HDFS is a hierarchical filesystem with metadata pressure per file; object stores are flat key-value stores designed for huge object counts and lifecycle policies.  
**Why it matters here:** Part II moves logs to object storage to scale file counts and simplify access/security/retention.  
**How it works (tiny example):**  
Use a stable path as a key: `logs/serviceA/job123/executor7/chunk00042.clp`, and list prefixes to “browse.”

### Rotation + freshness when you can’t append
**What it is:** If the backend can’t append, you create new objects periodically (rotation) and upload on a policy (freshness).  
**Why it matters here:** Long-running jobs (Flink/YARN services) need near-real-time visibility; Part II’s \(S/H\) policy makes uploads timely but not too expensive.  
**How it works (tiny example):**  
Rotate every 16 MB compressed, upload within 10 s if quiet, but always within 300 s even if busy.

## 2. The problem

- **Requirements (functional):**
  - Keep much longer retention (3 days → ~30 days) for Spark and other unstructured logs.
  - Preserve (and improve) the ability to **search**, **view full logs**, and do **programmatic analytics**.
  - Make logs accessible beyond the production “walled garden” (reduce friction like Kerberos-heavy access).
- **Requirements (non-functional):**
  - Reduce on-host writes enough to stop SSD burnouts.
  - Keep ingestion costs manageable at Uber scale (up to 200 TB/day just for Spark logs).
  - Keep appender memory small (hosts are under memory pressure).
  - Support long-running workloads (can’t wait for job end to upload).
- **Why previous approaches broke:**
  - Storing raw logs in HDFS for 30 days is too expensive (millions/year, per source) and stresses HDFS metadata with huge file counts.
  - Indexed/search platforms (e.g., Elasticsearch) are not cost-effective for retaining/searching *all* unstructured logs at this scale.
  - Existing log viewers (MapReduce Job History Server, node browsing) did not scale and were insecure/cumbersome.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Producers["Log producers (apps, Spark executors, services)"]
    A["Log event stream\n(unstructured text)"]
  end

  subgraph Host["On-host / in-container"]
    B["Logging framework\n(Log4j/Logback/etc.)"]
    C["CLP Phase 1\nparse + encode → IR\nstream through zstd"]
    D["Rotate chunk\n(4 MB buffer writes,\n16 MB objects in Part II)"]
  end

  subgraph Storage["Storage + metadata"]
    E["Object storage\n(keys = log paths)\n+ tags/metadata"]
    F["(Optional) external DB\nfor tags/index"]
  end

  subgraph Consumers["Log consumers"]
    G["Browser log viewer\n(Monaco)\nsmart pagination,\nregex search,\npermanent links"]
    H["Analytics library\n(C++ core + bindings)\nstructured access:\n(ts, type, vars)"]
  end

  A --> B --> C --> D --> E
  E <--> G
  E <--> H
  E --- F
  F --- G
```

One paragraph: Uber’s design is to **reshape unstructured logs into a parseable stream** as early as possible (inside the logging library), compress it efficiently, store it in scalable storage, and then provide two consumption paths: **interactive viewing** (fast, file-like, in the browser) and **programmable analytics** (language bindings that operate on parsed fields).

## 4. How it works — step by step

We’ll trace one running example end-to-end: a Spark executor writing a log line during a job.

### Running example log event

💭 Assumption / hypothetical: Example line (similar to Part I’s explanation):

`2026-11-29 10:15:03,120 INFO Task 7 assigned to container: [ContainerID:c-19], operation took 0.335 seconds`

### Numbered flow (producer → storage → viewer)

1. **App logs a line** through the logging framework (Log4j/Logback/etc.).  
2. **Phase 1 parser** deterministically splits the line into:
   - timestamp delta vs previous line (ms)
   - log type/template (static text)
   - variables (IDs, floats, ints)
3. **Phase 1 encoder**:
   - encodes timestamp delta with variable-length integers (small deltas take 1–2 bytes)
   - encodes non-dictionary variables (ints/floats) into compact binary (Part I’s custom float encoding is one example)
   - leaves strings as-is in the IR (no dictionaries yet)
4. **IR is streamed to zstd** immediately, minimizing memory; output is buffered (Part I: 4 MB) to write SSD in aligned chunks.
5. **Rotation + upload** (Part II): when a compressed chunk hits **16 MB**, the library starts a new object; uploads happen according to per-level soft/hard deadlines.
6. **Storage**: compressed objects are written to object storage under stable path-like keys; tags (service/job/user/time) are attached via key structure, object metadata, and/or an external index DB.
7. **Viewing**: a user selects a tagged log file and the browser viewer fetches compressed slices, decompresses on the fly, paginates, and treats multi-line stack traces as one event.
8. **Analytics**: a script uses the CLP analytics library bindings to iterate events as structured objects (timestamp, type, variables), run substring/regex queries, and jump to viewer via permanent links.

### Sequence diagram (view + jump from analytics)

```mermaid
sequenceDiagram
  participant U as User
  participant V as LogViewer (browser)
  participant O as ObjectStorage
  participant L as AnalyticsLib

  U->>V: Open logs for jobId=J123, level<=ERROR
  V->>O: List objects by prefix + tags
  O-->>V: Matching object keys
  V->>O: Fetch compressed ranges (paged)
  O-->>V: Compressed bytes
  V-->>U: Render events, paginate, filter

  U->>L: Run scripted query (regex + group by log type)
  L->>O: Scan compressed logs, return matching event IDs
  O-->>L: Matching event data
  L-->>U: Results + permanent links
  U->>V: Open permanent link to event
  V->>O: Fetch page containing event
  O-->>V: Data
  V-->>U: Highlight exact event
```

## 5. Deep dive — internals

### CLP’s core idea: parse → structure → compress

In simple terms: **logs compress well when you treat them like structured records**, not raw text blobs.

📄 From the source: CLP turns each log line into (timestamp, log type, variables). Repetitive strings go to dictionaries; columns are compressed with zstd.

Worked example (template extraction):

| Raw line | Parsed log type | Variables |
|---|---|---|
| `INFO Task 7 assigned to container c-19, took 0.335 seconds` | `INFO Task <int> assigned to container <str>, took <float> seconds` | `[7, "c-19", 0.335]` |

Why this helps compression: the template repeats (store once, reference by ID) and typed variables allow compact encodings (varints, deltas, custom floats).

### Why Uber split CLP into two phases

In simple terms: **full CLP needs large buffers and dictionaries**, so Uber built a lightweight streaming stage and deferred heavy work offline.

📄 From the source: Full CLP would require buffering many encoded messages so it can compress columns, plus dictionaries that can consume “hundreds of MB.” That is a poor fit for memory-constrained hosts running Spark.

Phase comparison table:

| Property | Phase 1 (streaming appender) | Phase 2 (offline) |
|---|---|---|
| Runs where | Inside each JVM / host | Dedicated batch job |
| Does | Parse + encode → IR + zstd stream | Dictionary + columnar CLP format |
| Memory | Bounded, small buffers | Larger buffers OK |
| Compression ratio | Already huge (169× at Uber) | Even better (reported as ~2× more savings vs Phase 1, goal) |
| CPU bottleneck | Parsing distributed across appenders | Avoids parsing again; focuses on aggregation/compression |

### Intermediate Representation (IR) for streaming

In simple terms: IR is a **binary “typed token stream”** that can be compressed incrementally and later re-processed.

📄 From the source: IR is a list of header/payload pairs per message. Log type and dictionary-variable payloads include a payload length; timestamp deltas and fixed-size values embed type/length in a byte.

ASCII sketch (conceptual, not the exact byte layout):

```
[MSG]
 [Type=LogType][Len=N][Bytes="INFO Task ... seconds"]
 [Type=VarStr][Len=M][Bytes="c-19"]
 [Type=VarInt][Len=1][0x07]
 [Type=VarFloat][Len=4][custom32(0.335)]
 [Type=TsDelta][Len=1][0xE3]
```

Why IR helps search even before dictionaries: it removes raw-text parsing from the read path and makes time filtering and multi-line event boundaries explicit.

### The 4 MB write buffer (Phase 1) and SSD wear

In simple terms: **compress a lot, then write in large aligned chunks**.

📄 From the source: Uber buffers *compressed* output and writes in **4 MB** chunks to reduce SSD write amplification; with their compression ratio, that represents **400+ MB uncompressed** on average.

Worked example (why fewer, larger writes help):

| Scenario | App produces | After ~100× compression | SSD write pattern |
|---|---:|---:|---|
| No in-library compression | 400 MB text | 400 MB | Many small appends over hours |
| Phase 1 + 4 MB compressed buffer | 400 MB text | ~4 MB | 1 large aligned write (or a few) |

💭 Assumption / hypothetical: Even if the exact amplification factor depends on SSD firmware and filesystem behavior, replacing “millions of tiny writes” with “a few MB-scale writes” is a common way to reduce wear.

ASCII sketch (write path change):

```
Before: log line → append to file (KB) → SSD (KB) → wear
After:  log line → parse/encode → zstd stream → buffer 4MB → SSD (4MB)
```

### Custom floating-point encoding (Part I)

In simple terms: Uber made float parsing/encoding faster and more text-lossless than IEEE-754.

📄 From the source: IEEE-754 string↔float conversions are slow and can lose exact printed forms (digits/zeros). Their custom encoding stores digits + decimal position + digit count, and falls back to dictionary storage when not representable.

Bit layout (from the source):

| Field | Bits | Meaning |
|---|---:|---|
| sign | 1 | negative? |
| digits-as-int | 25 | `"0.335"` → `335` |
| digits_count_minus_1 | 3 | total printed digits 1–8 |
| decimal_offset_from_right_minus_1 | 3 | where the decimal goes |

📄 From the source: On their extracted float tokens, this delivered **2–3× encoding speedup** and improved compression by **5.37%** on Spark logs.

### Searching compressed logs: why “avoid full decompression” matters

In simple terms: Most queries want a *small subset* of events; decompressing everything is wasted work.

📄 From the source: With CLP, queries can be directed to dictionaries and only matching messages are decompressed.

🧠 Engineering knowledge: In practice, compressed search works best when you can:
- narrow by metadata (time window, job/app IDs, service, host)
- narrow by dictionary matches (log types, common strings)
- then decompress only candidate blocks/events

Worked example (dictionary-first search):

💭 Assumption / hypothetical: Say a user searches for `"permission denied"` within job `J123` and a 10-minute window.
- Prefilter by tags/prefixes to a small candidate set of objects.
- Lookup dictionary IDs for the phrase and scan `log_type_id` (and/or variable dictionaries) for those IDs.
- Decompress only matching ranges to render exact events plus surrounding context.

### Log viewing as a first-class feature (Part II)

In simple terms: A good debugging experience needs **reading full logs** (like files) plus search.

📄 From the source: Uber built a serverless, browser-based viewer over compressed logs, based on Monaco, with pagination, regex search, log-level filters, multi-line events, synchronized viewing, permanent links, and prettification/colorization.

Table: “Why each feature exists” (representative)

| Feature | Problem it solves |
|---|---|
| Smart pagination | Huge log files would freeze the browser if fully loaded. |
| Multi-line event support | Stack traces are one logical event, not many lines. |
| Synchronized side-by-side view | Correlate components (e.g., driver vs executor) by time. |
| Permanent links | Collaboration without copy/paste or screenshots. |

📄 From the source: The viewer also supports log-level filtering, substring/regex search, and prettification/colorization.

### Analytics libraries (C++ core + bindings)

In simple terms: Expose a “structured event iterator” so users can write scripts on logs without re-parsing strings.

📄 From the source: Uber’s library gives direct access to epoch timestamp, log type, variables, and decompressed message, and ships bindings for Python/Go/Java.

Worked example (what scripts can do, illustrative):
- Group by `log_type` (template) instead of full message text.
- Emit permanent links for matching ERROR events to jump into the viewer.

The key shift is that log scripts become “iterate structured objects,” not “regex raw strings everywhere.”

### Ingestion at scale: HDFS pain → object storage (Part II)

In simple terms: HDFS struggles with **billions of small files**; object stores are built for that.

📄 From the source: HDFS couldn’t meet retention because the NameNode struggled to index huge numbers of log files, and access outside production was hard (Kerberos barriers). Object stores provide scale, encryption, ACLs, lifecycle retention, reliability, and elastic capacity.

Table (what changes when you move storage backends):

| Dimension | HDFS-style filesystem | Object storage |
|---|---|---|
| Namespace | Hierarchical directories | Flat key-value objects (prefix listing) |
| Metadata bottleneck | NameNode tracks files/blocks | Service designed for massive object counts |
| Append | Supported (file append semantics) | Usually not supported (write new object) |
| Typical pain at scale | Small-file + metadata overload | LIST/PUT cost, key design, IAM sprawl |
| Retention controls | Usually external cleanup jobs | Built-in lifecycle policies (per bucket/prefix) |

🧠 Engineering knowledge: Moving to object storage usually forces you to answer:
- How do you “browse” a flat namespace? (Answer: prefixes, path-like keys.)
- How do you keep freshness without append? (Answer: rotation + upload policy.)
- How do you find the right objects fast? (Answer: tagging + index.)

### Freshness policy: rotation + soft/hard deadlines (Part II)

In simple terms: Upload fast when it matters, but don’t do an API call per log line.

📄 From the source: Uber rotates at **16 MB compressed** and uses per-level soft/hard deadlines. Example: \(S=10\)s, \(H=300\)s.

Worked example timeline:

- \(T=0\): first ERROR log arrives → set upload attempt at \(T+S=10\)s, must upload by \(T+H=300\)s.
- If more logs keep arriving before 10s, keep pushing out the upload, but still upload by 300s.
- For INFO, use longer \(S/H\) to reduce API costs.

🧠 Engineering knowledge: This resembles “debounce with max wait,” a common pattern for batching events with bounded staleness.

### Tagging and narrowing the search space (Part II)

In simple terms: Good log search starts by finding the *right files*, not scanning everything.

📄 From the source: Tags like service/job/app/user/time range can be encoded into object keys, stored in an external DB, or set as object metadata; UI uses tags to narrow which compressed logs to search/view.

Example key layout (illustrative):

```
logs/service=pricing/job=J123/user=alice/day=2026-11-29/executor=7/chunk=0042.clp.zst
```

### Cross-platform integration: Java-only → C++ core via FFI (Part II)

In simple terms: To expand beyond Spark/Log4j, reuse a single high-performance implementation and expose it everywhere.

📄 From the source: Uber’s first integration reimplemented CLP in Java for quick Spark/Log4j adoption, but later used FFI bindings to call the C++ core from Java/Go/Python and plug into multiple logging frameworks without app code changes.

Mermaid sketch (one core, many front doors):

```mermaid
flowchart LR
  Cpp["CLP core (C++)\nparse, encode, decode,\nsearch primitives"]
  J["Java binding (JNI/FFI)"]
  P["Python binding"]
  G["Go binding"]
  Log4j["Log4j appender"]
  Logback["Logback appender"]
  PyLog["Python logging handler"]

  Log4j --> J --> Cpp
  Logback --> J --> Cpp
  PyLog --> P --> Cpp
  G --> Cpp
```

Table (adoption strategy):

| Ecosystem | Integration approach | Why it helps adoption |
|---|---|---|
| Spark on JVM | Log4j appender + Java/FFI | Fits existing config-driven logging |
| Other JVM apps | Logback/Log4j2 plugins + Java/FFI | No app code changes, only logging config |
| Python services | logging handler + Python binding | Lets services opt in without rewriting log calls |
| Go services | Go binding / wrapper | Keeps compression/search consistent across languages |

## 6. Scaling & performance math

### What the raw scale implies

📄 From the source: Spark logs can hit **200 TB/day**, so a month is roughly \(200 \times 30 \approx 6\) PB; they report a real 30-day window of **5.38 PB** uncompressed.

### Compression result sanity check

📄 From the source: Phase 1 produced **31.4 TB** from **5.38 PB**.
That ratio is \(5380/31.4 \approx 171\), consistent with the stated **169×** (rounding/units).

### Object count at 16 MB rotation (why tagging/index matters)

📄 From the source: Rotation target is **16 MB compressed** per object.  
💭 Assumption / hypothetical: \(31.4\) TB/month at 16 MB/object is \(\approx 2.1\) million objects/month—so you must rely on **tags/indexes** to avoid broad scans, and HDFS-style metadata can struggle.

### The real bottleneck (as implied by the sources)

📄 From the source: End-to-end CLP is bottlenecked by **parsing**, so Uber distributes parsing across appenders (Phase 1) and keeps Phase 2 from re-parsing.

🧠 Engineering knowledge: Typical constraints are CPU (parse/encode), memory (buffers/dictionaries), and object-store API costs (PUT/LIST/GET), so batching + good key/tag design matters.

### What changes at 10× and 100× scale

- **10× logs:** listing + metadata/indexing becomes the first pain point.  
- **100× logs:** you need tiering (hot indexed vs cold CLP) and more precomputation (summaries/top log types).

## 7. Design decisions & alternatives

### Why CLP-style parsing beats “just compress with zstd”

📄 From the source: Even Phase 1 IR beats raw zstd by **5–8%** because templates/variables become more separable and timestamps/floats become low-entropy encodings.

Comparison (as used in the sources + engineering tradeoffs):

| Approach | Pros | Cons | Choose when |
|---|---|---|---|
| Raw gzip/zstd on text | Simple, widely supported | Must decompress whole file to search, weaker compression on interleaved templates/vars | Small scale or “store-only” archives |
| Indexed system (Elasticsearch/Lucene-like) | Very fast search/aggregations | Index storage+RAM can explode for unstructured logs; ops-heavy at massive scale | “Hot logs” needing near-real-time search + dashboards |
| Columnar DB (ClickHouse/Pinot-like) | Great for structured logs/metrics | Unstructured logs require parsing + can bloat storage | Logs are already structured (JSON) |
| CLP-style (parse+dict+columnar) | Huge compression, search without full decompression, file-like viewing is possible | Requires robust parsing, schema/versioning for IR, more complex ingestion/viewing stack | Retain/search/view large volumes of unstructured “cold” logs |

### Why object storage over HDFS (Part II)

📄 From the source: NameNode metadata and access friction made HDFS a poor fit; object storage scales, simplifies retention policies, and improves security and accessibility.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| App/container OOM before flush/upload | Missing newest timestamps; upload lag metrics | Recent logs lost, especially for in-container collection | Collect outside containers (Part II next step), retry upload on restart | Sidecar/host agent collection; shorter deadlines for ERROR |
| Object storage throttling / API errors | Elevated PUT/GET error rate; increased upload lag | Viewer/analytics slow or stale | Backoff + retry; temporarily increase \(H\) | Batch more (tune rotation), request rate limits, multi-region endpoints |
| External tag/index DB down | UI can’t filter by tags; broad scans too slow | Hard to find logs, high latency | Degrade to prefix-only browsing | Make tags redundant (keys + metadata), cache popular tag lookups |
| Corrupted compressed chunk | Decompression errors | Viewer/analytics fail for that segment | Skip chunk, surface gaps; re-upload if possible | Checksums per chunk; versioned codecs |
| IR/version mismatch between producer and viewer | Parse/decode failures | Incomplete rendering or incorrect event boundaries | Use version headers; keep backward-compatible decoders | Strict schema/versioning; canary rollouts |
| Multi-line boundary bugs | Stack traces split incorrectly | Misleading viewer navigation/search results | Patch parser and reindex event boundaries | Strong test suites with real log samples |
| Excessive object counts per prefix | Slow LIST operations | UX slowdown | Partition keys more (time bucketing, hash prefixes) | Design key scheme upfront; enforce rotation sizes |
| Privacy / secrets in logs | DLP alerts; access audits | Data exposure risk | Redaction pipelines; access revocation | Tagging + ACLs; redaction at source; “least privilege” viewer access |

## 9. Critical evaluation

- **Strengths:**
  - 📄 From the source: Proven massive compression (169×) on real Spark logs plus better search/viewing experience.
  - Architectural fit: distribute parsing cost, reduce SSD wear, retain logs longer without exploding budget.
  - Product thinking: viewer features (pagination, permanent links) target real debugging workflows.
- **Weaknesses / hidden assumptions:**
  - Parsing must be robust across many log formats; “deterministic parsing” is hard in the wild.
  - A two-phase pipeline introduces format/version coordination between Phase 1 writers and Phase 2/viewer readers.
  - Object-store “millions of objects/month” operational issues (listing, lifecycle policies, IAM sprawl) can become significant if key/tag design is weak.
- **Potential improvements (consistent with Part II next steps):**
  - Collect logs outside containers to reduce OOM loss and capture host-level logs.
  - Stronger indexing for tags (cost-aware) and precomputed summaries (top log types, error bursts).
  - Tiered storage and query routing: CLP for cold, indexing for hot.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as: “We needed cheap, long retention of unstructured logs *and* a good debugging UX. We restructured logs at write-time into a stream-friendly intermediate format, stored it in scalable storage, then layered viewer + analytics on top. The key innovations were: two-phase compression to meet memory constraints, and an upload policy that bounds staleness without per-event uploads.”

### Follow-up questions (with model answers)

1) **Why not just send logs to Elasticsearch?**  
📄 From the source: Uber found Elasticsearch too costly and hard to scale for their workload.  
🧠 Engineering knowledge: indexing unstructured logs creates large indices; at massive scale, index RAM + disk dominates costs.

2) **Why is parsing the bottleneck, and how do you scale it?**  
📄 From the source: CLP parsing dominates; Uber distributed parsing to appenders where CPUs were underutilized.  
🧠 Engineering knowledge: push CPU work to the edge (many producers) to reduce centralized bottlenecks.

3) **How do you support near-real-time viewing if storage can’t append?**  
📄 From the source: rotate at 16 MB and upload using soft/hard deadlines (\(S/H\)).  
🧠 Engineering knowledge: this is a bounded-staleness batching policy (debounce + max wait).

4) **What’s the tradeoff in choosing 16 MB chunks?**  
📄 From the source: compromise between compression ratio, overhead, and API cost.  
🧠 Engineering knowledge: bigger chunks reduce object count and API overhead but increase “time to visibility” and worst-case re-fetch sizes.

### Common mistakes

- Treating “log search” as the only problem and ignoring **viewing** (Part II’s core critique).
- Picking a storage backend before understanding file counts, object counts, and metadata constraints.
- Forgetting freshness/append constraints when moving from filesystems to object stores.

## 11. Key insights & reusable patterns

- **Reshape data early**: parsing at the producer can make downstream storage/search vastly cheaper.
- **Two-phase pipelines**: do the minimal per-event work online, defer heavy aggregation offline.
- **Bounded-staleness batching**: soft/hard deadlines are a general pattern for timely yet cheap uploads.
- **Developer UX is part of system design**: permanent links, pagination, and multi-line semantics directly reduce MTTR.

## 12. Common misconceptions

- “Compression is just gzip.”  
  CLP’s win is largely from **structuring** logs so general compressors see repetition.
- “If you have search, you don’t need viewing.”  
  Part II argues debugging needs the surrounding sequence and context.
- “Object storage is always simpler than HDFS.”  
  Object storage changes the game: key design, tagging/indexing, and API cost become first-class concerns.

## 13. Revision cheat sheet

- **Phase 1:** parse + encode → IR → zstd stream, small memory, reduce SSD writes (4 MB buffer).
- **Phase 2:** aggregate multiple IR streams → dictionaries + columnar CLP format for even better compression/search.
- **Viewer:** Monaco-based, paginated, multi-line events, regex search, log-level filtering, synchronized view, permanent links.
- **Ingestion:** object storage + rotation (16 MB) + soft/hard deadline uploads + tagging.

## 14. Self-test questions

1) Why do unstructured logs compress poorly with plain zstd/gzip compared to CLP?  
<details><summary>Answer</summary>Because templates and variables are interleaved. CLP parses logs into columns (timestamp, template, variables), deduplicates repeated strings via dictionaries, then compresses columns so repetition is adjacent and searchable.</details>

2) What problem does the two-phase split solve?  
<details><summary>Answer</summary>It keeps the in-appender compressor streaming and low-memory (no large buffers/dictionaries), while still allowing the full CLP dictionary+columnar format to be built offline for higher compression and better search.</details>

3) Why did Uber care about SSD write amplification?  
<details><summary>Answer</summary>The sources report SSDs burned out due to many small log writes over long jobs. Compressing earlier reduces bytes written, and buffering into aligned chunks reduces internal SSD rewrite overhead.</details>

4) How do soft/hard deadlines help freshness on object storage?  
<details><summary>Answer</summary>Soft deadline uploads quickly if logs are quiet; hard deadline guarantees an upper bound on staleness even if logs keep arriving, avoiding “upload per event” costs.</details>

5) Why is tagging important in this architecture?  
<details><summary>Answer</summary>At millions of objects/month, you must narrow the candidate set before searching. Tags let users jump directly to relevant files by job/service/user/time, improving latency and reducing scan costs.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| **Part I:** Intro scale | 250k Spark jobs/day, up to 200TB logs/day | 📰 Part I; §2; §6 |
| **Part I:** Retention ask | Users want 3 days → 1 month | 📰 Part I; §2 |
| **Part I:** Tool fit | Elasticsearch costly; ClickHouse better for structured JSON | 📰 Part I; Keywords; §7 |
| **Part I:** SSD burnouts | Small writes → write amplification → SSD wear | 📰 Part I; §1 (SSD); §5; §8 |
| **Part I:** Why CLP vs gzip/zstd | Logs repetitive but interleaved; search requires full decompression otherwise | 📰 Part I; §1; §5; §7 |
| **Part I:** CLP model | Parse into timestamp/log type/variables; dictionaries; columnar zstd | 📰 Part I; §5 (core idea) |
| **Part I:** Logging architecture (Fig 1) | Spark/YARN write to SSD then upload to HDFS at job end | 📰 Part I; Keywords; §2; §3 diagram narrative |
| **Part I:** CLP compression steps (Fig 2) | Parse, encode timestamps/non-dict vars, dictionary vars, columnar zstd | 📰 Part I; §5 core idea; §5 IR/Phase 2 |
| **Part I:** Two-phase split (Fig 3) | Phase 1 in appender; Phase 2 offline aggregation | 📰 Part I; §5 two-phase |
| **Part I:** IR format (Fig 4) | Header/payload pairs; type+len scheme | 📰 Part I; §5 IR |
| **Part I:** 4MB buffer | Write compressed output in 4MB chunks; 4MB chosen for SSD blocks | 📰 Part I; §5 (4MB); §1 (SSD) |
| **Part I:** Extend viewers | Add if-branch to tools to read CLP files transparently | 📰 Part I; §5 IR/search; §2 |
| **Part I:** Socket appender discussion | Central ingestion is costly; filesystem tools expect disk/HDFS | 📰 Part I; §5; §7 |
| **Part I:** IR search benefits | Time filtering, skip components, multi-line events vs grep | 📰 Part I; §5 IR |
| **Part I:** Phase 1 vs raw zstd | Phase 1 IR is 5–8% better than raw zstd | §7 comparison; §5 IR rationale |
| **Part I:** Float encoding motivation | IEEE-754 slow and not text-lossless (digits/zeros) | 📰 Part I; §5 float encoding |
| **Part I:** Float encoding layout (Fig 5/6) | 1/25/3/3 bit layout; represent 1–8 digits; fallback to dictionary | §5 float encoding |
| **Part I:** Float encoding results | 2–3× speedup; 5.37% compression improvement | 📰 Part I; §5 float encoding |
| **Part I:** Phase 1 results | 169× ratio; restore INFO; retention 1 month; costs $180k→$1.8M vs $10k | 📰 Part I; §6 math |
| **Part I:** 30-day window numbers | 5.38PB → 31.4TB | 📰 Part I; §6 |
| **Part I:** Phase 2 prototype comparison | CLP ratio 2.16× zstd and 2.28× gzip | 📰 Part I; §7 |
| **Part I:** 2022 roadmap | Deploy Phase 2; Parquet/Presto; observability integration | 📰 Part I; §9 improvements |
| **Part II:** Series context | Part II builds on two-phase split + 169:1 compression outcome | 📰 Part II; §5 two-phase |
| **Part II:** Unstructured vs structured argument | Unstructured is for debugging narratives; structured for monitoring | 📰 Part II; §1; §2 |
| **Part II:** Legacy viewers limitations | Job History Server sluggish + HDFS file limits; node browsing insecure | 📰 Part II; §2 |
| **Part II:** Viewer built on Monaco | Browser viewer decompresses compressed logs on the fly | 📰 Part II; Keywords; §5 viewer |
| **Part II:** Viewer features list | Pagination, filters, regex search, multi-line, sync view, permalinks, prettify, color | 📰 Part II; §5 viewer table |
| **Part II:** Analytics libraries | C++ core + bindings; expose timestamp/type/vars/message | 📰 Part II; §5 analytics |
| **Part II:** Analytics use-cases | Maintainers, on-call/RCA, ML extraction + permalinks | 📰 Part II; §5 analytics |
| **Part II:** HDFS limitations | NameNode + small files; Kerberos barriers | 📰 Part II; §5 ingestion |
| **Part II:** Object store benefits | Scale, security, lifecycle, pay-as-you-go | 📰 Part II; §5 ingestion |
| **Part II:** No append + long-running jobs | Can’t upload only at job end; object stores lack append | 📰 Part II; §5 freshness |
| **Part II:** Rotate at 16MB | 16MB compressed chunk compromise | 📰 Part II; §5 freshness; §6 object math |
| **Part II:** Soft/hard deadlines | Policy + example S=10s H=300s; per level | 📰 Part II; §5 freshness; §4 flow |
| **Part II:** Tagging | service/job/app/user/time tags; stored in paths/DB/metadata | 📰 Part II; §5 tagging |
| **Part II:** Cross-platform via FFI | Use C++ bindings for Java/Go/Python; avoid app changes | 📰 Part II; §5 FFI |
| **Part II:** Impact numbers | 30-day retention; 141,880 analytics downloads; 4,845 plugin in 6 months | 📰 Part II; §6; TL;DR |
| **Part II:** Next steps | observability integration outside containers; migrate cold logs; structured logs + OSDI’24 | 📰 Part II; §9; TL;DR |

## References

- Uber Engineering Blog — “Reducing Logging Cost by Two Orders of Magnitude using CLP” (Sep 29, 2022): `https://www.uber.com/us/en/blog/reducing-logging-cost-by-two-orders-of-magnitude-using-clp/`
- Uber Engineering Blog — “Modernizing Logging at Uber with CLP (Part II)” (Jun 27, 2024): `https://www.uber.com/en-IN/blog/modernizing-logging-with-clp-ii/`
