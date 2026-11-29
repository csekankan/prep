# The Reddit Media Metadata Store — Explained
> **Source:** [The Reddit Media Metadata Store](https://www.reddit.com/r/RedditEng/comments/1avlywv/the_reddit_media_metadata_store/) · Reddit Engineering · n.d. (shown as “3y ago” on Reddit)
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none (offline run, web tools disabled)
> **Access notes:** Source text read locally from `/Users/kjana/Downloads/blogs/sources/cache/reddit-media-metadata-store.md`. Images weren’t captured; diagrams below are recreated from the text.
> **Reading time:** ~75 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Reddit is becoming more media‑oriented. People are uploading more images, videos, gifs, and embedded media from third‑party providers. That turns “media” into something like a library you must manage: you need ways to **manage**, **analyze**, and **audit** an ever‑growing set of media assets.

📄 From the source: “Media metadata” is the data you need to **render** a post’s media and to understand what exists (for videos, the post explicitly lists things like thumbnails, playback URLs, bitrates, and multiple resolutions).

📄 From the source: The post distinguishes **two** broad buckets of metadata:

- 📄 From the source: **Post model media data**: the media fields needed to render posts. This is the focus of the blog.
- 📄 From the source: **Media asset lifecycle metadata**: metadata tracking media assets’ lifecycle. They plan to migrate this next.

📄 From the source: Before this project, media metadata existed, but it was hard to use operationally:

- it was spread across multiple systems, with inconsistent formats and query patterns,
- different product areas stored media metadata in different database systems (traditional image/video posts vs chats and other post types),
- auditing/analysis/categorization mechanisms were missing.

📄 From the source: Even basic questions (does an asset exist, how big is it, when was it uploaded, what permissions does it have, what transcode artifacts exist, what are the encoding properties) could require querying S3 and sometimes downloading the asset. That is too slow and too awkward for real‑time serving.

📄 From the source: So Reddit built **The Reddit Media Metadata Store**, a unified store that houses and serves post model media data. After migrating from other database systems in **2023**, it “houses and serves all the media data for all posts on Reddit.”

📄 From the source: Requirements for the new system:

- **Unify** storage across the existing systems.
- **Support data retrieval:** handle **100k+ read requests/sec** with low latency (ideal **< 50 ms**). The main query pattern is **batch reads** of metadata for multiple posts (feeds, recommendations, post detail page).
- **Support data creation/updates:** much lower traffic than reads, slightly higher latency acceptable.
- **Support anti-evil takedowns:** lowest traffic.

📄 From the source: They evaluated several database systems, narrowed it down to **Postgres vs Cassandra**, and chose **AWS Aurora Postgres**.

📄 From the source: The key reason for choosing Postgres was operability during incidents: ad‑hoc queries for debugging/incident response are hard in Cassandra, and Cassandra’s denormalized design can leave some data “not denormalized and unsearchable.”

📄 From the source: Migration was the hardest part. They had to migrate **several terabytes** while serving **100k reads/sec** and doing **hundreds of writes/sec**. A bad migration would be catastrophic if the new system became source of truth but served incorrect metadata.

📄 From the source: Their migration stages:

1. Enable **dual writes** into the metadata APIs.
2. **Backfill** from older databases into the new metadata store.
3. Enable **dual reads** from service clients.
4. **Monitor data comparisons** and fix gaps.
5. **Slowly ramp up** read traffic to ensure the DB scales.

📄 From the source: They explicitly call out three common mismatch causes while doing this:

- service-layer data transformation bugs, especially when schemas change,
- writes that succeed to the source database but fail to the new store,
- a race where backfill overwrites more recent dual-write data.

📄 From the source: To detect mismatches, they built a **Kafka consumer** that reads a stream of **data change events** from the source database, validates the new store’s data, and writes inconsistencies to another table so engineers can query/analyze them.

📄 From the source: The new store is heavily optimized for reads. At **100k requests/sec**, they report **2.6 ms p50**, **4.7 ms p90**, **17 ms p99** read latencies. They also report the new system is generally more available and **50% faster** than the previous system serving the same metadata, and they achieved this without a read‑through cache.

📄 From the source: Two concrete optimization strategies in the blog:

- **Partitioning:** metadata could reach **~50 TB by 2030**, so they partition the main table by `post_id` using `pg_partman`, using an interval of **90,000,000 `post_id`s** per partition and **30** pre‑made partitions; they run scheduled maintenance via `pg_cron` (example shown weekly).
- **JSONB denormalization:** for reads, store everything required to render in a denormalized **JSONB** field, described as a “NoSQL-style key-value design.” This eliminates joins and simplifies query logic when fields vary by media type.

📄 From the source: What’s next: they plan to migrate the second metadata bucket (asset lifecycle metadata).

## 📖 Keywords used in this note

(See “## Term depth” below for how to read/interpret this table.)

| Term | Gist (what it means here) |
| --- | --- |
| Media metadata | Data needed to render and reason about media, including fields like thumbnails, URLs, variants, and encoding properties. |
| Post model media data | Metadata attached to a post model so the frontend can render images/videos for posts. |
| Media asset lifecycle metadata | Metadata tracking asset processing/storage lifecycle, called out as the next migration target. |
| Batch read | Fetching metadata for many posts at once (dominant read pattern for feeds/recommendations). |
| p50 / p90 / p99 | Latency percentiles that summarize typical and tail latency at 100k requests/sec. |
| Tail latency | The slowest slice of requests (e.g., p99), often driven by cache misses and resource contention. |
| Read-through cache | A cache that automatically loads from the DB on miss; the blog highlights they didn’t need one for reported performance. |
| AWS Aurora Postgres | Managed Postgres-compatible DB used for the metadata store. |
| Cassandra | A database alternative considered; rejected mainly due to incident-response needs and denormalization/searchability risks. |
| Ad-hoc query | A debugging query written during an incident without being pre-modeled ahead of time. |
| Dual writes | Migration technique where writes go to both old and new systems during a transition period. |
| Dual reads | Migration technique where reads are served from both systems and results are compared to validate correctness. |
| Backfill | Copying historical data into the new store while the system remains live. |
| Transformation bug | A mismatch due to incorrect data conversion between old and new representations/schemas. |
| Partial write failure | When a write succeeds in the old system but fails in the new system (or vice versa), creating divergence. |
| Backfill overwrite race | When older backfill data overwrites newer data written via dual writes. |
| Data change event stream | A stream of “row changed” events from the source DB used to drive validation. |
| Kafka consumer | The validator component consuming change events and comparing old vs new state. |
| Diff table | A table storing detected mismatches so engineers can query and debug them. |
| JSONB render blob | A denormalized JSONB column that contains all fields needed to render a post’s media. |
| NoSQL-style key/value row | Using a relational table as “key → JSONB blob,” minimizing joins and complex schemas. |
| Native partitioning | Postgres built-in partitioned tables (as opposed to application-layer sharding). |
| Range partitioning | Partitioning into key ranges; used on `post_id` to preserve locality for recent posts. |
| Hash partitioning | Partitioning via hash; rejected because it spreads “recent” reads across many partitions and hurts cache locality. |
| Partition key | The column used to choose partitions, here `post_id`. |
| Partition interval | The range size per partition, here **90,000,000** post ids. |
| `pg_partman` | A Postgres extension that automates creating and maintaining partitions. |
| `p_premake` | `pg_partman` setting to precreate future partitions, here **30**. |
| `pg_cron` | Postgres extension used to schedule maintenance jobs (used to run partman maintenance). |
| Shared buffer pool | Postgres’s memory cache; the blog mentions caching hot partitions’ indexes here to reduce disk reads. |
| Hot partitions | The newest partitions that receive most reads due to recency bias. |

## Term depth

This note uses a “term depth” convention so the keyword table stays useful instead of noisy.

- **Depth A (core terms):** You must fully understand these to understand the blog’s core design. They appear repeatedly and directly drive design decisions.
  - Examples in this note: `dual writes`, `backfill`, `dual reads`, `JSONB render blob`, `range partitioning`, `p99`.
- **Depth B (supporting terms):** Helpful to understand the implementation and tradeoffs, but you can still follow the main story without mastering them.
  - Examples: `shared buffer pool`, `read-through cache`, `ad-hoc query`.
- **Depth C (common terms):** Widely known general engineering words (API, JSON, database) that are not specific to this blog. We intentionally avoid listing them unless the blog uses them in a special way.

## TL;DR (5 bullets max)

- **📄 Problem:** Media metadata was spread across multiple systems; auditing often required touching S3 (sometimes downloading assets), which is too slow for real-time serving.
- **📄 Requirements:** Unify storage; serve **100k+ reads/sec** with ideal **< 50 ms** latency, mainly as **batch reads**; support lower-QPS writes/updates and low-traffic takedowns.
- **📄 DB choice:** **Aurora Postgres** over Cassandra largely for incident-response needs (ad‑hoc queries) and to avoid denormalization gaps that make data unsearchable.
- **📄 Reported performance:** At **100k requests/sec**, **2.6 ms p50 / 4.7 ms p90 / 17 ms p99**, generally more available and **50% faster** than the previous system, achieved without a read-through cache.
- **📄 Key optimizations:** range partitioning by `post_id` with `pg_partman` + `pg_cron`, plus denormalized JSONB “render blobs” to eliminate joins.

## 1. Prerequisites — concepts you need first

### 1.1 Online migration: dual write → backfill → dual read → cutover

**What it is (plain words):** You move from an old database to a new one without downtime by temporarily running both.

**Why it matters here:** 📄 They migrated several TB while serving 100k reads/sec. Wrong metadata after cutover would break rendering.

**How it works (tiny worked example):**

- Suppose `post_id=101` has `thumbnail_url=A` in the old store.
- A user edits the post and the thumbnail becomes `thumbnail_url=B`.
- **Dual write** sends the update to both stores.
- Later, **backfill** copies a historical snapshot and tries to write `thumbnail_url=A` into the new store.

If backfill blindly overwrites, the new store becomes wrong. A safe pattern is “last write wins by version”:

```text
new_store.write(post_id=101, thumb=A, updated_at=10:00)  # backfill
new_store.write(post_id=101, thumb=B, updated_at=10:05)  # live write
# If backfill arrives late, it must NOT overwrite updated_at=10:05
```

### 1.2 Tail latency percentiles at 100k requests/sec (p50 vs p99)

**What it is:** A percentile tells you what fraction of requests are faster than a value.

**Why it matters here:** 📄 The blog reports p50/p90/p99 at 100k requests/sec. Tail latency is what typically drives timeouts and user-visible jank.

**How it works (tiny worked example):** If p99 is 17 ms at 100k RPS, then roughly 1% of requests are ≥ 17 ms → about 1,000 requests/sec are in the tail.

### 1.3 Range partitioning on a monotonic id (locality + cache)

**What it is:** Split a table into child tables based on id ranges, so nearby ids are stored together.

**Why it matters here:** 📄 The blog’s key claim is “most reads are for recent posts.” With monotonic `post_id`, range partitions cluster “recent posts” into a small set of partitions.

**How it works (tiny worked example):**

```text
interval = 100
p0: post_id 0..99
p1: post_id 100..199
p2: post_id 200..299

If reads focus on post_id 210..240, p2 becomes hot and stays cached.
```

### 1.4 JSONB “render blob” (key → blob reads)

**What it is:** Store everything needed to render a post’s media in a single JSONB column so reads are “fetch the blob” not “join lots of tables.”

**Why it matters here:** 📄 The blog describes this as a NoSQL-like key/value design and emphasizes eliminating joins for read performance and query simplicity.

**How it works (tiny worked example):** One row might be:

```text
post_id = 180000123
render_jsonb = {"type":"video","thumbnails":[...],"variants":[...], ...}
```

A feed request for 25 posts can fetch 25 rows in one query using `WHERE post_id IN (...)`.

### 1.5 Streamed validation: consume source change events into a diff table

**What it is:** A process listens to source DB change events, reads the “old truth” and “new candidate truth,” compares them, and stores mismatches.

**Why it matters here:** 📄 This is their correctness safety net during migration.

**How it works (tiny worked example):**

```text
on_event(post_id=101 changed):
  old = read_old(post_id=101)
  new = read_new(post_id=101)
  if old != new:
    insert_diff(post_id=101, old_hash, new_hash, mismatch_type)
```

**What you typically store in the diff row (so it’s debuggable):** `post_id`, a stable hash of the old/new JSON, a small field-level diff (which fields differ), the source event timestamp/offset, and a guessed category.

**How you avoid noisy false positives:** normalize fields that legitimately differ (ordering, derived fields), and compare by semantic rules (e.g., treat missing optional fields as default values).

**Worked mismatch example (backfill overwrite race):**
```text
10:00 backfill writes:  thumbnails=[A]
10:05 live dual write:  thumbnails=[B]
10:10 validator sees old=[B] but new=[A]  -> mismatch_type=backfill_overwrite
```

🧠 Engineering knowledge: This streamed validation works well with at-least-once delivery if the validator is idempotent (e.g., primary key on `(post_id, event_offset)` or last-seen offset stored per partition).

### 1.6 Partition maintenance automation (`pg_partman` + `pg_cron`)

**What it is:** Partitioned tables still need operational care: creating future partitions and keeping metadata tidy. Extensions can automate that.

**Why it matters here:** 📄 The blog uses `pg_partman` to create partitions ahead of time (`p_premake=30`) and schedules maintenance via `pg_cron`.

**How it works (tiny worked example):** If you are nearing the end of the latest partition’s range, maintenance creates the next partitions early so inserts don’t fail.

## 2. The problem

📄 From the source: Media metadata was fragmented across multiple systems and product areas, with inconsistent formats and query patterns.

📄 From the source: Auditing and analysis lacked good mechanisms.

📄 From the source: Basic asset questions sometimes required querying S3 or downloading assets, which is infeasible for real-time serving.

📄 From the source: The store must serve high read throughput (**100k+ reads/sec**) with low latency (ideal **< 50 ms**), mostly as batch reads for multiple posts, plus lower-QPS writes/updates and takedowns.

## 3. The solution at a glance

In simple terms: **a service backed by Aurora Postgres that stores each post’s media metadata as a key→JSONB blob, scaled via partitioning, and migrated safely with dual write/read + validation.**

```mermaid
flowchart LR
  subgraph Clients["Production clients"]
    Feed["Feeds / recommendations"] -->|"batch reads"| Svc["Media metadata service"]
    Post["Post detail page"] -->|"batch reads"| Svc
    Pipe["Media pipelines"] -->|"writes/updates"| Svc
    Evil["Anti-evil tools"] -->|"takedown writes"| Svc
  end

  Svc -->|"SQL"| DB["Aurora Postgres"]

  subgraph Migration["Migration + validation (2023)"]
    Old["Old databases"] -->|"backfill"| DB
    Old -->|"data change events"| Kafka["Kafka topic"]
    Kafka --> Val["Validator consumer"]
    Val -->|"mismatch rows"| Diff["Diff table"]
  end
```

## 4. How it works — step by step

### Running example (one consistent thread)

We’ll follow a feed render for **25 recent posts**:

- `post_id`: 180000100..180000124
- mix: 20 images, 5 videos

For the 5 video posts, render metadata includes (📄 from the source): thumbnails, playback URLs, bitrates, multiple resolutions.

### 4.1 Read path (batch read)

1. Feed service chooses the 25 posts.
2. It calls the media metadata service with those 25 `post_id`s.
3. The service issues a batch query to Aurora Postgres.
4. Because `post_id` increases with time (📄) and reads are biased to recent posts (📄), those ids tend to hit the newest (“hot”) partitions.
5. The service returns render JSON to the feed renderer.

```mermaid
sequenceDiagram
  participant Feed as Feed service
  participant Meta as Metadata service
  participant PG as Aurora Postgres

  Feed->>Meta: BatchGet(post_ids[25])
  Meta->>PG: SELECT ... WHERE post_id IN (...)
  PG-->>Meta: 25 rows (JSONB render blobs)
  Meta-->>Feed: render metadata for 25 posts
```

### 4.2 Write/update path (lower QPS)

📄 From the source: Creates/updates are much lower traffic than reads, and can tolerate slightly higher latency.

💭 Assumption / hypothetical (illustrative): A video post might evolve through multiple updates as processing completes:

- initial upload writes basic metadata
- transcoder writes additional resolutions/bitrates (transcode artifacts)
- moderation writes a takedown update

### 4.3 Migration path (correctness-first)

📄 From the source: Migration stages were dual writes, backfill, dual reads + comparisons, then ramp up reads.

📄 From the source: The validator consumes source DB change events from Kafka and logs mismatches into a diff table.

## 5. Deep dive — internals

### 5.1 Database choice: why Postgres over Cassandra

In simple terms: **they chose the system that makes “unknown questions during incidents” answerable.**

📄 From the source: Postgres was chosen over Cassandra because ad‑hoc debugging queries are difficult in Cassandra and because denormalization can leave data unsearchable.

```mermaid
flowchart TD
  Incident["Incident: why is media broken?"] --> Need["Need ad-hoc queries"]
  Need -->|"Yes"| PG["Postgres: flexible querying"]
  Need -->|"No"| Cass["Cassandra: pre-modeled queries"]
```

🧠 Engineering knowledge: Cassandra can scale brilliantly, but you must design tables around known queries. If you later need a new query (e.g., “show me all posts missing a variant created in the last hour”), you may be blocked without new tables or offline pipelines.

### 5.2 The “key → blob” schema shape (why it’s deceptively effective)

In simple terms: **the store behaves like a fast lookup table from `post_id` to a JSON document.**

📄 From the source: Reads are served from a denormalized JSONB field, described as NoSQL-like key/value.

💭 Assumption / hypothetical (schema sketch, not claimed by the blog):

```sql
CREATE TABLE media_post_attributes (
  post_id BIGINT NOT NULL,
  render_jsonb JSONB NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (post_id)
) PARTITION BY RANGE (post_id);
```

Why this helps:

- **Batch reads:** one query returns many posts’ blobs.
- **Join-free:** rendering doesn’t require cross-table joins.
- **Flexibility:** different media types can have different fields.

Tradeoff you must manage:

- 🧠 Engineering knowledge: if you later need to filter on a field inside the JSONB at high QPS (e.g., `state="processing"`), you may need extracted columns and indexes, or accept slower operational queries.

### 5.3 JSONB render blobs (what goes inside)

In simple terms: **the JSONB includes exactly what the serving path needs, even if it duplicates data.**

📄 From the source: For video media, metadata includes things like thumbnails, playback URLs, bitrates, and multiple resolutions.

Recreated example (illustrative, not from the blog’s exact schema):

```json
{
  "type": "video",
  "thumbnails": [
    { "name": "small", "url": "https://.../t_small.jpg" },
    { "name": "large", "url": "https://.../t_large.jpg" }
  ],
  "variants": [
    { "name": "360p", "bitrate_kbps": 800, "url": "https://.../v360.mp4" },
    { "name": "720p", "bitrate_kbps": 2500, "url": "https://.../v720.mp4" }
  ]
}
```

🧠 Engineering knowledge (performance intuition): If 90% of your reads are “render this post,” denormalizing into one blob reduces round-trips and reduces CPU spent on joins and row assembly.

### 5.4 Partitioning by `post_id` (and why range helps caching)

In simple terms: **range partitions make “recent posts” fall into the same small set of partitions, keeping their indexes hot in memory.**

📄 From the source: They estimate metadata volume could reach **~50 TB by 2030** and partitioned the table by `post_id`.

📄 From the source: Why range (not hash): `post_id` increases monotonically with time; most reads hit recent posts; range partitioning concentrates hot reads on recent partitions; Postgres can cache those partitions’ indexes in its shared buffer pool.

Recreated locality sketch:

```text
post_id increases with time

|---- old ----|---- old ----|---- old ----|---- recent/hot ----|---- newest/hot ----|
0         90M         180M         270M              360M              450M

Most reads hit the right-most partitions.
```

🧠 Engineering knowledge: This is exploiting a common “recency bias” workload. If access were uniform across all time, hash partitioning might be better because it spreads load.

### 5.5 `pg_partman` configuration used in the blog

In simple terms: **`pg_partman` creates and maintains partitions so humans don’t have to.**

📄 From the source: Their example shows:

- range partitioning
- interval = `90000000`
- `p_premake = 30`

```sql
SELECT partman.create_parent(
    p_parent_table => 'public.media_post_attributes',
    p_control => 'post_id',
    p_type => 'native',
    p_interval => '90000000',
    p_premake => 30
);
```

Why `p_premake` matters (worked intuition):

- If you’re near the boundary, inserts can start failing if the next partition doesn’t exist.
- Premaking partitions creates a safety buffer so boundary crossings don’t page someone.

### 5.6 Scheduling partition maintenance with `pg_cron`

In simple terms: **run partition maintenance periodically so the “future partitions” stay ahead of writes.**

📄 From the source: They schedule `partman.run_maintenance_proc()` using `pg_cron` (example shown weekly):

```sql
SELECT cron.schedule('@weekly', $$CALL partman.run_maintenance_proc()$$);
```

🧠 Engineering knowledge: The exact schedule (weekly vs daily) depends on how fast you approach the partition boundary and how far ahead you want partitions to exist.

### 5.7 Migration correctness: validator + diff table

In simple terms: **migration is treated like a software system with observability, not a one-time script.**

📄 From the source: They built a Kafka consumer that listens to source DB change events, validates the new store, and writes mismatches to another table.

A concrete mismatch record sketch (💭 hypothetical):

```text
diff_row:
  post_id: 180000123
  field: "variants"
  old_value_hash: abc...
  new_value_hash: def...
  mismatch_type: "transformation_bug" | "write_failed" | "backfill_overwrite"
  observed_at: 2023-..-..
```

Why this design is powerful:

- it preserves evidence (diff table) so you can debug systematically,
- it supports “fix and replay” workflows,
- it lets you define cutover gates (e.g., mismatch budget must be near zero).

### 5.8 Why “no read-through cache” can be a feature

In simple terms: **if your DB can hit p99 latency targets, skipping a cache reduces complexity and failure modes.**

📄 From the source: They achieved the reported performance without a read-through cache.

🧠 Engineering knowledge: A cache adds:

- invalidation complexity (writes must keep cache consistent),
- extra operational surface area,
- new failure modes (stale data, cache stampedes).

If Postgres + partition locality + batch reads meets the goal, omitting a cache can increase correctness and availability.

Recreated read-path comparison (conceptual):

```mermaid
flowchart LR
  C["Client"] --> S["Metadata service"]

  subgraph WithCache["With read-through cache"]
    S --> Cache["Cache"]
    Cache -->|hit| S
    Cache -->|miss| DB1["Aurora Postgres"]
    DB1 --> Cache
  end

  subgraph NoCache["Without cache (blog result)"]
    S --> DB2["Aurora Postgres"]
  end
```

Operational tradeoff table (🧠 engineering knowledge):

| Choice | Typical win | Typical risk |
| --- | --- | --- |
| With read-through cache | Lower DB load if working set fits | Staleness/invalidation, stampedes, extra ops surface |
| Without cache | Simpler correctness, fewer moving parts | DB must handle load and p99 directly |

## 6. Scaling & performance math

### 6.1 What the source reports (facts)

📄 From the source:

- At **100k requests/sec**, read latency: **2.6 ms p50**, **4.7 ms p90**, **17 ms p99**.
- The store is generally more available and **50% faster** than the previous system.
- This was achieved **without** a read-through cache.

### 6.2 Why batching is non-negotiable at 100k requests/sec

📄 From the source: Reads are usually batch reads for multiple posts.

💭 Assumption / hypothetical (math intuition): If each request needs metadata for 25 posts:

- With 1 batch query per request: ~100k queries/sec.
- With 25 queries per request: ~2.5M queries/sec.

Even if the DB can do 100k lightweight queries/sec with careful tuning, 2.5M queries/sec is in a totally different regime (CPU overhead, connection churn, planning overhead, and network overhead explode).

### 6.3 The real bottleneck at 10× / 100×

🧠 Engineering knowledge: Under scaling, the usual first bottlenecks for this shape of system are:

- **memory / cache hit rate:** the hot working set stops fitting in memory → more disk I/O → p99 rises
- **connection management:** Postgres per-connection overhead demands pooling
- **write amplification:** frequent updates + indexes can create bloat/vacuum pressure

💭 Assumption / hypothetical: If “hot partitions’ indexes cached in shared buffers” is key, you must monitor whether that stays true as data grows and traffic changes.

## 7. Design decisions & alternatives

| Decision | Why it works here | Alternative | Tradeoff |
| --- | --- | --- | --- |
| Aurora Postgres vs Cassandra | 📄 Better incident response via ad-hoc queries, avoid unsearchable denormalization gaps | Cassandra | Cassandra can scale but needs pre-modeled queries; incident debugging may be harder |
| JSONB key/value rows | 📄 Join-free reads, flexible per-media-type fields | Normalized relational schema | Normalization can help constraints and analytics, but joins and schema evolution can slow serving |
| Range partitions by `post_id` | 📄 Recency bias keeps reads on hot partitions, good cache locality | Hash partitions | Hash spreads reads evenly but destroys locality when most reads are recent |
| No read-through cache | 📄 DB meets performance, reduces complexity | Redis/Memcached | Cache can reduce DB load but adds invalidation complexity |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Backfill overwrites newer data | Diff table shows mismatches where old timestamps overwrite new | Incorrect render metadata, unsafe cutover | Repair affected range, re-run correct backfill rules | Versioned writes, conditional backfill, validation gates |
| Partial write failures during dual write | Diff table mismatches clustered by time/service | Divergence between old/new stores | Replay missed writes, improve retry/idempotency | Strong retry semantics and alerting on write failures |
| Transformation bug | Mismatches clustered by field/media type | Wrong JSON shape breaks rendering | Fix transform, reprocess affected rows | Contract tests, canaries, field-level diffing |
| Partition maintenance not running | Inserts failing near boundary; missing partitions | Write outage | Run maintenance, create partitions | Monitoring of “partition horizon,” scheduled jobs |
| Cache locality assumption breaks | p99 latency rises; increased disk I/O | Feed latency regressions | Add memory/IO capacity; revisit partitioning or caching | Monitor cache hit rates, track hot partitions |
| Validator consumer lag | Kafka consumer lag grows | Slower mismatch detection | Scale consumers, throttle backfill | Alert on lag and diff-rate spikes |

## 9. Critical evaluation

- **📄 Strength:** The design matches the query pattern: batch reads and join-free JSONB blobs.
- **📄 Strength:** The migration plan is staged and instrumented (dual writes/reads + mismatch logging).
- **🧠 Risk:** JSONB can become a “blob trap” if many operational queries later require filtering inside the blob.
- **🧠 Hidden assumption:** Most reads stay biased to recent posts; if that changes, range partition locality benefits shrink.
- **🧠 Improvement idea (hypothetical):** Use explicit cutover gates: mismatch budget over a time window, validator lag SLO, and rollback runbooks tied to mismatch categories.

## 10. Interview angle (Staff / Principal)

### How to present this design

- Start with workload: 100k+ reads/sec, batch reads, strict tail latency, correctness critical.
- Explain “key → JSONB blob” design and why eliminating joins helps.
- Explain why Postgres over Cassandra using the blog’s incident-response reasoning.
- Explain partitioning choice and locality argument (range vs hash).
- Spend real time on migration correctness engineering: dual write/read, backfill race, validator + diff table, ramp-up.

### Follow-up questions with model answers

1) Why did they need a unified metadata store?  
<details><summary>Answer</summary>Because media metadata was fragmented across systems and product areas, auditing/analysis mechanisms were missing, and answering basic questions required touching S3, which doesn’t work for real-time serving.</details>

2) Why choose Aurora Postgres over Cassandra if both can meet performance needs?  
<details><summary>Answer</summary>Because incident response often needs ad-hoc queries. The blog says Cassandra makes ad-hoc debugging hard and denormalization can leave data unsearchable. Postgres reduces that operational risk.</details>

3) What are the correctness pitfalls in dual write + backfill migrations?  
<details><summary>Answer</summary>Transformation bugs, partial write failures, and backfill overwriting newer updates. The blog explicitly lists all three.</details>

4) Why does range partitioning help more than hash partitioning in their workload?  
<details><summary>Answer</summary>The blog assumes recency-biased reads and monotonic `post_id`. Range partitioning keeps recent reads on recent partitions so their indexes stay hot in memory. Hash partitioning spreads reads across many partitions, hurting cache locality.</details>

5) Why might you skip a cache at 100k requests/sec?  
<details><summary>Answer</summary>If the database meets tail-latency goals, a cache adds invalidation complexity and failure modes. The blog reports hitting their numbers without a read-through cache, which can be a reliability win.</details>

6) What should you monitor during ramp-up?  
<details><summary>Answer</summary>Mismatch rates by category, validator lag, DB p99, disk I/O and cache hit rates for hot partitions, and write error rates during dual writes/backfill.</details>

### Common mistakes

- Treating “dual writes” as sufficient without describing validation and race handling.
- Ignoring batch reads (the core read pattern) and focusing only on DB choice.
- Claiming JSONB is always better; it’s workload-dependent.

## 11. Key insights & reusable patterns

- **Batch reads + denormalized blobs** are a common pattern for feed metadata systems.
- **Range partitioning on monotonic ids** can improve cache locality for recency-biased workloads.
- **Migrations are systems:** you need validators, diff tables, and cutover gates.
- **Skipping caches can be a feature** when DB performance meets goals.

## 12. Common misconceptions

- Partitioning automatically speeds up everything (it helps only when access patterns align and locality/pruning apply).
- JSONB eliminates schema work (you still need stable contracts and evolution strategy).
- Dual writes guarantee safety (they only help with validation and careful backfill semantics).

## 13. Revision cheat sheet

- **Goal:** unify media metadata storage, make audits feasible, serve 100k+ reads/sec.
- **DB:** Aurora Postgres.
- **Read path:** batch reads for many posts, return JSONB blobs.
- **Scale tricks:** range partitions by `post_id`, keep hot partition indexes cached, automate partitions with `pg_partman` + `pg_cron`.
- **Migration:** dual writes → backfill → dual reads/compare → Kafka validation → diff table → ramp → cutover.
- **Numbers to remember (📄):** 100k reads/sec, < 50 ms ideal target, 2.6/4.7/17 ms p50/p90/p99, 50% faster, 50 TB by 2030, 90M interval, premake 30.

## 14. Self-test questions

1) What made the old world painful for audits?  
<details><summary>Answer</summary>Metadata was spread across multiple systems with inconsistent formats and query patterns, and sometimes required querying S3 or downloading assets to answer basic questions.</details>

2) What was the primary query pattern for reads?  
<details><summary>Answer</summary>Batch reads of metadata for multiple posts (feeds, recommendations, post detail page).</details>

3) What are the three mismatch causes the blog explicitly calls out?  
<details><summary>Answer</summary>Transformation bugs, writes that succeed to the source DB but fail in the new store, and backfill overwriting newer data.</details>

4) Why does the blog argue range partitions outperform hash partitions here?  
<details><summary>Answer</summary>Because `post_id` is monotonic and reads are biased toward recent posts, so range partitions keep access localized and indexes hot in the shared buffer pool.</details>

5) What is `p_premake` doing in their `pg_partman` setup?  
<details><summary>Answer</summary>Precreating future partitions (30 of them) so inserts don’t fail and operations don’t depend on humans creating partitions at the right time.</details>

6) What is the diff table for?  
<details><summary>Answer</summary>Storing mismatches detected by the validator so engineers can query and debug divergence during migration.</details>

7) What performance numbers does the blog report at 100k requests/sec?  
<details><summary>Answer</summary>2.6 ms p50, 4.7 ms p90, 17 ms p99, and ~50% faster than the previous system, without a read-through cache.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
| --- | --- | --- |
| Motivation | Reddit is becoming more media-oriented, needs library management | 📰 intro; §2 |
| What is metadata | Needed to render media, e.g., for video: thumbnails, playback URLs, bitrates, multiple resolutions | 📰; §4; §5.3 |
| Two kinds of metadata | Post model media data vs lifecycle metadata, focus is post model | 📰; Keywords |
| Fragmented storage | Stored across multiple systems with inconsistent formats and query patterns | 📰; §2 |
| Product-area differences | Traditional posts vs chats/other post types use different DB systems | 📰 |
| Auditing gap | Lacked mechanisms for auditing/analyzing/categorizing | 📰; §2 |
| S3 pain | Basic asset questions require S3 queries/downloads, infeasible for real time | 📰; §2 |
| Store built | Built Media Metadata Store, migrated in 2023, serves all posts’ media data | 📰; §3 |
| Requirements | Unify, 100k+ reads/sec, < 50 ms ideal latency, batch reads, lower-QPS writes, takedowns | 📰; TL;DR; §2 |
| DB evaluation | Narrowed to Postgres vs Cassandra | 📰 |
| DB choice rationale | Cassandra ad-hoc queries hard, denormalization risks unsearchable data | 📰; §5.1 |
| Migration difficulty | Several TB, 100k reads/sec, hundreds writes/sec, correctness critical | 📰; §1.1 |
| Migration stages | Dual writes, backfill, dual reads, monitor comparisons, ramp | 📰; §4.3 |
| Mismatch causes | Transformation bug, partial failure, backfill overwriting newer data | 📰; §5.7 |
| Validator | Kafka consumer from source DB change events validates new store | 📰; §5.7 |
| Diff storage | Writes inconsistencies to another table for analysis | 📰; §5.7 |
| Read latency numbers | 100k req/sec: 2.6 p50, 4.7 p90, 17 p99 | 📰; TL;DR; §6.1 |
| “50% faster” claim | Generally more available and ~50% faster than prior system | 📰; TL;DR; §6.1 |
| No cache | Achieved without a read-through cache | 📰; §5.8 |
| Partitioning motivation | Could reach ~50 TB by 2030 | 📰; §5.4 |
| Partition strategy | Partition by post_id | 📰; §5.4 |
| `pg_partman` details | Interval 90,000,000, premake 30 | 📰; §5.5 |
| `pg_cron` example | Weekly schedule running maintenance proc | 📰; §5.6 |
| Range vs hash rationale | Range keeps hot partitions cached, batch reads hit same partitions | 📰; §5.4 |
| JSONB denormalization | Store everything needed for reads in JSONB, eliminate joins | 📰; §5.2–§5.3 |
| What’s next | Migrate lifecycle metadata next | 📰 conclusion |

## References

- 📄 From the source: [The Reddit Media Metadata Store](https://www.reddit.com/r/RedditEng/comments/1avlywv/the_reddit_media_metadata_store/)
