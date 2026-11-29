# Opal: Building a mutable dataset in data lake — Explained

> **Concept:** 06-data-platforms-and-batch-compute
> **Source:** [Opal: Building a mutable dataset in data lake](https://www.linkedin.com/blog/engineering/data-management/opal-building-a-mutable-dataset-in-data-lake) · LinkedIn · March 16, 2022 (Authored by Bhupendra Jain; co-authors: Bhupendra Kumar Jain, Aditya Narain Gupta, Kuai Yu, Hung Tran)
> **Related sources used:** none
> **Access notes:** fetched directly; images not captured, diagrams recreated from text
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: LinkedIn moves a lot of “online” data (SQL + NoSQL databases and key-value stores) into a data lake so they can run offline analytics and batch processing.

📄 From the source: The hard part is that online tables are **mutable** (they get inserts, updates, deletes), while many data lakes are built on top of **immutable files**. If you just keep appending files, you end up with multiple versions of the same primary key and you need some mechanism to decide which version is “the latest row.”

📄 From the source: LinkedIn built **Opal**, a storage + metadata format that lets them ingest mutation streams into immutable files, but still present:

- A **current snapshot** view (the latest row per key)
- A **historical snapshot** view at any chosen time (“**time traversal**”)

📄 From the source: Before Opal, a typical way to build snapshots was to store data in an **LSM-tree-like layout** (base snapshot + deltas) and periodically merge. LinkedIn calls their legacy approach **Lumos**.

📄 From the source: Lumos worked like this:

- An ingestion job consumes a change stream from **Brooklin** and lands it “bucketed by time.”
- Another job reorganizes those landed files into a “delta format.”
- Periodically, a merge job rewrites the base snapshot by merging base + deltas.

📄 From the source: The pain points were:

- **Write amplification**: even small updates require rewriting larger files during merges.
- **Freshness latency**: merges add significant latency, so it’s hard to serve reliably fresh snapshots.

📄 From the source: Opal’s core move is to stop relying on sort/merge at write time. Instead it uses **read-time filtering** driven by **validity metadata**:

- Data files can be appended without being eagerly reorganized.
- A separate metadata structure tells the reader which rows are “visible” at a given time.
- Updating the validity metadata (which can be done in streaming) updates the snapshot view quickly, without rewriting large data files.

📄 From the source: Opal’s data format is built around **segments**. Each ingested row gets an **Opal row id**:

- `segmentIdPart`: identifies a logical segment “part” (often tied to a job run)
- `segmentIdSeq`: identifies a segment within the run (a sequence number)
- `segmentOffset`: the row’s logical offset within that segment

📄 From the source: The row id must be unique within the dataset. The ingestion engine chooses how to generate these ids (the blog gives an example: increment `segmentIdPart` per batch run, and increment `segmentIdSeq` per file within a run).

📄 From the source: Opal requires every dataset to have a “**delta column**” such as `mod_time` (a modification time or sequence number from the upstream source). Opal uses it as the “event time” for validity transitions.

📄 From the source: Opal’s validity metadata is a **bitmap per segment** (one bit per `segmentOffset`). If the bit is 1, that row is visible; if 0, it’s invalidated.

📄 From the source: The bitmap is produced from two metadata sources:

- A dataset-level **key store**: maps primary key → the last valid row id (plus delta column)
- Per-segment **segment logs**: an ordered stream of “turn on/off” events for row ids

📄 From the source: For every incoming mutation record, Opal:

- Looks up the previous state in the key store (if any)
- Emits segment-log events:
  - `SET_VALID_FROM` for the new row (turn bit on)
  - `SET_VALID_UNTIL` for the previous row (turn previous bit off)
- Updates the key store to point the key to the new row id

📄 From the source: Segment logs enable **time traversal**. To answer “what was the snapshot at time T?”, Opal can start from a base bitmap and apply log events up to time T, producing the point-in-time bitmap.

📄 From the source: To keep track of which data files relate to which segments and which logs, Opal uses two mappings (“two-staged mappings”):

1. Data file → segments (tracked in a state store called **data management metadata**)
2. Segment → segment logs and bitmaps (tracked in a state store called **log management metadata**)

📄 From the source: Ingestion at LinkedIn often uses **Gobblin**, so LinkedIn integrated Opal with Gobblin:

- Add the Opal row id tuple during ingestion
- Switch output format from **Apache Avro** to **ORC** (a columnar format) to maximize scan speed
- Update data management metadata with the files ingested

📄 From the source: Metadata generation can be done in two ways:

- **Batch metadata update**: a Spark job called **MetaGen** reads new data files, joins against key store, outputs segment logs + bitmaps, updates key store, and updates log management metadata.
- **Inline metadata update**: the ingestion job itself updates metadata using a **RocksDB-based** key store for point lookups, to reduce latency (data is not visible until metadata is updated).

📄 From the source: Opal’s reader works by reading data files and discarding invalidated rows using bitmaps:

1. Filter to only **active** files (some files become inactive due to compaction).
2. Create file splits for distributed engines (Hive, Spark, Trino).
3. For each row read, load the right bitmap (current or time-travel) and check whether the bit for its `segmentOffset` is 1.

📄 From the source: Opal uses background **compaction** to keep storage from growing without bound:

- **Minor compaction**: merges historical files to serve reads better without rewriting history (also compacts segment logs by grouping segment events to reduce random I/O).
- **Major compaction**: purges historical info beyond a configured **lookBack** time window; queries older than the window error out.

📄 From the source: Opal overlaps with **Apache Hudi**, **Delta Lake**, and **Apache Iceberg**. LinkedIn didn’t adopt Hudi because they wanted to avoid read-time merge and minimize reliance on compaction. Iceberg and Delta arrived while Opal was being productionized and, at the time, did not support row-level mutation as Opal needed (Iceberg V2 was in progress).

📄 From the source: Opal has supported “low-latency use cases” such as **DED at LinkedIn** and spans **petabytes of data since 2020**. LinkedIn plans to push latency further via streaming ingestion and also wants higher-level APIs so users can write mutation records directly in Opal format.

📄 From the source: The post closes with acknowledgements of many partner teams (Gobblin, Oracle DBA, Espresso, Venice, Waterloo, Dali, etc.) and individuals who contributed.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Opal | LinkedIn’s format/system for building a mutable, snapshot-queryable dataset on top of immutable data-lake files using validity metadata (bitmaps + logs) instead of eager merges. |
| Data lake | A large-scale storage layer (often object storage or HDFS) where data is stored as files for analytics, typically optimized for append/immutable writes. |
| Mutable dataset | A dataset where logical rows can be inserted, updated, and deleted over time, like a table keyed by primary key. |
| Immutable file system (in lakes) | The operational model where files are written once and not updated in place; updates are represented by new files/records. |
| Snapshot view | A “table at a time”: the latest visible value for each key at a chosen time point. |
| Time traversal (time travel) | Querying the dataset “as of” an earlier time by applying validity events up to that time. |
| Lumos | LinkedIn’s pre-Opal approach: an LSM-tree-like base+delta snapshot system that periodically rewrites/merges data files. |
| LSM-tree layout | A storage pattern with a base (compacted) level and newer deltas, with periodic compaction/merge; often trades write speed for compaction work. |
| Write amplification | Extra write work where small logical updates cause large physical rewrites (e.g., rewriting big files during merges). |
| Change stream | An ordered feed of mutations (insert/update/delete events) emitted from an online datastore. |
| Brooklin | LinkedIn-internal change-data-capture / data-movement system that produces mutation streams for ingestion. |
| Espresso | LinkedIn-internal online datastore (name only in blog); treated as an upstream mutable source of records. |
| Venice | LinkedIn-internal key-value store (name only in blog); treated as an upstream mutable source of records. |
| Oracle / MySQL | Upstream relational databases whose tables produce mutation records to ingest into the lake. |
| ORC (Apache ORC) | Columnar file format optimized for analytics scans; Opal uses it for faster full-table scans. |
| Avro (Apache Avro) | Row-oriented serialization format; some legacy ingestion pipelines wrote Avro before switching to ORC for Opal. |
| Segment | Opal’s logical grouping of rows; validity bitmaps and logs are organized by segment. |
| `segmentIdPart` | First component of a segment identifier; the blog suggests it can increment per job run. |
| `segmentIdSeq` | Second component of a segment identifier; can increment per file/segment within a run. |
| `segmentOffset` | Offset of a row inside a segment; used as the index into the segment bitmap. |
| Opal row id | The tuple (`segmentIdPart`, `segmentIdSeq`, `segmentOffset`) that uniquely identifies a row within the dataset. |
| Delta column (`mod_time`) | A required dataset column representing mutation event time (timestamp or sequence number), used to order validity transitions. |
| Validity metadata | Extra metadata that tells the reader which physical rows are visible at a given time. |
| Bitmap | A bitset indexed by `segmentOffset`; 1 means visible, 0 means invalidated. |
| Key store | Dataset-level key → last-valid-row-id mapping used to find the “before image” location to invalidate when applying an update/delete. |
| Before image | The previously valid row for a key, which must be invalidated when a new mutation arrives. |
| Segment log | Per-segment event stream of validity transitions (`SET_VALID_FROM`, `SET_VALID_UNTIL`) used to build bitmaps for current and historical reads. |
| `SET_VALID_FROM` | Log event meaning the row becomes visible starting at a given delta-column event time. |
| `SET_VALID_UNTIL` | Log event meaning the row stops being visible at a given delta-column event time. |
| Data management metadata | Opal state store mapping data files → the segments they contain (used to correlate readers/metadata to physical files). |
| Log management metadata | Opal state store mapping segments → the segment logs/bitmaps that apply (and tracking processed files). |
| Compaction | Background jobs that rewrite/reorganize files/metadata to control file counts, reduce read overhead, and enforce retention. |
| Minor compaction | Opal compaction that improves read shape (fewer/better-sized files) but does not purge history beyond retention rules. |
| Major compaction | Opal compaction that enforces a time-travel window by purging older history beyond `lookBack`. |
| `lookBack` | Administrator-set timestamp defining the earliest allowed time-travel point; earlier queries error. |
| Gobblin | LinkedIn’s ingestion framework used to land offline data; extended to write Opal row ids and ORC outputs. |
| MetaGen | LinkedIn’s Spark job that generates/updates Opal metadata (segment logs/bitmaps) in batch mode. |
| Spark | Distributed compute engine used for Opal’s batch metadata generation and other batch jobs. |
| RocksDB | Embedded key-value store used for low-latency point lookups/updates in inline metadata update mode. |
| Hive / Trino | Query engines that can read Opal datasets by scanning files and filtering rows via bitmaps. |
| DED | LinkedIn-internal low-latency use case name; acronym not expanded in the blog (💭 likely a derived dataset/view used by downstream consumers). |
| Hudi / Delta Lake / Iceberg | Open-source lake table formats with overlapping goals (mutations, snapshot semantics, time travel) but different tradeoffs and, at the time, different mutation support maturity. |

## TL;DR (5 bullets max)

- **Opal makes mutable tables work on immutable lake files** by using read-time filtering with validity metadata (bitmaps + logs), instead of rewriting files to maintain a sorted/merged snapshot.
- **Key store + segment logs** let Opal invalidate old rows and activate new rows per primary key, supporting both “latest snapshot” and **time traversal**.
- **Metadata can be generated in batch (Spark MetaGen) or inline (RocksDB)** depending on change rate vs dataset size and latency needs.
- **The reader discards invalidated rows** by checking a per-segment bitmap bit for each row’s `segmentOffset`, enabling parallel scans in engines like Spark/Hive/Trino.
- **Compaction controls file counts and history size** with minor compaction for read efficiency and major compaction for bounded time-travel windows.

## 1. Prerequisites — concepts you need first

### Columnar files (ORC) vs row formats (Avro)
**What it is:** Columnar files store values column-by-column, so scans can read only the needed columns. Row formats store whole rows together.
**Why it matters here:** Opal targets fast full-table scans, so it prefers ORC for data files.
**How it works (tiny example):** If a table has columns `(key, value, mod_time)` and you query only `key`, a columnar reader reads the `key` stripes/pages, not `value`. With rows, you still touch bytes for all fields, even if you discard them.

### “Append-only” storage and snapshot semantics
**What it is:** In append-only lakes, you don’t update files in place; you add new files/rows representing new states.
**Why it matters here:** Opal must provide “latest row per key” without rewriting old files.
**How it works (tiny example):** If key `A` changes from `x→y`, append a new row `(A,y)`; snapshot logic chooses `y` and marks `(A,x)` invalid.

### Write amplification in merge-based snapshotting
**What it is:** Merging deltas into a base snapshot rewrites lots of bytes that didn’t logically change.
**Why it matters here:** Lumos suffered from this and it capped freshness/scale.
**How it works (tiny example):** If a 1 TB base file gets 10 MB of updates, a naive merge rewrites ~1 TB to “apply” those updates, even though only 10 MB changed (💭 illustrative).

### Bitmaps as a fast filter structure
**What it is:** A bitmap is an array of bits used to represent membership/visibility cheaply.
**Why it matters here:** Opal’s reader needs a fast “is this row visible?” check per row while scanning.
**How it works (tiny example):** For offsets 0..7, bitmap `10110000` means offsets 0,2,3 are visible. Checking visibility is an \(O(1)\) bit test.

### Event time ordering and “delta columns”
**What it is:** A delta column is a monotonic-ish ordering key for mutations (timestamp or sequence number).
**Why it matters here:** Opal’s validity transitions must be replayable to reconstruct a point-in-time snapshot.
**How it works (tiny example):** If `A` changes at `mod_time=4000` and again at `5000`, time-travel “as of 4500” should see the `4000` version.

### CDC ingestion vs metadata materialization
**What it is:** CDC ingestion lands raw mutation records; metadata materialization builds indexes/structures (like bitmaps) to make reads cheap.
**Why it matters here:** Opal separates “land data quickly” from “compute validity metadata,” and can do the latter in batch or inline.
**How it works (tiny example):** Ingest job writes ORC files with row ids; later MetaGen reads those files and writes a bitmap file per segment.

## 2. The problem

📄 From the source: LinkedIn wants trusted offline analytics on top of data from many online systems (Oracle, MySQL, Espresso, Venice, etc.).

### Requirements (functional + non-functional)

- **Functional:** represent inserts/updates/deletes from online tables inside a lake dataset.
- **Functional:** provide a “latest snapshot” and allow snapshot reads at a historical time (time traversal).
- **Performance:** full-table scans must be fast (hence ORC).
- **Latency:** snapshot freshness must be much lower than merge-based systems.
- **Cost/scale:** avoid heavy rewrites that waste compute and increase operational cost.

### Previous architecture (Lumos) and why it broke

📄 From the source: Lumos maintained snapshot datasets in an LSM-tree-like base+delta layout and periodically merged base with deltas.

- The merge rewrote files, producing **write amplification**.
- The merge cadence introduced **latency**, making it hard to serve reliably fresh data.

### Why a new approach was necessary

📄 From the source: Opal decouples **data layout** from **snapshot correctness** by moving correctness into validity metadata updated at ingestion/metadata time, enabling:

- Faster snapshot updates (metadata updates instead of full rewrites)
- Reduced waste for small-change / large-base datasets

## 3. The solution at a glance

```mermaid
flowchart TD
  subgraph Online["Online mutable sources"]
    S1["Oracle / MySQL"]
    S2["Espresso (LinkedIn internal)"]
    S3["Venice (LinkedIn internal)"]
  end

  C["Brooklin change streams\n(LinkedIn internal CDC/data movement)"]
  I["Ingestion job (Gobblin)\n- adds Opal row id\n- writes ORC data files\n- updates data management metadata"]

  subgraph Lake["Data lake base directory"]
    D["Data files (ORC)\nsegments + Opal row id columns"]
    KS["Key store\nkey -> last valid Opal row id + delta column"]
    SL["Segment logs\nSET_VALID_FROM / SET_VALID_UNTIL events"]
    BM["Segment bitmaps\ncurrent + time-travel bases"]
    DMM["Data management metadata\n(data file -> segments)"]
    LMM["Log management metadata\n(segment -> logs/bitmaps)"]
  end

  MG["MetaGen (Spark)\n(batch metadata generation)\nOR inline metadata update (RocksDB)"]
  R["Opal reader\n(Hive/Spark/Trino)\nfilters rows using bitmaps"]

  S1 --> C
  S2 --> C
  S3 --> C
  C --> I --> D
  I --> DMM
  D --> MG
  MG --> KS
  MG --> SL
  MG --> BM
  MG --> LMM
  D --> R
  BM --> R
  LMM --> R
  DMM --> R
```

In one sentence: **Opal stores all mutations as append-only ORC rows, and separately maintains “visibility bitmaps” so readers can skip invalidated rows and reconstruct snapshots at any time without rewriting big data files on every update.**

## 4. How it works — step by step

We’ll trace one concrete example end-to-end.

### Running example: two ingestions, one update, one delete

💭 Assumption / hypothetical: We have a table keyed by `member_id`. Each record has `(member_id, title, mod_time)`. `mod_time` is the Opal delta column.

#### Ingestion run 1 (segmentIdPart=1)

The ingestion engine assigns:

- `segmentIdPart=1` for this run
- One file becomes `segmentIdSeq=101`
- Each row gets `segmentOffset` 0,1,2,...

Data file `f1.orc` contains (shown as logical rows):

| member_id | title | mod_time | segmentIdPart | segmentIdSeq | segmentOffset |
|---|---|---:|---:|---:|---:|
| 7 | "Engineer" | 1000 | 1 | 101 | 0 |
| 9 | "PM" | 1200 | 1 | 101 | 1 |

Key store after run 1:

| key (member_id) | last_row_id | last_mod_time |
|---|---|---:|
| 7 | (1,101,0) | 1000 |
| 9 | (1,101,1) | 1200 |

Segment log events (segment 1,101), produced as “valid from”:

- `(1,101,0) SET_VALID_FROM t=1000`
- `(1,101,1) SET_VALID_FROM t=1200`

#### Ingestion run 2 (segmentIdPart=2)

Now:

- Member 7 updates title at `mod_time=4000`
- Member 9 gets deleted at `mod_time=4500` (represented by a delete marker in the ingested row)

New data file `f2.orc` has:

| member_id | title | mod_time | delete_marker | segmentIdPart | segmentIdSeq | segmentOffset |
|---|---|---:|---|---:|---:|---:|
| 7 | "Senior Engineer" | 4000 | false | 2 | 201 | 0 |
| 9 | null | 4500 | true | 2 | 201 | 1 |

To process member 7’s update, Opal looks up key store for `7` and finds previous row id `(1,101,0)`. It emits:

- `(1,101,0) SET_VALID_UNTIL t=4000` (invalidate old row)
- `(2,201,0) SET_VALID_FROM t=4000` (activate new row)

To process member 9’s delete, it looks up previous `(1,101,1)` and emits:

- `(1,101,1) SET_VALID_UNTIL t=4500`

Key store now points to the latest row ids (note: delete rows may still be tracked so future updates can find the last state; exact policy isn’t specified in the blog):

| key | last_row_id | last_mod_time |
|---|---|---:|
| 7 | (2,201,0) | 4000 |
| 9 | (2,201,1) | 4500 |

### Building the “current” bitmap

For segment (1,101), offsets are:

- offset 0 (member 7 old row): valid from 1000 until 4000
- offset 1 (member 9 old row): valid from 1200 until 4500

Current-time bitmap at “now” (after these events) becomes `00` for segment (1,101) (both old rows invalid).

For segment (2,201):

- offset 0 is valid from 4000 (member 7 new row)
- offset 1 is a delete marker and is not visible as a row in the snapshot (but it drives invalidation semantics)

So current bitmap might be `10` for (2,201): only offset 0 visible.

💭 Assumption / hypothetical: Whether delete-marker rows are physically present and whether they are “visible” is implementation-dependent; Opal’s key point is it emits `SET_VALID_UNTIL` to make earlier rows not visible.

### Time traversal example (“as of t=4300”)

If you query as of `t=4300`:

- Member 7 should be “Senior Engineer” (update at 4000 applied)
- Member 9 should still be “PM” (delete at 4500 not applied yet)

Opal can reconstruct this by applying segment log events only up to 4300, producing a point-in-time bitmap.

### Reader flow (current vs time-travel)

```mermaid
sequenceDiagram
  participant Q as QueryEngine
  participant R as OpalReader
  participant D as DataFiles
  participant M as MetadataStores

  Q->>R: Scan dataset (optionally as-of time T)
  R->>M: Load active file list + DMM (file->segments)
  R->>D: Read ORC splits in parallel
  loop For each row
    R->>M: Load bitmap for (segmentIdPart,segmentIdSeq)\n(current or as-of T)
    R->>R: Check bit at segmentOffset
    alt bit is 1
      R->>Q: Emit row
    else bit is 0
      R->>R: Discard row
    end
  end
```

## 5. Deep dive — internals

### 5.1 Why Opal needs a unique row id

In simple terms: **Opal cannot invalidate “the old row” unless it can point to that old row precisely, even when data is spread across many immutable files.**

📄 From the source: Opal’s row id tuple (`segmentIdPart`, `segmentIdSeq`, `segmentOffset`) uniquely identifies rows in the dataset.

Worked example: If key `7` used to be at `(1,101,0)` and the new value is written at `(2,201,0)`, the segment log can record “invalidate `(1,101,0)` at time 4000,” and the reader can later check bitmap bit 0 in segment (1,101) while scanning old files.

### 5.2 The delta column and ordering rules

In simple terms: **Opal uses the delta column as the “event time” that decides when a row becomes visible or stops being visible.**

📄 From the source: The delta column comes from the upstream source and is typically a modification time or sequence number. Opal requires it for all datasets.

🧠 Engineering knowledge: For correctness, the delta column should provide a total order per primary key (or at least a deterministic tie-breaker). Otherwise, two updates with the same `mod_time` could lead to ambiguous “latest” selection.

💭 Assumption / hypothetical: A practical design is to use `(mod_time, source_txn_id)` or `(log_offset)` as the delta column to avoid ties.

Worked example (why tie-breakers matter):

| key | value | mod_time | log_offset | Which is later? |
|---|---|---:|---:|---|
| A | v1 | 5000 | 10 | earlier |
| A | v2 | 5000 | 11 | later |

If you used only `mod_time=5000`, both rows look equally “new.” If you use a composite delta column like `(mod_time, log_offset)`, “latest” becomes unambiguous: pick the maximum pair.

### 5.3 Key store: the “before-image index”

In simple terms: **The key store tells Opal where the current (or previous) row for a key lives, so updates can invalidate the right old row.**

📄 From the source: The key store value contains only Opal-related columns (row id + delta column), not the whole user payload.

```text
KeyStore[key] = {
  segmentIdPart,
  segmentIdSeq,
  segmentOffset,
  delta_value   // e.g., mod_time
}
```

📄 From the source: Batch jobs can checkpoint the key store to disk with versioning support.

Design intuition: this is essentially a compact “latest pointer” index, like the head pointer of a linked list of versions per key.

### 5.4 Segment logs: validity transitions

In simple terms: **Segment logs record exactly when each row id becomes valid and when it stops being valid, so bitmaps can be built for now or for any time.**

📄 From the source: Applying a mutation emits `SET_VALID_UNTIL` for the previous row id and `SET_VALID_FROM` for the new row id at the delta-column event time.

ASCII sketch (single key update):

```text
t=1000: (1,101,0) SET_VALID_FROM
t=4000: (1,101,0) SET_VALID_UNTIL
t=4000: (2,201,0) SET_VALID_FROM
```

🧠 Engineering knowledge: For time travel, you need segment logs to be replayable by time. That implies either logs are stored sorted by event time, or they can be read and filtered by time efficiently.

📄 From the source: Segment log events may be written to a distributed log, but in their actively used implementation they are written to files on a distributed file system (and a log file may include events for multiple segments).

### 5.5 From segment logs to bitmaps (current + point-in-time)

In simple terms: **A bitmap is produced by “replaying” log events: turn a bit on at `SET_VALID_FROM`, turn it off at `SET_VALID_UNTIL`.**

📄 From the source: Each segment starts with a bitmap with all bits cleared.

Worked mini-example: Suppose a segment has offsets 0..3 and these events:

```text
(offset 2) SET_VALID_FROM t=10
(offset 2) SET_VALID_UNTIL t=20
(offset 1) SET_VALID_FROM t=15
```

- As-of \(t=12\): bitmap is `0010`
- As-of \(t=18\): bitmap is `0110`
- Current after all events: bitmap is `0100`

📄 From the source: Opal assumes users want the latest view by default; if no time point is specified, it uses a pre-generated “current bitmap,” updated when new data becomes visible.

### 5.6 The two-stage mapping problem (data↔segments↔logs)

In simple terms: **Because compaction and file layout changes can break a simple 1:1 relationship between “data file” and “segment log,” Opal stores explicit mappings so readers know what metadata to apply.**

📄 From the source: Correlation is done via:

1. Data file → segments (stored in **data management metadata**)
2. Segment → segment logs + bitmaps (stored in **log management metadata**)

```mermaid
flowchart LR
  F["Data file f1.orc"] -->|"data->segment"| S["Segments: (1,101), (1,102)"]
  S -->|"segment->logs/bitmaps"| L["Segment logs + bitmaps\nfor (1,101), (1,102)"]
```

Why this exists: minor/major compaction can rewrite data files (changing which segments live in which file) and can also rewrite/merge segment logs, so the mapping must be tracked as mutable state.

### 5.7 Batch metadata generation (MetaGen on Spark)

In simple terms: **MetaGen is a batch job that reads newly landed Opal data files and produces the metadata (segment logs and updated bitmaps) needed to make those rows queryable.**

📄 From the source: MetaGen:

1. Finds new files by comparing data management state vs log management state.
2. Joins new data with key store to classify rows as update/insert/delete.
3. Outputs segment log entries (`SET_VALID_FROM`, `SET_VALID_UNTIL`) to segment log files.
4. Materializes a new latest bitmap by applying new log entries on top of the previous latest bitmap (optimization).
5. Updates key store.
6. Updates log management metadata to record processed files.

Table view of what each step produces:

| Step | Reads | Writes |
|---|---|---|
| 1 | data management metadata + log management metadata | list of “new files” |
| 2 | new data files + key store | join output (with before-image pointers) |
| 3 | join output | segment log file appends |
| 4 | old bitmap + new log entries | updated “current” bitmap |
| 5 | join output | updated key store |
| 6 | processed file list | updated log management metadata |

📄 From the source: Batch metadata updates are more efficient when the dataset has a high change rate relative to overall size.

### 5.8 Inline metadata update (RocksDB in the ingestion job)

In simple terms: **Inline mode moves the key-store lookups and validity event generation into the ingestion job so data becomes visible sooner (lower latency).**

📄 From the source: Inline mode logic:

- For each ingested record:
  - Load the RocksDB key-store partition if not loaded.
  - Look up the key.
  - Emit `SET_VALID_FROM` (insert/update), and `SET_VALID_UNTIL` (update/delete).
  - Update key store with the new row id for the key.
- Push updated RocksDB partitions back to distributed storage.
- Push segment log entries.
- Update the current bitmap.

```mermaid
flowchart TD
  R["Incoming record\n(key, payload, delta, delete?)"] --> L["Load RocksDB partition\nfor key (if needed)"]
  L --> G["Get previous state\nfrom key store"]
  G --> E["Emit log events\nSET_VALID_FROM (+)\nSET_VALID_UNTIL (-)"]
  E --> U["Update key store\nkey -> new Opal row id"]
  U --> P["Persist updates\npush RocksDB partitions + logs"]
  P --> B["Update current bitmap"]
```

Why it can be cheaper for “small changes, huge base” datasets:

📄 From the source: Many database datasets have low change rate but large size, so only a small portion of the key store changes each batch; point lookups can beat full scans/joins.

💭 Assumption / hypothetical: If only 0.1% of keys change per batch, inline mode touches only those partitions; MetaGen must still scan the batch’s new files and join, which can be heavier at large scale.

### 5.9 Reader internals: filtering rows cheaply

In simple terms: **Opal’s reader is a scan + filter: read ORC rows, then discard inactive ones by checking a bitmap bit.**

📄 From the source: Reader steps:

1. Filter to active files (compaction may make older files inactive).
2. Generate splits for parallelism.
3. For each row:
   - Load bitmap for the segment if required.
   - For point-in-time reads, load base bitmap before time T and apply segment logs to bring it up to time T.
   - Check visibility bit; if 0, discard.

💭 Assumption / hypothetical: Bitmap caching is critical; without caching, per-row bitmap loads would dominate. A practical implementation caches “hot” segment bitmaps per task/executor and refreshes on snapshot version changes.

### 5.10 Storage efficiency: why compaction still matters

In simple terms: **Even without eager merges, append-only mutation ingestion creates many files and lots of historical metadata, so Opal uses background compaction to keep costs bounded.**

📄 From the source: Two batch compaction types exist:

- Minor compaction:
  - Data compaction rewrites compacted data files as “HDFS block-size files” to reduce file count.
  - Segment-log compaction groups records for the same segment (because a segment’s events can span multiple log files), reducing random I/O.
- Major compaction:
  - Purges historical information beyond a configured `lookBack` time.
  - Only maintains records still visible within the time-travel window.
  - Removes unneeded log events beyond the window.

```mermaid
flowchart TD
  A["Incoming mutations\n(append-only files)"] --> B["Growing history\n(data + logs)"]
  B --> C["Minor compaction\nfewer/better-shaped files\nlog grouping"]
  B --> D["Major compaction\npurge beyond lookBack\nbounded time travel"]
```

## 6. Scaling & performance math

This section uses illustrative numbers (💭) to show why Opal’s design helps.

### 6.1 Why merge-based snapshotting gets expensive (Lumos)

💭 Assumption / hypothetical:

- Base snapshot size \(B = 500\ \text{TB}\)
- Daily changes \(D = 2\ \text{TB}\) (0.4% churn)
- Merge cadence: once per day

If Lumos rewrites the base snapshot each day, it writes roughly \(B + D \approx 502\ \text{TB/day}\).

If instead you only needed to “apply” deltas logically, you’d prefer work proportional to \(D\), not \(B\).

📄 From the source: This mismatch is the write amplification problem.

### 6.2 Opal shifts work to metadata updates

💭 Assumption / hypothetical: Suppose each changed key produces:

- One key-store update (small)
- One or two log events (small)
- Bitmap update proportional to number of affected offsets

Then the work is closer to \(O(\#\text{mutations})\) rather than \(O(B)\).

Real bottleneck (likely):

- **Metadata hot paths**: key-store lookups/updates, segment-log append throughput, bitmap materialization, and reader bitmap caching.

### 6.3 Read performance tradeoff: “scan more, filter fast”

Opal avoids rewrite-heavy merges, but the reader may scan:

- Old versions of rows (invalidated) that must be discarded

So the question becomes: can the reader discard cheaply enough?

💭 Assumption / hypothetical:

- ORC scan throughput per executor is 300 MB/s
- Bitmap check is nanoseconds-scale per row (in-memory)

If compaction keeps invalidated-row fraction modest, scan+filter can be cheaper than repeated rewrite merges.

### 6.4 What changes at 10x / 100x scale

- **10x data size:** merge-based designs tend to 10x rewrite cost; Opal mostly increases scan cost and metadata size, pushing you to stronger compaction + better bitmap caching.
- **100x concurrency:** reader-side bitmap caching and metadata store scalability become critical; otherwise metadata fetch latency dominates query latency.

## 7. Design decisions & alternatives

### 7.1 Why Opal chooses read-time filtering over eager merge

📄 From the source: Opal uses validity metadata to decide “latest row” at read time, decoupling layout from filtering conditions. This reduces snapshot update latency and avoids frequent file rewrites.

### 7.2 Comparison: Opal vs Hudi vs Delta vs Iceberg (as positioned in the blog)

📄 From the source: At the time Opal was conceptualized, only Hudi was available in open source; Iceberg/Delta emerged as Opal was productionized; row-level mutation support was not sufficient for Opal’s targeted workloads then (Iceberg V2 was in progress).

| System | Core technique (simplified) | Mutations + time travel | Where Opal differs (per blog) |
|---|---|---|---|
| Opal | Append-only data + validity bitmaps/logs | Yes (latest + point-in-time via log replay) | Avoids eager read-time merge and minimizes reliance on compaction for correctness. |
| Apache Hudi | Table format with mutation support, typically relying on merge/compaction strategies | Yes | Opal avoided an approach “based on Hudi” to avoid read-time merge and heavy compaction dependence. |
| Delta Lake | Transaction log + file-level actions (updates via rewrite files) | Yes | At the time, did not meet Opal’s row-level mutation needs for small-change/large-base datasets without high copy-on-write overhead. |
| Apache Iceberg | Manifest-based table metadata; V2 adds row-level deletes | Yes (with V2 features) | Iceberg/Delta arrived later; Iceberg V2 delete support was still in progress then. |

🧠 Engineering knowledge: These systems can converge conceptually—many lake table formats support time travel, deletes, and incremental scans—but operational tradeoffs differ (metadata cost, write patterns, compaction strategies, engine integration).

### 7.3 When to choose batch MetaGen vs inline RocksDB

📄 From the source:

- Batch MetaGen is efficient when change rate is high relative to data size.
- Inline mode can be more efficient for low-change-rate, large datasets and can reduce latency.

Rule of thumb (💭):

- **High churn:** batch job amortizes metadata computation and avoids per-record random key-store operations.
- **Low churn:** inline point lookups avoid scanning/joining large key stores and can make data visible faster.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Key store corruption or lost checkpoint | Key-store checksum/version mismatch; readers see inconsistent “latest” | Wrong snapshot (stale or incorrect rows) | Roll back to last good key-store version; replay segment logs if possible | Versioned checkpoints (📄 mentioned); integrity checks; backups |
| Segment log gaps (missing events) | Bitmap rebuild fails or produces invalid state | Time travel incorrect; current snapshot wrong | Re-run MetaGen for affected files; regenerate segment logs | Atomic writes; per-file processed markers in log management metadata |
| Bitmap out of sync with logs | Discrepancy in counts or validation scan | Reader may emit invalidated rows or drop valid rows | Recompute bitmap by replaying logs | Include bitmap versioning; rebuild tooling; invariants tests |
| Inline mode RocksDB partition not pushed back | Ingestion job errors; missing updated partitions | New data not visible or invalidations missing | Retry push; reprocess that ingestion batch | Exactly-once-ish ingestion semantics; idempotent updates by row id |
| Compaction marks wrong files inactive | Reader sees sudden data loss | Missing rows in snapshot | Roll back compaction; rebuild metadata mappings | Validate compaction output; maintain mapping correctness via data management metadata |
| Queries outside `lookBack` window | Query error on time traversal | User-visible errors for old snapshots | Adjust `lookBack` or run restores from colder storage | Communicate SLA; monitor lookBack violations |
| Metadata store overload (DMM/LMM/key store) | Elevated latency/timeouts | Slow reads; ingestion lag | Scale out metadata stores; cache bitmaps | Rate limiting; caching; partitioning of state |

## 9. Critical evaluation

### Strengths

- **Avoids rewrite-heavy merges** for snapshot freshness (📄 the motivation over Lumos).
- **Time traversal is a first-class primitive** via segment logs + bitmap replay (📄).
- **Reader is simple**: scan files and filter by bitmaps, integrating naturally with batch engines (📄 mentions Hive/Spark/Trino).

### Weaknesses / hidden costs

- **Metadata complexity:** multiple state stores and mappings must stay consistent.
- **Potential read amplification:** scans may read invalidated rows and discard them; compaction quality matters.
- **Ordering correctness depends on delta column semantics:** if upstream ordering is messy, tie-breaking rules matter (not detailed in the blog).

### Improvements to consider (🧠)

- Formalize delta-column ordering constraints and tie-breakers in schema contracts.
- Add end-to-end invariants (e.g., “exactly one visible row per key as-of time T”) with sampling validators.
- Consider multi-level caching for bitmaps (executor cache + distributed cache) to reduce metadata reads at scale.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as: “We need mutable-table semantics on immutable lake files, with low-latency snapshots and bounded cost.”

Then walk through:

- Why merge-based snapshots cause write amplification + latency (Lumos)
- The core idea: append-only data + read-time visibility via bitmaps
- How validity is computed: key store + segment logs
- How time travel works: replay logs up to time T
- Operational controls: compaction + lookBack window

### Follow-up questions (with model answers)

1) **How do you ensure ‘latest row’ correctness if events arrive out of order?**  
📄 From the source: Opal relies on the delta column for event time.  
🧠 Engineering knowledge: You need a per-key ordering rule and a deduplication/idempotency strategy (e.g., ignore older events, or keep multiple versions and choose max by `(delta, tie_breaker)`), plus a policy for late events.

2) **Why not just use Iceberg/Delta/Hudi?**  
📄 From the source: At the time, those didn’t meet their row-level mutation needs for small-change/large-base datasets without high overhead, and Opal wanted to avoid read-time merge and heavy compaction dependence.

3) **What’s the biggest bottleneck at scale?**  
🧠 Engineering knowledge: usually metadata: key-store throughput (writes/reads), bitmap generation cost, and bitmap distribution/caching for readers.

4) **How do you make ingestion and metadata updates idempotent?**  
🧠 Engineering knowledge: a natural idempotency key is the Opal row id (unique). Segment-log writes can be made idempotent by writing deterministic events per row id and using “processed file” markers (the blog describes tracking processed files in log management metadata).

5) **How does time travel interact with retention?**  
📄 From the source: major compaction purges history beyond `lookBack`; queries earlier than that should error.

6) **How do you validate that compaction didn’t change answers?**  
🧠 Engineering knowledge: run equivalence checks between pre- and post-compaction snapshots for sampled keys and for time points within the allowed window, plus metadata consistency checks (mappings + bitmap/log replay).

### Common mistakes

- Treating bitmaps as “just an index” without acknowledging the metadata consistency and rebuild story.
- Ignoring out-of-order or duplicate CDC events and assuming `mod_time` is perfect.
- Overlooking that “scan + filter” can become expensive if compaction/retention are poorly tuned.

## 11. Key insights & reusable patterns

- **Decouple layout from correctness:** keep data append-only, move correctness into metadata that’s cheap to update.
- **Use a compact “latest pointer” index:** key store is a classic “head pointer per key” pattern.
- **Represent validity as transitions:** logs of “on/off” events are replayable and support time travel naturally.
- **Bound history explicitly:** `lookBack` makes time travel a product contract, not an unbounded promise.

## 12. Common misconceptions

- “Opal eliminates compaction.”  
No: it reduces reliance on compaction for *correctness*, but still uses compaction for cost/read efficiency and history bounds (📄).

- “Time travel means storing full snapshots.”  
No: Opal stores mutation records plus validity logs/bitmaps; snapshots are reconstructed logically (📄).

- “Read-time filtering must be slow.”  
Not necessarily: if the bitmap check is cheap and caching is good, scan+filter can be very fast; the real risk is excessive invalidated-row scan and metadata fetch overhead (🧠).

## 13. Revision cheat sheet

- **Goal:** mutable table semantics + time travel on immutable lake files
- **Row identity:** `(segmentIdPart, segmentIdSeq, segmentOffset)` is the Opal row id
- **Ordering:** delta column (e.g., `mod_time`) drives validity event times
- **Metadata:**
  - Key store: key → last row id (+ delta)
  - Segment logs: `SET_VALID_FROM/UNTIL` events per row id
  - Bitmaps: per segment, indexed by offset, derived by replaying logs
  - Mappings: data file → segments (DMM), segments → logs/bitmaps (LMM)
- **Ingestion choices:** batch MetaGen (Spark) vs inline (RocksDB)
- **Reads:** scan ORC + bitmap check; time travel by replaying logs up to time T
- **Ops:** minor/major compaction; major compaction enforces `lookBack` window

## 14. Self-test questions

1) Why does a merge-based snapshot system cause write amplification?  
<details><summary>Answer</summary>Because applying small deltas often requires rewriting large base files to produce a new “materialized” snapshot, so physical writes are much larger than logical changes.</details>

2) What problem does the Opal row id solve?  
<details><summary>Answer</summary>It uniquely identifies the physical location of a row across immutable files so validity metadata can precisely invalidate/activate specific rows.</details>

3) Why is a delta column required?  
<details><summary>Answer</summary>It provides an event-time ordering for when rows become valid/invalid, enabling deterministic snapshot selection and time traversal by replaying events up to time T.</details>

4) What are the two components of Opal’s validity metadata, and what does each do?  
<details><summary>Answer</summary>The key store maps key → last valid row id (so updates can find and invalidate the previous row). Segment logs record validity transitions per row id, which are replayed into bitmaps for filtering and time travel.</details>

5) How does the reader decide whether to emit a scanned row?  
<details><summary>Answer</summary>It loads the bitmap for that row’s segment and checks the bit at `segmentOffset`. If 1, emit; if 0, discard.</details>

6) When would inline metadata update be preferable to batch MetaGen?  
<details><summary>Answer</summary>When change rate is low relative to dataset size and/or you need lower latency, so point lookups/updates (RocksDB) and immediate metadata updates are cheaper than a scan/join-heavy batch job.</details>

7) What does major compaction do, and what user-visible behavior does it enforce?  
<details><summary>Answer</summary>It purges historical data/logs beyond a configured `lookBack` time. Time-travel queries earlier than `lookBack` should fail with an error.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro motivation | Trusted data + quality pipelines depend on moving mutable online datasets into the lake | 📰 plain English; §2 |
| Problem statement | Hard to reflect inserts/updates/deletes in immutable lake systems | 📰 plain English; §2 |
| Opal definition | Builds mutable dataset on immutable files without eager reconcile; supports time traversal | 📰 plain English; TL;DR; §3–§5 |
| Before/after: Lumos | Legacy LSM-tree snapshot with base+delta merge | 📰 plain English; §2; §6.1 |
| Lumos ingestion | Consumes Brooklin change streams; lands bucketed-by-time; reorganizes to delta format | 📰 plain English; Keywords (Brooklin); §2 |
| Lumos issues | Write amplification + merge latency | 📰 plain English; §1 prerequisites; §6.1 |
| Opal core idea | Read-time filtering using validity metadata vs sort-merge | 📰 plain English; TL;DR; §3 |
| Opal format: segments | Data organized into logical segments with ids (part, seq) and offsets | 📰 plain English; Keywords; §5.1 |
| Opal row id | (`segmentIdPart`,`segmentIdSeq`,`segmentOffset`) unique per row; generated by ingestion engine | 📰 plain English; Keywords; §5.1 |
| Example mention (A/B updates across runs) | Illustrates multiple files and updates | §4 running example (constructed from text) |
| Delta column (`mod_time`) | Required, comes from upstream, used in validity computation | 📰 plain English; Keywords; §5.2 |
| Validity metadata components | Bitmap created from key store + segment logs | 📰 plain English; §5.3–§5.5 |
| Key store description | Key → Opal columns; before-image pointer; checkpoint/versioning | 📰 plain English; Keywords; §5.3 |
| Segment logs description | `SET_VALID_FROM/UNTIL` events; written to files in active impl | 📰 plain English; Keywords; §5.4 |
| Figure 5 concept | Segment log snippet and bitmap replay notion | §5.5 worked example |
| Two-stage mappings | Data→segment (DMM) and segment→logs (LMM) | 📰 plain English; Keywords; §5.6 |
| Ingestion section | Ingest adds row ids; key store and logs updated | 📰 plain English; §4; §5.7–§5.8 |
| Gobblin integration | Swap in Gobblin components; Avro→ORC migration; reuse ops expertise | 📰 plain English; Keywords; §3; §5.7–§5.8 |
| Data management metadata update | Ingestion updates DMM tracking files ingested | 📰 plain English; Keywords; §3 |
| MetaGen (batch) | Spark job generates logs/bitmaps; updates key store and LMM; efficient for high-change datasets | 📰 plain English; Keywords; §5.7 |
| MetaGen high-level logic (1–6) | Detailed steps listed | §5.7 (bullets + table) |
| Inline metadata update overview | Inline updates with RocksDB key store; lowers latency; efficient for low-change large datasets | 📰 plain English; Keywords; §5.8 |
| Inline logic steps | Load partition, lookup, emit events, update, push back, update bitmap | §5.8 |
| Reader section | Base dir with subdirs; filter active files; splits; load bitmap; discard inactive rows | 📰 plain English; §4 sequence; §5.9 |
| Current vs point-in-time reads | Current bitmap used by default; point-in-time uses base bitmap + log replay | 📰 plain English; §4; §5.5; §5.9 |
| Storage efficiency | Opal adds compaction jobs with retention | 📰 plain English; §5.10 |
| Minor compaction details | Data as HDFS block-size files; logs grouped by segment to reduce random I/O | 📰 plain English; §5.10 |
| Major compaction details | Purge beyond lookBack; enforce valid time traversal window; older queries error | 📰 plain English; Keywords; §5.10; §8; §14 Q7 |
| Related systems | Mentions overlap with Iceberg/Delta/Hudi; reasons for not adopting; Iceberg V2 in progress | 📰 plain English; §7.2 |
| Future plans | Streaming ingestion + inline update; no anticipated technical blocks | 📰 plain English; §7.3 (context); §9 |
| Future plans: direct writes | Want high-level APIs (SQL-like/DataFrame); possibly scan-based updates without key store | 📰 plain English; §9 (improvements context) |
| Production footprint | Supports low-latency use cases (DED); petabytes since 2020 | 📰 plain English; Keywords (DED); §6 (scale framing) |
| Acknowledgements | Credits partner teams and individuals | 📰 plain English (closing) |

## References

- LinkedIn Engineering Blog: “Opal: Building a mutable dataset in data lake” (Bhupendra Jain, March 16, 2022) — see Source link above
