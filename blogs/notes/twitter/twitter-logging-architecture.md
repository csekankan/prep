# Logging at Twitter (X): Updated logging architecture with Splunk — Explained

> **Source:** [Logging at Twitter: Updated](https://blog.x.com/en/engineering/logging-at-twitter-updated) · Twitter (X) · 2021-08-13
> **Concept:** 07-observability-and-logging
> **Related sources used:** none
> **Access notes:** Direct fetch returned `403 Forbidden` (Cloudflare). Full text was captured via an interactive browser session.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Twitter’s centralized logging existed, but it wasn’t delivering value.
It had **low ingestion capacity** and **limited query capabilities**, so developers didn’t adopt it.

📄 From the source: Twitter replaced its home-grown logging backend (**Loglens**) with
**Splunk Enterprise**.
They report three outcomes:
- **More data ingested** (they say **4× more** and also report a new rate of **~5M events/s per datacenter**).
- **Better querying** (Splunk’s query language and UI).
- **Better user adoption** (more teams use centralized logging).

📄 From the source: The migration was “fairly straightforward”, but operating Splunk at
Twitter’s scale brought challenges.
This post is mainly about those operational challenges and what Twitter built to work around them.

### Legacy logging at Twitter (Loglens)

📄 From the source: Before Splunk, Twitter’s central logging platform was **Loglens**.
It was built to reduce pain from two issues:
- Logs inside containers were **ephemeral** (they disappear when containers die or move).
- Incident debugging required jumping across many log files across many instances.

📄 From the source: Loglens had pragmatic goals that optimized for adoption and cost:
- Ease of onboarding
- Low cost
- Very little developer time for ongoing maintenance and improvements

📄 From the source: Loglens was “fairly successful” given limited investment, but
ultimately fell short and had suboptimal adoption.

📄 From the source: They point to a “previous post” for more info.

📄 From the source: In a simplified architecture, application logs flowed like this:
1. Services wrote logs to **local Scribe daemons**.
2. Scribe forwarded to **Kafka**.
3. Logs were ingested into the **Loglens indexing system**.

📄 From the source: With Loglens as backend they ingested **~600K events/s per datacenter**.
But only **~10%** of submitted logs were retained; **~90%** were discarded by a **rate limiter**.

### Transitioning to Splunk Enterprise at Twitter

📄 From the source: Twitter needed a central logging system that could support more use cases:
- Application logs (already supported by Loglens)
- System logs from **hundreds of thousands of servers**
- Device logs from network equipment

📄 From the source: Twitter chose Splunk because it can scale to required capacity and
offers flexible tooling that works for most users’ log analysis needs.

📄 From the source: For system + network device logs, they “started fresh”:
- Installed **Splunk Universal Forwarder** on each server in the fleet.
- Also installed Universal Forwarder on dedicated servers running **rsyslog** so rsyslog could
  relay network device logs into the forwarder.

📄 From the source: The hardest part was migrating existing application logs from Loglens.
Because Loglens’ pipeline was **loosely coupled**, the main work was:
build a new service that subscribes to the existing Kafka topic and forwards logs to Splunk.

📄 From the source: That new service is **ALF (Application Log Forwarder)**.
They had two explicit goals:
- **Resilience**: event submission should tolerate intermittent errors.
- **Controllability**: if a service floods logs, they must be able to **drop events**
  to preserve daily quota and protect indexer cluster stability.

📄 From the source: ALF’s design is simple:
- It reads events from **Kafka**.
- It sends them to Splunk using **HTTP Event Collector (HEC)**.
- It adds “rudimentary” rate limiting based on **service name** and **log level**.

📄 From the source: ALF matters because it accounts for **>85%** of all ingested logs.
The Universal Forwarder path (system logs + rsyslog device logs) accounts for **<15%**.

📄 From the source: They show a diagram of the new pipeline.
It looks “very similar” to the legacy pipeline, and the only changes are below a **blue dashed line**
(i.e., Kafka stays, the downstream consumer changes from Loglens indexers to ALF → Splunk indexers).

### Running Splunk Enterprise at Twitter

📄 From the source: Twitter runs Splunk in a per-datacenter topology:
each primary datacenter gets a mostly independent cluster that includes:
- indexers
- search heads
- deployer
- cluster manager

📄 From the source: Cross-datacenter interactions are limited:
- indexers talk to a **license manager** running on one of the deployers
- search head clusters can search across all indexer clusters

📄 From the source: They do **not** use Splunk multi-site index replication or multi-site search head clusters.

📄 From the source: Key scale numbers they report:
- **~42 TB/day per datacenter** collected (excluding Splunk internal logs and some rate-limited noisy services).
- **> two-thirds** of traffic goes through **HEC**.
- Under normal ops: from “log statement” to “on-disk storage” is **< 10 seconds**.
- **~5M events/s per datacenter** ingested.
- They say this is **>4×** Loglens events/s, and they still have **disk space**, **disk IO**, and **CPU headroom**.

📄 From the source: Beyond ingestion capacity, Splunk gave them:
- Greater configurability
- A robust API for managing the backend
- Saved searches, scheduled searches, and alerting
- A more robust and flexible query language
- Many other features Loglens lacked

### Challenges of running Splunk at Twitter’s scale

📄 From the source: The rest of the post is a set of operational pain points that appear at scale,
and the custom workarounds Twitter built.

#### 1) Managing configuration (indexes + access control)

📄 From the source: Puppet/Chef covered most server config automation,
but didn’t match what they wanted for:
- **indexes** (Splunk logical buckets / namespaces for data)
- **access control** (who can search which indexes)

📄 From the source: When they managed indexes + policies with Puppet, they were limited by:
- Source control as the source of truth
- Repo review/testing policies

📄 From the source: This required engineer involvement and slowed index creation.
It also didn’t integrate well with other provisioning tools at Twitter.

📄 From the source: Their solution:
build a new service that generates `indexes.conf` and `authentication.conf` and deploys them
to the correct servers.
The service exposes an API with **role-based access control (RBAC)** so other internal tools can
create indexes and access policies automatically.

📄 From the source: Splunk API limitations pushed them into “out-of-band” file distribution:
- Splunk has an API endpoint to create indexes, but only for **standalone indexers** (not clusters).
- Remote configuration management has other limitations.
So Twitter copies the config files out-of-band to distribute them.

📄 From the source: Reloading config was also tricky:
documentation is limited, and Twitter relies on an **undocumented endpoint** to reload
authz/authn files on search heads without restarting them.

📄 From the source: The payoff:
timely index creation with **no Logging team engineer involvement** under normal operations.
They expect **upwards of 600 indexes** to be created dynamically in the following year.

#### 2) Splunk modular inputs aren’t resilient

📄 From the source: Splunkbase add-ons often define **modular inputs** to pull data from
third-party APIs (GitHub, Slack, Jenkins, etc.).
They’re usually easy to set up, though clustering complicates it.

📄 From the source: The problem is that many modular inputs store state in a way that isn’t safe
across multiple nodes:
- They use local resources (like a local file), or
- They use distributed resources (Splunk KV store) but without locking/semaphores, creating race conditions

📄 From the source: If you configure a modular input on multiple nodes, you can end up with:
- Duplicate upstream API queries
- Duplicate data submitted to Splunk

📄 From the source: Therefore many modular inputs effectively must run on a single node,
which becomes a single point of failure.
If that node fails, you need manual intervention or extra config complexity to fail over.

📄 From the source: Twitter’s approach:
instead of running Splunk modular inputs, implement plugins for a service scheduled on
their compute infrastructure.
These plugins periodically load data from third-party apps and submit to indexer clusters using ALF.

📄 From the source: The disadvantage:
they must re-implement each plugin, but they believe it’s still easier than trying to modify each
existing modular input (because each stores cursors differently).

#### 3) Limited control over data flow (especially Universal Forwarder)

📄 From the source: Most data comes through ALF.
If a service misbehaves and floods logs enough to threaten cluster stability, Twitter can discard events
by log level or originating service.

📄 From the source: This gives them time to investigate without causing a broader incident
that impacts all customers (and the whole logging platform).

📄 From the source: But Universal Forwarder lacks similar flexibility.
Sometimes UFs forward enough volume to threaten stability, but UF cannot throttle/discard events.
Twitter notes that UF is designed under assumptions that fit “most logs” but not their application logs.

#### 4) Server maintenance in large clusters is complicated

📄 From the source: Maintenance reboots are hard at their cluster sizes.
OS updates are live, but firmware updates or kernel patches require reboot.

📄 From the source: The challenge is mainly indexers:
- search heads are less stateful
- cluster manager can be down briefly without impact
- indexer clusters have **a few hundred indexers in each of three indexer clusters**

📄 From the source: Rebooting too many or too quickly causes:
- search interruptions
- poor ingestion rates
They’ve also seen stability problems until they do a clean rolling restart.
Their uptime goals don’t allow hours of degraded service.

📄 From the source: Their mostly manual reboot procedure is:
1. Enable maintenance mode
2. Temporarily offline a small percentage of indexers
3. Reboot those indexers
4. Bring them back online
5. Wait for cluster manager metrics to stabilize:
   “missing buckets” and “pending bucket fixup”

📄 From the source: This can take up to a week because it is engineer-driven
and progresses mostly during work hours.

📄 From the source: Future work is to use existing scheduling/automation services at Twitter
to drive these tasks more intelligently.

### Conclusion

📄 From the source: Twitter concludes the Splunk migration enabled:
- retaining more logs
- ingesting more log types
- more sophisticated querying/analysis

📄 From the source: They reiterate:
- installation/migration was straightforward
- “400% increase” in log volume while keeping typical ingestion time under 10 seconds
- Splunk introduced new challenges, and at times they wrote custom software to work around them
- net outcome: increased adoption across application teams, ops, and security

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| ALF (Application Log Forwarder) | Twitter’s Kafka consumer that forwards application logs into Splunk via HEC, with basic controls to drop logs by service or log level. |
| Alerting | Splunk’s ability to trigger notifications/actions based on saved searches. |
| API (Splunk API) | Splunk Enterprise endpoints for remote management, which Twitter found incomplete for clustered indexers and config reload. |
| Authentication (authn) | Identity verification for Splunk users and services; Twitter edits `authentication.conf` to control it at scale. |
| Authorization (authz) | Permission checks (who can see which indexes); Twitter reloads these configs without restarting search heads using an undocumented endpoint. |
| Bucket | Splunk’s on-disk unit of indexed data on indexers; “missing buckets” and “bucket fixup” show up during maintenance and recovery. |
| Chef | A configuration management tool (like Puppet) used to enforce desired state on servers. |
| Cluster manager | Splunk component that coordinates an indexer cluster, tracks bucket replication, and exposes cluster health metrics. |
| Compute platform | Twitter’s internal platform where services run (often containerized), which made logs ephemeral and harder to debug. |
| Configuration management | The practice of keeping servers configured consistently (packages, settings, files) via tools like Puppet/Chef. |
| Cursor (for modular inputs) | The “where was I?” checkpoint for incremental API ingestion (e.g., last seen event id); poor cursor handling leads to duplicates or gaps. |
| Datacenter (DC) | A physical location where Twitter runs an independent Splunk deployment and ingests local logs. |
| Deployer | Splunk component that distributes apps/configuration bundles to search head clusters. |
| Disk IO | Disk read/write bandwidth and IOPS; indexers need this headroom to ingest and run searches. |
| Events per second (eps) | Logging throughput measured as individual log events ingested each second (e.g., 5M events/s/DC). |
| HDFS | Hadoop Distributed File System; in the legacy diagram it appears as a storage target downstream of Loglens. |
| HEC (HTTP Event Collector) | Splunk’s HTTP ingestion endpoint for events; Twitter pushes most application logs into HEC via ALF. |
| Index | A Splunk logical container / namespace for data that also drives retention and access control. |
| Indexer | Splunk node that parses, indexes, and stores ingested data, serving search queries against it. |
| Indexer cluster | A set of indexers managed as a unit (replication, bucket tracking, health), which complicates config and maintenance. |
| `indexes.conf` | Splunk config file describing indexes and their settings; Twitter generates it dynamically via an internal service. |
| Ingestion latency | Time from emitting a log statement to being searchable/on disk; Twitter reports <10 seconds under normal ops. |
| Kafka | Distributed log/stream system; Twitter kept Kafka as the “buffer” layer between producers and the logging backend. |
| License manager | Splunk component that enforces Splunk licensing/quotas; Twitter’s per-DC clusters interact with it. |
| Log level | Severity (DEBUG/INFO/WARN/ERROR); Twitter uses it for rate-limiting and dropping logs under overload. |
| Loglens | Twitter’s legacy home-grown centralized logging backend prior to Splunk. |
| Modular input | A Splunk mechanism (often via Splunkbase add-ons) to periodically pull from external APIs and ingest results. |
| Multi-site replication | Splunk feature to replicate buckets across sites/regions; Twitter explicitly does not use it. |
| Out-of-band copy | Distributing config files outside Splunk’s official remote management mechanisms (e.g., copying files to servers). |
| Partitioners | A layer in the legacy pipeline that likely partitions log traffic for Kafka topics/partitions (as shown in the diagram). |
| Pending bucket fixup | Cluster manager metric indicating background work to restore correct bucket replication after node outages/restarts. |
| Puppet | A configuration management tool used to apply server configuration from a central desired-state definition. |
| Query language | How users ask questions of log data; Splunk’s SPL is more powerful than Twitter’s legacy query system (per the post). |
| Race condition | A concurrency bug where results depend on timing; modular inputs that share state without locks can double-ingest. |
| Rate limiting | Dropping/throttling log events to stay within quotas and protect cluster stability; Loglens dropped ~90% and ALF can drop selectively. |
| RBAC (role-based access control) | Access model where roles get permissions; Twitter’s config-generation service exposes an API guarded by RBAC. |
| Reload (Splunk config reload) | Applying config changes without restarting processes; Twitter notes docs are limited and uses an undocumented endpoint. |
| Resilience | Ability to keep submitting logs despite intermittent errors; an explicit ALF design goal. |
| Rolling restart | Restarting nodes in batches so the cluster keeps operating; indexer clusters require careful pacing to avoid degraded service. |
| rsyslog | System log daemon; Twitter used dedicated rsyslog servers to relay network device logs into Splunk’s Universal Forwarder. |
| Scheduled search | A saved search that runs periodically in Splunk for monitoring/alerts. |
| Search head | Splunk node that parses user queries and coordinates searches across indexers, often in a search head cluster. |
| Scribe | Twitter’s legacy logging daemon/transport used by services to ship logs off-host into the ingestion pipeline. |
| Single point of failure (SPOF) | A component whose failure stops ingestion; modular inputs often forced into SPOF mode when state isn’t shareable. |
| Splunk Enterprise | Commercial logging/observability product Twitter adopted as their central logging backend. |
| Splunkbase | Splunk’s marketplace of add-ons, including modular inputs. |
| Standalone indexer | A single Splunk indexer not part of a cluster; some Splunk APIs only work in this mode (per Twitter). |
| Universal Forwarder (UF) | Lightweight Splunk agent installed on hosts to forward logs; Twitter found it lacks flexible throttling/dropping controls. |
| Undocumented endpoint | A non-publicly documented Splunk API Twitter used to reload auth configs without restarting search heads. |

## TL;DR (5 bullets max)

- **Twitter kept Kafka but swapped the backend**: legacy Loglens indexers were replaced by **ALF → Splunk HEC → Splunk indexers**, boosting ingestion and query power.
- **Selective dropping moved “upstream”**: instead of dropping 90% indiscriminately, **ALF** can drop by **service** and **log level** to protect cluster stability.
- **Operating Splunk at scale forced custom tooling**: dynamic index/RBAC config generation, externalized “modular inputs”, and careful indexer maintenance workflows.
- **The hardest problems weren’t “logs”**: they were **config management**, **HA ingestion jobs**, **flow control**, and **maintenance automation** at hundreds-of-nodes scale.
- **Key reported scale**: ~**42 TB/day/DC**, **~5M eps/DC**, and **<10s** ingestion latency under normal operations.

## 1. Prerequisites — concepts you need first

### 1.1 Centralized logging pipelines (producer → buffer → index → query)

**What it is:** A system that collects logs from many machines/services into one place where you can search, aggregate, and alert.

**Why it matters here:** Twitter’s architecture is a classic multi-stage pipeline: services emit logs, Kafka buffers them, then a backend indexes them for queries.
Every challenge in the post is about controlling or operating one of these stages.

**How it works (tiny example):** Imagine `tweet-create` emits:
`{"svc":"tweet-create","lvl":"INFO","msg":"tweet persisted","tweet_id":"1789"}`.
If ingestion is healthy, it flows to storage and becomes searchable by `svc=tweet-create tweet_id=1789`.
If ingestion is overloaded, you might drop `lvl=DEBUG` to keep `lvl=ERROR` searchable.

### 1.2 Kafka as a “shock absorber” for logs

**What it is:** Kafka is a durable append-only log with partitions that let you scale producers/consumers independently.

**Why it matters here:** Twitter’s migration was easier because their pipeline was “loosely coupled”:
Kafka stayed in place, and they swapped downstream consumers (Loglens → ALF/Splunk).

**How it works (tiny example):** A topic partition is an ordered list:
`[e1, e2, e3, ...]`.
Consumers track an **offset** (“I’ve processed up to e2”).
If Splunk is slow, offsets lag but producers keep writing (until retention/space limits).

### 1.3 Splunk’s core roles: forwarders, indexers, search heads

**What it is:** Splunk usually ingests via forwarders or HEC, writes indexed data on indexers, and runs queries through search heads.

**Why it matters here:** Twitter uses **both** ingestion paths:
- Universal Forwarder for system + network device logs.
- ALF → HEC for most application logs.

**How it works (tiny example):**
- Forwarder tails `/var/log/syslog` and forwards lines.
- Indexer parses lines into events and stores them in buckets.
- Search head runs a query and fan-outs searches to indexers, then merges results.

### 1.4 Rate limiting vs backpressure (and why “dropping” is sometimes correct)

**What it is:** Backpressure slows producers; rate limiting drops or delays events to keep the system stable.

**Why it matters here:** Twitter explicitly chooses to **drop logs** in overload cases to protect the shared cluster (and buy time to debug).
Loglens dropped too much (90%), while ALF drops more selectively.

**How it works (tiny example):** If a service emits 200K DEBUG logs/s during an incident:
- Backpressure might slow the service (bad if it’s a critical request path).
- Dropping DEBUG while keeping ERROR preserves investigation signal without killing the cluster.

### 1.5 HA schedulers and stateful ingestion jobs (the modular input problem)

**What it is:** Periodic ingestion jobs need a shared “cursor” (last processed item) and a leader election / lock to avoid duplicates.

**Why it matters here:** Splunk modular inputs often aren’t safe to run on multiple nodes,
so they become a SPOF.
Twitter moved these jobs into their own scheduled service with consistent state handling.

**How it works (tiny example):** If two workers both think “cursor=100” and both fetch (101..200),
you ingest duplicates.
You fix it with:
- a distributed lock (only one worker runs), or
- idempotent writes with dedupe keys, plus carefully managed cursors.

### 1.6 Rolling restarts and replication health in clustered storage

**What it is:** In a clustered storage system, restarting nodes changes where data lives and may trigger repair work.

**Why it matters here:** Twitter’s indexer clusters are large.
Rebooting too quickly causes search interruptions and ingestion degradation.
They pace restarts using cluster manager metrics (missing buckets, pending fixup).

**How it works (tiny example):** If replication factor is 3 and you take down many nodes,
some buckets can’t maintain 3 copies.
The cluster reports “missing buckets” until nodes return and replication repair completes.

## 2. The problem

📄 From the source: Twitter’s legacy centralized logging (Loglens) hit two core limits:
- **Ingestion capacity**: they ingested ~600K eps/DC and dropped ~90% of submitted logs.
- **Query capability**: limited query features reduced adoption.

📄 From the source: Twitter’s requirements expanded:
- ingest **system logs** and **network device logs** in addition to application logs
- keep ingestion latency low (they later cite <10s end-to-end)
- handle extremely high throughput (millions of events per second per datacenter)
- keep the platform stable under misbehaving services

🧠 Engineering knowledge: At this scale, “logging” stops being a single product choice.
It becomes a distributed systems problem:
- ingestion control (throttling, load shedding)
- cluster operations (rolling maintenance)
- configuration lifecycle (index + RBAC changes without downtime)
- shared multi-tenant fairness (no single noisy service should DOS everyone else)

## 3. The solution at a glance

```mermaid
flowchart TD
  subgraph CP["Compute platform (Twitter services)"]
    SVC["Services (app logs)"]
  end

  subgraph Legacy["Legacy path (Loglens)"]
    SCR["Scribe daemon (local)"]
    PART["Partitioners"]
    KAF["Kafka (log topic)"]
    LLIDX["Loglens indexers"]
    HDFS["HDFS (storage)"]
  end

  subgraph Splunk["Current path (Splunk Enterprise per datacenter)"]
    KAF2["Kafka (same log topic)"]
    ALF["ALF (Kafka consumer + rate limiting)"]
    HEC["Splunk HEC (HTTP Event Collector)"]
    IDX["Splunk indexer cluster"]
    CM["Cluster manager"]
    SH["Search head cluster"]
    DEP["Deployer + license manager"]
  end

  subgraph Fleet["Host + network ingestion"]
    UF["Universal Forwarder (on hosts)"]
    RSYS["rsyslog (network relay servers)"]
  end

  SVC -->|"writes logs"| SCR --> PART --> KAF --> LLIDX --> HDFS

  %% Migration keeps Kafka but swaps the consumer below the dotted line
  KAF2 --> ALF --> HEC --> IDX
  CM --- IDX
  SH -->|"fan-out searches"| IDX
  DEP --- SH
  DEP --- IDX

  RSYS --> UF --> IDX
```

📄 From the source: Twitter’s key architectural move is **decoupling via Kafka**.
Because services already wrote into a Kafka-backed pipeline, Twitter could replace the backend:
**Loglens indexers → ALF → Splunk**.

🧠 Engineering knowledge: Kafka is doing two jobs here:
- **Load leveling**: absorb spikes and smooth ingestion.
- **Migration seam**: let you swap downstream systems with minimal producer changes.

## 4. How it works — step by step

We’ll trace one running example end-to-end.

💭 Assumption / hypothetical: The service is `tweet-create`.
When it persists a tweet, it emits a structured log event.

### Running example log event

```json
{
  "ts": "2021-08-13T10:00:00.123Z",
  "svc": "tweet-create",
  "dc": "us-east-1",
  "lvl": "INFO",
  "msg": "tweet persisted",
  "tweet_id": "1789",
  "user_id": "42",
  "req_id": "r-abc123"
}
```

### End-to-end flow (numbered)

1. **Service emits a log**.
   - 📄 From the source: logs are written to local **Scribe** daemons in the legacy design.
2. **Scribe ships logs into the pipeline**.
   - 📄 From the source: Scribe forwards into **Kafka** (through partitioners).
3. **Kafka stores events durably and orders them per partition**.
   - 🧠 Engineering knowledge: Kafka consumers can lag without losing data (until retention).
4. **ALF consumes from Kafka**.
   - 📄 From the source: ALF reads Kafka and submits to Splunk via **HEC**.
5. **ALF applies control policies during overload**.
   - 📄 From the source: ALF has rate limiting by **service name** and **log level**.
   - Example: if `tweet-create` floods `DEBUG`, ALF may drop `DEBUG` but keep `ERROR`.
6. **HEC receives events over HTTP**.
   - 🧠 Engineering knowledge: HEC typically acknowledges receipt; ALF can retry on transient failures.
7. **Splunk indexers parse and store indexed data**.
   - 📄 From the source: per datacenter, Twitter runs an indexer cluster with a cluster manager.
8. **Engineers search from search heads**.
   - 📄 From the source: search head clusters can search across all indexer clusters.
9. **(Parallel path) Host/system logs flow via Universal Forwarder**.
   - 📄 From the source: Universal Forwarder is installed on each server, plus rsyslog relays for network devices.

### Sequence diagram (app log via ALF)

```mermaid
sequenceDiagram
  participant S as Service
  participant SD as Scribe daemon
  participant K as Kafka
  participant A as ALF
  participant H as Splunk HEC
  participant I as Splunk indexer cluster
  participant SH as Search head

  S->>SD: write log event (svc,lvl,msg)
  SD->>K: publish event
  A->>K: poll batch of events
  K-->>A: events + offsets
  A->>A: apply drop rules by svc and lvl
  A->>H: POST events to HEC
  H-->>A: ack or transient error
  A->>I: (indirect) events stored and indexed
  SH->>I: query (svc=tweet-create tweet_id=1789)
  I-->>SH: matching events
```

## 5. Deep dive — internals

### 5.1 Legacy pipeline: Scribe → Partitioners → Kafka → Loglens indexers → HDFS

In simple terms: Twitter’s legacy logging already had the right “shape” for migration:
producers wrote to local agents, then Kafka buffered, then a backend indexed.

📄 From the source: The post’s simplified legacy diagram shows these components:
services on the compute platform → Scribe → partitioners → Kafka → Loglens indexers → HDFS.

```mermaid
flowchart TD
  subgraph CP["Compute platform"]
    SVC["Services"]
  end
  SVC -->|"logs"| SCR["Scribe daemons"]
  SCR --> PART["Partitioners"]
  PART --> K["Kafka"]
  K --> L["Loglens indexers"]
  L --> H["HDFS"]
```

🧠 Engineering knowledge: The biggest win here is the **Kafka seam**.
If you can keep producer → Kafka stable, you can evolve everything downstream independently.

### 5.2 Why Kafka made the Splunk migration “straightforward”

In simple terms: decoupling means you can replace “who reads the topic” without changing “who writes the topic”.

📄 From the source: Twitter says Loglens’ pipeline was “loosely coupled”, so most migration effort was
building a new Kafka subscriber (ALF) and forwarding into Splunk.

🧠 Engineering knowledge: This is a standard migration pattern:
- Phase A: existing producers keep writing to Kafka.
- Phase B: run new consumer in parallel (shadow) to validate.
- Phase C: cut over search/analytics to new backend.

💭 Assumption / hypothetical: A safe cutover might use dual-write (Loglens + ALF) for a period,
then stop Loglens ingestion once Splunk coverage is sufficient.

```mermaid
flowchart LR
  APP["Services (log producers)"] --> K["Kafka log topics"]
  K -->|"consumer group: loglens (old)"| LL["Loglens indexers"]
  K -->|"consumer group: alf (new)"| ALF["ALF"]
  ALF --> SP["Splunk HEC"]
```

Because each consumer group keeps its own offsets, adding ALF never changes what producers do or what Loglens reads.

### 5.3 ALF (Application Log Forwarder): resilience + controllability

In simple terms: ALF is a Kafka consumer that speaks Splunk’s HTTP ingestion protocol,
and it acts as a “traffic cop” for application logs.

📄 From the source: ALF goals:
- resilient submission despite intermittent errors
- controllable dropping by service/log level during overload

📄 From the source: ALF reads from Kafka and submits to Splunk via HEC, with rudimentary rate limiting.

**A concrete drop-policy example**

💭 Assumption / hypothetical: Suppose your per-DC ingestion budget is constrained.
You can define policies like:

| Condition | Action | Why |
|---|---|---|
| `lvl=DEBUG` and cluster overloaded | drop | DEBUG is high-volume and low-signal in emergencies |
| `svc=noisy-service` and >50K eps | drop above cap | prevent one service from DOS-ing the cluster |
| `lvl=ERROR` | keep | preserve incident forensics signal |

🧠 Engineering knowledge: Implementing this well usually requires:
- per-service rate counters
- per-level counters
- a config distribution mechanism (push updated rules fast)
- careful observability so you know what you dropped

### 5.4 Universal Forwarder vs ALF: why control differs

In simple terms: ALF is your code, so you can add custom throttles.
Universal Forwarder is a general-purpose agent with fewer knobs for selective dropping.

📄 From the source: Twitter can discard events by service/log level through ALF,
but Universal Forwarder lacks flexibility to throttle or discard.

🧠 Engineering knowledge: Forwarders are usually designed with assumptions:
- logs are append-only files
- volume is “reasonable”
- dropping is rare and not policy-driven

But in high-volume application logs, you often want **policy-driven load shedding**.
Twitter achieved that by pushing application logs through Kafka → ALF instead.

| Capability | Universal Forwarder | ALF |
|---|---|---|
| Who owns the code | Splunk (vendor agent) | Twitter |
| Reads from | Local files on each host | Kafka topics |
| Drop by service / log level | 📄 Not flexible enough | 📄 Yes |
| Rate limiting | Basic | 📄 Rudimentary, extendable |
| Used at Twitter for | 📄 Other log types | 📄 Application logs |

### 5.5 Per-datacenter Splunk topology (and why “mostly independent” matters)

In simple terms: Twitter runs a “full Splunk stack” in each primary datacenter to localize failures and reduce cross-DC dependencies.

📄 From the source: Each datacenter has its own cluster of indexers, search heads, deployer, and cluster manager.

📄 From the source: Cross-DC interactions are limited to:
- indexers with a license manager on one deployer
- search head clusters that can search across all indexer clusters

📄 From the source: They do not use multi-site index replication or multi-site search head clustering.

```mermaid
flowchart LR
  subgraph DC1["Datacenter A"]
    SH1["Search heads"]
    IDX1["Indexer cluster"]
    CM1["Cluster manager"]
    DEP1["Deployer + license mgr"]
    CM1 --- IDX1
    DEP1 --- SH1
    DEP1 --- IDX1
    SH1 --> IDX1
  end

  subgraph DC2["Datacenter B"]
    SH2["Search heads"]
    IDX2["Indexer cluster"]
    CM2["Cluster manager"]
    DEP2["Deployer + license mgr"]
    CM2 --- IDX2
    DEP2 --- SH2
    DEP2 --- IDX2
    SH2 --> IDX2
  end

  SH1 <-->|"cross-DC search config"| SH2
```

🧠 Engineering knowledge: This design trades off:
- **Pros**: failure containment, local ingestion even when WAN is degraded, simpler replication.
- **Cons**: harder “single pane of glass”, no automatic cross-DC durability unless you build it elsewhere.

### 5.6 Scale numbers: what they imply operationally

In simple terms: “5M events/s” is not just a throughput number.
It drives every other design choice (disk, CPU, maintenance pacing, and safe config changes).

📄 From the source: Twitter reports per datacenter:
- ~42 TB/day ingested
- ~5M eps
- <10s ingestion latency under normal ops
- disk/IO/CPU headroom remains

Worked math from the reported numbers:

| Quantity | Calculation | Result |
|---|---|---|
| Bytes per second | 42 TB ÷ 86,400 s | ≈ 486 MB/s per DC |
| Average event size | 486 MB/s ÷ 5M eps | ≈ 97 bytes/event |
| Events per day | 5M × 86,400 | ≈ 432 billion/DC |
| 💭 Per indexer, if ~300 indexers share a DC | 5M ÷ 300 | ≈ 16.7K eps each |

🧠 Engineering knowledge: At these rates:
- every config reload must avoid restarts
- any SPOF ingestion job will fail frequently enough to matter
- any “manual-only” cluster operation becomes a chronic tax on the team

### 5.7 Dynamic index + access policy management (the `indexes.conf` / `authentication.conf` service)

In simple terms: Twitter replaced “submit a PR to Puppet repo to create an index” with an internal API that safely generates Splunk config and rolls it out.

📄 From the source: Puppet/Chef were insufficient for index + access control management.
Their old process was limited by source-control review and testing policies, requiring engineer involvement.

📄 From the source: Twitter built a service that:
- generates `indexes.conf` + `authentication.conf`
- deploys them to correct servers
- exposes an API protected by RBAC
- integrates with existing provisioning tools

📄 From the source: Splunk API limitations forced out-of-band config distribution,
and reload docs were limited, so they used an undocumented endpoint to reload auth configs without restarting search heads.

**A worked example: create an index via an internal API**

💭 Assumption / hypothetical: A provisioning tool wants a new index for `tweet-create` logs.

1. Tool calls `POST /indexes` with `{name:"tweet_create_prod", retention_days:30, readers:["oncall","secops"]}`.
2. Service validates policy (RBAC).
3. Service renders config stanzas:
   - in `indexes.conf`: index name, paths, retention
   - in `authentication.conf`: role mappings that grant access
4. Service distributes files to:
   - indexers (index config)
   - search heads (auth config)
5. Service triggers config reload (documented or undocumented endpoint).

🧠 Engineering knowledge: Key risks to manage:
- validation to prevent conflicting stanzas
- safe rollout (canary, staged distribution)
- rollback if reload fails
- audit trails (who created index, who granted access)

### 5.8 Modular inputs at scale: why they become SPOFs

In simple terms: “run this script on every node” fails when the script’s state handling assumes single-node execution.

📄 From the source: Many Splunkbase modular inputs store state in:
- local files, or
- Splunk KV store without locking/semaphores (race conditions)

📄 From the source: Running them on multiple nodes causes:
- duplicated upstream API queries
- duplicate data ingestion

📄 From the source: So they run on a single node (SPOF), requiring manual failover or complex automation.

💭 Assumption / hypothetical: why two copies of a GitHub-audit input duplicate data:

| Step | Node A | Node B | Cursor file (local) |
|---|---|---|---|
| 1 | reads cursor = 100 | reads cursor = 100 | A: 100, B: 100 |
| 2 | fetches events 101–150 | fetches events 101–150 | |
| 3 | ingests 50 events | ingests the same 50 events | |
| 4 | writes cursor = 150 | writes cursor = 150 | each node only sees its own file |

Result: 100 indexed events for 50 real ones, and twice the upstream API quota spent.

**What a correct HA ingestion job needs**

🧠 Engineering knowledge: A resilient periodic puller should provide:
- a durable cursor store (e.g., DB row, KV store with CAS)
- a lock or leader election, or idempotent writes with dedupe keys
- retry strategy with exponential backoff
- rate limiting to respect upstream API quotas

### 5.9 Twitter’s replacement for modular inputs: scheduled plugin service → ALF

In simple terms: Twitter moved “pull data from external APIs” out of Splunk and into their compute platform, where they could make it resilient and consistent.

📄 From the source: Twitter is implementing plugins for a service scheduled on their compute infrastructure.
Plugins periodically load data from third-party apps and submit it to indexer clusters using ALF.

📄 From the source: The main downside is re-implementing each plugin, but they prefer this for consistency.

```mermaid
flowchart LR
  subgraph CPS["Compute platform scheduled service"]
    SCH["Scheduler"]
    PLG["Plugins (GitHub/Slack/Jenkins pullers)"]
    CUR["Cursor store + locking"]
  end

  PLG -->|"events"| ALF["ALF submit API"]
  ALF --> HEC["Splunk HEC"]
  HEC --> IDX["Splunk indexers"]

  SCH --> PLG
  PLG <--> CUR
```

🧠 Engineering knowledge: This is the “bring ingestion close to your orchestration” pattern.
If you already have a robust scheduler and primitives for retries/locks/metrics, reuse them.

### 5.10 Cluster protection: load shedding as an operational tool

In simple terms: Twitter chooses “partial logging” over “platform outage”.

📄 From the source: If a service floods the system, they can discard events by log level or originating service,
prioritizing important services and cluster health over delivering every message.

🧠 Engineering knowledge: This is load shedding.
A few design guidelines make it safer:
- make shedding rules explicit and observable
- keep ERROR/WARN preferentially
- log the act of dropping (meta-logs) to preserve forensic trace
- provide feedback to owning teams (they may not realize they’re being dropped)

```mermaid
flowchart TD
  E["Event from Kafka"] --> H{"Cluster overloaded?"}
  H -->|"no"| S["Submit to Splunk HEC"]
  H -->|"yes"| L{"Log level ERROR or WARN?"}
  L -->|"yes"| S
  L -->|"no"| P{"Service on priority list?"}
  P -->|"yes"| S
  P -->|"no"| D["Drop + increment dropped counter"]
```

### 5.11 Indexer maintenance: why pacing matters at “few hundred nodes”

In simple terms: restarting an indexer cluster is not “reboot boxes”.
It is a distributed repair process that must be paced to keep ingestion/search healthy.

📄 From the source: Twitter has a few hundred indexers in each of three indexer clusters.
Rebooting too many or too rapidly causes search interruptions and poor ingestion.
They have seen stability problems that require a clean rolling restart.

📄 From the source: Their manual process:
maintenance mode → offline a small batch → reboot → online → wait for missing buckets and pending fixup to stabilize.

**A minimal “batching” model**

💭 Assumption / hypothetical: If the cluster can tolerate 2% of nodes down without noticeable degradation,
you might reboot 2% at a time.
You then wait until:
- missing buckets returns to baseline
- pending fixup returns to baseline
before the next batch.

💭 Worked numbers for a 300-indexer cluster at 2% per batch:

| Quantity | Calculation | Result |
|---|---|---|
| Nodes per batch | 300 × 2% | 6 |
| Batches | 300 ÷ 6 | 50 |
| Time per batch (reboot ~5 min + fixup wait ~10 min) | 5 + 10 | ~15 min |
| Full rolling restart | 50 × 15 min | ~12.5 hours |

```text
[maintenance mode ON]
  batch 1: offline 6 → reboot → online → wait (missing buckets, fixup back to baseline)
  batch 2: ...
  batch 50: ...
[maintenance mode OFF]
```

This is why a "clean rolling restart" is a day-scale operation, not a quick reboot.

🧠 Engineering knowledge: Automation opportunities include:
- selecting batches based on shard/bucket placement to minimize correlated impact
- pausing when ingestion latency or search error rates spike
- coordinating with peak/off-peak windows

## 6. Scaling & performance math

All math here is approximate; assumptions are labeled.

### 6.1 Convert 42 TB/day per datacenter into sustained bandwidth

📄 From the source: ~42 TB/day/DC ingested.

💭 Assumption / hypothetical: Use decimal TB (\(1\text{ TB}=10^{12}\) bytes).

\[
42\text{ TB/day} \approx 42\times10^{12}\text{ bytes} / 86400\text{ s}
\approx 4.86\times10^8\text{ bytes/s}
\approx 486\text{ MB/s}
\]

Interpretation:
- Sustained ingestion is on the order of **~0.5 GB/s per datacenter** of raw input data.
- Peaks will be higher, which is where Kafka buffering and ALF shedding matter.

### 6.2 Reconcile “5M events/s” with “42 TB/day”

📄 From the source: ~5M events/s/DC and ~42 TB/day/DC.

If you divide bytes/sec by events/sec you get average bytes/event:

\[
486\text{ MB/s} / 5\times10^6\text{ events/s}
\approx 97\text{ bytes/event}
\]

This is plausible only if:
- events are very compact (e.g., short messages), and/or
- “events/s” counts smaller internal units than the average byte accounting, and/or
- the TB/day number excludes some ingestion paths, and/or
- the values are rounded and represent different measurement windows.

🧠 Engineering knowledge: In practice, average log event sizes often land in the
few-hundred-bytes to a few-KB range depending on structured fields.
So the two reported numbers being simultaneously true suggests “events” might be small or the numbers are approximate.

### 6.3 Compare Loglens throughput: 600K eps vs 5M eps

📄 From the source:
- Loglens ingested ~600K eps/DC.
- Splunk ingests ~5M eps/DC.

That ratio is:
\[
5.0/0.6 \approx 8.3\times
\]

But the post also says “more than 4 times” and later “400% increase”.

🧠 Engineering knowledge: This isn’t necessarily a contradiction:
- One number might be “ingested” vs “submitted”.
- “400% increase” could be used colloquially to mean “a few times larger”.
- Or the 600K/5M numbers are rounded and measured differently.

For design purposes, the key point remains:
Twitter moved from **sub-million eps** into **multi-million eps** and retained far more logs.

### 6.4 The real bottleneck at this scale

📄 From the source: Twitter says they still have disk/IO/CPU headroom.
So the bottlenecks they highlight are not raw compute, but operational constraints:
- safe, fast config changes (indexes/RBAC)
- resilient ingestion jobs (modular inputs)
- flow control (protect cluster from floods)
- maintenance automation (avoid week-long manual processes)

### 6.5 What changes at 10× / 100×

💭 Assumption / hypothetical: If volume rises 10×:
- 42 TB/day → 420 TB/day/DC
- 5M eps → 50M eps/DC

Likely consequences:
- HEC ingestion becomes a major scaling focus (batching, compression, connection reuse).
- Indexer storage tiering (hot/warm/cold) becomes critical for cost.
- Load shedding becomes “always on” and must be treated as a product feature (with dashboards + SLAs).

At 100×, the architecture may need a different backend entirely (or multiple tiers),
but the operational lessons in this post (config lifecycle, HA ingestion, automation) still apply.

## 7. Design decisions & alternatives

### 7.1 Why Splunk (vs staying home-grown)

📄 From the source: Twitter chose Splunk for scale and flexible tooling, plus better query capabilities and adoption.

🧠 Engineering knowledge: Common alternatives include:
- Elastic/ELK (self-managed or managed)
- Loki + object storage (Grafana stack)
- ClickHouse-based log analytics
- continuing to invest in an internal platform

| Option | Strengths | Weaknesses | When it fits |
|---|---|---|---|
| Splunk Enterprise | Mature features, robust query language, alerting, ecosystem | Cost/licensing, operational complexity at scale, vendor lock-in | When you need rich log analytics and can justify cost |
| Elastic/ELK | Flexible, open ecosystem, strong search | Requires careful ops, tuning at scale | When you want control and can run distributed search well |
| Loki | Cheaper indexing (labels), great with metrics/traces | Weaker full-text analytics, different query model | When logs are “mostly for browsing” + correlation |
| ClickHouse logs | Very fast analytics at scale, cost-effective | DIY ingestion + retention + UI | When you can build/own the platform and need speed/cost wins |
| Improve Loglens | Tailored to needs, avoids vendor costs | Hard to match mature query/UI quickly | When you can invest long-term and want full control |

### 7.2 Kafka in the middle: yes/no?

📄 From the source: Kafka remained central for application logs.

🧠 Engineering knowledge: Kafka-in-the-middle is a powerful pattern, but it adds:
- a stateful cluster to operate
- retention sizing and backpressure planning
- new failure modes (consumer lag, partition hotspots)

If your logging backend can accept producer-side buffering reliably, you might skip Kafka.
But Kafka’s decoupling benefits were decisive for Twitter’s migration.

### 7.3 Dynamic index management: GitOps vs API-driven config service

📄 From the source: Managing indexes via Puppet/Git workflows was too slow and engineer-dependent.
They built an API + config generator service.

Alternatives:
- **GitOps with automation**: still PR-based, but generate stanzas automatically from a declarative request.
- **Splunk-native management**: limited for clusters (per Twitter), plus reload constraints.

When to choose what:
- Use GitOps when changes can wait for review cycles and rollback simplicity matters most.
- Use API-driven when index creation must be integrated with provisioning flows and done quickly and safely.

### 7.4 Modular inputs vs external ingestion jobs

📄 From the source: Twitter chose external scheduled plugins instead of modular inputs.

Rule of thumb:
- If the add-on is single-node by design, it will become a SPOF.
- If you need HA, build ingestion where you have HA primitives (scheduler, locks, retries).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Kafka consumer lag grows (ALF falls behind) | Kafka lag metrics, rising ingestion latency | Logs become delayed; may hit retention limits | Scale ALF consumers, reduce load (drop policies), increase Kafka retention | Partitioning strategy, autoscaling, backpressure-aware batching |
| Splunk indexers overloaded | Indexer queue metrics, search latency, HEC errors | Dropped events, delayed indexing, search failures | Load shed via ALF, temporarily drop noisy services/log levels | Capacity planning, per-service budgets, protect critical indexes |
| Misbehaving service floods logs | Sudden eps spike by `svc`, ALF drop counters | Threatens cluster stability | Activate/raise drop caps for that service | Guardrails in logging libraries, rate limits per service |
| Universal Forwarder floods cluster | Indexer ingestion warnings, UF throughput spikes | Stability risk with limited control knobs | Reduce UF inputs, adjust routing, stop/restart agents | Prefer Kafka/ALF path for high-volume app logs, host-level filtering |
| Bad config rollout (indexes/RBAC) | Splunk errors on reload, access issues, failed searches | Teams lose access or index stops ingesting | Roll back configs, restart components if needed | Staged rollout, validation, canaries, audit logs |
| Undocumented reload endpoint breaks after upgrade | Reload requests fail, need restarts | Operational downtime risk | Schedule restart window, pin versions temporarily | Track vendor changes, regression test upgrades, reduce reliance on undocumented APIs |
| Modular input single node fails | Missing scheduled data, alerts stop | Gaps in third-party ingestion | Manual failover or automation to select new node | Use HA plugin service with locking + retries |
| Too many indexers rebooted at once | Search interruptions, poor ingestion | Platform degradation for hours | Slow down batches, wait for missing buckets/fixup | Automated pacing using metrics, safe batch selection |
| Disk fills on indexers | Disk usage alerts | Ingestion stops or drops | Expand storage, reduce retention, shed data | Tiering, retention policies, per-index quotas |

## 9. Critical evaluation

### Strengths

- 📄 From the source: **Decoupled migration**: Kafka made backend swaps feasible.
- 📄 From the source: **Explicit control**: ALF provides selective dropping (service/log level).
- 📄 From the source: **Operational honesty**: the post calls out real-world issues (config reload, HA of ingestion jobs, maintenance tax).

### Weaknesses / hidden costs

- 🧠 Engineering knowledge: **Vendor dependence**: relying on an undocumented reload endpoint is a long-term upgrade risk.
- 🧠 Engineering knowledge: **Load shedding tradeoffs**: dropping logs protects stability but can harm forensics if policies are not transparent and audited.
- 🧠 Engineering knowledge: **Two ingestion paths** (ALF+HEC and UF) means two sets of failure modes and control knobs.

### Improvements you might propose (hypothetical)

💭 Assumption / hypothetical:
- Build a “dropped-log audit stream” (counts + samples) so teams can see when/why their logs were shed.
- Add automated maintenance orchestration that:
  - chooses indexer batches based on bucket placement
  - enforces SLO-based pause/resume
  - runs off-hours where possible
- Gradually reduce reliance on undocumented endpoints by upstreaming requirements to Splunk or contributing patches if possible.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with the **problem**: low retention (90% dropped), weak query UX, poor adoption.
- Emphasize the **migration seam**: Kafka enabled replacing Loglens with Splunk without rewriting all producers.
- Explain the **operational hard parts**:
  - controlling ingestion under misbehavior (ALF load shedding)
  - config lifecycle and safe RBAC/index creation
  - HA ingestion for scheduled API pullers (modular input pitfalls)
  - maintenance automation at hundreds-of-nodes scale
- Close with **tradeoffs**: vendor lock-in, cost, and the risks of undocumented APIs.

### Follow-up questions (with model answers)

**Q1: Why keep Kafka in the pipeline instead of sending logs directly to Splunk?**  
<details><summary>Answer</summary>
Kafka provides decoupling and buffering. Twitter leveraged that decoupling to swap backends (Loglens → ALF/Splunk) with minimal producer changes. It also absorbs bursts and lets consumers lag without immediate loss, which matters at multi-million eps.
</details>

**Q2: When is it acceptable to drop logs?**  
<details><summary>Answer</summary>
When the alternative is platform instability that impacts every team. Dropping should be policy-driven and observable, typically dropping low-signal logs (DEBUG) first and preserving ERROR/WARN. You also want auditability so teams know what was dropped.
</details>

**Q3: Why are modular inputs “not resilient” in clustered Splunk deployments?**  
<details><summary>Answer</summary>
Many modular inputs assume a single writer of cursor state (local files) or use shared state without proper concurrency control (KV store without locks). Running multiple copies causes duplicate pulls and duplicate ingestion, so you restrict it to one node, which becomes a SPOF.
</details>

**Q4: What’s the key risk of relying on undocumented Splunk endpoints?**  
<details><summary>Answer</summary>
Upgrades can break you without notice. If the endpoint changes or is removed, you may be forced into restarts or downtime to apply auth changes. Mitigation is version pinning, upgrade testing, and pushing for supported APIs.
</details>

**Q5: How would you automate the indexer reboot process described?**  
<details><summary>Answer</summary>
Drive it from a scheduler that selects safe batches, puts nodes into maintenance mode, reboots, then gates the next batch on cluster manager health metrics like missing buckets and pending fixup. Add SLO checks (ingestion latency, search error rate) as global stop conditions.
</details>

**Q6: The post says 600K eps before and 5M eps after, but also says 4×. How do you handle such mismatches?**  
<details><summary>Answer</summary>
Treat them as approximate and clarify definitions: submitted vs ingested, different windows, rounding, or different “event” definitions. For design, you anchor on order-of-magnitude changes and validate with your own telemetry when implementing.
</details>

### Common mistakes candidates make

- Treating logging as “just pick Splunk/ELK” instead of a multi-stage pipeline.
- Ignoring **load shedding** and assuming 100% log retention is always required.
- Missing operational problems: config change rollout, HA for periodic ingest, maintenance at scale.
- Assuming vendor APIs are complete and safe without testing on clustered deployments.

## 11. Key insights & reusable patterns

- **Kafka as a migration seam**: stabilize producers, swap consumers.
- **Load shedding is a feature**: make it explicit, observable, and policy-driven.
- **Config lifecycle is the real work**: indexes and RBAC need first-class automation.
- **HA periodic ingestion needs locks/cursors**: otherwise your “addon” becomes a SPOF.
- **Large clusters demand orchestration**: manual maintenance scales linearly with cluster size and becomes unacceptable.

## 12. Common misconceptions

- **“Dropping logs is always wrong.”**  
  Dropping can be the least-bad option to preserve platform stability and keep critical logs.

- **“Forwarders solve everything.”**  
  Forwarders are general tools; application logs often need custom policies (service-aware dropping) that forwarders don’t provide.

- **“If it works on one node, it works on N nodes.”**  
  Modular inputs often fail at N because state handling isn’t concurrency-safe.

- **“Cluster upgrades are just restarts.”**  
  At hundreds of nodes, restarts become a paced repair process with measurable cluster health gates.

## 13. Revision cheat sheet

- **Legacy**: Services → Scribe → Kafka → Loglens indexers → HDFS; ~600K eps/DC; ~90% dropped.
- **New**: Services → Scribe → Kafka → ALF → HEC → Splunk indexers; ~5M eps/DC; ~42 TB/day/DC; <10s ingest.
- **ALF**: Kafka consumer + HEC writer + service/log-level dropping; >85% of ingestion.
- **UF**: host agent; <15% of ingestion; limited throttling/dropping controls.
- **Custom ops work**: index/RBAC config service, external modular-input replacement, manual maintenance workflow.

## 14. Self-test questions

**1) What made Twitter’s migration from Loglens to Splunk easier than a full rewrite?**  
<details><summary>Answer</summary>
Kafka (and the “loosely coupled” pipeline) acted as a seam. Twitter could keep producers and the Kafka topic stable while replacing the downstream consumer from Loglens indexers to ALF → Splunk.
</details>

**2) Why does “selectively drop by service and log level” help during incidents?**  
<details><summary>Answer</summary>
It protects the shared ingestion cluster from overload while keeping higher-signal logs (ERROR/WARN) searchable. It buys time to investigate the spike without cascading failures for all teams.
</details>

**3) What are two ways modular inputs can cause duplicate ingestion in a cluster?**  
<details><summary>Answer</summary>
They store cursors in local files (so each node thinks it should ingest the same range), or they use a shared KV store without locking/semaphores, so multiple nodes race and ingest the same data.
</details>

**4) Why is indexer maintenance harder than search head maintenance?**  
<details><summary>Answer</summary>
Indexers are stateful: they store indexed buckets and participate in replication/repair. Restarting too many indexers can cause missing buckets, trigger fixup work, and degrade ingestion/search until the cluster stabilizes. Search heads are comparatively less stateful.
</details>

**5) What operational risk comes from using an undocumented API endpoint for config reload?**  
<details><summary>Answer</summary>
It may change or disappear in future Splunk versions, breaking automation. Then you may need restarts (downtime/degradation) to apply auth changes, especially painful at large scale.
</details>

**6) What are the two main ingestion paths Twitter uses after the migration?**  
<details><summary>Answer</summary>
Application logs mostly go Kafka → ALF → Splunk HEC. System and network device logs go via Universal Forwarder (plus rsyslog relays for network devices).
</details>

**7) If you see “missing buckets” rising during a rolling restart, what does that suggest?**  
<details><summary>Answer</summary>
The cluster temporarily cannot satisfy bucket replication requirements (some bucket copies are unavailable). You should pause further restarts and allow nodes to return and fixup to complete until metrics stabilize.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | Central logging existed but had low ingestion + limited query, poor adoption | 📰 Intro; §2 |
| Intro | Adopted Splunk, ingest 4× more, better query, better adoption | 📰 Intro; TL;DR; §2; §6 |
| Legacy logging at Twitter | Loglens addressed ephemeral container logs + hard browsing | 📰 Legacy; §2; §5.1 |
| Legacy logging at Twitter | Goals: onboarding, low cost, low dev time | 📰 Legacy; §2 |
| Legacy logging at Twitter | Diagram: services → Scribe → Kafka → Loglens indexers | 📰 Legacy; §5.1 diagram |
| Legacy logging at Twitter | Numbers: ~600K eps/DC, only ~10% retained, ~90% dropped | 📰 Legacy; TL;DR; §6.3 |
| Transitioning | Needed wider use cases: system logs + network device logs | 📰 Transition; §2 |
| Transitioning | Installed Universal Forwarder across fleet; rsyslog relays for device logs | 📰 Transition; §4; §5.4 |
| Transitioning | Migration hardest part: build Kafka subscriber + forward to Splunk | 📰 Transition; §5.2 |
| Transitioning | ALF goals: resilient + controllable dropping | 📰 Transition; §5.3 |
| Transitioning | ALF design: Kafka → HEC; rate limit by service + log level | 📰 Transition; §4; §5.3 |
| Transitioning | ALF accounts for >85% logs; UF + rsyslog+UF <15% | 📰 Transition; TL;DR; §5.4 |
| Transitioning | New pipeline similar; changes below blue dashed line | 📰 Transition; §3; §5.1 |
| Running Splunk | Per-DC clusters: indexers, search heads, deployer, cluster manager | 📰 Running; §5.5 |
| Running Splunk | Cross-DC interactions limited; license manager + cross search | 📰 Running; §5.5 |
| Running Splunk | No multi-site index replication/search head clusters | 📰 Running; §5.5 |
| Running Splunk | Numbers: ~42 TB/day/DC; >2/3 via HEC; <10s; ~5M eps; headroom | 📰 Running; TL;DR; §6.1–§6.4 |
| Running Splunk | Benefits: configurability, API, scheduled searches/alerting, query language | 📰 Running; TL;DR; §7 |
| Challenges → Managing configuration | Puppet/Chef insufficient for indexes + access control | 📰 Challenges-1; §5.7 |
| Challenges → Managing configuration | Built service generating `indexes.conf` + `authentication.conf` with RBAC API | 📰 Challenges-1; §5.7 |
| Challenges → Managing configuration | Splunk API limits: index create works only on standalone | 📰 Challenges-1; §5.7 |
| Challenges → Managing configuration | Out-of-band file copy; undocumented reload endpoint | 📰 Challenges-1; §5.7; §9 |
| Challenges → Managing configuration | Expect 600+ indexes created dynamically next year | 📰 Challenges-1; TL;DR |
| Challenges → Modular Inputs | Modular inputs not resilient; local files or KV store w/out locks | 📰 Challenges-2; §5.8 |
| Challenges → Modular Inputs | Multiple nodes cause duplicate queries + duplicate data | 📰 Challenges-2; §5.8 |
| Challenges → Modular Inputs | Twitter builds scheduled plugin service; submits via ALF | 📰 Challenges-2; §5.9 |
| Challenges → Flow control | ALF can drop by service/log level to protect cluster | 📰 Challenges-3; §5.10 |
| Challenges → Flow control | Universal Forwarder cannot throttle/discard flexibly | 📰 Challenges-3; §5.4 |
| Challenges → Maintenance | Reboots hard; hundreds of indexers; reboots too fast degrade | 📰 Challenges-4; §5.11 |
| Challenges → Maintenance | Manual steps; gate on missing buckets + bucket fixup | 📰 Challenges-4; §5.11 |
| Challenges → Maintenance | Takes up to a week; future automation planned | 📰 Challenges-4; §5.11 |
| Conclusion | Migration enabled retaining more logs, more log types, better analysis | 📰 Conclusion; TL;DR |
| Conclusion | 400% increase, under 10s ingestion, 200+ nodes and 5M eps scale | 📰 Conclusion; §6; §9 |

## References

- [Logging at Twitter: Updated](https://blog.x.com/en/engineering/logging-at-twitter-updated)
