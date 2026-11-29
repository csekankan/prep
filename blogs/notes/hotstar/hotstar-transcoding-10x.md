# Innovations in high-quality transcoding at Disney+ Hotstar — Explained

> **Source:** [Innovations in high-quality transcoding: Hotstar’s tale of 10x scale up](https://blog.hotstar.com/innovations-in-high-quality-transcoding-hotstars-tale-of-10x-scale-up-b531f5170d5c) · Disney+ Hotstar · Jun 19, 2023
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** The source was provided as a local cached copy of the Medium article text. Figures (Fig 1–6) were not captured; diagrams below are reconstructed from the text only. No additional web sources were accessed.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Disney+ Hotstar frames transcoding as a “fundamental pillar” of OTT video quality and the watch experience. Their Video Center of Excellence focuses on delivering high quality at reasonable cost, while ingesting large amounts of content daily: “hundreds to a few hundred hours”, including “several tens of hours of 4K content”.

📄 From the source: Their operational goal for the transcoding pipeline is not just quality. It is also:
- Deliver content to the platform **in less time** (better turnaround time, TAT).
- Do it at **optimal quality**.
- Preserve a **point of recovery** (so a failure doesn’t always force a full restart).

📄 From the source: 4K (especially long movies) is the scaling stressor. They cite very large per-title requirements:
- Memory can reach **70–100 GB**.
- CPU can reach **36–48 vCPUs**.
- Source bitrates can be **up to 1 Gbps**.
- Despite those resources, transcoding can still take **10–15× the film’s length** to produce OTT-ready renditions.

📄 From the source: They consider two broad ways to address this.

📄 From the source: **Option 1 — Vertical scaling (more threads and memory)**, but it’s “bad for quality” and has “no option to resume”.
- Increasing thread-level parallelism can reduce quality because parallelism limits **references for predictions during compression** (the encoder can’t use as much cross-frame context when work is split).
- It also doesn’t create a recovery point. If the run fails, you restart from the beginning.

📄 From the source: **Option 2 — Horizontal scaling (chunked encoding + optimal threading + stitching later)**.
- Split the content into **20–40 s** segments (“chunks”).
- Process chunks in parallel to reduce TAT.
- If one chunk fails, retry only that chunk (a recovery point), instead of restarting the whole title.

📄 From the source: They adopted chunked encoding with a **constant chunk length** so they can “predict SLAs better”.

📄 From the source: Chunking is not “free”. They had to study “quality trade-offs and rate control limitations” because chunk boundaries lose context of neighboring scenes.

📄 From the source: **Impact of chunked encoding**:
- Reduced TAT by **up to 2–4×** versus “full-length processing” (Fig 2).
- Enabled 4K transcoding for longer films “like Avengers” without resource constraints or multiple retries.
- They also limited the “maximum chunk nodes per content” to reflect real cluster capacity.

📄 From the source: After chunking, they still had to scale the pipeline in a “business-aware and resource-efficient” way.
- Their content mix varies: daily soaps arrive continuously and must be processed “within hours”, while premium and bulk content can arrive sporadically.
- Launching new markets requires **bulk processing** (“tens of thousands of contents”) to seed the catalog, where elasticity matters and overall SLAs can stretch “to weeks or months”.

📄 From the source: They highlight two bottlenecks/opportunities for scaling chunked encoding:
- **Storage and I/O optimization**: downloading whole files before encoding creates lag and consumes mountable network storage.
- **Compute scaling for consistent SLA**: the naive scheduler fills all “available chunk nodes” round-robin; but a 30-minute episode doesn’t need the same parallelism as a 2-hour movie to hit the publish SLA.

📄 From the source: **Storage & I/O optimization** (Fig 3, Fig 4, Fig 5).
- Initially (even with chunked encoding), they downloaded the **entire source file** to network storage and only then started chunk processing (Fig 3A).
- This was stable to build, but limits elastic scaling because it requires large mountable network storage and I/O per title.
- It also created delays for 4K before encoding could start. They mention “massive” sources and download delays “up to 1 TB”.

📄 From the source: They changed the pipeline to download **source chunk by chunk**, transcode it, then **delete that source chunk** immediately (Fig 3B).

📄 From the source: **Impact of storage/I/O optimization**:
- Reduced network storage and I/O read count by **up to 80%** (Fig 4).
- Enabled transcoding of about **4× more contents at a given time** than before.
- Reduced transcode time (TAT) as well (Fig 5), attributed to “huge I/O reduction”.
- Reduced cost: about **15%** “computing per content cost” savings, due to less network storage requirement and reduced TAT.
- The team notes that at scale they repeatedly hit network storage I/O bottlenecks; the optimization was a “massive win” for smoothly handling tens of thousands of titles during launches.

📄 From the source: **Duration-aware compute scaling for consistent SLA** (Fig 6).
- Disney+ Hotstar releases all of the day’s episodes “at once at a set time”.
- They care about **collective publishing** rather than some episodes appearing early.
- A shorter episode (example: **30 minutes**) should be assigned fewer compute nodes than a longer title (example: a **2 hours** movie).

📄 From the source: Instead of always using a fixed maximum number of nodes per content and distributing chunks round-robin, they define a **minimum number of chunks per node**. That means short content uses fewer nodes, saving money and freeing nodes to process more titles in parallel (Fig 6).

📄 From the source: **Impact of duration-aware scaling**:
- More consistent delivery for daily episodes and less manual effort.
- Higher usage of cheaper compute (example: **AWS spot instances**) for short titles.
- About **10–15%** computing cost savings.

📄 From the source: **Future plans**: extend these learnings beyond transcoding into broader ingestion steps such as “packaging, manifest generation, and final upload of URLs and packaged artifacts”.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| OTT | Over-the-top streaming, i.e. internet-delivered video services like Disney+ Hotstar. |
| Transcoding | Converting a source video into multiple output versions (“renditions”) suitable for streaming devices and networks. |
| Encoding | The compression step inside transcoding (turning raw frames into a compressed bitstream), where quality vs bitrate is decided. |
| Renditions | Multiple output encodes at different resolutions/bitrates (e.g., variants that an adaptive player can switch between). |
| 4K | Ultra HD video resolution; in this post it implies very large files and high compute/memory needs. |
| FHD | Full HD; used as a comparison point where chunking helps even more for 4K due to resource constraints. |
| Bitrate | Bits per second of video data; the post cites sources “up to 1 Gbps”, which drives resource requirements. |
| vCPU | Virtual CPU core unit in cloud environments; the post cites needing up to 36–48 vCPUs for heavy titles. |
| Turnaround time (TAT) | End-to-end time from start of processing a title to completion; the main metric improved by chunking and I/O optimization. |
| SLA | Service-level agreement, i.e. time targets (for publishing windows and delivery expectations) that the pipeline must meet. |
| Vertical scaling | Making a single job bigger (more threads, more memory on one machine/pod). |
| Thread-level parallelism | Running encode work in parallel threads within one encode job; can impact compression quality. |
| Prediction references | Prior frames and neighboring context that the encoder uses for inter-frame prediction; reduced when parallelism constrains context. |
| Horizontal scaling | Using more machines/pods to process independent pieces of work concurrently. |
| Chunked encoding | Splitting one title into short segments (20–40 s) and encoding segments in parallel, then stitching. |
| Chunk | A short segment of the full title that is encoded independently. |
| Chunk boundary | The join point between chunks where “neighboring scene” context can be lost. |
| Constant chunk length | Using fixed-duration chunks (e.g., always 20–40 s) so scheduling and SLA prediction is simpler. |
| Rate control | Encoder logic that decides how bits are spent over time; chunking can change how rate control behaves across boundaries. |
| Stitching | Combining independently encoded chunks back into a continuous output stream (and/or packaging them). |
| Point of recovery | A checkpoint-like property: if one chunk fails, you can retry only that chunk instead of restarting whole-title processing. |
| Resumption | Restarting a failed transcode from a recovery point rather than from the beginning. |
| Elastic scaling | Scaling capacity up/down with demand (e.g., bulk market launch ingestion vs daily baseline). |
| Mountable network storage | Shared storage mounted into compute nodes/pods; in this post, its capacity and I/O become the scaling bottleneck. |
| Network storage I/O | Reads/writes to shared storage over the network; the post cites repeated I/O bottlenecks at scale. |
| I/O read count | A proxy for storage load; the post reports up to 80% reduction after chunk-by-chunk download and deletion. |
| Download latency | Time spent fetching source content before encoding can begin; highlighted as a major issue for large 4K sources. |
| AWS | Amazon Web Services; cited as an example cloud environment for running chunked encoding on clusters. |
| Kubernetes pod | A schedulable unit of compute; the post references “pods” when discussing resource allocation per content. |
| Spot instances | Cheaper, interruptible cloud VMs; the post suggests short titles can use a higher percentage of spot capacity. |
| Round-robin distribution | Scheduling chunks across a fixed maximum node set in a rotating fashion, regardless of content duration. |
| Minimum chunks per node | A scheduling rule to prevent short titles from consuming too many nodes. |
| Bulk content processing | Large one-time ingestion events (e.g., “tens of thousands of contents” for new country launches). |
| Daily episodes publishing window | The operational constraint that episodes are released at a set time and should publish collectively. |
| Packaging | Post-encode step to wrap encoded streams into delivery formats; mentioned as a future area to extend optimizations. |
| Manifest generation | Creating playlist/manifest files for streaming delivery; mentioned as a future area to optimize. |
| Content ingestion | The end-to-end pipeline bringing content into the platform, from source acquisition through encode and packaging. |

## TL;DR (5 bullets max)

- **Chunked encoding (20–40 s chunks) cut transcode turnaround time (TAT) by up to 2–4×** and made long 4K titles feasible within practical resource limits.  
- **Downloading the source chunk-by-chunk and deleting chunks after encode reduced network storage + I/O by up to 80%**, enabling about **4× more simultaneous titles**.  
- **I/O optimization also reduced TAT and saved ~15% per-content compute cost**, largely by reducing storage pressure and waiting time.  
- **Duration-aware scheduling (minimum chunks per node) improved daily episode delivery consistency** and saved another **~10–15% compute cost** by avoiding over-allocation.  
- The core theme: **treat transcoding as a pipeline scaling problem** (compute + storage + scheduling), not just encoder parameter tuning.

## 1. Prerequisites — concepts you need first

### 1.1 Transcoding vs encoding (and what “renditions” really are)

**What it is:** Encoding is the compression step; transcoding is the full conversion pipeline (decode input, encode outputs, and usually produce multiple renditions). A “rendition” is one output variant.

**Why it matters here:** The blog is about scaling the transcoding pipeline, not only about codec knobs. The work touches scheduling, storage I/O, failure recovery, and producing many outputs.

**How it works (tiny example):**  
💭 Assumption / hypothetical: Imagine one 2-hour movie input. A transcoder might create renditions like “4K”, “FHD”, etc. Chunked encoding means each rendition can be produced by encoding segments independently, then stitching segment outputs into the full rendition.

### 1.2 Why more threads can hurt compression quality

**What it is:** Modern codecs compress better when they can reference nearby frames (inter-frame prediction). If you split work too aggressively, the encoder may use less cross-frame context or simplify decisions.

**Why it matters here:** The blog argues that “vertical scaling with more threads” can be “bad for quality” because parallelism limits “references for predictions during compression”.

**How it works (tiny example):**  
If an encoder can reference frames across a scene cut, it can decide where to spend bits. If you process separate parts independently, each part may allocate bits without seeing what comes next, producing slightly worse visual quality at the same bitrate.

### 1.3 Chunked encoding and the “point of recovery”

**What it is:** Chunked encoding splits a title into short segments (the blog uses **20–40 s**). Each chunk is encoded separately; failures are isolated to a chunk.

**Why it matters here:** A key non-functional requirement is resumption: if a job fails, you want to retry only the failed chunk, not restart a multi-hour workflow.

**How it works (tiny example with real source numbers):**  
📄 From the source: Chunk sizes are 20–40 s. A **2 hours** title contains 7200 seconds.  
- If chunk size is 20 s, that’s \(7200 / 20 = 360\) chunks.  
- If chunk size is 40 s, that’s \(7200 / 40 = 180\) chunks.  
If chunk #137 fails, only that chunk needs a retry, and the rest of the work remains valid.

### 1.4 Rate control, chunk boundaries, and lost context

**What it is:** Rate control is how an encoder decides “how many bits to spend” over time. Chunking can force decisions to reset at boundaries, and chunks lose “neighbor context” for scenes.

**Why it matters here:** The blog calls out “quality trade-offs and rate control limitations” when chunking because chunk boundaries lose context of neighboring scenes.

**How it works (tiny example):**  
💭 Assumption / hypothetical: A fast action scene often needs more bits than a static interview scene. If each chunk decides bit allocation without knowing the adjacent chunk’s complexity, the overall bits may be distributed less optimally, causing quality variance around boundaries.

### 1.5 Network storage I/O as the hidden bottleneck

**What it is:** Shared network storage lets many pods read the same content, but its throughput and mount capacity are finite. If many transcodes read large sources simultaneously, storage becomes the bottleneck.

**Why it matters here:** The blog states the biggest impediment to elastic scaling was “mountable network storage and I/O requirements at the content level” and that they repeatedly hit I/O bottlenecks when scaling.

**How it works (tiny example using blog facts):**  
📄 From the source: They sometimes downloaded “up to 1 TB” of 4K source before encoding could start. If many titles each require a full pre-download, you create long waiting time and huge concurrent storage load, even before compute does useful encoding work.

### 1.6 Kubernetes-style scheduling and “right-sizing” parallelism

**What it is:** A “pod” is a unit of scheduled compute. Allocating too many pods to one title can reduce throughput for the whole system (others wait), and can waste money.

**Why it matters here:** The blog’s duration-aware approach changes allocation: a **30 minutes** episode shouldn’t consume the same number of nodes as a **2 hours** movie if both must meet a publish time.

**How it works (tiny example with the blog’s Fig 6 numbers):**  
📄 From the source: One example has **24 chunks** and a “maximum nodes” cap of **16**. Round-robin scheduling can spread chunks across many nodes; a “minimum chunks per node” rule forces fewer nodes for short content, so other titles can run concurrently.

## 2. The problem

📄 From the source: Disney+ Hotstar’s transcoding pipeline must handle:
- **High daily ingestion volume**: “hundreds to a few hundred hours” per day, including “tens of hours” of 4K.
- **Time pressure**: daily episodes must be processed and available within hours.
- **Elasticity pressure**: new country launches require processing “tens of thousands” of titles, stretching end-to-end SLAs to “weeks or months”.
- **Quality pressure**: quality must not drop, especially for premium/4K content.

📄 From the source: The pre-change constraints for heavy titles are extreme:
- **70–100 GB** memory, **36–48 vCPUs**, source bitrate **up to 1 Gbps**.
- Even then, encode time can be **10–15×** the title length.

📄 From the source: The naive “make the job bigger” approach fails in two ways:
- **Quality risk**: thread-level parallelism can degrade compression quality.
- **Reliability risk**: failures force full restarts, wasting huge compute and time.

📄 From the source: The initial chunked approach unlocked parallelism but surfaced new system-level bottlenecks:
- Full pre-download of huge sources to shared storage created lag and blocked scaling.
- Scheduling chunks to maximum nodes for every title ignored business context (short episodes vs long movies) and could waste capacity and money.

## 3. The solution at a glance

```mermaid
flowchart TD
  U["Upstream ingestion (source file)"] --> D["Downloader"]
  D -->|"chunked read (20–40 s span)"| S["Source-chunk cache (temporary)"]
  S --> W["Chunk workers (encode pods)"]
  W -->|"encoded chunk outputs"| O["Chunk output store"]
  O --> J["Stitcher / joiner"]
  J --> R["Final renditions for OTT delivery"]

  subgraph SCH["Scheduler (business-aware)"]
    P1["Constant chunk length (predictable SLA)"]
    P2["Max nodes per content (cap)"]
    P3["Min chunks per node (duration-aware scaling)"]
  end
  SCH -.-> D
  SCH -.-> W
  W -->|"delete source chunk after encode"| S
```

One paragraph explanation: 📄 From the source, the core redesign is to **horizontally scale transcoding** by splitting each title into **20–40 s chunks**, encoding those chunks in parallel, then stitching the result. They then remove the biggest scaling blocker by **downloading source data chunk-by-chunk and deleting it after encoding**, cutting network storage and I/O. Finally, they optimize cluster-wide throughput and cost by **allocating compute based on content duration** (minimum chunks per node), instead of always spreading work across the maximum nodes.

## 4. How it works — step by step

### Running example (concrete and aligned to the post)

📄 From the source: Consider two titles arriving the same day:
- A **30 minutes** daily episode that must be ready for a fixed publish time.
- A **2 hours** movie (possibly 4K), where raw requirements can reach **70–100 GB** RAM and **36–48 vCPUs**, and overall processing might be **10–15×** the movie length without optimizations.

📄 From the source: The pipeline uses **constant chunk length** in the **20–40 s** range.

### End-to-end flow (numbered)

1. **Chunk planning**: The scheduler chooses a constant chunk length (20–40 s) and produces a chunk list (start/end times).
2. **Business-aware allocation**: The scheduler allocates a limited number of encode pods based on title duration (min chunks per node) and cluster limits (max nodes per content).
3. **Chunk-by-chunk download**: For each chunk, the downloader fetches only the needed slice of the source into temporary storage.
4. **Parallel chunk encode**: Encode pods transcode chunks in parallel using “optimal threading” (not simply “more threads”).
5. **Immediate cleanup**: After a chunk is encoded, the source chunk is removed from temporary storage (resource optimization).
6. **Retry on failure**: If a chunk fails, only that chunk is retried (point of recovery).
7. **Stitching**: Encoded chunk outputs are stitched back into the full rendition(s).
8. **Publish**: The renditions proceed through the rest of ingestion (future plans mention packaging, manifest generation, final upload).

### Sequence diagram (conceptual)

```mermaid
sequenceDiagram
  participant Ingest as Ingestor
  participant Sched as Scheduler
  participant Down as Downloader
  participant Pod as EncodePod
  participant Store as OutputStore
  participant Join as Stitcher

  Ingest->>Sched: New title arrives, duration known
  Sched->>Sched: Pick constant chunk length, build chunk list
  Sched->>Sched: Allocate pods using min chunks per node
  loop For each chunk
    Sched->>Down: Request source bytes for chunk
    Down->>Pod: Provide source chunk to encode
    Pod->>Store: Write encoded chunk output
    Pod->>Down: Release and delete source chunk
  end
  Store->>Join: Provide chunk outputs
  Join->>Ingest: Emit stitched rendition(s)
```

## 5. Deep dive — internals

### 5.1 Chunking strategy (constant length) vs quality trade-offs

In simple terms: chunking makes transcoding parallel and resumable, but chunk boundaries can reduce quality because the encoder loses neighboring context.

📄 From the source: Disney+ Hotstar chose **constant chunk length** to better predict SLAs. They also studied “quality trade-offs and rate control limitations” due to lost context at boundaries.

**What constant chunk length buys you (operationally):**
- Predictable number of chunks per title from duration.
- Predictable scheduling envelopes (how many pods to allocate).
- Easier capacity planning for bulk ingestion.

**What it costs you (quality and complexity):**
- Boundary effects: each chunk is encoded “as if it starts fresh”.
- You must stitch outputs reliably.

**Worked example using only source numbers (derived):**  
📄 From the source: chunk size 20–40 s. A 2-hour title has 180–360 chunks (as shown in §1.3).  
If you allocate more parallelism, you reduce TAT but increase pressure on storage I/O and stitching, and you may worsen boundary quality artifacts. The blog’s next optimizations are exactly about storage I/O and scheduling, not about pushing parallelism to the max.

### 5.2 Orchestration model: “many small jobs” instead of “one big job”

In simple terms: the system turns one giant transcode into a workflow of small chunk tasks, which can be retried independently.

📄 From the source: A core goal is to “have a point of recovery” so a failure doesn’t restart from the beginning.

An implementation-minded way to think about it is a DAG (directed acyclic graph) of tasks:

```mermaid
flowchart LR
  A["Plan chunks (20–40 s)"] --> B["For each chunk, download source bytes"]
  B --> C["Encode chunk (parallel)"]
  C --> D["Persist encoded chunk output"]
  D --> E["Stitch chunks"]
  E --> F["Finalize renditions"]
```

🧠 Engineering knowledge: This “split into independent tasks” pattern improves reliability because failures are contained. It also improves cluster utilization because small tasks can be scheduled opportunistically on available capacity.

### 5.3 Storage & I/O optimization: avoiding full pre-download

In simple terms: instead of downloading a full source file to shared storage first, download only the piece you’re about to encode, then delete it right after.

📄 From the source: Initially they downloaded the whole file first (Fig 3A), which introduced lag and required large mountable network storage, especially for 4K. They note downloads “up to 1 TB”.

📄 From the source: They changed the pipeline to download “source data chunk by chunk”, transcode, then “remove the source chunk” (Fig 3B).

**Recreated Fig 3 (from text):**

```mermaid
flowchart TD
  subgraph Old["Fig 3A: Before (full source download first)"]
    S1["Source file"] -->|"download entire file"| NS1["Network storage (full copy)"]
    NS1 -->|"read chunk 1"| E1["Encode chunk 1"]
    NS1 -->|"read chunk 2"| E2["Encode chunk 2"]
    NS1 -->|"read chunk N"| EN["Encode chunk N"]
  end

  subgraph New["Fig 3B: After (download per chunk, delete immediately)"]
    S2["Source file"] -->|"download chunk i"| NS2["Network storage (temporary chunk)"]
    NS2 -->|"read chunk i"| Ei["Encode chunk i"]
    Ei -->|"delete source chunk i"| NS2
  end
```

📄 From the source: The impact is large:
- Up to **80%** reduction in network storage + I/O read count (Fig 4).
- About **4×** more simultaneous titles.

🧠 Engineering knowledge: This is a classic shift from **“bulk staging”** to **“streaming/just-in-time”** consumption. It reduces peak storage footprint and smooths I/O.

### 5.4 Why I/O savings also reduce compute time (TAT)

In simple terms: if encoders spend less time waiting for bytes from network storage, they finish sooner.

📄 From the source: Fig 5 shows TAT reduction from resource optimization, attributed to “huge I/O reduction”.

**Recreated Fig 5 idea (qualitative, since no exact TAT values are provided):**

| Setup | What changes | Expected TAT effect (from the post) |
|---|---|---|
| Without resource optimization | Full source download first, more shared storage traffic | Higher TAT due to download lag + I/O bottlenecks |
| With resource optimization | Chunk-by-chunk download, delete immediately, lower I/O | Lower TAT and smoother scaling |

🧠 Engineering knowledge: In throughput systems, compute is often “ready”, but stalled behind storage I/O. Reducing I/O contention can reduce both queueing delay (waiting for storage) and per-task runtime (fewer stalls).

### 5.5 Scheduling: cap max nodes, then right-size by duration

In simple terms: don’t give every title the maximum parallelism. Use enough pods to meet the publish window while leaving capacity for other titles.

📄 From the source: They “limited the maximum chunk nodes per content” for practical cluster availability. Later they realized the naive round-robin approach tries to “fill all available chunk nodes”, which is not cost-efficient for short titles.

📄 From the source: Duration-aware scaling uses a “minimum number of chunks per node” so short content uses fewer nodes.

**Recreated Fig 6 (from text):**

```mermaid
flowchart LR
  subgraph A["Fig 6A: Round-robin fills max nodes"]
    C24A["24 chunks"] --> N16A["Spread across up to 16 nodes"]
    N16A --> P1A["Many pods per short title"]
  end

  subgraph B["Fig 6B: Duration-aware with min chunks per node"]
    C24B["24 chunks"] --> NfewB["Use fewer nodes (min chunks per node)"]
    NfewB --> P1B["Fewer pods for short title"]
    P1B --> P2B["Freed capacity for other titles"]
  end
```

🧠 Engineering knowledge: This is “fair sharing” for pipelines with fixed publish deadlines. Over-allocating to one title may reduce system-wide throughput (others starve), even if that one title finishes a bit earlier than needed.

### 5.6 Reliability: retries and resumability at chunk granularity

In simple terms: chunking turns catastrophic failures into small, cheap failures.

📄 From the source: They wanted “a point of recovery” and explicitly mention resumption if a “single chunk fails”.

**Practical implications:**
- Retrying a chunk is cheaper than rerunning a multi-hour encode.
- Failures stop wasting “already completed” chunk work.
- Operationally, “manual effort” drops (the post calls out less manual effort after duration-aware scaling; chunk retries also reduce manual intervention in many real pipelines).

**Worked example (using the blog’s Fig 6 scale):**  
📄 From the source: Fig 6 uses an example with **24 chunks**. Suppose chunk 7 fails while the other chunks complete.

| Chunk set | Result after first pass | What the system does next |
|---|---|---|
| Chunks 1–6, 8–24 | Completed | Keep their outputs (no redo) |
| Chunk 7 | Failed | Retry chunk 7 only |
| Stitch step | Blocked until all chunks complete | Runs once chunk 7 succeeds |

```mermaid
flowchart TD
  A["Plan 24 chunks"] --> B["Encode chunks in parallel"]
  B --> C{"Any chunk failed?"}
  C -->|"no"| D["Stitch outputs and publish"]
  C -->|"yes"| E["Retry only failed chunk(s)"]
  E --> C
```

**Simple retry model (no extra numbers):**
- If one chunk fails, retry that chunk.
- If repeated failures occur, escalate the title for manual inspection (not described in the blog, but typical).

## 6. Scaling & performance math

📄 From the source: Baseline processing time can be **10–15×** the title length for OTT renditions.

**What chunking’s “2–4× TAT reduction” implies (derived from stated numbers):**
- A **2 hours** movie is 2 hours long.
- Baseline transcode time could be \(2 \times 10 = 20\) hours to \(2 \times 15 = 30\) hours.
- With chunked encoding improving TAT by **2–4×**, the new time would be roughly:
  - Best case: \(20 / 4 = 5\) hours
  - Worst case: \(30 / 2 = 15\) hours

📄 From the source: Heavy 4K titles can require **70–100 GB** RAM and **36–48 vCPUs**.

🧠 Engineering knowledge: When you parallelize chunk encoding, you move from “one huge machine” to “many medium machines”, but you may still have per-chunk memory needs, plus overhead for downloading, storing, and stitching. The real bottleneck shifts:
- Before: single-job runtime and failure restarts.
- After initial chunking: **shared network storage** becomes the limiter.
- After I/O optimization: scheduling policy becomes a key lever for cost and consistent SLA.

**Why “up to 80% I/O reduction” can produce a 4× capacity jump (qualitative):**
- 📄 From the source: They report both “up to 80%” storage/I/O read-count reduction and “around 4× more contents” concurrently.
- 🧠 Engineering knowledge: Capacity isn’t linear in I/O reduction because systems have multiple bottlenecks (storage throughput, mount limits, per-node network). Reducing I/O often reduces contention and queueing effects, which can unlock disproportionate throughput improvements.

**10× and 100× scale thought experiment (explicitly hypothetical):**
- 💭 Assumption / hypothetical: At 10× ingestion spikes (e.g., a launch event), if storage mounts and I/O remain “per-title full copy”, the system’s storage footprint and I/O demand scale roughly with the number of concurrent titles.
- With chunk-by-chunk download + immediate deletion, peak per-title storage can scale closer to “one or a few chunks per active worker”, making peak storage less sensitive to total title size and enabling larger fan-out without exploding mounts.

## 7. Design decisions & alternatives

| Choice in the blog | Why it’s attractive (per post) | Alternatives | Trade-offs |
|---|---|---|---|
| Horizontal scaling via chunked encoding | 📄 Up to 2–4× TAT reduction, enables 4K, adds recovery points | Keep full-length encoding but use bigger boxes (vertical scaling) | 📄 More threads can hurt quality, and no resumption on failure |
| Constant chunk length | 📄 Predict SLAs better | Content-adaptive chunking (e.g., align with scene changes) | Constant length is simpler for scheduling but can increase boundary issues |
| Chunk-by-chunk download + delete | 📄 Up to 80% I/O reduction and ~4× concurrency | Full pre-download; local disk caching; prefetching larger windows | Chunked download is more complex but reduces mounts and startup lag |
| Duration-aware pod allocation (min chunks per node) | 📄 Better publish consistency, 10–15% cost savings | Always spread across max nodes; prioritize by title importance | Right-sizing needs good duration metadata and publish-window logic |

🧠 Engineering knowledge: A subtle “alternative axis” is to treat transcoding as a multi-resource scheduling problem (CPU, memory, storage I/O), not just CPU. The blog’s wins come largely from attacking the non-CPU constraint (network storage).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Chunk encode fails | Non-zero exit / worker reports failure | Only that chunk missing, title incomplete | 📄 Retry the chunk (point of recovery) | Validate inputs, isolate bad sources, robust retry policies |
| Network storage I/O saturates | Rising queue times, slow reads, worker stalls | Increased TAT, missed publish windows | Reduce concurrency or shift workloads | 📄 Chunk-by-chunk download + delete (80% I/O reduction) |
| Full source download stalls for large 4K | Long “download before encode” time | Workers idle, large TAT | Retry download, throttle | 📄 Avoid full pre-download, fetch by chunk |
| Stitching fails | Stitcher job fails or output invalid | Chunks exist but can’t publish rendition | Re-run stitcher (chunks are already done) | Validate chunk output format consistency |
| Over-allocation to short titles | Many pods assigned, cluster contention | Other titles starve, inconsistent system throughput | Rebalance scheduling | 📄 Min chunks per node, duration-aware allocation |
| Spot interruption (cheaper instances) | Node lost event | Lost in-flight chunk work | Retry chunk on other node | Mixed fleet, checkpoint at chunk boundaries |

## 9. Critical evaluation

- **Strength: the post targets the real bottleneck, not just CPU.** The 80% storage/I/O reduction suggests they were I/O-bound at scale, so optimizing data movement produced outsized throughput gains.
- **Hidden cost: chunking complicates quality management.** The post acknowledges boundary context loss and rate control limitations but doesn’t state the exact mitigations (e.g., overlap, keyframe alignment, or post-stitch smoothing).
- **Constant chunk length is operationally clean, but not necessarily quality-optimal.** Content-adaptive segmentation can reduce boundary artifacts, but makes SLA prediction harder.
- **Stitching and downstream steps matter.** The post’s future plans (packaging, manifest, uploads) are a hint that optimizing transcoding alone can shift bottlenecks downstream.
- **Cost claims are plausible but scope-limited.** The post reports ~15% cost savings from I/O optimization and 10–15% from duration-aware scaling, but doesn’t detail whether those are averaged across a specific content mix or measured during peak launch events.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as: “We had a transcoding pipeline that was compute- and I/O-heavy, especially for 4K. Vertical scaling hurt quality and had poor failure recovery. We redesigned it as a chunk-parallel workflow, then eliminated the dominant scaling bottleneck (network storage) by streaming source chunks just-in-time, and finally right-sized scheduling by duration to meet publish SLAs at lower cost.”

### Follow-up questions (with model answers)

1) **Why does adding threads hurt quality in video encoding?**  
<details><summary>Answer</summary>
📄 From the source: more threads can limit “references for predictions during compression”.  
🧠 Engineering knowledge: inter-frame prediction needs cross-frame context; aggressive parallelism can constrain lookahead and reference usage, forcing less optimal compression decisions and reducing quality at the same bitrate.
</details>

2) **What new failure modes does chunked encoding introduce?**  
<details><summary>Answer</summary>
You introduce stitching correctness risks, boundary artifacts, and orchestration complexity. The upside is failures are localized to chunks and become cheaper to retry, which the source calls a “point of recovery”.
</details>

3) **Why did network storage become the scaling bottleneck after chunking?**  
<details><summary>Answer</summary>
Chunking increases parallel workers, which increases concurrent reads of source material. 📄 The source explicitly calls mountable network storage and I/O the biggest impediment, and mentions repeated I/O bottlenecks when scaling.
</details>

4) **How does “download chunk-by-chunk and delete” improve both throughput and cost?**  
<details><summary>Answer</summary>
📄 The source reports up to 80% less storage/I/O and ~4× more concurrent titles. Less staging reduces mount footprint and I/O contention, workers spend less time waiting, and you can scale out without paying for large shared storage per title. The post reports ~15% per-content compute cost savings as a result.
</details>

5) **Why allocate fewer nodes to short titles if you want them done quickly?**  
<details><summary>Answer</summary>
📄 The source says they publish episodes collectively at a set time. Finishing one episode “too early” doesn’t help if the batch must go live together. Right-sizing parallelism (min chunks per node) preserves capacity so the entire batch meets the SLA more consistently and reduces cost (10–15% savings reported).
</details>

6) **What metric suite would you monitor for this pipeline?**  
<details><summary>Answer</summary>
TAT distributions by content type (4K vs others), chunk failure/retry rate, storage I/O (throughput and read counts), queueing delay per stage (download, encode, stitch), and utilization/cost breakdown by instance type (including spot vs on-demand).
</details>

### Common mistakes

- Treating transcoding as purely a codec problem and ignoring storage I/O.
- Scaling per-title parallelism to the max without considering system-wide throughput.
- Adding chunking without a recovery model (idempotent chunk outputs, deterministic stitching).
- Reporting “speedups” without clarifying whether the bottleneck was CPU, I/O, or queueing.

## 11. Key insights & reusable patterns

- **Split big jobs into retryable units** (chunks) to get recovery points and parallelism.
- **Attack the real bottleneck**: once compute parallelism exists, shared storage I/O often becomes the limiter.
- **Stream inputs just-in-time** instead of staging full sources when elasticity matters.
- **Right-size resources to the SLA** (duration-aware allocation) rather than maximizing per-job speed.

## 12. Common misconceptions

- “More threads always means faster encoding.” (📄 The post calls out quality degradation risk, and it doesn’t address resumability.)
- “If chunking is faster, always use the maximum nodes per title.” (📄 The post explicitly optimizes away from this for cost and consistent delivery.)
- “Storage is cheap, so downloading full sources first is harmless.” (📄 The post attributes major scaling and TAT problems to mountable network storage and I/O.)

## 13. Revision cheat sheet

- **Problem**: 4K titles can need **70–100 GB RAM**, **36–48 vCPUs**, **up to 1 Gbps** bitrate and still take **10–15×** title length to transcode, plus failures forced restarts.
- **Core fix**: **chunked encoding** (20–40 s), parallel encode, stitch later.
- **Key system bottleneck**: shared **network storage + I/O**, especially with full pre-download (up to **1 TB** sources).
- **I/O fix**: download **per chunk**, encode, then delete → **up to 80%** storage/I/O reduction, **~4×** concurrency, **~15%** cost savings.
- **Scheduling fix**: duration-aware allocation (min chunks per node) → **~10–15%** cost savings and more consistent daily episode publishing.

## 14. Self-test questions

1) Why does the post say vertical scaling (more threads) can hurt quality?  
<details><summary>Answer</summary>
Because parallelism can limit “references for predictions during compression”, reducing the encoder’s ability to use cross-frame context effectively.
</details>

2) What are the two primary benefits of chunked encoding highlighted in the post?  
<details><summary>Answer</summary>
Faster TAT via parallel processing, and a “point of recovery” so a single chunk failure doesn’t force restarting the entire title.
</details>

3) Why is constant chunk length helpful operationally?  
<details><summary>Answer</summary>
📄 The post says it helps predict SLAs better, because chunk count and scheduling become more predictable.
</details>

4) What was the biggest impediment to elastic scaling according to the post?  
<details><summary>Answer</summary>
Mountable network storage capacity and I/O requirements at the content level.
</details>

5) What change produced the up to 80% reduction in storage/I/O read count?  
<details><summary>Answer</summary>
Downloading source data chunk-by-chunk, transcoding it, and deleting each source chunk immediately after encoding.
</details>

6) How does duration-aware scheduling differ from round-robin “fill max nodes”?  
<details><summary>Answer</summary>
It defines a minimum number of chunks per node so short content uses fewer nodes, improving system throughput and lowering cost while still meeting the publish window.
</details>

7) List the numeric impacts reported by the post.  
<details><summary>Answer</summary>
Up to 2–4× TAT reduction from chunking, up to 80% storage/I/O reduction from resource optimization, about 4× more concurrent contents, ~15% per-content compute cost savings from I/O optimization, and ~10–15% compute cost savings from duration-aware allocation.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + premise | Scaling high-quality transcoding to 10× levels | 📰 plain English intro; §2 |
| Mission statement | Best quality at reasonable cost; innovate beyond tuning | 📰; §11 |
| Daily ingestion volume | Hundreds to a few hundred hours daily, tens of hours 4K | 📰; §2 |
| Transcoding goals | Faster delivery, optimal quality, point of recovery | 📰; §2; §5.2; §5.6 |
| 4K resource needs | 70–100 GB RAM, 36–48 vCPUs, bitrate up to 1 Gbps | 📰; §2; §6; §13 |
| Baseline runtime | 10–15× film length | 📰; §2; §6 |
| Vertical scaling downside | More threads hurts quality, no resume | 📰; §1.2; §2; interview Q1 |
| Horizontal scaling option | Chunked encoding + stitching later | 📰; §3; §4; §5.2 |
| Chunk size | 20–40 s segments | 📰; §1.3; §4; §5.1 |
| Constant chunk length | Improves SLA predictability | 📰; §5.1; self-test Q3 |
| Fig 1 | Normal vs chunked encoding flow comparison | §3 architecture diagram; §5.2 (conceptual flow) |
| Quality trade-offs | Chunk boundaries lose neighboring context, rate control limits | 📰; §1.4; §5.1 |
| Fig 2 | TAT reduction for 1 hour content, more for 4K; up to 2–4× | 📰; §6 (math); TL;DR |
| “Max chunk nodes” cap | Limit parallel nodes per content for practical cluster availability | 📰; §5.5 |
| Business-aware scaling | Daily episodes vs sporadic premium vs bulk launch seeding | 📰; §2 |
| Storage/I/O optimization issue | Full download first adds lag and needs big network storage | 📰; §5.3; self-test Q4 |
| 4K download delay | Up to 1 TB sources cause significant pre-encode delay | 📰; §1.5; §5.3 |
| Fig 3 | Old full download vs new chunk-by-chunk download and delete | §5.3 diagram |
| Resource optimization method | Download chunk, transcode, remove chunk | 📰; §4 steps 3–5; §5.3 |
| Fig 4 impact | Up to 80% less storage/I/O reads; ~4× more concurrent content | 📰; TL;DR; §5.3; §6 |
| Fig 5 impact | TAT reduced due to I/O reduction | 📰; §5.4 |
| Cost reduction (I/O opt) | ~15% per-content compute cost savings | 📰; TL;DR; §5.3; §8; §13 |
| Daily episodes publish behavior | Episodes released at once at set time, prefer collective publishing | 📰; §2; §5.5 |
| Duration-aware allocation | 30-min vs 2-hr, fewer pods for short titles | 📰; §4 running example; §5.5 |
| Fig 6 | 24 chunks round-robin across max 16 nodes vs min chunks per node | §1.6; §5.5 diagram |
| Impact (duration-aware) | More consistent delivery, less manual effort, 10–15% cost savings | 📰; TL;DR; §5.5; interview Q5 |
| Future plans | Extend optimization to packaging, manifests, final upload | 📰; Keywords; §11 |
| Final summary sentence | Recap: 2–4× faster 4K, 80% storage cut, 4× capacity, 10–15% cost | 📰; TL;DR; §13; self-test Q7 |

## References

- 📄 From the source: [Innovations in high-quality transcoding: Hotstar’s tale of 10x scale up](https://blog.hotstar.com/innovations-in-high-quality-transcoding-hotstars-tale-of-10x-scale-up-b531f5170d5c)
