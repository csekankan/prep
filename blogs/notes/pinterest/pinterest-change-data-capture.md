# Change Data Capture at Pinterest — Explained

> **Source:** [Change Data Capture at Pinterest](https://medium.com/pinterest-engineering/change-data-capture-at-pinterest-7e4c357ac527) · Pinterest Engineering · 2024-11-18  
> **Related sources used:** [Debezium MySQL connector docs](https://debezium.io/documentation/reference/stable/connectors/mysql.html) · [Apache Kafka Connect worker configs](https://kafka.apache.org/44/configuration/kafka-connect-configs/) · [MySQL binary log formats](https://dev.mysql.com/doc/refman/8.4/en/binary-log-setting.html) · [KAFKA-9841 JIRA](https://issues.apache.org/jira/browse/KAFKA-9841) · [Kafka PR for KAFKA-9841](https://github.com/apache/kafka/pull/8453)  
> **Access notes:** The Medium post was accessible, but it is **high-level** about MySQL/binlog/snapshot internals; those details are filled in using official Debezium/Kafka/MySQL docs and are labeled 🧠. Attempts to fetch common Medium mirrors (scribe/freedium) failed (404/500).  
> **Reading time:** ~70 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Pinterest wanted **one generic Change Data Capture (CDC) platform** for all of their online databases. Before this effort, many teams had implemented separate CDC solutions for specific use cases, which caused inconsistent behavior, unclear ownership, and reliability issues.

📄 From the source: CDC here means **continuously capturing database changes** (inserts/updates/deletes) and publishing them as a stream so downstream systems can react quickly without repeatedly doing full reloads.

### What they built (and what they avoided)

📄 From the source: They chose to build “Generic CDC” on **Red Hat Debezium** (the CDC connector) and **Apache Kafka Connect** (the framework that runs connectors across a fleet of workers).

📄 From the source: Their database architecture is extremely sharded. A single large database can have on the order of **~10,000 shards**. While Debezium’s MySQL connector works well for one shard, operating it at Pinterest scale means running and managing **thousands of connectors/tasks**.

📄 From the source: They considered modifying Debezium itself to directly support distributed databases, but rejected the idea because custom logic would make **future Debezium upgrades** painful (they mention hitting similar “upgrade friction” with other open-source software, like Apache Maxwell).

📄 From the source: Their core architectural choice was to **separate control plane and data plane** instead of forking Debezium.

### Architecture, step by step

📄 From the source: **Control plane**

1. Runs on a **single host** in an AWS Auto Scaling Group with **min=1, max=1**, so it is automatically reprovisioned if the host disappears (e.g., EC2 events).
2. Runs a scheduled reconciliation loop (📄 they use **~1 minute**).
3. Each loop:
   - Reads “connector config” plus **Apache ZooKeeper** data describing the database topology to compute the **ideal state** (which connectors should exist and with what configuration).
   - Calls the **Kafka Connect REST API** to fetch the **current state** (running connector status + configuration).
   - Diffs ideal vs current and takes actions: create connectors for new shards, update configs, and try to fix failed connectors.
   - Emits enriched metrics so users/operators can monitor health and performance.

📄 From the source: **Data plane**

1. Runs Kafka Connect in distributed mode on a dedicated cluster (separate ASG) with enough machines to spread load across **three Availability Zones (AZs)**.
2. All hosts join the same Connect cluster; each host runs multiple Debezium connectors, and each connector is responsible for **one shard**.
3. Connectors read shard changes and write CDC data into **preconfigured Kafka topics** for user consumption.
4. Kafka Connect also stores its own metadata in **internal Kafka topics** (configs/offsets/status) and uses Kafka brokers for coordination (leader election, task assignment).

### Production issues they hit at scale (and the concrete fixes)

1) **Scalability backlogs causing OOM**

📄 From the source: For very high-throughput datasets (they mention “millions of QPS” and “TBs of data per day”), CDC tasks could fall behind, build a backlog, and hit **out-of-memory (OOM)** errors.

📄 From the source: Mitigations included:

- **Bootstrapping** tasks so they can start from the **latest offset** (avoiding replaying huge backlogs).
- **Rate limiting** to reduce the OOM risk for running tasks.

2) **Kafka Connect rebalance storms at ~3,000 connectors**

📄 From the source: When they ramped up to around **~3,000 connectors** in one Connect cluster, they observed continuous task shifting rather than stable balancing. In the worst case, connectors could end up concentrated on a single host, which increased deployment/failover latency and raised the risk of duplication.

📄 From the source: Root cause was a too-short default timeout (the framework didn’t wait long enough before reassigning tasks). Fix: set `rebalance.timeout.ms` to **10 minutes** to stabilize rebalances.

3) **Failover recovery taking 2+ hours**

📄 From the source: Deploys in their KV Store clusters could take **2+ hours**, which also led to **2+ hour leader failovers**. Tasks would fail talking to an outdated leader; the control plane would delete/recreate them; and the system would repeatedly rebalance for the whole window.

📄 From the source: Fix: let CDC workers handle shard discovery and failover, reducing failover recovery latency to **sub-minute** and minimizing rebalances.

4) **Duplicate tasks (KAFKA-9841) driving CPU to 99%**

📄 From the source: With **500+ connector tasks**, they saw “duplicate tasks” (multiple hosts running the same task), which caused duplicate data, uneven load, constant rebalances, and **~99% CPU**.

📄 From the source: They cite Kafka bug **KAFKA-9841**. They describe that for an expected **3,000 tasks**, the running task count fluctuated between **1,000 and 6,000**, because each task could be running on **2–3 hosts** simultaneously.

📄 From the source: Fix: upgrade Kafka/Connect to a version with the bug fixes (they mention upgrading to **Kafka 2.8.2**) and keep the longer rebalance timeout. After the fixes:

- each task ran on a single host again,
- total running tasks stabilized at **3,000**,
- CPU stabilized at **~45%**.

### Next steps

📄 From the source: They plan to:

- Improve scalability (targeting **hundreds of TB/day** throughput and supporting **millions of QPS**).
- Use CDC for **disaster recovery** by replicating data across regions.
- Build **near real-time database ingestion** using CDC.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Pinterest | The company describing their internal “Generic CDC” platform. |
| CDC (Change Data Capture) | Emitting a continuous stream of row-level DB changes (insert/update/delete) for downstream consumption. |
| Generic CDC | Pinterest’s standardized CDC solution meant to replace many team-specific CDC pipelines. |
| Online databases | Production request-serving databases; the CDC platform is intended to capture their changes with low latency. |
| Shard | One partitioned DB unit; a large Pinterest DB can have ~10,000 shards. |
| Distributed database setup | A topology where data is spread across many shards with changing endpoints/leaders. |
| Red Hat Debezium | Open-source CDC connector framework used as the basis for capturing DB changes. |
| Debezium connector | A runnable CDC worker that reads DB change logs and writes change events to Kafka. |
| Debezium MySQL connector | The Debezium connector that reads MySQL binlogs and converts them into Kafka events. |
| Apache Maxwell | Another open-source MySQL CDC tool mentioned as an example where customization can make upgrades hard. |
| Apache Kafka | The streaming platform used to store CDC events and to coordinate Kafka Connect. |
| Kafka topic | The append-only log abstraction in Kafka; used for CDC event data and for Kafka Connect internal state. |
| Apache Kafka Connect | The distributed framework that runs connectors/tasks across many worker machines. |
| Kafka Connect distributed mode | A mode where many workers join one cluster and tasks can move between workers during rebalances. |
| Connector | A Kafka Connect job with configuration; here, typically one connector maps to one shard. |
| Task | The runtime unit of work under a connector; task counts are in the thousands at Pinterest. |
| Control plane | The reconciler service that decides what connectors should run and fixes drift/failures. |
| Data plane | The Kafka Connect worker fleet that actually runs the Debezium connectors and streams data. |
| Control-plane reconciliation loop | The periodic job that computes ideal state, compares it to current state, and applies changes. |
| Ideal state | The desired set of connectors + configs implied by DB topology plus user configuration. |
| Current state | The connectors/tasks/configs currently running in the Kafka Connect cluster. |
| Kafka Connect REST API | The management API the control plane uses to list/create/update connectors and fetch status. |
| Apache ZooKeeper | A coordination system used here as a source of DB topology information for shard discovery. |
| AWS Auto Scaling Group (ASG) | AWS mechanism used to run the control plane (single instance) and Kafka Connect workers with auto-reprovisioning. |
| Amazon EC2 | The compute instances used by the ASGs. |
| Availability Zone (AZ) | An AWS zone; Pinterest spreads Kafka Connect workers across 3 AZs for resilience. |
| At-least-once processing | A guarantee that avoids loss but allows duplicates; downstream must handle dedup/idempotency. |
| Exactly-once | A stronger guarantee that forbids duplicates end-to-end; contrasted with at-least-once. |
| Offset | A position marker so a connector can resume from the right point in a stream/log. |
| Bootstrapping (start from latest) | Starting a connector from the newest offset to avoid backlog processing, at the cost of skipping history. |
| Rate limiting | Limiting throughput to keep CDC tasks stable (e.g., avoid OOM under backlog or spikes). |
| Backlog | Accumulated unprocessed change events when CDC falls behind the source DB’s change rate. |
| OOM (out-of-memory) | A failure mode where CDC tasks run out of memory, often due to buffering/backlog. |
| QPS | Queries per second; used in the blog to describe very high traffic datasets. |
| Kafka Connect rebalance | Task reassignment events across workers; can thrash at large scale without tuning. |
| Heartbeat timeout | A timing parameter in distributed coordination; if too short, workers can be considered dead and rebalances repeat. |
| `rebalance.timeout.ms` | Kafka/Connect setting controlling how long rebalances wait; Pinterest increased it to 10 minutes. |
| Failover | Switching to a new DB leader/endpoint; CDC must follow the leader to keep streaming changes. |
| KV Store clusters | Pinterest’s internal storage clusters mentioned as an environment where long deploys affected leader failover. |
| Duplicate tasks | A failure where the same task runs on multiple workers concurrently, causing duplicate data and high CPU. |
| KAFKA-9841 | A Kafka/Connect bug cited as a cause of duplicate task behavior at scale. |
| Kafka upgrade | The action Pinterest took to get bug fixes (they mention Kafka 2.8.2) and stabilize Connect behavior. |
| Metrics / monitoring | Observability signals emitted by the control plane to help operators detect failures, drift, lag, and rebalance issues. |
| Load balancing | Keeping connector tasks evenly distributed across workers/hosts so no single machine becomes overloaded. |

## TL;DR (5 bullets max)

- 📄 Pinterest built a **generic CDC platform** on **Debezium** + **Kafka Connect** to capture changes from highly sharded online DBs into Kafka topics with low latency and at-least-once delivery.
- 📄 The key architectural move is **control plane / data plane separation**: a small reconciler decides which connectors should run for which shards; Kafka Connect workers run them.
- 📄 At their scale (thousands of connectors/tasks), Kafka Connect’s **rebalance behavior** and **duplicate task bugs** became real production hazards; tuning `rebalance.timeout.ms` and upgrading Kafka fixed major issues (including KAFKA-9841).
- 🧠 Correct CDC requires precise handling of **snapshotting**, **binlog offsets**, **schema history**, and **ordering**; Debezium provides these via snapshots + binlog streaming + a schema history topic.
- 🧠 “At-least-once CDC” means you must design downstream **idempotency/dedup** (e.g., primary-key upserts + source offsets/GTIDs).

## 1. Prerequisites — concepts you need first

- **CDC (Change Data Capture)**: pattern to emit a stream of row-level changes (insert/update/delete) from a database. (📄)
- **MySQL binlog**: append-only log of changes used for replication; Debezium reads it. (🧠; see MySQL docs)
- **Row-based logging (`binlog_format=ROW`)**: binlog records row changes as events (default in modern MySQL). DDL remains statement-based. (🧠; MySQL docs)
- **Debezium**: open-source CDC connectors; the MySQL connector snapshots tables, then streams binlog. (📄 + 🧠; Debezium docs)
- **Kafka Connect (distributed mode)**: framework to run connectors across workers; uses internal topics for config/offset/status and consumer-group style rebalancing. (🧠; Kafka docs)
- **Shard**: a horizontal partition of a dataset into many independent DB instances. Pinterest describes some DBs with ~10,000 shards. (📄)
- **At-least-once vs exactly-once**: at-least-once can duplicate events; exactly-once forbids duplicates (usually by stronger coordination/transactions). Pinterest targets at-least-once. (📄 + 🧠)

## 2. The problem

### Context and requirements

- 📄 Pinterest had many isolated CDC implementations across teams, with inconsistent behavior and unclear ownership.
- 📄 Their online DB topology is **highly distributed** (sharded); some DBs have ~10,000 shards.
- 📄 They wanted a generic solution that is:
  - reliable and low-latency (near real-time),
  - scalable across thousands of shards/connectors,
  - configurable + monitorable,
  - minimally invasive to upstream databases.

### Why “just run Debezium per shard” breaks

Debezium MySQL connector works well for a single MySQL instance. But at Pinterest’s shard scale:

- 📄 **Operational sprawl**: thousands of connectors need lifecycle management.
- 📄 **Compute placement & balance**: workers must spread connectors evenly across AZs/hosts.
- 📄 **Framework behaviors become bottlenecks**: Kafka Connect rebalances, timeouts, and bugs become production issues at 3k+ tasks.
- 🧠 **CDC correctness details** matter:
  - snapshots must be consistent,
  - binlog offsets must be tracked durably,
  - schema changes must be replayable,
  - ordering guarantees must be understood.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph CP["Control plane (reconciler)"]
    ZK["#quot;ZooKeeper (DB topology)#quot;"] --> IDEAL["#quot;Ideal state (shard -> connector config)#quot;"]
    CONF["#quot;Connector config store#quot;"] --> IDEAL
    IDEAL --> DIFF["#quot;Diff: ideal vs current#quot;"]
  end

  subgraph DP["Data plane (Kafka Connect cluster)"]
    W1["#quot;Connect worker (AZ-a)#quot;"] --- W2["#quot;Connect worker (AZ-b)#quot;"]
    W2 --- W3["#quot;Connect worker (AZ-c)#quot;"]
    W1 --> C1["#quot;Debezium connector (shard 101)#quot;"]
    W2 --> C2["#quot;Debezium connector (shard 102)#quot;"]
    W3 --> C3["#quot;Debezium connector (shard 103)#quot;"]
  end

  CP -->|"#quot;Kafka Connect REST API#quot;"| DP
  DB["#quot;Sharded MySQL clusters#quot;"] -->|"#quot;binlog#quot;"| DP
  DP --> K["#quot;Kafka topics (CDC events)#quot;"]
  DP --> INT["#quot;Connect internal topics\n(config/offset/status)#quot;"]
```

One-paragraph explanation:

- 📄 Pinterest runs Kafka Connect in distributed mode as a **data plane** (many workers, across AZs). Each shard maps to a Debezium connector that reads binlog and writes change events into Kafka. A separate **control plane** periodically computes the “ideal” connector set from shard topology (ZooKeeper + config) and reconciles it against what Kafka Connect is currently running via the Connect REST API.

## 4. How it works — step by step

### Running example: one MySQL shard, one table

💭 Hypothetical shard `userdb_shard_42` has table:

```sql
CREATE TABLE pins (
  pin_id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  title VARCHAR(255) NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL
);
```

User updates `pin_id=9` title from `"Dogs"` → `"Dogs (cute)"`.

### 4.1 Data plane: Debezium connector emits a change event

1. 🧠 **MySQL writes to the binlog**
   - With `binlog_format=ROW`, row changes are recorded as row events; DDL is statement-based. (MySQL docs)
2. 🧠 **Debezium (source task) reads binlog**
   - Connector starts with an initial snapshot if needed, then streams binlog. (Debezium docs)
3. 🧠 **Debezium constructs a change event**
   - Includes `before` and `after` (for updates), plus “source” metadata (server id, binlog file/pos or GTID, timestamp).
4. 🧠 **Kafka Connect source task produces to Kafka**
   - Records go to topic(s) such as `"cdc.userdb_shard_42.pins"` with key = primary key and value = change envelope.
   - Connect also records offsets in its **offset storage topic** so it can resume exactly from the last processed binlog position. (Kafka Connect docs)

💭 Typical Debezium event shape (simplified):

```json
{
  "key": {"pin_id": 9},
  "value": {
    "before": {"pin_id": 9, "title": "Dogs"},
    "after": {"pin_id": 9, "title": "Dogs (cute)"},
    "op": "u",
    "source": {
      "db": "userdb_shard_42",
      "table": "pins",
      "file": "mysql-bin.003912",
      "pos": 19483011,
      "gtid": "3E11FA47-71CA-11E1-9E33-C80AA9429562:1234567"
    },
    "ts_ms": 1731900000123
  }
}
```

### 4.2 Control plane: reconcile desired connectors

1. 📄 Periodically (e.g., every minute), control plane reads:
   - connector configuration (what datasets/users want),
   - ZooKeeper topology (which shards exist + leader endpoints).
2. 📄 Control plane calls Kafka Connect REST API to get current connector set/status/config.
3. 📄 It diffs “ideal vs current” and then:
   - creates connectors for new shards,
   - updates configs for changed shards,
   - attempts to fix failed connectors.
4. 📄 It emits enriched metrics for monitoring.

### 4.3 Ordering guarantees (and what you *don’t* get)

- 🧠 **Within one shard (one MySQL instance)**: binlog order defines a total order of committed transactions; Debezium emits events in that order per connector task.
- 🧠 **Across shards**: there is no inherent global order. If you need a global order, you must define it (e.g., per-entity routing, or downstream reordering by timestamp/GTID) and accept tradeoffs.
- 🧠 **Within a Kafka partition**: Kafka preserves order. So if you key by primary key, you get per-key order *within a shard topic partition*.

## 5. Deep dive — internals

### 5.1 Kafka Connect distributed mode: why rebalancing becomes a core risk

🧠 In distributed mode, all workers in the same Connect cluster share internal topics:

- `config.storage.topic`: connector + task configs (must be **1 partition**)
- `offset.storage.topic`: source offsets
- `status.storage.topic`: connector/task status

All workers with the same `group.id` coordinate via Kafka consumer-group protocols. (Kafka docs)

📄 Pinterest observed that as connector count ramped (~3,000 tasks), Kafka Connect “continually shifted connectors between hosts,” sometimes concentrating them on one host, causing high latency and risk of duplicates.

🧠 Why the timeout tuning matters:

- `rebalance.timeout.ms` bounds how long workers have to join after a rebalance begins. Default is 60s. (Kafka docs)
- If workers are slow (GC, CPU saturation, network jitter, huge assignment state), they can miss the window and trigger repeated rebalances (“rebalance storm”).

📄 Their fix: increase `rebalance.timeout.ms` to 10 minutes.

### 5.2 Duplicate tasks: KAFKA-9841 and at-least-once amplification

📄 Pinterest hit a case where tasks ran on 2–3 hosts at once (“duplicate tasks”), driving CPU to ~99% and causing duplicate data.

📄 They reference Kafka bug **KAFKA-9841**.

🧠 What KAFKA-9841 is (from Apache Kafka):

- A “zombie” worker can rejoin the group with an **old generation assignment**; the leader sees duplicates but does not revoke them, so connector/task duplication persists. ([KAFKA-9841](https://issues.apache.org/jira/browse/KAFKA-9841), [PR #8453](https://github.com/apache/kafka/pull/8453))

📄 Their fix: upgrade Kafka/Connect version with the bug fix + increase rebalance timeout (they also mention upgrading and bug fixes).

### 5.3 Debezium MySQL: snapshot + binlog streaming + schema history

Pinterest’s post does not go deep into these internals, but if you are building CDC on Debezium, these are “table-stakes” mechanisms:

- 🧠 **Initial snapshot**
  - Default `snapshot.mode=initial`: on first startup, take a consistent snapshot of tables, then continue from a binlog position. (Debezium docs)
  - Snapshot involves locks depending on mode; Debezium supports workflows when global read locks are not allowed. (Debezium docs)
- 🧠 **Offsets**
  - Connector resumes from stored offsets (binlog file/pos or GTID sets, depending on config). (Debezium + Connect offset topics)
- 🧠 **Schema history**
  - MySQL binlog contains DDL; Debezium parses DDL and records it along with the binlog position into a **schema history topic** to reconstruct past schemas after restart. (Debezium docs)

Why this matters:

- If you restart from an old binlog position, you must know what the schema was *at that point in the log*, not the schema “now.”

### 5.4 Bootstrapping “from latest”: correctness vs survivability tradeoff

📄 Pinterest observed OOM in CDC tasks when processing backlogs for high-QPS datasets. Their mitigation included “bootstrapping to start from the latest offset” and rate limiting.

🧠 Interpretations (since the post doesn’t provide full details):

- Starting from “latest” reduces backlog processing and memory pressure, but **skips history**.
- This can be acceptable for use cases that only need “future changes,” or when there is a separate bulk load path (DB dump / snapshot) that provides the baseline.

💭 A common production pattern:

1. Bulk snapshot load (consistent baseline) → sink.
2. Start CDC from binlog position captured at snapshot boundary.

If you cannot do (1), “start from latest” means the sink is incomplete by definition.

### 5.5 Minimizing upstream DB impact

📄 Pinterest highlights minimizing impact on upstream databases.

🧠 Concrete levers you typically use with MySQL CDC:

- Ensure `binlog_format=ROW` (better correctness for CDC consumers).
- Make Debezium use replicas (read-only) when possible to avoid load on primaries (depends on topology).
- Tune snapshot locking strategy; avoid long global read locks in high-write systems. (Debezium snapshot modes)
- Rate-limit connector emission / internal queue sizes to cap memory and DB read pressure.

## 6. Scaling & performance math

Pinterest gives qualitative scale indicators (and a few explicit counts). Here’s back-of-envelope sizing to reason about bottlenecks.

### 6.1 Connector/task counts

- 📄 They mention ramping to ~3,000 connector tasks in a cluster.
- 📄 They mention some DBs have ~10,000 shards.

💭 Suppose:

- 1 connector ↔ 1 shard.
- Each connector has 1 task.
- Each task uses ~250 MB RSS baseline (JVM + buffers + schema cache + connector overhead). (**Hypothetical**; varies widely.)

Then 3,000 tasks would imply \(3000 \times 0.25\text{ GB} = 750\text{ GB}\) of memory across the Connect fleet. That’s feasible, but only if tasks are well-balanced and you avoid duplication.

### 6.2 Backlog → OOM mechanism (why it happens)

🧠 OOM in source connectors under backlog commonly comes from:

- internal queues buffering records because producer can’t keep up (Kafka slow, throttling),
- large change events (wide rows, large blobs),
- schema history/metadata growth,
- GC pressure (many short-lived objects per event).

💭 If a shard produces 50k changes/s and a connector falls behind by 10 minutes, that’s \(50{,}000 \times 600 = 30\text{ M}\) events to catch up. Even if you don’t buffer them all, many systems accumulate state that grows with lag (retries, batching, offsets, outstanding produces).

Pinterest’s mitigations (📄): start from latest + rate limit.

## 7. Design decisions & alternatives

### 7.1 Control plane / data plane separation

- 📄 Pinterest chose not to modify Debezium itself (upgrade burden risk).
- 📄 They instead built a separate control plane to make off-the-shelf Debezium fit a sharded topology.

Alternatives:

- 🧠 Fork Debezium: tight integration, but expensive long-term maintenance; upgrades become painful.
- 🧠 Use Maxwell or other CDC engines: different tradeoffs; still needs shard orchestration and correctness auditing.
- 🧠 Managed CDC (Datastream, DMS, etc.): reduces ops burden but can constrain topology and feature needs (latency, transforms, auditability).

### 7.2 Topic strategy (common options)

💭 (Not specified in the post; patterns you’ll choose explicitly.)

- One topic per shard-table: many topics; cleaner isolation; heavy metadata/admin.
- One topic per logical table across shards: fewer topics; requires careful keying and metadata fields (shard_id) to avoid collisions.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Kafka Connect rebalance storm | Rising rebalance count; task churn; latency spikes | Missed SLAs; duplicate emission risk | 📄 Increase `rebalance.timeout.ms`; reduce worker load | Capacity headroom; tune session/heartbeat; stagger deploys |
| Duplicate tasks (KAFKA-9841 class) | Same task running on multiple workers; CPU 99% | Duplicate events; resource collapse | 📄 Upgrade Kafka/Connect; revoke duplicates | Use versions with fix; monitor “running tasks vs expected” |
| Binlog purged before catch-up | Connector errors “offset not found” | Data gap or forced resnapshot | Run snapshot/when_needed (🧠) or stop-the-world recovery | Set binlog retention; monitor lag vs retention |
| Control plane down | No new shard discovery; no remediation | Drift between ideal/current | Reprovision CP (ASG min=1) (📄) | HA CP (active-passive); idempotent reconcile |
| Shard leader changes | Connector points at stale leader | Task failures; churn | 📄 Let workers handle shard discovery/failover | Integrate topology updates; faster metadata propagation |

## 9. Critical evaluation

- **Strengths**
  - 📄 Uses mature components (Debezium + Kafka Connect) without forking.
  - 📄 Clear separation of “orchestration logic” (control plane) from “CDC mechanics” (data plane).
  - 🧠 Aligns with how sharded systems scale: make shard→connector mapping explicit and reconcilable.

- **Weaknesses / hidden assumptions**
  - 📄 Heavy reliance on Kafka Connect’s stability at extreme task counts; you inherit its failure modes.
  - 🧠 “At-least-once” is not enough alone: without downstream dedup, duplicates become data quality incidents.
  - 🧠 Bootstrapping “from latest” can silently create incomplete sinks unless paired with baseline load.

- **Improvements (hypothetical)**
  - 💭 Explicit idempotency contract: require sinks to use `(primary_key, source_offset/gtid)` dedup.
  - 💭 Separate clusters per dataset class (hot vs cold) to reduce blast radius of rebalances.
  - 💭 Use Connect’s newer exactly-once support for source connectors where possible (tradeoffs: transaction overhead, operational complexity). (🧠; see Kafka Connect configs mention EOS capabilities)

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame the system as “CDC for a sharded topology”:

- 📄 Requirements: low-latency, scalable across 10k shards, minimal DB impact, consistent operations/ownership.
- 📄 High-level design: Connect cluster (data plane) + reconciler (control plane) + Kafka topics.
- 🧠 Correctness: snapshot boundary + offsets + schema history; ordering is per shard/key, not global.
- Production lessons: rebalancing/duplication, timeouts, and monitoring are first-class.

### Follow-up questions with model answers

- **Q: What ordering does CDC provide?**  
  🧠 Per shard: binlog order. Per Kafka partition: partition order. Cross-shard: no global order unless you impose one downstream.

- **Q: Where do duplicates come from?**  
  📄 Kafka Connect duplicate tasks (bugs/rebalance issues) and at-least-once retries can both cause duplicates. Downstream must be idempotent.

- **Q: How do you do an initial load without huge locks?**  
  🧠 Use Debezium snapshot modes/locking strategies; or do a separate bulk load + start CDC from a captured binlog position; ensure schema history correctness.

- **Q: Why a control plane?**  
  📄 Because shard topology changes; you need desired-state reconciliation to create/update/fix connectors continuously.

### Common mistakes

- Treating “CDC platform” as only a connector deployment problem; ignoring offset/snapshot/schema semantics.
- Ignoring Kafka Connect group management/rebalance behavior at high connector counts.
- Assuming “at-least-once” is “good enough” without a dedup story.

## 11. Key insights & reusable patterns

- 📄 **Desired-state reconciliation** (control plane) is a scalable way to manage thousands of connectors.
- 🧠 CDC correctness rests on **snapshot boundaries + offsets + schema history**.
- 🧠 In distributed data capture, you must be explicit about **ordering scope** (per shard, per key, global).

## 12. Common misconceptions

- “CDC events are always exactly once.”  
  📄 Pinterest explicitly targets at-least-once; duplicates must be handled.

- “Kafka Connect just balances tasks evenly.”  
  📄 At scale, timeouts and group dynamics can cause severe imbalance without tuning.

## 13. Revision cheat sheet

- **Control plane**: compute ideal connector set (from config + topology) → reconcile via Connect REST API
- **Data plane**: Kafka Connect distributed cluster running Debezium connectors per shard
- **Connect internal topics**: config/offset/status
- **Key tuning**: `rebalance.timeout.ms` (Pinterest raised to 10 minutes)
- **Known bug**: KAFKA-9841 can cause duplicate tasks if using affected versions
- **Correctness pillars**: snapshot, offsets, schema history, ordering scope

## 14. Self-test questions

1) Why did Pinterest separate control plane and data plane?  
<details><summary>Answer</summary>
📄 To avoid forking Debezium while still supporting a highly sharded topology. The control plane reconciles desired connectors/configs per shard using topology data and the Connect API, while the data plane is a scalable Connect cluster that actually runs Debezium tasks.
</details>

2) What does `rebalance.timeout.ms` control in Kafka Connect distributed mode, and why can raising it help?  
<details><summary>Answer</summary>
🧠 It bounds how long workers have to join after a rebalance begins. At large task counts, joins/assignment and task shutdown/start can exceed the default, triggering repeated rebalances and task churn. Increasing it reduces “rebalance storms” at the cost of slower failure detection/reassignment.
</details>

3) What is the difference between ordering within a shard vs across shards?  
<details><summary>Answer</summary>
🧠 Within a shard, binlog provides a total order of committed transactions, and Debezium emits in that order. Across shards there is no global order unless you define one downstream; you only get per-shard/per-key ordering.
</details>

## References

- Pinterest Engineering — [Change Data Capture at Pinterest](https://medium.com/pinterest-engineering/change-data-capture-at-pinterest-7e4c357ac527)
- Debezium — [MySQL connector documentation](https://debezium.io/documentation/reference/stable/connectors/mysql.html)
- MySQL — [Setting the binary log format](https://dev.mysql.com/doc/refman/8.4/en/binary-log-setting.html)
- Apache Kafka — [Kafka Connect worker configuration](https://kafka.apache.org/44/configuration/kafka-connect-configs/)
- Apache Kafka JIRA — [KAFKA-9841](https://issues.apache.org/jira/browse/KAFKA-9841)
- Apache Kafka (GitHub) — [Fix PR for KAFKA-9841](https://github.com/apache/kafka/pull/8453)

