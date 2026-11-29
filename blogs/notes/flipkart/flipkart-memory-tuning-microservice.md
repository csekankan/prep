# Memory Tuning a High Throughput Microservice — Explained

> **Source:** [Memory Tuning a High Throughput Microservice](https://blog.flipkart.tech/memory-tuning-a-high-throughput-microservice-ed57b3e60997) · Flipkart Tech (Viswanath Kuchibhotla) · Jun 9, 2021
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** direct fetch was blocked (403), so the text was read in a browser from the live page; images/graphs not captured, diagrams recreated from text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Flipkart serves **over a billion recommendations every day**. Over time, they kept adding features to their recommendations system. After they had already done the “usual” performance work (profiling, fixing bottlenecks), they found a bigger architectural opportunity: **merge two tightly-coupled services into one**.

📄 From the source: The merge mattered because the two services were basically a single product split in two:
- **Service**: understands user intent (step 1 of recommendation serving). It mostly waits on other services, allocates mostly short-lived objects, and is **less sensitive** to GC pauses. It runs **Java 8**, **G1GC**, and **8 GB heap**.
- **Core**: builds the candidate pool (step 2) and ranks it (step 3). It spends most time ranking, with allocations that are both short-lived (candidate creation) and long-lived (ML models). It’s **extremely sensitive** to GC pauses: any **STW (Stop The World)** pause adds directly to end-to-end latency and steals CPU from ranking. It runs **Java 8**, **G1GC**, and **16 GB heap**.

📄 From the source: After removing the service hop and running a load test, the result was surprising: **peak performance was ~30% lower than expected**. Their telemetry graphs (RPS/QPS, 5xx, p50/p95) showed **sinusoidal** patterns, a classic “something periodic is stalling the process” smell. They suspected GC pauses occurring at a constant rate.

📄 From the source: They investigated with **JFR (Java Flight Recorder)** and **JVisualVM**. At first glance, GC allocations and pause times looked acceptable, but CPU went up significantly. They saw a **3x increase in Load Average** versus baseline.

📄 From the source: The key clue was not in the high-level telemetry dashboards but in the **GC logs**: there was a significant increase in the **concurrent time** of the collector. Thread dumps showed the application’s **top CPU consumers were GC threads**.

📄 From the source: Why would G1GC spend so much concurrent CPU? Their domain (personalization + online ranking) requires many ML models in memory:
- Models have **millions of features**.
- Including experimental “weblab” models, **10+ models are active** in process memory at a time.
- To keep ranking fast, **all models are loaded in the JVM heap as a `HashMap`**.
- These models contribute **100s of millions of long-lived objects** and can occupy **up to 60% of the heap**.

📄 From the source: This breaks the assumptions generational collectors rely on (“most objects die young”). G1GC starts the **initial mark** phase when **45% of the heap is occupied** (default). In their merged service, the heap is *always* heavily occupied with live model objects. Meanwhile, new request allocations keep arriving. So G1 must spend a lot of CPU in **concurrent marking** to stay ahead and meet pause-time goals. Result: **high CPU** (spent in the GC) and **frequent pauses** (hurting latency and throughput).

📄 From the source: To fix the higher core utilization after unification, they had two choices:
1) **Move the models out of heap**, so the GC is no longer forced to traverse a huge live set.
2) **Tweak GC settings** as a workaround.

📄 From the source: They chose option (1) because it scales better: they want the ability to load more models later without being limited by heap size.

📄 From the source: They explain Java memory as three buckets:
- **Heap memory** (GC-managed): where normal Java objects live.
- **Reserved off-heap memory by the JVM runtime** (not GC-managed): runtime allocations like **metaspace** and **symbol cache**.
- **Reserved off-heap native memory** (not GC-managed): memory allocated “unsafe” (native) under the same process, but outside the GC’s domain. This is what they used for models.

📄 From the source: Off-heap memory stores data as bytes. That means extra **serialization/deserialization** overhead. For a high-throughput user-path service, they were worried about:
- extra CPU to retrieve records
- time to deserialize objects

📄 From the source: They microbenchmarked options using **JMH**:
- Baseline: `HashMap` (`loopGets`)
- Option 1: **Chronicle Map** by OpenHFT (`loopGetsChronicle`)
- Option 2: custom `ByteBuffer` with **FST** serialization (`loopGetsCustomBHM`)

📄 From the source: Benchmark definition and results interpretation:
- One “operation (op)” is **10,000 (N) sequential gets**.
- Throughput (“thrpt”) is the number of parallel ops per **ms**.
- Average time (“avgt”) is time taken per op in **ms**.

📄 From the source: Chronicle Map was the best off-the-shelf off-heap option, but it still cost performance vs on-heap `HashMap`:
- average time increased from **7 ms** to **21 ms**
- parallel calls handled reduced from **2** to **0.66** (at the same CPU usage)

📄 From the source: They accepted the hit because:
- GC CPU would drop enough to offset the extra per-get CPU
- latency was still acceptable, and they could keep a small in-heap `HashMap` for hot/high hit-rate features to reduce tail latency

📄 From the source: They migrated all models to off-heap with Chronicle Map. Initial analysis showed **~150 million long-lived objects** were removed from the GC consideration set. That directly reduced time spent in concurrent marking and CPU usage; after the change, the top CPU consumers were no longer GC threads.

📄 From the source: Comparing GC logs for the same uptime:
- **25% reduction** in pause time
- **98% reduction** in concurrent time

📄 From the source: In a real-world scale test:
- throughput increased by **~40%**
- latency deviation fell from **300ms** to **10ms**

📄 From the source: They weren’t done. During a soak test, application servers started crashing unexpectedly after **a few days** of uptime. Right before the crash they repeatedly saw:

```text
libgomp: Thread creation failed: Resource temporarily unavailable
libgomp: Thread creation failed: Resource temporarily unavailable
*** Error in `/usr/lib/jvm/jdk-8-oracle-x64/jre/bin/java’: free(): corrupted unsorted chunks: 0x00007fefe71bd750 ***
```

📄 From the source: This introduced problem 2: a **native memory leak**. `libgomp` is a native library used in **JNI** calls for ranking. The initial suspicion was a thread limit due to **cgroup** constraints (they’d seen services killed for that before). But kernel logs for cgroup limit breach were missing.

📄 From the source: System metrics revealed the real issue: **the host ran out of memory**, and new threads couldn’t be created. But the Java process didn’t show a heap OOM. That meant memory was leaking **outside heap** (sockets, metaspace, other native allocations).

📄 From the source: They used **NMT (Native Memory Tracking)** to break down native memory usage by module (Heap, Class, Thread, Code, Compiler, Symbol, etc). They recorded a baseline per module at server start and periodically sampled the growth. The standout was **Symbol** memory: it kept growing, and its growth rate correlated with **QPS** (lower off-hours, higher peak hours).

📄 From the source: Symbols are where **interned strings** live in Java. They weren’t using interned strings in application code and the GC clears them, so steady Symbol growth was surprising. It turned out their JVM version had a bug in **how G1GC clears strings**; strings leaked from managed memory into native memory over time until the host memory was exhausted.

📄 From the source: This was already fixed in another available JVM version, so they updated Java and resolved the leak. On a graph of two similarly-loaded hosts, the **updated Java** host (yellow line) stayed stable, while the control Java version (green line) kept growing.

📄 From the source: Their conclusions / lessons:
- If a user-path system has a performance issue, it’s often GC-related. Learn the nuances and build within GC bounds.
- Consider off-heap data structures for many long-lived objects (long-lived caches, etc).
- Java tooling/telemetry is strong; pick the right tool to debug.
- Eliminate issues in the most probable order: app code → libraries → JVM/OS (don’t assume JVM/OS is fine).
- Keep the JVM updated to the latest minor version.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Recommendations | A user-path service that returns personalized ranked content. |
| Microservice | The deployable unit they merged, “Service” + “Core” into one process. |
| Throughput | Requests served per time (their graphs show RPS/QPS). |
| RPS / QPS | Requests/Queries per second, used to correlate load with GC and memory behavior. |
| Tail latency | High-percentile latency (e.g. p95) that users feel, often dominated by pauses/outliers. |
| p50 / p95 | Median vs 95th percentile latency series shown in the blog’s graphs. |
| Load Average | A host metric that increased **3x** after unifying services. |
| JVM | The Java Virtual Machine that manages heap and runs the Java 8 process. |
| Java 8 | The runtime used for both services in the blog. |
| Heap | GC-managed memory where normal Java objects live. |
| Young generation | Heap region(s) optimized for short-lived objects (“most objects die young”). |
| Old generation | Heap region(s) where long-lived objects are promoted and tend to stay. |
| Generational GC | The GC idea that young objects are collected frequently, old objects less often. |
| G1GC | The garbage collector used, designed for predictable pauses via region-based collection. |
| STW (Stop The World) | A pause where application threads stop, directly adding latency. |
| GC pause time | Time spent in STW phases (visible as latency spikes and throughput dips). |
| GC concurrent time | Background GC work (marking, etc) that steals CPU from application threads. |
| Initial mark | A G1 phase that begins marking live objects; in the blog it starts at **45% heap occupancy**. |
| Concurrent marking | G1 phase that scans the live object graph concurrently with application threads. |
| Live set | The set of objects reachable (still “alive”); here it’s huge due to ML models. |
| `HashMap` | Their baseline in-heap structure holding models for fast lookups. |
| ML model | In-memory artifacts used for online ranking; **10+** can be active. |
| Feature | Model input dimension; the blog says models have **millions of features**. |
| Weblab model | Experimental model variants loaded alongside primary models. |
| Off-heap memory | Native memory allocations outside GC; used to store models as bytes. |
| Native memory | Non-heap memory that can leak without a Java heap OOM. |
| Metaspace | JVM runtime off-heap for class metadata; one of their “reserved off-heap” buckets. |
| Symbol cache / Symbol | JVM/native memory holding interned strings/symbols; the leaking module they found. |
| Interned string | A string stored in a global pool to deduplicate; its metadata lives in “Symbol”. |
| Serialization / deserialization | Converting objects to/from bytes when storing off-heap. |
| JMH | Java Microbenchmark Harness used for microbenchmarks (`loopGets*`). |
| Chronicle Map | OpenHFT off-heap key-value structure; their chosen implementation. |
| OpenHFT | The vendor/maintainer of Chronicle libraries (named in the source). |
| `ByteBuffer` | Byte container used for custom off-heap storage in their benchmark option 2. |
| FST | “fast java serialization”, used in their custom benchmark option 2. |
| Operation (op) | In their benchmark, **10,000 (N) sequential gets**. |
| JFR | Java Flight Recorder, used to profile runtime and GC behavior. |
| JVisualVM | JVM profiling tool they used to inspect allocations/GC. |
| Thread dump | Snapshot of threads/CPU; used to see GC threads on top. |
| Soak test | Long-running validation that surfaced the native memory leak after **a few days**. |
| `libgomp` | A native library used in JNI calls for ranking, appearing in crash logs. |
| JNI | Java Native Interface boundary where native code can allocate/free memory. |
| cgroup | Linux control groups; they suspected a thread limit at first. |
| Kernel logs | Used to confirm whether cgroup limits were breached. |
| NMT | Native Memory Tracking, used to attribute native memory growth by module. |
| Control host | The host running the old Java version (green line in the blog). |
| Minor JVM version | A “small” Java update level that nonetheless fixed a production leak. |

## TL;DR (5 bullets max)

- **Large long-lived live set + G1GC = high concurrent CPU**: with models occupying **up to 60%** of heap, G1’s marking work dominated CPU and caused periodic latency/throughput oscillations.
- **Moving ~150 million long-lived objects off-heap** reduced GC work dramatically: **98% reduction** in concurrent time and **~40% throughput** improvement in scale test.
- **Off-heap isn’t free**: microbenchmarks showed feature fetch time rose **7 ms → 21 ms** and parallel ops fell **2 → 0.66** (same CPU), but end-to-end improved due to less GC.
- **Native memory can kill you silently**: a JVM bug caused Symbol/native memory growth correlated with QPS, leading to crashes after **a few days** with no Java heap OOM.
- **Tooling matters**: JFR/JVisualVM + GC logs + thread dumps found CPU-rooted GC issues; NMT pinpointed the native leak; updating the JVM fixed it.

## 1. Prerequisites — concepts you need first

### JVM heap generations (young vs old) and why “long-lived” matters

🧠 Engineering knowledge: Most JVMs (including Java 8’s G1GC) use a **generational** view of the heap: new objects start “young” and, if they survive enough collections, become “old”. This works because many workloads allocate lots of short-lived objects per request, so collecting the young set is cheap and effective.

📄 From the source: Flipkart’s “Core” service keeps ML models in heap as a `HashMap`, contributing **100s of millions of long-lived objects** that can occupy **up to 60% of the heap**. On a **16 GB heap**, “up to 60%” means as much as **9.6 GB** is *already live* and must be traced during marking.

Why it matters here: if a huge fraction of the heap is always live, GC can’t quickly “find garbage” by scanning a mostly-dead young set. It must repeatedly traverse a large object graph (the models) just to prove those objects are still reachable.

Worked numbers (derived from the blog’s figures):

```text
Heap size (Core): 16 GB
Long-lived live set (models): up to 60% = 9.6 GB
Implication: even if request garbage is short-lived,
GC must continuously account for ~9.6 GB of live data.
```

### G1GC basics: regions, initial mark, and concurrent marking

🧠 Engineering knowledge: **G1GC** (Garbage-First GC) splits the heap into many regions and tries to meet a pause target by collecting a subset of regions each cycle. It also runs **marking** to determine what’s live (reachable) and what’s garbage.

📄 From the source: In their setup, G1 starts the **initial mark** when **45% of heap** is occupied (default). If the heap is “always occupied with many live objects” (models) and the service is constantly allocating request objects, then marking pressure becomes constant.

Why it matters here: G1’s marking is largely **concurrent**, meaning it runs alongside your application and can burn CPU. Even if STW pauses are “acceptable” on dashboards, concurrent CPU can still tank throughput by stealing cycles from ranking.

Worked numbers (direct + derived from the blog):

```text
Initial mark trigger: 45% occupancy
On 16 GB heap: 45% = 7.2 GB
If models alone can be up to 9.6 GB live,
then the heap is already above the 7.2 GB trigger most of the time.
```

### GC pauses vs tail latency (and why STW hits “p95” first)

🧠 Engineering knowledge: A **STW pause** stops all application threads. For a user-path service, a pause adds directly to the request’s wall-clock time. High percentiles (tail latency) are most sensitive because only a subset of requests experience the pause, creating outliers.

📄 From the source: They saw “sinusoidal latencies” and explicitly note that in Core, “Any STW GC pauses adds directly to the overall latency”. After off-heap migration they report “latency deviation fell from **300ms** to **10ms**.”

💭 Assumption / hypothetical (to turn the source numbers into a concrete picture): treat “latency deviation” as \(p95 - p50\) from their p95/p50 graph.

```text
Before:  p50 = 50ms, p95 = 350ms  => deviation = 300ms
After:   p50 = 50ms, p95 = 60ms   => deviation = 10ms
Key point: STW pauses mostly show up as tail spikes, not median shifts.
```

### Off-heap / native memory (and why it reduces GC work)

🧠 Engineering knowledge: “Off-heap” typically means storing data outside the Java object heap, in native memory. The GC doesn’t trace off-heap bytes, so moving long-lived structures off-heap reduces the **live set** the GC must traverse. The cost is you often store bytes, so you pay serialization/deserialization and may lose JVM-level object ergonomics.

📄 From the source: They moved models off-heap using Chronicle Map, removing **~150 million long-lived objects** from the GC consideration set. This is exactly the kind of change that can dramatically reduce marking time.

Worked example (what changes for GC):

```text
In-heap model store: GC must trace object graph for every model object.
Off-heap model store: GC traces only a smaller set of Java wrapper objects,
and the bulk model bytes are invisible to heap tracing.
Result they report: 98% reduction in GC concurrent time.
```

### Reading JMH microbench numbers (thrpt vs avgt)

🧠 Engineering knowledge: Microbenchmarks isolate one operation and measure it repeatedly. “Average time” (avgt) tells you latency per op; “throughput” (thrpt) tells you how many ops complete per unit time under parallel execution. Both matter: a slower per-op implementation can be acceptable if it reduces a bigger system bottleneck (like GC).

📄 From the source: Their op is **10,000 (N) sequential gets**. Moving off-heap increased average op time **7 ms → 21 ms** and reduced parallel ops **2 → 0.66** (same CPU). Those look bad in isolation, but overall throughput improved **~40%** in production-like testing due to less GC.

Worked numbers:

```text
avgt: 7 ms -> 21 ms  (3x slower microbench fetch)
thrpt: 2 -> 0.66     (~3x fewer parallel ops per ms)
Lesson: microbench regressions can be acceptable when they remove systemic GC CPU.
```

### Native Memory Tracking (NMT): finding leaks outside heap

🧠 Engineering knowledge: Heap dashboards won’t catch leaks in **native** memory. **NMT** attributes native allocations to JVM subsystems (Class, Thread, Code, Compiler, Symbol, etc). If the host OOMs while heap looks fine, NMT can reveal the growing bucket.

📄 From the source: They recorded baseline module usage at start, then periodic increments. Symbol grew steadily with a rate correlated with QPS, and a JVM bug in G1 string clearing caused strings to leak to native memory until the host ran out of memory.

Tiny “how you’d use it” sketch (illustrative, not the blog’s exact output):

```text
Step 1: record NMT summary at t=0 (server start)
Step 2: record again every N minutes
Step 3: diff per module; look for one that grows with QPS
Finding in blog: Symbol grows monotonically; other modules are stable-ish
```

## 2. The problem

- **Context & requirements**
  - 📄 From the source: Flipkart’s recommendations system must serve **over a billion recommendations per day**.
  - 📄 From the source: Core ranking is CPU- and latency-sensitive (online ranking, feature transforms/lookups/scoring).
  - 📄 From the source: Models are kept resident in memory for speed; **10+ models** may be active; models have **millions of features**.

- **Previous architecture**
  - 📄 From the source: Two Java 8 services:
    - Service: intent understanding, **G1GC**, **8 GB heap**, mostly short-lived garbage.
    - Core: candidate + ranking, **G1GC**, **16 GB heap**, mix of short- and long-lived objects, extremely pause-sensitive.

- **What changed**
  - 📄 From the source: They merged the two services to reduce resource waste in transport/hops and improve utilization. (They also state the merged recommendations can handle **3x more content on 20% less hardware** overall.)

- **What broke**
  - 📄 From the source: Load test after merge: **peak performance ~30% lower than expected**, with sinusoidal latency/QPS patterns and increased CPU (including **3x Load Average**).
  - 📄 From the source: Later, soak test revealed a native memory leak causing crashes after **a few days**.

## 3. The solution at a glance

```mermaid
flowchart LR
  C["Client"] --> S["Service (intent)\nJava 8, G1GC, 8 GB heap"]
  S -->|"service hop"| K["Core (candidate + ranking)\nJava 8, G1GC, 16 GB heap"]

  subgraph After["After: unified process"]
    U["Unified Recommendations\nJava 8, G1GC"]
    U --> M["Model store (off-heap)\nChronicle Map"]
    U --> J["JNI ranking libs\n(libgomp)"]
  end

  C --> U
```

📄 From the source: They addressed two distinct issues introduced or surfaced during/after the merge:
- **GC/CPU regression**: reduce the heap live set by moving model data off-heap (Chronicle Map), lowering G1 concurrent marking time and CPU.
- **Native memory leak**: use NMT to pinpoint runaway Symbol/native memory growth caused by a JVM bug, then fix by upgrading the JVM version.

## 4. How it works — step by step

Running example: a user opens the app and requests recommendations for “running shoes”. The unified service must (a) interpret intent, (b) build candidates, (c) score/rank candidates, and return a ranked list under tight latency.

### Request flow (numbered)

1. **Intent stage** (previously “Service”)
   - Parse request, identify intent (“running shoes”), fan out to supporting services, and gather signals.
   - 📄 From the source: this stage mostly waits on other services, producing mostly short-lived garbage.

2. **Candidate generation** (previously “Core”)
   - Create a content pool that fits the intent (product/store candidates).
   - Allocate short-lived objects (candidate objects, intermediate lists/maps).

3. **Model feature fetch**
   - Fetch model feature weights/structures needed for scoring.
   - 📄 From the source: before tuning, these models lived in-heap as `HashMap` objects; after tuning, they live off-heap via Chronicle Map.

4. **Ranking / scoring**
   - Perform feature transformations/lookups/scoring.
   - 📄 From the source: JNI native libs are used for ranking, including `libgomp`.

5. **Return response**
   - Send ranked list to the client.

### Where GC and native memory show up in that flow

```mermaid
sequenceDiagram
  participant C as Client
  participant U as UnifiedSvc (Java 8, G1GC)
  participant O as OffHeapModels (Chronicle Map)
  participant G as G1GC
  participant N as NativeLib (JNI/libgomp)

  C->>U: GetRecommendations(intent=running shoes)
  U->>O: Get model features (bytes, then deserialize)
  O-->>U: Feature payload
  U->>N: Score candidates (JNI call)
  N-->>U: Scores
  U-->>C: Ranked recommendations

  Note over U,G: With many long-lived in-heap model objects,\nG1 concurrent marking steals CPU and STW pauses add tail latency.
  Note over U,O: After migration, model bytes live off-heap,\nshrinking heap live set and reducing GC concurrent time.
```

## 5. Deep dive — internals

### Why the merged service made G1GC work harder

In simple terms: when **too much of your heap is always “alive”**, G1 spends a lot of CPU constantly proving it’s alive, even if your per-request garbage is normal.

📄 From the source: Core was already holding long-lived model objects; after unification the combined process ran with model live set plus request allocations. They observed GC threads becoming top CPU consumers, and GC logs showing increased concurrent time.

Mechanically, what’s happening:
- 🧠 Engineering knowledge: Marking requires walking object graphs from roots (thread stacks, globals, static fields) to find reachable objects.
- 📄 From the source: With **100s of millions of long-lived objects** and up to **60% heap** occupied, the live graph is huge.
- 🧠 Engineering knowledge: Even if concurrent, that graph walk burns CPU and can increase pause frequency if the collector struggles to “keep up”.

Visual: how “live set size” pushes G1 into constant marking

```mermaid
flowchart TD
  A["16 GB heap (Core)"] --> B["Models occupy up to 60%\n= up to 9.6 GB live"]
  A --> C["G1 initial mark trigger\n45% = 7.2 GB"]
  B --> D["Heap usually above trigger\n=> frequent/continuous marking"]
  D --> E["Higher GC concurrent time\n=> GC threads consume CPU"]
  E --> F["Less CPU for ranking\n=> lower throughput + tail spikes"]
```

### Heap generations + G1 regions: what “most objects die young” assumes

In simple terms: generational GC is great when most allocations die quickly; it struggles when a big fraction of memory is long-lived and constantly reachable.

📄 From the source: They explicitly call out the “most objects die young” philosophy and that the merged service violates it due to the in-heap model store.

Concrete worked example using only source numbers (plus arithmetic):

| Quantity | Value |
|---|---:|
| Core heap size | **16 GB** |
| Long-lived live set fraction (models) | **up to 60%** |
| Long-lived live set size | **up to 9.6 GB** |
| G1 initial mark trigger | **45%** |
| Trigger size on 16 GB heap | **7.2 GB** |

Interpretation:
- The trigger (7.2 GB) is below the live set (up to 9.6 GB).
- That means G1 can start a marking cycle while the “old, long-lived” part already dominates occupancy.
- Even if the young gen is efficient, the collector still has to do heavy work for the long-lived regions.

### Off-heap model store: why it helped even though microbenchmarks got worse

In simple terms: they traded “slower model reads” for “much less GC work”, and the latter dominated overall throughput and tail latency.

📄 From the source: Off-heap means models are stored as bytes, adding serialization/deserialization overhead. Their JMH results quantify that hit, but production-like tests show net win.

Microbenchmark summary (directly from the source’s reported numbers):

| Implementation | avgt (ms/op) | thrpt (ops/ms) | Notes |
|---|---:|---:|---|
| In-heap `HashMap` | **7 ms** | **2** | Baseline (`loopGets`) |
| Off-heap Chronicle Map | **21 ms** | **0.66** | Best off-the-shelf (`loopGetsChronicle`) |

How this still wins end-to-end:
- 📄 From the source: Offloading models removed **~150 million** long-lived objects from heap.
- 📄 From the source: GC metrics improved: **25% reduction** in pause time and **98% reduction** in concurrent time.
- 📄 From the source: Scale test improved: **~40%** throughput increase; latency deviation **300ms → 10ms**.

Visual: data path difference (in-heap objects vs off-heap bytes)

```mermaid
flowchart LR
  subgraph Heap["Heap (GC-managed)"]
    H1["In-heap: HashMap -> objects -> fields"]
    H2["Short-lived request objects"]
    HN["Bigger heap live set\n=> more marking work"]
  end

  subgraph Native["Native/off-heap (not GC-managed)"]
    O1["Off-heap: Chronicle Map -> bytes"]
    ON["Bytes not traced by GC\n=> smaller heap live set"]
  end

  App["App threads (ranking)"] --> H1
  App --> H2
  App --> O1
  O1 -->|"deserialize"| App
  H1 -->|"direct object access"| App
```

### What “98% reduction in concurrent time” likely means operationally

In simple terms: most of the CPU that used to go to background GC work went back to ranking threads.

📄 From the source: They state “While there is a **25% reduction** in the pause time, there is a whopping **98% reduction** in the concurrent time!” and that after the change, top CPU consumers were no longer GC threads.

🧠 Engineering knowledge: Concurrent time reduction is often what you want in CPU-bound services:
- STW pause reduction helps tail latency.
- Concurrent reduction helps both throughput and median latency by freeing CPU consistently.

Worked “ratio only” view (no fabricated absolute numbers):

```text
Let concurrent time before = X
After 98% reduction => concurrent time after = 0.02 * X
So 50% of CPU in GC threads could plausibly drop to ~1%,
even if STW pause time only drops 25%.
```

💭 Assumption / hypothetical: The “50%” is just an illustration; the blog does not state the exact pre-change CPU split. The only exact claim is the **98% reduction** ratio.

### Native memory leak: why heap looked fine but hosts crashed

In simple terms: a process can run out of memory due to native allocations (outside heap) while the Java heap looks healthy, and the symptom can be “can’t create threads” instead of a Java OOM.

📄 From the source: After a few days, servers crashed while spawning a thread, with `libgomp: Thread creation failed: Resource temporarily unavailable` and a `free(): corrupted unsorted chunks` message. They suspected cgroup limits, but kernel logs didn’t confirm it.

How to reason about the symptom:
- 🧠 Engineering knowledge: Creating a thread needs native memory for the thread stack and kernel bookkeeping.
- 📄 From the source: They “ran out of memory on the host” so new threads could not be spawned.
- 📄 From the source: No Java heap OOM messages appeared, pushing suspicion to off-heap/native (sockets, metaspace, etc).

Visual: their investigative funnel (as described)

```mermaid
flowchart TD
  A["Crash: cannot spawn new thread\n(libgomp messages)"] --> B["Suspect cgroup thread limit"]
  B --> C["Check kernel logs for cgroup breach"]
  C -->|"missing"| D["Look at host memory usage"]
  D --> E["Host OOM without Java heap OOM"]
  E --> F["Use NMT to attribute native usage"]
  F --> G["Symbol module grows with QPS"]
  G --> H["JVM bug: G1 string clearing leaks\nmanaged -> native"]
  H --> I["Upgrade JVM version (fixed)"]
```

### NMT + “Symbol” growth: connecting QPS to a JVM bug

In simple terms: NMT let them see one specific native bucket (“Symbol”) growing in proportion to traffic, which narrowed the search from “everything native” to “strings/symbol handling.”

📄 From the source: They tracked per-module deltas over time. Symbol grew steadily; its growth rate correlated with QPS (lower off-hours, higher peak). They weren’t using interned strings in application code, so the growth was unexpected.

🧠 Engineering knowledge: This is the value of differential measurement:
- take a baseline at process start
- take periodic snapshots
- diff by subsystem
- correlate with load (QPS)

Tiny worked example (💭 illustrative numbers, but matches the blog’s “Symbol growth tracks QPS” mechanism):

| Time window | QPS | Symbol native memory delta |
|---|---:|---:|
| Off-hours | lower | grows slower |
| Peak hours | higher | grows faster |

What fixed it (blog’s exact claim):
- 📄 From the source: the JVM version had a bug “related to how G1GC clears strings”.
- 📄 From the source: updating to an available fixed JVM version resolved the leak, visible as stable memory usage on the updated host.

## 6. Scaling & performance math

### What the headline improvements imply (using only source numbers)

📄 From the source: “Recommendations can now handle **3x more content on 20% less hardware**.”

If we treat “hardware” as a proportional capacity budget:
- Content capacity multiplier: \(3x\)
- Hardware multiplier: \(0.8x\)
- Derived efficiency gain: \(3 / 0.8 = 3.75x\) content-per-hardware

📄 From the source: Scale test after off-heap migration:
- Throughput increased by **~40%** ⇒ \(T_{after} \approx 1.4 \cdot T_{before}\)
- Latency deviation **300ms → 10ms** ⇒ a **30x reduction** in deviation magnitude

### Where the real bottleneck moved

📄 From the source: Pre-change, GC threads were top CPU consumers and concurrent marking time dominated. Post-change, concurrent time dropped **98%**, returning CPU to ranking.

🧠 Engineering knowledge: This is a classic “CPU budget” reallocation:
- Before: CPU used for ranking + CPU used for GC marking + CPU used for service overhead.
- After: off-heap increased CPU per feature lookup (microbench says **7 ms → 21 ms** per 10k gets), but the GC CPU drop was larger, so net throughput rose.

### What happens at 10x / 100x scale (qualitative, with explicit assumptions)

💭 Assumption / hypothetical: model count grows beyond the blog’s “**10+ models** active” as the product expands.

- **10x more models**
  - In-heap: live set grows; marking cost and pause pressure rise nonlinearly as the graph grows, increasing the chance of throughput collapse.
  - Off-heap: heap live set stays smaller (wrappers + hot cache), but native memory usage grows; you must monitor native memory carefully.

- **100x more QPS**
  - Heap pressure from per-request allocations grows; G1 tuning and allocation rate become critical.
  - Native memory bugs become catastrophic faster (Symbol leak rate is correlated with QPS per the blog).

## 7. Design decisions & alternatives

### Why “move models off heap” beat “tweak G1GC settings”

📄 From the source: They explicitly chose moving models off heap so they can “load more models in future and not be limited by heap memory.”

Comparison (what you typically trade):

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Keep models in heap, tune G1 | No serialization layer; simplest code | Still large live set, high concurrent marking CPU; tuning can be fragile | Small/medium live set, stable model size |
| Move models off-heap (Chronicle Map) | Shrinks heap live set; big drop in concurrent marking (**98%**) | Serialization/deserialization overhead (microbench **7 ms → 21 ms**, **2 → 0.66**) | Huge long-lived object graphs; CPU lost to marking dominates |
| Hybrid: keep hot features in-heap + rest off-heap | Can recover some latency while keeping GC benefits | More complexity; cache coherence/invalidation issues | When access patterns are skewed (hot/cold features) |
| Switch GC algorithm | May reduce pauses or concurrent overhead | Migration risk; operational complexity; not the blog’s chosen path | When GC itself is the limiting factor and you can change runtime |

🧠 Engineering knowledge: The key is aligning the collector with your object lifetime distribution. If your “old” live set is enormous and stable, it can be more effective to reduce that live set than to endlessly tweak GC heuristics.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| High GC concurrent time (GC threads top CPU) | GC logs show higher concurrent time; thread dumps show GC threads on top | Throughput drop (their peak was **~30% lower**); tail latency oscillations | Reduce live set (off-heap), reduce allocation rate, or tune GC | Monitor GC logs, CPU by thread group, live set size |
| STW pauses causing tail spikes | p95 rises while p50 stable; latency oscillations | Directly adds to end-to-end latency | Reduce pause drivers (promotion, marking pressure), adjust pause targets | Track p95/p99 + GC pause histograms |
| Off-heap regression worse than expected | JMH indicates higher avgt/lower thrpt; production latency rises | Latency regression | Add in-heap hot cache, optimize serialization, adjust data layout | Benchmark with realistic access patterns |
| Native memory leak (Symbol growth) | NMT shows Symbol growing correlated with QPS | Host OOM; cannot create threads; crash after **a few days** | Upgrade JVM (fixed bug); restart hosts | Keep JVM on latest minor version; run NMT sampling in canaries |
| Misdiagnosing crash as cgroup thread limit | Kernel logs missing for cgroup breach | Time lost; repeated crashes | Confirm with host memory metrics + NMT | Standard runbook: check host memory, not just cgroups |
| JNI/native allocator corruption (`free(): corrupted unsorted chunks`) | Crash logs show allocator corruption | Hard crash; possible data loss for in-flight requests | Roll back, isolate native calls, upgrade native libs | Canary native lib updates; enable core dumps in staging |

Operational checklist (practical):
- 📄 From the source: Use the right telemetry tools: JFR, JVisualVM, GC logs, thread dumps, NMT.
- 📄 From the source: “Always keep JVM updated to the latest minor version.”
- 🧠 Engineering knowledge: Track **native RSS** and per-module NMT deltas alongside heap usage; alert on monotonic growth.

## 9. Critical evaluation

- **Strength**: Their approach targets the root cause: a huge live heap set forcing constant marking. The **98% concurrent time reduction** is consistent with a live-set shrink.
- **Strength**: They validated at multiple layers: microbench (JMH), scale test, and soak test with host-level metrics and NMT.
- **Risk / hidden cost**: Off-heap can move failure modes from “GC pain” to “native memory pain”. You need strict monitoring and safe lifecycle management of native allocations.
- **Risk**: Serialization overhead can become the next bottleneck if access patterns change (more model reads per request).
- **Improvement idea (🧠)**: Make model access more locality-friendly (batch gets, compress hot features, avoid repeated deserialize) to reduce the off-heap CPU tax.
- **Improvement idea (🧠)**: Add automated canaries that run NMT sampling and compare Symbol growth slopes across JVM versions.

## 10. Interview angle (Staff / Principal)

How to present this in an interview:
- Start with the symptom (**~30%** perf regression, sinusoidal p95/QPS), then show how you disproved “pause times look fine” by going deeper (GC logs + thread dumps).
- Explain the mechanism: huge long-lived live set (**up to 60% of 16 GB**, **100s of millions** objects) drives high G1 concurrent marking CPU.
- Justify the trade: accept microbench regression (**7 ms → 21 ms**, **2 → 0.66**) to reclaim GC CPU and improve end-to-end throughput (**~40%**).
- Close with reliability: native leak found via NMT, fixed by JVM update, and how you’d operationalize it.

Follow-up questions (with answers):

1) **Why can concurrent GC time hurt throughput even if STW pauses look fine?**
<details><summary>Answer</summary>
Concurrent GC work runs on CPU cores alongside application threads. If marking threads burn significant CPU, ranking threads get fewer cycles, so throughput drops even if pauses remain “acceptable”.
</details>

2) **Why did keeping models on-heap stress G1GC specifically?**
<details><summary>Answer</summary>
Because models create a huge, long-lived live set (up to 60% of heap). G1 must keep marking that live set as allocations continue, increasing concurrent time and possibly pause frequency. The blog states initial mark starts at 45% occupancy, which the live set exceeds on a 16 GB heap.
</details>

3) **What’s the core tradeoff when moving models off-heap?**
<details><summary>Answer</summary>
You shrink the heap live set (less GC work) but pay a CPU tax for serialization/deserialization and less direct object access. In the blog’s microbench, average op time went from 7 ms to 21 ms and parallel ops from 2 to 0.66.
</details>

4) **How would you validate this change beyond microbenchmarks?**
<details><summary>Answer</summary>
Run scale tests with realistic traffic to observe end-to-end throughput and tail latency, then soak tests to catch long-term regressions (like native leaks). The blog did both and found the Symbol leak only during soak.
</details>

5) **How can a native memory leak crash a Java service without a heap OOM?**
<details><summary>Answer</summary>
Native memory (RSS) can grow due to JVM subsystems or JNI libraries until the host is out of memory, preventing new thread creation. Heap may still look fine, so you need host metrics and NMT to attribute the growth.
</details>

6) **What monitoring would you add after moving large structures off-heap?**
<details><summary>Answer</summary>
Native RSS tracking, periodic NMT summaries with module deltas (especially Symbol/Class/Thread), GC logs (pause and concurrent time), and application-level p95/p99 latency correlated with QPS.
</details>

Common mistakes:
- Over-focusing on “pause time” and ignoring **concurrent time** and CPU attribution.
- Trusting heap metrics to represent total memory health.
- Treating microbench regressions as definitive without end-to-end validation.
- Not keeping the JVM updated (the leak was fixed in a newer JVM version).

## 11. Key insights & reusable patterns

- **Big live set ⇒ marking dominates**: if your heap is mostly live, GC becomes a CPU problem, not just a pause problem.
- **Optimize the bottleneck you actually have**: a 3x slower micro-op can be worthwhile if it removes a system-wide tax (here: GC concurrent CPU).
- **Native memory is part of the SLO**: once you use off-heap or JNI, you must monitor native usage and have leak runbooks.
- **Correlation is a debugging tool**: “Symbol growth rate correlates with QPS” is a high-signal clue.
- **Run soak tests**: some failures appear only after days (leaks).

## 12. Common misconceptions

- “If GC pauses are fine, GC isn’t the problem.” (Concurrent time can still be the bottleneck.)
- “Java OOM means heap OOM.” (Hosts can OOM from native memory growth with no heap OOM.)
- “Off-heap always improves performance.” (It can increase CPU latency per access; you win only if GC was dominating.)
- “If it’s a crash, it must be application code.” (JVM/runtime bugs and native library issues can be root cause.)

## 13. Revision cheat sheet

- **If p95 is sinusoidal and throughput dips periodically**: suspect pauses/periodic work like GC.
- **If CPU jumps after a merge**: check thread dumps; if GC threads are on top, inspect GC logs for concurrent time.
- **If long-lived objects dominate heap (e.g., up to 60%)**: reduce live set (off-heap, cache restructuring) rather than only tuning knobs.
- **If hosts OOM without heap OOM**: use NMT and break down native usage; look for one growing bucket (Symbol in this blog).
- **Keep JVM updated**: minor version changes can fix severe leaks.

## 14. Self-test questions

1) Why can a large long-lived live set increase G1GC concurrent time?
<details><summary>Answer</summary>
Marking must traverse the live object graph. If a large fraction of heap is always live (models), marking work is constant and expensive, so concurrent time rises and GC threads consume CPU.
</details>

2) The blog says initial mark starts at 45% occupancy. On a 16 GB heap, what is that threshold?
<details><summary>Answer</summary>
\(0.45 \times 16 \text{ GB} = 7.2 \text{ GB}\).
</details>

3) Why did moving models off-heap reduce GC concurrent time by 98%?
<details><summary>Answer</summary>
Because the GC no longer needs to trace ~150 million long-lived model objects in heap. The heap live set shrinks, so marking and related background work drops sharply.
</details>

4) What do the JMH numbers (7 ms → 21 ms, 2 → 0.66) tell you?
<details><summary>Answer</summary>
Off-heap lookup is slower and less parallelizable in the microbench (due to byte storage and deserialize). It’s a cost you accept only if it removes a bigger system bottleneck like GC CPU.
</details>

5) Why can “Thread creation failed” be a memory problem?
<details><summary>Answer</summary>
Threads require native memory for stacks and kernel structures. If the host is out of memory, thread creation fails even if heap has room.
</details>

6) How did NMT narrow down the native leak?
<details><summary>Answer</summary>
By attributing native memory growth to modules and revealing that the Symbol module grew steadily and correlated with QPS.
</details>

7) What was the actual fix for the leak in the blog?
<details><summary>Answer</summary>
Upgrading to a JVM version where the G1 string-clearing bug was already fixed.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | Flipkart serves **over a billion recommendations** daily | 📰 intro; §2 context |
| Performance initiative | Added features, then merged two services | 📰; §2 |
| Result headline | Handle **3x more content** on **20% less hardware** | 📰; §6 math |
| Two optimisations | Offload long-lived heap; fix native leak | 📰; §3 |
| Architecture breakdown | Intent → pool → ranking | 📰; §4 running example |
| Service details | Java 8, G1GC, **8 GB** heap; short-lived objects | 📰; §2; keywords |
| Core details | Java 8, G1GC, **16 GB** heap; pause-sensitive | 📰; §2; prerequisites |
| Merge motivation | Tightly coupled; remove hop | 📰; §3 diagram |
| Load test regression | Peak perf **~30% lower** | 📰; §8 |
| Sinusoidal graphs | Periodic pauses; suspect GC | 📰; §13 cheat sheet |
| Tools used (GC) | JFR + JVisualVM for GC issues | 📰; keywords; §8 ops |
| CPU increase | Significant CPU increase; **3x Load Average** | 📰; §2; keywords |
| Key clue | GC logs show more concurrent time; GC threads top CPU | 📰; §5.1 |
| ML model footprint | **10+ models**, **millions of features** | 📰; §2 prerequisites |
| Long-lived objects | **100s of millions**, up to **60% heap** | 📰; §1 + §5 |
| G1 default behavior | Initial mark at **45%** occupancy | 📰; §1; §14 Q2 |
| Fix options | Move off-heap vs tweak GC | 📰; §7 table |
| Java memory buckets | Heap vs JVM runtime off-heap vs native off-heap | 📰; §1 off-heap prerequisite |
| Off-heap tradeoff | Bytes + serialize/deserialize overhead | 📰; §5.3 |
| JMH setup | Baseline HashMap; Chronicle Map; ByteBuffer + FST | 📰; §1 JMH; §5.3 |
| JMH definition | op = **10,000** gets; thrpt per **ms**; avgt in **ms** | 📰; §1 JMH |
| JMH results | **7 ms → 21 ms**, **2 → 0.66** | 📰; §5.3; TL;DR |
| Deployment choice | Chronicle Map used; hot in-heap cache for high hit-rate features | 📰; §7 alternatives |
| Object count moved | **~150 million** objects removed from GC set | 📰; §1 off-heap; §5.3 |
| GC metrics deltas | **25%** pause reduction; **98%** concurrent reduction | 📰; §5.4 |
| Scale test outcome | Throughput **~40%** up; deviation **300ms → 10ms** | 📰; §6; TL;DR |
| Soak test crash | Crash after **a few days** | 📰; keywords; §8 |
| Crash logs | `libgomp` thread failure + `free()` corruption line | 📰; §5.6 |
| Native leak suspicion | Suspected cgroup thread limit; kernel logs missing | 📰; §5.6 |
| Host OOM | Host memory exhausted; no Java OOM | 📰; §5.6 |
| Tool used (native) | NMT breaks down Heap/Class/Thread/Code/Compiler/Symbol | 📰; §1 NMT; keywords |
| Symbol correlation | Symbol grows; growth rate correlates with QPS | 📰; §5.7 |
| Root cause | JVM bug in G1 string clearing leaks to native | 📰; §5.7 |
| Fix | Update JVM version; updated host stable vs control | 📰; §5.7; §8 table |
| Conclusion bullets | GC is often root; off-heap for long-lived; tooling; probable-order debugging; update JVM | 📰 conclusion; §11 patterns; §8 ops |
| Appendix list | Chronicle Map, FST, NMT, Flink bits/bytes, Hazelcast HD | References (as mentioned) |

## References

- 📄 From the source: Viswanath Kuchibhotla, Flipkart Tech — “Memory Tuning a High Throughput Microservice” (Jun 9, 2021).
- 📄 From the source (Appendix items, names as listed): Chronicle-Map · FST · Native Memory Tracking · “Apache Flink: Juggling with Bits and Bytes” · “Introduction to Hazelcast HD Memory”
