# Scaling Datastores at Slack with Vitess — Explained

> **Source:** [Scaling Datastores at Slack with Vitess](https://slack.engineering/scaling-datastores-at-slack-with-vitess/) · Slack Engineering · 2020-12-01
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** [Vitess docs — What is Vitess?](https://vitess.io/docs/25.0/overview/whatisvitess/) · [Vitess docs — What is VTGate and how does it work?](https://vitess.io/docs/faq/getting-started/components/what-is-vtgate-and-how-does-it-work/)
> **Access notes:** The article was accessible. I used a text-proxy view to reliably capture image links and captions.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Slack used **MySQL** “from the very beginning” as the storage engine for essentially all product data. Their earliest production setup used **active-active MySQL** (multi-primary replication) for high availability.

📄 From the source: By 2016, Slack was already at **hundreds of thousands of MySQL queries per second** and **thousands of sharded MySQL hosts**. The team felt the original “workspace-sharded” data model was becoming a drag on both product velocity and operational scalability.

📄 From the source: In the original architecture, Slack had three “primary database clusters”:

- 📄 From the source: **Shards**: these held customer/workspace-tied data (messages, channels, DMs). The partitioning key was **workspace id**. All data for a given workspace lived on the same shard.
- 📄 From the source: **Metadata cluster**: a lookup table mapping workspace id → shard id. To route a request, the app first queried metadata, then connected to the shard.
- 📄 From the source: **Kitchen sink cluster**: everything important that wasn’t tied to a workspace id (example: app directory).

📄 From the source: The sharding/routing logic lived in Slack’s monolith application, “**webapp**”. “webapp” looked up the workspace’s shard, then opened a connection directly to that shard.

📄 From the source: Each shard was provisioned with **at least two MySQL instances in different datacenters**, using **asynchronous replication** between them.

📄 From the source: This active-active layout had real benefits:

- 📄 From the source: **High availability**: the app picked one side via hashing, and retried the other side on connection failures. Both sides could do reads and writes.
- 📄 From the source: **High product-development velocity**: “all workspace data on one host” was intuitive to build on.
- 📄 From the source: **Easy to debug**: map a customer report to a database host quickly.
- 📄 From the source: **Easy to scale… until it wasn’t**: you could add shards, but you could not handle “a single team” whose data no longer fit on even the biggest shard host.

📄 From the source: As Slack grew, disadvantages started to dominate:

- 📄 From the source: **Scale limits per customer**: large customers saturated their single “workspace shard”.
- 📄 From the source: **Stuck to one data model**: new products (Enterprise Grid, Slack Connect) violated “all data for a team on one shard” assumptions, increasing complexity and sometimes hurting performance.
- 📄 From the source: **Hot spots + underutilization**: a small number of large customers became hot shards, while the “long tail” was over-provisioned and underutilized because splitting/moving workspaces was hard.
- 📄 From the source: **Blast radius**: if a shard went down, every workspace on that shard experienced a full Slack outage. Slack wanted to isolate workloads so that a “second tier feature” outage could not take down “message sending”.
- 📄 From the source: **Operations burden**: this was not a standard MySQL topology. Slack had to build lots of internal tooling, and couldn’t safely introduce replicas without reworking routing.

📄 From the source: Slack’s core requirement was to keep using **MySQL** (and “years of operational practices” built around it), but get a more flexible sharding model and better operability. They mostly ruled out NoSQL systems (DynamoDB, Cassandra) and “NewSQL” systems (Spanner, CockroachDB) because moving away from MySQL/relational semantics would be too disruptive at their scale and with their query surface area.

📄 From the source: The team considered “evolving in place” by making the application more sharding-aware (e.g., changing the partitioning key from workspace id to channel id). But they found heavy coupling between application logic and storage layout assumptions, plus it wouldn’t solve key operational problems like safe use of replicas or long-term horizontal scaling under surprising hot write load.

📄 From the source: They discovered **Vitess**, which they describe as “a database clustering system for horizontal scaling of MySQL.” Vitess appealed because it:

- 📄 From the source: Keeps MySQL as the storage engine (compatibility + trust).
- 📄 From the source: Adds flexible sharding without embedding routing logic into the application.
- 📄 From the source: Improves operability: automatic failovers, backups, topology tracking via a lock/metadata service, and making the app “blissfully ignorant” of database topology.
- 📄 From the source: Is open source (Go) and extensible; Slack expected to modify it and did.

📄 From the source: Slack built a production prototype first. Their end-to-end test case was a small feature: “integrating an RSS feed into a Slack channel.”

📄 From the source: To make that work, they had to rework a lot of “datastore platform” plumbing:

- provisioning deployments
- service discovery
- backup/restore
- topology management
- credentials
- application integration for routing queries to Vitess
- a generic backfill system to clone tables while doing **double-writes**
- a parallel **double-read diffing** system to ensure semantics matched legacy

📄 From the source: That prototype convinced them because it worked, had better performance characteristics, was simpler to operate/scale, and delivered resilience/reliability.

📄 From the source: They also found gaps in Vitess for Slack-specific needs, and invested engineering effort to close them. The blog highlights contributions such as:

- topology metadata service scalability “across isolation regions”
- closing gaps in “full MySQL query compatibility” (links to PRs/issues)
- new tools for migrations into Vitess
- load testing + introspection tools
- better integrations with Prometheus, Orchestrator, and Percona xtrabackup

📄 From the source: Timeline and scale:

- Migration began in **2017**.
- By December 2020, Vitess served **99% of Slack’s overall query load**, with expected full migration “by the end of 2020”.
- Slack served **2.3 million QPS at peak**: **2.0M reads** + **300K writes**.
- Slack reported **median query latency 2 ms** and **p99 latency 11 ms**.

📄 From the source: Vitess was not just a scalability fix. It also enabled new product areas:

- Slack Connect and international data residency.
- International data residency ran Vitess clusters in **six total regions**, and Vitess let product engineers ignore data locality details (Vitess “abstracted” region locality).

📄 From the source: In March 2020, Slack saw a “one week” period where QPS increased by **50%**. They scaled one of their busiest keyspaces horizontally using Vitess **splitting workflows**. They claim that without resharding + Vitess they could not have scaled “at all” for their largest customers without downtime.

📄 From the source: By late 2020 they ran “multiple Vitess clusters” with “dozens of keyspaces” across geographic regions. Vitess served both the main monolith and other services. Their key takeaway: “say goodbye to only sharding by team” and to “team hot-spots.”

📄 From the source: They planned to use more Vitess capabilities after finishing migration, calling out **VReplication** (hook into MySQL replication to materialize different “views” of data).

📄 From the source: Their conclusion is that Vitess fit “like a ring on a finger” (“Como anillo al dedo”). The story is both about scaling and about collaboration with the OSS community.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| MySQL | The underlying relational database engine Slack used and kept using, even after adding Vitess. |
| Vitess | An open-source “database clustering system” that sits between apps and MySQL to add sharding + operational control. |
| Datastore layer | The storage tier that must be fast/reliable because Slack persists messages before sending them over real-time delivery. |
| QPS | Queries per second, used to express Slack’s peak database traffic (2.3M QPS). |
| Median latency | The 50th percentile query latency Slack reports (2 ms). |
| p99 latency | The 99th percentile query latency Slack reports (11 ms), critical for tail performance. |
| Active-active | A setup where two MySQL primaries both accept reads and writes. |
| Multi-primary replication | Replication where more than one node can accept writes, requiring conflict handling and careful design. |
| Asynchronous replication | Replication that can lag; the writer does not wait for replicas before acknowledging the write. |
| Shard | A horizontal partition of data, historically “one workspace → one shard” in Slack’s legacy design. |
| Shard key | The field used to choose a shard (workspace id originally, desired channel id for messages later). |
| Workspace | A Slack “team/domain”; many workspaces existed per shard in the legacy layout. |
| Workspace-sharded model | Slack’s initial model: all data for a workspace lived on one shard host. |
| Channel | A Slack conversation container; used in the blog as an example for a better sharding key. |
| DM | Direct message; another data type in the workspace-tied dataset. |
| Metadata cluster | A separate MySQL cluster storing workspace id → shard id mappings for routing. |
| Kitchen sink cluster | A catch-all cluster for non-workspace-tied tables (e.g., app directory). |
| Monolith / webapp | Slack’s main application that originally contained all routing logic to shards. |
| Hashing-based routing | The “simple hashing algorithm” Slack used to pick which datacenter-side to query. |
| Hot spot / hot shard | A shard overloaded by a large customer or concentrated access pattern, limiting scalability. |
| Blast radius | How many customers are impacted by a single shard outage in the legacy model. |
| NoSQL | Non-relational databases like DynamoDB/Cassandra; Slack largely ruled these out to keep MySQL semantics. |
| NewSQL | “SQL-like” distributed databases like Spanner/CockroachDB; also ruled out due to disruption risk. |
| Keyspace (Vitess) | A logical database grouping in Vitess; Slack runs dozens, often mapping to a workload domain. |
| VSchema (Vitess) | Vitess metadata describing how tables are sharded and how queries should be routed. |
| VTGate | A stateless proxy that accepts MySQL connections, parses SQL, consults VSchema, and routes to shards. |
| VTTablet | The agent in front of each MySQL instance, translating/querying and helping manage replication/backups. |
| Tablet | The unit “VTTablet + MySQL”, treated as a managed server in Vitess terminology. |
| Topology Service | A consistent KV store (e.g., etcd/ZooKeeper/Consul) that stores Vitess cluster state + locks. |
| Failover | Promoting a new primary when a primary fails; Vitess aims to automate this. |
| Connection pooling | Reusing a smaller number of MySQL backend connections to serve many app connections (Vitess feature). |
| Query buffering | VTGate feature to buffer queries during failover to reduce application-visible errors. |
| Resharding / splitting | Online workflow to increase shard count and redistribute data and traffic. |
| Backfill | Copying existing data into the new system while production continues. |
| Double-write | Writing to legacy and new datastores in parallel during migration. |
| Diffing reads | Reading from both systems and comparing results to validate semantics during migration. |
| Service discovery | How applications find which database endpoints exist; Vitess provides this via VTGate + topology. |
| Prometheus | Monitoring/metrics system Slack mentions integrating with Vitess. |
| Orchestrator | A MySQL topology management/failover tool; Slack mentions robust integration with Vitess. |
| Percona xtrabackup | Physical backup tool for MySQL; Slack mentions integration improvements. |
| VReplication | Vitess feature built on MySQL replication streams to copy/filter data and materialize views. |
| International data residency | A product requirement to keep data in specific regions; Slack ran Vitess clusters in six regions for this. |
| Isolation region (Slack context) | A deployment locality boundary Slack references for scaling topology metadata handling. |

## TL;DR (5 bullets max)

- **Slack outgrew “workspace-sharded active-active MySQL”**: big customers created hot shards, outages had huge blast radius, and new products broke the “all data for a workspace on one host” assumption.
- **Vitess let Slack keep MySQL but change the scaling model**: apps connect to **VTGate** (a stateless SQL-aware router) instead of baking sharding and topology handling into the monolith.
- **Migration success required platform techniques, not just a proxy**: backfill + **double-write** + **double-read diffing** to prove semantics, plus retooling backup/restore and discovery.
- **They reached extreme scale with good tail latency**: **2.3M QPS peak**, **2 ms median**, **11 ms p99**, and **99%** of MySQL traffic migrated by late 2020.
- **Vitess became a product enabler**: rapid horizontal scaling during a **50% one-week spike** (March 2020), and running multi-region clusters for **international data residency**.

## 1. Prerequisites — concepts you need first

### 1.1 Sharding and choosing a shard key

**What it is:** Sharding splits one logical dataset into many physical databases (“shards”), chosen by a **shard key**.

**Why it matters here:** Slack’s pain was “one workspace → one shard host.” A better shard key (like channel id for messages) spreads load across more machines.

**How it works (tiny example):** Suppose you have 4 shards and shard by `channel_id % 4`.

- Channel 101 → shard 1
- Channel 102 → shard 2
- Channel 103 → shard 3
- Channel 104 → shard 0

Now a large customer with many busy channels spreads writes across multiple shards instead of one “workspace shard”.

### 1.2 Replication topologies: multi-primary vs primary/replica

**What it is:** Replication copies changes from one MySQL to another. In **multi-primary**, multiple nodes accept writes; in **primary/replica**, only one node writes and others follow.

**Why it matters here:** Slack’s legacy active-active (multi-primary) helped availability but increased operational complexity and constrained adding replicas safely.

**How it works (tiny example):** If both primaries accept `UPDATE counters SET n = n + 1`, conflicts can occur when both update the same row concurrently; resolving that safely usually requires either strict rules (partitioning writes) or conflict resolution logic.

### 1.3 Tail latency (p99) and why it dominates user experience

**What it is:** p99 latency means 1 out of 100 requests is slower than that number.

**Why it matters here:** Slack’s message send path persists data before real-time fanout. Slow tail writes can cause visible delays even if median is great.

**How it works (tiny example):** If median is 2 ms but p99 is 11 ms, and you do 3 sequential DB calls, your p99 budget can easily blow up (roughly additive at the tail), motivating simpler, more reliable DB routing and failover behavior.

### 1.4 Moving data safely: backfill + double-write + diffing

**What it is:** A migration pattern where you (a) copy old data into new storage (backfill), (b) write to both old and new (double-write), and (c) read from both and compare (diffing) until confident.

**Why it matters here:** Slack migrated critical state. Correctness mattered more than “flip a switch” speed.

**How it works (tiny example):**

1. Backfill: copy rows `messages` from legacy shard into Vitess.
2. Double-write: new message insert writes to both stores.
3. Diff read: on reads, compare `SELECT ... WHERE channel_id = 101` results from both.
4. Cut over reads, then stop double-writing after confidence.

### 1.5 Decoupling apps from topology with a proxy layer

**What it is:** Instead of apps connecting to specific MySQL hosts, they connect to a stable proxy endpoint that knows the current topology and routes queries.

**Why it matters here:** Slack’s monolith directly routed to shards and embedded assumptions that became hard to change. Vitess moves routing into VTGate + metadata (VSchema/topology).

**How it works (tiny example):** The app always connects to `vtgate.service:3306`. VTGate consults topology, sees shard `-80` primary is tablet `mysql-12`, and sends the query there.

## 2. The problem

📄 From the source: Slack needed a datastore architecture that was:

- **Highly available** and fast, because “every message sent” is persisted before the real-time websocket stack.
- **Horizontally scalable** even for the largest customers, not just “add more shards for new workspaces”.
- **Flexible in data modeling**, because features like Enterprise Grid and Slack Connect break the assumption that “workspace is the natural partition boundary”.
- **Operationally manageable** at thousands-of-host scale, including safe use of replicas, failovers, backups, and topology changes.

📄 From the source: The old design broke down because:

- it concentrated each workspace’s workload on one shard host, hitting hardware limits for large customers
- it created hot spots and fleet underutilization
- it made shard splitting/moving hard
- it increased outage blast radius (shard outage → full outage for all workspaces on that shard)
- it required substantial custom tooling and made standard replication patterns harder

🧠 Engineering knowledge: The deeper issue is that **embedding sharding and topology logic into the application** makes every storage-layout change a high-risk, high-effort software rewrite. It also makes operational actions (like adding replicas or resharding) tightly coupled to application deployment cadence.

## 3. The solution at a glance

📄 From the source: Slack migrated from app-managed sharded MySQL to **Vitess** as the sharding + clustering layer for MySQL.

```mermaid
flowchart LR
  subgraph Legacy["Legacy (app-managed sharding)"]
    A1["webapp (monolith)"] -->|"1) lookup workspace_id"| M1["Metadata cluster (MySQL)"]
    A1 -->|"2) connect directly"| S1["Workspace shard (MySQL active-active)"]
    A1 -->|"other tables"| K1["Kitchen sink cluster (MySQL)"]
    S1 --- R1["Other DC peer (async replication)"]
  end

  subgraph Vitess["Vitess (proxy + managed topology)"]
    A2["webapp + services"] -->|"MySQL protocol"| G["VTGate (stateless SQL router)"]
    G -->|"route by VSchema"| T1["VTTablet + MySQL (Shard A primary)"]
    G -->|"route by VSchema"| T2["VTTablet + MySQL (Shard B primary)"]
    T1 --- T1r["replicas (optional)"]
    T2 --- T2r["replicas (optional)"]
    G <-->|"watch, discovery, locks"| Topo["Topology service (etcd/ZK/Consul)"]
  end
```

One-paragraph explanation:

Vitess inserts a **stateless routing layer (VTGate)** between applications and many MySQL instances. VTGate parses SQL and uses a **VSchema** to decide which shard(s) to hit, while the Vitess control plane and **topology service** keep track of primaries/replicas and enable operational workflows like failover and resharding. Slack used this to move from a rigid “workspace-sharded” model to more flexible sharding (e.g., by channel id for message tables), while keeping MySQL and gradually migrating safely with backfill + double-writes + diffing.

## 4. How it works — step by step

Running example: **sending a message** into channel `C=101` in workspace `W=7`.

💭 Assumption / hypothetical: In the Vitess era, Slack chooses `channel_id` as the shard key for the `messages` table to spread a large workspace’s message load across multiple shards.

### 4.1 Numbered request flow (write path)

1. Client sends “post message” to Slack.
2. `webapp` validates permissions and builds an `INSERT` into `messages`.
3. `webapp` connects to **VTGate** (not to a shard host).
4. VTGate parses the SQL and consults **VSchema** to see `messages` is sharded by `channel_id`.
5. VTGate computes the destination shard for `channel_id=101` (e.g., shard `-80`).
6. VTGate discovers the shard’s current **primary tablet** via the topology service.
7. VTGate forwards the query to that shard’s **VTTablet**.
8. VTTablet executes the statement on the local MySQL primary.
9. MySQL commits the transaction, then replication streams changes to replicas (if configured).
10. VTGate returns success to `webapp`, which proceeds to the real-time delivery stack.

### 4.2 Migration-era flow (double-write + diff read)

📄 From the source: Slack built a generic backfill + double-write system and a parallel double-read diffing system.

During migration, steps change like this:

- Writes: `webapp` writes to **legacy MySQL** and **Vitess**.
- Reads: `webapp` reads from both, compares results, and alerts if mismatch.
- Cutover: once mismatch rate is acceptably low, route reads to Vitess only.

### 4.3 Sequence diagram (steady state)

```mermaid
sequenceDiagram
  participant C as Client
  participant W as Webapp
  participant G as VTGate
  participant T as VTTablet
  participant M as MySQL
  participant Z as Topology

  C->>W: POST /message (workspace=7, channel=101, text)
  W->>G: INSERT messages(..., channel_id=101, ...)
  G->>Z: Discover shard primary for channel_id=101
  Z-->>G: Tablet address for shard -80 primary
  G->>T: Forward query
  T->>M: Execute and commit
  M-->>T: OK
  T-->>G: OK
  G-->>W: OK
  W-->>C: 200 OK
```

## 5. Deep dive — internals

### 5.1 Legacy architecture: why active-active “worked” and where it hurt

In simple terms: Slack’s old design optimized for “simple mental model per workspace” and fast failover, but it tied **data model + routing + ops** together so tightly that changing any one of them became expensive.

📄 From the source: Slack used active-active MySQL with a hashing preference and retries to the other DC peer.

ASCII sketch of a single legacy shard:

```
          (DC A)                         (DC B)
 webapp -> mysql-a (reads+writes) <----> mysql-b (reads+writes)
             ^            async replication            ^
             +---- app routes directly to hosts -------+
```

🧠 Engineering knowledge: Multi-primary replication can be “fine” if:

- writes are naturally partitioned so conflicts are rare, and
- operational tooling is strong enough to handle divergence and failover.

But the more you scale and the more features you add, the more you pay in:

- operational complexity (coordination, tooling, debugging)
- blast radius (big shard failure affects many tenants)
- inability to split/reshape data placement quickly

### 5.2 Vitess’s core idea: “MySQL, but as a distributed system”

In simple terms: Vitess is not a new database engine; it is a **control plane + query router** layered on top of many MySQL instances to make sharding and operations manageable.

📄 From the related Vitess docs: Vitess “sits between your application and MySQL” and consists of **VTGate**, **VTTablet**, and a **Topology Service**.

Key objects (small glossary-by-example):

| Concept | Concrete meaning |
|---|---|
| Keyspace | A logical database in Vitess (often a workload domain). |
| Shard | A partition within a keyspace, typically a keyrange like `-80`, `80-`. |
| Tablet | A MySQL instance plus a VTTablet agent process that fronts it. |
| Primary | Tablet that accepts writes for a shard. |
| Replica | Tablet that follows replication, often used for reads/backups. |

### 5.3 VTGate: SQL-aware stateless routing

In simple terms: VTGate is the “front door” your app connects to. It looks like MySQL, but it decides which shard(s) should serve each query.

📄 From the related Vitess docs: VTGate is “essentially stateless” and scales horizontally by adding instances. It parses SQL and uses VSchema to route to the right VTTablet(s), supports MySQL + gRPC protocols, and buffers queries during failovers.

Worked routing example (single-shard query):

💭 Assumption / hypothetical: `messages` is sharded by `channel_id`.

Query:

```sql
SELECT * FROM messages WHERE channel_id = 101 ORDER BY ts DESC LIMIT 50;
```

Routing steps:

1. VTGate parses the query and finds the predicate `channel_id = 101`.
2. VTGate consults VSchema: `messages` is sharded by `channel_id`.
3. VTGate maps `101` to a shard keyrange (e.g., `-80`).
4. VTGate forwards to that shard’s serving tablet(s).

Worked routing example (scatter query, why it’s expensive):

```sql
SELECT COUNT(*) FROM messages WHERE ts > now() - interval 1 day;
```

🧠 Engineering knowledge: Without a shard-key predicate, VTGate may need to query many shards (“scatter”) and merge results. This can be much slower and can create noisy-neighbor effects unless you limit/guard such queries.

### 5.4 VTTablet: the “agent” in front of MySQL

In simple terms: VTTablet is the component that actually talks to MySQL. It’s where Vitess can enforce query timeouts, manage replication, and participate in operational workflows.

📄 From the source: Slack valued that Vitess could handle things like failovers and backups, and that apps could stop caring about topology.

🧠 Engineering knowledge: VTTablet typically:

- maintains pools of backend MySQL connections
- enforces per-query timeouts and can kill long queries
- exposes RPC interfaces that VTGate uses to send queries
- participates in resharding workflows (streaming data out/in)
- integrates with backup/restore tooling (Slack mentions xtrabackup integration)

Concrete mental model (connection and query control path):

```
VTGate
  |
  | (RPC: query request)
  v
VTTablet
  - request queue
  - tx pool (limits concurrent transactions)
  - conn pool (reuses MySQL conns)
  - timeout + kill switch (protects tail)
  |
  | (MySQL protocol)
  v
mysqld (primary or replica)
```

Worked example (why pools + timeouts matter):

💭 Assumption / hypothetical: A shard’s MySQL can safely run ~200 concurrent queries before p99 latency explodes due to CPU/IO contention.

- If 2,000 app requests hit the shard at once, VTTablet can cap “in-flight” MySQL work at 200 and queue the rest.
- If a query exceeds (say) a 100 ms budget, VTTablet can cancel/kill it to prevent a single bad query from dominating resources.

This is how Vitess can turn “unbounded concurrency” (tail-latency killer) into “bounded concurrency” (predictable latency under load), at the cost of queueing and occasional retries/timeouts.

### 5.5 Topology service: why a consistent metadata store matters

In simple terms: a large MySQL fleet changes constantly (failovers, replica lag, maintenance). Vitess needs a “single source of truth” for who is serving what, plus a lock service for safe coordination.

📄 From the source: Slack describes Vitess as using a “lock server” to track/administer servers, keeping cluster metadata consistent and up-to-date for clients.

📄 From related Vitess docs: Vitess uses a topology service like etcd/ZooKeeper/Consul to maintain cluster state.

Concrete picture: topology might store small records like:

```
/keyspaces/messages/shards/-80/primary = tablet-12
/tablets/tablet-12/mysql_host = 10.0.4.12:3306
/vschema/keyspaces/messages = { ... sharding rules ... }
```

🧠 Engineering knowledge: This consistency matters most during failover and resharding:

- multiple actors must not “promote two primaries” for the same shard
- routers (VTGates) must learn quickly when serving topology changes

### 5.6 Resharding (splitting) without rewriting the app

In simple terms: resharding is “increase shard count and move data” while production traffic continues, then switch routing over when ready.

📄 From the source: During March 2020’s 50% one-week spike, Slack scaled one of their busiest keyspaces “horizontally using Vitess’s splitting workflows.”

🧠 Engineering knowledge: A typical online splitting workflow looks like:

1. Create new destination shards.
2. Start streaming/copying data from source shard(s) to destination shards.
3. Keep destination shards caught up while writes continue (via replication stream).
4. Move reads to destinations, then move writes.
5. Decommission old shards.

Why this helps Slack specifically:

- The app continues talking to VTGate.
- VTGate’s routing changes as VSchema/topology changes.
- The “shard map” changes do not require application code to learn about new shard hosts.

### 5.7 Migration mechanics at Slack scale: correctness is the product

In simple terms: the hardest part is not “running Vitess.” It is proving that the new system returns the same answers as the old system, under real traffic, with low operational risk.

📄 From the source: Slack built:

- a generic backfill system for cloning existing tables while doing double-writes
- a parallel double-read diffing system to ensure Vitess tables had the same semantics as legacy

Worked example (what “diffing” must consider):

💭 Assumption / hypothetical: legacy returns rows in a slightly different order unless you specify `ORDER BY`.

If you diff:

```sql
SELECT id, ts FROM messages WHERE channel_id=101 LIMIT 50;
```

You might see mismatches that are not real bugs (ordering). A robust diff system often:

- normalizes ordering (`ORDER BY primary_key`)
- normalizes timestamp precision
- tolerates known eventual-consistency windows (if any)

🧠 Engineering knowledge: The presence of this diffing system is a strong signal that Slack treated the migration like a safety-critical rollout:

- instrumentation-first
- correctness gates
- ability to rollback quickly by turning off Vitess reads/writes

## 6. Scaling & performance math

📄 From the source: Slack peak load is **2.3 million QPS**, with **2.0M reads** and **300K writes**. Latencies: **2 ms median**, **11 ms p99**.

### 6.1 Why connection pooling is a big deal at 2.3M QPS

📄 From the related Vitess docs: A single MySQL connection can cost **256 KB to ~3 MB** of memory, and there is CPU cost to obtain connections. Vitess uses lightweight connections and pools to map many client sessions to fewer backend MySQL connections.

Back-of-envelope:

💭 Assumption / hypothetical: Slack might have \(100{,}000\) concurrent app connections to the datastore layer at peak (across fleets).

- Vanilla MySQL memory just for connection state:
  - best-case: \(100{,}000 \times 256\text{ KB} \approx 25.6\text{ GB}\)
  - worst-case: \(100{,}000 \times 3\text{ MB} \approx 300\text{ GB}\)

This is “wasted” memory from the perspective of query execution throughput. Pooling can collapse many app sessions onto a smaller set of active MySQL connections sized to CPU/IO capacity.

### 6.2 Per-shard load and why shard-key choice matters

💭 Assumption / hypothetical: Suppose a keyspace has 256 shards and takes the whole 2.3M QPS (this is an overestimate; Slack has multiple keyspaces).

- Average QPS per shard: \(2.3\text{M} / 256 \approx 9{,}000\) QPS/shard.

If a single large workspace concentrates 10% of the traffic, in the legacy model that could mean:

- one workspace-shard at \(230{,}000\) QPS (very hot)
- many shards far below average (underutilized)

If message data is sharded by channel id instead, that same workspace’s traffic spreads across many channels and shards, reducing the chance that one physical host becomes the bottleneck.

### 6.3 Tail latency and failovers

📄 From the related VTGate docs: VTGate can buffer queries during failovers to reduce application impact.

💭 Assumption / hypothetical: A failover that takes 2 seconds can turn into thousands of failed requests without buffering.

At 2.3M QPS, 2 seconds of hard errors could be ~4.6 million failed queries. Buffering and retrying at the proxy layer can trade a short latency spike for fewer visible errors (at the cost of queueing and potential timeouts).

### 6.4 10× and 100× scale thought experiment

If Slack went from 2.3M QPS to 23M QPS:

- the “routing tier” (VTGate) must scale horizontally and remain stateless
- the key pressure point becomes: **hot partitions** (bad shard key) and **backend MySQL write capacity**

If Slack went to 230M QPS:

- every inefficiency becomes expensive (parsing overhead, cross-shard queries, topology update storms)
- operational automation becomes mandatory: resharding must be routine, not a rare event
- multi-region latency and data-locality constraints become first-class, not add-ons

## 7. Design decisions & alternatives

### 7.1 Why Vitess instead of “app-managed sharding v2”

📄 From the source: Slack prototyped “build new flexible sharding model within our application” but found tight coupling and that it wouldn’t solve operational issues.

Comparison:

| Option | Pros | Cons |
|---|---|---|
| App-managed sharding | Minimal new infrastructure; full control in code | App is coupled to topology, hard to add replicas/reshard, every data-layout change is a code migration |
| Vitess | Centralizes routing + topology; online resharding workflows; operational primitives (failover/backup) | New moving parts; query compatibility gaps must be handled; requires investment to operate well |

### 7.2 Why Vitess vs “move off MySQL”

📄 From the source: Slack largely ruled out DynamoDB/Cassandra (NoSQL) and Spanner/CockroachDB (NewSQL) due to disruption and MySQL-specific query usage.

| Family | Why you might choose it | Why Slack didn’t (per the blog) |
|---|---|---|
| NoSQL (DynamoDB/Cassandra) | Easy horizontal scaling for key-value patterns | Would require moving away from relational semantics and rewriting years of MySQL-centric tooling and queries |
| NewSQL (Spanner/CockroachDB) | Distributed SQL with strong consistency | Still a big platform and semantics shift for mission-critical workloads at Slack’s scale |
| Vitess + MySQL | Keep MySQL + relational behavior; add sharding + ops layer | Requires adopting Vitess and addressing gaps via engineering investment |

### 7.3 When you should not choose Vitess

🧠 Engineering knowledge: Vitess is a great fit when:

- you need MySQL compatibility at large scale
- you need online resharding and operational control
- you can invest in operating the extra layer

It’s often a poor fit when:

- your workload relies heavily on cross-shard joins/transactions you cannot restructure
- you want a managed DB with minimal operational surface area and can accept a different API/semantics

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Primary MySQL fails for a shard | VTTablet health checks, replication status, app error rates | Writes fail or stall; tail latency spikes | Promote a replica to primary and update topology; VTGate buffers/reties where possible | Run replicas, automate failover, test promotions regularly |
| Topology service degraded | VTGate errors discovering tablets, watch lag, etcd/ZK alerts | Routing instability; possible widespread outages if metadata unavailable | Restore topology quorum, fail over topology nodes | Run HA topology store, capacity plan watches/locks, isolate noisy writes |
| Hot shard due to bad key | Per-shard QPS/CPU metrics, queueing, p99 increases | One customer/workload dominates capacity | Split shard (reshard) and redistribute | Pick shard keys aligned to load distribution; proactively reshard |
| Scatter query overload | VTGate metrics show multi-shard fanout, slow queries | Latency spikes across keyspace, noisy neighbor effects | Kill/limit query, add guardrails, move to offline analytics | Enforce query limits, require shard-key predicates, provide safe patterns |
| Migration diff mismatches | Diffing pipeline alerts, correctness dashboards | Blocks cutover, risk of silent corruption if ignored | Investigate and fix incompatibilities; keep reads on legacy | Normalize comparisons, add deterministic ordering, test edge cases |
| Backup/restore failure | Backup job alerts, restore test failures | Longer MTTR after data loss/corruption | Retry with alternate replica; rebuild from binlogs if possible | Regular restore drills, multiple backup targets, verify backup integrity |
| Resharding workflow stalls | VReplication lag metrics, shard traffic imbalance | Incomplete capacity scaling, risk during traffic spikes | Pause, re-plan, roll back routing, retry with safer batch | Practice resharding, automate guardrails, keep runbooks and SLOs |

## 9. Critical evaluation

Strengths (based on the blog + general systems properties):

- **Keeps MySQL**: Slack retained relational semantics and existing operational investments.
- **Decouples app from topology**: VTGate + VSchema let Slack evolve partitioning without rewriting “webapp” routing logic everywhere.
- **Operational leverage**: resharding and failover become platform capabilities instead of bespoke per-service code.
- **Ecosystem and collaboration**: Slack contributed back; this reduces long-term fork/maintenance risk if upstream accepts changes.

Weaknesses / hidden costs:

- **More moving parts**: VTGate/VTTablet/topology services add failure modes and operational overhead.
- **Query compatibility gaps**: Slack explicitly mentions gaps in “full MySQL query compatibility,” implying real engineering cost.
- **Cross-shard complexity doesn’t disappear**: if your workload needs cross-shard transactions or joins, you must redesign queries or accept limitations and scatter costs.
- **Resharding is powerful but risky**: online data movement under production traffic is hard; it needs strong automation and observability.

Improvements you might pursue (💭 hypothetical):

- formalize “safe query patterns” for product teams (lint rules, query gates)
- build per-keyspace SLOs and auto-resharding triggers
- make migrations safer with richer diff invariants (e.g., semantic equivalence checks instead of raw row diffs)

## 10. Interview angle (Staff / Principal)

### 10.1 How to present this in an interview

Tell it as a constraints-driven story:

- Start with **requirements**: huge QPS, very low latency, correctness, multi-region needs, keep MySQL.
- Explain **why the old model failed**: hot shards, blast radius, coupling of app + topology.
- Describe **Vitess as an architectural move**: shift sharding and operations into a dedicated layer.
- Highlight **migration safety**: backfill + double-write + diffing, incremental cutover, rollback strategy.
- End with **outcomes**: 99% migration, 2.3M QPS, p99 11 ms, ability to reshard during a 50% spike.

### 10.2 Follow-up questions (with answers)

**Q1: What’s the single most important shard-key property you want here?**

<details><summary>Answer</summary>
You want a shard key that aligns with the hottest access pattern and spreads load evenly. For message storage, sharding by workspace concentrates a large customer on one shard, while sharding by channel id (or a similar high-cardinality key) tends to distribute message traffic across many shards.
</details>

**Q2: Why is “apps are blissfully ignorant of topology” such a big deal?**

<details><summary>Answer</summary>
It allows operational changes (failover, adding replicas, resharding, moving data) to happen without redeploying or rewriting application code. This cuts risk and lets a platform team evolve storage layout independently from product teams.
</details>

**Q3: What’s risky about double-writes, and how do you mitigate it?**

<details><summary>Answer</summary>
The biggest risk is divergence: one write succeeds and the other fails, or they apply in different orders. Mitigations include idempotent writes, durable retry queues, clear “source of truth” during migration, and diffing systems that detect mismatches early.
</details>

**Q4: How would you detect and respond to a hot shard before it becomes an incident?**

<details><summary>Answer</summary>
Instrument per-shard QPS, CPU, replication lag, and tail latency. Alert on sustained imbalance. Have a practiced resharding workflow that can be executed safely (and quickly) and a playbook for temporarily throttling or isolating abusive queries.
</details>

**Q5: Why not just switch to Spanner (or similar) and stop operating MySQL?**

<details><summary>Answer</summary>
At Slack’s stage (per the blog), the migration disruption was too high: thousands of MySQL-specific queries, years of tooling, and deep operational practices. A “lift-and-shift” to a new semantics/runtime would be a multi-year rewrite. Vitess offered a path to keep MySQL while gaining many distributed-database properties.
</details>

**Q6: What’s a failure mode unique to introducing VTGate?**

<details><summary>Answer</summary>
VTGate becomes a critical dependency for routing. Even if shards are healthy, a VTGate fleet outage or a topology discovery problem can cause broad impact. You mitigate with horizontal scaling, redundancy, health checks, and careful dependency management with the topology store.
</details>

Common mistakes candidates make:

- treating “Vitess” as magic sharding without discussing shard keys and query patterns
- skipping migration correctness (double-write/diffing) and focusing only on steady-state architecture
- ignoring tail latency and operational workflows (resharding/failover) that matter at scale

## 11. Key insights & reusable patterns

- **Decouple “where data lives” from application code** by inserting a routing layer and a metadata/control plane.
- **Pick shard keys based on load distribution**, not org structure (workspace/team) or convenience.
- **Migrations are systems projects**: correctness checks (diffing), safe rollouts, and rollback paths matter as much as the final architecture.
- **Design for routine resharding**: at large scale, capacity changes are continuous, not exceptional.

## 12. Common misconceptions

- “Vitess replaces MySQL.”  
  It does not. MySQL is still the storage engine; Vitess is the clustering/routing layer.

- “If you shard, hot partitions disappear.”  
  Bad shard keys still create hot shards; sharding only gives you more knobs to redistribute.

- “A proxy makes cross-shard queries cheap.”  
  A proxy can *execute* scatter queries, but it cannot remove the fundamental cost of fanout and merging.

- “Double-write guarantees correctness.”  
  Double-write reduces risk, but you still need diffing/validation and a plan for partial failures.

## 13. Revision cheat sheet

- **Legacy Slack DB model**: workspace id → shard, app routes directly, active-active per shard.
- **Main problems**: large customers hit single-host limits, hot shards, big blast radius, coupling, ops overhead.
- **Vitess mental model**: app → VTGate → VTTablet → MySQL, with topology store + VSchema routing.
- **Migration safety**: backfill + double-write + diff reads, then cut over.
- **Scale numbers (Slack)**: 2.3M QPS peak, 2ms median, 11ms p99, 99% traffic on Vitess by late 2020.

## 14. Self-test questions

1) Why is “workspace id” a poor shard key once you have very large customers?

<details><summary>Answer</summary>
It concentrates a large customer’s load on one shard host, so you hit vertical scaling limits even if the rest of the fleet is underutilized.
</details>

2) What does VTGate do that a simple TCP proxy cannot?

<details><summary>Answer</summary>
It parses SQL, uses VSchema to route queries to shards, tracks topology changes, and can buffer queries during failovers.
</details>

3) In a migration, why do you need both double-writes and diffing reads?

<details><summary>Answer</summary>
Double-writes keep the new system up to date, but diffing proves that reads and semantics match the legacy system under real traffic and edge cases.
</details>

4) What operational workflows become easier when apps connect to VTGate instead of to specific shard hosts?

<details><summary>Answer</summary>
Failover, adding replicas, resharding/splitting, and moving data can happen with fewer or no application changes, because routing is centralized.
</details>

5) Why can scatter queries be dangerous in a sharded system?

<details><summary>Answer</summary>
They fan out to many shards, multiply work and tail latency, and can create noisy-neighbor incidents if not controlled.
</details>

6) What was Slack’s reported peak datastore load and tail latency?

<details><summary>Answer</summary>
2.3 million QPS peak, with 2.0M reads and 300K writes; median 2 ms and p99 11 ms.
</details>

7) What’s the key tradeoff Slack accepted by adding Vitess?

<details><summary>Answer</summary>
They gained scalable sharding and operational primitives, but introduced additional components (VTGate/VTTablet/topology) and had to invest engineering time to close compatibility gaps.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro (MySQL from the beginning) | Slack used MySQL from day one; story of moving active-active to Vitess | Plain English intro; §§2–3 |
| Migration status | Started 2017; 99% query load on Vitess; finish end of 2020 | Plain English timeline; TL;DR; Cheat sheet |
| Why datastore matters | Messages are persisted before real-time websocket delivery | Plain English; §2 |
| Scale numbers | 2.3M QPS peak (2M reads, 300K writes), 2ms median, 11ms p99 | Plain English; §6; Self-test |
| “The beginning” | LAMP stack; 3 clusters (Shards, Metadata, Kitchen sink) | Plain English; Keywords; §3 diagram |
| Shards definition | Workspace-sharded customer data (messages, channels, DMs) | Plain English; Keywords; §1.1 |
| Metadata cluster definition | Workspace id → shard id lookup | Plain English; Keywords; §3 diagram |
| Kitchen sink cluster definition | Non-workspace data like app directory | Plain English; Keywords |
| “webapp” routing | Monolith managed shard lookup and direct connections | Plain English; §2; diagrams |
| Two instances per shard | Two MySQL instances in different DCs, async replication | Plain English; §5.1 |
| Image: cluster_from_webapp | Overview diagram of original DB architecture | Recreated in §3 (Legacy subgraph) and explained in §§2–5 |
| Advantages list | HA via hashing+retry; dev velocity; easy debug; easy scale until single team too big | Plain English; Keywords |
| Image: legacy_arch + caption | View of shard configured with multi-primary replication | §5.1 ASCII sketch + explanation |
| Disadvantages list | Scale limits; stuck model; hotspots/underutilization; blast radius; operations burden | Plain English; §2; Failure table |
| “What to do?” | Need new approach; evolve-in-place vs replace | Plain English; §2; §7 |
| Shard-by-channel example | Desire to shard messages by channel id to spread load | Plain English; §1.1; §4 running example |
| Keep MySQL | Many queries use MySQL constructs; years of ops practices | Plain English; §7.2 |
| Ruled out NoSQL/NewSQL | DynamoDB/Cassandra and Spanner/Cockroach ruled out | Plain English; §7.2 |
| App-managed sharding considered | Prototyped; coupling made it hard; ops issues remain | Plain English; §7.1 |
| “Why Vitess?” | Vitess is clustering system for horizontal scaling of MySQL | Plain English; §3; §5.2 |
| Vitess benefits bullets | MySQL core, scalability, operability, extensibility | Plain English; §5.2–§5.5 |
| Prototype feature | RSS feed integration as first production use case | Plain English; §2 |
| Migration tooling | Reworked provisioning/discovery/backup/topology/credentials; built backfill, double-write, diffing | Plain English; §4.2; §5.7 |
| Gaps + contributions | Slack fixed topology metadata scaling; MySQL compatibility; migration tools; load test tools; integrations | Plain English; Keywords; References; §9 |
| Adoption graph | Migration progression milestones; 0%→99% and 0 QPS→2.3M QPS | Plain English; §6 (numbers) |
| “Has Vitess… success?” | Multiple clusters, dozens of keyspaces, worldwide regions; used by webapp and services | Plain English; Keywords |
| March 2020 spike | 50% query-rate increase in one week; scaled via splitting workflows | Plain English; §5.6; §6 |
| New services | Product teams can reuse same storage tech as webapp | Plain English; §7 |
| Data residency | Vitess clusters in six regions; abstracts region locality from product engineers | Plain English; Keywords; §2 |
| VReplication mention | Hook into MySQL replication to materialize views | Plain English; Keywords |
| Final_state image | Simplified Vitess deployment diagram at Slack | Recreated in §3 Vitess diagram and explained in §§4–5 |
| Conclusion | “Como anillo al dedo”; Vitess was right choice; collaboration matters | Plain English conclusion; §11 |

## References

- Slack Engineering: [Scaling Datastores at Slack with Vitess](https://slack.engineering/scaling-datastores-at-slack-with-vitess/)
- Vitess docs: [What Is Vitess](https://vitess.io/docs/25.0/overview/whatisvitess/)
- Vitess docs: [What is VTGate and how does it work?](https://vitess.io/docs/faq/getting-started/components/what-is-vtgate-and-how-does-it-work/)
- (Linked from the Slack post) Vitess PR: [Refactoring the topology metadata service for scalability across isolation regions](https://github.com/vitessio/vitess/pull/4631)
- (Linked from the Slack post) Square: [Sharding Cash](https://developer.squareup.com/blog/sharding-cash/)
