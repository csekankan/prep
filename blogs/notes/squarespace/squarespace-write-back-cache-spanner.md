# Why We Built a Write Back Cache for Our Asset Library with Google Cloud Spanner — Explained

> **Source:** [Why We Built a Write Back Cache for Our Asset Library with Google Cloud Spanner](https://engineering.squarespace.com/blog/2024/why-we-built-a-write-back-cache-for-our-asset-library-with-google-cloud-spanner) · Squarespace · 2024-03-21
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** 📄 Blog text was read from the local cached source file `sources/cache/squarespace-write-back-cache-spanner.md` (images not captured), so figures are recreated from the text. “Related posts” teasers at the end were ignored.
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Squarespace has an **Asset Library** that helps customers manage media assets (images/videos) so they can reuse assets without uploading again. Users can search and sort assets, organize into folders, delete them, and restore from trash.

📄 From the source: The Asset Library UI is backed by a service named **Alexandria** (named after the ancient Library of Alexandria). During upload, Alexandria creates **asset records** and organizes assets into **libraries**.

📄 From the source: Each asset library’s durable storage lives in **Google Cloud Storage (GCS)** as three types of objects:
- **Segment file(s)**: hold all asset records, including metadata like “color info” for images or “format” for videos.
- **Header file**: a manifest of segments plus library-level info like folder structure.
- **Trash can**: deleted assets/folders that can still be restored.

📄 From the source: Alexandria was designed with a pragmatic approach: ship an MVP quickly, then improve when real problems show up.

📄 From the source: Early on, Alexandria’s **read performance** was good. The design used:
- **GCS** as reliable, cheap long-term storage.
- An **in-memory cache** (fast but expensive) that loads only libraries that are currently in use, because most libraries are idle most of the time.

📄 From the source: **Write performance** was the problem. GCS is object storage, not optimized for low-latency updates. In the original system, every write (upload/update/delete/etc.) synchronously updated one or more GCS objects (header/segments/trash) before Alexandria could return success to the user. That meant user-visible latency included GCS write latency.

📄 From the source: Two specific issues appeared:

1) **Per-object write rate limiting**
- 📄 From the source: GCS has a “**one write per second rate limit for a given object**”.
- 📄 From the source: This is painful when rapidly updating a single library, e.g. bulk uploads or large migrations.
- 📄 From the source: Alexandria added **coalescing** logic (combining multiple changes into one GCS write) to work around the limit.
- 📄 From the source: Coalescing solved rate limiting, but the code was hard to read/test; bugs were subtle and tended to show only under high volume load tests, making changes risky and slow.

2) **Long-tail write latency**
- 📄 From the source: Most GCS writes are “fast enough”, but a small percentage are slow.
- 📄 From the source: That small percentage produced a bad user experience: occasionally users waited a long time after clicking upload, and some uploads timed out.

📄 From the source: Squarespace wanted to improve both **user experience** (remove long tail) and **developer experience** (remove fragile coalescing logic).

📄 From the source: Their solution was a **write-back cache**: a fast cache layer for writes, sitting in front of cheap, durable storage. The key property is that updates are written to the cache immediately and **flushed** to long-term storage later.

📄 From the source: They chose **Google Cloud Spanner** as the write-back cache because:
- It’s fast and has no write rate limit like GCS per-object limits.
- It’s highly available (the blog states **up to 99.999% availability**).
- It provides **external consistency**, so once an operation succeeds, users and clients will see it reflected in their asset library.

📄 From the source: The blog contrasts the “original request lifecycle” (Figure 1) with an updated lifecycle (Figure 2). The updated design introduces four changes:
- When loading a library from GCS into the in-memory cache, apply any pending changes from the write-back cache so the cached library is up to date.
- If the library is already in the cache, ensure it’s up to date.
- Write updates to the write-back cache and respond immediately, instead of batching updates to GCS.
- Flush cached changes to GCS asynchronously and then clean them up from the write-back cache.

📄 From the source: This removes GCS writes from the **critical path** of user requests, eliminating the long tail and removing the need for write coalescing.

📄 From the source: The blog also explains why they did **not** use a write-ahead log (WAL) or a queue:
- **Why not WAL?** A WAL is append-only history; a write-back cache stores only latest state. They only needed end state for loading and flushing, so write-back cache is enough.
- **Why not a queue?** Each library is “logically its own database” and transactions are scoped per library. When loading a library, Alexandria wants to apply unflushed updates for that library; scanning a global queue would include unrelated updates for other libraries. Having millions of queues (one per library) seemed impractical; and queues would effectively become a WAL, which they didn’t want.

📄 From the source: **Results**: they rolled out safely with a **canary fleet** of Alexandria running the new branch, load tested, and gradually ramped traffic to 100%. In their observed write endpoint latency during ramp:
- Average latency was about **30% of what it used to be**.
- p99 latency was about **10% of what it used to be**, and “much more stable”.

📄 From the source: Looking ahead, they expect media assets to become even more important (e.g., “AI generated images and videos”), and they plan to keep improving.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Asset Library | Squarespace’s customer-facing UI for managing media assets (search/sort/folders/trash/restore). |
| Alexandria | Backend service that manages asset libraries, creates asset records during upload, and serves the UI. |
| Asset record | A structured record representing a media asset plus metadata (e.g., image colors, video format). |
| Asset library | A logical collection of assets for one customer/site/workspace, stored as objects in GCS. |
| Google Cloud Storage (GCS) | Google’s object storage used as Alexandria’s long-term durable store. |
| Object storage | Storage model where you read/write whole “objects” (blobs) rather than rows/records; updates often require rewriting objects. |
| Segment file | One or more GCS objects containing the asset records for a library. |
| Header file | A GCS object containing library-level metadata and a manifest of segment objects. |
| Manifest | A list/metadata describing which segment objects make up the library and how to interpret them. |
| Trash can (object) | A GCS object holding deleted assets/folders that are still restorable. |
| In-memory cache | Alexandria’s RAM-resident cache of “hot” libraries to make reads fast. |
| Long-term storage | The durable, cheaper storage layer (here, GCS) that is the source of truth over long time horizons. |
| Write latency | Time to perform a write operation end-to-end, including persistence to storage if it’s in the critical path. |
| Critical path | The steps that must finish before a user request can return success; anything on this path affects user latency. |
| Tail latency | Rare slow requests (e.g., p99) that dominate user experience because people notice the worst-case delays. |
| Per-object write rate limit | The blog’s constraint that a single GCS object can be written at most once per second. |
| Coalescing | Combining multiple logical updates into one physical write to avoid exceeding the per-object rate limit. |
| Write-back cache | Cache policy where writes go to a fast layer first and are flushed to durable storage later. |
| Flush | Background process that persists cached updates to the durable layer and then removes them from the cache layer. |
| Asynchronous flush | Flushing happens outside the user request path; user response does not wait for durable writes. |
| Google Cloud Spanner | Globally-distributed relational database used here as the write-back cache layer. |
| External consistency | Spanner guarantee that committed transactions appear in a single real-time order consistent with wall-clock time (strongest widely deployed consistency). |
| Transaction scoped per library | The design constraint that reads/writes and invariants are handled one library at a time. |
| Write-ahead log (WAL) | Append-only sequence of update records (history), often used for durability and replication. |
| Append-only log | Data structure where you only add records at the end; to compute current state you replay/compact. |
| Queue | Messaging system abstraction that stores events/messages, typically consumed asynchronously by workers. |
| Canary fleet | Small set of production instances running a new version to validate safety before full rollout. |
| Load test | Stress test used to validate behavior/performance under high traffic before ramping traffic. |
| p99 latency | Latency threshold that 99% of requests are faster than; a standard tail-latency metric. |
| GCS write long tail | The blog’s observation that a small fraction of GCS writes are very slow, causing timeouts. |
| Library-as-database | The blog’s framing that each asset library behaves like its own isolated database for transactions. |

## TL;DR (5 bullets max)

- **Alexandria originally wrote synchronously to GCS**, putting object-storage writes (with rate limits and tail latency) on the user-facing critical path.
- **A GCS per-object 1 write/sec limit forced complex coalescing code**, which was risky to maintain and hard to test.
- **Squarespace added a write-back cache on Google Cloud Spanner**: write to Spanner, respond immediately, then flush to GCS asynchronously.
- **Spanner’s external consistency and high availability** preserved “read-your-writes” correctness while improving latency and throughput.
- **Measured impact during canary rollout**: average latency ~30% of prior, p99 ~10% of prior, and more stable (📄 from the blog).

## 1. Prerequisites — concepts you need first

### Object storage writes vs record updates

**What it is:** 🧠 Engineering knowledge: Object storage (like GCS/S3) stores immutable-ish blobs (“objects”). You can overwrite an object, but you typically rewrite the whole blob, and you don’t get cheap row-level updates.

**Why it matters here:** 📄 From the source: Alexandria stored each library as a small set of objects (header/segments/trash). Many user writes required overwriting at least one object, so user latency inherited object-write latency.

**How it works (tiny example):** 💭 Assumption / hypothetical: Suppose `header.json` is 200 KB and lists segment objects. Deleting one asset might require:
- rewrite `segment-3.bin` to remove the record,
- rewrite `trash.bin` to append the deleted record,
- rewrite `header.json` to update counts/metadata.
Even if only 100 bytes “logically” changed, you pay the cost and variability of whole-object overwrites.

### Tail latency and “critical path” thinking

**What it is:** 🧠 Engineering knowledge: Tail latency refers to rare slow operations (p95/p99/p999). Critical path is the set of steps that must complete before the request can succeed.

**Why it matters here:** 📄 From the source: “Most GCS writes are fast enough” but a small percentage are slow and caused timeouts. If GCS writes are on the critical path, the tail dominates user experience.

**How it works (tiny example):** 💭 Assumption / hypothetical: If 99.9% of writes finish in 50 ms but 0.1% take 10 s, then 1 out of 1,000 uploads may feel “broken” even though averages look fine. Moving GCS writes off the critical path removes that tail from user-facing latency.

### Cache write policies: write-through vs write-back

**What it is:** 🧠 Engineering knowledge: In **write-through**, you write to cache and durable store in the same operation (or at least before acknowledging). In **write-back**, you write to the cache, acknowledge, and persist to durable storage later.

**Why it matters here:** 📄 From the source: Squarespace explicitly chose a write-back cache so user requests don’t wait for GCS.

**How it works (tiny example):** 💭 Assumption / hypothetical:
- Write-through delete: `cache.delete(x)` then `gcs.overwrite(...)` then return 200.
- Write-back delete: `spanner.upsert(latest_state)` then return 200, later `flusher` writes to GCS.
Write-back trades simpler, faster request latency for the need to engineer flushing, durability, and correctness carefully.

### Spanner external consistency (and what it buys you)

**What it is:** 🧠 Engineering knowledge: Spanner is a distributed SQL database that offers strong consistency. “External consistency” means committed transactions appear in a real-time order consistent with wall-clock time (often described as strict serializability).

**Why it matters here:** 📄 From the source: Squarespace needed consistent client behavior: once an operation succeeds, users should see it reflected.

**How it works (tiny example):** 💭 Assumption / hypothetical: If a user deletes asset `A9` at time `t1` and then immediately refreshes, external consistency ensures the refresh read won’t “miss” the deletion due to replication lag within Spanner. This makes Spanner safe as the immediate acknowledged write layer.

### Asynchronous flush and idempotency

**What it is:** 🧠 Engineering knowledge: An async flush worker must handle retries, duplicates, and crashes. “Idempotent” means repeating the flush yields the same end state.

**Why it matters here:** 📄 From the source: Alexandria flushes from the write-back cache to GCS asynchronously and then cleans up cached changes.

**How it works (tiny example):** 💭 Assumption / hypothetical: If the flusher crashes after writing `segment-3.bin` but before cleaning Spanner rows, it will retry. Your design must ensure the second attempt doesn’t corrupt or duplicate state (e.g., overwriting whole objects from a deterministic “latest state” snapshot is naturally idempotent).

### Canary releases for risky storage changes

**What it is:** 🧠 Engineering knowledge: A canary rollout runs a new version on a small slice of traffic to validate correctness and performance before full rollout.

**Why it matters here:** 📄 From the source: Changing persistence semantics is high risk, so Squarespace used a canary fleet + load tests before ramping to 100%.

**How it works (tiny example):** 💭 Assumption / hypothetical: Route 1% of write traffic to new code, compare metrics (latency/errors), expand to 10%/50%/100% while monitoring invariants like “library contents match expected”.

## 2. The problem

📄 From the source: Alexandria’s core requirements were:
- **Fast reads** for interactive UI (search, sort, browsing folders).
- **Reliable, cost-effective storage** for many mostly-idle libraries.
- **Correctness**: once a write succeeds, users should see it reflected.

📄 From the source: The original architecture prioritized reads:
- Libraries are stored durably in GCS.
- Libraries are loaded into an in-memory cache on demand (only when in use).

📄 From the source: The write path, however, synchronously updated one or more GCS objects on each request.

📄 From the source: That caused two breaks in practice:
- **Throughput limit**: 1 write/sec per GCS object made rapid updates to the same library hard, forcing complex coalescing logic.
- **User-visible long tail**: a small fraction of slow GCS writes caused long waits and timeouts.

🧠 Engineering knowledge: This is a classic “**object-store-as-database**” problem. Objects are great as cheap durable blobs; they’re painful when used as a transactional update surface.

## 3. The solution at a glance

```mermaid
flowchart TD
  U["User (Asset Library UI)"] -->|"read/write requests"| A["Alexandria service"]

  subgraph Alexandria["Alexandria"]
    IM["In-memory library cache\n(hot libraries)"]
  end

  A -->|"load snapshot"| G["GCS (long-term storage)\nheader + segments + trash"]
  A -->|"read/apply pending"| S["Cloud Spanner\n(write-back cache)"]
  A -->|"write latest state"| S

  F["Async flusher\n(background worker)"] -->|"read pending changes"| S
  F -->|"overwrite updated objects"| G
  F -->|"cleanup flushed entries"| S

  A --> IM
  IM --> A

  classDef slow fill:#fff3e0,stroke:#ef6c00;
  classDef fast fill:#e8f5e9,stroke:#2e7d32;
  class G slow;
  class S fast;
  class IM fast;
```

One paragraph summary: 📄 From the source: Alexandria keeps GCS as the durable store, but adds Spanner as a **fast write-back cache**. User writes go to Spanner and return immediately. Reads ensure the in-memory cached library is up to date by applying any pending Spanner changes. A background flusher later persists the latest state to GCS and removes flushed cache entries.

## 4. How it works — step by step

### Running example: bulk upload + delete in one library

We’ll trace a single library `lib_123` with assets `A1..A50`. A user does a bulk upload of 50 images, then deletes `A9`.

We’ll assume Alexandria’s logical library state includes:
- asset records (id → metadata)
- folder structure
- trash state

📄 From the source: Each library is treated as “logically its own database”, so operations are scoped to one library at a time.

### Step-by-step flow (new design)

1) **Request arrives**: user uploads or deletes an asset in library `lib_123`.
2) **Ensure library is in cache and up to date**:
   - If not cached, Alexandria loads the library snapshot from GCS into memory (header + segments + trash).
   - Alexandria reads pending updates for `lib_123` from Spanner and applies them, so the in-memory library reflects the latest state.
3) **Apply the write in-memory** (delete `A9`, or add new asset records for uploads).
4) **Persist the latest state to Spanner**:
   - Alexandria writes updated state to Spanner (write-back cache) in a transaction scoped to `lib_123`.
5) **Return success to the user**:
   - Alexandria does not wait for GCS.
6) **Flush asynchronously**:
   - A background flusher later reads pending state from Spanner for `lib_123`, writes updated objects back to GCS, and then deletes/marks flushed entries in Spanner.

### Recreated Figure 1: original request lifecycle (writes hit GCS synchronously)

📄 From the source: In the original lifecycle, every write operation updated one or more GCS objects synchronously before returning.

```mermaid
flowchart LR
  U["User"] -->|"write request"| A["Alexandria"]
  A -->|"load library (if needed)"| G["GCS objects\n(header/segments/trash)"]
  A -->|"update library"| A
  A -->|"synchronous overwrite"| G
  G -->|"ack"| A
  A -->|"response"| U

  classDef slow fill:#fff3e0,stroke:#ef6c00;
  class G slow;
```

### Recreated Figure 2: updated request lifecycle (writes hit Spanner, flush later)

📄 From the source: The updated lifecycle adds Spanner as the write-back cache and flushes to GCS asynchronously.

```mermaid
flowchart LR
  U["User"] -->|"write request"| A["Alexandria"]

  A -->|"load snapshot (if needed)"| G["GCS (snapshot)\nheader/segments/trash"]
  A -->|"read pending changes"| S["Spanner (write-back cache)"]
  A -->|"apply pending changes"| A

  A -->|"write updates"| S
  A -->|"response"| U

  F["Async flusher"] -.->|"flush to GCS"| G
  F -->|"read pending"| S
  F -->|"cleanup"| S

  classDef async stroke-dasharray: 5 5;
  classDef slow fill:#fff3e0,stroke:#ef6c00;
  classDef fast fill:#e8f5e9,stroke:#2e7d32;
  class G slow;
  class S fast;
```

### Sequence diagram: deleting one asset (`A9`)

```mermaid
sequenceDiagram
  participant User as User
  participant Alex as Alexandria
  participant Sp as Spanner (write-back cache)
  participant GCS as GCS (durable objects)
  participant Flush as Async flusher

  User->>Alex: Delete asset A9 in library lib_123
  alt Library not in memory
    Alex->>GCS: Read header + segments + trash for lib_123
    GCS-->>Alex: Snapshot objects
  end
  Alex->>Sp: Read pending updates for lib_123
  Sp-->>Alex: Latest cached state or deltas
  Alex->>Alex: Apply pending updates to in-memory library
  Alex->>Sp: Transaction: write updated end state for lib_123
  Sp-->>Alex: Commit OK (externally consistent)
  Alex-->>User: 200 OK (does not wait for GCS)

  Flush->>Sp: Poll: find flushable libraries
  Sp-->>Flush: Pending state for lib_123
  Flush->>GCS: Overwrite affected objects (header/segments/trash)
  GCS-->>Flush: Persist OK
  Flush->>Sp: Mark flushed + cleanup pending entries
  Sp-->>Flush: Cleanup OK
```

## 5. Deep dive — internals

### Asset library storage layout in GCS

In simple terms: 📄 From the source: each library is stored as **a small bundle of objects**—segments for records, a header manifest, and a trash object.

Recreated “How the asset libraries are stored in GCS” diagram:

```mermaid
flowchart TD
  L["Asset library (lib_123)"] --> H["Header object\n(manifest + folders)"]
  L --> S1["Segment object 1\n(asset records)"]
  L --> S2["Segment object 2\n(asset records)"]
  L --> SN["Segment object N\n(asset records)"]
  L --> T["Trash object\n(deleted assets/folders)"]
```

🧠 Engineering knowledge: This layout is common when you want cheap durable snapshots. You trade away fine-grained updates: many “small” logical edits become whole-object overwrites.

### Why the 1 write/sec per object limit hurts so much

In simple terms: 📄 From the source: a single hot library can’t be updated quickly if every update overwrites the same objects.

Worked example (rate limit math):
- 📄 From the source: limit is **1 write/sec per object**.
- 💭 Assumption / hypothetical: If most updates need to rewrite **the header** (folder structure, counts, manifest), then the header becomes the bottleneck.
- If a user bulk uploads 120 images in 30 seconds, that’s 4 logical writes/sec.
  - Without batching, the header alone can’t keep up: it allows 1 overwrite/sec.
  - So you either slow down (bad UX) or batch/coalesce multiple logical updates into fewer physical overwrites (complex code).

📄 From the source: Squarespace chose coalescing, but it made the system harder to read/test and subtle to debug.

### What coalescing likely looked like (and why it becomes risky)

In simple terms: 📄 From the source: coalescing is “combine multiple changes into a single write,” but doing it correctly under concurrency is tricky.

💭 Assumption / hypothetical: A typical coalescing loop looks like:
- collect updates arriving within some time window,
- merge them into a new library snapshot,
- write the merged snapshot once to GCS,
- ensure concurrent requests don’t observe partial merges,
- handle retries without duplicating or losing updates.

One way to visualize the moving parts (and where bugs hide):

```mermaid
flowchart LR
  R1["Request 1: Upload A1"] --> B["Coalescing buffer\n(window = 250ms)"]
  R2["Request 2: Delete A9"] --> B
  R3["Request 3: Move folder"] --> B
  B --> M["Merge updates into\nnew library snapshot"]
  M --> W["Single GCS overwrite\n(header/segments/trash)"]
  W --> Ack["Ack all buffered requests"]

  R4["Concurrent read request"] -.->|"races with merge"| M
  R4 -.->|"races with overwrite"| W
```

🧠 Engineering knowledge: The risk comes from edge cases:
- overlapping updates (delete while upload is merging)
- retries/timeouts (did the write commit?)
- partial failures (header updated but segment write failed)
- concurrency bugs that only show under load

This matches the blog’s claim that bugs were subtle and hard to reproduce without high volume tests.

### What “write-back cache” means in this design

In simple terms: 📄 From the source: Alexandria writes to Spanner first and only later flushes to GCS.

A concrete model for “latest state” vs “history”:
- 📄 From the source: write-back cache stores only the **latest state**.
- 📄 From the source: WAL stores the **full history** of updates (append-only records).

Tiny state-vs-history example:
- 💭 Assumption / hypothetical: asset `A9` is renamed twice: `A9 -> A9a -> A9b`.
  - WAL would store two rename records.
  - Write-back cache would store only the end state “name = A9b”.

📄 From the source: Squarespace chose write-back cache because both “loading from cache” and “flushing to GCS” only need the end state.

### Spanner as the write-back cache: data model and transactions

In simple terms: 📄 From the source: Spanner is used as a fast, consistent place to persist writes immediately, without GCS’s per-object write limit.

📄 From the source: Important property: transactions are scoped to one library at a time.

A plausible Spanner schema (hypothetical, shown to make the mechanics concrete):

| Table | Primary key | Stores | Why |
|---|---|---|---|
| `LibraryState` | `(library_id)` | a serialized latest state snapshot (or pointers to state fragments) | Easy “load latest end state” for a library. |
| `LibraryPending` | `(library_id, pending_version)` | the latest not-yet-flushed version marker | Lets flusher find what to flush. |
| `FlushLease` | `(library_id)` | lease/lock for a flusher worker | Prevents multiple flushers writing GCS concurrently. |

💭 Assumption / hypothetical: On each write request for `lib_123`, Alexandria performs one Spanner transaction:
1) read current `LibraryState(lib_123)`
2) apply the operation (delete, upload, move folder)
3) write back `LibraryState(lib_123)` with an incremented `pending_version`

🧠 Engineering knowledge: Storing whole-library snapshots in Spanner might be too large/costly for very big libraries, so real systems often store “latest state” in a more structured form (e.g., per-asset rows) while still supporting per-library transactional semantics. The blog doesn’t specify which representation Squarespace used, so treat this as illustrative.

### Keeping the in-memory cache correct: “apply pending changes”

In simple terms: 📄 From the source: whenever Alexandria loads a library from GCS into memory, it applies pending Spanner changes so the cache is up to date.

Why this matters:
- If GCS is behind (because flushing is async), then “just load from GCS” would produce stale state.
- Applying pending changes ensures users get read-your-writes behavior even though GCS is eventually updated.

Worked example (staleness window):
- 💭 Assumption / hypothetical:
  - `t=0s`: user deletes `A9`, Alexandria writes new end state to Spanner and returns success.
  - `t=2s`: another Alexandria instance (cold cache) needs to show `lib_123` and loads from GCS (still old snapshot).
  - Without the “apply pending changes” step, it would show `A9` still present.
  - With the step, it loads from GCS, then applies Spanner latest state/deltas, and correctly hides `A9`.

### Flushing to GCS: how to keep it safe and simple

In simple terms: 📄 From the source: a background process flushes from Spanner to GCS asynchronously, then cleans up cache entries.

A robust flush flow (hypothetical, consistent with the blog’s constraints):

```mermaid
flowchart TD
  P["Pick library to flush"] --> L["Acquire per-library lease"]
  L --> R["Read latest end state from Spanner"]
  R --> W["Write deterministic snapshot to GCS\n(overwrite header/segments/trash)"]
  W --> C["Mark flushed + cleanup Spanner entries"]
  C --> D["Release lease"]

  classDef step fill:#eef7ff,stroke:#1e88e5;
  class P,L,R,W,C,D step;
```

Key engineering properties:
- **Per-library lease** avoids two flushers fighting (overwrite races).
- **Deterministic snapshot overwrite** makes retries idempotent: the same end state produces the same GCS objects.
- **Cleanup after successful GCS persistence** ensures durability.

📄 From the source: Squarespace explicitly calls out “flush changes … and clean them up from the cache.”

### Why a queue is awkward when the unit of transaction is “one library”

In simple terms: 📄 From the source: a single global queue mixes updates for millions of libraries; but Alexandria needs to efficiently load “all pending updates for one library” when that library is accessed.

Worked example (why scanning is bad):

| Queue offset | library_id | operation |
|---:|---|---|
| 91001 | lib_777 | Upload A2 |
| 91002 | lib_123 | Delete A9 |
| 91003 | lib_888 | Rename folder |
| 91004 | lib_123 | Upload A51 |
| 91005 | lib_999 | Delete A1 |

If Alexandria needs to load `lib_123` and apply *only* its pending updates, it must either scan/filter a huge mixed stream (too slow) or maintain an index keyed by `library_id`—which is effectively a database table keyed by library id.

Queue vs per-library transactional loading:
- With one queue, to find pending updates for `lib_123` you either:
  - scan the queue (too expensive), or
  - build an index (which is basically a database table keyed by library id… i.e., what Spanner already is).
- With one queue per library, you’d need millions of queues, which the blog says is impractical.

📄 From the source: They also didn’t want a WAL-style history (queues tend to behave like append-only logs).

### Why Spanner helps preserve correctness while decoupling GCS

In simple terms: 📄 From the source: Spanner’s external consistency means once Alexandria returns success, subsequent reads that consult Spanner will observe the write.

🧠 Engineering knowledge: Decoupling the durable store from the acknowledged write layer introduces two classic correctness requirements:
1) **Read-your-writes**: after success, the same user sees the change.
2) **Monotonic reads**: users don’t see time go backwards (asset appears, disappears, then reappears).

Worked example (timeline across GCS vs Spanner):

| Time | Event | What’s in Spanner (write-back) | What’s in GCS (durable snapshot) |
|---:|---|---|---|
| t=0s | User deletes `A9`, request returns 200 | `A9` is absent (commit succeeded) | still has `A9` (flush not done yet) |
| t=1s | Another instance loads library | reads Spanner pending/latest, applies it | initial load from GCS is stale until merged |
| t=10s | Flusher runs | no longer pending | now `A9` absent in GCS snapshot |

Using a strongly consistent store for the write-back cache makes these much easier, because all Alexandria instances can consult one “authoritative latest state” per library even while GCS is catching up.

## 6. Scaling & performance math

### Bottleneck before: 1 write/sec per hot object

📄 From the source: GCS enforces a “one write per second” limit per object.

💭 Assumption / hypothetical throughput calculation:
- Suppose each write request must overwrite the header object.
- Then a single hot library can accept at most **1 write/sec** (header bottleneck), regardless of CPU capacity.
- Bulk upload of 300 items in 60 seconds requires 5 writes/sec of logical updates.
  - Without coalescing, you must either throttle to 1/sec (user waits) or fail.
  - With coalescing, you batch multiple updates into one overwrite, but complexity and edge cases rise quickly.

### Bottleneck before: tail latency from synchronous GCS

📄 From the source: a small percentage of GCS writes were slow enough to cause timeouts.

🧠 Engineering knowledge: If your storage write latency distribution has a long tail, and your request must wait for it, your p99/p999 is “inherited” from storage.

### What changes after: remove GCS from the critical path

📄 From the source: user requests write to Spanner and return; flush happens asynchronously.

💭 Assumption / hypothetical latency budget:
- Old path: `request latency ≈ compute + synchronous GCS overwrite(s)`.
- New path: `request latency ≈ compute + Spanner transaction commit`.

📄 From the source: Measured improvement during rollout:
- average latency ~**30%** of prior
- p99 latency ~**10%** of prior and more stable

### 10× / 100× scale considerations

At 10× traffic:
- Old system: would hit per-object write limits earlier; coalescing windows might need to grow, increasing staleness/complexity.
- New system: Spanner becomes the main write scaling surface; you scale by adding compute/Spanner capacity and running more flushers (still respecting per-library serialization).

At 100× traffic:
- 💭 Assumption / hypothetical: flush capacity and GCS bandwidth might dominate.
- The system likely needs:
  - careful flush scheduling to avoid hot libraries starving cold ones
  - backpressure when flush lag grows
  - bounding how long data can remain only in Spanner before being persisted to GCS (operational SLO)

## 7. Design decisions & alternatives

### Why a write-back cache over WAL or queue (from the blog)

| Option | What it gives you | Why it didn’t fit here (per blog) |
|---|---|---|
| Write-back cache | Latest state, fast writes, easy “load end state” | ✅ Fits: they only need end state for load + flush. |
| WAL (append-only) | Full history, simple appends, replay/compaction | ❌ Too much history; they don’t need intermediate states. |
| Queue | Async processing, fan-out consumers | ❌ Hard to efficiently apply “all pending updates for one library”; per-library queues impractical; also becomes WAL-like history. |

### Why Spanner specifically (blog reasons + engineering context)

📄 From the source: reasons were speed/no rate limit, high availability (99.999%), and external consistency.

🧠 Engineering knowledge: Alternatives and tradeoffs (general):

| Candidate | Pros | Cons / risks |
|---|---|---|
| Spanner | Strong consistency at scale, multi-region HA, transactional semantics | Higher cost/ops complexity than simpler stores; schema design must avoid hot spots. |
| Redis (durable-ish) | Very low latency | Durability/consistency story is trickier; multi-region correctness harder; not a great “source of truth” for acknowledged writes without careful design. |
| Cloud SQL / Postgres | Familiar SQL, transactions | Regional availability/scale may be limiting; cross-region strong consistency not native. |
| Pub/Sub + consumers | Decouples writes | Still needs per-library indexed state to load latest end state; history grows; compaction needed. |

When to choose what:
- Choose **write-back cache on a strongly consistent DB** when you need acknowledged writes + consistent reads across many stateless service instances.
- Choose **WAL/queue** when you need history, auditing, replay, or multiple consumers with different processing.
- Choose **write-through** when durability in the long-term store must be immediate and tail latency is acceptable.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Spanner unavailable / high latency | Increased error rate/latency on write endpoints | Writes fail or slow; can’t acknowledge updates safely | Fail writes fast, retry with backoff; degrade UI with clear error | Multi-region Spanner, SLOs, client timeouts, circuit breakers |
| Flush lag grows (backlog) | Metric: “pending updates age” / queue depth in Spanner | GCS becomes stale; cold-cache loads rely more on Spanner | Autoscale flushers; prioritize hot libraries; apply backpressure | Capacity planning; pacing flush; per-library throttles |
| Flusher crashes mid-flush | Worker restarts, lease timeouts | Possible duplicate flush attempts | Idempotent snapshot writes; leases with TTL; retry | Deterministic object generation; exactly-once not required if idempotent |
| Two flushers race on same library | Conflicting overwrites | Corrupted or oscillating GCS snapshot | Use per-library lease/lock | Strong leasing in Spanner; unique owner tokens |
| Partial GCS update (header written, segment failed) | Errors from GCS write; invariant checks | Inconsistent snapshot in GCS | Retry full snapshot overwrite; keep old snapshot until new fully written (two-phase via temp objects) | Atomic publish pattern: write new objects with versioned names then update pointer |
| Alexandria instance serves stale in-memory library | Consistency check failures; user reports | UI shows old state | Always “apply pending changes” on load and periodically while cached | Version checks; read Spanner version before serving writes |
| Spanner hotspotting on one library | Increased contention / aborts | Higher latency for hot libraries | Backoff/retry; reduce transaction size | Key design and per-library sharding; keep transactions minimal |
| Cost spike (Spanner writes) | Billing + write metrics | Increased spend | Tune flush frequency; compress state | Store only needed fields; avoid huge blobs; TTL old entries |

## 9. Critical evaluation

Strengths (why this is a good move):
- 📄 From the source: removes GCS writes from the critical path, addressing tail latency.
- 📄 From the source: eliminates the need for coalescing, improving maintainability.
- 🧠 Engineering knowledge: a strongly consistent cache layer simplifies correctness across a fleet.

Weaknesses / hidden assumptions:
- 🧠 Engineering knowledge: you now operate **two persistence layers** (Spanner + GCS) with a lagging relationship.
- 💭 Assumption / hypothetical: You must ensure the system remains correct if flush is delayed for minutes/hours (e.g., GCS snapshots very stale).
- 🧠 Engineering knowledge: Spanner cost and schema design can become the next bottleneck (hot partitions, large state blobs).

Potential improvements (general patterns):
- Versioned snapshot publishing to GCS to avoid partial-update exposure.
- Explicit “flush lag SLO” and alerts.
- Periodic reconciliation jobs that compare Spanner end state vs GCS snapshot for sampled libraries.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as: “We had an object-store-backed data model optimized for reads, but writes were limited by per-object rate limits and tail latency. We introduced a strongly consistent write-back cache (Spanner) to acknowledge writes quickly, then flush to object storage asynchronously, preserving correctness via external consistency and per-library transactional boundaries.”

### Follow-up questions (with answers)

**Q1: What correctness properties do you need when you add a write-back cache?**

Answer: Read-your-writes and monotonic reads are the big ones. If you acknowledge a write before it reaches long-term storage, reads must consult the write-back layer (or a merged view) to avoid stale results. Using a strongly consistent store for the write-back layer makes this easier across many service instances.

**Q2: Why is a WAL not the same as a write-back cache?**

Answer: A WAL stores history (append-only records), so reconstructing latest state requires replay/compaction. A write-back cache stores the latest state directly. If your load and flush operations only need end state (as in this blog), write-back is simpler and cheaper than maintaining and compacting a log.

**Q3: Why not just push changes to a queue and have a worker write GCS?**

Answer: If the unit of transaction is a single library, you need to efficiently fetch “all pending changes for that library” when you load it. A global queue mixes libraries, so you’d need indexing/state anyway. One-queue-per-library doesn’t scale operationally to millions. A DB table keyed by library id (like Spanner) is a better fit.

**Q4: What are the tricky failure modes in the flush process?**

Answer: Partial writes to GCS, duplicate flush attempts, and flush lag. You design for idempotency (deterministic snapshot overwrites), use per-library leases, and publish snapshots atomically (versioned objects + pointer) so readers never see half-updated state.

**Q5: What metrics would you monitor?**

Answer: Write endpoint p50/p99, Spanner transaction abort rate, flush backlog depth, oldest pending update age, flush success/error counts, and sampled “GCS snapshot freshness” checks.

Common mistakes to call out:
- Acknowledging writes without a strongly consistent read path.
- Treating “async flush” as a queue problem without considering per-entity transactional reads.
- Not making flush idempotent.

## 11. Key insights & reusable patterns

- **Move slow storage off the critical path** by introducing a fast acknowledged-write layer.
- **If your unit of consistency is an entity (here: library), design per-entity transactions and flush leases**.
- **Prefer “latest state” storage when you only need end state**, not history.
- **Tail latency kills UX** even when averages look fine.
- **Canary releases are essential** for storage semantics changes.

## 12. Common misconceptions

- “A queue solves async commits automatically.”
  - Not if you need entity-scoped transactional reads (apply pending updates for one library efficiently).

- “Write-back cache means you can ignore the durable store for a while.”
  - You still need durability guarantees and operational bounds on flush lag.

- “If the cache is consistent, flushing is easy.”
  - Flushing still needs idempotency, atomic publish, and failure handling.

## 13. Revision cheat sheet

- **Problem**: GCS writes were synchronous → tail latency + 1 write/sec per object → complex coalescing.
- **Fix**: Add **Spanner write-back cache** → write to Spanner, respond, flush to GCS async.
- **Key correctness trick**: When loading from GCS, **apply pending Spanner updates** so in-memory state is current.
- **Why not WAL**: history not needed, only end state.
- **Why not queue**: need per-library pending updates; millions of queues impractical; queue becomes WAL.
- **Measured result**: avg latency ~30% of old; p99 ~10% of old (📄 from blog).

## 14. Self-test questions

1) Why is object storage often a poor fit for low-latency writes?

<details><summary>Answer</summary>
Object storage is optimized for whole-object reads/writes, not small record updates. Many logical updates become expensive overwrites, and latency variance (tail) becomes user-visible if writes are synchronous.
</details>

2) What does a write-back cache change about the durability timeline?

<details><summary>Answer</summary>
It acknowledges writes after persisting to the cache layer, before they reach the long-term store. Durability must then be provided by the cache store + the eventual flush process.
</details>

3) Why does “apply pending changes on load” matter in this blog’s design?

<details><summary>Answer</summary>
Because GCS can be stale until the async flush runs. Without applying pending Spanner changes, a cold-cache Alexandria instance would load stale snapshots and violate read-your-writes.
</details>

4) What’s the core difference between WAL and write-back cache?

<details><summary>Answer</summary>
WAL stores append-only history; write-back cache stores latest state. If you only need end state for reads and flushes, write-back is simpler.
</details>

5) Why can a global queue be inefficient when updates are per-library transactional?

<details><summary>Answer</summary>
Because you need to find and apply pending updates for one library when loading it. A global queue mixes updates across libraries, so you’d need scanning or indexing. Indexing is essentially a database table keyed by library id.
</details>

6) Name two operational metrics you’d add after introducing a write-back cache.

<details><summary>Answer</summary>
Oldest pending update age (flush lag) and flush success/error rate are key. Also monitor write endpoint p99 and Spanner transaction aborts.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro (assets matter) | Media assets matter for customer sites; reuse should be easy | 📰 plain English (opening paragraphs) |
| Asset Library features | Search/sort/folders/delete/restore | 📰 plain English; Keywords `Asset Library` |
| “What is Alexandria?” | Backend service for Asset Library; creates records during upload; organizes libraries | 📰 plain English; Keywords `Alexandria`, `asset record` |
| GCS storage types | Segments, header manifest, trash can objects | 📰 plain English; Deep dive “storage layout” diagram |
| Read-focused architecture | Use in-memory cache + GCS; load on demand because most libraries idle | 📰 plain English; Problem §2 |
| GCS not low write latency | Object storage not designed for low write latency | 📰 plain English; Prereq “object storage writes” |
| Original synchronous writes | Every write updated one or more GCS objects synchronously | 📰 plain English; Figure 1 recreation |
| Example: delete operation | Delete removes record from segment and adds to trash; confirm only after GCS persisted | 📰 plain English; Running example in §4 |
| GCS per-object rate limit | 1 write/sec per object; hurts bulk upload/migrations | 📰 plain English; Deep dive “rate limit” + math |
| Coalescing workaround | Combine multiple changes into one write; solved rate limiting | 📰 plain English; Deep dive “coalescing likely looked like” |
| Coalescing pain | Hard to read/test; subtle bugs; load-test-only repro; risky to change | 📰 plain English; Deep dive “risky” discussion |
| Tail latency issue | Most writes fast but small percent slow; users wait/time out | 📰 plain English; Prereq tail latency |
| Goal | Improve UX and dev experience | 📰 plain English; Problem §2 |
| Introduce write-back cache | Writes go to fast cache, flush later | 📰 plain English; Prereq cache policies |
| Spanner chosen: fast/no rate limit | Spanner avoids write rate limit | 📰 plain English; Alternatives §7 |
| Spanner chosen: 99.999% availability | Blog states up to 99.999% availability | 📰 plain English; Keywords `99.999% availability` (in `Spanner` row) |
| Spanner chosen: external consistency | Ensures consistent experience after success | 📰 plain English; Prereq external consistency; Deep dive consistency |
| Figure 1 | Original request lifecycle | §4 Figure 1 recreation |
| Four workflow changes | Apply pending on load; ensure up-to-date; write to cache+respond; async flush+cleanup | 📰 plain English; §4 numbered flow |
| Figure 2 | Updated lifecycle with async flush dashed arrow | §4 Figure 2 recreation |
| Remove GCS from critical path | Eliminates long-tail; remove coalescing logic | 📰 plain English; Scaling §6 |
| “Why not WAL?” | WAL is history; cache is latest state; end state enough | 📰 plain English; Deep dive “state vs history”; Alternatives §7 |
| “Why not queue?” | Per-library transactions; scanning global queue bad; millions queues impractical; queues imply WAL | 📰 plain English; Deep dive “queue awkward”; Alternatives §7 |
| Safe rollout | Canary fleet; load test; ramp traffic | 📰 plain English; Prereq canary; Ops table |
| Latency graph results | Avg ~30% of old; p99 ~10% of old, more stable | 📰 plain English; TL;DR; Scaling §6 |
| Looking ahead | Media assets grow; AI generated images/videos; hiring | 📰 plain English (closing) |

## References

- Google Cloud Spanner documentation (external consistency / TrueTime): `https://cloud.google.com/spanner/docs/true-time-external-consistency`
- Write-back vs write-through caching overview: `https://en.wikipedia.org/wiki/Cache_(computing)#Writing_policies`
- Tail latency discussion (background reading): `https://research.google/pubs/pub40801/`
