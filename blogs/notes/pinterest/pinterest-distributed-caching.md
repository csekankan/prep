# Improving Distributed Caching Performance and Efficiency at Pinterest — Explained

> **Source:** [Improving Distributed Caching Performance and Efficiency at Pinterest](https://medium.com/pinterest-engineering/improving-distributed-caching-performance-and-efficiency-at-pinterest-92484b5fe39b) · Pinterest Engineering · 2022-05-12
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** Full source text was available locally in `sources/cache/pinterest-distributed-caching.md`. The original post’s images were not captured; diagrams below were recreated from the article’s text descriptions.
> **Reading time:** ~60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Pinterest runs a very large distributed caching platform built on **memcached** and **mcrouter**. The cache tier reduces application latency and cloud cost, and supports strict availability targets.

📄 From the source: The scale:
- **5000+** memcached EC2 instances
- Peak **~180M requests/second**
- Peak **~220 GB/s** network throughput
- **~460 TB** active dataset across in-memory and on-disk cache storage
- **~70** cache clusters

📄 From the source: The core message is that at this scale you must optimize using disciplined measurement and safe production experimentation, and you must treat “caching performance” as a full-stack problem (hardware, Linux scheduling, networking, and TLS).

📄 From the source: Pinterest’s evaluation method has two complementary pieces:
- **Synthetic load** with `memtier_benchmark` to run repeatable, parameterized tests (varying clients/threads, read/write ratio, value sizes, and transport: plaintext vs TLS).
- **Shadow traffic** via mcrouter sidecars to mirror a percent of real production requests from a source cluster to a target (canary) cluster as dark traffic, so they can compare performance without risking the user-visible path.

📄 From the source: Their production optimizations discussed in the post fall into three buckets:
- **Cloud hardware selection**: matching instance families to cache workload “shapes.”
- **Compute efficiency**: reducing CPU scheduling jitter, especially for compute-bound clusters.
- **Networking performance**: handling EC2 NIC limits, connection storms, and TLS overhead.

📄 From the source: Hardware strategy:
- They categorize cache workloads by throughput (compute), data volume (memory and/or disk), bandwidth (network/compute), and latency requirements.
- They standardize on a small set of EC2 instance families:
  - **r5** for baseline caches (moderate throughput and volume)
  - **c5** for high-throughput/low-volume caches (avoid paying for unused memory)
  - **r5d** for high-volume caches with relaxed tail-latency needs (extstore on local NVMe SSD, but slower disks than i3)
  - **i3 / i3en** for massive-volume caches with relaxed latency needs (fast, large local disks for extstore)

📄 From the source: Storage strategy:
- Pinterest uses **extstore** (memcached’s SSD-backed storage tier) to expand capacity beyond DRAM, improving per-instance storage efficiency by up to “several orders of magnitude” for suitable workloads.
- On multi-disk instances (e.g., some i3en shapes), they use Linux software **RAID0** to stripe across disks:
  - Best case: ~2× throughput and ~2× effective disk response-time improvement
  - Tradeoff: roughly doubled MTTF (array fails if either disk fails)
  - Pinterest accepts this for caches because cache hosts are treated as “ephemeral cattle,” and their mcrouter topology control plane can handle instance loss.

📄 From the source: Compute strategy:
- About **half** of Pinterest’s cache workloads are compute-bound.
- They define compute efficiency as “additional request rate per percentage point increase in CPU usage, without increasing request latency.”
- A “one-line change” with large impact was running memcached with **SCHED_FIFO** real-time scheduling (via `chrt`):
  - Client-side P99 decreased **10%–40%**
  - Spurious P99/P999 spikes were eliminated
  - Steady-state CPU ceiling increased by **20%** without latency regressions
  - Fleet-wide memcached cost footprint dropped by **~10%**

📄 From the source: Networking + TLS strategy:
- EC2 has hard ceilings (PPS, bandwidth, connections) and “burst vs steady-state” bandwidth can be confusing, so Pinterest measures and monitors ENA allowance exhaustion via `ethtool`.
- Their mcrouter design creates massive fan-out:
  - mcrouter is the universal entry point
  - each mcrouter instance maintains a long-lived TCP connection pool to every memcached server
  - pool sizes are **8–72** per server (derived from core count)
  - this yields **tens of thousands** of connections per server host and **over a million** per cluster
- Pinterest implemented **TCP Fast Open (TFO)** in memcached, reducing average TCP connection durations of successive sessions by **~10%**, especially across Availability Zone boundaries.
- They improved burst connection availability by raising `net.core.somaxconn` and memcached’s `listen()` backlog, reducing `ECONNREFUSED` spikes during deploy-triggered reconnect storms.
- Pinterest runs **TLS for 100% of cache traffic** (sitewide policy). They implemented **TLS session resumption** in memcached, reducing fleet-wide connection timeout rates; this is upstreamed in memcached **1.6.3+**. They are also exploring **kTLS** for steady-state overhead reduction as an ongoing experimental effort.

📄 From the source: Future work includes kTLS evaluation, evaluating newer EC2 instance generations, adding in-flight compression, and building an end-to-end automated performance regression testing framework.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| memcached | The cache server Pinterest runs on dedicated EC2 hosts, serving key/value traffic at very high throughput. |
| mcrouter | A client-side routing proxy for the memcache protocol; Pinterest uses it for routing, connection pooling, and shadow traffic experiments. |
| cache-as-a-service | A centrally operated caching platform used by application teams for latency/cost reduction and availability targets. |
| cluster | One of ~70 distinct cache clusters, each serving some workload slice. |
| active dataset | ~460 TB of cached data stored across memory + extstore-backed disk. |
| synthetic load generation | Controlled benchmarking used to measure performance and detect regressions under max load. |
| `memtier_benchmark` | The synthetic load tool used for memcached (configurable concurrency, R/W mix, value sizes, plaintext vs TLS). |
| shadow traffic | Mirroring a percentage of real production traffic to an experiment target (“dark traffic”) to compare behavior safely. |
| sidecar | A per-host companion process; Pinterest runs mcrouter as a sidecar beside application processes. |
| workload shape | Pinterest’s breakdown of cache requirements along throughput, data volume, bandwidth, and latency constraints. |
| r5 / c5 / r5d / i3 / i3en | EC2 instance families Pinterest standardizes on for different cache workload profiles. |
| extstore | Memcached’s SSD-backed “secondary storage” tier used to expand capacity beyond DRAM. |
| NVMe SSD | Instance-local flash used by extstore for cheaper capacity than DRAM. |
| RAID0 | Disk striping across multiple disks to improve throughput/response time at the cost of higher failure probability. |
| MTTF | Mean time to failure; RAID0 reduces effective MTTF because any disk failure breaks the array. |
| compute-bound | A workload limited by CPU throughput; Pinterest estimates about half of their cache workloads are compute-bound. |
| compute efficiency | Pinterest’s metric: more requests served per CPU% increase without increasing latency. |
| SCHED_FIFO | Linux real-time scheduling policy used to reduce scheduling jitter for memcached worker threads. |
| `chrt` | Linux tool used to start memcached with SCHED_FIFO priority. |
| schedstat (`/proc`) | Kernel scheduling stats Pinterest uses to measure waiting-to-run time versus wall time. |
| tail latency | High-percentile latency (P99/P999) where scheduling jitter and bursts show up. |
| P99 / P999 | 99th/99.9th percentile latency; key reported improvements in the blog. |
| ENA | AWS Elastic Network Adapter; Pinterest monitors its counters to detect allowance exhaustion. |
| allowance exhaustion | Hitting EC2 resource ceilings (PPS/bandwidth/connections) visible via ENA/`ethtool`. |
| packets per second (PPS) | Packet throughput; often a limiting resource for cache request patterns. |
| connection pool | mcrouter maintains a fixed-size pool of long-lived TCP connections to every memcached server. |
| thundering herd | Many clients reconnecting simultaneously (e.g., during deploys), overwhelming server accept queues. |
| listen backlog | Server-side queueing capacity for incoming connections; too small yields `ECONNREFUSED` under bursts. |
| `net.core.somaxconn` | Linux sysctl bounding the listen backlog; Pinterest increases it to absorb reconnect bursts. |
| `ECONNREFUSED` | Connection refused error often caused by accept/backlog exhaustion during bursts. |
| TCP Fast Open (TFO) | TCP feature that allows early data during handshake for repeat connections, saving an RTT. |
| RTT | Round-trip time; TFO aims to remove one RTT from connection establishment. |
| TLS | Encryption of data in transit; Pinterest enables it for 100% of cache traffic. |
| TLS session resumption | Reuses cached session state to reduce handshake cost and timeouts under churn; upstreamed in memcached 1.6.3+. |
| kTLS | Kernel TLS offload for record-layer crypto; Pinterest explores it as an experimental optimization. |
| in-flight compression | Future work: compress data in transit to improve storage efficiency (trades CPU for bandwidth/storage). |

## TL;DR (5 bullets max)

- **Pinterest caches at extreme scale**: 5000+ EC2 instances, ~180M req/s, ~220 GB/s, ~460 TB dataset across ~70 clusters. 📄
- **They optimize via measurement + safe experimentation**: server/client metrics, `memtier_benchmark`, and mcrouter shadow traffic. 📄
- **Hardware is a cost-control policy**: r5 baseline, c5 compute-heavy, r5d/i3/i3en for extstore-backed big datasets, and RAID0 when it’s worth the failure tradeoff. 📄
- **Biggest reported win**: run memcached under **SCHED_FIFO** → client P99 down **10%–40%**, +20% CPU ceiling, and ~10% fleet-wide cost reduction. 📄
- **Networking + TLS matter at million-connection scale**: TFO reduced successive-session connection durations by ~10%, backlog tuning removed deploy storms, and TLS session resumption reduced timeouts (TLS is 100%). 📄

## 1. Prerequisites — concepts you need first

### Percentile latency and tail spikes (P99/P999)

**What it is:** Percentiles summarize a latency distribution. P99 is the value below which 99% of requests fall, i.e., the slowest 1% determine P99.  
**Why it matters here:** Pinterest’s optimizations (SCHED_FIFO, backlog tuning, session resumption) are mostly about reducing tail spikes and timeouts, not just improving averages. 📄  
**How it works (tiny example):** If 9900 requests take 1 ms and 100 requests take 50 ms, the average is ~1.5 ms but P99 is ~50 ms, which can violate a service SLO.

### Synthetic benchmarking vs production shadow traffic

**What it is:** Synthetic tests are controlled, repeatable workloads. Shadow traffic mirrors real production requests to a canary target.  
**Why it matters here:** Pinterest uses `memtier_benchmark` for repeatability and mcrouter shadow traffic for realism (real key skew, bursts, and tails). 📄  
**How it works (tiny example):** Uniform-random keys in a benchmark hide “hot key” behavior, but hot keys can saturate CPU/NIC queues and create tail latency in production.

### Workload shape: compute-bound vs capacity-bound vs network-bound

**What it is:** Systems bottleneck on CPU, memory/disk capacity, or networking.  
**Why it matters here:** Pinterest’s instance-family choices (r5 vs c5 vs i3en) only make sense if you know which resource is limiting. 📄  
**How it works (tiny example):** If CPU is the limiter (compute-bound) and memory is plentiful, moving to a compute-optimized family can reduce cost at the same throughput.

### Instance-local NVMe and RAID0 (speed vs failure probability)

**What it is:** Local NVMe SSD gives fast, cheap capacity. RAID0 stripes I/O across disks for higher throughput and lower response time.  
**Why it matters here:** extstore performance depends on local disk, and Pinterest explicitly accepts RAID0’s higher failure probability because caches are ephemeral. 📄  
**How it works (tiny example):** Two disks in RAID0 can serve more I/O in parallel than one disk, but either disk failing breaks the array.

### Linux scheduling jitter and SCHED_FIFO

**What it is:** Scheduling jitter is variability in when your runnable worker thread gets CPU time. SCHED_FIFO is a real-time scheduling policy that runs runnable RT threads ahead of normal work.  
**Why it matters here:** Pinterest runs memcached as a dedicated primary host workload; reducing jitter shows up as fewer P99/P999 spikes. 📄  
**How it works (tiny example):** A rare 3–5 ms “wait to run” can dominate P99 even if the median cache hit is sub-millisecond.

### TCP connect bursts, backlog, and `ECONNREFUSED`

**What it is:** New connections queue in kernel listen/accept backlogs before the process accepts them.  
**Why it matters here:** Deploys can trigger reconnect storms (thundering herds). If queues are too small, clients see `ECONNREFUSED` and retry storms. 📄  
**How it works (tiny example):** If 5000 clients connect simultaneously but backlog is 128, most attempts fail unless backlog is increased and clients back off.

### TLS handshake vs session resumption vs kTLS

**What it is:** TLS handshakes establish keys; session resumption reuses cached session state on reconnect; kTLS moves record-layer crypto into the kernel after handshake.  
**Why it matters here:** Pinterest encrypts 100% of cache traffic, so handshake churn and steady-state crypto overhead affect timeouts and tails. 📄  
**How it works (tiny example):** With resumption, reconnects avoid the full handshake cost and are less likely to time out under bursts.

## 2. The problem

### Context and requirements

- 📄 From the source: Pinterest caching fleet (at the time):
  - >5000 memcached instances
  - peak ~180 million requests/sec
  - peak ~220 GB/sec data transfer
  - ~460 TB total cached data across ~70 clusters
- 📄 From the source: Two main goals:
  - Improve performance (latency + throughput)
  - Improve efficiency/cost (fit more useful data; better $/hit)

### Previous architecture and why it broke

- 📄 From the source: With this scale, even small inefficiencies become huge costs (CPU, memory, network).
- 🧠 Engineering knowledge: Common failure modes at this scale:
  - connection churn amplifies handshake costs
  - slab inefficiency wastes large fractions of RAM
  - “hot” keys create load imbalance
  - disk-backed extensions (extstore) shift bottlenecks to I/O and tail latency if not carefully managed

### Why the new solution is necessary

- 📄 From the source: They needed a systematic methodology: shadow traffic + targeted systems improvements (hardware choices, extstore, kernel/network/TLS tuning).

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Host["Application host"]
    Svc["Service process"]
    R["mcrouter sidecar\n(routing + shadow traffic)"]
  end

  subgraph Cluster["Memcached cluster"]
    M1["memcached server 1\n(DRAM)"]
    M2["memcached server 2\n(DRAM)"]
    Mk["memcached server K\n(DRAM + extstore optional)"]
  end

  subgraph Disk["Instance-local disk (optional)"]
    NV["NVMe SSD\n(extstore files)\n(RAID0 sometimes)"]
  end

  Svc --> R
  R --> M1
  R --> M2
  R --> Mk
  Mk --- NV
```

📄 From the source: Pinterest improves cache performance and efficiency by combining (a) measurement + safe experimentation (synthetic + shadow traffic) with (b) a small set of high-leverage optimizations across hardware selection, compute scheduling, networking burst tolerance, and TLS connection efficiency.

## 4. How it works — step by step

### Running example (concrete)

💭 Assumption / hypothetical: `feed-renderer` runs on 2000 hosts. Each host runs an application process plus an mcrouter sidecar. A cache cluster has 500 memcached servers, and mcrouter keeps 16 long-lived TCP connections per server.

### 4.1 What a shadow traffic experiment looks like (Pinterest’s safe rollout primitive)

1. 📄 Pick a change to evaluate (e.g., enable SCHED_FIFO, change backlog settings, enable TFO, enable TLS resumption).
2. 📄 Establish baseline measurements:
   - Synthetic: `memtier_benchmark` for repeatable max-load tests.
   - Production: mcrouter shadow traffic for real key skew, bursts, and tails.
3. 📄 Mirror a small percent of requests from the “source” cluster to a “target” cluster as dark traffic.
4. 📄 Compare P99/P999, error/timeout rates, and server resource metrics (CPU, NIC allowance, disk I/O if extstore).
5. 📄 Roll out gradually only if deltas are positive.

```mermaid
sequenceDiagram
  participant App as Service host
  participant Router as mcrouter
  participant Primary as memcached (primary)
  participant Canary as memcached (shadow)

  App->>Router: GET key
  Router->>Primary: GET key
  Primary-->>Router: value / miss
  Router-->>App: response

  Note over Router: Shadow copy (percent-based)
  Router->>Canary: GET key (copy)
  Canary-->>Router: response (ignored)
```

### 4.2 Why deploys can trigger burst failures (and why backlog tuning helps)

1. 📄 Deploy restarts memcached on many servers.
2. 📄 Many mcrouter clients reconnect at once (thundering herd).
3. 📄 If server listen/accept queues are too small, some connects fail fast (`ECONNREFUSED`).
4. 📄 Clients retry, amplifying the storm and producing brief downtime/SLO violations.
5. 📄 Fix: increase `net.core.somaxconn` and memcached `listen()` backlog to absorb bursts.

## 5. Deep dive — internals

### 5.1 Measurement: metrics + synthetic + shadow traffic

In simple terms: before you touch kernel knobs or instance types, you need a measurement loop that is both **repeatable** (synthetic) and **representative** (shadow traffic). 📄

📄 From the source: Pinterest measures:
- **Server-side**: request throughput, network throughput, resource utilization, NIC-level metrics (per-queue packet throughput and ENA allowance exhaustion), and disk metrics (response time, in-flight I/O).
- **Client-side**: percentile latency, timeout/error rates, per-server availability SLIs, and higher-level service RPC P99.

📄 From the source: Pinterest evaluates changes with:
- **`memtier_benchmark`** for controlled load testing (clients/threads, R/W ratio, value sizes, plaintext vs TLS).
- **mcrouter shadow traffic** for safe production comparisons (mirror some % of real traffic to a target cluster).

```mermaid
flowchart TD
  W["Workload\n(production or synthetic)"] --> R["mcrouter"]
  R --> M["memcached servers"]
  M --> HW["CPU / NIC / NVMe"]

  R --> CM["Client metrics\nP99, errors, SLI"]
  M --> SM["Server metrics\nRPS, CPU, disk I/O"]
  HW --> HM["Hardware metrics\nENA allowance, per-queue PPS"]
```

### 5.2 Extstore: what gets stored where

In simple terms: extstore lets memcached keep more bytes “in cache” by storing some cached data on local SSD instead of only in DRAM, trading worse tail latency for much lower cost per GB. 📄

📄 From the source:
- Pinterest uses extstore on instance-local NVMe SSD (e.g., r5d, i3, i3en) for high-volume datasets with relaxed latency requirements.
- They state extstore can improve per-instance storage efficiency by **up to several orders of magnitude**, and can reduce cache cluster cost footprint proportionally for suitable workloads.

🧠 Engineering knowledge: The “gotcha” is tail latency: SSD hits are slower and more variable than DRAM hits, so extstore should be scoped to workloads that can tolerate it.

**Worked example (tail intuition):**  
💭 Assumption / hypothetical: If 5% of hits are SSD-backed and those hits are 10× slower than DRAM hits, average latency may look fine, but those SSD hits can dominate P99/P999 if they cluster during bursty periods.

```mermaid
flowchart TD
  Req["GET key"] --> Lookup["Lookup in memcached"]
  Lookup -->|"DRAM hit"| Fast["Return (fast)"]
  Lookup -->|"extstore hit"| Disk["Read from NVMe\n(variable tail)"]
  Disk --> Ret["Return"]
  Lookup -->|"miss"| Miss["NOT_FOUND"]
```

### 5.3 mcrouter: routing and shadow traffic (why it’s so valuable)

In simple terms: mcrouter is Pinterest’s “control surface” for caching—it routes requests and makes safe production experiments possible by mirroring real traffic to canary clusters. 📄

📄 From the source: Pinterest deploys mcrouter as a client-side sidecar and uses it to mirror configurable percentages of traffic between cache clusters for shadow testing.

🧠 Engineering knowledge: Shadow traffic is valuable because it preserves real key skew, request mix, and burst patterns. That’s often where tail latency and timeouts originate.

```mermaid
sequenceDiagram
  participant App as Service host
  participant Router as mcrouter
  participant Primary as memcached (primary)
  participant Canary as memcached (shadow)

  App->>Router: GET/SET
  Router->>Primary: GET/SET (serving)
  Primary-->>Router: response
  Router-->>App: response

  Router->>Canary: GET/SET (shadow copy)
  Canary-->>Router: response (ignored)
```

### 5.4 Hardware and storage choices: why local NVMe changes the game

In simple terms: hardware choice is “part of the cache algorithm” because the cheapest way to hit your latency/throughput SLO depends on whether you’re CPU-, memory-, disk-, or network-bound. 📄

📄 From the source: Pinterest standardizes on a small set of EC2 instance families by workload profile:
- **r5**: moderate throughput + moderate data volume.
- **c5**: high throughput + low data volume (better cost efficiency than r5 when memory isn’t needed).
- **r5d**: high data volume + relaxed latency requirement (local NVMe for extstore, but slower disk than i3 so higher tail latency expected).
- **i3 / i3en**: massive data volume + relaxed latency requirement (fast, large local disks help extstore performance).

📄 From the source: On some i3en shapes with multiple independent disks, Pinterest uses Linux software **RAID0**:
- Two disks striped can yield ~2× maximum theoretical throughput and best-case ~2× response-time reduction.
- Tradeoff: roughly doubled failure probability / reduced effective MTTF.
- Pinterest accepts this for caching, treating hosts as ephemeral and relying on routing/control-plane behavior to tolerate instance loss.

```mermaid
flowchart LR
  Shape["Workload shape\n(CPU, volume, bandwidth, latency)"] --> Fam["Instance family selection\n(r5, c5, r5d, i3/i3en)"]
  Fam --> Tier["Storage tiering\n(DRAM + extstore NVMe)"]
  Tier --> RAID["Optional RAID0\n(more disk throughput)"]
```

### 5.5 CPU scheduling: why SCHED_FIFO can reduce tail latency (and why it’s scary)

In simple terms: if memcached is the primary workload on the host, giving it real-time scheduling priority can remove “random waiting to run” that shows up as P99/P999 spikes. 📄

📄 From the source: Pinterest runs memcached with SCHED_FIFO (via `chrt`) and reports, in compute-bound clusters:
- Client P99 latency decreased **10%–40%**.
- Spurious P99/P999 spikes were eliminated.
- The steady-state CPU usage ceiling increased by **20%** without latency regressions.
- Fleet-wide memcached cost footprint dropped by **~10%**.

🧠 Engineering knowledge: SCHED_FIFO is powerful but operationally risky: RT threads can starve normal processes if priorities and guardrails are wrong, so you should canary and maintain a fast rollback path.

```mermaid
flowchart TD
  A["Normal scheduling\n(SCHED_OTHER)"] --> B["Occasional long waits-to-run"]
  B --> C["Tail spikes\n(P99/P999)"]

  RT["SCHED_FIFO for memcached\n(on dedicated hosts)"] --> D["Less scheduling jitter"]
  D --> E["Lower P99 + fewer spikes"]
```

### 5.6 Connection churn: backlog tuning + TCP Fast Open

In simple terms: at Pinterest’s scale, the hardest “networking bug” is often burst behavior—lots of clients reconnecting at once can make healthy servers look down unless accept queues are sized correctly. 📄

📄 From the source: Pinterest highlights that:
- mcrouter-to-memcached fan-out creates huge connection counts.
- Mis-tuned kernel/backlog settings can cause `ECONNREFUSED` spikes, especially during deploys.
- Enabling **TCP Fast Open** in memcached reduced average connection duration of successive sessions by **~10%**, most prominently across AZ boundaries.

🧠 Engineering knowledge: Two distinct knobs:
- **Backlog sizing** improves burst reliability by queueing more incoming connections.
- **TFO** saves an RTT on repeat connections (when cookies are present) by allowing early data.

```mermaid
flowchart TD
  Burst["Reconnect burst\n(thundering herd)"] --> Q["listen/accept queues"]
  Q -->|"too small"| Fail["ECONNREFUSED + retries"]
  Q -->|"larger"| OK["More connects succeed"]

  TFO["TCP Fast Open"] --> RTT["Fewer RTTs on repeat connects"]
```

### 5.7 TLS overhead: session resumption and kTLS

In simple terms: if 100% of cache traffic is TLS-encrypted, you must optimize both (a) reconnect handshakes and (b) steady-state encryption overhead to avoid timeouts and tail spikes. 📄

📄 From the source:
- Pinterest runs **TLS for 100% of cache traffic** due to sitewide policy.
- They implemented **TLS session resumption** in memcached, reducing fleet-wide client connection timeout rates; upstreamed in memcached **1.6.3+**.
- They are exploring **kTLS** as an experimental steady-state optimization.

🧠 Engineering knowledge: Session resumption primarily targets **handshake churn** (reconnect storms). kTLS targets **record-layer** overhead after the handshake is complete.

```mermaid
flowchart LR
  TCP["TCP connect"] --> HS["TLS handshake\n(set up keys)"]
  HS --> Data["Encrypted requests\n(record layer)"]
  Res["Session resumption"] -.reduces.-> HS
  KTLS["kTLS (experimental)"] -.reduces userspace CPU.-> Data
```

## 6. Scaling & performance math

### 6.1 Why connection fan-out explodes (orders of magnitude)

📄 From the source: Each mcrouter instance maintains a fixed-size, long-lived TCP connection pool to *every* memcached server. Pool size is typically **8–72** per server, producing **tens of thousands** of connections per server host and **over a million** per cluster.

💭 Assumption / hypothetical (concrete math):  
2000 client hosts × 500 cache servers × 16 connections/server ≈ **16,000,000** connections.

Implication: burst reconnect behavior (deploy storms) and handshake efficiency (TFO, TLS resumption) become first-order performance and availability concerns.

### 6.2 Why a “10% efficiency win” is huge at fleet scale

📄 From the source: Enabling SCHED_FIFO reduced memcached fleet cost footprint by **~10%** while improving P99 and raising safe CPU ceiling.

💭 Assumption / hypothetical: If the fleet costs \(C\) dollars/month, a 10% reduction is \(0.1C\) dollars/month. The key point is multiplicative impact across 5000+ hosts, not the exact \(C\).

### 6.3 RAID0 reliability intuition (why the trade can be rational)

📄 From the source: RAID0 across two disks can yield ~2× throughput and best-case ~2× response-time reduction, at the cost of roughly doubled MTTF risk.

🧠 Engineering knowledge: With independent per-disk failure probability \(p\), a 2-disk RAID0 fails if either disk fails:
\[
p_{\text{raid0}} = 1 - (1-p)^2 \approx 2p
\]
For ephemeral caches, higher failure probability can be acceptable if the platform is designed to tolerate node loss (routing adapts, caches warm back).

### 6.4 extstore: average vs tail latency (mixture model)

📄 From the source: extstore expands capacity beyond DRAM by using NVMe SSD for suitable workloads.

🧠 Engineering knowledge: If a fraction \(p\) of hits require SSD reads, a simple average-hit model is:
\[
L_{hit} = (1-p)\cdot L_{dram} + p\cdot L_{ssd}
\]
Even with small \(p\), P99/P999 can be dominated by SSD tail latency, so Pinterest scopes extstore to workloads with relaxed latency requirements. 📄

## 7. Design decisions & alternatives

### 7.1 Why memcached + mcrouter (and not “one big cache system”)

📄 From the source: Pinterest keeps memcached + mcrouter as the base stack and focuses on efficiency improvements (hardware, OS scheduling, networking, TLS) instead of swapping the cache system.

🧠 Engineering knowledge: This is often a “Staff+ move”: when the base system is already extremely fast, the biggest wins come from reliability- and efficiency-oriented tuning plus safe rollout mechanisms (shadow traffic), not from rewriting everything.

### 7.2 Alternative approaches (when they fit)

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| **Memcached + mcrouter + extstore** | Very high throughput; flexible routing + safe shadow experiments; cheaper capacity with SSD | Operational tuning complexity; extstore tail-latency risk | When you need extreme throughput and have platform ownership (Pinterest’s case) |
| **Redis Cluster** | Richer semantics (data types, scripting), optional persistence | Often higher overhead per key/value, different failure modes | When you need semantics beyond “blob cache” and can accept tradeoffs |
| **CDN / edge caching** | Massive origin offload for HTTP content | Not a general-purpose internal K/V cache | When your workload is cacheable at the edge |
| **Per-service in-process caches** | Lowest latency, no network hops | Harder invalidation, duplication across teams | When the data and invalidation semantics are local and simple |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **Deploy reconnect storm** | `ECONNREFUSED`, connect timeouts, P99 spikes 📄 | Brief downtime, SLO violations | Increase backlog/`somaxconn`, slow rollout | Canary + shadow traffic; backlog sizing 📄 |
| **EC2 NIC allowance exhaustion** | ENA/`ethtool` counters, per-queue PPS drops 📄 | Elevated tail latency/timeouts | Scale out, reduce per-node load | Continuous monitoring + capacity headroom 📄 |
| **TLS handshake overload** | Rising connection timeouts 📄 | Availability degradation under churn | Enable resumption, reduce churn | TLS session resumption; staged deploys 📄 |
| **extstore disk contention** | Disk response time/in-flight I/O rises 📄 | P99/P999 regressions | Rebalance workload, add disk throughput | Scope extstore to relaxed-latency workloads; RAID0 where acceptable 📄 |
| **SCHED_FIFO starvation** | Host instability/monitoring gaps 🧠 | Node instability/outages | Roll back scheduling; reboot if needed | Strict guardrails + canary rollout; rollback plan 📄🧠 |
| **RAID0 disk failure** | Host/disk health signals | Node loses extstore tier | Replace instance; warm cache | Treat as expected failure mode in ephemeral fleet 📄 |

## 9. Critical evaluation

### Strengths

- **Full-stack optimization loop**: measurement + synthetic tests + production shadow traffic. 📄
- **High-leverage production improvements**: SCHED_FIFO shows that CPU scheduling jitter can be the dominant tail driver for compute-bound caches. 📄
- **Workload-aware capacity strategy**: extstore and instance family selection are treated as platform-level cost controls. 📄

### Risks / hidden assumptions

- **SCHED_FIFO operational risk**: this assumes cache hosts are dedicated and you have guardrails + rollback, otherwise RT threads can starve essential work. 📄🧠
- **extstore workload fit**: disk-tier hits can dominate tail latency if applied to latency-sensitive pools. 📄🧠
- **Connection-churn sensitivity**: million-connection topologies require backlog sizing, resumption, and careful deploy pacing. 📄🧠

### What to probe in a design review

- How are experiments validated end-to-end (P99/P999, timeouts, and downstream RPC P99), not just server throughput? 📄
- What’s the rollback plan for each class of change (kernel sysctls, SCHED_FIFO, TLS settings)? 📄🧠
- How do you ensure shadow results are representative (warmup, cache divergence, key skew, burst behavior)? 🧠

## 10. Interview angle (Staff / Principal)

How to present this work (2-minute narrative):
- **Start with scale** (5000+ instances, ~180M req/s, ~220 GB/s, TLS everywhere) and what that implies: tiny efficiency wins and rare tail spikes matter. 📄
- **Explain the measurement loop**: `memtier_benchmark` for repeatability + mcrouter shadow traffic for realism + staged rollout. 📄
- **Walk through the three optimization planes** the blog emphasizes:
  - **hardware/storage**: instance-family policy + extstore + RAID0 tradeoff. 📄
  - **compute**: reduce scheduling jitter with SCHED_FIFO (big reported win). 📄
  - **networking/TLS**: absorb reconnect storms (backlog), reduce handshake pain (resumption), and reduce connect time (TFO). 📄

Follow-up questions (with model answers):
- **Q: Why is shadow traffic better than “benchmark only”?**
  - **A:** 📄 Benchmarks are repeatable but often miss real key skew and burst patterns. Shadow traffic lets you compare canaries under real production distributions without risking the user-visible path.
- **Q: When is SCHED_FIFO appropriate (and when is it not)?**
  - **A:** 📄🧠 It’s appropriate when the host is effectively dedicated to memcached and you can canary + rollback. It’s risky in multi-tenant environments because RT threads can starve other work.
- **Q: Why can backlog tuning change availability during deploys?**
  - **A:** 📄 Deploys can trigger reconnect herds. If listen/accept queues are too small, connects fail (`ECONNREFUSED`), retries amplify the storm. Larger backlogs absorb bursts.

## 11. Key insights & reusable patterns

- **Shadow traffic for platform changes**: mirroring real production requests is the safest way to evaluate kernel, TLS, and networking changes without risking the serving path. 📄
- **Workload-shape-driven hardware policy**: standardize on a small set of instance families (CPU-heavy vs volume-heavy vs disk-backed) and treat it as an ongoing optimization loop. 📄
- **Tail latency is often scheduling + burst behavior**: SCHED_FIFO reduced jitter-driven P99/P999 spikes in compute-bound clusters, and backlog tuning prevented deploy reconnect storms. 📄
- **TLS is part of performance engineering**: with 100% TLS, you must manage handshake churn (session resumption) and evaluate steady-state crypto paths (kTLS experiments). 📄

## 12. Common misconceptions

- **“Caching performance is only about hit rate.”** 🧠 At Pinterest’s scale, tail spikes from scheduling jitter, reconnect storms, and TLS handshake churn can dominate user-visible reliability. 📄
- **“If average latency is good, we’re done.”** 🧠 Cache tiers often fail via P99/P999 spikes (bursts, queues, timeouts), not steady-state averages.
- **“SSD is basically RAM.”** 🧠 SSD helps capacity, but disk-backed hits can dominate tails unless scoped to relaxed-latency workloads. 📄
- **“TLS is free on internal traffic.”** 📄 With 100% TLS, session resumption and the cost of churn matter materially at million-connection scale.

## 13. Revision cheat sheet

- **Evaluate safely**: `memtier_benchmark` (repeatable) + mcrouter shadow traffic (realism). 📄
- **Pick hardware by bottleneck**: r5 (baseline), c5 (compute-heavy), r5d/i3/i3en (extstore volume with relaxed latency). 📄
- **extstore = capacity trade**: more bytes per host via NVMe SSD, but watch P99/P999 and I/O contention. 📄
- **SCHED_FIFO = tail-latency lever**: reduces scheduling jitter; can be risky without guardrails. 📄🧠
- **Million-connection reality**: backlog sizing + TFO + TLS session resumption reduce connection-storm pain. 📄

## 14. Self-test questions

<details><summary>Why does Pinterest emphasize shadow traffic for performance work?</summary>
📄 Because it mirrors real production request distributions (key skew, bursts, tails) to a canary target without impacting the user-visible serving path, letting them validate changes safely.</details>

<details><summary>What workload types are a good fit for extstore?</summary>
📄 Workloads with very large datasets where DRAM-only caching is too expensive, and where some additional tail latency is acceptable. extstore uses local NVMe SSD to expand capacity, but SSD hits are slower and more variable than DRAM hits.</details>

<details><summary>What is the intuition behind SCHED_FIFO improving cache P99?</summary>
📄🧠 By reducing scheduling jitter (“wait-to-run” time) for memcached threads on dedicated hosts, which removes rare but large delays that disproportionately affect P99/P999.</details>

<details><summary>Why can backlog sizing change deploy-time availability?</summary>
📄 During rolling restarts, many clients reconnect at once. If listen/accept queues are too small, connections fail with `ECONNREFUSED`, retries amplify the storm, and the system can briefly appear down.</details>

<details><summary>What does TLS session resumption help with in this architecture?</summary>
📄 It reduces the cost and timeout risk of repeated TLS handshakes during connection churn. Pinterest upstreamed this into memcached 1.6.3+ and saw lower fleet-wide connection timeout rates.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + intro | Pinterest runs a very large cache fleet and wants better performance + efficiency | 📰 plain-English retelling; §2 |
| Scale numbers | 5000+ instances, ~180M req/s, ~220 GB/s, ~460 TB, ~70 clusters | 📰 retelling; TL;DR |
| Evaluation approach | Synthetic load with `memtier_benchmark` + production shadow traffic via mcrouter | 📰 retelling; §5.1; §4.1 |
| Monitoring/observability | Server/client/hardware metrics, including ENA allowance exhaustion and per-queue PPS | §5.1; §8 |
| Cloud hardware strategy | Workload-shape categories and standardized instance families (r5/c5/r5d/i3/i3en) | 📰 retelling; §5.4; §7 |
| extstore usage | Use extstore for large datasets; several orders of magnitude storage efficiency for suitable workloads | 📰 retelling; §5.2; §6.4 |
| RAID0 | Stripe disks for ~2× throughput / ~2× response-time best case; tradeoff is MTTF | 📰 retelling; §5.4; §6.3 |
| Compute-bound note | Roughly half of cache workloads are compute-bound | 📰 retelling; §1; §5.5 |
| Compute efficiency metric | “additional request rate per % CPU without increasing latency” | 📰 retelling; §2 |
| schedstat insight | CPU saturation isn’t “100% busy”; time waiting-to-run matters | 📰 retelling; §5.5 |
| SCHED_FIFO change | One-line change, P99 down 10–40%, spikes gone, +20% CPU ceiling, ~10% cost reduction | 📰 retelling; TL;DR; §5.5; §6.2 |
| Networking limits | EC2 has PPS/bandwidth/conn ceilings; burst bandwidth vs allowance | 📰 retelling; §5.1; §8 |
| Connection fan-out | mcrouter pools of 8–72/server → tens of thousands/server, >1M/cluster | 📰 retelling; §6.1 |
| TCP Fast Open | Implemented in memcached; ~10% reduction in successive-session duration (more across AZ) | 📰 retelling; TL;DR; §5.6 |
| Backlog tuning | Increase `somaxconn` + listen backlog to avoid `ECONNREFUSED` spikes in bursts | 📰 retelling; §4.2; §5.6; §8 |
| TLS policy | TLS for 100% cache traffic | 📰 retelling; TL;DR; §5.7 |
| TLS session resumption | Implemented + upstreamed in memcached 1.6.3+, reduced connection timeout rate | 📰 retelling; TL;DR; §5.7 |
| kTLS | Exploring kTLS as experimental effort | 📰 retelling; §5.7; §9 |
| Future work | kTLS, newer EC2, in-flight compression, automated perf regression framework | 📰 retelling; §9 |
| Missing figures | Original images not captured; diagrams recreated from text | Access notes; §3/§4/§5 diagrams |

## References

- Pinterest Engineering — [Improving distributed caching performance and efficiency at Pinterest](https://medium.com/pinterest-engineering/improving-distributed-caching-performance-and-efficiency-at-pinterest-92484b5fe39b)
