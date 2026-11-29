# Scaling Infrastructure for Millions (Parts 1–2) — Explained

> **Source:** [Scaling Infrastructure for Millions: From Challenges to Triumphs (Part 1)](https://blog.hotstar.com/scaling-infrastructure-for-millions-from-challenges-to-triumphs-part-1-6099141a99ef) · [Scaling Infrastructure for Millions: Datacenter Abstraction (Part 2)](https://blog.hotstar.com/scaling-infrastructure-for-millions-datacenter-abstraction-part-2-42b04ef5ed6a) · Disney+ Hotstar · 2024-10-09 & 2025-06-17
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none (local cached copies only)
> **Access notes:** Source text was provided locally (Part 1 via Freedium mirror, Part 2 copied from Medium). Images were not captured, so diagrams are recreated from the text. Part 2 explicitly says more articles are coming, but their URLs were not provided in the saved text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

### 📰 Part 1 — From limits to targeted fixes

📄 From the source: Disney+ Hotstar serves video streaming (including live sports) at huge scale in India. Before ODI World Cup 2023, they hit ~25M concurrent streams, served on two Kubernetes clusters. For Asia Cup and World Cup 2023, they launched “Free on Mobile”, expected to drive much higher traffic; their modeling suggested they should be ready for “near 50M” concurrent streams. They also needed to support this on their newer “X architecture”, which hadn’t been proven at this scale.

📄 From the source: Their client apps (mobile, web, connected TVs) send requests to an **external API gateway** implemented with their CDNs. The CDN layer runs security checks and routing rules, then forwards requests to an **internal API gateway** fronted by **Application Load Balancers (ALBs)**. The internal gateway routes to backend services, which talk to databases.

📄 From the source: A key bottleneck was the external gateway/CDN layer. CDN edge nodes are optimized for cache hits, but at “millions of requests per second” acting as an API gateway, they do heavier work (security, rate controls, request unpacking). That stressed compute and capped throughput. It was hard to even estimate required peak throughput because the new architecture changed traffic patterns and they had no baseline.

📄 From the source: They used recent months of data to build user-journey-level traffic distributions during live streams, mapped those journeys to underlying API calls, and identified their top 10 APIs by throughput. The numbers were a “show-stopper”; scaling CDNs for that volume wasn’t cost- or time-effective.

📄 From the source: The first breakthrough was **segregation**. They bucketed APIs into **cacheable** vs **non-cacheable**. Live-stream features like scorecards, concurrency, and key moments are highly cacheable. Serving cacheable paths with “leaner but optimal” security and rate controls reduces edge compute load and increases throughput.

📄 From the source: Operationally, they created a new CDN domain with optimized security/config rules for cacheable paths. This isolated cacheable traffic and reduced blast radius from misconfigurations. They worked across teams to migrate cacheable API calls to the new domain.

📄 From the source: They also found their network load for live streaming was beyond what CDN providers could handle. Their top priority became: “The video must play.” They reduced peak network bandwidth by adjusting refresh rates for various features (scorecards, watch-more, live feeds, key moments). They also optimized routing and security configurations because complex CDN rule sets can spike compute utilization.

📄 From the source: Next they “spread and scale” by examining infra component limits inside their cloud environment: VPCs, NAT Gateways, Kubernetes clusters, and nodes.

📄 From the source: **NAT Gateways** became a bottleneck. They gathered NAT metrics (throughput, active connections, packet transfers) across VPCs. One cluster was already using 50% of NAT throughput capacity at only 1/10 of peak load. With VPC flow logs on NAT ENIs, they found several services generating significant external traffic.

📄 From the source: Their fix: “When it is not possible to scale up, scale out.” Instead of one NAT Gateway per AZ, they provisioned NAT Gateways per subnet (more parallel egress capacity) and migrated some services to other clusters to rebalance. This alleviated pressure on the stressed NAT Gateways.

📄 From the source: They then looked at **Kubernetes worker node network throughput**. Load tests showed some services using ~8–9 Gbps. The internal API gateway (their fronting ingress controller) was a major contributor. Nodes running multiple gateway pods were especially hot.

📄 From the source: Their fix: deploy high-throughput nodes (≥10 Gbps) and apply **topology spread constraints** so each node runs only a single gateway pod. That kept throughput per node at ~2–3 Gbps even at peak.

📄 From the source: After network bandwidth work, they benchmarked Kubernetes cluster limits. They had two self-managed clusters but they were hitting infra limits and couldn’t scale for 50M concurrency.

📄 From the source: They migrated to **Amazon EKS** (managed control plane) so AWS runs the control plane and they focus on the data plane. They benchmarked EKS for scheduling, API server limits, and control plane scaling—especially under API server spikes from scaling activity.

📄 From the source: Key EKS benchmark takeaways:
- The API server, controller manager, and scheduler stayed operational during load tests.
- When scaling beyond ~400 nodes “simultaneously”, they saw API server errors (no downtime), but retries delayed scheduling pods/nodes during scale-up.

📄 From the source: They tuned scaling to avoid throttling by limiting provisioning to step sizes of ~100–300 nodes per step and automating the process to reduce human error.

📄 From the source: They then hit a real production incident: **IP shortage** blocked scaling beyond ~350 nodes (they needed 400+). They used three private subnets (multi-AZ), each with a **/20 CIDR** (~4,090 IPs), giving ~12.3K IPs. But EKS IP management is more complex. The **AWS VPC CNI** plugin allocates pod IPs, and settings like `MINIMUM_IP_TARGET` and `WARM_IP_TARGET` can cause over-reservation.

📄 From the source: Their `MINIMUM_IP_TARGET` was 35 and `WARM_IP_TARGET` was 10, so each node “reserved” ~35+ IPs even if not used. That limited them to about \(12.3k / 35 \approx 350\) nodes. They added new subnets with larger /19 CIDR blocks to raise available IPs to ~48K, and updated guidelines to use /18 for future clusters. They also tuned CNI settings down to `MINIMUM_IP_TARGET=20` and `WARM_IP_TARGET=5`, reducing IP waste (previously 40–50% waste) and maintaining ~40% IP utilization during World Cup while scaling efficiently.

📄 From the source: Another limitation appeared during a large load test: one service had traffic “fluctuations” across pods even though pods were healthy. The service had >1000 pods. Root cause: the legacy **Kubernetes Endpoints** object truncates at >1000 endpoints and sets annotation `endpoints.kubernetes.io/over-capacity: truncated`. Load balancers relying on that legacy API would only route to 1000 endpoints. **EndpointSlices** fix this, but their API gateway didn’t support EndpointSlice-based discovery, so they couldn’t adopt it. Their mitigation was **vertical scaling**: identify services that would exceed 1000 pods and increase pod size to cap replica count under 1000.

📄 From the source: Recap lessons: isolate workloads, add “graceful degradation levers”, scale horizontally and vertically, distribute across space/time, and tune system configs. They also teased future articles about technical choices and the “mammoth task” of creating 10+ EKS clusters and migrating 200+ services.

### 📰 Part 2 — Datacenter abstraction (multi-cluster without per-service load balancers)

📄 From the source: Part 2 revisits their earlier landscape: two self-managed Kubernetes clusters running ~800 services. High-priority services ran on both clusters. Each service had its own AWS load balancer. They used NodePort-based Kubernetes Services: the load balancer targeted worker nodes, then sent traffic to a NodePort; if the target pod wasn’t on that node, `kube-proxy` forwarded traffic to the right node. Service-to-service calls followed the same path.

📄 From the source: They concluded they could not scale this design to 50M+ concurrency. Key limitations:
- **NodePort range exhaustion**: NodePorts are from a fixed range (typically 30000–32767). With many services, they hit port limits.
- **Old Kubernetes / old hardware**: Their clusters ran Kubernetes v1.17 (unsupported). They couldn’t use newer AWS instance types (c6i, c5i, Graviton) in their KOPS clusters because the version lacked support for newer instance families.
- **IP exhaustion**: With 800+ microservices, each consuming IPs across Pods, Services, and LoadBalancers, they approached VPC/subnet CIDR exhaustion.
- **Operational overhead**: Before big tournaments they ran an org-wide campaign to collect per-service load balancer pre-warming requirements.
- **Cost**: Traditional Cluster Autoscaler would be slower to consolidate nodes at this scale, wasting resources; Karpenter would be more efficient, but legacy clusters couldn’t run modern controllers like Karpenter.

📄 From the source: Their answer was **Datacenter (DC) Abstraction**: a higher-level abstraction that logically groups multiple Kubernetes clusters in a region so they function as one compute unit. Instead of app teams thinking in clusters, they get one logical namespace per “data center”. A service is deployed into one chosen cluster, and platform routing/proxy layers route traffic to it transparently. This centralizes traffic management, platform services (auth, rate limiting, service discovery), observability, and reduces app coupling to cluster details.

📄 From the source: A key enabler is a **central proxy layer**: an internal API gateway built on **Envoy**. Instead of pre-warming 200+ separate service load balancers, they scale one fleet of Envoy gateways that route to the right backend service. The gateway layer runs on every cluster as a unified control layer (auth, rate limiting, load shedding).

📄 From the source: They also standardized service endpoints: each service has three endpoint classes: intra-DC, inter-DC, and external:
- Intra-DC: `<service-name>.internal.<internal-domain>`
- Inter-DC: `<service-name>.internal.<dc>.<internal-domain>` (note: the source contains a typo “Intre-DC”)
- External: `<service-name>.<public-domain>`
This makes routing predictable and allows moving services between clusters without breaking connectivity.

📄 From the source: They reduced manifest sprawl by introducing “one manifest to rule them all”: a single base manifest usable across environments/DCs with overrides only when needed (e.g., CPU/memory). They also abstracted infra specifics like endpoint definitions and ALB settings into the platform.

📄 From the source: They eliminated NodePort limitations by moving from NodePort-based Services to **ClusterIP** and using the latest **AWS ALB controller** to connect “directly to Pod IPs”, avoiding NodePort. (In AWS terms this is typically ALB “IP target” mode.)

📄 From the source: Migration required careful placement: services have different compute/memory/network needs. They collected service requirements and avoided co-locating multiple heavy stacks (example: Ads and Personalisation couldn’t be in the same cluster). They limited each cluster to one “P0 stack” for isolation. Outcome: six EKS clusters in production.

📄 From the source: Reported outcomes:
- Migrated 200+ services from legacy clusters to new DC clusters.
- Standardized endpoints across DCs; cloud engineering can switch a service’s proxy/cluster without developer intervention.
- Replaced individual service load balancers with a centralized API gateway.
- Faster recovery: move apps to new clusters without changing endpoints.
- Scaled infrastructure to 61M+ concurrent users.
- More articles coming about their internal platform.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Disney+ Hotstar | An OTT/live-streaming platform that must handle massive spikes during sports events. |
| Concurrency (concurrent streams) | Number of users simultaneously streaming video; used as a scale target (~25M → 50M → 59M/61M). |
| CDN as external API gateway | Using CDN edge/mid-gress nodes to proxy API requests, enforce security, and run routing rules (not just caching static content). |
| Cacheable API | An API whose responses can be cached (e.g., scorecard), enabling offload from origin/gateway compute and bandwidth. |
| Non-cacheable API | An API requiring dynamic origin processing; can’t be served from cache, so it’s more expensive per request. |
| RPS/RPM | Requests per second / per minute; used to reason about gateway capacity during live events. |
| VPC (Virtual Private Cloud) | AWS network boundary providing IP space (CIDRs), routing, and isolation for clusters. |
| Subnet | A slice of VPC IP space (CIDR) typically per AZ; consumes IPs for nodes/pods. |
| CIDR block (/20, /19, /18) | Size of an IP range; smaller prefix number ⇒ more IPs (e.g., /20 ≈ 4096 addresses). |
| NAT Gateway | AWS-managed network device for outbound internet access from private subnets; has throughput/connection limits. |
| ENI (Elastic Network Interface) | AWS network interface attached to NAT or EC2 nodes; used for flow logs and IP assignment. |
| VPC Flow Logs | Logs of IP traffic metadata; used to identify which services generate large egress via NAT. |
| Kubernetes control plane | Cluster brain (API server, scheduler, controllers) that must remain stable under scaling bursts. |
| Self-managed Kubernetes | You run/upgrade control plane yourself (e.g., KOPS); more operational load and upgrade risk. |
| Amazon EKS | AWS-managed Kubernetes control plane; Hotstar migrated to it for reliability and scaling headroom. |
| KOPS | A tool to run self-managed Kubernetes on AWS; used in their legacy setup. |
| Kubernetes Service `LoadBalancer` | Service type that provisions an external LB per service (often expensive/operationally heavy at scale). |
| Kubernetes Service `NodePort` | Service type that exposes a fixed port on every node (default range 30000–32767). |
| NodePort range exhaustion | Running out of NodePort numbers due to many services/ports; a hard cap per cluster. |
| `kube-proxy` | Component that programs rules to route Service traffic to Pods, even if the Pod is on a different node. |
| Kubernetes Service `ClusterIP` | Service type that’s only reachable inside the cluster; can be paired with ingress/LB that targets Pods/IPs. |
| AWS ALB Controller | Kubernetes controller that provisions/configures ALBs for Ingress/Service and can target IPs (pods) directly. |
| Target type `ip` | LB mode where targets are IPs (e.g., pod IPs) instead of node instances, enabling “direct-to-pod” routing. |
| AWS VPC CNI | EKS networking plugin that assigns VPC-routable IPs to Pods; can over-reserve IPs on nodes. |
| `MINIMUM_IP_TARGET` | VPC CNI setting for how many pod IPs a node tries to keep allocated; high values waste IPs. |
| `WARM_IP_TARGET` | VPC CNI setting for extra “ready” IPs per node to speed up pod scheduling; also increases reservation. |
| IP (CIDR) exhaustion | Running out of assignable IPs in subnets/VPC due to nodes + pod IPs + reservations + other consumers. |
| Kubernetes Endpoints object | Legacy API listing pod IP:port endpoints for a Service; truncates when too large (>1000). |
| EndpointSlice | Newer Kubernetes API that shards endpoints across multiple objects to avoid Endpoints scaling limits. |
| Topology spread constraints | Scheduling rule to spread pods across nodes/AZs to avoid hotspots (used for gateway pods). |
| Datacenter (DC) abstraction | Hotstar’s logical layer grouping multiple clusters into one unit with stable namespaces/endpoints. |
| Envoy | L7 proxy used as the basis for Hotstar’s internal API gateway/central proxy fleet. |
| Internal API gateway (central proxy) | Shared proxy layer that does routing + auth/rate limiting/load shedding, replacing per-service LBs. |
| Load shedding | Deliberately rejecting/degrading low-priority work to protect critical paths (e.g., “video must play”). |
| Pre-warming load balancers | Operationally increasing LB capacity before an event to avoid cold-start throttling and scale lag. |
| Cluster Autoscaler | Kubernetes autoscaler that scales node groups; can be slower to consolidate at massive scale. |
| Karpenter | Newer autoscaler that provisions right-sized nodes quickly and consolidates more aggressively, improving cost. |
| P0 stack | “Priority 0” workload group; they limit one per cluster for isolation during peak events. |

## TL;DR (5 bullets max)

- **They hit hard, non-negotiable limits** (CDN compute, NAT throughput, node bandwidth, API server scaling bursts, IP space, NodePort range, Endpoints >1000) while targeting 50M+ concurrency.
- **They unlocked headroom by isolating and simplifying hot paths** (cacheable API domain, refresh-rate tuning, topology spread, stepwise pre-scale).
- **They moved from self-managed KOPS clusters to EKS** and tuned AWS VPC CNI IP allocation to avoid subnet/VPC IP exhaustion.
- **They replaced “one load balancer per service” with a centralized Envoy gateway** and introduced **Datacenter Abstraction**: multiple clusters operate like one logical unit with standardized endpoints.
- **Results reported**: ~59M concurrent streams (Part 1 context) and 61M+ concurrency after the DC work (Part 2).

## 1. Prerequisites — concepts you need first

### NodePort math and why it hard-limits service count

**What it is:** A Kubernetes `NodePort` Service reserves a port on *every* node. Traffic sent to any node’s `<nodeIP>:<nodePort>` is forwarded (via `kube-proxy`) to one of the backend pods for that Service.

**Why it matters here:** 📄 Part 2 says Hotstar hit **service port exhaustion** because the NodePort range is fixed (typically 30000–32767). That’s a hard cap independent of how many nodes you add.

**How it works (worked example):** The default NodePort pool size is:
\[
32767 - 30000 + 1 = 2768\ \text{ports}
\]
💭 Assumption / hypothetical: if you have ~800 services and (on average) each needs 2 externally-reachable ports (app + admin), you need ~1600 NodePorts. Add a few multi-port services and you can get close to 2768 quickly. You can’t “scale out” of this within one cluster; you must change exposure model (e.g., Ingress/ClusterIP + IP targets) or split into many clusters (which adds other overheads).

### VPC IP exhaustion (and why EKS “/20 × 3” isn’t enough)

**What it is:** In AWS VPC CNI mode, pods get **VPC-routable IP addresses** from your subnets. Your VPC/subnet CIDR therefore sets a hard ceiling on **(nodes + pod IPs + reserved/warm IPs + other infra IP consumers)**.

**Why it matters here:** 📄 Part 1 describes a production incident where they couldn’t scale beyond ~350 nodes because of subnet IP shortage. 📄 Part 2 lists IP exhaustion as a major blocker in legacy clusters.

**How it works (worked example):**
- 📄 From the source: Each /20 subnet has “~4,090” usable IPs.
- 🧠 Engineering knowledge: A /20 contains \(2^{(32-20)} = 4096\) addresses; AWS reserves a handful per subnet, so ~4090 usable matches the blog.
- 📄 From the source: With 3 subnets, total usable IPs \(\approx 12.3k\).
- 📄 From the source: If `MINIMUM_IP_TARGET=35`, you effectively “budget” 35 pod IPs per node. That yields:
  \[
  12{,}300 / 35 \approx 351\ \text{nodes}
  \]
So you can hit an IP wall even when you think “12.3K IPs should be enough”.

### ClusterIP + ALB IP-target routing (how it removes NodePort pressure)

**What it is:** `ClusterIP` gives a stable virtual IP for in-cluster access. For external ingress, AWS’s ALB controller can register **pod IPs** (target type `ip`) instead of node instances/NodePorts.

**Why it matters here:** 📄 Part 2 says Hotstar moved from NodePort Services to ClusterIP and “directly connect[ed] to Pod IPs”, removing the NodePort limit.

**How it works (worked example):** Suppose service `scorecard` exposes port 8080 on its pods.
- Legacy: ALB → node instance → NodePort 31xxx → `kube-proxy` → pod IP:8080
- New: ALB → pod IP:8080 (targets are pods), while `ClusterIP` remains the in-cluster stable name.
This frees the 2768 NodePort pool because you no longer need one NodePort per service port.

### EKS vs KOPS (why “managed control plane” matters at scale)

**What it is:** KOPS typically means you operate the cluster lifecycle (control plane nodes, upgrades, add-ons). EKS runs the Kubernetes control plane for you and keeps it within AWS’s supported/versioned operational envelope.

**Why it matters here:** 📄 Part 1 says they migrated to EKS to focus on the data plane and benchmark control-plane scaling. 📄 Part 2 says legacy Kubernetes v1.17 blocked newer instance families and newer controllers (e.g., Karpenter).

**How it works (worked example):** In an event pre-scale, if you add hundreds of nodes quickly, the API server gets a burst of create/update/watch calls (nodes, pods, endpoints). 📄 Hotstar saw API server errors beyond ~400 nodes scaled simultaneously and mitigated by stepwise scaling.

## 2. The problem

- **Functional requirement:** deliver live streaming at extreme scale (📄 target “near 50M” concurrency; 📄 achieved 59M/61M+ reported across the series).
- **Non-functional requirements:** high availability (no outages during spikes), predictable performance, manageable operational load, and cost control.
- **Previous architecture (Part 2 focus):**
  - ~800 services across 2 self-managed Kubernetes clusters (KOPS).
  - Per-service AWS load balancer targeting node instances + NodePort.
  - `kube-proxy` hop when pod isn’t on the chosen node.
- **Why it broke:**
  - 📄 CDN edge acting as API proxy hit compute/bandwidth pressure.
  - 📄 NAT Gateways approached throughput limits at only 1/10th load.
  - 📄 Worker nodes had 8–9 Gbps hotspots due to gateway pods co-located.
  - 📄 IP space hit hard ceilings due to VPC CNI reservation behavior.
  - 📄 NodePort range (2768 ports) became a hard cap with many services.
  - 📄 Endpoints object truncation >1000 backends broke load balancing fairness.
  - 📄 Operationally, pre-warming hundreds of LBs was high-touch.
  - 📄 Legacy versions limited hardware/controller choices (Karpenter, new instances).

## 3. The solution at a glance

```mermaid
flowchart TD
  Client[Clients, mobile/web/TV] --> CDN[CDN as external API gateway]
  CDN -->|"cacheable APIs, optimized rules"| CDNCache[Cache-optimized CDN domain]
  CDN -->|"non-cacheable APIs"| CDNNc[Standard CDN domain]
  CDN --> ALBIn[ALBs fronting internal gateway]
  ALBIn --> EnvoyGW[Internal API gateway fleet, Envoy-based]
  EnvoyGW --> DC[Datacenter abstraction]
  DC --> C1["EKS cluster A"]
  DC --> C2["EKS cluster B"]
  DC --> C3["EKS cluster C"]
  C1 --> S1[Services, ClusterIP]
  C2 --> S2[Services, ClusterIP]
  C3 --> S3[Services, ClusterIP]
```

📄 From the source: The series describes two layers of scaling:
- **Near-term bottleneck busting**: isolate cacheable API traffic, reduce refresh rates, scale out NAT, spread gateway pods, stepwise scale to avoid API server throttling, tune VPC CNI settings, and avoid >1000 endpoints by vertical scaling.
- **Architectural shift**: move from two monolithic clusters with per-service load balancers to a **multi-cluster “data center”** with standardized endpoints and a **central Envoy gateway** plus ClusterIP/IP-target routing.

## 4. How it works — step by step

We’ll trace one concrete example end-to-end: a user opening a live match and repeatedly fetching the **scorecard**.

💭 Assumption / hypothetical: the scorecard is an API `GET /scorecard?matchId=123` served by `scorecard` service on port 8080.

### Request flow (legacy, Part 2)

1. Client calls CDN “external gateway”.
2. CDN routes to service-specific load balancer (e.g., `scorecard` has its own ALB/NLB).
3. LB selects a node instance target.
4. LB sends to `<nodeIP>:<nodePort>` (e.g., 31415).
5. If the `scorecard` pod isn’t on that node, `kube-proxy` forwards to a different node that hosts a healthy `scorecard` pod.
6. Pod handles request and returns response back through the chain.

```mermaid
sequenceDiagram
  participant U as User device
  participant C as CDN external gateway
  participant LB as Service load balancer
  participant N1 as Node A
  participant KP as kube-proxy
  participant P as scorecard pod

  U->>C: GET /scorecard?matchId=123
  C->>LB: forward request
  LB->>N1: send to nodeIP:NodePort
  alt Pod is on Node A
    N1->>P: forward to local pod
  else Pod is on different node
    N1->>KP: Service lookup
    KP->>P: forward to remote pod
  end
  P->>U: 200 JSON scorecard
```

### Request flow (DC abstraction, Part 2)

1. Client calls CDN external gateway.
2. CDN routes to a **central Envoy internal gateway fleet** (not per-service LBs).
3. Envoy applies shared controls (auth, rate limiting, load shedding) and routes to `scorecard` using standardized endpoints.
4. In the target cluster, traffic reaches pods directly via IP targeting (no NodePort dependency).
5. If that cluster is unhealthy or overloaded, platform can shift the service (or its proxy mapping) to another cluster within the same DC without changing client endpoints (📄 claimed outcome: endpoint stays the same).

```mermaid
sequenceDiagram
  participant U as User device
  participant C as CDN external gateway
  participant G as Envoy internal gateway
  participant D as DC routing layer
  participant K as EKS cluster
  participant P as scorecard pod

  U->>C: GET /scorecard?matchId=123
  C->>G: forward request
  G->>D: route scorecard.internal.dc1.example
  D->>K: pick cluster behind DC
  K->>P: direct to pod IP:8080
  P->>U: 200 JSON scorecard
```

## 5. Deep dive — internals

### CDN segregation: “cacheable vs non-cacheable” domains

In simple terms: **split “easy, cacheable” API traffic away from “expensive, dynamic” traffic so your edge proxy does less work per request and can handle more throughput.**

📄 From the source: Hotstar identified top APIs by throughput and saw they couldn’t cost-effectively scale CDNs for the required volume. They bucketed APIs and created a new CDN domain with optimized rules for cacheable paths to improve isolation and throughput.

```mermaid
flowchart LR
  U[Users] --> CDN[CDN edge]
  CDN -->|"cacheable paths, lean rules"| CacheDom[Cacheable CDN domain]
  CDN -->|"dynamic paths, full rules"| DynDom[Default CDN domain]
  CacheDom -->|"mostly cache hits"| Cache[Edge cache]
  CacheDom -->|"cache miss"| Origin[Internal gateway + services]
  DynDom --> Origin
```

🧠 Engineering knowledge: This is basically “work conservation”: expensive checks (deep inspection, complicated rule evaluation) reduce QPS capacity. Splitting routes gives you a cheaper fast path for content that can tolerate simpler checks and aggressive caching.

### NAT Gateway scale-out: from AZ-level to subnet-level

In simple terms: **when one NAT can’t carry your egress load, add more NATs and spread traffic across them.**

📄 From the source: One cluster was at 50% NAT throughput at only 1/10th peak load. They used flow logs to find egress-heavy services. They provisioned NAT Gateways per subnet (instead of per AZ) and rebalanced services across clusters.

```mermaid
flowchart TD
  subgraph AZ1["AZ-1"]
    S1a[Private subnet A] --> NATa[NAT GW A]
    S1b[Private subnet B] --> NATb[NAT GW B]
  end
  subgraph AZ2["AZ-2"]
    S2a[Private subnet C] --> NATc[NAT GW C]
  end
  NATa --> IGW[Internet gateway]
  NATb --> IGW
  NATc --> IGW
```

🧠 Engineering knowledge: AZ-level NAT is common because it’s simpler, but it concentrates throughput/connection limits. Subnet-level NAT increases parallel capacity and reduces blast radius from one saturated NAT.

### Worker-node bandwidth hotspots and topology spread constraints

In simple terms: **don’t place many high-throughput gateway pods on the same node; force the scheduler to spread them out.**

📄 From the source: Load tests showed 8–9 Gbps consumers; internal gateway was a major contributor. Nodes running multiple gateway pods were too hot. They deployed ≥10 Gbps nodes and ensured one gateway pod per node via topology spread constraints. This kept per-node throughput ~2–3 Gbps at peak.

💭 Assumption / hypothetical (sanity math): if a gateway fleet needs 90 Gbps aggregate and you spread evenly across 30 nodes, that’s 3 Gbps/node—matching the reported post-mitigation range.

Worked example (why spreading helps):

| Scenario | Gateway pods | Nodes | Expected per-node gateway throughput |
|---|---:|---:|---|
| 💭 Before (packed) | 30 | 10 | \(90/10 = 9\) Gbps per node (hotspots) |
| 💭 After (spread) | 30 | 30 | \(90/30 = 3\) Gbps per node (balanced) |

🧠 Engineering knowledge: The “packed” case happens naturally when the scheduler is optimizing for bin-packing CPU/memory, not NIC saturation. Topology spread constraints add an explicit objective: distribute replicas across nodes/zones.

### EKS benchmarking and stepwise pre-scaling (avoiding API server throttling)

In simple terms: **scale in controlled waves so the control plane doesn’t get overwhelmed by a burst of API writes and watches.**

📄 From the source: On EKS, they saw API server errors when scaling beyond ~400 nodes simultaneously (no downtime), but retries delayed scheduling. They tuned scaling steps to 100–300 nodes per step and automated pre-scale.

🧠 Engineering knowledge: A scale-up causes many objects to be created/updated (Nodes, Pods, EndpointSlices/Endpoints, Deployments, daemonsets). The API server and etcd can throttle or transiently error under a sudden spike; smaller steps reduce peak QPS to the control plane.

```mermaid
flowchart LR
  A[Pre-scale window starts] --> B[Step 1, add 100-300 nodes]
  B --> C[Wait, cluster stabilizes]
  C --> D[Step 2, add 100-300 nodes]
  D --> E[Wait, cluster stabilizes]
  E --> F[Repeat until target capacity]
```

💭 Assumption / hypothetical (control-plane burst intuition): If one node addition triggers thousands of API writes/updates (node object, daemonset pods, CNI state, endpoints changes), then adding 400 nodes “at once” can spike control-plane QPS by hundreds of thousands of operations in a short window. Stepwise scaling reduces the peak rate even if total work is similar.

### VPC CNI IP reservation: why `MINIMUM_IP_TARGET` can cap node count

In simple terms: **pod IPs are a shared scarce resource, and “warm” reservations per node can burn through subnet IPs long before you run out of CPU.**

📄 From the source: They used three /20 subnets (~12.3K IPs). With `MINIMUM_IP_TARGET=35` and `WARM_IP_TARGET=10`, they hit a wall around ~350 nodes. They fixed it by adding larger subnets (/19 and later /18 guidance) and tuning `MINIMUM_IP_TARGET` to 20 and `WARM_IP_TARGET` to 5, reducing waste and keeping ~40% IP utilization during the event.

Worked example (using their numbers):
- Total usable IPs: ~12,300
- If every node must hold at least 35 “ready” pod IPs:
  - Max nodes \(\approx 12,300 / 35 \approx 351\)
- If you reduce to 20:
  - Max nodes \(\approx 12,300 / 20 \approx 615\)
This doesn’t include IPs consumed by nodes themselves and other infra, so the *real* ceiling will be lower. That’s why expanding CIDRs (/19, /18) plus tuning was needed.

### The “1000 endpoints” limit and why they chose vertical scaling

In simple terms: **some Kubernetes APIs don’t scale to thousands of backends per Service; if you can’t change the discovery mechanism, you must reduce backend count.**

📄 From the source: Services with >1000 pods hit Endpoints object truncation (`endpoints.kubernetes.io/over-capacity: truncated`). Traffic still flowed, but any load balancer relying on the legacy Endpoints API would only see 1000 endpoints. EndpointSlices solve it, but their API gateway didn’t support EndpointSlices, so they vertically scaled these services to keep replicas below 1000.

🧠 Engineering knowledge: EndpointSlices shard endpoints across many objects, reducing watch/update amplification. If a component can’t consume EndpointSlices, you get a correctness/performance ceiling.

ASCII sketch (what “truncated” means operationally):

```
Service: video-ads
Pods:   1,500 replicas

Legacy Endpoints object:
  - contains only first 1,000 pod IPs
  - annotation: endpoints.kubernetes.io/over-capacity: truncated

Consequence:
  - a proxy/LB reading Endpoints will only load-balance over 1,000 pods
  - 500 pods get little/no traffic, so scaling past 1,000 is wasted
```

### NodePort exhaustion: the hidden “ports as a scarce resource” problem

In simple terms: **NodePort is a shared cluster-wide number line; if many services need “their own port”, you eventually run out.**

📄 From the source: NodePort range is typically 30000–32767.

Worked example (hard math, no assumptions):
\[
\text{NodePorts available} = 32767 - 30000 + 1 = 2768
\]
💭 Assumption / hypothetical: if each of 800 services consumes even 3 NodePorts (main API, admin, metrics), that’s 2400 ports—leaving little room for platform components and growth. If some services need more ports, you can hit exhaustion.

### ClusterIP + ALB IP targets: removing NodePort from the external path

In simple terms: **instead of “LB → node:NodePort → pod”, use “LB → pod IP”.**

📄 From the source: They moved to ClusterIP and “directly connect[ed] to Pod IPs” using the latest ALB controller.

```mermaid
flowchart LR
  ALB["AWS ALB (target type ip)"] --> Pod1["Pod IP:8080"]
  ALB --> Pod2["Pod IP:8080"]
  Pod1 --> Svc["ClusterIP service (scorecard)"]
  Pod2 --> Svc
```

🧠 Engineering knowledge: This reduces hops and removes the NodePort pool as a limiting factor. It can also reduce per-request cross-node forwarding that happens when the LB picks a node without a local pod.

### Datacenter abstraction: “many clusters, one logical platform”

In simple terms: **treat a set of clusters in a region like one “logical cluster” from an app team’s perspective, with stable namespaces and endpoints.**

📄 From the source: A “data center” is a logical grouping of multiple clusters within a region. App teams get a single logical namespace per DC; a service deploys into one cluster, but routing/proxy layers hide that detail. This centralizes traffic management and platform services and simplifies failover.

```mermaid
flowchart TD
  Dev[App team] --> NS["One logical namespace per DC"]
  NS -->|"deploy service to one cluster"| C1["Cluster A"]
  NS -->|"deploy service to one cluster"| C2["Cluster B"]
  subgraph DC["Datacenter abstraction (logical)"]
    R[Routing + service discovery]
    P[Policy: auth, rate limiting, load shedding]
    O[Observability + traffic management]
  end
  R --> C1
  R --> C2
  P --> C1
  P --> C2
  O --> C1
  O --> C2
```

🧠 Engineering knowledge: The key is stable *identity* (names/endpoints) independent of physical placement. This avoids per-app custom routing logic and reduces operational sprawl as cluster count grows.

### Envoy central proxy / internal API gateway: why “one fleet” beats “200+ LBs”

In simple terms: **replace “a load balancer per service” with “one shared proxy tier” that can route to any service.**

📄 From the source: They built a central proxy layer on Envoy. Instead of pre-warming and managing 200+ service load balancers, they scale one internal gateway fleet. Teams “don’t think about services any longer” (i.e., they don’t manage service-specific routing/LB plumbing).

🧠 Engineering knowledge: A shared proxy tier concentrates policy enforcement and makes scaling/observability uniform. It also reduces AWS LB sprawl (cost + quotas + operational work), but it introduces a new critical tier (the proxy fleet) that must be made highly available and carefully capacity-planned.

```mermaid
flowchart LR
  subgraph Legacy["Legacy, per-service LBs"]
    CDN1[CDN] --> LB1[LB for service A]
    CDN1 --> LB2[LB for service B]
    CDN1 --> LB3[LB for service C]
    LB1 --> SvcA[Service A]
    LB2 --> SvcB[Service B]
    LB3 --> SvcC[Service C]
  end

  subgraph New["DC abstraction, central gateway"]
    CDN2[CDN] --> GW[Envoy gateway fleet]
    GW --> Rt[Routing + policy]
    Rt --> SvcA2[Service A]
    Rt --> SvcB2[Service B]
    Rt --> SvcC2[Service C]
  end
```

💭 Assumption / hypothetical (pre-warming toil): If you have 200 services and each needs a pre-event warm-up action/checklist, that’s 200 distinct operational items. Collapsing to one gateway fleet turns that into “warm and verify the gateway tier” plus “ensure service capacity”, reducing the combinatorial ops burden.

### Karpenter vs Cluster Autoscaler: cost and consolidation at high scale

In simple terms: **Cluster Autoscaler scales node groups; Karpenter can pick instance types dynamically and consolidate faster, reducing waste.**

📄 From the source: They expected Cluster Autoscaler to be expensive at their scale due to slower consolidation. Karpenter would improve cost, but legacy clusters couldn’t support it.

Worked example (behavioral difference, not Hotstar numbers):
- 💭 Cluster Autoscaler: you define node groups (e.g., m5.2xlarge). When pods don’t fit, CA increases group size. When underutilized, it tries to remove nodes, but often conservatively and tied to groups.
- 💭 Karpenter: observes unschedulable pods, provisions nodes with instance types that best fit CPU/memory/zone constraints, then consolidates aggressively (e.g., replaces two half-used nodes with one right-sized node).

## 6. Scaling & performance math

### 6.1 NodePort hard ceiling

📄 From the source: NodePort range is 30000–32767.

Hard ceiling per cluster:
\[
2768\ \text{NodePorts total}
\]
This is independent of nodes, CPU, or memory. If your architecture maps “service exposure” to NodePort allocation, you can hit this ceiling simply by having many services and ports.

### 6.2 Subnet IP math and why CNI tuning matters

📄 From the source: /20 subnet ≈ 4090 usable IPs; 3 subnets ⇒ ~12.3K.

If you reserve 35 pod IPs per node:
\[
12{,}300 / 35 \approx 351\ \text{nodes}
\]
Reducing to 20:
\[
12{,}300 / 20 \approx 615\ \text{nodes}
\]
📄 From the source: They also expanded IP supply (/19 now, /18 guideline) and achieved ~40% utilization, restoring headroom.

### 6.3 Gateway-node bandwidth: spreading reduces hotspots

📄 From the source: some services hit ~8–9 Gbps; gateway pods co-located created hotspots. After spreading, per-node throughput was ~2–3 Gbps.

🧠 Engineering knowledge: This is a classic “bin packing” issue: even if cluster aggregate capacity is high, one node can saturate NIC/bus and become a tail-latency bottleneck. Scheduling constraints enforce even distribution.

### 6.4 What changes at 10× / 100×

- **10× traffic:** expect you to hit hard ceilings first (NodePorts, IP ranges, LB quotas, control plane API QPS) before CPU. The fixes in this series mostly remove hard ceilings and reduce operational toil.
- **100× traffic:** the centralized tiers (CDN rulesets and Envoy gateway fleet) become the dominant shared resource; you need multi-region strategy, strict prioritization, and potentially deeper protocol/edge optimizations (beyond this series).

## 7. Design decisions & alternatives

| Decision in series | Why it helps | Tradeoffs | Alternatives |
|---|---|---|---|
| CDN segregation (cacheable domain) | More throughput at edge by reducing per-request work | Two domains/rulesets to manage; correctness risk if misclassified | Cache at origin; edge compute offload; better client refresh strategies |
| Subnet-level NAT gateways | More parallel egress capacity | Higher cost and routing complexity | Reduce egress; private endpoints; split workloads across VPCs |
| EKS over self-managed KOPS | Faster upgrades, supported versions, less control-plane toil | Cloud dependency; less control over internals | Keep KOPS but invest heavily in upgrades/ops |
| ClusterIP + ALB IP targets | Removes NodePort cap; fewer hops | Requires newer controllers/networking; need pod IP reachability | NLB instance targets + NodePort; service mesh ingress; Gateway API |
| Central Envoy gateway vs per-service LBs | Eliminates LB sprawl and pre-warming campaigns | Gateway fleet becomes critical shared tier | Keep per-service LBs but automate pre-warming and quotas |
| Karpenter vs Cluster Autoscaler | Better consolidation and cost efficiency | New controller complexity; needs newer K8s | Tuning CA, using multiple node groups, scheduled scaling |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| CDN edge compute saturation | Edge CPU/latency, 4xx/5xx, dropped connections | Requests fail or degrade; can threaten playback UX | Shift traffic to cacheable domain, reduce refresh rates | Keep cacheable/non-cacheable split; simplify rules; load test |
| NAT Gateway saturation | NAT throughput/conn metrics; flow logs | Egress failures/timeouts | Add NATs per subnet; move egress-heavy services | Reduce egress, use VPC endpoints, capacity alarms |
| Node network hotspot | Node NIC metrics; pod-level network | Tail latency, retries | Topology spread; larger NIC nodes | Affinity/spread constraints, per-node pod limits |
| API server throttling under scale-up | API errors, retries, delayed scheduling | Slower scale-up during event | Stepwise scaling (100–300 nodes/step) | Pre-scale automation, rate-limited provisioning |
| Subnet IP exhaustion | Failed pod/node ENI attachment; CNI errors | Can’t scale; scheduling failures | Add larger subnets, tune CNI targets | Use larger CIDRs (/18), monitor IP utilization |
| NodePort exhaustion | Admission failures for NodePort Service | Can’t create new services/ports | Move to ClusterIP + IP targets | Standardize ingress, avoid NodePort-per-service |
| Endpoints truncation (>1000) | Annotation `...over-capacity: truncated` | Load balancing unfairness; partial backend usage | Vertical scaling to reduce replicas | EndpointSlices support across proxies/gateways |
| Central gateway fleet overload | Gateway latency/errors; dropped requests | Broad blast radius | Scale gateway fleet; shed non-critical traffic | Capacity modeling, priority tiers, multi-AZ, canaries |

## 9. Critical evaluation

- **Strength:** 📄 The series focuses on removing *hard ceilings* (ports, IPs, control-plane spikes) rather than only adding capacity.
- **Strength:** Centralizing policy and routing (Envoy + DC abstraction) attacks the operational scaling problem (LB sprawl, pre-warming campaigns).
- **Risk:** A centralized gateway fleet is a powerful “choke point”. You must treat it like a tier-0 dependency: multi-AZ, overload control, fast rollback, and deterministic configs.
- **Risk:** Multi-cluster abstraction can hide complexity from teams, but it also hides failure modes. You need excellent observability to answer “which cluster did my request land in, and why”.
- **Open question (not answered in the source):** How they implement the DC routing layer (DNS, Envoy xDS control plane, service registry). Any specific mechanism would be speculation, so this note does not assume one.

## 10. Interview angle (Staff / Principal)

How to present this design:
- Start with **requirements** (50M+ concurrency, predictable performance, minimal ops toil).
- Identify **hard limits** (NodePort range, IP CIDR, Endpoints truncation) and explain why “just add more clusters” doesn’t fix them.
- Explain the shift from **per-service infrastructure** to **platform primitives** (central gateway + standard endpoints + DC abstraction).

Follow-up questions (with model answers):

1) **Why does NodePort become a scaling limit even if you add nodes?**  
<details><summary>Answer</summary>
Because the NodePort range is a fixed-size pool (default 2768 ports). Adding nodes doesn’t create new NodePort numbers. If your exposure model consumes one NodePort per service port, you can run out cluster-wide.
</details>

2) **Why did “/20 × 3 subnets” still hit an IP wall?**  
<details><summary>Answer</summary>
In VPC CNI mode, pods use VPC IPs, and the CNI can reserve/warm a minimum number of IPs per node. With `MINIMUM_IP_TARGET=35`, the effective node capacity is roughly totalIPs/35, which is ~350 for ~12.3K total IPs—before accounting for node IPs and other consumers.
</details>

3) **What does DC abstraction buy you over “more clusters”?**  
<details><summary>Answer</summary>
It provides a stable logical layer: one namespace and standardized endpoints per DC, with routing/proxy layers handling placement. That reduces per-team cluster coupling and avoids operational sprawl as cluster count increases.
</details>

4) **What new risks does a central Envoy gateway introduce?**  
<details><summary>Answer</summary>
It becomes a tier-0 shared dependency. Failures or misconfigurations have a broad blast radius. You must design for HA, overload control, safe rollouts, and strong observability.
</details>

5) **Why is Karpenter often better for cost than Cluster Autoscaler?**  
<details><summary>Answer</summary>
Karpenter can provision right-sized nodes from a broad set of instance types and consolidate faster by replacing suboptimal nodes, reducing fragmentation and idle capacity. Cluster Autoscaler is tied to node groups and can consolidate more slowly or conservatively.
</details>

Common mistakes:
- Treating “scale” as only CPU/memory and ignoring scarce shared resources (ports, IPs, LB quotas, API server QPS).
- Assuming “multi-cluster” automatically improves ops; without abstraction, you multiply config and routing complexity.
- Building a central gateway without explicit overload/load-shedding and rollout controls.

## 11. Key insights & reusable patterns

- **Remove hard ceilings first** (ports, IP ranges, API object limits) before chasing micro-optimizations.
- **Split fast paths** (cacheable) from slow paths (dynamic) to increase throughput where it matters.
- **Scale out bottlenecks** (NAT, gateways) and **spread hotspots** (gateway pods) to avoid tail latency.
- **Prefer platform primitives** (standard endpoints, central policy layer) over per-service bespoke infrastructure.

## 12. Common misconceptions

- “More clusters fixes NodePort/IP problems.”  
It can postpone them, but it also multiplies operational overhead unless you add a logical abstraction (like DC abstraction) and centralized routing.

- “IP exhaustion means you need more IPs.”  
Often true, but tuning reservation/warm settings can recover substantial headroom (as shown with `MINIMUM_IP_TARGET`/`WARM_IP_TARGET`).

- “Central gateways always reduce latency.”  
They can reduce hops compared to node-level forwarding, but they also add a shared tier and can become the dominant tail-latency source if overloaded.

## 13. Revision cheat sheet

- **NodePort pool size:** \(32767 - 30000 + 1 = 2768\)
- **/20 subnet size:** \(2^{12} = 4096\) total, ~4090 usable (AWS reserves some)
- **Node ceiling from CNI reservation:** \(\text{max nodes} \approx \text{totalIPs} / \text{MINIMUM\_IP\_TARGET}\)
- **Fix categories:** isolate/cache, degrade refresh rates, scale out NAT, spread gateway pods, stepwise pre-scale, tune CNI, avoid >1000 endpoints, move to ClusterIP + pod IP targets, introduce DC abstraction + central Envoy fleet

## 14. Self-test questions

1) Why is NodePort exhaustion a “hard cap” rather than a performance issue?  
<details><summary>Answer</summary>
Because it’s a finite numeric range. Once allocated, Kubernetes can’t assign additional NodePorts, regardless of available CPU/memory.
</details>

2) How can `MINIMUM_IP_TARGET` indirectly cap node count?  
<details><summary>Answer</summary>
It forces each node to hold a minimum number of pod IPs. With a fixed subnet IP pool, higher minimum reservation reduces how many nodes you can support.
</details>

3) What operational problem does the Envoy gateway fleet solve compared to per-service LBs?  
<details><summary>Answer</summary>
It eliminates the need to create/pre-warm/manage hundreds of LBs and centralizes routing/policy into one scalable tier.
</details>

4) Why did Endpoints truncation matter even though “traffic still flowed”?  
<details><summary>Answer</summary>
Any component relying on the legacy Endpoints list would only see up to 1000 backends, skewing load distribution and preventing full horizontal scaling.
</details>

5) In DC abstraction, what must remain stable when moving a service between clusters?  
<details><summary>Answer</summary>
The service’s logical identity: namespace + standardized endpoint names, so callers don’t need configuration changes.
</details>

6) Give one reason to prefer EKS over KOPS for this scenario.  
<details><summary>Answer</summary>
EKS provides managed control plane upgrades and supported Kubernetes versions, enabling newer instance families and controllers while reducing control-plane operational toil.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| **Part 1 — Intro / context** | Hotstar targets near 50M concurrency; previously ~25M; series kickoff; 59M mentioned | 📰 Part 1; TL;DR |
| **Part 1 — Background** | Client → CDN external gateway → internal gateway (ALBs) → services → DBs | 📰 Part 1; §3 diagram; §4 flows |
| **Part 1 — CDN limits** | Edge nodes stressed by proxy/security work at millions of RPS; need baseline modeling | 📰 Part 1; §5 CDN segregation |
| **Part 1 — Top 10 APIs analysis** | Build journey distributions, map to APIs, realize scaling CDNs is hard | 📰 Part 1; §5 CDN segregation |
| **Part 1 — Segregate to Accelerate** | Split cacheable vs non-cacheable, new CDN domain, lean rules | 📰 Part 1; §5 CDN segregation diagram |
| **Part 1 — Reduce network load** | Adjust refresh rates; simplify routing/security configs; prioritize video playback | 📰 Part 1; §11 patterns |
| **Part 1 — Spread and Scale intro** | Need to understand limits of VPCs/NAT/K8s/nodes | 📰 Part 1; §2 problem framing |
| **Part 1 — NAT Gateways** | One cluster at 50% NAT throughput at 1/10 load; flow logs found egress-heavy services; scale out NAT per subnet + rebalance | 📰 Part 1; §5 NAT scale-out |
| **Part 1 — Worker Nodes** | Internal gateway pods caused 8–9 Gbps; high-throughput nodes + topology spread; 2–3 Gbps per node | 📰 Part 1; §5 topology spread; §6.3 |
| **Part 1 — Flattening the curve** | Migrate to EKS; benchmark; >400-node simultaneous scale caused API server errors; step size 100–300 | 📰 Part 1; §5 EKS benchmarking |
| **Part 1 — IP shortage incident** | /20 subnets (~4090 IP); 3 subnets (~12.3k); CNI MINIMUM/WARM targets caused over-allocation; limit ~350 nodes; expand CIDRs; tune to 20/5; ~40% utilization | 📰 Part 1; §1 VPC IP prereq; §5 VPC CNI; §6.2 |
| **Part 1 — >1000 pods endpoints limit** | Endpoints object truncates >1000; EndpointSlices help but gateway lacked support; mitigate by vertical scaling | 📰 Part 1; §5 Endpoints limit |
| **Part 1 — Recap** | Lessons: isolate, degrade gracefully, horiz/vert scale, distribute, tune configs; tease future articles and 10+ clusters + 200+ services migration | 📰 Part 1 recap; TL;DR; Access notes |
| **Part 2 — Landscape** | 2 self-managed clusters, 800 services; high-priority on both; per-service LB; NodePort; kube-proxy cross-node routing | 📰 Part 2; §4 legacy flow |
| **Part 2 — Can we scale to 50M+?** | Answer no; list limitations | 📰 Part 2; §2 problem |
| **Part 2 — NodePort exhaustion** | NodePort range 30000–32767 caps service scalability | §1 NodePort math; §5 NodePort exhaustion; §6.1 |
| **Part 2 — Old K8s + hardware** | v1.17 unsupported; can’t use c6i/c5i/Graviton on KOPS | 📰 Part 2; Keywords; §1 EKS vs KOPS |
| **Part 2 — IP exhaustion** | Massive clusters approach VPC/subnet CIDR exhaustion due to Pods/Services/LBs | 📰 Part 2; §1 VPC IP prereq; §6.2 |
| **Part 2 — Pre-warming overhead** | Org-wide campaign to pre-warm many per-service load balancers | 📰 Part 2; Keywords; §5 Envoy gateway |
| **Part 2 — Cost and autoscaling** | CA slower to consolidate; Karpenter better but legacy can’t run it | 📰 Part 2; §5 Karpenter vs CA; §7 table |
| **Part 2 — DC abstraction definition** | Logical group of clusters per region; one logical namespace per DC; services deploy to one cluster; platform routes | 📰 Part 2; §5 DC abstraction diagram |
| **Part 2 — Central proxy on Envoy** | Single internal gateway fleet replaces 200+ LBs; centralized controls; installed on every cluster | 📰 Part 2; §5 Envoy central proxy |
| **Part 2 — Standard endpoints** | Intra-DC, inter-DC, external naming patterns | 📰 Part 2; Keywords; §4 DC flow |
| **Part 2 — One manifest** | Reduce 5–6 env manifests to one base + overrides; platform owns endpoints/ALB settings | 📰 Part 2; Keywords; §11 patterns |
| **Part 2 — ClusterIP + Pod IP targets** | Move to ClusterIP and direct to pod IPs via new ALB controller; removes NodePort limits | §1 ClusterIP prereq; §5 ClusterIP + IP targets diagram |
| **Part 2 — Transition approach** | Collect per-service resource needs; avoid co-locating heavy services; one P0 stack per cluster; deploy 6 EKS clusters | 📰 Part 2; Keywords; §2 problem; §5 DC abstraction |
| **Part 2 — Outcomes** | Migrated 200+ services; standardized endpoints; platform can switch proxy/cluster; faster recovery; 61M+ concurrency; more articles coming | 📰 Part 2 outcomes; TL;DR; Access notes |

## References

- [Scaling Infrastructure for Millions: From Challenges to Triumphs (Part 1)](https://blog.hotstar.com/scaling-infrastructure-for-millions-from-challenges-to-triumphs-part-1-6099141a99ef)
- [Scaling Infrastructure for Millions: Datacenter Abstraction (Part 2)](https://blog.hotstar.com/scaling-infrastructure-for-millions-datacenter-abstraction-part-2-42b04ef5ed6a)
