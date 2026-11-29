# How Trino and Alluxio power analytics at Razorpay — Explained

> **Source:** [How Trino and Alluxio power analytics at Razorpay](https://engineering.razorpay.com/how-trino-and-alluxio-power-analytics-at-razorpay-803d3386daaf) · Razorpay (Tanmay Krishna, Utkarsh Saxena) · Jul 26, 2022
> **Concept:** 06-data-platforms-and-batch-compute
> **Related sources used:** none
> **Access notes:** Medium-hosted, read from local cache; images not captured, diagrams recreated from text.
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Razorpay wanted to make more data-driven decisions, but their analytics stack (originally operated by a third-party vendor) started failing reliability expectations as the company scaled. They had data pipelines using Spark and Presto, but kept hitting reliability issues and SLA breaches.

📄 From the source: They migrated Spark workloads to Databricks, and then built a self-managed analytics platform on **Trino** and **Alluxio** running on **Kubernetes**. The post is a “journey” write-up: what they built first, what broke at scale (availability, cost), and how they fixed it (cache layer, multi-AZ isolation, gateway, autoscaling).

📄 From the source: Their data lake is on **AWS S3**. Data arrives in two big ways:
- From OLTP databases replicated by **Spark + Hudi** into S3.
- From microservices event streams ingested into S3.

📄 From the source: They store table definitions/metadata in **Hive Metastore**. Trino queries those “raw tables” in S3 using SQL, which matched what their users already knew.

📄 From the source: They chose Trino (vs PrestoDB) mainly because it was fast/scalable, had better container + Kubernetes support, and had an active community.

📄 From the source: Their Trino workloads fall into 3 groups, each with different SLO needs:
- **BI dashboards & reports**: user-facing dashboards, scheduled reports, alerts, coming from Looker.
- **ELT schedules**: SQL jobs that create/update aggregated or denormalized fact tables, scheduled by Airflow.
- **Ad-hoc analysis**: exploratory queries, urgent asks, testing ELT SQL, etc.

📄 From the source: They run **separate Trino clusters per use case**. This helps provide tighter SLAs to BI/scheduled queries and improves utilization because some workloads are more predictable than others.

📄 From the source: Trino’s “disaggregated storage” style makes coordinator/worker nodes effectively stateless and container-friendly, so they deployed it on Kubernetes using the community Helm chart. They customized it with Prometheus metrics export and config maps for **resource groups** and **catalogs**.

📄 From the source: They also configured node affinity/anti-affinity with cluster autoscaler so that **each Trino worker runs on a separate machine** (reducing resource contention between workers).

📄 From the source: Observability mattered early. They scrape coordinator+worker metrics into Prometheus and visualize in Grafana dashboards. They watch CPU, heap usage, running/queued queries, p95 query latency, and failure rates.

📄 From the source: Beyond server metrics, they also capture query-level info like query id, failure reason, username, time in each state, input/output rows and bytes, and per-query memory/CPU. They collect this using a fork of **Varada’s Query Analyzer**, adding metadata like Airflow DAG ID or Looker History ID. The goal is to identify “costly queries” users can optimize.

📄 From the source: Their first major scaling pain came from the storage layer. S3 metadata operations can be slow when tables have many files. That extra metadata fetch overhead hit the **Trino coordinator**, and because their workload is read-heavy, the same files were repeatedly read across clusters. That repeated read traffic also increased S3 costs.

📄 From the source: They introduced **Alluxio** between S3 and Trino to act as a cache layer, with requirements:
- Shared cache across multiple Trino clusters
- Cache file data and file metadata
- Support block-level access APIs
- Work well in containers/Kubernetes

📄 From the source: Alluxio+Trino are “recommended” to be co-located on the same node for best read performance, but Razorpay chose a **remote Alluxio cluster** to share cache across multiple Trino clusters. They also used AWS spot instances for Trino workers, and expected node losses; co-locating cache with spot-heavy compute would hurt cache hit rate.

📄 From the source: They deployed Alluxio as a Kubernetes **StatefulSet** with a **multi-master** configuration and an **embedded journal** for better availability. They integrated Trino using Alluxio’s **Catalog service**, which made it easier to access data lake tables and configure caching strategy at the metadata level.

📄 From the source: Their ingestion writes directly to S3 (outside Alluxio), so they needed freshness mechanisms. They periodically sync metadata:
- **Schema-level + file-level metadata** sync from Hive Metastore into Alluxio Catalog via a Kubernetes CronJob calling Alluxio’s `sync` command.
- File-level metadata sync depends on access patterns and cache expiry, and varies by table based on ingestion lag.

📄 From the source: Adding Alluxio significantly improved query runtime at p75/p90/p95 (shown as a graph in the post, but exact numbers aren’t provided in the cached text).

📄 From the source: As production usage ramped, they ran into operability issues when each workload had only a single Trino cluster: single points of failure and performance degradation at scale. Any outage caused ETL failures and stale data, and broke BI dashboards/alerts, hurting business productivity.

📄 From the source: They also faced cost problems with a typical cloud optimization approach: use spot instances and spread across availability zones (AZs) for resiliency. In their case, cross-AZ traffic was expensive, mainly driven by **data transfer among Trino workers**.

📄 From the source: Their fix was to **isolate Trino clusters per AZ** and run multiple clusters per workload across AZs, spreading traffic via a load balancer. They also **segregated Alluxio per AZ** to avoid cross-AZ transfer costs and to isolate failures (instead of one centralized Alluxio).

📄 From the source: To distribute traffic among multiple Trino clusters, they evaluated existing gateways:
- **Falarica Presto Gateway**: hard to set up, coupled as a cluster manager; tightly coupled to PrestoDB plugins, requiring extension work to support Trino SPIs.
- **Lyft Presto Gateway**: limited routing strategies; design was around routing policies on resource groups, which didn’t match Razorpay’s needs.

📄 From the source: Razorpay needed different routing policies: based on Kubernetes ingress + custom client parameters, time-based routing, and deeper health checks. They built their own **Trino-Gateway**, a Go microservice that accepts Trino queries and routes them to eligible clusters.

📄 From the source: Trino-Gateway has three components:
- **Gateway Server**: admin CRUD for clusters/groups/policies, plus GUI for query history
- **Monitor**: periodically checks cluster health/load and adjusts routing policies
- **Router**: serves client traffic

📄 From the source: Gateway routing strategies include:
- **Least load**: choose least-loaded cluster based on cluster metrics
- **Round robin**: spread evenly

📄 From the source: It also supports cron-expression scheduling to enable/disable clusters by time, and SQL queries as health checks (including connector health).

📄 From the source: They planned more routing strategies and user identity management.

📄 From the source: Finally, they tackled worker autoscaling. Problems:
- Clusters ran “full” even when demand was low, wasting money.
- The platform team manually scaled up during peaks.

📄 From the source: Autoscaling Trino workers is tricky:
- **Worker shutdown causes query failures** if any query has tasks scheduled on that worker (INTERNAL_ERROR).
- Different workloads behave differently, so no single universal policy.
- You can’t compute “ideal size” in a closed form; Trino will happily consume all resources, and a few heavy queries can saturate a cluster briefly.

📄 From the source: They tried **HPA** and **KEDA**. Scale-up worked, but scale-down was inefficient/reactive, and they ended up disabling scale-down. Reasons included thrashing trade-offs, limited cooldown control in HPA, and KEDA’s limitations (cooldown for 0↔1 and HPA for 1↔N).

📄 From the source: They built a custom autoscaling mechanism leveraging **Alertmanager** (already in use) because it supports decision intervals and cooldown periods. Their **Autoscaler service** consumes Alertmanager webhooks and scales the matching Trino worker deployment using alert labels. Scale velocity is tuned via `scaleUpBatchSize`, `scaleDownBatchSize`, and the alert rule’s `for` period.

📄 From the source: They use a mix of this alert-driven autoscaling and scheduled scaling (including scaling 0↔1).

📄 From the source: At the time of writing, their platform served **650 daily active users** and about **100k queries/day**, with **P90 ≈ 60s** and **P95 ≈ 130s** query latencies, and about **97% success rate**.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Trino | Distributed SQL query engine (fork of Presto) that runs queries across a cluster using MPP execution. |
| Presto / PrestoDB | The original Presto engine and its DB-branded distribution, used as a comparison point in Razorpay’s evaluation. |
| MPP (Massively Parallel Processing) | A query execution model where a query is split into many tasks running in parallel across worker nodes. |
| Coordinator | The Trino node that parses/plans queries and schedules work across workers, tracking query state. |
| Worker | A Trino node that executes query tasks (scan, join, aggregate) on data splits and exchanges data with other workers. |
| Stage | A section of a distributed query plan that can run in parallel; stages are connected by exchanges. |
| Task | The unit of work a worker runs for a stage, usually operating on a set of splits. |
| Split | A chunk of input data (e.g., a set of files or file ranges) assigned to tasks for parallel scanning. |
| Exchange | The network shuffle boundary between stages, used for repartitioning data (e.g., by join keys). |
| Connector | Trino plugin that knows how to read/write a specific storage system/catalog (e.g., Hive/S3). |
| Catalog | In Trino, a named set of connector configuration, used to access a specific data source. |
| Hive Metastore | Service storing table schemas, partitions, and file locations for Hive-style tables in the data lake. |
| Data lake | Analytics storage pattern where raw/curated data is stored in cheap object storage and queried by compute engines. |
| AWS S3 | Object storage used as Razorpay’s data lake backend. |
| Object storage metadata ops | Operations like listing objects and reading object metadata, which can be slow at large file counts. |
| Apache Spark | Compute engine used for ETL/ELT and for data replication pipelines into the lake. |
| Databricks | Managed Spark platform; Razorpay migrated Spark workloads here. |
| Apache Hudi | Lakehouse table format used to replicate OLTP data into the data lake with incremental updates. |
| Looker | BI tool that triggers dashboard/report queries against Trino. |
| Airflow | Scheduler/orchestrator used to run ELT SQL jobs against Trino. |
| Resource groups | Trino mechanism for query concurrency and resource control (queues, priorities) by user/workload. |
| Helm chart | Kubernetes packaging used to deploy Trino; Razorpay used and modified the community chart. |
| Kubernetes Deployment | K8s controller used for stateless pods like Trino coordinator and workers. |
| Node affinity / anti-affinity | K8s scheduling rules used so Trino workers land on separate machines (reducing contention). |
| Cluster autoscaler | K8s/node-level autoscaler that adds/removes nodes to fit pending pods. |
| Prometheus | Metrics scraping/storage system used to collect Trino and platform metrics. |
| Grafana | Dashboard tool used to visualize metrics like p95 latency and queued queries. |
| Varada Query Analyzer | Tool (forked by Razorpay) used to collect per-query stats and metadata for debugging/optimization. |
| Alluxio | Distributed caching/data access layer placed between compute (Trino) and storage (S3) to speed reads and reduce cost. |
| Distributed cache | Cache spread across multiple nodes, presenting a unified namespace and aggregate capacity. |
| Block-level access | Reading data in blocks (byte ranges) rather than whole files, useful for query engines scanning column chunks. |
| Alluxio master | Control plane for Alluxio (metadata, namespace); can run in HA (multi-master) mode. |
| Alluxio worker | Data plane for Alluxio, caching and serving blocks (often from local disks) to clients. |
| StatefulSet | Kubernetes controller for stateful pods with stable identities, used for Alluxio. |
| Embedded journal | Alluxio HA mechanism where masters store metadata/journal internally to support failover. |
| Catalog service (Alluxio) | Alluxio component that integrates with metastore/catalogs and can manage metadata-level caching policies. |
| Metadata sync | Periodic process syncing schemas/partitions/files between Hive Metastore/S3 and Alluxio so cached metadata stays fresh. |
| Kubernetes CronJob | K8s scheduler used to run periodic metadata sync commands. |
| Spot instances | Cheaper cloud VMs that can be terminated anytime; used for Trino workers in Razorpay’s setup. |
| Availability Zone (AZ) | Physically separate zone within a region; cross-AZ traffic can be billed and adds latency. |
| Inter-AZ transfer cost | Network egress charges for traffic crossing AZ boundaries, which can dominate cost at high shuffle volumes. |
| Load balancer / ingress | Front-door component distributing client query traffic to backend Trino clusters. |
| Trino-Gateway | Razorpay’s custom Go service that routes incoming Trino queries to eligible backend clusters. |
| Routing policy | Rules to choose which cluster receives a query (least-load, round-robin, time-based enable/disable). |
| Health check SQL | A real query run against a cluster to validate connector/data source health, not just process liveness. |
| HPA (Horizontal Pod Autoscaler) | Kubernetes built-in autoscaler using metrics to change replica counts (reactive by default). |
| KEDA | Kubernetes event-driven autoscaler that can scale deployments from 0 based on events/metrics. |
| Alertmanager | Prometheus component that evaluates alerts and sends notifications/webhooks; used by Razorpay as an autoscaling decision engine. |
| Webhook | HTTP callback; used here to deliver an “alert fired” event to the custom autoscaler service. |
| SLO / SLA | Target reliability/performance (SLO) and contractual/operational promise (SLA) impacted by analytics outages. |
| P90 / P95 latency | 90th/95th percentile query runtime; reported in the post as 60s and 130s for their platform. |

## TL;DR (5 bullets max)

- **Razorpay rebuilt analytics** on Kubernetes around Trino (SQL MPP compute) + Alluxio (cache layer over S3) to improve reliability and runtime.
- **Alluxio solved S3 metadata + repeated reads**, sharing cached data/metadata across Trino clusters and reducing both latency and S3 cost.
- **Multi-AZ isolation mattered**: they avoided expensive cross-AZ shuffle by running separate Trino+Alluxio per AZ and routing traffic across clusters.
- **They built a custom Trino gateway** (Go) for richer routing and health checks than off-the-shelf Presto gateways supported.
- **Autoscaling used Alertmanager**, not HPA/KEDA, to get cooldown/decision-interval control and reduce scale-down query failures.

## 1. Prerequisites — concepts you need first

### 1.1 MPP query execution (stages, tasks, exchanges)
**What it is:** MPP engines execute one SQL query by splitting it into parallel work across many machines, then shuffling (exchanging) intermediate results.
**Why it matters here:** Trino worker-to-worker data transfer is both a performance lever and (in multi-AZ setups) a major cost driver.
**How it works (tiny example):** Suppose you run `GROUP BY merchant_id` over 1 TB. Trino splits input files into 1,000 splits, runs them across workers, then does an exchange that partitions rows by `merchant_id` so each worker can aggregate its keys locally. That exchange can move hundreds of GB over the network.

### 1.2 Data lakes: “schema in a metastore, data in object storage”
**What it is:** A data lake keeps data files in object storage (S3) and stores table metadata (schemas, partitions, file lists) in a metastore.
**Why it matters here:** Query planning often needs lots of metadata (what files exist), and S3 metadata operations can become a bottleneck when there are many files.
**How it works (tiny example):** A `payments` table partitioned by day might map `dt=2026-11-01` → a list of Parquet files in `s3://lake/payments/dt=2026-11-01/…`. The metastore stores those mappings.

### 1.3 Object storage “list” and metadata overhead
**What it is:** S3 is great at durable blob storage, but enumerating millions of objects and repeatedly fetching metadata can add latency.
**Why it matters here:** Razorpay hit slow file metadata fetches, which also loaded the Trino coordinator.
**How it works (tiny example):** If a partition contains 50,000 files, a naive planner/listing step can dominate latency before any scanning starts.

### 1.4 Kubernetes scheduling basics (Deployment vs StatefulSet)
**What it is:** Deployments are for stateless replicated pods; StatefulSets are for stateful pods needing stable identities and storage.
**Why it matters here:** Trino components are treated as stateless Deployments; Alluxio is deployed as a StatefulSet to manage cached state and HA metadata.
**How it works (tiny example):** Trino workers can be replaced freely, but Alluxio masters maintain journal/metadata state that must survive restarts.

### 1.5 Availability Zones and cross-AZ traffic cost
**What it is:** AZs are isolated datacenter zones; cloud providers often charge for traffic leaving an AZ.
**Why it matters here:** Trino’s exchanges/shuffles can produce large cross-node traffic; if workers span AZs, shuffle becomes cross-AZ billed traffic.
**How it works (tiny example):** A 200 GB shuffle per day across AZ boundaries can become a real line item, even if compute is on cheap spot.

### 1.6 Alert-driven autoscaling vs reactive autoscaling
**What it is:** Reactive autoscalers (like HPA) act on near-term metrics; alert-driven autoscaling uses rule-based conditions with “for” durations and cooldowns.
**Why it matters here:** Razorpay wanted configurable decision intervals and cooldowns to reduce thrashing and avoid scaling down during transient spikes.
**How it works (tiny example):** “If queued queries > 50 for 10 minutes, add 10 workers, then wait 20 minutes before next change.”

## 2. The problem

📄 From the source: Razorpay’s analytics platform started as vendor-managed. As usage grew, reliability degraded and they saw frequent SLA breaches. They needed a scalable, reliable analytics platform that fits their ecosystem and user expectations (SQL).

**Functional requirements (implied + stated):**
- Serve interactive BI dashboards and scheduled reporting on Looker.
- Run scheduled ELT jobs (SQL fact table builds) via Airflow.
- Support ad-hoc exploratory analytics.
- Query data in an S3-based data lake with Hive Metastore metadata.

**Non-functional requirements (explicit + inferred):**
- **Reliability**: avoid single points of failure; maintain SLAs for BI/ELT.
- **Performance**: reduce query latency and variability (p75/p90/p95 improvements were a key goal).
- **Cost control**: reduce S3 read costs and avoid expensive cross-AZ network transfer.
- **Operability**: monitoring and debugging tools for expensive queries; safe scaling policies.
- **Kubernetes-native**: use container-based deployments and existing CI/CD/infrastructure services.

📄 From the source: At scale, they hit two big issues:
- **Storage-layer bottlenecks**: slow S3 metadata fetches for tables with many files; repeated reads across clusters drove cost.
- **Cluster operability**: single Trino cluster per workload created availability and performance risk; multi-AZ compute increased inter-AZ transfer cost due to worker data transfer (shuffles).

## 3. The solution at a glance

```mermaid
flowchart TB
  subgraph Producers["Data producers"]
    OLTP["OLTP DBs"] -->|"replicate via Spark + Hudi"| S3[(S3 data lake)]
    MS["Microservices events"] -->|"ingest"| S3
  end

  HMS["Hive Metastore\n(table schemas + partitions)"]

  subgraph AlluxioAZ["Alluxio (per AZ)\ncache layer over S3"]
    AM["Alluxio masters\n(multi-master + embedded journal)"]
    AW["Alluxio workers\n(cache blocks + metadata)"]
    AM --- AW
  end

  subgraph TrinoAZ["Trino clusters (per use case, per AZ)"]
    C1["Trino coordinator"] --> W1["Trino workers"]
    C2["Trino coordinator"] --> W2["Trino workers"]
    C3["Trino coordinator"] --> W3["Trino workers"]
  end

  subgraph Clients["Clients"]
    Looker["Looker (BI dashboards)"]
    Airflow["Airflow (scheduled ELT)"]
    Adhoc["Analysts (ad-hoc)"]
  end

  GW["Razorpay Trino-Gateway\n(routing + health checks)"]
  Prom["Prometheus + Alertmanager"]
  Graf["Grafana"]
  AS["Autoscaler service\n(consumes Alertmanager webhooks)"]

  Clients --> GW --> TrinoAZ
  TrinoAZ -->|"read via Alluxio"| AlluxioAZ -->|"misses read from"| S3
  TrinoAZ -->|"fetch table metadata"| HMS
  AlluxioAZ -->|"periodic metadata sync"| HMS

  TrinoAZ -->|"metrics"| Prom --> Graf
  Prom -->|"alert webhooks"| AS -->|"scale workers"| TrinoAZ
```

In one sentence: Razorpay runs multiple Trino clusters (segmented by workload and AZ) that query an S3 data lake, with Alluxio acting as a shared cache for data+metadata, a custom gateway routing queries across clusters, and an alert-driven autoscaler scaling workers while trying to preserve SLAs.

## 4. How it works — step by step

### Running example (we will trace this end-to-end)

💭 Assumption / hypothetical: A Looker dashboard queries “daily GMV by merchant for the last 30 days”:

```sql
SELECT dt, merchant_id, SUM(amount) AS gmv
FROM lake.payments
WHERE dt >= current_date - INTERVAL '30' DAY
GROUP BY 1, 2;
```

Assume `lake.payments` is in S3 as partitioned files, with metadata in Hive Metastore.

### End-to-end flow (numbered)

1. **Client sends query to Trino-Gateway** with context (Looker user, workload type).
2. **Gateway Router picks a backend Trino cluster** based on routing policy (least-load, round-robin, time window enable/disable), and on health checks.
3. **Trino coordinator parses and plans** the SQL, consults catalogs/connectors and Hive Metastore for table layout/partitions, and breaks work into stages/tasks.
4. **Coordinator schedules tasks on workers**, respecting resource group rules (queues/priorities) per workload.
5. **Workers read required splits**. For reads, they use Alluxio as the access layer:
   - Cache hit: serve data/metadata from Alluxio quickly.
   - Cache miss: Alluxio fetches from S3 and caches blocks/metadata.
6. **Workers exchange intermediate data** (shuffle) for the GROUP BY and aggregations.
7. **Coordinator merges final results** and returns rows to the client.
8. **Observability records**:
   - Prometheus gets cluster metrics (CPU, heap, running/queued queries, latencies).
   - Query Analyzer collects per-query stats and attaches identifiers (Looker history / Airflow DAG).
9. **Autoscaler reacts via alerts**:
   - Alertmanager evaluates “queued queries too high” (or similar).
   - Autoscaler receives a webhook and adjusts worker replica counts with controlled velocity.

### Sequence diagram

```mermaid
sequenceDiagram
  participant U as User (Looker)
  participant G as Trino-Gateway (Router)
  participant M as Trino-Gateway (Monitor)
  participant C as Trino Coordinator
  participant W as Trino Workers
  participant A as Alluxio (cache)
  participant S as S3 Data Lake
  participant H as Hive Metastore

  U->>G: Submit SQL query
  M->>C: Periodic health check SQL
  C-->>M: Health result + load metrics
  G->>C: Forward query to selected cluster
  C->>H: Get table schema, partitions, file locations
  C->>W: Schedule tasks for splits and stages
  W->>A: Read blocks + file metadata
  A->>S: Fetch on cache miss
  S-->>A: Data blocks and metadata
  A-->>W: Serve cached blocks and metadata
  W-->>C: Partial aggregates + exchange data
  C-->>U: Results (dt, merchant_id, gmv)
```

## 5. Deep dive — internals

### 5.1 Trino fundamentals: coordinator, workers, and the real cost of an “exchange”

In simple terms: **the coordinator plans and schedules**, **workers scan and compute**, and **exchanges shuffle data** over the network to make joins/aggregations correct and parallel.

🧠 Engineering knowledge: A typical Trino plan is a DAG of operators grouped into stages. Stages run concurrently across workers. Exchanges connect stages by repartitioning data (hash partition, broadcast, etc.).

```mermaid
flowchart TD
  Q["SQL query"] --> P["Coordinator: parse + plan"]
  P --> S1["Stage 1: scan payments splits"]
  S1 --> X["Exchange: hash partition by merchant_id"]
  X --> S2["Stage 2: partial + final aggregation"]
  S2 --> R["Return results"]

  subgraph Workers["Workers execute tasks"]
    T1["Task A: scan split 1..N"]
    T2["Task B: scan split N+1..2N"]
    T3["Task C: aggregate partition Pk"]
  end

  S1 --> T1
  S1 --> T2
  S2 --> T3
```

🧠 Engineering knowledge: Why this matters to Razorpay’s multi-AZ story:
- Exchanges are **worker-to-worker traffic**.
- If workers are across AZs, exchanges become **cross-AZ billed traffic**.
- Even if the data lake is in one region, the shuffle can dominate network cost for wide aggregations/joins.

### 5.2 Why Trino is Kubernetes-friendly in this architecture

In simple terms: Trino compute is “stateless enough” that it can run as replaceable pods, because data lives in S3 and metadata lives in Hive Metastore.

📄 From the source: Razorpay describes Trino as fitting a “disaggregated storage” style, so coordinator/worker are stateless and container-friendly. They use the community Helm chart and deploy coordinator and workers as Deployments.

🧠 Engineering knowledge: Operationally, this means:
- You can restart/reschedule workers without data loss.
- You can run multiple clusters (per workload, per AZ) with the same deployment pattern.
- You still need to manage failure blast radius: losing workers can fail running queries (Razorpay calls this out in autoscaling).

Concrete mental model (what Kubernetes objects hold what):

| Component | Kubernetes controller | “State” it relies on | What you scale |
|---|---|---|---|
| Trino coordinator | Deployment | Query planning state is in-memory per query, not durable | Usually vertical (CPU/RAM) or add more clusters |
| Trino workers | Deployment | No durable state (reads from lake/cache) | Replicas (pods) for throughput |
| Trino config | ConfigMap/Secret (via Helm) | Catalogs, resource groups, JVM flags | Rollout changes via Deployment restart |
| Data | External (S3) | Durable files | Not scaled via K8s |
| Table metadata | External (Hive Metastore) | Durable schemas/partitions | Scale metastore separately |

### 5.3 Workload isolation: one cluster per use case (BI vs ELT vs ad-hoc)

In simple terms: separate clusters stop ad-hoc “big scans” from starving BI dashboards, and let you tune scaling/limits differently.

📄 From the source: Razorpay ran distinct Trino clusters for BI dashboards/reports, ELT schedules, and ad-hoc analysis.

🧠 Engineering knowledge: This is a practical way to get “hard isolation” without relying only on query-level fairness. It also makes it easier to:
- Configure different resource groups/queues per cluster.
- Use different node types (memory-heavy vs compute-heavy).
- Apply different autoscaling policies and schedules.

Worked example (same engine, different SLOs ⇒ different clusters):

| Workload | Typical pattern | SLO pressure | What you tune first |
|---|---|---|---|
| BI dashboards (Looker) | Many small/medium reads, interactive | High (humans waiting) | Concurrency caps, queueing fairness, warm cache |
| ELT schedules (Airflow) | Predictable batch windows | Medium (freshness deadlines) | Scheduled scaling, retry policy, admission control |
| Ad-hoc | Unpredictable, sometimes huge scans | Low/variable | Hard limits, separate cluster budget, query guidance |

💭 Assumption / hypothetical: If an ad-hoc query scans 50 TB and runs for 2 hours, keeping it off the BI cluster prevents it from monopolizing worker slots and exchange bandwidth that dashboards need.

### 5.4 Observability: cluster metrics + per-query cost accounting

In simple terms: you need both “is the cluster healthy?” and “which queries are expensive and why?” to keep a shared SQL platform usable.

📄 From the source: Razorpay scrapes coordinator+worker metrics to Prometheus, visualizes in Grafana, and tracks CPU, heap, running/queued queries, p95 latency, query failures.

📄 From the source: They also collect query-level stats (query id, failure reason, user, state timings, input/output rows/bytes, memory/CPU), using a fork of Varada’s Query Analyzer, enriched with metadata like Airflow DAG ID / Looker history ID.

🧠 Engineering knowledge: This enables concrete user feedback:
- “Your query scanned 12 TB and spilled memory” (actionable).
- “Your query waited 5 minutes in queue due to resource group limits” (policy discussion).

Example “query cost record” (the kind of row this instrumentation enables):

| Field | Example value | Why it matters |
|---|---|---|
| Query ID | `20221129_120102_00012_abcd` | Join server logs, UI, and failure reasons |
| Workload source | `looker` / `airflow` | Tie cost to business workflows |
| State timings | queued: 12s, running: 58s | Distinguish capacity vs query inefficiency |
| Input bytes/rows | 2.4 TB / 18B rows | Find “accidental full scans” |
| Output bytes/rows | 120 MB / 3M rows | Spot low selectivity queries |
| Peak memory | 22 GB | Identify OOM/spill risk |
| Failure reason | `INTERNAL_ERROR` | Cluster stability vs user SQL issues |

### 5.5 Alluxio as a cache layer over S3 (data + metadata)

In simple terms: Alluxio sits between Trino and S3, **serving hot data faster** and **reducing repeated S3 metadata/data reads** across many Trino clusters.

📄 From the source: Razorpay’s pain points were (a) slow S3 file metadata fetch for high file-count tables, adding overhead and loading the Trino coordinator, and (b) read-heavy workloads repeatedly accessing the same files across clusters, increasing S3 cost.

📄 From the source: Their Alluxio requirements included shared cache across multiple Trino clusters, caching data and metadata, block-level access APIs, and Kubernetes-friendly deployment.

```mermaid
flowchart LR
  W["Trino worker"] -->|"read block range"| AX["Alluxio client"]
  AX -->|"cache hit"| AW["Alluxio workers\n(local cache)"]
  AX -->|"cache miss"| S3[(S3)]
  AX -->|"metadata read"| AM["Alluxio masters\n(namespace + metadata)"]
  AM --> HMS["Hive Metastore"]
```

🧠 Engineering knowledge: Why metadata caching can matter as much as data caching:
- Query planning needs file lists, partition layouts, and sometimes file footers.
- If each query repeatedly lists tens of thousands of objects, latency and coordinator CPU rise.

### 5.6 Remote Alluxio vs co-locating with Trino

In simple terms: co-locating cache with compute gives best latency, but a remote cache can be shared across many clusters and survive spot churn better.

📄 From the source: The “recommended” approach is to co-locate Trino and Alluxio worker processes on the same node for optimal reads. Razorpay chose remote Alluxio to share cache across clusters.

📄 From the source: Reasons included:
- Share cache across multiple Trino clusters.
- Decouple scaling policies for Trino clusters from cache sizing/hit-rate concerns.
- Avoid cache hit-rate damage from expected spot instance losses in Trino.

🧠 Engineering knowledge: Trade-off framing:
- **Co-located**: lowest latency, but cache capacity comes and goes with compute nodes.
- **Remote**: slightly higher latency per read, but cache becomes a stable shared service, and you can scale compute independently.

| Dimension | Co-located Alluxio | Remote (shared) Alluxio |
|---|---|---|
| Read latency | Best (local path) | Slightly higher (network hop) |
| Cache stability | Tied to worker lifecycle | Stable service layer |
| Sharing across clusters | Hard (per-cluster) | Natural (multi-cluster) |
| Spot churn impact | High (cache disappears with nodes) | Lower (compute churn doesn’t delete cache) |
| Scaling knobs | Scale cache by scaling compute | Scale cache independently from compute |

Tiny latency thought experiment (why “remote but stable” can win):

💭 Assumption / hypothetical:
- Co-located cache read: 2 ms per block (local disk)
- Remote cache read: 8 ms per block (network hop)
- S3 miss path: 80 ms per block (object store + network + metadata)

If remote Alluxio turns 70% of reads into cache hits (8 ms) instead of S3 misses (80 ms), average per-block time becomes \(0.7 \times 8 + 0.3 \times 80 = 28.4\) ms, which is dramatically better than “no shared cache” even if it’s not as fast as local.

### 5.7 Alluxio availability: multi-master + embedded journal

In simple terms: to keep cache metadata available during failures, you run multiple masters and replicate their “source of truth” metadata journal.

📄 From the source: Razorpay ran Alluxio as a StatefulSet with multi-master deployment and an embedded journal for better availability.

🧠 Engineering knowledge: What this buys you operationally:
- If one master fails, others can take over without losing namespace/metadata state.
- StatefulSet identity helps keep stable network identities and storage attachments.

```mermaid
flowchart TB
  C["Alluxio clients\n(Trino workers)"] --> M1["Master-1 (leader)"]
  C --> M2["Master-2 (standby)"]
  C --> M3["Master-3 (standby)"]
  J["Embedded journal\n(replicated metadata log)"]
  M1 --- J
  M2 --- J
  M3 --- J
  note1["If Master-1 fails,\na standby can become leader\nusing the journal."]
  M2 -.-> note1
```

### 5.8 Metadata freshness: syncing Hive Metastore → Alluxio Catalog

In simple terms: because ingestion writes directly to S3 (not through Alluxio), Alluxio needs periodic refresh to learn about new partitions/files.

📄 From the source: They used Kubernetes CronJobs running Alluxio `sync` commands to synchronize schema+file metadata between Hive Metastore and Alluxio Catalog. File-level sync cadence depends on access patterns, cache expiry, and ingestion lag per table.

🧠 Engineering knowledge: Common pitfalls and mitigations:
- If metadata is stale, queries can miss new data or read wrong file lists.
- If syncing is too aggressive, you lose some cache/cost benefits.
- Table-specific policies (based on ingest lag and hotness) are typically needed.

Concrete sync loop (one table):

```mermaid
sequenceDiagram
  participant CJ as K8s CronJob
  participant H as Hive Metastore
  participant AC as Alluxio Catalog
  participant S as S3

  CJ->>H: Read schema + partition list
  H-->>CJ: Partitions + locations
  CJ->>AC: alluxio sync (schema + file metadata)
  AC->>S: List objects as needed for new partitions
  S-->>AC: Object metadata
  AC-->>CJ: Sync complete
```

### 5.9 Multi-AZ reliability and cost: isolate clusters per AZ

In simple terms: if you run one cluster spanning AZs, Trino shuffles can create huge cross-AZ traffic. Splitting clusters per AZ avoids those bills and reduces blast radius.

📄 From the source: Razorpay found spreading spot workers across AZs was expensive due to inter-AZ transfer, mainly from worker-to-worker data transfer. They moved to isolating Trino clusters per AZ and running multiple clusters per workload across AZs, routing traffic via a load balancer. They also segregated Alluxio per AZ.

```mermaid
flowchart TB
  subgraph AZA["AZ-A"]
    G1["Gateway routes to"] --> TA["Trino cluster A"]
    TA --> AA["Alluxio A"]
  end
  subgraph AZB["AZ-B"]
    G1 --> TB["Trino cluster B"]
    TB --> AB["Alluxio B"]
  end
  subgraph Storage["Regional storage"]
    S3[(S3 data lake)]
    HMS["Hive Metastore"]
  end
  AA --> S3
  AB --> S3
  TA --> HMS
  TB --> HMS
```

🧠 Engineering knowledge: This design typically trades a bit of complexity (multiple clusters) for:
- Lower cross-AZ shuffle cost
- Better fault isolation
- More controlled scaling and maintenance per AZ

### 5.10 Trino-Gateway: richer routing and health checks

In simple terms: a gateway is a control plane in front of multiple Trino clusters that decides where a query should go.

📄 From the source: Razorpay evaluated Lyft’s Presto Gateway and Falarica’s gateway, but found mismatches (routing strategy limitations, tight coupling to PrestoDB plugins, setup complexity, and inability to express their desired policies).

📄 From the source: They built Trino-Gateway in Go with three parts: Gateway Server (admin + GUI), Monitor (health/load monitoring), Router (serves traffic). It supports least-load and round-robin routing, cron-based enable/disable, and SQL-based health checks for connector health.

```mermaid
flowchart LR
  subgraph GW["Trino-Gateway"]
    R["Router\n(request path)"]
    Mon["Monitor\n(health + load)"]
    Admin["Gateway Server\n(CRUD + GUI)"]
  end
  Client["Client (Looker/Airflow/Analyst)"] --> R
  Mon -->|"updates routing policies"| R
  Admin -->|"configures clusters + policies"| R
  R -->|"least-load / round-robin\nor time-window routing"| Trino["Trino clusters"]
  Mon -->|"SQL health checks"| Trino
```

🧠 Engineering knowledge: SQL health checks are powerful because they validate the full stack: authentication, coordinator, connector, metastore access, and the backing storage.

### 5.11 Autoscaling Trino workers with Alertmanager

In simple terms: instead of scaling directly off raw utilization (HPA), Razorpay used alert rules with “for” durations and cooldowns, and a service that scales Trino workers when alerts fire.

📄 From the source: They rejected HPA/KEDA scale-down due to reactive thrashing and cooldown control limitations. They built a custom mechanism using Alertmanager webhooks. Scaling aggressiveness is controlled by batch size configs and alert rule periods.

```mermaid
flowchart LR
  P["Prometheus\n(scrape metrics)"] --> AM["Alertmanager\n(alert rules + for duration)"]
  AM -->|"webhook"| AS["Autoscaler service"]
  AS -->|"scale Deployment replicas\n(workers only)"| K8S["Kubernetes API"]
  K8S --> TW["Trino workers"]
```

🧠 Engineering knowledge: Why query failures on scale-down are a hard constraint:
- In many distributed query engines, tasks are not easily re-scheduled mid-flight.
- If a worker disappears, running queries with tasks on that worker can fail (as Razorpay observed).
- Safer scale-down often needs draining, preemption awareness, or scaling down only when running tasks are low.

## 6. Scaling & performance math

### 6.1 What the reported numbers imply

📄 From the source: **~100k queries/day**, **650 daily active users**, **P90 ~60s**, **P95 ~130s**, **~97% success rate**.

🧠 Engineering knowledge (simple derived math): average query rate:
- \(100{,}000 / 86{,}400 \approx 1.16\) queries/sec on average.

💭 Assumption / hypothetical: Analytics workloads are bursty (dashboards and scheduled jobs). If peak is 20× average, peak could be ~23 QPS. With 3 workload clusters and multi-AZ duplication, per-cluster peak could still be several QPS, with each query scanning lots of data.

### 6.2 The real bottlenecks highlighted by the design

📄 From the source: Key bottlenecks they attacked:
- S3 **metadata latency** (high file-count tables) hurting coordinator overhead.
- Repeated S3 reads across clusters increasing **S3 cost**.
- Worker-to-worker **data transfer** across AZs driving **inter-AZ cost**.
- Manual scaling / reactive scaling causing inefficiency and failures.

🧠 Engineering knowledge: Mapping bottlenecks to fixes:
- Alluxio reduces time spent on repeated data reads and metadata fetches.
- Multi-AZ isolation reduces cross-AZ shuffle billing.
- Gateway enables failover/routing between clusters.
- Alert-driven autoscaling reduces thrashing and provides more controlled scale changes.

### 6.3 What changes at 10× and 100× scale

💭 Assumption / hypothetical (scale-up thought experiment):
- 10×: 1M queries/day (~11.6 QPS average). Queueing and coordinator contention become severe unless you scale clusters and enforce resource groups and caching.
- 100×: 10M queries/day (~116 QPS average). You need:
  - More aggressive workload isolation (more clusters or stronger resource group policy),
  - Better metadata management (compaction to reduce file counts, partition pruning discipline),
  - Stronger caching and possibly localizing compute near cached data (co-located caches or faster remote fabric),
  - Governance (limits, query rewriting, incremental materialization) to keep ad-hoc queries from melting the platform.

## 7. Design decisions & alternatives

| Decision in the post | Why it helps | Trade-offs | Alternatives |
|---|---|---|---|
| Trino vs PrestoDB | 📄 Better K8s/container support + active community, while keeping SQL user experience | Operational burden of self-managed clusters | Managed query services, Spark SQL, or staying on PrestoDB |
| Separate Trino clusters by workload | Strong isolation for BI/ELT vs ad-hoc | More clusters to manage | One cluster with strict resource groups + admission control |
| Alluxio as cache over S3 | Caches hot data and metadata, reduces S3 cost and coordinator overhead | Another distributed system to operate | S3 optimization + file compaction, query result cache, local disk cache per worker |
| Remote Alluxio (shared) | Shared cache across multiple clusters, resilient to spot churn | Higher read latency vs co-location | Co-located Alluxio with each Trino cluster |
| Cluster per AZ + per-AZ Alluxio | Avoid cross-AZ shuffle costs, isolate failures | More replicas of clusters/caches | One regional cluster spanning AZs (simpler but costly) |
| Custom Trino-Gateway | Express richer routing + health checks and ingress-aware policies | Build/maintain gateway | Lyft/Falarica gateways, or service-mesh routing with custom health checks |
| Alertmanager-driven autoscaling | More control over cooldown/decision intervals; consistent policies | Requires good alert design and careful tuning | HPA/KEDA with conservative scale-down, custom controller with draining |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| S3 metadata operations slow down (high file counts) | Increased coordinator CPU/time in planning, rising queued queries | Higher latency, possible timeouts | Use cached metadata via Alluxio, reduce file counts | Compaction, partitioning discipline, Alluxio metadata caching |
| Alluxio cache becomes stale vs new S3 data | Data freshness checks, missing partitions/files in results | Queries miss newest data or behave inconsistently | Run metadata sync CronJobs, tune policies per table | Define table-specific sync/caching rules and SLOs |
| Alluxio master failure | Health checks on master endpoints, elevated errors | Cache access disruption | HA failover via multi-master journal | Multi-master + embedded journal, readiness checks |
| Spot instance termination of Trino worker | K8s node events, worker pod loss | Running queries may fail (INTERNAL_ERROR) | Retry queries, reroute via gateway to other cluster | Autoscaling/draining policies, reduce scale-down during active load |
| Trino coordinator overload | Heap/CPU metrics, rising planning time, queued queries | Cluster becomes “slow” even if workers are idle | Scale coordinators vertically or add cluster replicas | Alluxio metadata caching, file count reduction, workload isolation |
| Cross-AZ shuffle cost spike | Cloud billing anomalies, network metrics | Cost explosion | Route workload to per-AZ clusters, isolate | Per-AZ isolation, minimize exchanges with better data modeling |
| Gateway misroutes or routes to unhealthy cluster | Increased query failures, health check failures | Query errors and latency | Fail open to other clusters, roll back policy | SQL health checks, richer health signals, canary policy updates |
| Autoscaler thrashes | Frequent scale events, oscillating queued query metrics | Query failures during scale-down, unstable performance | Increase cooldown/for durations, reduce batch size | Conservative scale-down, use workload-aware signals |

## 9. Critical evaluation

**Strengths**
- 📄 Clear separation of concerns: storage (S3), metadata (Hive Metastore), compute (Trino), cache (Alluxio), routing (gateway), scaling (alert-driven).
- 📄 Practical production mindset: observability, query-level accounting, multi-AZ availability and cost realities.
- 🧠 The gateway + per-AZ isolation is a strong pattern for high-shuffle engines in clouds with cross-zone billing.

**Weaknesses / hidden assumptions**
- 🧠 Remote Alluxio introduces a shared dependency. If Alluxio is degraded, multiple Trino clusters suffer.
- 🧠 Query failures on worker loss suggest lack of graceful draining; autoscaling must be conservative or augmented with query-aware draining.
- 🧠 The post doesn’t discuss file compaction / small-file problem mitigation, which often underlies “too many S3 files” metadata pain.

**Improvements worth considering (engineering suggestions)**
- 🧠 Add explicit small-file/compaction strategy (for Hudi tables and event ingests) to reduce metadata pressure.
- 🧠 Add worker drain logic for scale-down (cordon, stop scheduling new tasks, wait for running tasks) if Trino supports it in their setup.
- 🧠 Make cache SLOs explicit: cache hit rate targets by table/workload, and alerting for sync lag or “freshness”.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as: “Building a multi-tenant analytics platform on a data lake is an exercise in isolating workloads, reducing metadata overhead, and managing shuffle costs and failures.”

Then walk through:
- Workload taxonomy → cluster isolation strategy
- Storage pain (S3 metadata and repeated reads) → Alluxio cache layer
- Multi-AZ cost reality (shuffle) → per-AZ cluster replication + routing
- Operability → metrics + query analyzer + gateway health checks
- Scaling challenges → Alertmanager-driven autoscaling

### Follow-up questions (with model answers)

1) **Why not one big Trino cluster with resource groups?**  
Answer: Resource groups help fairness, but isolation is still “soft.” Razorpay needed predictable BI/ELT SLOs and better utilization by separating predictable workloads from ad-hoc spikes.

2) **Why is cross-AZ traffic so high for Trino?**  
Answer: Exchanges/shuffles can move large intermediate data sets (joins, GROUP BY). If workers are in different AZs, that shuffle becomes billed cross-AZ traffic and adds latency.

3) **What does Alluxio cache beyond raw data?**  
Answer: In this post, a key value is caching **file metadata** (file listings and related metadata), reducing coordinator overhead when tables have many files.

4) **Why is autoscaling hard for Trino?**  
Answer: Worker loss can fail in-flight queries. Workloads vary, and a small number of heavy queries can saturate the cluster, so naive utilization-based scaling can thrash or cause failures on scale-down.

5) **Why use SQL health checks in a gateway?**  
Answer: They validate end-to-end health, including connectors and metastore/storage access. Pure liveness checks can pass even when the cluster can’t query critical datasets.

6) **What would you measure to know this platform is healthy?**  
Answer: queued/running queries, p95/p99 latency by workload, failure rate and failure reasons, coordinator heap/GC, exchange/shuffle bytes, Alluxio hit rate and metadata sync lag, and per-AZ network egress.

### Common mistakes

- Treating “it runs on Kubernetes” as “it will scale automatically” without accounting for query failure modes.
- Ignoring the small-file problem and blaming S3 alone for metadata slowness.
- Spanning shuffle-heavy engines across AZs without modelling inter-AZ transfer costs.

## 11. Key insights & reusable patterns

- **Cache metadata, not just data**, when your lake has many small files.
- **Isolate workloads physically** (clusters) when you need strong SLOs in multi-tenant SQL platforms.
- **Per-AZ replication** can reduce cost when shuffle dominates and cross-AZ egress is expensive.
- **Gateways become the control plane** for multi-cluster routing, health checks, and gradual policy rollout.
- **Autoscaling for query engines** needs cooldowns and failure-aware scale-down, not just CPU-based rules.

## 12. Common misconceptions

- “Trino is stateless, so scaling down is safe.”  
Not necessarily. 📄 From the source: worker loss can fail queries if tasks were scheduled there.

- “Caching only helps if the same bytes are reread.”  
Metadata caching can be just as important when file counts are high.

- “Multi-AZ always improves availability cheaply.”  
For shuffle-heavy systems, multi-AZ can be expensive due to cross-AZ traffic.

## 13. Revision cheat sheet

- **Trino core loop**: coordinator plans + schedules → workers scan splits → exchanges shuffle → workers aggregate/join → coordinator returns.
- **Main pain points in the post**: S3 metadata slowness, repeated reads/cost, single-cluster availability risk, cross-AZ shuffle cost, autoscaling failures.
- **Main fixes**: Alluxio (data+metadata cache), per-workload clusters, per-AZ clusters + per-AZ Alluxio, custom gateway, Alertmanager-driven autoscaler.
- **Reported outcomes**: 650 DAU, ~100k queries/day, P90 60s, P95 130s, ~97% success rate.

## 14. Self-test questions

1) What does the Trino coordinator do vs a worker?  
<details><summary>Answer</summary>The coordinator parses/plans the query and schedules tasks. Workers execute tasks: scanning splits, joining, aggregating, and exchanging intermediate data.</details>

2) Why can S3 metadata operations hurt Trino even before scanning starts?  
<details><summary>Answer</summary>Planning needs file listings and partition/file metadata. If a table has many files, fetching/listing metadata can dominate latency and load the coordinator.</details>

3) What problem does Alluxio solve in Razorpay’s setup?  
<details><summary>Answer</summary>It caches frequently read data and metadata across multiple Trino clusters, reducing repeated S3 reads and speeding queries when the same files are accessed repeatedly.</details>

4) Why did Razorpay choose remote Alluxio instead of co-locating it with Trino?  
<details><summary>Answer</summary>Remote Alluxio enables sharing cache across clusters and decouples cache stability from spot-heavy compute churn, improving hit-rate consistency and simplifying independent scaling policies.</details>

5) Why can multi-AZ Trino be expensive?  
<details><summary>Answer</summary>Trino exchanges (shuffles) move intermediate data worker-to-worker. If workers span AZs, that traffic becomes cross-AZ billed network egress.</details>

6) Why did they build their own gateway?  
<details><summary>Answer</summary>Existing gateways didn’t fit their routing policy needs (ingress/custom parameters, time-based routing) and had limitations (limited strategies or tight coupling to PrestoDB). They needed richer health checks and policies.</details>

7) Why did HPA/KEDA scale-down not work well for them?  
<details><summary>Answer</summary>Scale-down is reactive and can thrash, and worker termination can fail queries. They wanted configurable decision intervals and cooldown control, which they got by using Alertmanager rules and a custom autoscaler.</details>

8) What additional (not explicitly in the post) practice often helps with “too many S3 files”?  
<details><summary>Answer</summary>Compaction/small-file mitigation (e.g., periodically merging files) reduces metadata overhead and speeds planning/scans.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + authors + date | Post title, authors (Tanmay Krishna, Utkarsh Saxena), Jul 26, 2022 | Header + 📰 |
| Overview | Vendor-managed stack → reliability issues → migrate Spark to Databricks → build Trino+Alluxio on K8s | 📰, §2 |
| Trino@Razorpay | Uses Spark+Hudi to replicate OLTP, ingests events to S3, Hive Metastore stores metadata, Trino queries via SQL | 📰, Keywords, §3/§4 |
| Trino choice | Trino vs PrestoDB, better K8s support + active community | 📰, §7 |
| Use cases | BI (Looker), ELT (Airflow), ad-hoc; separate clusters per use case | 📰, Keywords, §5.3 |
| Setup | Trino stateless/disaggregated, Helm chart, metrics export, config maps, node affinity/anti-affinity, one worker per machine | 📰, §5.2 |
| Monitoring | Prometheus + Grafana; CPU/heap, running/queued, p95 latency, failures | 📰, Keywords, §5.4 |
| Query-level stats | Query id, failures, user, state timings, IO bytes/rows, memory/CPU; fork Varada Query Analyzer with DAG/Looker IDs | 📰, Keywords, §5.4 |
| Storage challenge | S3 metadata fetch slow for many files; overhead on coordinator; repeated reads across clusters; cost | 📰, §5.5 |
| Alluxio requirements | Shared cache, cache data+metadata, block access, K8s-friendly | 📰, §5.5 |
| Alluxio setup decision | Recommended co-location but chose remote Alluxio for shared cache + independent scaling + spot churn | 📰, §5.6 |
| Alluxio deployment | StatefulSet, multi-master, embedded journal | 📰, Keywords, §5.7 |
| Catalog service | Uses Alluxio Catalog service for Trino integration and metadata-level caching strategies | 📰, Keywords, §5.5/§5.8 |
| Metadata sync | CronJob sync between Hive Metastore and Alluxio Catalog; file-level sync varies by table/access/expiry/lag | 📰, §5.8 |
| Runtime improvement graph | p75/p90/p95 improved (graph, no numbers) | 📰, §2, §6 |
| Availability problem | Single cluster per use case causes SPoF; disruption causes ETL failures, stale data, BI disruption | 📰, §2 |
| Cost problem | Spot across AZ expensive due to inter-AZ transfer, mainly worker data transfer | 📰, §5.9, §6 |
| Multi-AZ solution | Isolate clusters per AZ, multiple per workload, load balancer distribution; Alluxio per AZ | 📰, §5.9 |
| Gateway alternatives | Falarica coupling/extensions; Lyft limited routing and resource-group centric design | 📰, §5.10 |
| Build own gateway | Need ingress/custom params, time-based routing, deeper health checks → custom Trino-Gateway | 📰, §5.10 |
| Gateway components | Gateway Server, Monitor, Router | 📰, §5.10 |
| Gateway strategies | Least-load, round-robin; cron enable/disable; SQL health checks (connectors) | 📰, §5.10 |
| Autoscaling concerns | Full capacity at low load, manual scaling at peak | 📰, §2, §5.11 |
| Autoscaling challenges | Query failures on worker shutdown, workload variability, impossible ideal-size formula | 📰, §5.11 |
| HPA/KEDA drawbacks | Reactive thrashing trade-offs; cooldown limitations; KEDA 0↔1 nuances | 📰, §5.11 |
| Custom autoscaler | Alertmanager webhook → autoscaler scales worker deployments; batch sizes and “for” periods control velocity | 📰, §5.11 |
| Current approach | Mix of custom autoscaler and scheduled scaling (0↔1) | 📰, §5.11 |
| Conclusion metrics | 650 DAU, ~100k queries/day, P90 60s, P95 130s, ~97% success rate | 📰, §6, cheat sheet |
| Community thanks + hiring | Credits communities; hiring call | 📰 (implicitly), References |

## References

- [How Trino and Alluxio power analytics at Razorpay](https://engineering.razorpay.com/how-trino-and-alluxio-power-analytics-at-razorpay-803d3386daaf)
