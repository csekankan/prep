# Scaling Kafka to Support PayPal’s Data Growth — Explained

> **Source:** [Scaling Kafka to Support PayPal’s Data Growth](https://medium.com/paypal-tech/scaling-kafka-to-support-paypals-data-growth-a0b4da420fab) · PayPal · 2023-09-07
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none
> **Access notes:** The original post is Medium member-only. This note was written from a mirrored plaintext copy saved locally at `sources/cache/paypal-scaling-kafka.md` (header indicates it came from `freedium-mirror.cfd`). No web fetching was used.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: PayPal uses Apache Kafka (a distributed event streaming platform) for data streaming pipelines, integration, and ingestion. Kafka is mission-critical and ingests **trillions of messages per day**, so it must scale while staying highly available, fault-tolerant, and performant.

📄 From the source: Kafka was introduced at PayPal in **2015** as a handful of isolated clusters. Since then it has scaled with large payment-volume growth, and supports many use cases, including:
- first-party tracking
- application health metrics streaming and aggregation
- database synchronization
- application log aggregation
- batch processing
- risk detection and management
- analytics and compliance

📄 From the source: PayPal states that **each** of these use cases processes **over 100 billion messages per day**.

📄 From the source: PayPal’s Kafka fleet today is extremely large:
- **85+ Kafka clusters**
- **1,500+ brokers**
- **20,000+ topics**
- **~2,000 MirrorMaker nodes** (used to mirror data among clusters)
- **99.99% availability** for Kafka clusters

📄 From the source: During the 2022 holiday peak, Kafka traffic surged:
- **Retail Friday 2022**: peak **21 million messages/sec**, **1.32 trillion/day**
- **Cyber Monday 2022**: peak **19 million messages/sec**, **1.23 trillion/day**

📄 From the source: PayPal “flexes up” Kafka infrastructure every holiday season to handle the surge. They report Kafka “continues to seamlessly scale” without business impact.

📄 From the source: PayPal infrastructure spans multiple geographically distributed **data centers** and **security zones**. Kafka clusters are deployed across zones based on data classification and business requirements.

📄 From the source: PayPal uses **MirrorMaker** to mirror data across data centers. This supports disaster recovery and enables communication across security zones.

📄 From the source: Each Kafka cluster consists of **brokers** and **ZooKeepers**. Client applications connect to topics hosted on brokers to publish or subscribe within the same zone or across zones via MirrorMaker.

📄 From the source: PayPal supports many Kafka clients and frameworks: Java, Python, Spark, Node, internal frameworks, Go, and more.

📄 From the source: Operating Kafka at this scale creates challenges, especially with many frameworks, tech stacks, legacy apps, and internal/external products. PayPal invested in tools and automation to reduce operational overhead, improve client integration and dependency management, and release new security/stability features.

📄 From the source: They highlight investments across:
- Cluster management
- Monitoring and alerting
- Configuration management
- Enhancements and automation

📄 From the source: For **cluster management**, PayPal introduced:
- Kafka Config Service
- ACLs
- PayPal Kafka Libraries
- QA environment

📄 From the source: **Kafka Config Service** solved a key operational problem. Earlier, clients hardcoded broker IPs. Maintenance (upgrades, patching, disk failures, broker replacements) caused “maintenance nightmares” and incidents. Also, clients sometimes overrode Kafka configs without understanding the impact, generating noise and support burden.

📄 From the source: The config service is a highly available stateless service. Kafka clients need **bootstrap servers** at initialization. The service provides bootstrap broker details and pushes “standard configuration” (plus any needed config) to clients at app start. If changes occur, app teams can restart their app to pick up new config instead of doing follow-ups with the platform team.

📄 From the source: Benefits of the config service:
- plug-and-play model for Kafka clients
- reduced operational and support overhead
- standardized Kafka configuration across different clients

📄 From the source: **Kafka ACLs** were introduced to control access and secure the platform.

📄 From the source: Before ACLs, Kafka allowed connections on a plaintext port and any PayPal app could connect to any existing topic. This was an operational risk for business-critical data.

📄 From the source: With ACLs, access is only via a SASL port. Apps must authenticate and be authorized, and must declare their intent (producer vs consumer) for the topic. These security changes are incorporated into the client library.

📄 From the source: PayPal implemented ACLs across all clusters using a **unique application context** assigned to each PayPal app for identification. This provided a record of access and reduced maintenance effort.

📄 From the source: PayPal created internal Kafka libraries to support a secure environment and to make integration easy across PayPal frameworks and services.

📄 From the source: They highlight three major libraries:

📄 From the source: (1) **Resilient Client Library** integrates with a discovery service so developers don’t need to know the discovery/config internals. When the client establishes connectivity, it fetches broker information and default/overridden producer/consumer configuration at startup.

📄 From the source: Resilient client library benefits:
- topic portability within clusters and across environments
- reduced business impact from operational changes
- developer efficiency

📄 From the source: (2) **Monitoring Library** publishes critical metrics for client apps. PayPal uses Micrometer to publish metrics, allowing them to evolve which metrics are emitted and how they monitor the platform.

📄 From the source: Monitoring library benefits:
- app teams can set alerts and be notified
- helps keep Kafka platform stable
- enables action within minutes

📄 From the source: (3) **Kafka Security Library**: all apps must be SSL authenticated to connect. The library pulls certificates and tokens to authenticate at startup.

📄 From the source: PayPal supports 800+ apps; the security library avoids end-user overhead for certificate updates and key rotations, and requires minimal know-how for authn/authz.

📄 From the source: PayPal redesigned a **Kafka QA Platform**. The prior environment was cluttered with ad-hoc topics on a few clusters and had feature disparity versus production. Developers created random topics for testing, which caused issues when moving to production due to configuration/cluster/topic differences.

📄 From the source: The new QA platform is production-like and highly available. It provides **one-to-one mapping between production and QA clusters**, follows the same security standards as production, and is hosted in **Google Cloud Platform (GCP)** with brokers spread across zones using **rack awareness**.

📄 From the source: After evaluating SKUs and optimizing cost, PayPal reports the new QA platform:
- reduced cloud costs by **75%**
- improved performance by **~40%**

📄 From the source: For **monitoring and alerting**, a key challenge is monitoring efficiently and alerting with low overhead. Kafka provides many metrics, but PayPal fine-tuned a subset to identify issues faster. Brokers, ZooKeepers, MirrorMakers, and clients send key health and machine metrics. Each metric has an alert with abnormal thresholds. PayPal also has SOPs for each alert to help SRE resolve issues.

📄 From the source: PayPal has a Kafka Metrics library that filters metrics. Metrics are registered in Micrometer and sent to a SignalFX backend through the SignalFX agent, which runs on brokers, ZooKeepers, MirrorMakers, and Kafka clients.

📄 From the source: PayPal lists open-source contributions:
- **KIP-351**: visibility of “under min in-sync-replicas”
- **KIP-427**: monitor clusters with “any at-min-in-sync-replicas”
- **KIP-517**: monitor consumer “user polling behavior”

📄 From the source: For **configuration management**, PayPal stores Kafka infra metadata (topics, clusters, applications, etc.) in an internal configuration management system that serves as a single source of truth. Backups are frequent. This enables cluster rebuild in “a couple of hours” after data loss.

📄 From the source: For **enhancements and automation**, PayPal built tools to perform operational tasks quickly: CRUD for clusters/topics, metadata management, patching, and deploying changes.

📄 From the source: On **patching security vulnerabilities**, PayPal runs Kafka brokers on **bare metal**, while ZooKeeper and MirrorMaker run on **VMs**. Patching is frequent due to security vulnerabilities.

📄 From the source: Topics are configured with replication factor **3**. Bare-metal restarts during patching can cause under-replicated partitions. If consecutive brokers restart, it can cause data loss. PayPal built a plugin that queries “under replicated partition” status before patching. This allows parallel patching at the cluster level, but ensures only one broker is patched at a time.

📄 From the source: For **security enhancements**, Kafka before v2.6.0 only loaded certificates from the filesystem. PayPal contributed **KIP-519** to make SSL context/engine extensible, helping brokers/clients meet PayPal security standards.

📄 From the source: For **operational automation**, PayPal describes:

📄 From the source: (1) **Topic onboarding**: app teams submit a request via an onboarding dashboard. The Kafka team reviews capacity requirements and selects a cluster via a capacity analysis tool. For first-time apps, a unique token is generated and assigned for authenticating client access. ACLs are created for app/topic/role. Then the app can connect.

📄 From the source: (2) **MirrorMaker onboarding**: PayPal sets up MirrorMakers to mirror data from a source cluster to a destination cluster for use cases where producer and consumer run in different zones.

📄 From the source: (3) **Repartition assignment enhancements**: partition reassignment redistributes partitions among brokers when scaling up brokers, performing maintenance, or replacing brokers. By default Kafka reassigns all partitions (including healthy ones). PayPal modified this to reassign only under-replicated partitions on affected brokers. This avoids unpredictably long re-partitioning times.

📄 From the source: Previously, without this optimization, re-partitioning could make clusters unavailable for “a couple of days” depending on data volume, impacting availability.

📄 From the source: Key learnings:
- Operating Kafka at large scale requires tooling for regular operations (cluster install, topic admin, patching). PayPal continues improving automation to reduce overhead and manual work.
- Monitoring/alerting on important health metrics is critical. Beyond basic metrics (bytes in/out, CPU, disk), they must fine-tune to get actionable alerts.
- Early focus on onboarding many apps led to losing track of applications, which hurt during maintenance. ACLs improved know-how and security. They are building tools to automate ACL management.
- Benchmarking on on-prem and public cloud with different configs improved operational efficiency for performance and cost.

📄 From the source: Conclusion: PayPal aims to provide seamless integration with minimal friction and highest availability, and will keep building tools to scale with increasing traffic.

📄 From the source: The post closes with acknowledgements of contributors and leaders.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Apache Kafka | An open-source distributed event streaming system used to publish/subscribe to ordered logs of events, and the core platform PayPal is scaling. |
| Event streaming | Continuous ingestion and delivery of events (records) as they happen, rather than batch files. |
| Message / record | A single Kafka datum (key, value, headers, timestamp) appended to a partition log. |
| Topic | A named stream in Kafka, split into partitions for scale and parallelism. |
| Partition | An ordered, append-only log within a topic; the unit of ordering and parallelism. |
| Broker | A Kafka server process that stores partitions and serves produce/fetch requests. |
| Cluster | A set of brokers (and controllers) that collectively host topics/partitions. |
| ZooKeeper | The older Kafka metadata/coordination dependency (pre-KRaft), used here as part of PayPal clusters. |
| MirrorMaker | Kafka’s replication tool that consumes from one cluster and produces to another for cross-DC/DR and cross-zone data flows. |
| Data center (DC) | A physical site with compute/storage/network where clusters run; PayPal has multiple. |
| Security zone | A segmentation boundary (policy + network controls) based on data classification and business requirements. |
| Disaster recovery (DR) | Keeping data and service continuity in case a DC/zone fails, often using replicated clusters. |
| Availability (99.99%) | Fraction of time a service is usable; 99.99% implies tight operational discipline and fast recovery. |
| Bootstrap servers | Initial broker addresses a client uses to fetch the cluster metadata and discover leaders for partitions. |
| Client | An application producing to or consuming from Kafka (Java/Python/Spark/Node/Go etc.). |
| Producer | Client role that writes records to a topic partition. |
| Consumer | Client role that reads records from topic partitions. |
| Consumer group | A set of consumers that split partitions among themselves for parallelism and failover. |
| Consumer poll loop | The repeated `poll()` pattern by which a consumer fetches records and commits progress; poor behavior can cause lag/rebalances. |
| Configuration (Kafka configs) | Producer/consumer/broker settings (timeouts, batching, security, retries) that strongly affect reliability and performance. |
| Kafka Config Service | PayPal’s stateless service that provides bootstrap addresses and standardized client configs to reduce hardcoding and config drift. |
| Service discovery | Mechanism to map logical names to actual endpoints; the config service effectively acts as Kafka discovery for clients. |
| Hardcoded broker IPs | The anti-pattern PayPal fixed, where apps embed broker endpoints and break during maintenance. |
| Access Control List (ACL) | Rules that authorize which principals can perform which operations (produce/consume/admin) on which topics/clusters. |
| SASL | Authentication framework used by Kafka to authenticate clients over a secure port (vs plaintext). |
| SSL/TLS | Encryption + (often) mutual authentication used to secure traffic and validate identities. |
| Authentication vs authorization | Authentication proves who you are, authorization decides what you can do (ACLs). |
| Application context | PayPal-specific identity assigned to each app to track and enforce access across clusters/topics. |
| Resilient Client Library | PayPal library that hides discovery/config complexity and improves portability across clusters/environments. |
| Topic portability | Ability to move a topic (or its hosting cluster) without breaking clients, usually by abstracting endpoints and config. |
| Monitoring Library | PayPal library that emits client metrics so app health and Kafka interactions can be monitored. |
| Micrometer | A metrics facade in Java ecosystems, used here to register/emit metrics consistently. |
| SignalFX | Monitoring backend (now part of Splunk Observability) receiving metrics via agents. |
| SignalFX agent | Host agent running on brokers/clients that forwards metrics to the backend. |
| Metrics filtering | Selecting a smaller subset of metrics to reduce noise and focus alerts on actionable signals. |
| SOP (Standard Operating Procedure) | A runbook for alerts explaining diagnosis and remediation steps for oncall/SRE. |
| KIP | Kafka Improvement Proposal, the process/docs for proposing and implementing Kafka changes. |
| KIP-351 | A Kafka change PayPal contributed, improving visibility when replicas are under the configured ISR minimum. |
| KIP-427 | A Kafka change PayPal contributed, improving cluster monitoring for partitions at min ISR. |
| KIP-517 | A Kafka change PayPal contributed, improving monitoring of consumer polling behavior. |
| KIP-519 | A Kafka change PayPal contributed, making SSL context extensible (relevant pre-2.6.0 limitations). |
| min.insync.replicas (min ISR) | Broker/topic setting defining the minimum number of in-sync replicas required to accept writes (for durability). |
| In-sync replicas (ISR) | Replica set currently caught up to the leader; writes can be acknowledged by ISR members for durability. |
| Under replicated partition (URP) | A partition whose replicas are not fully in sync (some replicas behind or offline). |
| Replication factor (RF=3) | Number of replicas per partition (here: three) for durability and availability. |
| Partition reassignment | Moving partitions between brokers to rebalance or evacuate brokers during maintenance or scaling. |
| Bare metal | Running directly on physical servers; PayPal runs Kafka brokers this way. |
| Virtual machine (VM) | A virtualized host; PayPal runs ZooKeeper and MirrorMaker on VMs. |
| QA platform | Production-like non-prod environment where developers test changes before deploying to production. |
| One-to-one mapping (prod↔QA) | PayPal’s QA design where each production cluster has a corresponding QA cluster to reduce rollout surprises. |
| Rack awareness | Kafka feature to spread replicas across racks/zones to survive localized failures; used in GCP QA. |
| SKU | Cloud machine shape/type; selecting the right one impacts cost and performance. |
| Capacity analysis tool | Tool that recommends a cluster for onboarding based on available capacity and requirements. |
| Onboarding dashboard | Workflow system where app teams request topics, tokens, and access. |
| Token | Credential issued to an app (as described) used to authenticate access to Kafka topics. |
| Configuration management system | PayPal’s internal source of truth for Kafka infra metadata, enabling fast rebuild after data loss. |
| CRUD operations | Create/Read/Update/Delete operations; automated here for clusters/topics/metadata to reduce toil. |

## TL;DR (5 bullets max)

- **PayPal scaled Kafka from a few clusters (2015) to 85+ clusters, 1,500+ brokers, 20k+ topics, and ~2k MirrorMaker nodes**, while reporting **99.99% availability** and **holiday peaks of 21M msgs/sec**.
- **The key operational unlock was abstraction**: a **Kafka Config Service** + **client libraries** eliminated hardcoded broker IPs and standardized configs across many languages/frameworks.
- **Security and “knowing who’s using what” was the second unlock**: fleet-wide **SASL + ACLs** tied to a unique app context reduced risk and maintenance surprises.
- **Observability and runbooks made scale operable**: curated metrics via **Micrometer → SignalFX**, alerts with SOPs, plus upstream contributions (KIPs) to monitor ISR/polling issues.
- **Automation reduced outage risk**: patching guarded by URP checks, automated onboarding (topics, tokens, ACLs), and optimized partition reassignment to avoid multi-day unavailability.

## 1. Prerequisites — concepts you need first

### Kafka’s core data model (topics, partitions, brokers)
**What it is:** Kafka stores each topic as many ordered partition logs. Brokers host partitions and serve reads/writes.
**Why it matters here:** All scaling and operations (rebalancing, replication, ACLs, mirroring) ultimately act on partitions on brokers.
**How it works (tiny example):**
- 💭 Assumption / hypothetical: Topic `risk_events` has 3 partitions.
- Producer chooses a partition (often by hashing key), and appends records.
- Consumers read from each partition in order.

```
Partition 0: [e0, e3, e6, ...]
Partition 1: [e1, e4, e7, ...]
Partition 2: [e2, e5, e8, ...]
```

### Replication, ISR, and why “min ISR” shows up in ops
**What it is:** Each partition is replicated (PayPal says replica set of 3). The leader accepts writes, followers replicate. ISR is the set of replicas caught up enough.
**Why it matters here:** Patching and broker restarts risk URPs and, if mishandled, data loss or unavailability. PayPal even contributed KIPs around ISR visibility.
**How it works (tiny example):**
- RF=3 replicas: leader + 2 followers.
- If `min.insync.replicas = 2`, Kafka can accept writes only when at least 2 replicas are in ISR.
- If one broker is down, you might still have 2 ISR replicas, safe. If two go down, you can’t accept acknowledged writes without relaxing guarantees.

### Bootstrap servers and client metadata refresh
**What it is:** Clients start with a small list of brokers (bootstrap servers) to fetch cluster metadata (brokers, topic partitions, leaders).
**Why it matters here:** Hardcoding IPs causes “maintenance nightmares” when brokers are replaced; PayPal’s config service solves this.
**How it works (tiny example):**
- Client starts with `bootstrap=[b1,b2]`.
- It asks for metadata, learns partition leaders are on `b7` and `b9`.
- It connects directly to those leaders.

### MirrorMaker as “consume then produce” replication
**What it is:** MirrorMaker replicates data between clusters by consuming from a source cluster and producing to a destination cluster.
**Why it matters here:** PayPal uses it for DR and cross-security-zone communication.
**How it works (tiny example):**
- MirrorMaker consumer reads `risk_events` from Cluster A.
- MirrorMaker producer writes to `risk_events` in Cluster B.
- Offsets/checkpointing determine how far replication progressed.

### ACLs + SASL/SSL basics (authn/authz at scale)
**What it is:** SASL/SSL authenticate an app identity. ACLs authorize produce/consume operations per topic.
**Why it matters here:** PayPal moved from plaintext “anyone can access any topic” to explicit, auditable access.
**How it works (tiny example):**
- App presents token/cert at startup (security library fetches them).
- Broker authenticates identity.
- Broker checks ACL: “App X can produce to topic Y” before accepting writes.

### Observability pipeline (metrics → backend → alerts)
**What it is:** Services emit metrics, agents ship them, backend stores and alerts.
**Why it matters here:** At PayPal’s fleet scale, “tons of metrics” must be filtered to actionable ones with SOPs.
**How it works (tiny example):**
- Client emits `consumer_lag=1200` via Micrometer.
- Agent ships to SignalFX.
- Alert triggers when lag > threshold for N minutes.

## 2. The problem

📄 From the source: PayPal’s Kafka traffic and fleet grew massively (85+ clusters, 1,500+ brokers), supporting business-critical workloads and holiday spikes reaching **21M msgs/sec**.

📄 From the source: The operational pain points weren’t just raw throughput. They were about **operating at scale** with:
- many programming languages and frameworks,
- legacy apps,
- many clusters across **data centers** and **security zones**,
- frequent maintenance (upgrades, patching, disk failures, broker replacements),
- and strong security requirements.

📄 From the source: Specific “why it broke” examples:
- **Hardcoded broker IPs** meant any broker replacement could break clients and trigger incidents.
- **Clients overriding Kafka configs without understanding** caused noise and support escalations.
- **Plaintext access and no ACLs** meant any app could connect to any topic, unacceptable for business-critical data.
- **Patching** bare-metal brokers could lead to URPs and data loss risk if consecutive brokers were restarted.
- **Default partition reassignment behavior** could cause unpredictable, extremely long rebalancing, even days of cluster unavailability.

So the real problem is: **how do you keep Kafka reliable when growth increases both scale and operational complexity**?

## 3. The solution at a glance

```mermaid
flowchart LR
  %% High-level platform picture synthesized from the post (components named in the source).

  subgraph Z1["Security Zone A"]
    AppA["Applications\n(Java, Python, Spark, Node, Go)"]
    Cfg["Kafka Config Service\n(stateless, HA)"]
    subgraph KA["Kafka Cluster A"]
      B1["Brokers"]
      ZK1["ZooKeepers"]
    end
    AppA -->|"bootstrap + standard configs"| Cfg
    Cfg -->|"bootstrap servers"| AppA
    AppA -->|"produce/consume"| B1
  end

  subgraph Z2["Security Zone B / DR"]
    subgraph KB["Kafka Cluster B"]
      B2["Brokers"]
      ZK2["ZooKeepers"]
    end
    AppB["Downstream apps\n(analytics, compliance, etc.)"]
    AppB -->|"consume"| B2
  end

  MM["MirrorMaker fleet\n(~2000 nodes)"]
  B1 -->|"mirror"| MM -->|"mirror"| B2

  subgraph Obs["Monitoring & Alerting"]
    Agent["SignalFX agent\n(on brokers, ZK, MM, clients)"]
    SFX["SignalFX backend"]
    SOP["Alerts + SOPs"]
    Agent --> SFX --> SOP
  end

  subgraph CM["Configuration Management"]
    Meta["Infra metadata\n(topics, clusters, apps)"]
  end

  AppA -."client metrics".-> Agent
  B1 -."broker metrics".-> Agent
  MM -."replication metrics".-> Agent
  B2 -."broker metrics".-> Agent
  Meta -."source of truth".-> Cfg
```

In one sentence: **PayPal made Kafka operable at huge scale by standardizing client connectivity/config, enforcing security with ACLs, building strong observability, and automating risky operations (patching, onboarding, and partition reassignment), while using MirrorMaker for cross-DC and cross-zone replication.**

## 4. How it works — step by step

We’ll use one running example end-to-end.

💭 Assumption / hypothetical (running example): A PayPal service `risk-detector` produces `RiskEvent` records to topic `risk_events_v1` in **Security Zone A**, and a compliance pipeline in **Security Zone B** needs the same data. MirrorMaker replicates `risk_events_v1` from Cluster A to Cluster B for cross-zone consumption and DR.

### 4.1 Record shape (concrete example)

💭 Assumption / hypothetical: One event record looks like:

```json
{
  "event_id": "e-814b",
  "account_id": "a-00291",
  "risk_score": 0.93,
  "reason": "velocity_spike",
  "ts": "2023-11-24T10:15:02Z"
}
```

### 4.2 Numbered flow (what happens on a normal day)

1. **App starts** and initializes Kafka client.
2. **Client calls Kafka Config Service** to obtain:
   - current bootstrap servers for its target cluster,
   - standard producer/consumer configs,
   - security settings (SASL/SSL) integration via libraries.
3. **Client authenticates** (security library pulls certs/tokens) and connects to Kafka over SASL/SSL.
4. **Producer writes** to `risk_events_v1`. Brokers append to partition logs.
5. **Kafka replicates within the cluster** (RF=3 in PayPal’s description) to keep partitions durable.
6. **MirrorMaker consumes** from Cluster A and **produces** into Cluster B.
7. **Consumers in Zone B** read from Cluster B.
8. **Metrics flow** from clients/brokers/MM/ZK via Micrometer + SignalFX agents to the backend.
9. **Alerts** trigger on abnormal thresholds; SREs follow SOPs to remediate.

### 4.3 Sequence diagram (control + data + observability)

```mermaid
sequenceDiagram
  participant App as risk-detector app
  participant Cfg as Kafka Config Service
  participant Src as Kafka Cluster A
  participant MM as MirrorMaker
  participant Dst as Kafka Cluster B
  participant Cons as compliance consumer
  participant Agent as SignalFX agent
  participant SFX as SignalFX backend

  App->>Cfg: Request bootstrap + standard configs
  Cfg-->>App: Return bootstrap servers + config bundle
  App->>Src: SASL/SSL connect, produce RiskEvent
  Src-->>App: Ack write (subject to ISR policy)

  MM->>Src: Consume from risk_events_v1
  MM->>Dst: Produce mirrored RiskEvent

  Cons->>Dst: Fetch records
  Dst-->>Cons: Deliver records

  App->>Agent: Emit client metrics (Micrometer)
  Src->>Agent: Emit broker metrics
  MM->>Agent: Emit mirroring metrics
  Agent->>SFX: Forward time series
  SFX-->>Agent: Alert notifications (when thresholds hit)
```

## 5. Deep dive — internals

### 5.1 Fleet scale and “why ops dominates at this size”

In simple terms: Once you have **85+ clusters** and **1,500+ brokers**, the hardest problems are often operational: safe maintenance, preventing config drift, and keeping security/observability consistent.

📄 From the source: PayPal’s fleet scale includes 20k+ topics and ~2k MirrorMaker nodes, with 99.99% availability.

🧠 Engineering knowledge: At this size, you fight:
- **configuration drift** (every team tweaks producer timeouts differently),
- **dependency drift** (different client versions),
- **unknown dependencies** (who consumes what),
- **blast radius** (one “simple” broker replacement affects many apps),
- and **slow operations** (partition reassignment, patching) that can become outages.

**Worked example (why standardization matters):**

💭 Assumption / hypothetical: imagine **800 apps** each choose their own “Kafka client config profile” (timeouts, batching, retries, security knobs). Even if there are only **5** common profiles in practice, you now have to support up to:

\[
800 	imes 5 = 4000\ 	ext{app-config combinations}
\]

That makes maintenance risky because you don’t know which apps will break on a broker replacement or a config change.

| Operational scaling axis | What grows | What breaks first | What PayPal built (from the post) |
|---|---|---|---|
| Fleet size | brokers, clusters, topics | manual ops becomes impossible | automation + safe procedures |
| Client diversity | many languages/frameworks | config drift, inconsistent behavior | config service + client libraries |
| Security requirements | zones, authn/authz | unknown access, unsafe defaults | SASL + ACLs + app identity |
| Cross-zone needs | DR, data sharing | replication lag, ops overhead | MirrorMaker + monitoring |

### 5.2 Kafka Config Service (standardization + endpoint indirection)

In simple terms: It replaces “hardcoded broker IPs” with a single stable dependency that hands clients the right endpoints and safe defaults.

📄 From the source: Before the service, broker replacements caused incidents; clients overriding configs created noise.

**Key idea:** Move from N×M coordination (many app teams × many clusters) to a single interface.

```mermaid
flowchart TD
  App["App starts"] --> Req["Call config service"]
  Req --> Bundle["Receive bootstrap + config bundle"]
  Bundle --> Conn["Connect to brokers"]
  Conn --> Run["Produce/consume"]
  Note["If broker set changes"] --> Restart["Restart app"] --> Req
```

🧠 Engineering knowledge: This “config service” is doing at least three things at once:
- **service discovery** for Kafka bootstrap servers,
- **policy enforcement** (safe defaults, forbidden overrides),
- **change propagation** (clients pick up changes via restart).

💭 Assumption / hypothetical: A config bundle might include:
- `bootstrap.servers`
- security configs (SASL mechanism, TLS truststore locations)
- producer batching defaults
- consumer session timeouts

### 5.3 ACLs (security + dependency inventory)

In simple terms: ACLs make access explicit and auditable, which improves security *and* makes maintenance safer because you know who depends on a topic.

📄 From the source: PayPal moved from plaintext access (any app to any topic) to SASL + ACLs, with a unique application context per app.

**Why this reduces maintenance effort:** When you need to migrate brokers/topics, you can:
- enumerate producers/consumers,
- contact owners,
- stage migrations,
- and detect unexpected access.

**A simple ACL model (illustrative):**

| Identity (app context) | Topic | Operation | Allowed? |
|---|---|---:|---:|
| `risk-detector` | `risk_events_v1` | PRODUCE | ✅ |
| `risk-detector` | `risk_events_v1` | CONSUME | ❌ |
| `compliance-pipeline` | `risk_events_v1` | CONSUME | ✅ |

🧠 Engineering knowledge: At large orgs, ACL management itself becomes toil. The post hints at building tools to automate ACL lifecycle to avoid turning security into a manual bottleneck.

### 5.4 PayPal Kafka libraries (resilience, monitoring, security)

In simple terms: Libraries standardize behavior across languages/frameworks so the platform can evolve without breaking apps.

📄 From the source: PayPal highlights resilient client, monitoring, and security libraries.

#### Resilient client library

In simple terms: It hides discovery/config internals so app teams don’t “know about brokers” at all.

📄 From the source: It integrates with discovery service and fetches brokers and configs at startup.

💭 Assumption / hypothetical: Typical flow:
1. App loads the library.
2. Library calls config/discovery.
3. Library constructs Kafka client with standardized configs.

#### Monitoring library

In simple terms: It ensures client-side metrics exist and are consistent.

📄 From the source: Uses Micrometer and enables alerts/actions within minutes.

**Worked example (hypothetical metrics):**

| Metric | Why it matters |
|---|---|
| `producer_error_rate` | Detects auth/config issues or broker problems. |
| `consumer_lag` | Detects downstream slowness or rebalancing. |
| `request_latency_p99` | Detects network/broker saturation. |

#### Security library

In simple terms: It automates “getting the right credentials” so 800+ apps don’t each reinvent TLS and token rotation.

📄 From the source: Pulls certificates/tokens at startup and avoids overhead during certificate updates and key rotations.

🧠 Engineering knowledge: Centralizing credential fetch/rotation reduces outage risk from expired certs and reduces security exceptions.

### 5.5 QA platform redesign (prod-like testing + cost/perf)

In simple terms: A production-like QA environment prevents “works in QA, breaks in prod” caused by config and feature disparity.

📄 From the source: PayPal created a new QA platform with one-to-one mapping with production clusters, hosted on GCP across zones with rack awareness.

```mermaid
flowchart LR
  subgraph Prod["Production"]
    P1["Prod Cluster 1"]
    P2["Prod Cluster 2"]
  end
  subgraph QA["QA (GCP, multi-zone, rack-aware)"]
    Q1["QA Cluster 1 (maps to Prod 1)"]
    Q2["QA Cluster 2 (maps to Prod 2)"]
  end
  P1 -."1:1 mapping".-> Q1
  P2 -."1:1 mapping".-> Q2
```

📄 From the source: Reported outcomes:
- **75% lower cloud cost**
- **~40% higher performance**

🧠 Engineering knowledge: “Performance” here could mean throughput, latency, or stability under load; the post doesn’t define the benchmark, so treat it as the author’s measured outcome without assuming specifics.

### 5.6 Monitoring and alerting pipeline (signal over noise)

In simple terms: They curate Kafka’s huge metric surface into a smaller, actionable set and connect it to alerts + SOPs.

📄 From the source: Brokers, ZooKeepers, MirrorMakers, and clients send health/machine metrics; each has alerts and SOPs.

```mermaid
flowchart TD
  C["Clients"] -->|"Micrometer"| M["Metrics registry"]
  B["Brokers/ZK/MM"] -->|"host + service metrics"| A["SignalFX agent"]
  M --> A --> S["SignalFX backend"] --> Al["Alerts"] --> SOP["SOPs / runbooks"]
```

🧠 Engineering knowledge: Good Kafka alerting typically includes:
- broker disk usage and IO latency,
- network saturation,
- controller health,
- under replicated partitions,
- consumer lag and rebalances,
- produce/fetch request latencies,
- and error rates (auth failures, timeouts).

📄 From the source: PayPal contributed KIPs 351/427/517 for better visibility into ISR/min-ISR states and consumer polling behavior.

### 5.7 Configuration management as disaster recovery enabler

In simple terms: If you lose a cluster or metadata, you can rebuild quickly only if you have a complete, current source of truth.

📄 From the source: PayPal stores infra metadata (topics, clusters, apps) in an internal config management system, backed up frequently, enabling rebuild “in a couple of hours”.

🧠 Engineering knowledge: This metadata usually includes:
- topic configs (partitions, RF, retention, cleanup policy),
- ACLs,
- cluster topology (brokers, racks, zones),
- and ownership/dependency mappings.

**Example: what “source of truth” metadata might look like (illustrative):**

💭 Assumption / hypothetical: a single topic entry in configuration management could be stored as:

```json
{
  "cluster": "kafka-prod-zone-a-17",
  "topic": "risk_events_v1",
  "partitions": 96,
  "replication_factor": 3,
  "retention_ms": 259200000,
  "min_insync_replicas": 2,
  "acls": [
    {"app": "risk-detector", "op": "PRODUCE"},
    {"app": "compliance-pipeline", "op": "CONSUME"}
  ]
}
```

```mermaid
flowchart TD
  Loss["Cluster loss / metadata loss"] --> Src["Configuration management
(source of truth)"]
  Src --> Rebuild["Recreate clusters/topics/ACLs
from metadata"]
  Rebuild --> Restore["Restore service
(in hours)"]
```

### 5.8 Patching automation guarded by URP checks

In simple terms: Patching is dangerous because restarting brokers reduces replica health. PayPal gates patching on real-time replication health to avoid data loss.

📄 From the source: Brokers run on bare metal, ZK/MM on VMs. Topics have RF=3. A plugin queries under replicated partitions before patching, enabling parallel patching across clusters but only one broker at a time within a cluster.

**Why “one broker at a time” helps:**
- With RF=3, losing one broker still leaves 2 replicas.
- Restarting consecutive brokers can drop ISR below safe thresholds.

**Operational sketch:**

```
For each cluster:
  patch coordinator picks next broker
  if cluster has URPs:
    do not patch now
  else:
    patch exactly one broker
```

🧠 Engineering knowledge: This is a classic “safety check before disruption” pattern (also used in Kubernetes disruption budgets, etc.).

### 5.9 Topic onboarding workflow (capacity + identity + ACLs)

In simple terms: Onboarding is standardized so new topics don’t overload clusters and access is secured by default.

📄 From the source: App teams submit requests via dashboard, capacity tool selects cluster, first-time apps get a token, then ACLs are created based on roles.

```mermaid
flowchart TD
  Req["App requests new topic"] --> Rev["Review capacity requirements"]
  Rev --> Cap["Capacity analysis tool selects cluster"]
  Cap --> Tok["Generate token (if first time)"]
  Tok --> ACL["Create ACLs for app/topic/role"]
  ACL --> Ready["App can connect"]
```

🧠 Engineering knowledge: Doing this in a workflow also makes it possible to enforce naming conventions, quotas, retention defaults, and cost controls.

### 5.10 MirrorMaker onboarding (cross-zone / cross-DC data flows)

In simple terms: MirrorMaker is provisioned when producers and consumers run in different zones, so data is available where it’s needed.

📄 From the source: PayPal sets up MirrorMakers for specific use cases where producers and consumers run in different zones.

💭 Assumption / hypothetical diagram (because the referenced figure isn’t included in the cached plaintext):

```mermaid
flowchart LR
  subgraph ZA["Zone A"]
    SA["Source Kafka cluster"]
  end
  subgraph ZB["Zone B"]
    DA["Destination Kafka cluster"]
  end

  MM["MirrorMaker\n(consume A → produce B)"]
  SA -->|"consume topics"| MM -->|"produce mirrored topics"| DA
```

🧠 Engineering knowledge: In production, you also need:
- lag monitoring on MirrorMaker,
- failure/retry behavior,
- naming/ACL rules for mirrored topics,
- and clear DR runbooks (failover vs active-active).

### 5.11 Partition reassignment enhancement (move only what’s unhealthy)

In simple terms: Reassigning *everything* during maintenance can take forever and make availability unpredictable. Reassigning only what’s necessary reduces blast radius and time.

📄 From the source: Default Kafka reassignment moves all partitions, including healthy ones. PayPal modified it to reassign only under-replicated partitions on affected brokers, avoiding multi-day unavailability.

**Worked example (hypothetical):**
- Cluster has 10,000 partitions.
- Maintenance touches 50 brokers.
- Default reassignment might churn many partitions across the whole cluster.
- Optimized approach targets only partitions whose replicas became under replicated due to the affected brokers.

🧠 Engineering knowledge: The operational win is reducing:
- network IO (replication traffic),
- disk IO (log segment copying),
- controller load,
- and the risk of cascading latency spikes.

## 6. Scaling & performance math

📄 From the source: Peak holiday rates reached **21 million messages/sec** and daily totals hit **1.32 trillion/day**.

### 6.1 Convert daily volume to average throughput

🧠 Engineering knowledge (simple math):
- There are 86,400 seconds/day.
- Average messages/sec for 1.32T/day is:

\[
\frac{1.32\times 10^{12}}{86400} \approx 15.3\times 10^{6}\ \text{msgs/sec}
\]

So **15.3M msgs/sec average** implies **21M msgs/sec peak** is plausible during spikes.

### 6.2 Estimate network and disk throughput (assumptions labelled)

💭 Assumption / hypothetical: average message payload size = 500 bytes (after headers), and Kafka uses replication factor 3.

- Ingress payload bandwidth at 21M msgs/sec:

\[
21\times 10^6 \times 500\ \text{B/sec} \approx 10.5\ \text{GB/sec}
\]

- With RF=3, internal replication multiplies write IO. If the leader writes once and two followers replicate, total write traffic could be roughly 3× payload (ignoring compression and protocol overhead).

\[
\text{Write-side data movement} \approx 31.5\ \text{GB/sec (payload-equivalent)}
\]

🧠 Engineering knowledge: The real bottlenecks at this scale are often:
- broker disk IO (sequential writes + page cache pressure),
- network bandwidth (inter-broker replication + client traffic),
- CPU (compression, encryption, request handling),
- and operational bottlenecks (safe patching, reassignment, misconfig).

### 6.3 What changes at 10× and 100×?

💭 Assumption / hypothetical scaling thought experiment:
- 10× peak = 210M msgs/sec
- 100× peak = 2.1B msgs/sec

At 10×, you likely need:
- many more clusters (horizontal scale),
- stricter tenancy boundaries to avoid noisy neighbors,
- more automation and stronger “policy by default” (config service + libraries),
- and rethinking cross-DC replication capacity.

At 100×, you likely need:
- aggressive data reduction (filtering, aggregation, sampling),
- tiered storage and/or specialized pipelines,
- potentially different architectures for some workloads (e.g., metrics aggregation not raw events).

📄 From the source: PayPal emphasizes the operational side (tooling, monitoring, ACLs, automation, benchmarking) as the sustainable way to scale.

## 7. Design decisions & alternatives

### 7.1 Key decisions in the post (and why they make sense)

| Decision | Why it helps | Main tradeoff |
|---|---|---|
| Config service + standardized configs | Prevents outages from hardcoded endpoints and config drift | Central dependency must be highly available and versioned |
| SASL + ACLs tied to app identity | Security + dependency inventory | ACL lifecycle can become operational toil without automation |
| MirrorMaker for cross-zone/DR | Decouples zones/DCs and enables DR | Adds replication lag and more moving parts to operate |
| Metric filtering + SOPs | Reduces alert fatigue and speeds response | Risk of missing rare issues if filtering is too aggressive |
| Guarded patching (URP checks) | Prevents data loss during maintenance | Slows patching when clusters are already unhealthy |
| Optimized partition reassignment | Reduces time and unavailability risk | Requires custom logic and careful validation |

### 7.2 Alternatives (when you might choose them)

🧠 Engineering knowledge:
- **Hardcoded bootstrap servers** (old approach): only acceptable for tiny, stable environments. Breaks at PayPal scale.
- **DNS-based discovery**: simpler than a full config service, but still limited for config policy and per-app controls.
- **Kafka KRaft (no ZooKeeper)**: newer Kafka architecture that removes ZooKeeper. Not in the source, but relevant as an evolution path; migration is non-trivial.
- **Cluster Linking / other replication tech**: alternatives to MirrorMaker depending on Kafka version and requirements (exact semantics vary).
- **Managed cloud Kafka**: could reduce operational burden, but security zones, data residency, and cost at PayPal scale may constrain it.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Broker disk fills up | disk utilization alerts, broker logs | produce latency spikes, partition offline | throttle, expand disk, move partitions | quotas, retention tuning, capacity planning |
| Under replicated partitions (URPs) increase | URP metrics, KIP-driven visibility | reduced durability, potential write failures (min ISR) | stop disruptions, restore brokers, reassignment | guarded patching, rack awareness |
| MirrorMaker lag grows | replication lag metrics, consumer lag on MM | DR/cross-zone data delayed | scale MM, fix source/dest bottleneck | capacity + monitoring on replication path |
| Config service outage | service health checks, error rates | client startups fail, config propagation delayed | failover, scale, rollback | HA stateless design, caching, SLOs |
| Misconfigured clients override defaults | client error rate/latency anomalies | instability, support load | rollback configs, restart apps | standard config bundles + libraries |
| Expired certs/tokens | auth failures, handshake errors | widespread connection failures | rotate credentials, restart | security library automation, rotation alerts |
| Consumer poll stalls / slow processing | KIP-517 style polling metrics, lag alerts | lag buildup, downstream delays | scale consumers, tune batch sizes | monitoring, backpressure, SOPs |
| Partition reassignment churn | reassignment progress metrics, latency | cluster unavailability risk | pause reassignment, targeted moves | move only URP/affected partitions |
| ZooKeeper instability | ZK metrics, session expirations | controller/metadata issues | stabilize ZK, reduce load | capacity, tuning, future architectural changes |

## 9. Critical evaluation

**Strengths (evidence from the post):**
- 📄 From the source: Clear operational focus: standardization, security, monitoring, automation.
- 📄 From the source: Concrete scale indicators (clusters, brokers, topics, MM nodes) and peak volumes.
- 📄 From the source: They address both “platform usability” (plug-and-play) and “platform safety” (ACLs, guarded patching).

**What’s underspecified (so you should not assume it):**
- 📄 From the source: “40% performance improvement” is stated but not defined (throughput vs latency vs stability), and no benchmark methodology is described.
- 📄 From the source: MirrorMaker diagram/process is referenced but not provided in the cached text; exact operational steps are unclear.
- 📄 From the source: They mention many use cases and 100B+/day each, but no per-topic or per-cluster traffic distribution is given (hot partitions are a common hidden issue).

**Potential improvements (general patterns):**
- 🧠 Engineering knowledge: Automate ACL lifecycle fully (request, approval, expiration, audit) to avoid becoming a bottleneck.
- 🧠 Engineering knowledge: Add “ownership metadata” for topics (team, pager, SLA) to further reduce maintenance uncertainty.
- 🧠 Engineering knowledge: Build repeatable load tests that validate reassignment, patching, and failover under peak-like conditions.

## 10. Interview angle (Staff / Principal)

### 10.1 How to present this design

Frame it as an “operability scaling story”:
- Start with scale (trillions/day, 21M/sec peak).
- Explain that the bottleneck becomes operations and safety, not just throughput.
- Describe the four pillars:
  1) **abstraction/standardization** (config service + client libraries)
  2) **security and dependency clarity** (ACLs + identity)
  3) **observability** (filtered metrics + SOPs + upstream KIPs)
  4) **automation for risky ops** (guarded patching, onboarding, targeted reassignment)

### 10.2 Follow-up questions (with model answers)

**Q1: Why is hardcoding broker IPs so bad if Kafka clients have metadata refresh?**

A: Clients still need bootstrap endpoints to get metadata. If those endpoints go away or are wrong during maintenance, new clients can’t start and existing clients may fail during reconnections. A discovery/config service makes endpoints portable.

**Q2: How do ACLs reduce maintenance incidents beyond security?**

A: They create an inventory of which apps access which topics and whether they produce or consume. That dependency knowledge is crucial during migrations and broker replacements.

**Q3: Why can partition reassignment make a cluster unavailable for days?**

A: Reassignment triggers massive data movement and controller coordination. If it churns healthy partitions unnecessarily, it can saturate network/disk, increase URPs, and destabilize the cluster, especially under ongoing high write load.

**Q4: What’s the difference between monitoring brokers vs monitoring clients?**

A: Broker metrics tell you about cluster health (disk, network, requests, URPs). Client metrics tell you about end-to-end delivery (producer errors, consumer lag, poll behavior). You need both to localize issues quickly.

**Q5: How does “patch one broker at a time” prevent data loss?**

A: With RF=3, taking down one broker typically leaves enough replicas to satisfy ISR and retain durability. Restarting consecutive brokers can reduce ISR below safe thresholds, increasing risk of unclean leader election or write unavailability.

**Q6: What would you do if MirrorMaker falls behind during holiday peak?**

A: Treat it like a pipeline capacity issue: measure lag and throughput, scale MirrorMaker instances, tune consumer/producer configs, validate broker capacity on both sides, and ensure alerts/SOPs exist for replication lag.

### 10.3 Common mistakes

- Treating Kafka scaling as only “add more brokers” and ignoring client config drift.
- Enabling ACLs without automation and turning security into human bottlenecks.
- Alerting on every metric and drowning oncall teams.
- Performing reassignment/patching without safety gates (URP/ISR checks).

## 11. Key insights & reusable patterns

- **Endpoint indirection beats coordination:** Put a stable config/discovery layer between apps and volatile infrastructure.
- **Security can be an ops feature:** Identity + ACLs double as dependency inventory.
- **Curated observability beats raw metrics:** A smaller, well-chosen alert set + SOPs scales better.
- **Disruption must be guarded:** Always check “is the system healthy enough to disrupt?” before patching or moving data.
- **Only move what you must:** Targeted partition reassignment is a general principle for reducing blast radius.

## 12. Common misconceptions

- “Kafka clients can handle broker changes automatically.” They can, but only if bootstrap/discovery remains valid and configs are sane.
- “ACLs are just security.” They also improve operability by mapping dependencies.
- “More metrics is better.” Too many metrics without curation increases alert fatigue and slows response.
- “Reassignment is safe if Kafka supports it.” Default behaviors can be too heavyweight at scale and need operational constraints.

## 13. Revision cheat sheet

- **Scale facts (PayPal):** 85+ clusters, 1,500+ brokers, 20k+ topics, ~2k MirrorMakers, 99.99% availability, peak 21M msgs/sec, 1.32T/day.
- **Four pillars:** config service, ACLs + identity, observability + SOPs, automation (patching, onboarding, reassignment).
- **Ops safety:** RF=3 + URP checks, patch one broker at a time.
- **Replication:** MirrorMaker = consume in A, produce in B.

## 14. Self-test questions

1) Why do Kafka clients need bootstrap servers at all?
<details><summary>Answer</summary>
They need an initial set of brokers to fetch cluster metadata (brokers, partitions, leaders). Without working bootstrap endpoints, clients cannot start or recover connections reliably.
</details>

2) What operational risks come from hardcoding broker IPs?
<details><summary>Answer</summary>
Maintenance changes (broker replacement, patching, disk failures) can invalidate endpoints, causing startup failures and incidents. It also prevents seamless migrations and increases coordination overhead.
</details>

3) How do ISR and `min.insync.replicas` relate to durability?
<details><summary>Answer</summary>
ISR is the set of replicas caught up with the leader. `min.insync.replicas` sets how many must be in ISR for the broker to accept acknowledged writes, directly controlling durability under failures.
</details>

4) Why does “patch one broker at a time” help when RF=3?
<details><summary>Answer</summary>
Taking down one broker typically still leaves enough replicas to maintain ISR and avoid data loss. Restarting consecutive brokers can drop ISR too low and risk unavailability or unsafe behavior.
</details>

5) Why can default partition reassignment be dangerous at high scale?
<details><summary>Answer</summary>
It may move healthy partitions too, causing unnecessary data movement, saturating disk/network, increasing URPs, and lengthening maintenance windows unpredictably (even days under heavy load).
</details>

6) What’s the key tradeoff of using MirrorMaker for cross-zone replication?
<details><summary>Answer</summary>
It improves DR and cross-zone availability, but adds replication lag and operational complexity (monitoring lag, handling failures, provisioning capacity).
</details>

7) How do curated metrics + SOPs improve availability?
<details><summary>Answer</summary>
They reduce alert fatigue, speed diagnosis, and standardize remediation, allowing oncall teams to react quickly and consistently to anomalies.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | Kafka used for pipelines, integration, ingestion at PayPal; mission-critical; trillions/day | 📰 plain English intro, TL;DR |
| Goal | Scale Kafka with HA, fault tolerance, performance; reduce ops overhead; share learnings | 📰 plain English, §§2–3 |
| Contents list | Sections: Kafka at PayPal, Operating Kafka at PayPal, Cluster Management (Config Service, ACLs) | Overall structure, coverage map |
| Kafka at PayPal (2015) | Kafka introduced in 2015 with isolated clusters | 📰 Kafka at PayPal |
| Use cases list | Tracking, metrics, DB sync, logs, batch, risk, analytics/compliance | 📰 Kafka at PayPal |
| 100B+/day per use case | Each use case processes over 100B messages/day | 📰 Kafka at PayPal |
| Fleet scale numbers | 1500+ brokers, 20k+ topics, ~2k MirrorMakers, 85+ clusters, 99.99% availability | 📰 Kafka at PayPal, cheat sheet |
| Holiday peak numbers | Retail Friday 21M/sec, 1.32T/day; Cyber Monday 19M/sec, 1.23T/day | 📰 Kafka at PayPal; §6 math |
| Operating Kafka | Multiple DCs and security zones; clusters deployed by data classification | 📰 Operating Kafka; §3 diagram |
| MirrorMaker purpose | Mirror data across DCs for DR and inter-security-zone communication | 📰 Operating Kafka; §4 flow; §5.10 |
| Cluster composition | Brokers and ZooKeepers; clients connect to topics | 📰 Operating Kafka; keywords |
| Client diversity | Java, Python, Spark, Node, internal frameworks, Go | 📰 Operating Kafka; architecture diagram |
| Investment areas | Cluster mgmt, monitoring/alerting, config mgmt, enhancements/automation | 📰 Operating Kafka |
| Kafka Config Service (problem) | Hardcoded broker IPs caused incidents during maintenance; clients override configs | 📰 Config Service; §5.2 |
| Kafka Config Service (solution) | Stateless HA service pushes standard configs + bootstrap at app start; restart picks up changes | 📰 Config Service; §5.2 diagram |
| ACLs (before) | Plaintext port; any app could access any topic; risk | 📰 ACLs; §5.3 |
| ACLs (after) | SASL-only; authn/authz; explicit producer/consumer intent; unique app context | 📰 ACLs; §5.3 |
| PayPal libraries (overview) | Introduced libraries to ensure security and easy integration | 📰 Libraries; §5.4 |
| Resilient client library | Integrates with discovery; fetches broker info + configs at startup; portability | 📰 Libraries; §5.4 |
| Monitoring library | Publishes metrics via Micrometer; enables alerts and fast action | 📰 Libraries; §5.4; §5.6 |
| Security library | Pulls certs/tokens for SSL auth; avoids key mgmt overhead for 800+ apps | 📰 Libraries; §5.4 |
| QA platform (problem) | Old QA cluttered with ad-hoc topics; feature disparity; rollout issues | 📰 QA platform; §5.5 |
| QA platform (solution) | New prod-like QA, 1:1 mapping, GCP multi-zone rack-aware, same security | 📰 QA platform; §5.5 diagram |
| QA results | 75% cost reduction; ~40% performance improvement | 📰 QA platform; §5.5 |
| Monitoring/alerting approach | Fine-tuned subset of metrics; alerts for thresholds; SOPs for SRE | 📰 Monitoring; §5.6 |
| Metrics pipeline | Metrics library filters; Micrometer registry; SignalFX backend via agent on all components | 📰 Monitoring; §5.6 diagram |
| OSS KIPs | KIP-351/427/517 improvements for ISR visibility and poll behavior monitoring | 📰 Monitoring; keywords |
| Config management | Internal source of truth for infra metadata; frequent backups; rebuild in hours | 📰 Config mgmt; §5.7 |
| Automation overview | Automated CRUD for clusters/topics, metadata mgmt, patching, deployments | 📰 Enhancements; §5.8–5.11 |
| Patching details | Brokers on bare metal, ZK/MM on VMs; RF=3; plugin checks URP; patch one broker at a time | 📰 Patching; §5.8 |
| Security enhancement KIP-519 | Pre-2.6.0 cert loading limitation; contributed extensible SSL context | 📰 Security enhancements; keywords |
| Topic onboarding | Dashboard request; capacity tool; token issuance; ACL creation; then connect | 📰 Onboarding; §5.9 |
| MirrorMaker onboarding | MM configured to mirror topics when apps run in different zones | 📰 MirrorMaker onboarding; §5.10 |
| Repartition assignment enhancement | Modify to reassign only URP partitions on affected brokers; avoids days-long unavailability | 📰 Reassignment; §5.11 |
| Key learnings bullets | Tooling, actionable alerts, ACLs for tracking apps, benchmarking on-prem/cloud | 📰 Key learnings; §6–9 |
| Conclusion | Goal: seamless integration, least friction, highest availability; keep improving | 📰 Conclusion; insights |
| Acknowledgement | Lists contributors and leaders | 📰 plain English end |

## References

- PayPal Tech, “Scaling Kafka to Support PayPal’s Data Growth” (original Medium URL): `https://medium.com/paypal-tech/scaling-kafka-to-support-paypals-data-growth-a0b4da420fab`
- Cached mirror used for this note (local): `sources/cache/paypal-scaling-kafka.md`
- Kafka Improvement Proposals referenced in the post: KIP-351, KIP-427, KIP-517, KIP-519
