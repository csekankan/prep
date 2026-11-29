# Provisioning Kafka topics the easy way! — Explained

> **Concept:** 04-streaming-cdc-and-queues
> **Source:** [Provisioning Kafka topics the easy way! How we enabled self service Kafka topic provisioning](https://zendesk.engineering/provisioning-kafka-topics-the-easy-way-3f9c9a5ccfe2) · Matt Venz · Zendesk Engineering · Oct 28 2024
> **Related sources used:** none
> **Access notes:** direct fetches were blocked, so the text was read in a browser from the live page; images not captured (their captions are in the text), diagrams recreated.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Zendesk uses Kafka “extensively”. They run **multiple Kafka clusters** and, at the time of writing, have **over a thousand topics** that are **replicated on each cluster**.

📄 From the source: Until recently, Zendesk provisioned (created/updated/deleted) Kafka topics using a **GitHub repo** containing a **single JSON document** with all topic definitions. A separate **service periodically processed** that JSON and reconciled Kafka topics to match it.

📄 From the source: That system was much better than manual topic creation, but it still forced product teams to coordinate with the Kafka admin team:

- They had to wait for changes to be pushed to GitHub.
- Then reviewed/approved/merged.
- Then deployed to clusters.

📄 From the source: This slowed development teams down and increased Kafka admin workload. The goal became: **self-service Kafka topic provisioning** so teams can move faster and Kafka admins can focus on higher-leverage work.

📄 From the source: Zendesk already had a **Self Service interface** (built by infra teams). Teams declare required resources in a **simple YAML file** stored alongside their service code. When the service is deployed, a **Self Service API** turns those definitions into Kubernetes resources.

📄 From the source: To add Kafka topics to that system, Zendesk built:

- A Kubernetes **custom resource** (CRD) representing a “Kafka topic desired state”.
- A Kubernetes **operator** that reconciles those custom resources against the real Kafka cluster(s).

📄 From the source: The blog defines a Kubernetes operator as a simple **state machine**. It examines a resource spec and performs actions in the real system so the real system matches the Kubernetes representation. A resource change triggers an event; the operator acts; then it may update the resource; that update can trigger another event; and the loop continues until converged.

📄 From the source: Their “typical” reconciliation loop for Kafka topics is:

1. A deployment triggers an update to the Kubernetes topic resource.
2. The operator receives an event with the updated resource.
3. If the topic doesn’t exist, create it based on the spec.
4. If the topic exists, update it based on the spec.
5. If the state of the topic has changed, update the resource to reflect the new state.
6. If the resource has changed, go back to step 2.

📄 From the source: Kafka topics have **over 30 configuration options** “at this point”, but most can be defaulted for most topics. Zendesk chose to expose only the “bare minimum required”.

📄 From the source: They currently allow **9 different values** to be set, but **only the topic name is required** to provision a new topic. Everything else defaults in the operator.

📄 From the source: The YAML spec required to create a topic can be as simple as:

```yaml
kafkaTopic:
  - name: "example-topic"
    attributes:
      topicName: "example.topic"
```

📄 From the source: The blog calls out a naming mismatch: Kubernetes resource names can’t contain `.` but Zendesk encourages `.` in Kafka topic names to represent namespaces. So their YAML separates:

- `name`: Kubernetes resource name (no dots)
- `attributes.topicName`: Kafka topic name (may contain dots)

📄 From the source: If the desired Kafka topic name is also a valid Kubernetes resource name, `topicName` can be omitted:

```yaml
kafkaTopic:
  - name: "example-topic"
```

📄 From the source: Zendesk adds **sensible defaults and limits** because they control both the Kafka clusters and the provisioning pipeline. Concrete examples given:

- **Partitions**: default **2 partitions**. They also **limit to a maximum of 9 partitions** for cost control. Higher requires an exemption from Kafka admins.
- **Replication factor**: expected **3** for “vast majority” of topics. It can be set lower, but higher errors because there are **only 3 brokers available**.
- **min in sync replicas**: set to **one less than replication factor**, for simplicity. With replication factor 3, default min ISR becomes 2 so they can lose one broker and still have “at least 2 replicas in sync”, allowing safe broker maintenance. If replication factor is lower, min ISR is automatically adjusted.

📄 From the source: They also make values more user-friendly. Kafka configs use bytes and milliseconds, but developers prefer readable units. Zendesk supports flexible duration/size units such as:

- `1 day` → **86400000 (ms)**
- `1 MB` → **1048576 (bytes)**

📄 From the source: After building self-service provisioning, they still had a huge number of legacy topics managed by the old centralized system. There was “no way around” moving topic definitions into the repos of the owning services.

📄 From the source: To help, they used existing definitions to generate **stubs** teams could add to service definitions. There was still some manual work, but it helped teams learn the new capabilities.

📄 From the source: Decentralized management changes rollout ordering: services that create topics must be deployed **before** services that consume them. In a fresh cluster rollout this is harder. In the centralized model, all topics could be created before services.

📄 From the source: The outcome: teams can provision and maintain topics **without Kafka admin input**, with a more user-friendly interface plus defaults and guardrails. Kafka admins spend less time on routine provisioning and more time improving systems.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Kafka | A distributed log used for streaming events, where producers write records and consumers read them in order. |
| Kafka cluster | A set of Kafka brokers working together to host topics and partitions. |
| Broker | A Kafka server that stores partitions on disk and serves reads/writes. |
| Kafka topic | A named stream of records, split into partitions for parallelism and scaling. |
| Partition | An ordered log within a topic; partitions are the unit of parallelism and storage placement. |
| Replication factor (RF) | Number of copies of each partition stored across brokers to survive broker failures. |
| Leader / follower replica | For each partition, one replica is leader (handles writes/reads by default), others follow and replicate. |
| ISR (in-sync replicas) | The set of replicas that are caught up enough to be considered “in sync” with the leader. |
| `min.insync.replicas` | A topic/broker setting that requires a minimum number of ISR replicas for certain writes (e.g., `acks=all`) to succeed. |
| Retention | How long (or how much) data is kept before deletion/compaction, controlling storage cost and replay window. |
| `cleanup.policy` | Kafka topic policy defining how data is cleaned: delete by retention, compact by key, or both. |
| GitOps | Managing infrastructure state via Git as the desired source of truth, reconciled into the real system by automation. |
| Desired state | The configuration you *want* (e.g., topic partitions/RF/retention), expressed declaratively. |
| Reconciliation | A control loop that continuously compares desired state to actual state and applies changes until they match. |
| Kubernetes (K8s) | A platform that manages containers and exposes an API for desired-state resources. |
| Kubernetes resource | An object in the K8s API (like a Deployment or a custom resource) that stores desired state. |
| CRD (CustomResourceDefinition) | A way to extend K8s with new resource types (e.g., `KafkaTopic`). |
| Custom resource | An instance of a CRD (e.g., a specific topic request). |
| Operator | A controller that reconciles custom resources into actions on external systems (here: Kafka). |
| Controller runtime / watch | The operator’s mechanism to watch resource changes and enqueue reconcile work. |
| Event | A signal in K8s that something changed (resource spec update, status update, etc.) that can trigger reconciliation. |
| Self Service interface (Zendesk) | 📄 From the source: an internal interface where teams declare needed infra resources as YAML alongside service code. |
| Self Service API (Zendesk) | 📄 From the source: an internal API that turns self-service YAML into Kubernetes resources at deploy time. |
| Topic provisioning | Creating a topic if missing and applying configuration changes if it exists. |
| Guardrails | Limits/validation/defaults that prevent unsafe or expensive configurations from being set casually. |
| Sensible defaults | Defaults chosen by platform owners to reduce cognitive load and prevent common misconfigurations. |
| Stub generation | 📄 From the source: generating starter YAML entries for teams from existing centralized topic definitions. |
| Multi-cluster | Running more than one Kafka cluster (and possibly more than one Kubernetes cluster) in the environment. |
| “Replicated on each cluster” | 📄 From the source: the same set of topic names/definitions exists across clusters (the blog does not describe cross-cluster data replication mechanics). |

## TL;DR (5 bullets max)

- **Zendesk moved Kafka topic provisioning from centralized GitOps (one JSON + reconciler) to Kubernetes self-service (CRD + operator)** so teams can create/update topics without Kafka admins.
- **Only the topic name is required**; the operator applies **defaults + guardrails** (e.g., default partitions **2**, max **9**, RF **3** on **3 brokers**, min ISR = RF − 1).
- **Kafka configs are made developer-friendly** by accepting human units like `1 day` and `1 MB` (converted to **86400000 ms** and **1048576 bytes**).
- **Migration required decentralizing definitions into owning service repos**, aided by generated stubs, but it introduces deployment ordering constraints (creators before consumers).
- **Result:** less admin toil, fewer config errors, faster iteration.

## 1. Prerequisites — concepts you need first

### Kafka topics and partitions (parallelism + ordering)

**What it is:** A Kafka **topic** is split into **partitions**, each an append-only ordered log.

**Why it matters here:** Partitions are a key topic config knob Zendesk defaults/limits (default **2**, max **9**). It affects throughput, consumer parallelism, and cost.

**How it works (worked example):** Suppose topic `billing.invoices` has **2 partitions**: P0 and P1.

- Producer chooses a partition (often by hashing a record key).
- Within a partition, offsets are strictly increasing: `P0: offset 0,1,2...`.
- A consumer group can read partitions in parallel: consumer A reads P0 while consumer B reads P1.

💭 Assumption / hypothetical: If you raise partitions from 2 → 9, you can run up to 9 parallel consumers per group for that topic, but you also increase metadata, open file handles, replication traffic, and storage I/O overhead.

### Replication factor and ISR (durability vs availability)

**What it is:** Each partition is stored as **RF copies** across brokers. One is leader; followers replicate.

**Why it matters here:** Zendesk expects **RF=3** “for the vast majority of topics” and has **3 brokers available**, so RF>3 fails. They set `min.insync.replicas` to RF−1 to keep safety simple.

**How it works (worked example):**

- Topic partition P0 has replicas on brokers B1, B2, B3 (RF=3).
- If B1 is leader and B2/B3 are followers:
  - If B2 falls behind, ISR might be `{B1,B3}`.
  - With `min.insync.replicas=2` and producer `acks=all`, writes succeed as long as at least 2 replicas are in ISR.
  - If another broker fails and ISR becomes `{B1}` then writes fail fast instead of accepting data that can’t be safely replicated.

### Retention and `cleanup.policy` (storage cost + replay semantics)

**What it is:** Retention controls how Kafka removes old data.

- `cleanup.policy=delete`: Kafka deletes records older than retention time/size.
- `cleanup.policy=compact`: Kafka retains the latest value per key (for “changelog” topics).
- `cleanup.policy=compact,delete`: both behaviors apply.

**Why it matters here:** The blog emphasizes simplifying config choices and supporting readable units for time/size; retention is a common setting teams care about.

**How it works (worked example):**

💭 Assumption / hypothetical:

- Topic `support.ticket-events` is an “event log”. Use `cleanup.policy=delete` and `retention.ms=1 day`.
- Topic `support.ticket-state` is a “current state by key”. Use `cleanup.policy=compact` so old states are replaced per key.

If you mistakenly compact an event log, consumers may miss “history”. If you mistakenly delete a changelog too aggressively, new consumers can’t rebuild state.

### GitOps reconciliation (desired state in Git → real system)

**What it is:** In GitOps, you commit a declarative desired state (e.g., topics config) and an automation loop makes the real system match it.

**Why it matters here:** Zendesk’s “old way” was GitOps-like: **one JSON document** in GitHub plus a periodic reconciling service.

**How it works (worked example):** 💭 Assumption / hypothetical JSON entry (the blog does not show the exact schema):

```json
{
  "topicName": "billing.invoices",
  "partitions": 2,
  "replicationFactor": 3,
  "config": {
    "min.insync.replicas": "2",
    "retention.ms": "86400000",
    "cleanup.policy": "delete"
  }
}
```

The reconciler periodically:

- fetches latest JSON from main branch
- compares to Kafka topic state
- creates/updates/deletes topics to converge

### Kubernetes operators (event-driven reconciliation loop)

**What it is:** An operator is a controller that watches resources and continually reconciles desired state → actual state, often for systems outside Kubernetes.

**Why it matters here:** Zendesk’s new flow depends on a **KafkaTopic custom resource** plus an **operator** that creates/updates topics in Kafka.

**How it works (worked example):** When a `KafkaTopic` resource is applied/updated:

- the operator gets an event, loads the resource spec
- calls Kafka admin APIs to create/update topic
- writes status back into the resource (observed state)

If status writes change the resource, that can trigger another reconcile until stable (exactly as the blog’s numbered loop describes).

## 2. The problem

### Context and requirements

📄 From the source: Zendesk has **multiple Kafka clusters** and **over a thousand topics** that exist across clusters. Topic provisioning must support:

- **Create/update/delete** topics at scale (1000+).
- Consistent topic definitions “replicated on each cluster”.
- Low-friction changes for many teams (not just a centralized admin team).

### Previous architecture (the old GitOps flow)

📄 From the source: The previous system was:

- A GitHub repo with a **single JSON document** containing all topic definitions.
- A service that **periodically processed** the JSON and created/updated/deleted topics accordingly.

This is a “central desired state file + periodic reconciler” design.

### Why it broke (organizational and velocity bottleneck)

📄 From the source: Even though automation existed, teams still had to:

- coordinate with Kafka admins
- wait for PRs to be made, approved, merged
- wait for deployment to clusters

This created queueing delays for product teams and toil for Kafka admins.

### Why a new solution was needed

📄 From the source: Zendesk wanted a self-service workflow where teams can manage their own topics, while Kafka admins enforce safe defaults and limits centrally.

## 3. The solution at a glance

```mermaid
flowchart LR
  DevRepo["Service repo (YAML: kafkaTopic)"] -->|"deploy"| SSA["Self Service API (Zendesk)"]
  SSA -->|"creates/updates"| K8S["Kubernetes API"]
  K8S -->|"stores desired state"| CR["KafkaTopic custom resource"]
  CR -->|"watch events"| OP["Kafka topic operator"]
  OP -->|"create/update topic via Admin API"| KC1["Kafka cluster A (3 brokers)"]
  OP -->|"create/update topic via Admin API"| KC2["Kafka cluster B (3 brokers)"]
  OP -->|"write status"| CR
```

One-paragraph explanation:

📄 From the source: Teams declare Kafka topic intent in YAML alongside their service. At deploy time, Zendesk’s Self Service API turns that YAML into a Kubernetes `KafkaTopic` custom resource. A Kafka-topic operator watches those resources and reconciles Kafka topics to match, applying sensible defaults and guardrails and writing observed state back into the resource.

💭 Assumption / hypothetical: The operator can be run per cluster (one operator talking to one Kafka cluster) or be multi-cluster aware (one operator applying to multiple). The blog confirms multiple clusters and “replicated on each cluster”, but does not specify the exact deployment topology.

## 4. How it works — step by step

We’ll trace one concrete example end-to-end, **old way vs new way**.

### Running example: Team “Billing” wants a new topic

💭 Assumption / hypothetical: A team named “Billing” owns a service `billing-writer`. They want a topic named `billing.invoices` with:

- **partitions**: 2 (default)
- **replication factor**: 3 (default)
- **min.insync.replicas**: 2 (derived = RF − 1)
- **retention**: 1 day
- **cleanup.policy**: delete

Where these values are not explicitly configurable in the blog’s YAML examples, we’ll treat them as conceptual knobs the operator may expose among its “9 values” (the blog does not list all 9).

### Old way: one JSON + periodic reconciling service

1. Billing asks Kafka admins (or opens a request) to add `billing.invoices`.
2. Kafka admins (or a central repo maintainer) update the **single JSON document** in a GitHub repo.
3. The change must be reviewed/approved/merged.
4. A deployment updates the reconciling service or its config.
5. Periodically, the service reads the latest JSON and reconciles Kafka clusters:
   - creates topic if missing
   - updates config if changed
   - deletes topics removed from JSON

**Key latency sources:** human coordination + PR cycle + deploy cycle + periodic reconciliation interval.

### New way: self-service YAML → K8s custom resource → operator reconciliation

1. Billing adds to its service YAML:

```yaml
kafkaTopic:
  - name: "billing-topic"
    attributes:
      topicName: "billing.invoices"
```

2. Billing deploys the service.
3. 📄 From the source: the **Self Service API** creates/updates Kubernetes resources from the YAML.
4. The `KafkaTopic` custom resource changes; the operator receives an event.
5. 📄 From the source: the operator checks Kafka:
   - if topic doesn’t exist, it creates it using spec + defaults
   - if it exists, it updates it using spec + defaults
6. The operator writes topic state back to the K8s resource (status), which can trigger another reconcile until stable.

### Sequence diagram: new self-service reconciliation loop

```mermaid
sequenceDiagram
  participant DEV as Developer team
  participant CICD as Deployment pipeline
  participant SSA as Self Service API
  participant K8S as Kubernetes API
  participant OP as Topic operator
  participant KAFKA as Kafka cluster

  DEV->>CICD: Merge YAML change, start deploy
  CICD->>SSA: Submit self-service resource definitions
  SSA->>K8S: Create or update KafkaTopic resource
  K8S->>OP: Emit watch event for KafkaTopic
  OP->>KAFKA: Describe topic state
  alt Topic missing
    OP->>KAFKA: Create topic with defaults + allowed overrides
  else Topic exists
    OP->>KAFKA: Alter configs and partitions (as allowed)
  end
  OP->>K8S: Update KafkaTopic status with observed state
  K8S->>OP: Emit event if resource changed
```

## 5. Deep dive — internals

### Old provisioning system: centralized JSON + reconciler

In simple terms: one Git file described every topic, and one service periodically forced Kafka to match it.

📄 From the source: The JSON document contained *all* topic definitions. The service periodically processed it and created/updated/deleted topics.

Here’s a “shape” diagram of the control loop:

```mermaid
flowchart TD
  GIT["GitHub repo (one JSON document)"] -->|"periodic pull"| SVC["Topic provisioning service"]
  SVC -->|"create/update/delete"| KA["Kafka Admin APIs"]
  KA --> K1["Kafka cluster A"]
  KA --> K2["Kafka cluster B"]
```

What this design gets right (and what hurts):

- 🧠 Engineering knowledge: Centralization makes it easy to ensure consistency across clusters (“replicated on each cluster”), because there’s one canonical list.
- 📄 From the source: The bottleneck is organizational: teams wait on admins and PR/deploy workflows.
- 🧠 Engineering knowledge: “Periodically processed” usually implies additional delay (worst-case ≈ reconciliation interval) and makes debugging drift “batchy” (you notice at next run).

### Zendesk Self Service: YAML alongside code → Kubernetes resources

In simple terms: developers declare “what they need” in YAML, and an internal system turns it into K8s objects at deploy time.

📄 From the source: Teams specify resources in a YAML file “along with their code”. When the service is deployed, the Self Service API creates Kubernetes resources based on those definitions.

Worked example (straight from the blog’s minimal spec):

```yaml
kafkaTopic:
  - name: "example-topic"
    attributes:
      topicName: "example.topic"
```

Important nuance: `name` vs `attributes.topicName`.

- 📄 From the source: Kubernetes naming rules disallow `.`.
- 📄 From the source: Zendesk encourages `.` in topic names to separate namespaces.

So the operator (or Self Service API) must map:

| YAML field | Must satisfy | Example |
|---|---|---|
| `name` | Kubernetes DNS-like resource name rules | `example-topic` |
| `attributes.topicName` | Kafka topic naming rules and internal conventions | `example.topic` |

### The KafkaTopic custom resource (CRD): desired state in Kubernetes

In simple terms: a `KafkaTopic` resource is a declarative “ticket” that says what topic should exist, and with what config.

📄 From the source: To implement self-service Kafka topics they needed to implement their own Kubernetes custom resource and operator.

💭 Assumption / hypothetical CR shape (illustrative only; the blog shows a higher-level YAML that becomes K8s resources):

```yaml
apiVersion: platform.zendesk.com/v1
kind: KafkaTopic
metadata:
  name: billing-topic
spec:
  topicName: billing.invoices
  partitions: 2
  replicationFactor: 3
  retention: 1 day
  cleanupPolicy: delete
status:
  phase: Ready
  observedConfigHash: "..."
```

Key point: Kubernetes stores both **spec** (desired) and **status** (observed). The operator is responsible for keeping status current.

### Operator reconciliation loop: event-driven convergence

In simple terms: whenever the `KafkaTopic` spec changes, the operator runs a reconcile function that makes Kafka match, then updates status.

📄 From the source: The operator is a state machine triggered by resource changes; it continues until the “real system matches the Kubernetes representation”.

The loop, rewritten with explicit inputs/outputs:

1. **Input:** `KafkaTopic.spec` changed (or created).
2. **Read:** fetch actual topic state from Kafka.
3. **Decide:** compute desired Kafka config = spec overrides + defaults + derived values.
4. **Act:** create or update topic via Kafka admin APIs.
5. **Write:** update `KafkaTopic.status` to reflect observed state (and/or validation errors).
6. If writing status changes the resource, watch events can enqueue another reconcile until stable.

Visualizing the “control loop” aspect:

```mermaid
flowchart LR
  SPEC["KafkaTopic.spec (desired)"] --> OP["Operator reconcile()"]
  OP -->|"create/update topic"| REAL["Kafka topic (actual)"]
  REAL -->|"describe configs"| OP
  OP -->|"update status"| STAT["KafkaTopic.status (observed)"]
  STAT -->|"may trigger new event"| OP
```

🧠 Engineering knowledge: Well-behaved operators are **idempotent**: running reconcile multiple times yields the same final state, and failures can be retried safely.

### Guardrails: limiting config surface area

In simple terms: instead of exposing Kafka’s full complexity, Zendesk exposes a small safe subset and defaults the rest.

📄 From the source: Kafka topics have **over 30 configuration options**, but Zendesk decided to “limit the number of available options to the bare minimum required.”

📄 From the source: They allow **9 values** to be set; only the topic name is required; the operator defaults everything else.

What guardrails typically include (and how it relates to the blog’s examples):

- **Validation:** reject invalid values early (e.g., partitions > 9).
- **Defaulting:** fill in sensible defaults (e.g., partitions default 2).
- **Derivation:** compute dependent settings (e.g., min ISR = RF − 1).
- **Constraint based on reality:** enforce limits from current cluster shape (e.g., RF cannot exceed broker count).

This is how you turn “self-service” into “safe self-service”.

### Kafka topic configuration: what each knob means (with worked examples)

In simple terms: topic config trades off cost, throughput, and failure tolerance. Defaults are the platform’s opinionated baseline.

This section focuses on the core knobs you were asked to learn, using the blog’s concrete numbers where provided.

#### Partitions (default 2, max 9)

In simple terms: partitions set the maximum parallelism for producers/consumers and influence throughput and cost.

📄 From the source:

- Default partition count = **2**
- Maximum partitions allowed = **9** (cost control)
- Above 9 requires an exemption

Worked example:

💭 Assumption / hypothetical: If `billing.invoices` has 2 partitions and you run a consumer group with 2 consumers, you can read at full partition-parallelism. If you add 5 consumers, 3 will idle (only 2 partitions exist). If you increase partitions to 9, you can scale up to 9 consumers, but you also increase replication/storage work.

#### Replication factor (expected 3, cannot exceed 3 brokers)

In simple terms: replication factor determines how many broker failures you can tolerate without data loss.

📄 From the source:

- Expected RF = **3** for most topics
- RF higher would error because there are **only 3 brokers available**
- RF can be set lower (but reduces safety)

Worked example:

- With RF=3 and 3 brokers, each partition has a replica on each broker (common in small clusters).
- If one broker goes down, partitions still have 2 replicas available.

If you set RF=1:

- A broker failure can make partitions unavailable and risks data loss if a disk dies.

#### `min.insync.replicas` (set to RF − 1)

In simple terms: `min.insync.replicas` prevents acknowledging writes unless enough replicas are caught up, protecting durability during failures.

📄 From the source:

- Zendesk sets min ISR to **one less than replication factor**
- With RF=3, that means min ISR=2
- If RF is lower, min ISR is automatically adjusted

Worked example (RF=3 → min ISR=2):

- Broker B1 is leader; B2/B3 are followers.
- During maintenance, you can take down one broker. As long as 2 replicas remain in ISR, writes continue.
- If a second broker fails, ISR may drop to 1. Writes can be blocked (depending on producer `acks`), trading availability for safety.

🧠 Engineering knowledge: In practice, this setting is most meaningful together with producer `acks=all`; otherwise producers might acknowledge after leader-only writes.

#### Retention (durable replay window vs cost)

In simple terms: retention decides how long you can replay history and how much disk you consume.

📄 From the source: Zendesk supports human-friendly duration and size units so developers can write values like `1 day` rather than milliseconds.

Worked example:

- If retention is `1 day`, then the system sets `retention.ms = 86400000`.
- A consumer that was down for 30 hours may miss data if it relies on replay from Kafka (depends on consumer design).

#### `cleanup.policy` (delete vs compact)

In simple terms: `cleanup.policy` controls *how* Kafka removes records: by deleting old segments, by compaction, or both.

📄 From the source: The blog doesn’t name `cleanup.policy`, but it explicitly frames the problem as “too many options” and focuses on safer defaults. `cleanup.policy` is a common example of a config that most teams should not casually change.

Worked example:

💭 Assumption / hypothetical:

- For `billing.invoices` (immutable event log), use `cleanup.policy=delete`.
- For `billing.invoice-status-by-id` (latest state per invoice id), use `cleanup.policy=compact`.

If a team chooses compaction when they need a full history, they’ll get a “moving window” of only latest values per key, which breaks auditing/replay semantics.

### User-friendly values: parsing readable durations and sizes

In simple terms: developers think in “days” and “MB”, but Kafka wants “ms” and “bytes”, so the system converts for them.

📄 From the source: Examples:

- `1 day` → **86400000 ms**
- `1 MB` → **1048576 bytes**

How conversion typically works:

- Parse a string like `1 day` into (number=1, unit=day).
- Convert to a base unit (ms).
- Validate bounds (e.g., retention must be positive).

💭 Assumption / hypothetical: A common approach is to support units like `ms`, `s`, `m`, `h`, `day`, plus `KB`, `MB`, `GB`, using binary units for storage (MB = 1024×1024 bytes), matching the blog’s `1 MB → 1048576` example.

### Multi-cluster topic “replication”: applying the same topics everywhere

In simple terms: Zendesk needs the same topic definitions across multiple Kafka clusters, so provisioning must run against each cluster.

📄 From the source: Zendesk has multiple Kafka clusters and “over a thousand topics that are replicated on each cluster.”

What this likely means operationally:

- Ensure topic **names and configs** exist in each cluster.
- Keep them consistent as changes happen.

Two plausible implementation patterns (the blog does not specify which Zendesk uses):

1. **One operator per Kafka cluster**
   - Each Kubernetes cluster runs a topic-operator instance configured with Kafka bootstrap servers for its corresponding Kafka cluster.
   - The same `KafkaTopic` resources are applied to each Kubernetes cluster (or generated into each at deploy time).
2. **One operator controlling multiple Kafka clusters**
   - The operator reads the desired topic spec once and applies it to multiple Kafka clusters.
   - This requires credentials and endpoint management per cluster.

In either pattern, guardrails (like partitions max 9, RF max 3 brokers) must be validated against each cluster’s reality.

### Migration: from centralized definitions to per-service ownership

In simple terms: decentralizing means each team must add “their topics” to their own repo; Zendesk generated stubs to reduce toil.

📄 From the source:

- There were “a huge number of topics” created by the old service.
- Topic definitions needed to move into repos of the services that own them.
- Zendesk generated stubs from existing definitions to help teams.
- Some manual work was still required, but it taught teams the new system.

Worked example migration workflow:

💭 Assumption / hypothetical:

1. Export legacy topic definitions from the old JSON document.
2. For each topic, generate a YAML stub snippet for the owning service.
3. Teams commit stub, deploy, operator reconciles and begins managing topic through Kubernetes.
4. Once all topics are migrated, old centralized reconciler can be retired.

### Deployment ordering: creators before consumers

In simple terms: when topic creation is tied to deploying the producer service, consumers can’t rely on a central “topics are already created” step.

📄 From the source: In decentralized management, services that create topics must be deployed before services that consume topics. On a new cluster, this ordering can be hard to manage; centralized systems could pre-create topics before any services deployed.

Operational implication:

- A platform may need bootstrap deployments (topic-creating services first) or a separate “topic-only deploy” mode.
- Consumers may need retry/backoff until the topic exists.

Worked example (new cluster bootstrap):

| Step | What happens | If the order is wrong |
|---|---|---|
| 1 | Deploy producer service (topic creator) | If skipped, topic may not exist yet |
| 2 | Self Service API creates `KafkaTopic` resource | No `KafkaTopic` means operator has nothing to reconcile |
| 3 | Operator creates topic in Kafka | Without this, consumers may fail on startup |
| 4 | Deploy consumer service | If deployed first, it may see “unknown topic” errors until the topic appears |

```mermaid
flowchart TD
  P["Producer service deploy (creates topic)"] -->|"submits YAML"| SSA2["Self Service API"]
  SSA2 -->|"creates KafkaTopic resource"| K8S2["Kubernetes API"]
  K8S2 -->|"event"| OP2["Topic operator"]
  OP2 -->|"creates topic"| KAF2["Kafka cluster"]
  C["Consumer service deploy (consumes topic)"] -->|"subscribe/read"| KAF2
```

## 6. Scaling & performance math

We’ll do back-of-envelope math using only numbers the blog provides, plus clearly labeled assumptions.

### What “over a thousand topics” implies for control-plane load

📄 From the source: “over a thousand topics” replicated on each cluster.

💭 Assumption / hypothetical:

- Let \(T = 1000\) topics.
- Let \(C = 2\) clusters (the blog says multiple, not how many).
- Total managed topics across the fleet ≈ \(T \times C = 2000\) topic instances.

If the operator (or old reconciler) periodically describes all topics, the cost is proportional to \(T\) and the polling frequency.

### Old vs new: where the bottleneck moved

📄 From the source: The old bottleneck was human coordination and PR/deploy waiting.

🧠 Engineering knowledge: The new system shifts load from humans to:

- Kubernetes API churn (resource updates/status writes)
- operator reconcile throughput (events per second)
- Kafka Admin API operations (create/alter/describe)

### Why defaults and limits matter at scale

📄 From the source: They cap partitions at **9** and default to **2** for cost control.

💭 Assumption / hypothetical: Partition count is a first-order cost driver because:

- Each partition has multiple replicas (RF=3), so partition count multiplies disk I/O and network replication.
- Consumer parallelism grows with partitions, but many topics don’t need high throughput.

So default=2 avoids the “everyone sets 50 partitions just in case” anti-pattern, which becomes very expensive at 1000+ topics.

### 10x / 100x scale thought experiment (guardrails still hold)

💭 Assumption / hypothetical:

- At 10x: \(T=10{,}000\) topics per cluster.
- At 100x: \(T=100{,}000\) topics per cluster.

At those scales, you likely must:

- minimize per-topic reconciliation work (event-driven, not polling)
- reduce noisy status updates
- batch or rate-limit admin API calls
- enforce defaults even more strictly to prevent partition explosion

The blog’s theme (“guardrails + safe defaults”) becomes more valuable as \(T\) grows.

## 7. Design decisions & alternatives

### Why “Kubernetes CRD + operator” fits self-service

📄 From the source: They needed a custom resource + operator; Self Service API already creates K8s resources.

🧠 Engineering knowledge: This is a good fit when:

- you already run Kubernetes as your control plane
- you want declarative APIs (desired state)
- you want continuous convergence and drift correction

### Alternatives comparison

| Option | What it looks like | Pros | Cons / when it fails |
|---|---|---|---|
| Central GitOps (old way) | One JSON in Git + periodic reconciler | Single source of truth; easy consistency | Human bottleneck; slower iteration; centralized queue |
| Self-service + K8s operator (new way) | YAML in service repo → CRD → operator | Fast for teams; guardrails; event-driven | Requires operator engineering + ops; introduces deployment ordering constraints |
| Direct self-service API to Kafka | Self Service API calls Kafka directly | Fewer moving parts than CRD/operator | Harder to model desired vs observed state; harder drift correction; more custom control-plane logic |
| Managed Kafka + IaC modules | Terraform modules per service | Strong review/audit trail | Still Git+PR latency; plans/applies can be slow; drift issues |

### When to choose what

- Choose **CRD + operator** when Kubernetes is already the platform API and you want reconciliation semantics.
- Choose **central GitOps** when you need strict centralized governance and topic churn is low.
- Choose **direct API** when you want self-service but don’t need continuous convergence (or don’t run K8s).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Operator can’t reach Kafka | Reconcile errors, alerts on operator logs | Topics not created/updated | Fix networking/credentials; operator retries idempotently | Health checks; least-privilege creds; retries with backoff |
| Invalid config request (e.g., partitions > 9) | Operator marks resource status as error | Team blocked from provisioning | Team requests exemption or changes YAML | Guardrails in admission webhook or operator validation |
| RF > broker count (RF>3 here) | Kafka admin API returns error | Provisioning fails | Adjust RF to ≤3 | Validate against cluster broker count before calling Kafka |
| Status-update reconcile loop | High event rate; repeated reconciles | Control-plane load | Make status updates stable; use “observed generation” | Operator best practices: avoid writing status if unchanged |
| Topic exists but owned by another team | Conflicting resources | Risk of accidental config changes | Establish ownership model; fail safe | Enforce naming/ownership constraints in Self Service |
| New cluster bootstrap ordering | Consumers start before topics exist | Consumer errors, lag, startup failures | Deploy creators first; retry until topic exists | Deployment orchestration; readiness gates |
| Legacy topics not migrated | Mixed management sources | Confusion, drift | Complete stub migration and cut over | Migration tracking; freeze window; comms |

📄 From the source: Zendesk explicitly highlights the new ordering constraint and the need to migrate legacy topics into service repos.

## 9. Critical evaluation

### Strengths

- 📄 From the source: Removes Kafka admin team from the critical path for most topic changes.
- 📄 From the source: Reduces configuration errors by limiting options, defaulting, and using readable units.
- 🧠 Engineering knowledge: Operator-based reconciliation is resilient: failures can be retried and drift corrected.

### Weaknesses / hidden costs

- 📄 From the source: Migration is unavoidable and requires manual effort.
- 📄 From the source: Deployment ordering becomes more complex, especially on new clusters.
- 🧠 Engineering knowledge: Operators add operational surface area (monitoring, upgrades, handling API changes).

### Improvements to consider (general, not Zendesk-specific)

💭 Assumption / hypothetical improvements:

- Add a “topic-only” deploy mode so teams can provision topics without shipping application code.
- Add an ownership registry or labels to prevent one service from mutating another service’s topics.
- Implement progressive delivery/rollout for topic config changes that can be risky (e.g., retention reductions).

## 10. Interview angle (Staff / Principal)

### How to present this design

Frame it as “reducing lead time and toil by shifting from centralized GitOps to decentralized self-service with guardrails, using Kubernetes as the control plane and an operator as the reconciliation engine.”

### Follow-up questions (with model answers)

**Q1: Why use an operator instead of a one-shot provisioner?**  
<details><summary>Answer</summary>
An operator gives you reconciliation semantics: desired state lives in Kubernetes; the operator continually converges actual Kafka state to match. That handles retries, drift correction, and status reporting naturally, rather than writing custom control-plane logic.
</details>

**Q2: What are the riskiest topic config knobs to expose to developers?**  
<details><summary>Answer</summary>
Anything that changes durability, availability, or cost sharply: partitions (cost/parallelism), replication factor and min ISR (failure tolerance), retention (storage and replay window), and cleanup policy (semantic correctness). The blog’s approach is to expose few knobs, default the rest, and enforce limits.
</details>

**Q3: Why cap partitions at 9 and default to 2?**  
<details><summary>Answer</summary>
The blog states it’s cost control: partitions multiply storage, replication traffic, and broker overhead. Defaulting low fits “most use cases” while leaving an exemption path for special cases. This is a common platform pattern: low baseline + exception process.
</details>

**Q4: How do you keep topic definitions consistent across multiple Kafka clusters?**  
<details><summary>Answer</summary>
You need to ensure the same desired state is applied to each cluster’s control plane. That can be done by deploying the same custom resources into each Kubernetes cluster (one operator per Kafka cluster) or by a multi-cluster operator that applies a spec to multiple Kafka clusters. The blog confirms the need (“replicated on each cluster”) but not the exact topology.
</details>

**Q5: What operational issue appears when topics are managed per-service rather than centrally?**  
<details><summary>Answer</summary>
Deployment ordering. The blog calls out that services that create topics must be deployed before services that consume them; on a brand-new cluster this is harder than the centralized approach where you can pre-create all topics.
</details>

**Q6: How would you make the operator safe to retry?**  
<details><summary>Answer</summary>
Make reconcile idempotent: compute a desired config, compare to current config, and only apply changes when needed. Use deterministic defaults and derived fields (like min ISR = RF − 1), and avoid status write churn. Treat create/update operations as “upsert”-like and handle expected errors cleanly.
</details>

### Common mistakes

- Exposing too many Kafka config knobs and losing safety.
- Not validating against real cluster limits (e.g., RF > broker count).
- Letting status updates cause infinite reconcile churn.
- Ignoring cluster bootstrap ordering for dependent services.

## 11. Key insights & reusable patterns

- **Platform as a product:** provide a simple interface (YAML) plus safe defaults and guardrails.
- **Reconciliation over scripts:** a control loop is more robust than one-shot provisioning.
- **Constrain the surface area:** “9 values” instead of 30+ is a powerful usability decision.
- **Derived safety rules:** min ISR = RF − 1 is an easy-to-explain rule that encodes a strong default.
- **Migration is part of the product:** stub generation is a pragmatic way to move from central to decentralized ownership.

## 12. Common misconceptions

- “Self-service means no governance.”  
  Guardrails (defaults, validation, hard caps, exemptions) are governance.

- “Replication factor 3 means you can lose 2 brokers.”  
  RF=3 usually tolerates 1 broker failure while remaining fully replicated; losing 2 brokers severely impacts availability and durability depending on ISR and `acks`.

- “More partitions is always better.”  
  More partitions can increase parallelism, but it increases cost and operational overhead, especially across 1000+ topics.

## 13. Revision cheat sheet

- **Old way:** GitHub repo + **one JSON document** + periodic reconciler service → Kafka clusters.
- **New way:** service YAML → Self Service API → `KafkaTopic` CRD → operator reconcile → Kafka.
- **Numbers to remember (📄):**
  - “over a thousand topics”
  - Kafka topic configs: “over 30 options”
  - Allowed overrides: “9 values”
  - Defaults/limits: partitions default **2**, max **9**
  - Brokers available: **3**
  - RF expected: **3** (cannot exceed 3)
  - min ISR = RF − 1 (so **2** when RF=3)
  - Units: `1 day` → **86400000 ms**, `1 MB` → **1048576 bytes**
- **Gotcha:** Kubernetes resource names can’t contain `.`, but Kafka topic names can (and Zendesk encourages `.` namespaces).
- **Operational gotcha:** deploy topic creators before topic consumers (esp. new clusters).

## 14. Self-test questions

1) Why did the old GitOps approach still slow teams down?  
<details><summary>Answer</summary>
Because changes required coordination with Kafka admins and then waiting for PR approval/merge and deployments; automation existed but the process was still centralized and gated.
</details>

2) What’s the key difference between a Kubernetes operator and a periodic script?  
<details><summary>Answer</summary>
An operator is an event-driven reconciliation loop that converges desired state to actual state and updates status; it naturally handles retries and drift correction rather than running on a timer only.
</details>

3) Why does Zendesk separate `name` and `topicName` in YAML?  
<details><summary>Answer</summary>
Kubernetes resource names have stricter rules and can’t use `.`, while Kafka topic names can. Zendesk encourages dots in topic names, so `topicName` exists for the Kafka name and `name` for the K8s object name.
</details>

4) With RF=3 and min ISR=2, what failure does this configuration tolerate well?  
<details><summary>Answer</summary>
It tolerates one broker going down (or being taken down for maintenance) while still allowing safe writes, because at least 2 replicas can remain in ISR.
</details>

5) Why cap partitions at 9?  
<details><summary>Answer</summary>
The blog states cost control: partitions drive overhead (storage, replication, broker load). Capping prevents “partition explosion” across thousands of topics.
</details>

6) What new operational constraint appears when topic creation is decentralized?  
<details><summary>Answer</summary>
Deployment order: topic-creating services must be deployed before topic-consuming services, especially when bringing up a new cluster.
</details>

7) The blog says teams can enter `1 day` retention. What exact value does it translate to?  
<details><summary>Answer</summary>
**86400000 milliseconds**.
</details>

8) The blog says `1 MB` converts to what exact number of bytes?  
<details><summary>Answer</summary>
**1048576 bytes**.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro (Kafka usage) | Zendesk uses Kafka extensively | 📰 plain English; §2 Context |
| Multiple clusters + “over a thousand topics” | Multiple clusters, over a thousand topics replicated on each cluster | 📰; §2; §6 math; Cheat sheet |
| Old provisioning approach | GitHub repo with a JSON doc; periodic service creates/updates/deletes topics | 📰; §2 Previous architecture; §5 Old provisioning |
| Old workflow pain | Teams coordinate with Kafka admins; PR approve/merge/deploy wait | 📰; §2 Why it broke |
| Image caption: “The old way of provisioning Kafka topics” | Diagram of the old flow | §5 diagram “Old provisioning system” |
| Self service interface exists | Teams define resources in YAML along with code | 📰; §5 Zendesk Self Service |
| Self Service API behavior | On deploy, API creates Kubernetes resources from definitions | 📰; §5 Zendesk Self Service |
| Image caption: “Provisioning topics through Self Service” | Diagram of new self-service | §3 architecture diagram; §4 new flow |
| Need CRD + operator | Implement K8s custom resource + operator to reconcile against Kafka | 📰; §5 KafkaTopic CRD; §5 Operator loop |
| Operator definition | Operator is a simple state machine; triggered by resource changes; converges real system | 📰; §1 Operators prerequisite; §5 Operator reconciliation loop |
| Reconcile workflow steps (1–6) | Deployment triggers update; operator event; create/update; update state; loop | 📰; §4 numbered flow; §4 sequence diagram; §5 loop visualization |
| Image caption: “Lifecycle of the Kubernetes operator” | Diagram of the operator lifecycle | §4 sequence diagram; §5 control-loop diagram |
| Config complexity | Kafka topics have over 30 config options | 📰; §5 Guardrails; Cheat sheet |
| Limiting config surface | Limit options to bare minimum | 📰; §5 Guardrails |
| “Allow 9 values” | Allow 9 different values; only topic name required | 📰; §5 Guardrails; TL;DR |
| Minimal YAML example | YAML with `name` and `attributes.topicName` | 📰; §5 Self Service YAML example |
| Naming mismatch | Need `topicName` because K8s names differ; no dots allowed | 📰; §5 name vs topicName; Cheat sheet |
| TopicName optional case | If topic name is K8s-valid, can omit topicName | 📰; §5 example YAML |
| Defaults and limits (partitions) | Default partitions 2, limit max 9, exemption needed above | 📰; §5 topic config deep dive; §6 scaling; Cheat sheet |
| Defaults and limits (RF) | RF expected 3; can be lower; higher errors due to only 3 brokers | 📰; §5 topic config deep dive; Cheat sheet |
| Defaults and limits (min ISR) | min ISR = RF − 1; with RF=3 want 2 ISR; auto-adjust lower RF | 📰; §1 RF/ISR prerequisite; §5 topic config deep dive; Cheat sheet |
| User-friendly units motivation | Kafka uses bytes/ms; devs want human values | 📰; §5 user-friendly values |
| Unit conversion examples | 1 day → 86400000 ms; 1 MB → 1048576 bytes | 📰; §5 user-friendly values; Self-test Q7/Q8; Cheat sheet |
| Migrating existing topics | Many existing topics from old service; must move definitions to owning repos | 📰; §5 Migration |
| Stub generation | Used existing definitions to generate stubs; still some manual work | 📰; §5 Migration |
| Deployment ordering constraint | Creators must deploy before consumers; harder on new clusters | 📰; §5 Deployment ordering; §8 failures; Interview Q5 |
| Image caption: “The new and improved way of provisioning Kafka topics” | Diagram of new approach | §3 architecture; §4 new flow |
| Closing benefits | Self-service without admin input; defaults; fewer errors; admins focus on improvements | 📰 conclusion; TL;DR; §9 strengths |

## References

- [Provisioning Kafka topics the easy way! How we enabled self service Kafka topic provisioning](https://zendesk.engineering/provisioning-kafka-topics-the-easy-way-3f9c9a5ccfe2)
