# How Meta built the infrastructure for Threads — Explained

> **Concept:** 09-scalability-performance-and-reliability
> **Source:** [How Meta built the infrastructure for Threads](https://engineering.fb.com/2023/12/19/core-infra/how-meta-built-the-infrastructure-for-threads/) · Engineering at Meta · Dec 19, 2023
> **Related sources used:** [How we built a general purpose key value store for Facebook with ZippyDB](https://engineering.fb.com/2021/08/06/core-infra/zippydb/) · Engineering at Meta · Aug 6, 2021
> **Access notes:** Fully accessible.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Meta launched Threads on July 5, 2023. It quickly reached **100+ million sign-ups in five days**, which is an unusually fast “growth shock” for any internet service.

📄 From the source: Threads was built by a small team with only **five months** of technical work. Even more unusually, the infrastructure teams were told to prepare for launch with only **two days’** advance notice.

📄 From the source: The main story is not “we built a bespoke Threads backend in two days.” The story is “we’ve spent **over a decade** building shared infrastructure for many products, and Threads could reuse it.” The launch succeeded because the infrastructure was already designed for **scale, growth, performance, and reliability**, and because Meta’s engineering culture can coordinate quickly when needed.

📄 From the source: There is a huge amount of infrastructure behind Threads, but due to space limits the post focuses on **two existing components** that mattered during the launch:
- **ZippyDB**: Meta’s managed, distributed key-value datastore.
- **Async (XFaaS)**: Meta’s internal serverless, asynchronous function platform.

### 📰 ZippyDB: scaling keyspaces for Threads

📄 From the source: Threads uses multiple storage systems. For example, **TAO backed by MySQL** is used for social graph storage (so you can find posts and replies there). ZippyDB is positioned as a **key/value counterpart to MySQL**, used for things like **counters**, **feed ranking/state**, and **search**.

📄 From the source: ZippyDB “keyspaces” (think: a product’s dataset plus its configuration) can be scaled up/down and placed across data centers. The blog explains why scaling can be fast:
- **Shared hardware pool + capacity management**: ZippyDB runs on a common pool of machines tied into Meta’s capacity allocation framework. Once capacity is assigned, machines can be automatically added and the **load balancer moves data** to them.
- **Fast absorption after allocation**: Once machines are added, ZippyDB can absorb **thousands of machines in a few hours**.

📄 From the source: But “a few hours” isn’t the real hard part. The hard part is getting the capacity approved, possibly draining it from other services, and adding it to ZippyDB. That end-to-end can still take **a couple of days**. Threads needed the ability to absorb surges on **shorter notice** than that.

📄 From the source: The “short notice” trick is **multi-tenancy + strong isolation**. If multiple keyspaces can share the same underlying hosts safely, then you can “pull levers” (configuration changes) to shift unused capacity between keyspaces. ZippyDB also has **slack capacity** due to unused allocation plus buffers reserved for **disaster recovery**. The infrastructure teams can temporarily increase utilization to let a keyspace ramp up almost immediately and sustain it over a short interval (about **a couple of days**). Importantly, these are described as routine, automated config changes, not bespoke heroics.

📄 From the source: Net effect: strong multi-tenancy plus the ability to add hardware makes scaling “more or less seamless” even under sudden demand.

### 📰 Optimizing ZippyDB for a product launch

📄 From the source: ZippyDB supports **resharding**: increasing the sharding factor (horizontal scaling factor) with **zero downtime**, while maintaining “full consistency and correctness guarantees.” This helps scale critical use cases even if load increases by **100x**.

📄 From the source: Mechanism (high level):
- Clients hash keys into **logical shards**.
- Logical shards are mapped to **physical shards**.
- To reshard, provision new physical shards and push a new mapping to clients through **live configuration changes** (no downtime).
- Background workers migrate data. Using “hidden access keys” on the server plus “smart data migration logic,” ZippyDB can **atomically move** a logical shard from the old mapping to the new mapping.
- When all logical shards move, remove the original mapping.

📄 From the source: ZippyDB invested heavily in resharding because scaling shouldn’t block launches. The resharding stack is **coordinator-worker** and horizontally scalable; there are also emergency operator tools for sudden growth.

📄 From the source: For Threads, they started small and planned to reshard as needed (to avoid overprovisioning). Once viral growth started, they proactively resharded for **100x growth** and completed it “just in time” as Threads opened up traffic **at midnight UK time**.

### 📰 Async (XFaaS): scaling workload execution for Threads

📄 From the source: Async (also called **XFaaS**) is an internal serverless function platform. It abstracts **deployment, queueing, scheduling, scaling, and disaster recovery readiness**, so teams can ship code faster and inherit “hyperscale” properties by default.

📄 From the source: Async’s reported scale:
- **Trillions** of function calls per day.
- **More than 100,000 servers**.
- Multiple languages including **Hack**, **Python**, **Haskell**, and **Erlang**.

📄 From the source: Async gives execution guarantees: configurable **retries**, “**time for delivery**” (a deadline/SLA concept for async tasks), **rate limits**, and **capacity accountability** (the platform can attribute resource usage back to workloads/teams).

📄 From the source: Threads used Async in user onboarding. When a new user joins Threads, they can choose to follow the same set of people they already follow on Instagram. Doing that “copy the social graph edges” operation at Threads scale is computationally expensive. So the request is executed via Async so it doesn’t block onboarding.

📄 From the source: Threads’ onboarding created “several orders of magnitude” more Async jobs than initially expected. The platform absorbed the load by queueing and controlled execution. Async used **rate limits** to avoid overloading downstream services (e.g., the social graph database), and automatically adjusted execution to match its own capacity and dependent services’ capacity, without manual intervention.

📄 From the source: This also mattered for “celebrity shock”: when celebrities join Threads, millions of people may queue up to follow them. The follow operations and corresponding notifications ran via Async, so spikes became queues and controlled fanout, rather than direct downstream overload.

### 📰 Where infrastructure and culture meet

📄 From the source: The launch succeeded because Threads could leverage shared infrastructure that already exists and has been hardened across many products. Automation handled most redistribution, load balancing, and scaling smoothly.

📄 From the source: Meta’s “move fast” culture is paired with ownership and collaboration. The post specifically calls out **SEV incident-management culture** as a tool for coordination and visibility when many teams must move quickly.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Threads | Meta’s text-based social app launched July 5, 2023. |
| Growth shock | A sudden demand surge (e.g., a product goes viral) that forces rapid scaling beyond normal capacity planning cycles. |
| Shared infrastructure | Platforms/services (storage, compute, queues, config, capacity tooling) reused across many products instead of built per-app. |
| Keyspace | A logical dataset in ZippyDB (data + configuration), comparable to a “service namespace” or “tenant dataset.” |
| ZippyDB | Meta’s managed, distributed key-value store built on RocksDB and a replication layer (Data Shuttle). |
| Key-value store | A database mapping keys to byte values, optimized for simple get/put/delete patterns and high throughput. |
| TAO | Meta’s social graph storage layer (backed by MySQL), used for graph-heavy queries like relationships and possibly posts/replies per the source. |
| MySQL | A relational database; in this story it underpins TAO (graph storage) and represents “relational online storage.” |
| RocksDB | An LSM-tree storage engine used as ZippyDB’s local storage component. |
| LSM-tree | A write-optimized structure with memtables and compaction; good for high write throughput and sequential I/O. |
| Data Shuttle | ZippyDB’s replication/consensus layer, responsible for ordering and replicating writes across replicas. |
| ShardManager | A service managing shard placement, failure detection, and leader assignment for shards. |
| ZooKeeper | A coordination service used for distributed configuration/service discovery (mentioned in the ZippyDB post). |
| Tier | A deployment unit of ZippyDB spanning multiple regions and hosting multiple use cases (multi-tenant). |
| Region | A geographic area / set of data centers; used to place replicas for latency and fault tolerance. |
| Shard (p-shard) | A server-side unit of data management in ZippyDB (often 50–100 GB), replicated across regions. |
| μshard (micro-shard) | A smaller logical partition of key space managed within a shard; enables resharding without changing application keys. |
| Mapping (logical→physical) | Configuration telling clients which physical shard to talk to for a logical shard or micro-shard. |
| Resharding | Increasing the number of shards/partitions to spread load, ideally without downtime. |
| Multi-tenancy | Multiple independent keyspaces or workloads sharing the same underlying hosts to improve utilization. |
| Isolation | Mechanisms ensuring one tenant’s hot workload does not violate another tenant’s SLOs on shared hardware. |
| Capacity management | Processes/tooling for allocating hardware across services and products. |
| Slack capacity | Spare headroom reserved for bursts and for absorbing failures/DR events. |
| Load balancer | A component that routes requests and can help shift load/data to newly added machines. |
| Paxos / Multi-Paxos | A consensus protocol (and its optimized repeated form) used for consistent replication and total ordering. |
| Quorum | A majority subset of replicas required to agree on a write for it to be committed. |
| Epoch + lease | A time-bounded leadership period; the leader holds a lease during an epoch to serve writes (and sometimes linearizable reads). |
| Sequence number | A monotonically increasing number assigned by the leader to total-order writes within a shard. |
| Consistency level | A selectable read/write guarantee (e.g., eventual/bounded staleness, read-your-writes, strong/linearizable). |
| Linearizability | Strong consistency where operations appear to occur atomically in real time order. |
| Bounded staleness | A weaker guarantee than linearizability: reads may be stale, but staleness is bounded (time/version). |
| TTL | Time-to-live: a per-key expiry time for ephemeral data. |
| Compaction | LSM maintenance work merging tables; can drop expired/deleted keys. |
| Async / XFaaS | Meta’s asynchronous serverless function platform used to run deferred work at massive scale. |
| Serverless function | Code executed on-demand without the caller managing servers; here used for background work. |
| Queueing | Buffering work requests so producers can continue while consumers process at a controlled rate. |
| Scheduling | Choosing when/where queued jobs run (on which worker, in what order). |
| Backpressure | Controlling producer rate based on downstream capacity, often via queues and rate limits. |
| Rate limit | A cap on execution/requests per unit time to protect dependent services. |
| Retries | Automatic re-execution when tasks fail; must be controlled to avoid retry storms. |
| Time for delivery | An async deadline/SLA notion: how long the platform has to deliver/execute the task. |
| Capacity accountability | Attribution: understanding which workloads consume which compute so you can manage fairness/cost. |
| DR (disaster recovery) | Preparedness and capacity/resilience to handle region or cluster failures. |
| SEV | A high-severity incident process used for cross-team coordination and rapid response. |

## TL;DR (5 bullets max)

- **Threads’ launch was a “growth shock”** (100M+ sign-ups in five days) that succeeded mainly because Meta’s shared infra was already built and automated for hyperscale.
- **ZippyDB scaled fast via two levers**: (1) shared hardware pools + automated capacity workflows, and (2) multi-tenancy + isolation that let teams temporarily shift slack capacity via config changes.
- **Zero-downtime resharding was central**: clients use a logical→physical shard mapping; Meta can atomically migrate shards and complete 100x scale-outs without interrupting traffic.
- **Async (XFaaS) turned spikes into queues**: onboarding “follow your Instagram graph” and celebrity-follow fanout ran as async jobs with automatic rate limiting/backpressure to protect downstreams.
- **Culture mattered as much as code**: strong SEV processes and “move fast with ownership” enabled rapid coordination when lead time was only two days.

## 1. Prerequisites — concepts you need first

### 1.1 Multi-tenancy and isolation on shared hardware

**What it is:** Multi-tenancy means multiple workloads share the same physical machines. Isolation means one workload cannot “steal” enough CPU/memory/disk/network to break others’ SLOs.

**Why it matters here:** ZippyDB could scale Threads “immediately” by shifting slack capacity between keyspaces. That only works if tenants can safely share hosts during bursts.

**How it works (tiny example):**  
💭 Assumption / hypothetical: A host has 64 vCPUs. Keyspace A is provisioned for 40 vCPUs but uses 20; keyspace B is provisioned for 20 but needs 35 temporarily. If isolation is enforced with CPU quotas and per-tenant request shedding:
- You can raise B’s quota to 35 (config change).
- A still gets at least 20 because of reserved minimums.
- B gets a short-term boost without migrating to new machines.

### 1.2 Sharding vs resharding (and why “mapping” matters)

**What it is:** Sharding splits a dataset across many partitions. Resharding changes the partitioning as the dataset grows or gets hot.

**Why it matters here:** Threads needed “100x” scale-out without downtime. If your shard boundaries are baked into clients or IDs, resharding is painful. A mapping layer decouples “how clients choose a shard” from “where the data lives.”

**How it works (tiny example):**  
You define 16 **logical shards**: \(L = hash(key) \bmod 16\).  
You map logical shards to 4 physical shards initially: \(\{L0..L3 \to P0,\; L4..L7 \to P1,\; L8..L11 \to P2,\; L12..L15 \to P3\}\).  
When load grows, you add physical shards \(P4..P7\) and update the mapping so each logical shard has its own physical shard. Clients keep hashing the same way; only the mapping changes.

### 1.3 Consensus basics: quorum replication and total ordering

**What it is:** Consensus protocols like Paxos let replicas agree on a single ordered log of writes, even with failures. A quorum (majority) must accept a write for it to be committed.

**Why it matters here:** ZippyDB is described as strongly consistent and uses Multi-Paxos for synchronous replication to a “global scope.” This is the core reason resharding can happen without losing correctness.

**How it works (tiny example):**  
3 replicas: R1, R2, R3. Quorum = 2.  
Client writes \(x=7\). Leader appends “set x=7” as log entry #42.  
If R1 and R2 ack, the entry is committed even if R3 is down. Later R3 catches up by replaying the log.

### 1.4 Backpressure with queues and rate limits

**What it is:** Backpressure is controlling work production/execution rate based on downstream capacity. Queues buffer; rate limits cap execution.

**Why it matters here:** Async absorbed “orders of magnitude” more jobs than expected. The only safe way is to queue work and execute at a controlled pace so dependencies (like social graph storage) don’t melt.

**How it works (tiny example):**  
💭 Assumption / hypothetical: Social graph service can safely process 50k follow-edge writes/sec.  
Async receives 500k follow requests/sec during a celebrity spike.  
Async enqueues 500k/sec but executes only 50k/sec (rate limit), so downstream stays within SLO. The queue depth grows, but the system remains stable.

## 2. The problem

### Context: a viral launch with almost no lead time

📄 From the source: Threads launched with **100M+ sign-ups in five days**. That is the definition of a “load cliff”: traffic, writes, fanout, notifications, and background jobs all spike quickly.

📄 From the source: Infrastructure teams had **two days’ notice**. That rules out many traditional approaches:
- You cannot procure entirely new hardware fleets on time.
- You cannot migrate to a new architecture.
- You cannot “just overprovision for peak” unless you already planned for it.

### Requirements (functional + non-functional)

**Functional requirements (what the product must do):**
- Let users sign up and onboard quickly.
- Support core social interactions (posts, replies, follows, notifications).
- During onboarding, optionally let users follow the same people they follow on Instagram.

**Non-functional requirements (how it must behave):**
- **Elastic scale:** absorb massive demand and keep operating.
- **Low latency for the interactive path:** onboarding and basic actions must not block on expensive work.
- **Reliability:** don’t cascade-fail when downstreams are overloaded.
- **Operational speed:** teams must adjust capacity and configuration quickly (hours, not weeks).
- **Correctness where needed:** some data must remain consistent even under resharding and failures.

### Why the “old approach” breaks under a growth shock

🧠 Engineering knowledge: Under viral growth, typical failure modes include:
- **Hot partitions:** a small set of keys/users dominates traffic.
- **Synchronous fanout:** following many accounts triggers many writes/notifications immediately, causing thundering herds.
- **Capacity bottlenecks:** even if you can scale stateless services quickly, stateful storage and “shared dependencies” are the bottleneck.
- **Slow capacity reallocation:** the real timeline is approvals + coordination, not VM boot time.

📄 From the source: Threads succeeded because Meta already had platforms that solve these bottlenecks: ZippyDB for fast scalable state, and Async for controlled background execution with rate limits and retries.

## 3. The solution at a glance

📄 From the source: Threads reused Meta’s shared infrastructure; the post illustrates this via ZippyDB (state storage with fast scaling and zero-downtime resharding) and Async (serverless async execution with backpressure).

```mermaid
flowchart TD
  U["User"] --> A["Threads app"]
  A --> FE["Threads frontend API"]

  FE -->|"interactive reads/writes"| TAO["TAO + MySQL (social graph)"]
  FE -->|"counters, feed state, search state"| Z["ZippyDB keyspaces"]

  FE -->|"enqueue background tasks"| Q["Async (XFaaS) submission"]
  Q --> S["Async queue + scheduler"]
  S --> W["Async workers (100k+ servers)"]

  W -->|"rate-limited calls"| TAO
  W -->|"rate-limited calls"| Z
  W --> N["Notifications services"]

  CM["Capacity mgmt + automation"] --> Z
  CM --> S
  IM["SEV / incident coordination"] --- CM
```

**One-paragraph explanation:** Threads’ interactive APIs store some state in existing online stores (TAO/MySQL and ZippyDB). Expensive or spiky work (copying social graph follows, mass follow events for celebrities, notifications) is executed asynchronously via Async. ZippyDB scales state by adding hardware and by temporarily shifting slack capacity among tenants, and it can reshard online with live mapping changes. Async scales “work execution” by queueing jobs and enforcing rate limits/backpressure so downstreams stay healthy.

## 4. How it works — step by step

We’ll trace one running example end-to-end: **a new user joins Threads and chooses “follow the same people I follow on Instagram.”**

### Running example (concrete data)

💭 Assumption / hypothetical: User `u=123` follows 1,500 accounts on Instagram.  
They join Threads and click “Follow them on Threads too.”

We’ll represent follow edges as tuples:
- `follow(u, v)` where `u` follows account `v`.

We’ll also assume two pieces of state:
- A **social graph store** (TAO/MySQL) that stores `follow(u, v)` edges.
- A **key-value store** (ZippyDB) that stores counters and per-user feed state.

### Step-by-step flow

1. 📄 From the source: User signs up and reaches onboarding.
2. FE (Threads frontend API) receives the request “follow my Instagram graph.”
3. FE **does not** synchronously execute 1,500 follow writes (too expensive, risks timeouts).
4. 📄 From the source: FE enqueues an Async job: `CopyInstagramFollows(u=123)`.
5. Async queues the job and later schedules it on workers.
6. Async worker loads the list of Instagram followees for `u=123`.
7. Worker emits follow-write operations to the downstream social graph store (TAO/MySQL), but **rate-limited**.
8. Worker updates derived state:
   - ZippyDB counters (e.g., “following_count”) and possibly feed state.
   - Notification tasks (also via Async) to inform the followees (or update ranking signals).
9. 📄 From the source: Async automatically adjusts execution to match:
   - Async’s available capacity,
   - and dependent service capacity (social graph, notification systems),
   without manual intervention.
10. User sees onboarding complete quickly, while the follow graph “catches up” over minutes/hours in the background.

### Sequence diagram

```mermaid
sequenceDiagram
  participant User as User
  participant App as Threads App
  participant API as Threads API
  participant Async as Async (XFaaS)
  participant Worker as Async Worker
  participant Graph as TAO/MySQL
  participant KV as ZippyDB
  participant Notif as Notifications

  User->>App: Sign up, open onboarding
  App->>API: POST /onboarding/follow_instagram_graph
  API->>Async: Enqueue CopyInstagramFollows(u=123)
  API-->>App: 202 Accepted, onboarding continues

  Async->>Worker: Dispatch job CopyInstagramFollows(u=123)
  Worker->>Graph: Read Instagram follow list (u=123)
  loop For each followee v (rate-limited)
    Worker->>Graph: Write follow(u=123, v)
    Worker->>KV: Update counters/feed state for u=123
    Worker->>Notif: Enqueue notification work (also rate-limited)
  end
  Worker-->>Async: Job done
```

## 5. Deep dive — internals

### 5.1 ZippyDB’s role in a launch: “approved capacity” vs “immediate absorption”

In simple terms: **ZippyDB can scale in hours once it gets machines, but the real trick for a surprise launch is temporarily reallocating slack capacity between tenants via config changes.**

📄 From the source: ZippyDB keyspaces can be scaled up/down and placed across data centers, and it runs on a common pool of hardware integrated into capacity management.

📄 From the source: Once new capacity is allocated, machines are automatically added and the load balancer moves data. ZippyDB can absorb **thousands of machines in a few hours**.

📄 From the source: However, approving and reallocating capacity can still take **a couple of days** end-to-end. Threads needed shorter-notice scaling.

📄 From the source: Immediate absorption relies on:
- **Multi-tenancy** (many keyspaces share hosts),
- **Strong isolation** (hot keyspaces don’t destroy others),
- and **slack** (unused allocations + DR buffers).

🧠 Engineering knowledge: In practice, this often implies:
- Per-tenant quotas (CPU, IOPS, bandwidth).
- Admission control (reject or shed low-priority work).
- Load-shedding modes (e.g., degrade noncritical reads).
- Fair scheduling and noisy-neighbor controls.

**Visual: “two-speed scaling”**

```mermaid
flowchart LR
  subgraph Slow["Slow path (days)"]
    Req["Capacity request"] --> Approve["Approval & reallocation"]
    Approve --> Provision["Provision/boot machines"]
    Provision --> Join["Join ZippyDB pool"]
  end

  subgraph Fast["Fast path (minutes-hours)"]
    Slack["Shift slack between keyspaces"] --> Util["Higher utilization window"]
    Util --> Sustain["Sustain burst (couple days)"]
  end

  Join --> Rebalance["Load balancer + data movement"]
  Sustain --> Rebalance
```

### 5.2 ZippyDB internals primer (from the ZippyDB post)

In simple terms: **ZippyDB is a managed layer around RocksDB, with a replication/consensus system (Data Shuttle) and a control plane (ShardManager + ZooKeeper-backed config) that automates placement, failover, and balancing at scale.**

📄 From the source (ZippyDB post): ZippyDB’s building blocks:
- **RocksDB** for local persistence (LSM-tree + compaction).
- **Data Shuttle** for replication (sync quorum via Paxos/Multi-Paxos and optional async followers).
- **ShardManager** for placement, failure detection, and leader assignment (epochs/leases).
- A distributed configuration service (built on **ZooKeeper**) for config and service discovery.

📄 From the source (ZippyDB post): ZippyDB is deployed in multi-region **tiers** hosting many use cases (often via a multi-tenant “wildcard” tier). This shared operational model is what makes “shift slack via config” feasible during surprise launches.

```mermaid
flowchart TD
  C["Clients"] -->|"live config: mapping + routing"| ZK["ZooKeeper-backed config"]
  C -->|"get/put/delete"| R["Replica group (multi-region)\nData Shuttle + RocksDB"]
  SM["ShardManager"] --- R
  ZK --- SM
```

📄 From the source (ZippyDB post): ZippyDB exposes a simple KV API (get/put/delete, batch, range/prefix ops, TTL). It also offers transactions/conditional writes and multiple consistency modes, but Threads’ blog does not specify which ones Threads used.

### 5.3 Zero-downtime resharding (as described in the Threads post)

In simple terms: **Clients keep hashing to logical shards, while operators change the logical→physical mapping live and migrate shards atomically behind the scenes.**

📄 From the source (Threads post): Resharding lets Meta increase sharding factor with **zero downtime**, preserving consistency/correctness and handling **100x** load increases.

📄 From the source (Threads post): The resharding procedure:
1. Clients hash keys to **logical shards**.
2. Logical shards map to **physical shards**.
3. Provision new physical shards.
4. Install new mapping in clients via live config (no downtime).
5. Migrate data using resharding workers, using hidden access keys and smart migration logic to **atomically move** a logical shard to new mapping.
6. Remove old mapping when complete.

**Resharding flow**

```mermaid
flowchart LR
  C["Clients"] -->|"hash(key) -> L"| L["Logical shard L"]
  L -->|"mapping v1"| Pold["Physical shard P_old"]
  L -->|"mapping v2 (live config)"| Pnew["Physical shard P_new"]

  subgraph Workers["Resharding workers"]
    M["Migrate data for L"] --> A["Atomic cutover for L"]
  end

  Pold -. "read old data" .-> M
  M -. "write new data" .-> Pnew
  A -->|"flip L to v2"| C
```

🧠 Engineering knowledge: “Atomic move” usually requires:
- A cutover point (e.g., sequence number) after which writes go only to the new shard.
- A way to reject/redirect writes during cutover.
- Idempotent migration and verification (checksums, range scans).

📄 From the source: The post doesn’t detail the low-level algorithm, so treat specifics as unknown. What matters is the design pattern: **indirection via mapping + online migration**.

### 5.4 Coordinator-worker resharding stack: why it matters operationally

In simple terms: **When you must reshard quickly (e.g., in a product launch), you need resharding itself to scale — so you build it like a distributed system: coordinators assign work; workers do migrations in parallel.**

📄 From the source (Threads post): ZippyDB’s resharding stack uses a **coordinator-worker model** and is horizontally scalable. Meta also built emergency operator tools.

🧠 Engineering knowledge: This is the same pattern as:
- MapReduce coordinators/workers,
- distributed rebalancers,
- and database resharding controllers.

**Worked example: speeding up resharding**

💭 Assumption / hypothetical: You must migrate 200 logical shards; each shard’s migration takes ~10 minutes of wall time on a single worker.  
If you have 10 workers: ~200/10*10min = ~200 minutes.  
If you can safely run 100 workers: ~200/100*10min = ~20 minutes.  
Coordinator-worker gives you a linear knob for “go faster now” (limited by I/O and contention).

### 5.5 Async (XFaaS) as “controlled fanout”: what Threads needed

In simple terms: **Async is less about “no servers” and more about “a massive, shared job execution engine that queues work, enforces rate limits, retries safely, and matches execution to capacity.”**

📄 From the source (Threads post): Async abstracts deployment, queueing, scheduling, scaling, DR readiness. It offers retries, time-for-delivery, rate limits, capacity accountability.

📄 From the source: Async processes **trillions** of calls/day on **100k+ servers**.

**Async as a control loop**

```mermaid
flowchart TD
  Produce["Threads API produces jobs"] --> Queue["Durable queues"]
  Queue --> Sched["Scheduler"]
  Sched --> Exec["Workers execute jobs"]
  Exec --> Down["Downstream services\n(graph, KV, notifications)"]

  Down -->|"signals: errors, latency, quotas"| Sched
  Sched -->|"rate limits, concurrency caps"| Exec
```

🧠 Engineering knowledge: The key insight is a feedback loop:
- If downstream latency/errors rise, reduce execution rate (backpressure).
- If capacity is free, increase concurrency.
- Always keep interactive traffic (user-facing APIs) decoupled from expensive fanout.

### 5.6 Threads onboarding: why “follow Instagram graph” must be async

In simple terms: **Copying a user’s Instagram follow edges into Threads is a batch-y workload, and doing it synchronously would cause timeouts, tail latency spikes, and downstream overload.**

📄 From the source: The “follow people you already follow on Instagram” feature uses Async to avoid blocking onboarding.

🧠 Engineering knowledge: Even if each follow edge write is “cheap,” the product of:
- millions of signups
- times hundreds/thousands of follow edges
becomes enormous write volume and fanout.

**Mini math (hypothetical, labeled)**

💭 Assumption / hypothetical:
- 100M users in 5 days → 20M/day average.
- 30% opt-in to copy Instagram graph → 6M/day.
- Average 500 followees/user copied → 3B follow edges/day.

Even if the real numbers differ, the point is: this is a multi-billion operation scale, so it must be queued and rate-limited.

**Example Async job envelope (hypothetical)**

| Field | Example |
|---|---|
| job_type | `CopyInstagramFollows` |
| user_id | `123` |
| max_edges_per_sec | `200` |
| deadline | `2h` |

### 5.7 Celebrity shock: turning “millions follow one account now” into a queue

In simple terms: **When a celebrity joins, many users follow them quickly. Async lets you accept the intent quickly and execute it over time at a safe rate.**

📄 From the source: “Many celebrities joined Threads” and “millions of people could be queued up to follow them.” Follow operations and corresponding notifications occurred in Async.

🧠 Engineering knowledge: This is a classic “hot key + fanout” scenario:
- One target account becomes hot for writes (follow edges) and reads (profile views).
- Notifications are a multiplicative fanout.
- Direct synchronous processing creates cascading failures.

Async makes the “shape” of the load manageable:
- Ingress accepts jobs quickly.
- Execution is smoothed.
- Downstreams see steady, rate-limited traffic.

**Worked example (hypothetical): smoothing a spike**

| 1-minute window | Incoming follows | Executed (rate-limited) | Backlog added |
|---|---:|---:|---:|
| Peak minute | 6,000,000 | 600,000 | 5,400,000 |
| Normal minute | 300,000 | 300,000 | 0 |

### 5.8 “No manual intervention”: what that implies about platform maturity

In simple terms: **If a platform can handle “orders of magnitude” more jobs without humans turning knobs, it likely has robust autoscaling, fairness controls, and dependency-aware rate limiting.**

📄 From the source: Async adjusted flow of execution to match its capacity and dependent services’ capacity “all without manual intervention.”

🧠 Engineering knowledge: That usually requires:
- Automated capacity signals (CPU, queue depth, latency, error rates).
- Global and per-workload concurrency caps.
- Priority and fairness (so one workload doesn’t starve others).
- Retry hygiene (jitter, exponential backoff, dead-letter queues) to avoid retry storms.

**Signals → platform levers (illustrative)**

| Signal | Likely lever | Goal |
|---|---|---|
| Downstream p99 latency spikes | Reduce concurrency / tighten rate limits | Protect dependency |
| Queue age grows | Add workers / raise concurrency within quotas | Catch up safely |
| Error rate rises | Backoff + retry shaping | Avoid retry storms |

📄 From the source: The post doesn’t provide implementation details, so treat these as “likely properties,” not confirmed internals.

### 5.9 SEV culture as an infrastructure feature (not just process)

In simple terms: **At hyperscale, coordination mechanisms are part of the system. SEVs are the human control plane for cross-team incident response.**

📄 From the source: Meta calls out SEV incident-management culture as important for getting visibility and coordinated action.

🧠 Engineering knowledge: This matters because scaling issues are often socio-technical:
- Who can change configs quickly?
- Who owns which dependency?
- How do you make safe changes under pressure?
- How do you coordinate capacity reallocation between teams?

**SEV “human control plane” (example checklist)**

| Step | Outcome |
|---|---|
| Declare SEV + assign incident commander | One decision-maker, clear priorities |
| Identify bottleneck dependency | Throttle/queue where it protects the system |
| Execute config levers (quotas, rate limits, mappings) | Fast mitigation without redeploys |
| Communicate status + rollback plan | Safe iteration under pressure |

Good incident processes reduce mean time to mitigate (MTTM) even if the software is complex.

## 6. Scaling & performance math

We’ll do back-of-the-envelope math to understand why the two highlighted systems (a scalable KV store and a massive async platform) are the right levers during viral growth.

### 6.1 Signups rate (from the only hard number)

📄 From the source: 100M sign-ups in five days.

Compute the average:
- 5 days = \(5 * 24 * 3600 = 432{,}000\) seconds
- Average signups/sec = \(100{,}000{,}000 / 432{,}000 \approx 231.5\) signups/sec

🧠 Engineering knowledge: Average hides peaks. Viral launches have diurnal cycles and bursts; peak can be **multiple times** the average.

### 6.2 Follow-graph copy workload (hypothetical but realistic order-of-magnitude)

💭 Assumption / hypothetical:
- Peak signups = 10× average = ~2,300 signups/sec.
- 30% choose to copy Instagram follows = ~690 requests/sec.
- Average followees to copy = 1,000.

Then follow-edge writes/sec at peak ≈ \(690 * 1{,}000 = 690{,}000\) follow writes/sec.

This is exactly the kind of workload that:
- must be queued,
- must be rate-limited to protect the social graph store,
- and must tolerate long tails (jobs may complete minutes later).

### 6.3 Why ZippyDB scaling needs slack + resharding

📄 From the source: Adding machines is fast once allocated (hours for thousands), but allocation/reallocation can take days, so **multi-tenant slack shifting** is the immediate lever. Also, ZippyDB’s **zero-downtime resharding** is what makes “start small, then scale to 100×” feasible without interrupting clients.

### 6.5 The real bottleneck: dependencies, not “raw compute”

📄 From the source: Async automatically matched execution to dependent services’ capacity.

🧠 Engineering knowledge: The critical bottleneck during growth shock is often:
- social graph write capacity,
- notification fanout throughput,
- and stateful store hotspots,
not the number of worker machines.

Async is valuable because it:
- absorbs spikes,
- smooths load,
- and enforces dependency-aware throttles.

## 7. Design decisions & alternatives

### 7.1 Why a managed KV store (ZippyDB) instead of “everyone runs RocksDB”

📄 From the source (ZippyDB post): Before ZippyDB, teams used RocksDB directly, duplicating effort for consistency, replication, recovery, and capacity management. ZippyDB centralized that work.

In practice the tradeoff is:
- Run RocksDB yourself (control, but every team rebuilds ops/replication), or
- Use a managed KV platform (shared ops + reusable automation, at the cost of platform constraints).

### 7.2 Why mapping-based resharding vs overprovisioning forever

📄 From the source: Threads started small and resharded as growth required to avoid overprovisioning.

| Approach | What it buys you | What it costs you |
|---|---|---|
| Overprovision from day 1 | Simplicity, fewer migrations | Wastes capacity if growth doesn’t happen; expensive |
| Start small + reshard | Efficient capacity usage | Requires mature resharding, automation, and safety |

Threads’ case favors “start small + reshard” because the product’s success (100M in 5 days) was not predictable with certainty.

### 7.3 Why async background work vs synchronous fanout

📄 From the source: Copying Instagram follows and celebrity-follow fanout ran in Async to avoid blocking onboarding and to protect downstreams.

| Approach | Pros | Cons |
|---|---|---|
| Synchronous execution in API | Immediate completion | Tail latency, timeouts, cascading overload |
| Async jobs with rate limits | Fast user response, stability under spikes | Eventual completion, queue backlog, needs idempotency |

## 8. Failure scenarios & operations

The post is short, so we’ll connect the described design to typical failure modes and show how these platforms likely respond.

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Sudden 100× traffic surge | Queue depth spikes, latency SLO breaches, CPU saturation | Downstream overload, timeouts, incident | Use Async to queue + rate limit; shift ZippyDB slack; reshard hot keyspaces | Keep slack, automate scaling, run load tests |
| Downstream social graph overload | Increased errors/latency | Follow-copy jobs slow, API pressure | Async backpressure lowers execution rate | Per-service rate limits, capacity budgets, circuit breakers |
| Retry storm in async tasks | Error rate + queue growth | Amplified load, cascading failures | Exponential backoff + jitter, DLQ, reduce concurrency | Good retry policies, idempotency keys, timeouts |
| Region/cluster failure | Health checks, replication lag, leader loss | Reduced capacity, failovers | Paxos leader re-election, shard movement | Multi-region replication, DR buffers (slack) |
| Config push mistake (mapping, quotas) | Canaries, anomaly detection | Misrouted traffic, partial outage | Roll back config, SEV response | Staged rollout, validation, automated checks |
| Resharding bug | Migration metrics, consistency checks | Data loss/corruption risk | Halt migration, restore from replicas/logs | Atomic cutovers, verification, runbooks |
| Noisy neighbor in multi-tenant tier | Per-tenant SLO violations | Reduced performance for others | Enforce isolation, reallocate quotas, move tenant to dedicated tier | Strong isolation + fairness scheduling |

## 9. Critical evaluation

### What’s strong about the approach

- **It highlights the right reality:** the “secret” to a viral launch is mature shared infrastructure, not last-minute heroics.
- **Two-lever scaling is pragmatic:** slack shifting handles surprise; adding machines handles sustained growth.
- **Mapping-based resharding is a powerful pattern:** it makes massive scale changes possible without breaking clients.
- **Async turns overload into backlog:** queueing + rate limits is how you keep systems alive under unplanned spikes.

### What’s missing / ambiguous (and how to reason safely)

📄 From the source: The post is intentionally brief; details are omitted “due to space limitations.”

So we should not assume specifics like:
- exact shard sizes or replication factors for Threads keyspaces,
- exact queue technology or scheduling algorithm for Async,
- whether follow-copy uses workflows, exactly-once semantics, etc.

Instead, focus on the durable patterns that are explicitly described:
- capacity automation + multi-tenant isolation,
- online resharding via mapping indirection,
- async execution with dependency-aware rate limiting.

### Potential hidden risks (engineering perspective)

🧠 Engineering knowledge:
- **Multi-tenancy can be fragile** if isolation isn’t truly strong; surprise workloads can produce correlated peaks across tenants.
- **Async backlog can become user-visible** if “time for delivery” SLOs are missed; you need product UX that tolerates eventual completion.
- **Resharding under load is risky**; you need robust verification, rollback, and operational discipline.
- **Rate limits can hurt correctness** if business logic implicitly assumes immediate completion (e.g., notifications).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as a “viral launch readiness” case study:
- Define growth shock and why stateful systems are bottlenecks.
- Present a two-part strategy: elastic state (ZippyDB) and controlled fanout (Async).
- Emphasize operational maturity: automation, config-driven controls, incident processes.
- Call out trade-offs (latency vs consistency, async backlog vs overload).

### Follow-up questions (with model answers)

**Q1: How does mapping-based resharding avoid downtime?**  
<details><summary>Answer</summary>
By adding an indirection layer: clients hash into logical shards, then consult a live-updatable mapping to physical shards. Operators deploy the new mapping, migrate data shard-by-shard, and atomically cut over each logical shard with no client downtime.</details>

**Q2: Why isn’t “add more servers” enough during a surprise launch?**  
<details><summary>Answer</summary>
Because end-to-end capacity reallocation/approval can take days even if adding machines to a service is fast once approved. Multi-tenant slack shifting is the “immediate” lever that bridges the gap.</details>

**Q3: What’s the biggest risk with Async-style background execution?**  
<details><summary>Answer</summary>
Backlog and retries. If producers outpace downstream capacity, queues grow and delivery SLOs slip. Naive retries can amplify outages, so you need dependency-aware rate limits plus good retry hygiene and idempotency.</details>

### Common mistakes candidates make

- Treating “serverless” as the point, instead of **queueing + rate limiting + dependency protection**.
- Hand-waving resharding (“just reshard”) without explaining mapping indirection and cutover safety.
- Ignoring organizational latency (approvals, coordination) in capacity scaling.
- Forgetting user experience: async completion must be reflected in product UI/semantics.

## 11. Key insights & reusable patterns

- **Two-speed scaling:** Borrow slack immediately; add hardware for sustained growth.
- **Indirection enables change:** Logical→physical mappings let you reconfigure live systems safely.
- **Queue spikes, execute steadily:** Async fanout with rate limits prevents cascading failures.
- **Multi-tenancy needs real isolation:** Slack shifting only works if noisy neighbors are controlled.
- **Culture is part of the system:** Incident processes (SEVs) are mechanisms for fast, safe coordination.

## 12. Common misconceptions

- “Threads scaled because it was built in five months.”  
  Reality: it scaled because the infrastructure was built over **a decade** and already hardened.

- “Serverless means infinite scale.”  
  Reality: serverless systems still have downstream limits; the key is **backpressure** and **rate limits**.

- “Resharding is a one-time migration.”  
  Reality: at hyperscale, resharding is a routine operation that must be safe, automated, and fast.

- “Eventual consistency always means ‘anything can happen.’”  
  Reality: systems like ZippyDB can provide bounded staleness and strong reads depending on need.

## 13. Revision cheat sheet

- Threads launch numbers: **100M sign-ups in 5 days**, **5 months dev**, **2 days infra notice**.
- ZippyDB scaling levers:
  - Shared hardware pool + capacity automation → thousands of machines in hours (after allocation).
  - Multi-tenancy + isolation + slack → immediate burst absorption via config changes.
- ZippyDB resharding pattern:
  - hash → logical shards → mapping → physical shards
  - live mapping update + background migration + atomic cutover
- Async (XFaaS) pattern:
  - enqueue background work
  - scheduler + workers
  - retries + deadlines + rate limits + dependency-aware throttling

## 14. Self-test questions
**Q1: Why is multi-tenancy important for surprise launches?**  
<details><summary>Answer</summary>
It lets you reallocate slack capacity between keyspaces quickly via configuration changes, without waiting for new hardware allocation and rebalancing.</details>

**Q2: What is the key abstraction that makes zero-downtime resharding feasible?**  
<details><summary>Answer</summary>
An indirection layer: clients map keys to logical shards (stable), and logical shards map to physical shards (live-updatable).</details>

**Q3: In the Threads story, what problem does Async solve that ZippyDB alone cannot?**  
<details><summary>Answer</summary>
Async controls and smooths spiky, expensive work (follow-copy, celebrity fanout, notifications) via queues and rate limits so downstream services aren’t overloaded.</details>

**Q4: Why can “capacity approvals” dominate scaling timelines?**  
<details><summary>Answer</summary>
Because reallocating capacity across services is an organizational and operational process that can take days, even if technical provisioning is fast once hardware is available.</details>

**Q6: When might you move a workload off the ZippyDB wildcard tier into a dedicated tier?**  
<details><summary>Answer</summary>
When isolation requirements are stricter than what multi-tenancy can safely provide, such as extreme hotspot risk, unusual latency constraints, or operational blast-radius concerns.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Launch result | Threads got 100M+ sign-ups in first five days | 📰 intro; §2; §6.1 |
| Timeline | Threads built in five months of technical work | 📰 intro; §13 |
| Lead time | Infra teams had two days’ notice | 📰 intro; §2 |
| Key thesis | Success relied on decade of shared infrastructure | 📰 intro; §9; §11 |
| Scope note | Post covers only two components due to space | 📰 intro; §9.2 |
| ZippyDB overview | ZippyDB is a managed KV store used for counters/feed/search | 📰 ZippyDB; §3 diagram; §5.1–§5.3 |
| TAO/MySQL mention | TAO backed by MySQL used for social graph; posts/replies in that stack | 📰 ZippyDB; §4 running example; §10 Q4 |
| Fast scaling feature #1 | Common pool hardware tied into capacity management | 📰 ZippyDB; §5.1; §6.3 |
| Fast scaling feature #2 | After capacity allocation, absorb thousands machines in hours | 📰 ZippyDB; §5.1; §6.3 |
| Real scaling bottleneck | Approving/draining/adding capacity can take a couple of days | 📰 ZippyDB; §1.5; §5.1; §10 Q2 |
| Immediate absorption | Multi-tenancy + isolation enables shifting slack capacity via config | 📰 ZippyDB; §1.1; §5.1; §6.3 |
| Slack source | Slack due to unused allocations + DR buffers | 📰 ZippyDB; §5.1; §8 table |
| Short interval | Can sustain higher utilization for a couple of days | 📰 ZippyDB; §5.1; §6.3 |
| Resharding benefit | Increase sharding factor with zero downtime + correctness | 📰 resharding; §1.2; §5.9 |
| Resharding motivation | Helps scale launches even with 100× load | 📰 resharding; §6.4; §6.6 |
| Client hashing | Clients hash keys to logical shards | 📰 resharding; §1.2; §5.9 |
| Mapping indirection | Logical shards map to physical shards; mapping updated live | 📰 resharding; §5.9; §10 Q1 |
| Migration details | Hidden access keys + smart migration let atomic moves | 📰 resharding; §5.9 (with “unknown specifics” note) |
| Completion criteria | After migrating all logical shards, remove old mapping | 📰 resharding; §5.9 |
| Resharding stack | Coordinator-worker model, horizontally scalable | 📰 resharding; §5.4; §6.4 |
| Operator tooling | Emergency tools for sudden growth | 📰 resharding; §5.10 |
| Threads resharding story | Proactively resharded for 100×; completed just in time at midnight UK | 📰 resharding; §5.9; §13 |
| Async definition | Async/XFaaS is an asynchronous serverless function platform | 📰 Async; §3 diagram; §5.5 |
| Async scale numbers | Trillions calls/day on 100k+ servers; multi-language | 📰 Async; §5.11; Keywords table |
| Async abstractions | Abstracts deploy/queue/schedule/scale/DR | 📰 Async; §5.11; §8 |
| Async guarantees | Retries, time for delivery, rate limits, capacity accountability | 📰 Async; §5.11; Keywords table |
| Threads onboarding use | Follow Instagram graph executed via Async to avoid blocking | 📰 Async; §4 sequence; §5.6 |
| Compute intensity | Follow-copy is computationally expensive | 📰 Async; §5.12 |
| Scale challenge | Doing this for 100M users in five days needs huge processing | 📰 Async; §6; §5.12 |
| Celebrity spike | Millions queued to follow celebrities; follow + notifications in Async | 📰 Async; §5.7; §8 |
| Async underestimation | Job volume was orders of magnitude higher than expected | 📰 Async; §5.11; §5.14 |
| Async response | Absorbed load by queueing, controlled execution | 📰 Async; §1.4; §5.5 |
| Rate limiting purpose | Rate limits protected downstream services | 📰 Async; §1.4; §5.11; §8 |
| Auto adjustment | Adjusted flow to match capacity of Async + dependencies without manual work | 📰 Async; §5.14; §6.5 |
| Culture note | Shared infra + automation enabled smooth scaling | 📰 culture; §3; §11 |
| SEV mention | SEV incident management culture helped coordination | 📰 culture; §5.9; §11 |

## References

- Meta Engineering: [How Meta built the infrastructure for Threads](https://engineering.fb.com/2023/12/19/core-infra/how-meta-built-the-infrastructure-for-threads/)
- Meta Engineering: [How we built a general purpose key value store for Facebook with ZippyDB](https://engineering.fb.com/2021/08/06/core-infra/zippydb/)
- RocksDB: [RocksDB GitHub repository](https://github.com/facebook/rocksdb)
- Paxos: [Paxos Made Simple (Lamport)](https://lamport.azurewebsites.net/pubs/paxos-simple.pdf)
