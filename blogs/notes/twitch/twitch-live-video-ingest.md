# Ingesting Live Video Streams at Global Scale — Explained

> **Source:** [Ingesting Live Video Streams at Global Scale](https://blog.twitch.tv/en/2022/04/26/ingesting-live-video-streams-at-global-scale/) · Twitch · 2022-04-26
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** Source was provided as a local text capture at `sources/cache/twitch-live-video-ingest.md` (first line contains the URL). Images were not captured; diagrams below are recreated from the text. The post references “how our Interactive Video Service works in another blog”, but that linked article was not included in the local cache, so it is not covered here.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: The Twitch Video Ingest team (within Video Platform) builds the distributed systems and protocols that:
- **Contribution**: receive live streams from creators,
- **Processing**: do real-time processing like transcoding,
- **Playback Edge**: provide a high-throughput control plane that makes streams available for world-wide distribution, targeting low latency.

📄 From the source: Twitch operates a large private network and compute footprint to serve creators and viewers globally. As Twitch scaled, they hit a cost/scalability question: **how to use network + compute efficiently at global scale while reducing operational costs**.

📄 From the source: Twitch’s physical layout has:
- **Nearly a hundred PoPs** (Points of Presence) globally.
- A **private backbone network** connecting PoPs to **origin data centers**.
- PoPs receive live streams at the edge and forward them to origins for processing and distribution.

📄 From the source: Origins host compute-heavy media transformations like **transcoding**. Using the private backbone improves availability/latency/QoS compared to relying only on the public Internet, which can be unstable for time-sensitive live video.

📄 From the source (History): Early on, Twitch had **one origin** in Silicon Valley. Each PoP ran **HAProxy** (a load balancer) to terminate ingest at the PoP and forward to that single origin over the backbone. This was “good enough” when there was only one choice.

📄 From the source: As Twitch added multiple origins around the world (more proximity, more capacity, better availability), they gained flexibility (any PoP could potentially send to multiple origins) but also created new routing problems.

📄 From the source (Challenges): Keeping PoP→origin forwarding “static” created several issues:
1) **Daily cyclic traffic + static routing wastes resources.** Broadcasters in different regions go live at different times. If each region’s PoPs send to one fixed origin, each origin must be sized for **regional peaks**, even though the **global peak** is smaller than “sum of regional peaks”.
2) **Hard to handle surprises.** A static configuration can’t react quickly to unexpected surges (events) or fluctuations (capacity drops).
3) **Origins aren’t identical.** Each origin has different compute/network capacity; static config struggles to send the “right” amount to each, especially with volatile ingest demand.
4) **Complex failure detection is hard.** Origins can be “faulty” in ways HAProxy can’t infer (e.g., control-plane outage, loss of backbone capacity). PoPs need to detect and stop sending new streams to such origins to keep availability high.
5) **Need custom edge software.** Twitch wanted to run their own software in PoPs to support **multiple ingest protocols** from broadcasters (not just one).

📄 From the source (Solution): Twitch replaced HAProxy-based static forwarding with **Intelligest**, a proprietary ingest routing system that distributes ingest traffic from PoPs to origins “intelligently”.

📄 From the source: Intelligest has two major pieces:
- **Intelligest media proxy**: runs in every PoP (the “Intelligest edge”). It terminates broadcaster connections, extracts relevant stream properties, asks a controller for a routing decision, and forwards the stream into Twitch’s backbone.
- **Intelligest Routing Service (IRS)**: runs in AWS, is stateful, and computes routing decisions. It does not control L3 routing of the backbone; it decides **which origin(s)** each stream should be sent to.

📄 From the source: IRS can be configured for **rule-based routing** for special cases:
- Pin certain channels to a particular origin (special processing only available there).
- Route multiple related streams to the same origin (e.g., premium broadcast with primary + backup feed).

📄 From the source (Offline optimization): One Intelligest goal is **better compute + network utilization**, improving scalability and reducing cost. They frame this as an optimization problem:
- **Given**: ingest demand per PoP.
- **Decision**: fraction of streams from each PoP to each origin.
- **Objective**: maximize compute utilization across all origins.
- **Constraints**: backbone link utilization and origin compute utilization must stay under thresholds.

📄 From the source: Because ingest demand is historically cyclical, Twitch can solve this **offline** with an optimization solver, then upload the resulting routing configuration to IRS. In production, they observed that Intelligest can drive **100% utilization of compute resources at peak times** (global compute utilization across origins over time).

📄 From the source: But “offline-only” has limitations:
1) A static plan can’t handle unexpected traffic patterns and real-time fluctuations (e.g., sudden loss of transcoding capacity needs immediate reduction in traffic to that origin).
2) They must periodically re-solve and update routing to reflect new patterns.

📄 From the source (Dynamic routing): To respond in real time, Twitch built two monitoring subsystems that IRS can query:
- **Capacitor**: monitors compute resources in every origin; detects capacity fluctuations (e.g., resources offline for maintenance) so Twitch knows available processing capacity per origin “right now”.
- **The Well**: monitors the backbone network; reports utilization/availability of links.

📄 From the source: With Capacitor + The Well, IRS has a real-time view and uses a **randomized greedy algorithm** to compute routing decisions that satisfy the objective/constraints.

📄 From the source: This is especially useful for **origin failure scenarios**. If compute or network capacity is lost and reflected in Capacitor or The Well, IRS automatically directs **new** live streams to unaffected origins. They also claim extensibility to monitor other failure modes (e.g., regional control plane outage).

📄 From the source (What’s next): Intelligest also unlocks new capabilities:
- A modular media proxy architecture: add new streaming capabilities by writing a new “module” and plugging it in.
- Edge traffic prioritization: Intelligest edge can mark streams with a priority based on properties; the backbone can use **L3 Differentiated Services** to carry streams based on their priority, improving QoS and viewer experience.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| PoP (Point of Presence) | An edge site close to broadcasters/viewers where Twitch terminates ingest connections and enters streams into Twitch’s private network. |
| Origin (data center) | A Twitch data center that runs compute-heavy video processing (like transcoding) and participates in global distribution. |
| Private backbone network | Twitch’s private WAN between PoPs and origins, used to avoid public-Internet instability and deliver predictable performance. |
| Ingest | The process of receiving live video from broadcasters into Twitch’s infrastructure. |
| Contribution | Twitch’s term for the ingest portion of the pipeline: acquiring live streams from creators. |
| Processing | Twitch’s term for real-time media processing, especially transcoding. |
| Playback Edge | Twitch’s term for the control-plane + edge distribution components that help deliver streams to viewers. |
| Transcoding | Converting one video stream into multiple renditions (bitrates/resolutions/codecs) so viewers on different networks/devices can watch smoothly. |
| HAProxy | An open-source L4/L7 proxy/load balancer Twitch used in PoPs to terminate and forward ingest streams in the older architecture. |
| Static routing (in this post) | A PoP-to-origin forwarding configuration that changes rarely and does not react to real-time capacity/network state. |
| Regional peak | The busy-hour maximum ingest demand within one geographic region/time zone. |
| Global peak | The maximum ingest demand across all regions combined at any moment, typically lower than the sum of isolated regional peaks. |
| Utilization | Fraction of a resource’s capacity currently used (e.g., CPU/GPU encoders in origins, backbone link bandwidth). |
| Headroom / threshold | A safety buffer: keeping utilization below a limit to reduce overload risk and absorb spikes/failures. |
| Intelligest | Twitch’s proprietary ingest routing system that replaces HAProxy-based static forwarding. |
| Intelligest edge | The fleet of Intelligest media proxies running in all PoPs. |
| Intelligest media proxy | The PoP-resident data-plane component that terminates broadcaster sessions, extracts stream properties, and forwards streams to chosen origins. |
| Data plane | The path that carries the actual media bytes (video/audio) once a decision is made. |
| Control plane | The logic/services that decide *where* traffic should go and manage policy/state (e.g., IRS), not the media bytes themselves. |
| IRS (Intelligest Routing Service) | A stateful AWS-hosted controller that computes routing decisions (which origin(s) each stream should go to) under policy and capacity constraints. |
| Rule-based routing | Policy overrides like “channel X always goes to origin Y” or “primary + backup feeds co-locate”. |
| Canonical protocol | A single internal transport protocol Twitch prefers within its backbone after terminating multiple external protocols at the edge. |
| RTMP | A common ingest protocol used by broadcasters; Intelligest can terminate it at PoPs (example given in the post). |
| WebRTC | Another ingest-capable protocol; the media proxy design can terminate it too (example given in the post). |
| Optimization solver | Software that finds good values for decision variables (traffic fractions) to maximize an objective under constraints. |
| Decision variables (routing fractions) | The “knobs”: for each PoP, what fraction of streams to send to each origin. |
| Backbone link utilization | How loaded the WAN links are between PoPs and origins; overload can increase latency/loss and break live delivery. |
| Capacitor | Twitch subsystem (AWS-hosted) that monitors compute capacity per origin and reports real-time availability. |
| The Well | Twitch subsystem (AWS-hosted) that monitors backbone link health/utilization/availability. |
| Randomized greedy algorithm | A heuristic that repeatedly picks locally good routing moves, with randomness to avoid bad local optima and spread load. |
| Origin failure scenario (in this post) | Loss of compute capacity or loss of network capacity to an origin, detected via Capacitor/The Well, requiring routing away new streams. |
| L3 routing | IP-layer routing across the network; Intelligest does not change this, it selects origins at the application layer. |
| QoS (Quality of Service) | Network + system behavior as experienced by users (latency, loss, stability); the post focuses on maintaining good QoS for live video. |
| Differentiated Services (DiffServ) | An IP-layer mechanism that marks packets (DSCP) to enable priority handling in the network. |
| Traffic prioritization | Classifying streams (by “properties”) and marking them so higher-priority content gets better treatment on constrained links. |
| Heterogeneous origins | Origins differ in available compute and network resources; routing must respect these differences. |

## TL;DR (5 bullets max)

- **Intelligest** replaces HAProxy static PoP→origin forwarding with a two-part system: a PoP **media proxy** plus an AWS **routing controller (IRS)**.
- Twitch’s key inefficiency was **regional peaks** forcing overprovisioning; global routing lets them size closer to the **global peak**, improving utilization and cost.
- They started with **offline optimization** (fractional routing plan), and later added **real-time routing** using **Capacitor** (origin compute health) and **The Well** (backbone link health).
- Routing isn’t just “load balance”: IRS supports **policy rules** (pin channels, co-locate related feeds) and can fail over **new** streams away from bad origins.
- The same edge proxy framework enables **multiple ingest protocols** and future features like **DiffServ-based traffic prioritization**.

## 1. Prerequisites — concepts you need first

### PoPs, origins, and a private backbone
**What it is:** A PoP is an edge site that’s close to users; an origin is a data center with heavy compute; the backbone is a private WAN connecting them.
**Why it matters here:** The whole problem is “which origin should each PoP send ingest to”, under backbone and origin constraints.
**How it works (tiny example):** If PoP `FRA` (Frankfurt) can reach origins `DUB` (Dublin) and `PAR` (Paris) over different backbone links, you can shift traffic to avoid saturating `FRA→DUB` even if `DUB` has free compute.

### Live ingest protocols vs an internal “canonical” protocol
**What it is:** Broadcasters may use different protocols (e.g., RTMP, WebRTC). A gateway can terminate them and convert to a single internal transport (“canonical”).
**Why it matters here:** Twitch wants PoP software that can accept multiple protocols without redesigning the rest of the backbone/origin pipeline.
**How it works (tiny example):** A broadcaster sends RTMP to the PoP; the media proxy terminates RTMP, extracts metadata (channel id, bitrate), then forwards the stream over the backbone using Twitch’s preferred internal protocol.

### Control plane vs data plane
**What it is:** The control plane decides policies and destinations; the data plane carries the bytes.
**Why it matters here:** IRS makes routing decisions (control plane), while the media proxy forwards video (data plane).
**How it works (tiny example):** A single control-plane response like “send stream to origin `DUB`” can cause a long-lived data-plane flow (minutes to hours) to be established.

### Utilization, thresholds, and why “100%” needs context
**What it is:** Utilization is used/capacity. In production you often enforce a threshold like 70–90% to keep headroom.
**Why it matters here:** Twitch explicitly uses constraints (“cannot exceed a certain threshold”) and reports “100% compute utilization at peak times”.
**How it works (tiny example):** If an origin can transcode 1,000 “units” of stream load, you might cap planned routing at 900 units to leave room for spikes and measurement error.

### Fractional traffic allocation as an optimization problem
**What it is:** Instead of “PoP sends everything to one origin”, you decide fractions to multiple origins to maximize a platform-wide objective.
**Why it matters here:** Intelligest’s offline plan is exactly “for each PoP, what fraction goes to each origin”.
**How it works (tiny example with numbers):**
- Two PoPs: `A=Tokyo` needs 60 streams, `B=LA` needs 60 streams.
- Two origins: `X` can handle 100 streams, `Y` can handle 40 streams.
- You might route 100 streams to `X` and 20 to `Y` (fractions differ per PoP) to keep both origins busy without exceeding capacities.

### Greedy + randomness (why a heuristic can be “good enough”)
**What it is:** A greedy algorithm repeatedly chooses a locally best move; randomness helps explore different choices and avoid bad patterns.
**Why it matters here:** IRS uses a “randomized greedy algorithm” for real-time routing.
**How it works (tiny example):** When a new stream arrives, IRS tries origins in a randomized order and picks the first one that keeps compute and network below thresholds, preferring origins with more spare capacity.

## 2. The problem

📄 From the source: Twitch grew from a single-origin setup to many origins globally. PoPs still used HAProxy configs that effectively mapped each PoP to a single origin.

### Requirements (implicit + explicit)
📄 From the source:
- **High quality + low latency** live experience globally.
- **High availability**: PoPs should avoid faulty origins and keep accepting new streams.
- **Efficiency**: use compute/network as fully as feasible to scale and reduce costs.
- **Flexibility**: support multiple ingest protocols and future media capabilities.

🧠 Engineering knowledge: For live ingest, “routing” isn’t a per-request stateless load balancer decision. It’s a decision that influences a long-lived session with hard-to-move data (video bytes), so mistakes are expensive.

### Previous architecture and why it broke
📄 From the source: HAProxy at each PoP terminated ingest and forwarded to an origin.
📄 From the source: With multiple origins, static PoP→origin forwarding caused:
- **Overprovisioning** (regional peaks sized separately),
- **Poor responsiveness** to events and failures,
- **Mismatched load** across heterogeneous origins,
- **Weak health detection** for complex failures,
- **Limited protocol flexibility** at the edge.

### Why a new design is needed
📄 From the source: Twitch wanted a purpose-built ingest routing layer that can:
- optimize resource utilization globally,
- recompute routing based on real-time capacity and network state,
- encode routing policy and special cases,
- and replace HAProxy with custom software that can evolve with new ingest protocols.

## 3. The solution at a glance

```mermaid
flowchart LR
  B[Broadcaster] -->|RTMP/WebRTC| P[PoP: Intelligest media proxy]
  P -->|"routing query (stream properties)"| IRS["IRS (AWS, stateful)"]
  IRS -->|compute state| C[Capacitor]
  IRS -->|network state| W[The Well]
  IRS -->|"routing decision (origin + weights)"| P
  P -->|canonical protocol over backbone| O1[Origin DC 1]
  P -->|canonical protocol over backbone| O2[Origin DC 2]
  P -->|canonical protocol over backbone| O3[Origin DC 3]
```

📄 From the source: Intelligest splits ingest routing into a **PoP data plane** (media proxy) and a **central controller** (IRS). The proxy terminates broadcaster protocols and forwards streams; IRS decides the best origin(s) given policy, origin compute capacity, and backbone link status.

## 4. How it works — step by step

### Running example (concrete)
💭 Assumption / hypothetical: Broadcaster “Ava” starts a live stream from Frankfurt using RTMP at ~6 Mbps. The closest PoP is `FRA-PoP`. Twitch has origins `DUB-Origin` and `PAR-Origin`.

```mermaid
sequenceDiagram
  participant Br as Broadcaster (Ava)
  participant Mp as Media proxy (FRA-PoP)
  participant Irs as IRS
  participant Cap as Capacitor
  participant Well as The Well
  participant Dub as Origin (DUB-Origin)

  Br->>Mp: Connect and publish stream (RTMP)
  Mp->>Mp: Terminate RTMP, extract properties (channelId, bitrate, protocol)
  Mp->>Irs: RouteRequest(channelId, streamProps, pop=FRA)
  Irs->>Cap: Get origin compute capacity snapshot
  Irs->>Well: Get backbone link status snapshot
  Irs->>Irs: Apply rules, then compute decision (randomized greedy)
  Irs->>Mp: RouteDecision(origin=DUB, weights, TTL)
  Mp->>Dub: Forward stream over backbone (canonical protocol)
```

### Numbered flow (what happens operationally)
1. **Session starts at the edge:** Ava connects to `FRA-PoP` and begins publishing a stream.
2. **Media proxy parses stream properties:** It learns identifiers (channel), protocol (RTMP), and operational properties (e.g., bitrate).
3. **Proxy asks IRS for a decision:** The query contains enough info for policy rules (pinning, co-location) and for capacity-aware routing.
4. **IRS builds a real-time feasible set:** It consults Capacitor (compute) and The Well (network) to filter out overloaded or unavailable origins/paths.
5. **IRS picks an origin (and possibly fractions):** It uses rule-based routing first, then a heuristic that tries to maximize global utilization while respecting thresholds.
6. **Media proxy forwards the bytes:** The media proxy establishes/maintains a data-plane path to the chosen origin over Twitch’s backbone.
7. **If capacity changes:** New incoming streams can be directed to different origins; existing streams may continue where they are (the post only claims “direct new live video streams” during failure).

## 5. Deep dive — internals

### Intelligest media proxy (PoP data plane)
**In simple terms:** It’s Twitch’s ingest gateway at the edge: accept many broadcaster protocols, turn them into one internal form, and forward the stream to the origin IRS chooses.

📄 From the source: The proxy runs in each PoP and terminates streams, extracts properties, and queries IRS for routing.

🧠 Engineering knowledge: A media proxy for live ingest typically needs:
- stable long-lived TCP/UDP handling,
- buffering/backpressure logic,
- per-session state (authentication, channel identity, bitrates),
- and failure handling (reconnects, retries, fast failover rules).

Recreated “PoP gateway” picture (conceptual):

```mermaid
flowchart TD
  subgraph POP["PoP (edge site)"]
    L[Listener: RTMP/WebRTC] --> S[Session manager]
    S --> M[Stream metadata extractor]
    M --> Q[IRS query client]
    Q --> R[Routing cache]
    S --> F["Forwarder (canonical protocol)"]
    R --> F
  end
  F -->|backbone| OR[Origin]
```

💭 Assumption / hypothetical: The proxy caches routing responses briefly (TTL) to avoid querying IRS for every packet; it likely queries per stream/session or at key session events (start, restart).

### IRS (Intelligest Routing Service) as a policy + optimization engine
**In simple terms:** IRS is the “brain” that decides where each stream should go, combining (a) operator policy rules and (b) resource-aware optimization.

📄 From the source: IRS is stateful, runs in AWS, and supports rule-based routing such as pinning channels to origins and co-locating related feeds.

🧠 Engineering knowledge: “Stateful” here likely means IRS maintains:
- current policy configuration (rules),
- a view of origin/link capacities (from Capacitor/The Well),
- and possibly current allocations/commitments (how much load has been assigned recently).

Rule evaluation sketch:

```mermaid
flowchart LR
  Req[RouteRequest] --> Rules{Any rule matches?}
  Rules -->|yes| Pin[Return pinned or co-located origin set]
  Rules -->|no| Opt[Compute decision from capacity and network]
  Pin --> Resp[RouteDecision]
  Opt --> Resp
```

Key insight: **Policy beats optimization.** If a channel must go to a particular origin (special processing), IRS must respect that even if it reduces utilization optimality.

### Offline optimization: why it helps, and why it’s limited
**In simple terms:** If demand is predictable (daily cycles), you can precompute a good “fractional” routing plan that keeps everything well utilized.

📄 From the source: They solve the utilization optimization **offline** using historical demand and then update IRS’s routing configuration.

Recreated offline loop (controller configuration):

```mermaid
flowchart LR
  Hist[Historical PoP ingest demand] --> Solver[Offline optimization solver]
  Solver --> Plan[Routing fractions per PoP and origin]
  Plan --> IRSConf[IRS routing configuration]
  IRSConf --> IRS[IRS runtime decisions]
```

#### A minimal mathematical model (faithful to the text)
Let:
- \(p \in \text{PoPs}\), \(o \in \text{Origins}\)
- \(d_p\) = ingest demand arriving at PoP \(p\) (streams or normalized load units)
- \(x_{p,o} \in [0,1]\) = fraction of PoP \(p\)’s demand routed to origin \(o\)
- \(C_o\) = compute capacity threshold for origin \(o\)
- \(B_{p,o}\) = backbone capacity threshold on the path from \(p\) to \(o\)

Constraints:
- For each PoP \(p\): \(\sum_o x_{p,o} = 1\)
- For each origin \(o\): \(\sum_p d_p \cdot x_{p,o} \le C_o\)
- For each path/link: \(\sum_p d_p \cdot x_{p,o} \le B_{p,o}\) (conceptually; real backbones have shared links)

Objective (one plausible formalization of “maximize compute utilization”):
- maximize \(\sum_o \frac{\sum_p d_p x_{p,o}}{C_o}\) subject to thresholds

💭 Assumption / hypothetical: Twitch likely optimizes a weighted objective (utilization + latency + risk) rather than pure utilization, but the post only states utilization + thresholds.

📄 From the source (limitations): Offline solutions are static and require periodic re-solving; they cannot handle real-time failures or traffic surprises.

### Capacitor: tracking origin compute in real time
**In simple terms:** Capacitor tells IRS “how much transcoding or processing capacity is actually available right now in each origin”.

📄 From the source: Capacitor monitors compute resources in every origin and detects capacity fluctuations (e.g., compute offline due to maintenance).

Worked example (capacity normalization):

| Origin | Healthy transcode workers | Max workers | Available capacity ratio |
|---|---:|---:|---:|
| `DUB` | 800 | 1,000 | 0.80 |
| `PAR` | 950 | 1,000 | 0.95 |

💭 Assumption / hypothetical: Capacitor likely reports “available capacity” in normalized units (like “transcode slots”), and IRS uses thresholds (e.g., avoid routing above 0.90 planned load).

### The Well: tracking backbone link health in real time
**In simple terms:** The Well tells IRS “which network paths are healthy and how loaded they are”.

📄 From the source: The Well monitors the backbone network and provides link utilization and availability.

🧠 Engineering knowledge: For routing, you care about:
- **hard failures** (link down),
- **soft failures** (congestion, high packet loss),
- and **regional partitions** (a PoP can’t reach a region’s origins).

Table of the minimum signals IRS likely needs:

| Signal | Example | Why IRS needs it |
|---|---|---|
| Link availability | `FRA→DUB is down` | Don’t route new streams into a black hole. |
| Link utilization | `FRA→DUB at 92%` | Avoid crossing thresholds that would degrade QoS. |
| Effective capacity | `FRA→DUB 20 Gbps` | Convert stream bitrates into capacity consumption. |

### Real-time routing computation: randomized greedy
**In simple terms:** For each routing decision, IRS tries to place traffic on origins and paths that still have headroom, preferring options that improve overall utilization.

📄 From the source: With Capacitor + The Well, IRS computes routing decisions using a randomized greedy algorithm.

One plausible implementation pattern (kept abstract to avoid inventing Twitch internals):

```text
Inputs:
  - rules
  - current origin capacities (Capacitor)
  - current backbone capacities (The Well)
  - current demand or recent allocations

For each new stream:
  - If a rule pins or co-locates it, return the rule result (if feasible)
  - Otherwise:
      - Build a candidate list of origins that are reachable and under thresholds
      - Randomly shuffle top candidates (or sample) to avoid always picking the same one
      - Greedily pick the origin that:
          - keeps constraints satisfied, and
          - improves global compute utilization (and or reduces variance)
      - Return decision with TTL
```

🧠 Engineering knowledge: The “randomized” part is often critical:
- It reduces synchronization effects (everyone picking the same “best” origin).
- It spreads load and avoids hot spots.

### Failure handling: detecting “faulty origins” beyond simple health checks
**In simple terms:** An origin can be “bad” because compute is gone, or because the network path to it is degraded. IRS routes around that for new streams.

📄 From the source: HAProxy couldn’t detect complex failures like control-plane outages or backbone capacity loss; Intelligest can react when Capacitor/The Well reflect those failures.

Recreated detection-to-reroute flow:

```mermaid
flowchart TD
  Fail[Compute or network degradation] --> Sig[Capacitor or The Well signals change]
  Sig --> IRS[IRS updates feasible origin set]
  IRS --> New[New streams routed to unaffected origins]
  New --> Stabilize[Load stabilizes while impaired origin recovers]
```

What “route new streams away” implies:
- Existing streams may remain on the old origin to avoid disruption.
- New sessions avoid the impaired origin, reducing further impact and aiding recovery.

💭 Assumption / hypothetical: A full solution often adds “drain mode” where an origin is gradually shed by shifting new streams away and optionally migrating or restarting some existing ones if protocol allows.

### Protocol extensibility: why replacing HAProxy matters
**In simple terms:** A custom media proxy can embed protocol logic and evolve quickly; HAProxy is a general-purpose proxy not specialized for media ingest.

📄 From the source: The media proxy can terminate many protocols (RTMP, WebRTC) and forward via a canonical protocol inside Twitch.
📄 From the source: The implementation is modular; new streaming capabilities can be added as plug-in modules.

Recreated “modules” mental model:

```mermaid
flowchart LR
  subgraph MP["Media proxy"]
    Core[Core runtime] --> Mod1[RTMP module]
    Core --> Mod2[WebRTC module]
    Core --> Mod3[New capability module]
    Core --> Fwd[Canonical forwarder]
  end
```

### Edge prioritization + DiffServ (forward-looking)
**In simple terms:** Mark more important streams so the backbone can give them priority during contention.

📄 From the source: Intelligest edge can mark streams with an appropriate priority, and the backbone can use L3 Differentiated Services to deliver streams based on priority.

Recreated “mark then schedule” idea:

```mermaid
flowchart LR
  Mp[Media proxy] -->|classify stream| Mark[Set DSCP priority mark]
  Mark -->|backbone forwards| Net[Backbone QoS queues]
  Net -->|preferential delivery| Origin[Origin]
```

Worked example (priority classes):

| Stream class | Example | Priority mark (DSCP) |
|---|---|---|
| Premium | Special event, partner | 💭 Assumption / hypothetical: higher DSCP class |
| Standard | Typical stream | 💭 Assumption / hypothetical: default DSCP class |
| Background | Non-interactive ingest tasks | 💭 Assumption / hypothetical: lower DSCP class |

🧠 Engineering knowledge: DiffServ is only useful if the entire backbone honors the marking consistently (classification, queuing, policing), otherwise “priority” is just a bit set in a packet header.

## 6. Scaling & performance math

📄 From the source: The core economic idea is **global peak < sum of regional peaks**, so global routing reduces required “peak” capacity.

### Why regional static routing overprovisions (simple math)
💭 Assumption / hypothetical:
- Two regions with opposite peak times.
- Each region peaks at 100 units of ingest.
- Their peaks do not overlap (time-shifted).

If each region is statically tied to its own origin:
- You must provision **100 + 100 = 200 units** across two origins to survive each regional peak.

If you can route globally across both origins:
- At any instant, demand is ~100 units (one region is peaking while the other is low),
- so you only need ~100 units (plus headroom) available somewhere.

That is the structural utilization win Intelligest targets.

### Bottlenecks: compute vs backbone
🧠 Engineering knowledge: Live ingest routing is constrained by both:
- **Compute**: transcoding slots/CPU/GPU and I/O inside origins.
- **Network**: backbone bandwidth and congestion/loss.

IRS must satisfy both, so you often see a trade:
- sending more traffic to “compute-rich” origins might saturate backbone links,
- while “network-close” origins might be compute constrained.

### What changes at 10x / 100x
🧠 Engineering knowledge:
- At 10x scale, static configs become operationally brittle (manual tuning doesn’t keep up).
- At 100x scale, measurement freshness and control-plane reliability become first-order problems (a stale view causes systemic misrouting).

Practical implication: IRS needs fast, safe feedback loops (Capacitor/The Well) and conservative thresholds to prevent oscillations.

## 7. Design decisions & alternatives

### Why “PoP proxy + centralized controller” is a sensible split
📄 From the source: Media proxy is data plane; IRS is control plane.

🧠 Engineering knowledge:
- Keeping heavy media bytes local to PoPs avoids hairpinning.
- Centralizing routing logic enables consistent policy and global optimization.

### Alternatives (with tradeoffs)

| Approach | Pros | Cons | When it fits |
|---|---|---|---|
| Static PoP→origin mapping (old HAProxy model) | Simple, predictable | Wastes capacity, slow to react, weak failure semantics | Very small number of origins; low volatility |
| DNS-based steering | Easy rollout | Too coarse, caching effects, weak real-time control | Web request routing, not long-lived media sessions |
| Anycast / BGP steering | Fast failover at network layer | Hard to encode compute constraints/policy; can be opaque | Stateless services; simple “nearest healthy” routing |
| Central controller (IRS) + edge proxy | Global view, policy, capacity-aware, extensible | Control plane must be reliable; risk of oscillation | Large-scale multi-origin ingest with heterogenous capacity |
| Fully distributed edge-only decisions | No central dependency | Hard to maintain consistent global objective; can conflict | Smaller systems, or when global signals are unavailable |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Origin compute capacity loss | Capacitor shows reduced capacity | If not handled, origin overload, stream start failures | IRS routes new streams to other origins | Conservative thresholds, graceful draining |
| Backbone link congestion | The Well shows high utilization | Increased latency/loss, degraded QoS | IRS shifts new streams to alternate origins/paths | Capacity planning, traffic engineering |
| Backbone link down | The Well shows unavailability | Some PoPs cannot reach some origins | IRS removes those origins from candidates | Redundant links, fast detection |
| IRS outage | Control plane health checks | PoPs can’t get new routing decisions | Use cached decisions/last-known plan; fallback origin set | Multi-AZ deployment, caching, circuit breakers |
| Stale Capacitor/The Well data | Metrics lag | Misrouting and oscillations | Increase smoothing, TTLs, conservative routing | Better telemetry pipeline, guardrails |
| Bad rule config (pinning wrong origin) | Validation and monitoring | Hotspot, violates constraints | Roll back rule; IRS must enforce feasibility checks | Config review, staged rollout |
| Priority marking abuse | Auditing | Unfairness / starvation | Enforce policy and caps by class | Governance, rate limits |

## 9. Critical evaluation

### Strengths
- **Correctly global**: It attacks the structural inefficiency of regional peak provisioning.
- **Separation of concerns**: Media proxy (data plane) vs IRS (control/policy) is a clean architecture boundary.
- **Real-time adaptation**: Capacitor + The Well allow routing around compute/network failures without manual HAProxy changes.
- **Extensibility**: Modular edge proxy enables new protocols and features.

### Weaknesses / hidden assumptions
💭 Assumption / hypothetical (call-outs to watch in a real design review):
- **Decision quality depends on measurement freshness** (Capacitor/The Well). If those lag, routing can oscillate or overload.
- **Central controller blast radius**: IRS is a single logical component; outages or bad configs can impact all PoPs.
- **Session stickiness**: The post highlights routing of “new streams”; moving existing streams is harder and may limit response speed.

### Improvements you would probe for in an interview
🧠 Engineering knowledge:
- Add explicit anti-oscillation controls (hysteresis, smoothing windows, gradual shifts).
- Define “safe fallback mode” in PoPs (e.g., static plan + local failover list).
- Make routing decisions explainable (audit logs: why origin chosen).

## 10. Interview angle (Staff / Principal)

### How to present this design
Explain it as: “Global, capacity-aware ingest steering” with three pillars:
- **Edge termination + protocol normalization** (media proxy),
- **Global policy + routing computation** (IRS),
- **Real-time capacity signals** (Capacitor and The Well).

### Follow-up questions (with model answers)

**Q1: Why not keep HAProxy and just update configs faster?**  
Answer: HAProxy can forward traffic but isn’t designed to incorporate global compute + network constraints, complex failure semantics, and protocol extensibility. Intelligest adds a control plane (IRS) and real-time telemetry (Capacitor/The Well) to make decisions HAProxy can’t safely make.

**Q2: What does “maximize utilization under thresholds” really mean operationally?**  
Answer: Keep origins busy enough to avoid idle spend, but never push beyond safe headroom that would degrade QoS. Thresholds encode safety margins for uncertainty, spikes, and measurement lag.

**Q3: What’s the hardest reliability risk in this architecture?**  
Answer: Control-plane dependency and feedback-loop stability. If IRS or telemetry is wrong/stale, PoPs can misroute and create overload cascades. You mitigate with caching, fail-safe defaults, and anti-oscillation logic.

**Q4: Why use a randomized greedy algorithm instead of solving optimization continuously?**  
Answer: Continuous exact optimization can be too slow/complex for per-stream decisions, especially under rapidly changing state. A greedy heuristic can be fast, and randomness avoids synchronized “everyone picks the same best origin” behavior.

**Q5: How do you handle a partially degraded origin (not down, but struggling)?**  
Answer: Treat “available capacity” as a continuous signal (Capacitor), gradually reduce assignment rates, and avoid flapping with hysteresis. Route new streams away first; optionally drain existing sessions depending on protocol and business impact.

**Q6: How would you validate such a system in production?**  
Answer: Shadow routing decisions, canary PoPs, compare predicted vs actual utilization, and build SLOs around stream start success, rebuffering/latency, and routing decision latency/error rate.

### Common mistakes candidates make
- Treating this like stateless HTTP load balancing (ignoring session stickiness and media QoS).
- Focusing only on compute, ignoring backbone constraints (loss and congestion matter).
- Ignoring configuration and policy as first-class requirements (pinning/co-location).

## 11. Key insights & reusable patterns

- **Global pooling beats regional siloing** when demand peaks are time-shifted.
- **Control plane + data plane split** enables rapid evolution without moving heavy payloads.
- **Policy + optimization must coexist**: rule overrides are non-negotiable in real platforms.
- **Telemetry-driven routing** is only as good as measurement freshness and safety margins.

## 12. Common misconceptions

- “If utilization is 100%, it must be risky.”  
  Not necessarily: if they mean “at the peak we can use all provisioned compute” while still respecting per-origin thresholds and headroom, it can be safe. You need clarity on definitions.

- “Routing is only about latency.”  
  For live ingest, **compute capacity** and **backbone congestion** can dominate outcomes.

- “A central controller is always worse than distributed.”  
  Central control can be safer when you need a global view and consistent policy—if you engineer reliability and fallbacks.

## 13. Revision cheat sheet

- **Problem**: static PoP→origin routing wastes capacity and can’t react to failures/events.
- **Key idea**: route ingest globally to match **global peak**, not sum of regional peaks.
- **Components**: PoP media proxy (data plane), IRS (control plane), Capacitor (compute), The Well (network).
- **Algorithms**: offline optimization plan + real-time randomized greedy routing under thresholds.
- **Extras**: rule-based pinning/co-location, multi-protocol ingest, DiffServ prioritization.

## 14. Self-test questions

1) Why is “global peak” typically smaller than “sum of regional peaks”, and how does that translate into cost savings?
<details><summary>Answer</summary>
Because regions peak at different local times, their peaks don’t fully overlap. If routing is flexible, you can reuse capacity across regions instead of provisioning each origin for its local peak, reducing required total capacity for the same SLOs.
</details>

2) What’s the architectural difference between Intelligest’s media proxy and IRS?
<details><summary>Answer</summary>
Media proxy is the PoP data plane that terminates ingest and forwards bytes. IRS is the AWS control plane that computes which origin(s) to send to based on policy and capacity/network state.
</details>

3) Why do backbone constraints belong in the routing decision?
<details><summary>Answer</summary>
Even if an origin has compute, the path to it can be congested or unavailable. Routing that ignores the backbone can degrade QoS or fail stream starts due to loss/latency.
</details>

4) What makes “faulty origin” detection hard for HAProxy in this context?
<details><summary>Answer</summary>
Some failures are not simple TCP health check failures. Origins can be reachable but effectively unusable due to compute loss, control-plane issues, or degraded backbone capacity. Intelligest uses external telemetry to detect these.
</details>

5) Why might a system choose to “route new streams away” rather than moving existing streams?
<details><summary>Answer</summary>
Existing sessions are long-lived and moving them can interrupt the broadcaster or viewers. Routing new sessions away reduces additional load and stabilizes the system with less user disruption.
</details>

6) What operational risk does a randomized greedy algorithm help mitigate?
<details><summary>Answer</summary>
If every PoP deterministically picks the same “best” origin, you can create synchronized hot spots. Randomization spreads choices and reduces correlated load spikes.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Ingesting live video at global scale | 📰, TL;DR |
| About the Authors | Video Ingest team builds contribution/processing/playback edge | 📰 (top) |
| Abstract | Optimize compute/network efficiency for future growth and lower ops cost | 📰, §2, §6 |
| Overview: nearly a hundred PoPs | Twitch has ~100 PoPs connected by private backbone | 📰, Keywords, §1 PoPs |
| Overview: PoPs forward to origins | Ingest at PoPs, then send to origins for processing | 📰, §3 diagram |
| Overview: origins do transcoding | Origins host compute-heavy media transforms | 📰, Keywords |
| Overview: backbone improves QoS | Private backbone gives availability/latency/QoS vs public internet | 📰, §1 PoPs |
| History: single origin SV | Early Twitch had one origin and HAProxy at PoPs | 📰, §2 |
| History: forward to origin via backbone | HAProxy terminates at PoP and forwards to origin | 📰, §2 |
| Expansion: more origins | Added origins globally for proximity/capacity/availability | 📰, §2 |
| Challenge 1 | Static mapping causes cyclical under/over utilization; size for regional peaks vs global peak | 📰, §6 math |
| Challenge 2 | Static config can’t handle surge/events or fluctuations | 📰, §2 |
| Challenge 3 | Heterogeneous origin resources; hard to send right amounts; volatile demand | 📰, Keywords, §7 |
| Challenge 4 | Need detect faulty origin scenarios (control plane outage, backbone capacity loss); HAProxy can’t handle | 📰, §5 failure handling, §8 |
| Challenge 5 | Want custom PoP software to support multiple broadcaster protocols | 📰, Keywords, §5 protocol extensibility |
| Solution: retire HAProxy | Revamp PoP architecture and retire HAProxy | 📰, TL;DR, §7 |
| Solution: Intelligest components | Media proxy at PoPs + IRS in AWS | 📰, §3, §4 |
| Media proxy duties | Terminates streams, extracts properties, queries IRS, forwards to origins | 📰, §4, §5 media proxy |
| Canonical protocol | Media proxy can terminate many protocols and use canonical protocol in backbone | 📰, Keywords, §1 protocols, §5 |
| IRS duties | Stateful controller; computes routing decisions; rule-based routing | 📰, Keywords, §5 IRS |
| IRS non-goal | Does not control L3 routing of backbone | 📰, Keywords |
| Rule example: pin channels | Certain channels always to a particular origin | 📰, Keywords, §5 IRS |
| Rule example: co-locate feeds | Route related streams (primary/backup) to same origin | 📰, Keywords, §5 IRS |
| Optimization formulation | Given PoP demand, choose fractions to origins; maximize compute utilization; constrain network+compute | 📰, §5 offline optimization |
| Offline solve and update IRS | Solve offline with solver, update routing config in IRS | 📰, §5 offline optimization |
| Production result | Global compute utilization reaches 100% at peak times | 📰, TL;DR, §1 utilization |
| Offline limitation 1 | Static plan can’t handle unexpected patterns or real-time fluctuations | 📰, §5 offline optimization |
| Offline limitation 2 | Must re-solve periodically with latest demand | 📰, §5 offline optimization |
| Dynamic routing subsystems | Built Capacitor and The Well in AWS | 📰, Keywords, §5 |
| Capacitor | Tracks origin compute capacity; detects fluctuations | 📰, §5 Capacitor |
| The Well | Tracks backbone links utilization/availability | 📰, §5 The Well |
| IRS real-time view | IRS queries both to get real-time view | 📰, §4, §5 |
| Randomized greedy | IRS uses randomized greedy algorithm for routing decisions | 📰, §5 routing computation |
| Failure benefit | In origin failure, IRS directs new streams to unaffected origin | 📰, §5 failure handling, §8 |
| Extensible monitoring | Can extend to other failures (e.g., regional control plane outage) | 📰, §5 failure handling |
| What’s next: modular proxy | Plug-in modules accelerate new streaming capabilities | 📰, §5 protocol extensibility |
| What’s next: prioritization | Edge marks stream priority; backbone uses DiffServ | 📰, Keywords, §5 DiffServ |
| Closing | Ongoing work to improve live media tech with growing scale | 📰, §9 (evaluation context) |

## References

- Twitch Engineering Blog post: `https://blog.twitch.tv/en/2022/04/26/ingesting-live-video-streams-at-global-scale/`
- HAProxy documentation: `https://www.haproxy.org/`
- DiffServ (DSCP) overview (IETF RFC 2474): `https://www.rfc-editor.org/rfc/rfc2474`
