# Kafka on Kubernetes: Reloaded for fault tolerance — Explained

> **Source:** [Kafka on Kubernetes: Reloaded for fault tolerance](https://engineering.grab.com/kafka-on-kubernetes) · Grab · 26 Dec 2023
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none (offline) — mentioned by the blog: [Zero trust with Kafka](https://engineering.grab.com/zero-trust-with-kafka)
> **Access notes:** Web/dynamic tools were blocked, so this note was written from the locally cached source text at `/Users/kjana/Downloads/blogs/sources/cache/grab-kafka-on-kubernetes.md`. Images weren’t captured; diagrams were recreated from the text.
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Grab runs a real-time streaming platform called **Coban** on top of **Apache Kafka**. For about two years, they’ve been running Kafka **on Kubernetes** using **Strimzi** (an operator that manages Kafka clusters). They previously wrote a separate security-focused article (“Zero trust with Kafka”). This post is about **fault tolerance**: making the Kafka-on-Kubernetes setup robust enough that if a broker’s node dies unexpectedly, engineers no longer need to intervene.

📄 From the source: Their environment is **AWS**, specifically **EKS** (managed Kubernetes control plane) with **self-managed worker nodes** on **EC2**. Their operational model is intentionally conservative:

- **One Kafka cluster per EKS cluster** (limits blast radius).
- **One full worker node per Kafka broker** (reduces noisy neighbors and simplifies sizing).
- Kafka is reachable from outside the VPC via a **VPC Endpoint Service** (PrivateLink pattern).

📄 From the source: The initial storage choice was **NVMe instance store** (local ephemeral disks attached to the EC2 instance) for maximum I/O. Each broker pod used a **local Persistent Volume (PV)** and **Persistent Volume Claim (PVC)** bound to that instance store disk.

📄 From the source: The network setup used an **NLB** with:

- One **bootstrap** Kubernetes Service (clients connect here first).
- One Kubernetes Service per broker (Kafka clients must be able to directly reach specific brokers for partitions that live there).
- One NLB listener (TCP port) per Service, so clients can address bootstrap or a particular broker.

📄 From the source: They also used **Auto Scaling Groups (ASGs)**, one per **Availability Zone (AZ)**, but not to autoscale Kafka capacity. Instead, ASGs stayed at a fixed size and mainly served to **replace terminated nodes** and facilitate manual node rotations. Strimzi adds **node affinity** so brokers spread across AZs.

📄 From the source: Then they analyze a failure: a worker node (call it **node C**) is terminated and replaced by a fresh node (**node D**). Because each Kafka topic is configured with **a minimum of three replicas**, the data is still available on the other two brokers. In theory, once broker 3 comes back, it should just replicate from the survivors.

📄 From the source: But in practice, the initial design has **three fundamental issues**:

1. **Client disruption**: producers/consumers talking to partitions whose leaders were on the dead broker see connection errors because the broker was not gracefully demoted first.
2. **Load balancer drift**: the NLB target groups for bootstrap and broker 3 still point at the old worker node, so connectivity is broken until humans update target groups.
3. **Storage zombification**: Kubernetes local volumes are statically provisioned. The broker’s PVC remains **Bound** to a PV whose underlying disk no longer exists. Kubernetes won’t automatically switch it to the new node’s disk, so the Kafka pod can’t start without manual PVC deletion.

📄 From the source: Result: the cluster runs degraded (2/3 brokers) until a Coban engineer updates NLB target groups and deletes the zombie PVC so Strimzi recreates it.

📄 From the source: The solution is a set of changes that eliminate the human steps:

- **Graceful shutdown** of Kafka brokers before termination using **AWS Node Termination Handler (NTH)** in **Queue Processor** mode. NTH cordons+drains the node, Kubernetes sends **SIGTERM** (not SIGKILL), and Kafka migrates partition leadership away using Kafka controlled shutdown (`controlled.shutdown.enable`, enabled by default). They set `terminationGracePeriodSeconds: 180` and validated it was enough: **~60 seconds to migrate ~600 partition leaders**.
- **Dynamic NLB configuration** using **AWS Load Balancer Controller (LBC)** with **TargetGroupBinding** custom resources and **IP targets** (`targetType: ip`). The controller watches Service Endpoints and updates NLB target groups to the current pod IPs and ports automatically.
  - This introduces a rollout timing issue: after a rolling update, Kafka can advertise a broker endpoint before the NLB marks that target healthy. They mitigate by tuning target group health checks to **interval 5s** and **healthy threshold 2** (max ~10s to become healthy), and by using a **Pod Readiness Gate** so Strimzi waits for the NLB health check before marking the pod Ready.
- **Persistent storage on EBS** instead of local NVMe. EBS volumes can detach/attach across node replacements. They use the **EBS CSI driver** and a Kubernetes **StorageClass** (gp3) to dynamically provision EBS volumes; Strimzi creates PVCs that trigger EBS volume creation and later re-attachment when the broker reschedules.
  - EBS is slower than NVMe, but they found gp3 performance exceeded historical max needs, benchmarked a test cluster, and added monitors to alert if throughput/IOPS need to be provisioned beyond baseline.
  - EBS volumes are AZ-bound. To ensure a replacement node is in the same AZ, they recommend **one ASG per AZ** (or later, **Karpenter** which can deterministically pick an AZ).

📄 From the source: With these pieces, when a node is retired or rotated:

1. Kafka leaders migrate away (less client disruption).
2. NLB target groups update automatically to the new pod IPs.
3. The EBS volume reattaches to the new node, the broker starts, and it only needs to **catch up the “recent data during downtime”** rather than re-replicating an entire local disk. The blog includes a comparison table: old design sync time is tied to **retention period** (hours), new design is tied to **downtime** (minutes).

📄 From the source: They observed operational improvements:

- EC2 instance retirements require no special action.
- EKS upgrades and worker rotations become simpler, faster, and less error-prone.
- Lower inter-AZ data transfer cost because less data needs to be replicated during recovery.

📄 From the source: They call out remaining challenges: **EBS volume resizing cooldown** (minimum 6 hours, can exceed 24 hours) makes urgent capacity expansions tricky, and Kubernetes PVs can’t be shrunk, risking overprovisioning cost. A mitigation is to scale brokers horizontally when volume resizing is blocked or when storage is only temporarily needed.

📄 From the source: What’s next: NTH can forward events to **webhooks** (for proactive node provisioning or Slack notifications), they’re rolling out **Karpenter** to replace Cluster Autoscaler (faster provisioning, avoids per-AZ ASGs), and they want to explore autoscaling gp3 throughput/IOPS beyond baseline based on monitoring.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Coban | Grab’s real-time streaming platform offering Kafka as a managed/internal service. |
| Apache Kafka | Distributed log/streaming system, here run as a stateful cluster with brokers, partitions, leaders, and replicas. |
| Kafka broker | A server process that stores partitions and serves reads/writes; here, one broker runs in one Kubernetes pod per worker node. |
| Topic | Kafka’s named stream; here configured with replication (≥ 3 replicas). |
| Partition | A shard of a topic; each partition has one leader broker and follower replicas. |
| Partition leader | The broker that handles writes (and typically reads) for a partition; leadership can move during controlled shutdown. |
| Replica | A copy of a partition on another broker; provides durability/fault tolerance. |
| Strimzi | Kubernetes operator that manages Kafka clusters, creating pods, services, and PVCs from custom resources. |
| Operator | Kubernetes control loop pattern that reconciles desired state to actual state (here, Strimzi and AWS LBC). |
| Kubernetes | Container orchestration system; here used to run stateful Kafka pods on EKS worker nodes. |
| EKS | Amazon Elastic Kubernetes Service; managed Kubernetes control plane on AWS. |
| EC2 | AWS virtual machines; here used as Kubernetes worker nodes. |
| Worker node | A Kubernetes node that runs pods; here, one node per Kafka broker. |
| Availability Zone (AZ) | Physically separate zone within a region; EBS volumes and instances are AZ-scoped. |
| Auto Scaling Group (ASG) | AWS group that maintains a desired number of EC2 instances; here used for node replacement/rotation, not capacity autoscaling. |
| ASG lifecycle hook | Mechanism to pause instance termination so a handler can run cleanup/draining actions first. |
| Node affinity | Scheduling constraint; Strimzi uses it so brokers are spread across AZs. |
| NVMe instance store | Fast local disk attached to an EC2 instance, but ephemeral (lost when instance terminates). |
| Persistent Volume (PV) | Kubernetes resource representing storage; in the initial design, a local PV backed by instance store. |
| Persistent Volume Claim (PVC) | A pod’s claim to storage; can get stuck Bound to a PV whose underlying disk is gone. |
| Local volume (Kubernetes) | Storage tied to a specific node; typically statically provisioned, making relocation hard. |
| Static provisioning | Storage created/defined ahead of time and bound to a node; contrasts with dynamic provisioning via a CSI driver. |
| Bound (PVC state) | PVC is attached to a specific PV; Kubernetes won’t automatically rebind it to a new PV unless changed/deleted. |
| Zombie PVC | Informal term used in this note for a PVC that remains Bound but points to storage that no longer exists. |
| NLB | AWS Network Load Balancer (L4); used to expose Kafka listeners over TCP. |
| Listener (NLB) | A TCP port on the NLB that forwards to a target group (bootstrap or a broker). |
| Target group | NLB configuration listing backend targets; initially pointed at a terminated node until updated. |
| targetType: ip | NLB target group mode where backends are IP addresses (here, pod IPs), not instance IDs. |
| Kubernetes Service | Stable virtual endpoint; here used for bootstrap and per-broker access. |
| Endpoints resource | Kubernetes object listing the IPs backing a Service; LBC watches these to update target groups. |
| AWS CNI | AWS VPC CNI plugin for Kubernetes; gives each pod a routable VPC IP, enabling IP targets for NLB. |
| AWS Load Balancer Controller (LBC) | Controller that reconciles Kubernetes resources into AWS load balancer/target group config. |
| TargetGroupBinding | Kubernetes custom resource used by LBC to bind an AWS target group to a Kubernetes Service. |
| Health check interval | How often NLB probes a target; tuned to reduce the window where Kafka advertises an endpoint that isn’t reachable yet. |
| Healthy threshold | How many consecutive successes before NLB marks a target healthy; tuned so readiness converges faster. |
| Pod Readiness Gate | Kubernetes mechanism to delay readiness until an external condition is met (here, NLB target health). |
| AWS Node Termination Handler (NTH) | Pod that watches for AWS termination events and cordons/drains nodes before they die. |
| Queue Processor (NTH mode) | NTH mode that reads events from SQS (fed by ASG hooks and EventBridge), covering more event types than IMDS. |
| Cordon | Mark node unschedulable so new pods don’t land there. |
| Drain | Evict pods from a node (respecting disruption budgets), triggering graceful termination paths. |
| SIGTERM | “Polite” termination signal; Kafka uses it to perform controlled shutdown if configured/time allows. |
| SIGKILL | Immediate kill; bypasses graceful shutdown, causing more client errors and unclean demotion. |
| controlled.shutdown.enable | Kafka setting (default enabled) that moves partition leadership away during shutdown. |
| terminationGracePeriodSeconds | Kubernetes time budget for graceful termination; set to 180s for Kafka pods here. |
| PodDisruptionBudget (PDB) | Constraint limiting simultaneous evictions; used so maintenance events don’t evict too many brokers at once. |
| Cluster Autoscaler | Kubernetes component that increases ASG size when pods are Pending due to insufficient capacity. |
| Pending | Pod state when it can’t be scheduled (e.g., after eviction until a replacement node appears). |
| EBS | AWS Elastic Block Store; network-attached block storage that can detach/attach across instances (within an AZ). |
| gp3 | EBS volume type with configurable baseline throughput/IOPS; chosen here for Kafka persistent volumes. |
| Throughput | Data rate supported by storage; monitored to ensure EBS stays above observed needs. |
| IOPS | I/O operations per second; monitored similarly for EBS. |
| EBS CSI driver | Kubernetes storage integration that provisions and attaches EBS volumes for PVCs. |
| StorageClass | Kubernetes template that defines how dynamic volumes are provisioned (here, EBS gp3 via CSI). |
| volumeBindingMode: WaitForFirstConsumer | StorageClass option delaying volume creation until a pod is scheduled, so the volume is created in the right AZ. |
| PV nodeAffinity | PV constraint tying a volume to nodes in a specific topology (e.g., AZ) so attachment works correctly. |
| claimRef | PV field linking to the PVC that owns it; used to reserve a PV for a specific claim. |
| Snapshot | EBS feature for backups; enabled by moving from ephemeral NVMe to EBS. |
| Karpenter | AWS-native node provisioning system; can spin up instances quickly and choose AZs deterministically. |
| Webhook (NTH) | Optional NTH feature to forward termination events to external systems (e.g., proactive actions, Slack alerts). |

## TL;DR (5 bullets max)

- **Grab fixed “Kafka broker dies → humans intervene”** by combining graceful node draining (NTH), automatic load balancer target updates (LBC), and reattachable storage (EBS CSI).
- **Graceful shutdown matters**: with `terminationGracePeriodSeconds: 180`, they observed **~60s to migrate ~600 partition leaders** before a broker stops.
- **IP targets + readiness gates** make NLB and Kafka rollouts converge: health checks were tuned so new broker endpoints become reachable within **~10s**.
- **EBS trades performance for operability**: slower than NVMe, but enables fast broker restarts after node rotation and supports snapshots and online expansion.
- **Remaining pain is storage lifecycle** (resize cooldown, no shrinking), so horizontal scaling can be a practical pressure valve.

## 1. Prerequisites — concepts you need first

### Kafka partitions, leaders, and replication

**What it is:** A Kafka topic is split into **partitions**. Each partition has exactly one **leader** broker and one or more follower replicas.

**Why it matters here:** When a broker is drained, you want its partition leaders to move elsewhere before it disappears. That’s how you avoid client errors and keep availability high.

**How it works (tiny example):** Suppose topic `ride-events` has partition 17 replicated on three brokers:

- Leader: broker 3
- Followers: broker 1, broker 2

If broker 3 shuts down gracefully, Kafka elects a new leader among in-sync replicas (say broker 1). Clients keep producing/consuming by switching to the new leader endpoint.

### Kubernetes cordon + drain (and why stateful pods need time)

**What it is:** **Cordon** marks a node unschedulable. **Drain** evicts its pods so they terminate gracefully and reschedule elsewhere (subject to disruption constraints).

**Why it matters here:** A raw EC2 termination can kill a Kafka broker instantly. Draining first forces Kubernetes to send **SIGTERM**, giving Kafka time for controlled shutdown.

**How it works (tiny example):** If node C is drained, Kubernetes sends SIGTERM to the broker pod; the pod stays Running during the grace period, finishes leadership migration, then exits.

### PVs, PVCs, and why local volumes “stick”

**What it is:** A **PVC** is a pod’s request for storage. A **PV** is the actual storage resource. “Local PVs” are tied to a specific node’s local disk.

**Why it matters here:** With local NVMe instance store, if the node dies, the physical disk is gone. But the PVC can remain **Bound** to the PV object, and Kubernetes won’t auto-rebind it.

**How it works (tiny example):** PVC `broker-3-data` is Bound to PV `nvme-node-c`. Node C dies. PVC stays Bound, but `nvme-node-c` no longer exists physically, so the pod can’t mount and can’t start.

### NLB target groups and health checks (why “advertised endpoint” can lie)

**What it is:** An NLB forwards traffic to a **target group**. A target becomes usable only after passing health checks.

**Why it matters here:** Kafka can advertise broker endpoints to clients (via bootstrap metadata) before the NLB considers that broker reachable, causing transient connection failures during rollouts.

**How it works (tiny example):** If health checks are every 5s with threshold 2, the worst-case time to become healthy is ~10s. A readiness gate can keep the pod “not ready” until the NLB is healthy.

### Dynamic provisioning via CSI + WaitForFirstConsumer

**What it is:** A CSI driver can dynamically create and attach storage for a PVC. With `WaitForFirstConsumer`, provisioning waits until a pod is scheduled, so the volume is created in the pod’s AZ.

**Why it matters here:** EBS volumes are AZ-scoped. You must provision/attach them in the same AZ as the worker node where the broker pod lands.

**How it works (tiny example):** Pod schedules to `az-a`. The PVC triggers the CSI controller to create an EBS volume in `az-a` and attach it to that node.

### ASG lifecycle hooks + termination events

**What it is:** AWS can emit events for scale-in, manual termination, and maintenance/retirement. ASG lifecycle hooks can pause termination so a handler can do cleanup first.

**Why it matters here:** You need time to drain the node (and thus gracefully stop Kafka). Without a pause, the instance can terminate before controlled shutdown finishes.

**How it works (tiny example):** Scale-in triggers a lifecycle hook → event goes to SQS → NTH drains node → NTH resumes termination.

## 2. The problem

📄 From the source: Grab’s Kafka-on-Kubernetes baseline was intentionally simple: one cluster per EKS cluster, one broker per node, NVMe instance store for performance, and NLB exposure via bootstrap + per-broker services.

### Requirements (explicit and implicit)

📄 From the source:

- **Handle node termination without manual intervention**, even when a Kafka broker disappears unexpectedly.
- **Limit blast radius** (one cluster per EKS cluster).
- **Keep client disruption low** during maintenance and retirements.

🧠 Engineering knowledge: For Kafka in production, this also implies:

- Maintain availability under node churn.
- Avoid long degraded states (2/3 brokers) because that reduces capacity and increases risk if another broker fails.
- Ensure network endpoints always reflect the current broker placements.

### Previous architecture and why it broke

📄 From the source: The failure mode is “node dies → pod reschedules → but networking and storage are still anchored to the dead node”.

- **Networking anchoring:** NLB target groups pointed to old node C.
- **Storage anchoring:** local PV/PVC remained bound to the dead NVMe disk.
- **Leadership anchoring:** without a graceful demotion, leaders vanish abruptly, causing client errors.

### Why the new design is necessary

📄 From the source: Even with replication (min 3 replicas), durability isn’t the hard part. The hard part is making the *platform* behave like a managed service: node terminations should be routine, not an outage ticket.

## 3. The solution at a glance

```mermaid
flowchart TD
  subgraph AWS["AWS Region"]
    subgraph VPC["VPC"]
      subgraph EKS["EKS cluster (one Kafka cluster)"]
        NTH["AWS Node Termination Handler (Queue Processor)"]
        Strimzi["Strimzi operator"]
        LBC["AWS Load Balancer Controller"]
        CA["Kubernetes Cluster Autoscaler"]

        subgraph Nodes["Worker nodes (one broker per node)"]
          B1["Kafka broker 1 pod"]
          B2["Kafka broker 2 pod"]
          B3["Kafka broker 3 pod"]
        end
      end

      NLB["Network Load Balancer (bootstrap + per-broker listeners)"]
      TG["Target groups (targetType: ip)"]
    end

    SQS["SQS queue (termination events)"]
    EB["EventBridge (EC2 events)"]
    ASG["ASGs (one per AZ)"]
    EBS["EBS volumes (gp3)"]
  end

  EB --> SQS
  ASG -->|"lifecycle hook events"| SQS
  SQS --> NTH
  NTH -->|"cordon + drain"| Nodes

  Strimzi -->|"creates pods + PVCs"| Nodes
  Strimzi -->|"uses StorageClass"| EBS

  LBC -->|"watches Service Endpoints"| TG
  TG --> NLB
  NLB -->|"TCP"| B1
  NLB -->|"TCP"| B2
  NLB -->|"TCP"| B3

  CA -->|"adds node when pod Pending"| ASG
  ASG -->|"replaces terminated node"| Nodes
```

In one sentence: **NTH makes node termination graceful, LBC makes load balancer targets follow pods automatically, and EBS CSI makes broker storage survive node rotation**—so a broker can restart and rejoin without humans fixing networking or storage bindings.

## 4. How it works — step by step

### Running example

💭 Assumption / hypothetical: Consider a 3-broker Coban Kafka cluster `coban-prod-01` across three AZs, with topic `ride-events` configured with replication factor 3 and many partitions. Broker 3 currently hosts ~600 partition leaders (matching the blog’s cited scale for migration timing).

### End-to-end flow: AWS retires a node hosting broker 3

📄 From the source + 🧠 engineering knowledge:

1. **AWS emits a retirement/maintenance event** for the EC2 instance backing node C (broker 3’s node).
2. The event flows through **EventBridge** into an **SQS queue** that NTH polls (Queue Processor mode).
3. **NTH cordons and drains node C** via the Kubernetes API.
4. Kubernetes sends **SIGTERM** to broker 3’s pod, respecting `terminationGracePeriodSeconds: 180`.
5. Broker 3 performs Kafka **controlled shutdown**:
   - Partition leaders are migrated to brokers 1 and 2.
   - Clients transparently redirect to new leaders via metadata refresh.
6. Broker 3 pod terminates. Strimzi will later ensure it comes back.
7. **If the eviction leaves no spare node**, broker 3’s replacement pod becomes **Pending**.
8. **Cluster Autoscaler** expands the per-AZ ASG (max size doubled per the blog), creating a new node D.
9. The broker 3 pod schedules onto node D (in the same AZ).
10. **EBS CSI re-attaches the existing EBS volume** for broker 3 from node C to node D.
11. **LBC updates NLB target groups** to the new broker pod’s IP.
12. **Readiness gate waits for NLB health check** to pass before pod becomes Ready and Strimzi proceeds (important during rolling changes).
13. Broker 3 starts and **catches up only recent data produced during the downtime**, then resumes normal replication and leadership duties.

📄 From the source: In their environment, the “Pending” window during retirement events is about **four minutes** end-to-end.

### Sequence diagram: termination → drain → restart

```mermaid
sequenceDiagram
  participant AWS as AWS
  participant EB as EventBridge
  participant SQS as SQS
  participant NTH as NTH (Queue Processor)
  participant K8S as Kubernetes API
  participant K as Kafka broker 3
  participant CA as Cluster Autoscaler
  participant ASG as ASG (same AZ)
  participant CSI as EBS CSI driver
  participant LBC as Load Balancer Controller
  participant NLB as NLB target group

  AWS->>EB: Emit maintenance or retirement event
  EB->>SQS: Deliver event
  NTH->>SQS: Poll messages
  SQS-->>NTH: Return termination event
  NTH->>K8S: Cordon and drain node C
  K8S->>K: Send SIGTERM, start grace period
  K->>K: Controlled shutdown, migrate leaders
  K8S-->>NTH: Node drained
  K8S->>CA: Broker pod Pending due to capacity
  CA->>ASG: Scale up within max size
  ASG-->>K8S: New node D joins cluster
  K8S->>CSI: Attach existing EBS volume to node D
  CSI-->>K8S: Volume attached and mounted
  LBC->>NLB: Update target IP to new pod IP
  NLB-->>LBC: Target healthy
  K8S-->>K: Broker restarts and serves traffic
```

## 5. Deep dive — internals

### 5.1 Initial design (and why local NVMe made recovery brittle)

In simple terms: **local NVMe is fast, but it dies with the node, and Kubernetes won’t automatically “reattach” a local volume to a replacement node.**

```mermaid
flowchart LR
  Client["Kafka clients"] -->|"bootstrap TCP"| NLB["NLB listener: bootstrap"]
  Client -->|"broker 1 TCP"| NLB1["NLB listener: broker 1"]
  Client -->|"broker 2 TCP"| NLB2["NLB listener: broker 2"]
  Client -->|"broker 3 TCP"| NLB3["NLB listener: broker 3"]

  NLB --> TG0["Target group: bootstrap"]
  NLB1 --> TG1["Target group: broker 1"]
  NLB2 --> TG2["Target group: broker 2"]
  NLB3 --> TG3["Target group: broker 3"]

  subgraph K8S["Kubernetes"]
    S0["Service: bootstrap"]
    S1["Service: broker 1"]
    S2["Service: broker 2"]
    S3["Service: broker 3"]
  end

  TG0 -->|"forwards"| S0
  TG1 -->|"forwards"| S1
  TG2 -->|"forwards"| S2
  TG3 -->|"forwards"| S3

  subgraph Nodes["Worker nodes (one per broker)"]
    subgraph NodeA["Node A"]
      P1["Broker 1 pod"]
      V1["NVMe local PV/PVC"]
    end
    subgraph NodeB["Node B"]
      P2["Broker 2 pod"]
      V2["NVMe local PV/PVC"]
    end
    subgraph NodeC["Node C"]
      P3["Broker 3 pod"]
      V3["NVMe local PV/PVC"]
    end
  end

  S1 --> P1
  S2 --> P2
  S3 --> P3
  P1 --- V1
  P2 --- V2
  P3 --- V3
```

📄 From the source: When node C terminates, NVMe disk C disappears. Even though Kafka replication prevents permanent data loss, the platform still breaks operationally because:

- Kafka clients see abrupt disconnects (no controlled shutdown).
- NLB still targets node C (manual reconfiguration required).
- PVC stays Bound to a dead local PV (manual deletion required).

### 5.2 Graceful Kafka shutdown with AWS Node Termination Handler (Queue Processor)

In simple terms: **NTH turns “node is about to die” into “Kubernetes drains it first,” which gives Kafka time to hand off leaders cleanly.**

📄 From the source: NTH captures termination events for:

- ASG scale-in operations
- Manual termination
- AWS maintenance events (e.g., upcoming retirement)

📄 From the source: They chose **Queue Processor** mode over **IMDS** because it can cover a broader range of events.

#### 5.2.1 Architecture (Queue Processor mode)

```mermaid
flowchart TD
  ASG["ASG scale-in"] -->|"lifecycle hook event"| SQS["SQS queue"]
  EC2["Manual termination"] --> EB["EventBridge"]
  Maint["AWS maintenance"] --> EB
  EB --> SQS

  NTH["NTH pod (Queue Processor)"] -->|"poll"| SQS
  NTH -->|"cordon"| K8S["Kubernetes API"]
  NTH -->|"drain"| K8S
  K8S -->|"SIGTERM"| Pod["Kafka pod on node"]
```

#### 5.2.2 Why lifecycle hooks matter (scale-in vs manual termination)

In simple terms: **scale-in can be paused, manual termination often can’t, so you may lose graceful time unless you terminate “through the ASG.”**

📄 From the source: For ASG scale-in, lifecycle hooks pause termination and NTH resumes it after draining. For manual termination, the instance can die immediately. Their workaround is to use the ASG-aware termination command:

- `terminate-instance-in-auto-scaling-group`

🧠 Engineering knowledge: This is an important operational detail. If engineers terminate instances “the normal way,” the graceful pipeline might not have enough wall-clock time to migrate leaders.

#### 5.2.3 Kafka controlled shutdown timing

In simple terms: **Kafka can move leaders away fast, but you must budget time for it.**

📄 From the source:

- They set `terminationGracePeriodSeconds` to **180 seconds**.
- They verified this was enough for their clusters: **~60 seconds for ~600 partition leaders**.

💭 Assumption / hypothetical (quick sanity math): \(600\) leaders in \(60\) seconds is \(10\) leaders per second on that broker, averaged. That’s plausible because leader migration is mostly metadata + network coordination, not a full re-replication of historical data.

### 5.3 Dynamic NLB configuration with AWS Load Balancer Controller

In simple terms: **LBC watches which pod IPs back each Service and rewires NLB target groups to those IPs automatically.**

📄 From the source: LBC uses **TargetGroupBinding** custom resources, one per target group, each binding an AWS target group to a Kubernetes Service. LBC then watches changes to the referenced Services’ **Endpoints**.

#### 5.3.1 TargetGroupBinding reconciliation loop

```mermaid
flowchart LR
  TGB["TargetGroupBinding (CR)"] -->|"references"| Svc["Kubernetes Service"]
  Svc --> EP["Endpoints (pod IPs)"]
  LBC["AWS Load Balancer Controller"] -->|"watches"| EP
  LBC -->|"updates targets + containerPort"| TG["NLB target group"]
  TG -->|"forwards"| Pod["Kafka pod IP"]
```

📄 From the source: They used **IP targets** (`targetType: ip`) because pod IPs are routable in the VPC via **AWS CNI**, and it’s simpler than managing instance targets in this “one pod per node” pattern.

#### 5.3.2 The rollout race: Kafka advertises before NLB is healthy

In simple terms: **Kafka can tell clients “broker endpoint is X” before the load balancer agrees that X is ready.**

📄 From the source: During a Strimzi rolling update, the new broker starts and quickly becomes part of the cluster, so the broker endpoint is advertised through bootstrap. But NLB health checks can lag, making that endpoint temporarily unreachable.

📄 From the source: Mitigations:

- Tune NLB health checks: `HealthCheckIntervalSeconds = 5`, `HealthyThresholdCount = 2` → worst-case **~10 seconds** to mark healthy.
- Use **Pod Readiness Gate** so Strimzi doesn’t move to the next broker until the NLB health check passes for the current one.

#### 5.3.3 Readiness gate flow (rolling update)

```mermaid
sequenceDiagram
  participant Str as Strimzi
  participant K8S as Kubernetes
  participant LBC as LBC
  participant NLB as NLB target group
  participant C as Kafka clients

  Str->>K8S: Terminate old broker pod
  K8S->>K8S: Start new broker pod
  K8S-->>C: Bootstrap metadata includes new broker endpoint
  LBC->>NLB: Update target IP to new pod IP
  NLB-->>LBC: Health check running, not healthy yet
  LBC->>K8S: Hold readiness gate until healthy
  NLB-->>LBC: Target becomes healthy (about 10s max)
  LBC->>K8S: Set readiness gate satisfied
  Str-->>Str: Proceed to next broker
```

### 5.4 Data persistence with EBS (and why it fixes “zombie PVCs”)

In simple terms: **EBS volumes survive node replacement and can be reattached, so the broker pod can restart without deleting PVCs or copying an entire local disk.**

📄 From the source: They replaced NVMe instance store volumes with **EBS**. Trade-off: lower performance, but multiple operational benefits:

- Lower cost per GB vs NVMe instance store.
- Decouples CPU/memory sizing from storage sizing (right-size independently).
- Faster recovery after rotation: only catch up downtime data.
- Online storage expansion.
- Snapshot backups.

📄 From the source: They used **EBS gp3**, validated it exceeded historical max throughput/IOPS, benchmarked a test cluster, and added monitors for future scaling of throughput/IOPS beyond baseline.

#### 5.4.1 How Strimzi + EBS CSI dynamically provisions a broker volume

```mermaid
sequenceDiagram
  participant Str as Strimzi Cluster Operator
  participant K8S as Kubernetes
  participant CSI as EBS CSI Controller
  participant AWS as AWS EBS
  participant Node as Worker node

  Str->>K8S: Create PVC (StorageClass=gp3, size=S)
  Str->>K8S: Create broker pod referencing PVC
  K8S->>K8S: Schedule pod to Node in AZ-A
  K8S->>CSI: PVC claimed, provision volume
  CSI->>AWS: Create EBS volume in AZ-A
  CSI->>AWS: Attach volume to Node
  CSI->>K8S: Create PV with nodeAffinity and claimRef
  K8S-->>Str: PVC Bound, pod can start
```

📄 From the source: Because the StorageClass uses `volumeBindingMode: WaitForFirstConsumer`, the volume is created only after the pod is scheduled, ensuring the EBS volume is created in the correct AZ.

#### 5.4.2 Why “one ASG per AZ” becomes important

In simple terms: **EBS volumes can’t cross AZs, so your replacement node must land in the same AZ as the existing volume.**

📄 From the source: They recommend one ASG per AZ so node replacements occur in the same AZ, enabling re-attachment. Later, they note Karpenter can also deterministically choose an AZ and reduce the need for per-AZ ASGs.

#### 5.4.3 Recovery data volume: NVMe vs EBS design

In simple terms: **the old design re-syncs “everything you ever retained,” the new design re-syncs “what happened while you were down.”**

📄 From the source (Table 1):

| | Initial design (NVMe instance store) | New design (EBS) |
|---|---|---|
| Data to synchronise | All of the data | Recent data produced during brief downtime |
| Primarily a function of | Retention period | Downtime |
| Typical duration | Hours | Minutes |

🧠 Engineering knowledge: This is a subtle but huge operational shift. Even if your replication factor prevents data loss, recovering a fresh empty broker can stress the cluster for hours (network, disk, CPU) as it rebuilds a full replica set. Reusing the existing disk avoids that bulk movement.

### 5.5 Putting it together: seamless broker failover on node rotation

In simple terms: **the system now “self-heals” from node termination by (1) moving leaders away, (2) keeping the load balancer pointed at the right pod IPs, and (3) remounting the same persistent disk.**

```mermaid
flowchart TD
  Term["Node termination event"] --> NTH["NTH drains node"]
  NTH --> Kafka["Kafka controlled shutdown, leaders migrate"]
  Kafka --> ASG["Node replaced or new node added"]
  ASG --> Pod["Broker pod rescheduled"]
  Pod --> CSI["EBS volume reattached"]
  CSI --> Ready["Broker starts and catches up"]
  Pod --> LBC["Service Endpoints change"]
  LBC --> NLB["Target group updated to new pod IP"]
  NLB --> Ready
```

📄 From the source: Outcome in the original “node C → node D” scenario:

1. Clients are redirected because leaders migrated away first.
2. NLB target groups update automatically.
3. EBS volume reattaches, PV/PVC rebinding works, broker starts and catches up only downtime data.

## 6. Scaling & performance math

📄 From the source: The design choices are explicitly about fault tolerance and operability; the only concrete performance numbers provided are timing-related:

- `terminationGracePeriodSeconds = 180s`
- ~60s to migrate ~600 leaders
- NLB health check tuning: interval 5s, threshold 2 → ~10s worst case
- Maintenance event rotation: pod Pending ~4 minutes

### Leader migration budget

📄 From the source: ~60 seconds for ~600 leaders.

💭 Assumption / hypothetical: If you want a safety margin, you might aim for 2× observed time, meaning 120s for 600 leaders. Grab chose 180s, leaving room for variability (cluster load, controller delays, GC pauses, etc.).

### NLB readiness convergence

📄 From the source: With interval 5s and threshold 2, the target becomes healthy within 10 seconds max.

🧠 Engineering knowledge: Without a readiness gate, those ~10 seconds can translate into client-facing errors because bootstrap metadata can be “ahead” of the load balancer. With a readiness gate, rollouts become serialized by real reachability.

### Recovery data movement: why “reuse disk” saves time and money

📄 From the source: NVMe design re-syncs all data (hours); EBS design catches up downtime data (minutes).

💭 Assumption / hypothetical: Suppose:

- Each broker stores 5 TB of retained data.
- Inter-broker replication bandwidth per broker is 200 MB/s sustained.

Then rebuilding 5 TB from scratch is \(5{,}000{,}000\text{ MB} / 200 \approx 25{,}000\text{ s} \approx 6.9\text{ hours}\).

If downtime is 4 minutes and ingestion is 50 MB/s cluster-wide, “new data during downtime” is only \(240\text{ s} \times 50\text{ MB/s} = 12{,}000\text{ MB} \approx 12\text{ GB}\), which could be caught up in minutes. The blog’s “hours vs minutes” table aligns with this order-of-magnitude effect.

### Bottleneck discussion (what actually limits you)

🧠 Engineering knowledge:

- **NVMe approach bottleneck:** network + disk + CPU to rebuild full replicas, plus long degraded time increases risk.
- **EBS approach bottleneck:** EBS throughput/IOPS during steady state (and during catch-up), plus attach/detach latencies and AZ constraints.

📄 From the source: Grab mitigates the EBS risk by (a) choosing gp3, (b) benchmarking, and (c) monitoring throughput/IOPS to provision above baseline if needed.

## 7. Design decisions & alternatives

### Decision table (what they chose and why)

| Decision | Chosen | Why (per blog + engineering tradeoffs) | Key downside |
|---|---|---|---|
| Termination handling | NTH (Queue Processor) | Covers more termination events, enables cordon+drain and SIGTERM for Kafka | Still misses truly sudden hardware failures |
| Load balancer wiring | LBC + TargetGroupBinding + IP targets | Automatically updates target groups to pod IPs; simpler with AWS CNI | Requires careful rollout timing |
| Rollout correctness | Pod Readiness Gate + tuned health checks | Prevents Kafka advertising endpoints that aren’t reachable yet | Adds coupling to LB health checks |
| Storage | EBS gp3 + CSI | Reattachable, snapshots, online expansion, faster post-rotation resync | Lower performance than NVMe, AZ-bound, resize cooldown |
| Capacity on drain | Cluster Autoscaler with doubled ASG max | Ensures new nodes appear when pods Pending | Pending window still minutes |

### Alternatives worth considering

🧠 Engineering knowledge (alternatives, with brief tradeoffs):

- **Managed Kafka (MSK)**: offloads broker ops but changes control and integration model; may not match Coban’s multi-tenant/product constraints.
- **Keep NVMe, fix local volumes**: you can build complex automation around local PV cleanup and LB rewiring, but it’s fragile because the physical device still disappears.
- **EBS io2 or RAIDed EBS**: higher predictable performance at higher cost; useful for very write-heavy Kafka.
- **Instance targets instead of IP targets**: possible with LBC, but less direct for “pod per node” when pod IPs are first-class.
- **Karpenter instead of Cluster Autoscaler**: the blog itself is moving this way for faster provisioning and AZ determinism.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Sudden hardware failure (no prior event) | Broker down, client errors, node NotReady | No graceful leader migration, clients see disconnects | Kafka leader election + client retries, pod reschedules | Accept residual risk, add client retry/backoff, consider faster failure detection |
| NTH can’t read SQS | SQS metrics, NTH logs, draining not happening | Node terminates without drain | Fix SQS/NTH, fallback to manual drain | Redundant IAM, alerts on queue lag, deploy NTH HA if supported |
| Manual EC2 termination done outside ASG-aware path | Spike in client errors during termination | Less time for controlled shutdown | Use ASG-aware termination command | Operational runbooks + guardrails |
| LBC not updating target groups | Target health stays stale, connectivity broken | Clients can’t reach brokers via NLB | Restart controller, reconcile TargetGroupBindings | Controller health alerts, least-privilege IAM, canary checks |
| Readiness gate misconfigured | Rollouts proceed too fast, endpoint blackholes | Short client failures during rolling updates | Roll back config, fix gate condition | Test in staging, enforce gates in Strimzi templates |
| EBS volume fails to attach | CSI errors, pod stuck ContainerCreating | Broker can’t start | Retry attach, AWS support, move workload | Monitor attach latency/errors, quotas, well-sized nodes |
| Replacement node lands in wrong AZ | Attachment fails (AZ mismatch) | Broker can’t mount its volume | Reschedule to correct AZ, adjust node groups | One ASG per AZ or Karpenter with AZ constraints |
| EBS resize needed urgently but cooldown blocks | Disk usage alerts | Risk of running out of disk | Add brokers, overprovision new size | Storage forecasting, safety margins, tiered retention policies |

## 9. Critical evaluation

**Strengths**

- **Composes existing AWS+Kubernetes primitives** into a robust system: drain before death, reconcile LB targets, reattach volumes.
- **Targets the real operational pain**: not “do we lose data,” but “do humans need to click things at 3am.”
- **Turns recovery from “rebuild everything” to “catch up delta.”**

**Weaknesses / hidden assumptions**

- **Residual client disruption remains** for truly sudden failures not captured by NTH events (blog explicitly notes this).
- **Kafka on EBS performance risk** is workload-dependent. “Historical max” may not match future spikes (e.g., sudden high fan-in, compaction bursts, retention changes).
- **Coupling to NLB health checks**: readiness gates improve correctness but create additional moving parts.

**Potential improvements (consistent with blog direction)**

- Use NTH webhooks to trigger proactive capacity actions (spin a node before eviction completes).
- Migrate from Cluster Autoscaler to Karpenter for faster node provisioning and better topology control.
- Consider automated gp3 throughput/IOPS scaling (they explicitly want to explore this).

## 10. Interview angle (Staff / Principal)

### How to present this design succinctly

Frame it as: **“We made a stateful distributed system survive infra churn without humans by aligning three control loops: termination handling, network endpoint reconciliation, and storage reattachment.”**

### Follow-up questions (with model answers)

1) **Why isn’t replication factor 3 enough by itself?**
<details><summary>Answer</summary>
Replication prevents data loss, but the platform can still be unavailable or degraded if a broker can’t restart (zombie PVC) or clients can’t reach it (stale NLB targets). Operability requires networking and storage to follow the pod, not the dead node.
</details>

2) **What’s the critical difference between NVMe local PVs and EBS CSI volumes for recovery?**
<details><summary>Answer</summary>
Local NVMe disappears with the node, so a rescheduled broker starts “empty” and must rebuild full replicas, and PVC binding can get stuck. EBS volumes persist and can be reattached, so the broker restarts with its previous state and only catches up the delta during downtime.
</details>

3) **Why did they tune NLB health checks and add a readiness gate?**
<details><summary>Answer</summary>
Kafka can advertise broker endpoints as soon as the broker joins the cluster, but the NLB may still consider the new target unhealthy. The readiness gate forces the rollout to wait until the endpoint is actually reachable, preventing transient blackholes.
</details>

4) **What failures does NTH not solve?**
<details><summary>Answer</summary>
NTH reacts to known termination events (scale-in, manual termination events, maintenance). It does not prevent client errors for sudden, unannounced hardware failures where the node disappears without a drain.
</details>

5) **What’s the hardest operational problem after switching to EBS?**
<details><summary>Answer</summary>
Volume lifecycle: urgent resizing is constrained by cooldown periods, and shrinking PVs is unsupported. That can lead to temporary or long-lived overprovisioning, pushing you toward horizontal scaling as a pressure valve.
</details>

6) **How would you decide between Cluster Autoscaler and Karpenter here?**
<details><summary>Answer</summary>
Cluster Autoscaler is ASG-centric and can be slower; Karpenter can provision faster and can honor topology constraints (like choosing an AZ that matches an EBS volume). If faster recovery and AZ determinism matter, Karpenter is a strong fit.
</details>

### Common mistakes

- Treating the problem as “data loss” only and ignoring **endpoint correctness** (load balancer drift) and **storage binding semantics** (PVC stuck Bound).
- Assuming “Kubernetes will just fix it” for stateful workloads without explicitly designing for node loss.
- Not budgeting enough graceful time for controlled shutdown (or terminating instances in a way that bypasses lifecycle hooks).

## 11. Key insights & reusable patterns

- **Align control loops:** termination events → drain → graceful app shutdown, plus separate reconciliation loops for network endpoints and storage attachments.
- **Prefer “reattach state” over “rebuild state”** when recovery time and cluster stress matter.
- **Make readiness reflect real reachability**, not just “process started.”
- **Topology constraints are part of storage design** (AZ-bound volumes force scheduling decisions).

## 12. Common misconceptions

- “Kafka replication means broker loss is trivial.” It’s not trivial operationally if the broker can’t restart or clients can’t route correctly.
- “A Service gives a stable endpoint, so load balancers don’t need special handling.” With external L4 load balancers and per-broker listeners, you must ensure target groups track the right pod IPs.
- “Local PVs are persistent.” They’re persistent only as long as the node and its disk exist.

## 13. Revision cheat sheet

- **Old failure:** node dies → SIGKILL-like behavior → clients error, NLB targets stale, PVC bound to dead local PV.
- **Fix 1 (shutdown):** NTH (Queue Processor) cordon+drain → SIGTERM → Kafka controlled shutdown.
- **Fix 2 (network):** LBC + TargetGroupBinding watches Endpoints → updates NLB targets to pod IPs.
- **Fix 3 (storage):** EBS gp3 + CSI + WaitForFirstConsumer → volumes persist and reattach in same AZ.
- **Rollout correctness:** readiness gate + tuned health checks prevents advertised-but-unreachable endpoints.
- **Key numbers:** 180s grace, ~60s for ~600 leader migrations, ~10s NLB healthy, ~4 min Pending on retirement events.

## 14. Self-test questions

1) Why can a PVC remain Bound even when the underlying local disk is gone?
<details><summary>Answer</summary>
Because the PV/PVC binding is a Kubernetes control-plane association. For local volumes (static provisioning), Kubernetes does not automatically rebind the PVC to a different PV just because the original node/disk disappeared.
</details>

2) What makes Kafka controlled shutdown “transparent” to clients in this design?
<details><summary>Answer</summary>
During SIGTERM, Kafka migrates partition leadership away. Clients that refresh metadata learn the new leaders and continue producing/consuming without manual intervention, assuming sufficient time is available before termination.
</details>

3) Why does `targetType: ip` simplify NLB target management for Kafka on EKS with AWS CNI?
<details><summary>Answer</summary>
With AWS CNI, pods get VPC-routable IPs. LBC can register those IPs directly in target groups, so targets naturally follow pod rescheduling without mapping instance IDs.
</details>

4) What’s the “rollout race” between Kafka and NLB, and how is it mitigated?
<details><summary>Answer</summary>
Kafka may advertise a broker endpoint immediately after the broker starts, but NLB may not mark the target healthy yet. Tuning health checks reduces delay, and a Pod Readiness Gate ensures the pod isn’t marked Ready until NLB health checks pass.
</details>

5) Why does `WaitForFirstConsumer` matter specifically for EBS?
<details><summary>Answer</summary>
EBS volumes are AZ-scoped. Delaying provisioning until a pod is scheduled ensures the volume is created in the same AZ as the node that will attach it.
</details>

6) Why can recovery time be “hours” with NVMe but “minutes” with EBS in this story?
<details><summary>Answer</summary>
With NVMe, the disk is lost, so a broker restarts empty and must replicate an entire retained dataset (tied to retention). With EBS, the disk persists, so the broker restarts with existing data and only catches up writes during downtime.
</details>

7) What operational constraints make EBS volume sizing tricky?
<details><summary>Answer</summary>
EBS has a cooldown between consecutive resize operations, and Kubernetes does not support shrinking PVs. That forces more conservative sizing or horizontal scaling when urgent capacity is needed.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Kafka on Kubernetes, reloaded for fault tolerance | Title, TL;DR |
| Intro | Coban runs Kafka on K8s with Strimzi for ~2 years, previous “Zero trust with Kafka” | 📰, Related sources used |
| Problem statement (environment) | AWS, EKS, EC2 workers, one Kafka cluster per EKS, one node per broker | 📰, §2 |
| Storage (initial) | NVMe instance store, PV/PVC via local volumes | 📰, §5.1, Keywords |
| Network (initial) | Bootstrap service + per-broker services, NLB listeners/ports, per-broker targeting requirement | 📰, §5.1 diagram, Keywords |
| ASGs | ASG per AZ, fixed size for replacement/rotation, Strimzi node affinity | 📰, §2, Keywords |
| Fig. 1 | Logical view of initial design (3 brokers, services, PV/PVC, ASG) | §5.1 recreated diagram |
| Node termination scenario | Node C terminated, replaced by node D, broker pod reschedules | 📰, §4 running flow |
| Replication prevents data loss | min three replicas, data can be copied back once broker restarts | 📰, §2, Prereq Kafka replication |
| Issue 1 | Clients see connection errors because broker not gracefully demoted | 📰, §2, §5.2 |
| Issue 2 | NLB target groups still point to old node, manual reconfig needed | 📰, §2, §5.3 |
| Issue 3 | PVC stuck Bound due to static local provisioning, pod can’t start | 📰, §2, §5.1, Prereq PV/PVC |
| Degraded operation | Cluster runs 2/3 brokers until engineer intervenes | 📰, §2 |
| Graceful shutdown solution | Use NTH to cordon/drain and send SIGTERM instead of SIGKILL | 📰, §5.2 |
| Events captured | ASG scale-in, manual termination, AWS maintenance events | §5.2 |
| NTH modes | IMDS vs Queue Processor, chose Queue Processor | §5.2 |
| Fig. 3 | Queue Processor architecture with lifecycle hooks, SQS, EventBridge | §5.2.1 diagram |
| Controlled shutdown | `controlled.shutdown.enable` (default), migrate leaders | 📰, §5.2.3 |
| Grace period | `terminationGracePeriodSeconds = 180`, validated sufficient | 📰, §5.2.3 |
| Migration timing number | ~60 seconds for ~600 partition leaders | 📰, TL;DR, §5.2.3, §6 |
| Manual termination caveat | Must use ASG-aware termination command to benefit from hook | §5.2.2 |
| Maintenance events workflow | Drain early, then autoscale to place pod, Pending ~4 minutes | 📰, §4, §6 |
| PDB behavior | Scheduler honors PDB, not evict more than one broker at a time | 📰, Keywords, §8 |
| Dynamic NLB solution | Use LBC to manage target groups via TargetGroupBinding CRs | 📰, §5.3 |
| Fig. 4 | LBC architecture: watches endpoints, updates target groups | §5.3.1 diagram |
| IP targets rationale | Use `targetType: ip` and AWS CNI routable pod IPs | §5.3.1 |
| Rollout too fast issue | Strimzi rolling update faster than NLB health check | §5.3.2 |
| Health check tuning numbers | Interval 5, threshold 2, max 10 seconds | 📰, TL;DR, §5.3.2, §6 |
| Readiness gate | LBC readiness gate makes Strimzi wait for health check | §5.3.3 diagram, Keywords |
| Fig. 5 | Rolling deployment steps with readiness gate | §5.3.3 sequence diagram |
| EBS adoption | Switch to EBS to avoid residual PV/PVC issue, trade lower perf | 📰, §5.4 |
| EBS benefits list | Cost per GB, decouple sizing, faster resync, online expansion, snapshots | 📰, §5.4 |
| gp3 validation | Historical monitoring shows gp3 above max, benchmarked, new monitors | 📰, §5.4, §6 |
| Instance type change | Move from storage-optimized to general/memory optimized | 📰, §5.4 |
| CSI driver and StorageClass | Install EBS CSI, create StorageClass for gp3, Strimzi uses it | 📰, §5.4, Keywords |
| Fig. 6 | Strimzi creates PVC, WaitForFirstConsumer, CSI provisions and attaches | §5.4.1 diagram |
| WaitForFirstConsumer | Volume not provisioned until pod claims PVC | §5.4.1, Prereqs |
| AZ constraint | EBS attach only in same AZ, so prefer one ASG per AZ | §5.4.2, Keywords |
| Resync comparison table | Old: all data/hours; new: recent data/minutes | §5.4.3 table, §6 |
| Outcome section | Revisit scenario, now seamless failover with 3 improvements | 📰, §5.5 |
| Operational improvements list | Simpler, faster, more cost-efficient rotations | 📰, §5.5, §9 |
| Zookeeper/Cruise Control note | Omitted in diagrams, but also benefits from graceful stop and EBS | 📰, §9 (implicit scope note) |
| Challenges section | EBS resize cooldown 6h–24h+, PV cannot shrink | 📰, §8, §9 |
| Mitigation for sizing | Scale horizontally to add storage when cooldown blocks or temporary needs | 📰, §8 |
| What’s next: webhooks | NTH can forward events to webhooks for proactive actions | 📰, §9 |
| What’s next: Slack | Webhooks could send Slack notifications | 📰, Keywords, §9 |
| What’s next: Karpenter | Rolling out Karpenter to replace Cluster Autoscaler, faster and AZ-deterministic | 📰, Keywords, §9, §7 |
| What’s next: autoscale gp3 | Explore autoscaling throughput/IOPS based on metrics | 📰, §9 |
| References (K8s dynamic provisioning) | Links to Kubernetes docs | References |
| References (EBS optimizing) | Links to AWS re:Post troubleshooting | References |

## References

- Grab Engineering — [Kafka on Kubernetes: Reloaded for fault tolerance](https://engineering.grab.com/kafka-on-kubernetes)
- Grab Engineering — [Zero trust with Kafka](https://engineering.grab.com/zero-trust-with-kafka)
- Kubernetes Docs — [Dynamic Volume Provisioning](https://kubernetes.io/docs/concepts/storage/dynamic-provisioning/)
- AWS Docs — [AWS Node Termination Handler](https://github.com/aws/aws-node-termination-handler)
- AWS Docs — [AWS Load Balancer Controller](https://kubernetes-sigs.github.io/aws-load-balancer-controller/)
- AWS Docs — [Amazon EBS CSI driver](https://github.com/kubernetes-sigs/aws-ebs-csi-driver)
- AWS Docs — [Karpenter](https://karpenter.sh/)
- AWS re:Post — [Troubleshoot EBS volume stuck in Optimizing state during modification](https://repost.aws/knowledge-center/ebs-stuck-optimizing-state)
