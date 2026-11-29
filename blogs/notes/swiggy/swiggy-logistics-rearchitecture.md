# Re-Architecting Swiggy’s logistics systems — Explained

> **Source:** [Re-Architecting Swiggy’s logistics systems](https://bytes.swiggy.com/re-architecting-swiggys-logistics-systems-ddf301a29fa0) · Swiggy Bytes · Feb 15, 2021
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** Source text was available locally, but the post’s images were not captured (Medium “click to view image” placeholders). Diagrams below are **reconstructed** from surrounding text and are therefore **approximate**. The post explicitly says the “Architecture Overview” will be covered in more detail in **future blog posts**, which are not included here.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Swiggy started as a hyperlocal food delivery company in 2014. By 2021, it had expanded into multiple “convenience” offerings (Stores/Instamart/Genie, etc.). The logistics platform now needs to power deliveries across all of these.

📄 From the source: The Delivery team had an older “Delivery monolith” that powered critical delivery use cases. Swiggy is described as a 3‑way marketplace (Consumer, Restaurant, Delivery executives), and the monolith owned about ~\(1/3\) of critical business logic.

📄 From the source: As the Delivery team grew, the “stack was forked and responsibilities were split” (they call out Conway’s law), but there was **no clean strategy** to decommission the monolith.

📄 From the source: They list three main difficulties with the monolith:
- **Maintainability**: low test coverage, high QA time, frequent regressions.
- **Scaling**: backed by MySQL and Redis clusters already near the peak of **vertical scaling**, with multiple issues when trying to partition data for **horizontal scaling**.
- **Extensibility**: it was built for hyperlocal food delivery, and it was “tediously difficult” to add new capabilities like “deliver anything” or to split a delivery into multiple legs.

📄 From the source: In July 2018, launching new verticals (Stores, Genie) forced a redesign direction. They set a vision statement: build a **multi‑tenant, multi‑service‑line logistics platform**.

📄 From the source: They define:
- **Multi‑tenant platform**: multiple tenants can use the platform with **logical isolation**.
- **Multi‑service‑line**: the platform can execute jobs for multiple service lines (examples: Food, Stores, Genie).

📄 From the source: Achieving that vision required a “paradigm shift” in how deliveries were modeled.

📄 From the source: In the legacy monolith model, for each consumer order they created a “delivery order” and drove it through a state machine. The post shows a diagram for this, but the image isn’t included in the cached text.

📄 From the source: They list limitations of that model:
- A delivery order implicitly represented a **two‑leg** pickup → drop job, so **multi‑leg** delivery wasn’t possible.
- The delivery order was **not breakable**, so multi‑leg delivery / **hub & spoke** delivery wasn’t possible.
- It was hard to model **sub‑states**, for example: after reaching pickup, the partner might need to shop for items, confirm alternatives with the customer, and pay for items.

📄 From the source: They introduced a “platform paradigm” with explicit entities:
- **Task**: unbreakable work that can be performed by the delivery partner (examples: PickUp, Drop, Click photo).
- **Job**: a client request for a sequence of tasks to be performed.
- **Job_leg**: a component of a Job executed by a single delivery executive.
- **Trip**: a sequence of tasks assigned to the delivery executive.

📄 From the source: For a basic single delivery, a Job has two tasks (PICK_UP and DROP) and both map to a single Trip. A delivery executive is assigned to the Trip, and they update each task’s arrived/completed statuses in order.

📄 From the source: The platform can **merge multiple trips**. A delivery executive assigned to a trip executes tasks in the system-provided sequence. The post includes an image of state transitions for a two-order trip, but that image is not captured.

📄 From the source: The platform can **fission (break) jobs into multiple legs**. By combining fission and merge, they can execute deliveries in a **hub & spoke** model (diagram image missing).

📄 From the source: Architecture overview: they implemented an **event‑driven, service‑oriented, multi‑tier** architecture with services grouped into three stacked tiers:
- **Utility** tier: services that serve a single (or related group of) utilities.
- **Platform** tier: services that abstract core logistics platform functionality.
- **Service** tier: services that extend platform functions to provide service line customization.

📄 From the source: They call out that they will cover this architecture in more detail in future posts.

📄 From the source: Impact: this paradigm shift “unlocked” capabilities and made launching new offerings easier. Examples:
- **Single leg task** jobs (example: sending a delivery executive to a high-volume restaurant cluster based on demand prediction for a time slot).
- **Tasks requiring different skill sets and multiple tasks** (including transactions and proof-of-delivery photo). They mention Swiggy Genie and Instamart were launched using the platform.
- Future avenues listed: round trips (A → B → A, example spectacles repair), scheduled delivery/subscription offerings, inter- and intra-city deliveries, and multi pit-stop jobs.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Hyperlocal delivery | Delivering items within a small geographic radius with tight latency expectations and many concurrent orders. |
| Convenience enabler | Swiggy’s broader business framing: not only restaurant food, but “deliver anything” services (Stores/Instamart/Genie). |
| 3-way marketplace | Swiggy’s market has three parties: consumer, merchant (restaurant/store), and delivery executive (DE). |
| Delivery monolith | The legacy, centralized logistics service that owned a large fraction of delivery business logic. |
| Conway’s law | System structure tends to mirror org structure, here leading to forks/splits without a clean decommission plan. |
| Decommission | Removing legacy responsibilities safely (migrate traffic/state, then delete code/infra). |
| Test coverage, regression | Low test coverage increases QA burden and makes regressions (breaking existing behavior) more likely. |
| Vertical scaling, horizontal scaling, partitioning (sharding) | Vertical scaling makes one node bigger; horizontal scaling adds nodes and needs partitioning to split data/load by key. |
| MySQL | The monolith’s backing store per the post; a relational DB with strong transactional semantics. |
| Redis | The monolith’s cache/fast store per the post; in-memory key/value with optional persistence. |
| Extensibility | How easily the system can support new product shapes (multi-leg, new task types, new service lines). |
| Multi-tenant, tenant, logical isolation | One platform serves multiple internal “customers” (tenants) with tenant-scoped data/control so they don’t interfere. |
| Service line | A business category using logistics, e.g. Food vs Stores vs Genie. |
| Delivery order | Legacy monolith concept: one entity per consumer order, modeled as an implicit pickup+drop. |
| State machine | A model where an entity transitions through named states in response to events (arrived, completed, cancelled). |
| Sub-state | A finer-grained state inside a broader stage (e.g., “at pickup” includes shopping/payment/photo). |
| Platform paradigm | Swiggy’s new modeling approach: Task/Job/Job_leg/Trip to support multi-leg and customization. |
| Task | Unbreakable unit of work for a delivery executive (pickup, drop, click photo). |
| Job | Client request describing a sequence of tasks to accomplish one “delivery intent.” |
| Job_leg | Portion of a Job executed by a single delivery executive (supports multi-executive, hub/spoke). |
| Trip | A sequence of tasks assigned to a delivery executive; a DE “works a trip.” |
| Delivery Executive (DE) | Swiggy’s courier/driver, assigned to trips and completing tasks in order. |
| PICK_UP task | Task type representing collecting an item from a pickup location. |
| DROP task | Task type representing delivering an item to a drop location. |
| Merged trip | Combining multiple trips (or tasks from multiple jobs) into one execution plan for one DE. |
| Fission | Breaking a job into multiple legs (multi-DE or hub/spoke). |
| Hub & spoke | Logistics pattern routing items through intermediate hubs (spokes connect endpoints to hubs). |
| Event-driven architecture, service-oriented architecture, multi-tier architecture | Decompose into services, communicate via events, and group responsibilities into layers to reduce coupling and improve scaling. |
| Utility tier, platform tier, service tier | Utility = reusable helpers, platform = core logistics primitives, service = service-line customization on top. |
| Demand prediction | Forecasting demand; used in the post’s example for sending DEs to restaurant clusters. |
| Proof of delivery (PoD) | Evidence captured at delivery time (e.g., photo), modeled as its own task type. |
| Round trip order | A job that returns to origin (A → B → A), e.g. drop off for repair then return. |
| Scheduled/subscription delivery | Time-windowed deliveries, possibly recurring, requiring time-window planning and recurring job creation. |
| Pit stop (multi-stop route) | Intermediate stops between origin and final destination (multi-stop execution). |

## TL;DR (5 bullets max)

- **Swiggy replaced a legacy delivery monolith** with a platform model that separates “what needs doing” (Tasks/Jobs) from “who does it and in what route” (Trips).  
- **The key unlock was breakability and composability**: jobs can be fissioned into legs and trips can be merged, enabling multi-leg and hub-and-spoke deliveries.  
- **The new architecture aims for multi-tenant, multi-service-line logistics**, so different business lines can share platform primitives without tight coupling.  
- **They moved toward an event-driven, service-oriented, 3-tier stack** (utility/platform/service) to improve maintainability, scalability, and extensibility.  
- **New capabilities** include single-leg jobs, richer task sub-states (shopping/payment/PoD), and future patterns like round trips and scheduled deliveries.  

## 1. Prerequisites — concepts you need first

### Multi-tenant platforms and logical isolation
**What it is:** One platform instance serves multiple “tenants,” while keeping each tenant’s data and behavior isolated.  
**Why it matters here:** Swiggy wants “multi-service-line” logistics; each service line behaves like a tenant.  
**How it works (worked example):**  
💭 Assumption / hypothetical: Suppose Food and Genie are tenants. Store each job with `(tenant_id, job_id)` and enforce:
- reads must include `tenant_id`
- authorization checks use `tenant_id`
- rate limits and quotas can be per-tenant  
This prevents a Genie job query from accidentally returning Food jobs.

### Domain modeling: separating intent, steps, and execution
**What it is:** Modeling “what needs to happen” separately from “how it is executed” so the system can change execution without changing intent.  
**Why it matters here:** The monolith’s “delivery order” fused everything, making multi-leg and sub-states hard.  
**How it works (worked example):** A grocery delivery intent becomes a Job (intent) containing Tasks (steps). A Trip is the execution plan for one DE; it can include tasks from multiple jobs.

### State machines for operational workflows
**What it is:** A lifecycle where entities move between discrete states based on events, with rules for allowed transitions.  
**Why it matters here:** Logistics is eventful (arrived, picked, dropped, cancelled). Modeling this explicitly reduces ambiguity and bugs.  
**How it works (worked example):**  
Task states: `CREATED -> ARRIVED -> COMPLETED`, with `CANCELLED` as a terminal alternative. Transitions are driven by DE app events and validated server-side.

### Event-driven architecture (EDA)
**What it is:** Services communicate through events (state changes) rather than direct synchronous calls for every interaction.  
**Why it matters here:** Splitting a monolith into services without exploding coupling often needs asynchronous event propagation.  
**How it works (worked example):** When a task completes, the Task service emits `task.completed`. Downstream services update analytics, customer notifications, billing, and allocation independently.

### Trip merging and job fission (break into legs)
**What it is:** Merging combines work for efficiency; fission splits work for feasibility.  
**Why it matters here:** The post explicitly calls out merge and fission as core capabilities and as the path to hub-and-spoke.  
**How it works (worked example):**  
- Merge: DE route can be `pickup A -> pickup B -> drop A -> drop B`.  
- Fission: Job splits into two legs: merchant → hub (DE1), hub → customer (DE2).

### Hub & spoke logistics
**What it is:** A routing topology where many endpoints (“spokes”) connect to one or more intermediate hubs. Work is split into legs that terminate at hubs, and hubs consolidate, sort, and dispatch.  
**Why it matters here:** The blog’s legacy “delivery order” was not breakable. Hub & spoke fundamentally requires breakability, because “store → customer” becomes at least two legs (store → hub, hub → customer).  
**How it works (worked example):**  
💭 Assumption / hypothetical: Two stores `S1`, `S2` deliver to three customers `C1..C3` in the same neighborhood.
- Without hubs, you might need 5 direct legs: `S1→C1`, `S1→C2`, `S2→C2`, `S2→C3`, `S2→C1`.
- With a hub `H1`, you can consolidate inbound legs to `H1`, then batch outbound: inbound `S1→H1`, `S2→H1`; outbound `H1→C1`, `H1→C2`, `H1→C3`.  
In the platform model, each arrow is a **Job_leg**, and each leg is turned into a **Trip** for one DE.

```mermaid
flowchart LR
  S1["Store S1"] --> H1["Hub H1"]
  S2["Store S2"] --> H1
  H1 --> C1["Customer C1"]
  H1 --> C2["Customer C2"]
  H1 --> C3["Customer C3"]
```

## 2. The problem

📄 From the source: Swiggy’s legacy “Delivery monolith” was foundational and owned a large fraction of business logic. Over time, partial forks happened as the team grew, but without a clean decommission plan.

### Requirements (functional)
📄 From the source:
- Support deliveries beyond food (Stores/Instamart/Genie and more).
- Support **multi-leg** deliveries and hub-and-spoke routing.
- Support richer **sub-states** and task flows (shopping, customer approval, payments, proof-of-delivery).
- Support **merged trips** (one DE executing multiple orders efficiently).

### Requirements (non-functional)
📄 From the source:
- Improve maintainability (higher confidence changes, less QA/regressions).
- Scale beyond vertical limits of MySQL/Redis clusters.
- Increase extensibility for future offerings (scheduled, subscription, inter/intra-city, multi stop).

### Why the previous architecture broke
📄 From the source:
- A “delivery order” was implicitly a 2-step pickup+drop; not breakable.
- Data scaling was constrained by monolithic ownership and hard-to-partition datasets.
- Workflow complexity (sub-states) didn’t fit cleanly in the legacy model.

🧠 Engineering knowledge: The deeper issue is that a monolith typically bakes assumptions into both code and data model. When the domain changes (multi-service-line, multi-leg), refactoring “through” a monolith often creates cross-cutting changes, making regressions and scaling issues worse.

## 3. The solution at a glance

📄 From the source: Swiggy introduced a new logistics platform paradigm (Task/Job/Job_leg/Trip) and built an event-driven, service-oriented, 3-tier service architecture (utility/platform/service).

```mermaid
flowchart TD
  %% Reconstructed from text; images missing in cached source.
  subgraph UtilityTier["Utility tier (reusable utilities)"]
    U1["Geo/Maps utility (example)"]
    U2["Identity/Auth utility (example)"]
    U3["Notification utility (example)"]
  end

  subgraph PlatformTier["Platform tier (core logistics)"]
    P1["Job service (Job + Job_leg)"]
    P2["Task service (Task definitions + states)"]
    P3["Trip service (DE assignment + ordered execution)"]
    P4["Merge/Fission orchestration (capability)"]
  end

  subgraph ServiceTier["Service tier (service-line customization)"]
    S1["Food logistics adapter"]
    S2["Stores/Instamart adapter"]
    S3["Genie adapter"]
  end

  Bus["Event bus (events: task updated, trip created, job fissioned)"]

  S1 --> P1
  S2 --> P1
  S3 --> P1

  P1 --> P2
  P1 --> P3
  P4 --> P1

  P1 <--> Bus
  P2 <--> Bus
  P3 <--> Bus

  P1 --> U1
  P3 --> U1
  P1 --> U2
  P2 --> U3
```

One-paragraph explanation: Service-line systems (Food/Stores/Genie) create Jobs that describe the required Tasks. Platform services translate these into Trips assigned to delivery executives. Utility services provide shared functionality. State changes are propagated through events so different services can react without tight synchronous coupling.

## 4. How it works — step by step

### Running example (concrete)
💭 Assumption / hypothetical: A customer places two orders:
- Order `F-101` (Food): pick up from Restaurant R1, drop to Customer C1.
- Order `S-202` (Stores): pick up from Store S1, drop to Customer C1.

We’ll show (a) a single-order flow, then (b) a merged-trip flow.

### Step-by-step flow (single order)
1. **Service tier creates Job**: Food adapter creates Job `J-F-101` with tasks `[PICK_UP@R1, DROP@C1]`.  
2. **Platform assigns Job_leg**: Platform decides one DE can do it, so creates one `job_leg` representing that DE execution.  
3. **Trip is created**: Trip service creates Trip `T-9001` containing the ordered tasks for that DE.  
4. **DE executes tasks**: DE arrives at pickup, marks task `ARRIVED`, then `COMPLETED`. Later at drop, marks `ARRIVED`, then `COMPLETED`.  
5. **Events fan out**: each state update emits events so other systems (notifications, analytics, billing) can react.

### Sequence diagram (single order)
```mermaid
sequenceDiagram
  participant Client as ServiceLine client
  participant JobSvc as Job service
  participant TaskSvc as Task service
  participant TripSvc as Trip service
  participant DEApp as DE app
  participant Bus as Event bus

  Client->>JobSvc: Create Job J-F-101 with tasks [PICK_UP, DROP]
  JobSvc->>TaskSvc: Create Task records for J-F-101
  JobSvc->>TripSvc: Request Trip for job_leg
  TripSvc->>Bus: Emit trip.created
  DEApp->>TripSvc: Accept Trip T-9001
  DEApp->>TaskSvc: Update PICK_UP to ARRIVED
  TaskSvc->>Bus: Emit task.updated
  DEApp->>TaskSvc: Update PICK_UP to COMPLETED
  TaskSvc->>Bus: Emit task.completed
  DEApp->>TaskSvc: Update DROP to ARRIVED
  TaskSvc->>Bus: Emit task.updated
  DEApp->>TaskSvc: Update DROP to COMPLETED
  TaskSvc->>Bus: Emit task.completed
```

### Reconstructed diagrams from the blog (images missing)

#### Legacy “delivery order” state machine (approximate)
📄 From the source: A delivery order existed per consumer order and had a state machine, but the diagram is missing from the cached text.  
💭 Assumption / hypothetical: Below is a typical 2-leg pickup/drop lifecycle that matches the text’s description (arrival + completion for pickup and drop).

```mermaid
flowchart TD
  A["Delivery order CREATED"] --> B["Assigned to DE"]
  B --> C["At PICK_UP: ARRIVED"]
  C --> D["At PICK_UP: COMPLETED (picked)"]
  D --> E["At DROP: ARRIVED"]
  E --> F["At DROP: COMPLETED (delivered)"]
  F --> G["CLOSED"]
  B -.-> X["CANCELLED"]
  C -.-> X
  D -.-> X
  E -.-> X
```

What this hides (and why it hurts): “shopping for items, confirm alternatives, pay” are sub-states that don’t fit cleanly if “delivery order” is a single rigid entity.

#### Platform paradigm: Job vs Trip (client view vs DE view)
📄 From the source: Job is the client’s sequence of tasks; Trip is the DE’s assigned sequence.  

```mermaid
flowchart LR
  Client["Client (service line)"] -->|"creates"| Job["Job\n(sequence of Tasks)"]
  Job -->|"contains"| T1["Task: PICK_UP"]
  Job -->|"contains"| T2["Task: DROP"]

  Job -->|"split into"| Leg["Job_leg\n(executed by one DE)"]
  Leg -->|"materializes into"| Trip["Trip\n(ordered Tasks for one DE)"]
  Trip -->|"assigned to"| DE["Delivery Executive"]
  DE -->|"executes in order"| Trip
```

## 5. Deep dive — internals

### Task (the atomic unit)
In simple terms: A **Task** is the smallest unit you can’t break further. If you need more detail, you add more tasks (or richer task sub-states), not “half a task.”

📄 From the source: Examples include PickUp, Drop, Click photo.

💭 Assumption / hypothetical: Minimal task schema (fields you need to make the model work).

| Field | Example | Why it exists |
|---|---:|---|
| `task_id` | `TASK-1` | Stable identifier for updates and idempotency. |
| `job_id` | `J-F-101` | Link back to intent. |
| `type` | `PICK_UP` | Drives UI and validation. |
| `location` | `R1` | Where “arrived” is evaluated. |
| `state` | `ARRIVED` | Controls allowed transitions. |
| `sequence_no` | 1 | Enforces ordering in a trip. |
| `requires_proof` | true | PoD photo task or attachment. |

🧠 Engineering knowledge: When tasks are atomic, you can:
- insert new steps (e.g., `SHOP`, `PAY`) between arrival and completion
- reuse primitives across service lines
- validate transitions server-side to prevent inconsistent states

### Job (the intent)
In simple terms: A **Job** is a request that says “here’s the set/sequence of tasks that must happen,” without committing to which courier will do it or whether it will be split.

📄 From the source: Job is a client request for the sequence of tasks to be performed.

💭 Assumption / hypothetical: A Job can represent a DAG (branching) in advanced cases, but the blog examples are simple sequences. So model it as an ordered list first, upgrade to DAG later if needed.

```mermaid
flowchart TD
  Job["Job J-F-101"] --> T1["Task 1: PICK_UP @R1"]
  T1 --> T2["Task 2: DROP @C1"]
```

### Job_leg (how breakability is expressed)
In simple terms: A **Job_leg** is how the platform says “this slice of the job will be executed by one DE.”

📄 From the source: A Job_leg is a component of Job executed by a single delivery executive.

Why this matters:
- Multi-leg delivery becomes natural: one Job → many legs.
- Hub & spoke is just legs with an intermediate hub.

💭 Assumption / hypothetical (worked example): Break a grocery job into two legs.
- Leg 1: store → hub
- Leg 2: hub → customer

```mermaid
flowchart LR
  Job["Job J-S-202"] --> L1["Job_leg 1: S1 -> HUB"]
  Job --> L2["Job_leg 2: HUB -> C1"]
  L1 --> Trip1["Trip T-9101 (DE-A)"]
  L2 --> Trip2["Trip T-9102 (DE-B)"]
```

### Trip (the DE execution plan)
In simple terms: A **Trip** is “what a DE sees and does,” an ordered list of tasks they must execute.

📄 From the source: Trip is a sequence of tasks assigned to the delivery executive.

Trip needs two kinds of correctness:
- **Safety**: a DE should not be able to complete DROP before PICK_UP.
- **Liveness**: tasks should progress; systems must handle retries, offline devices, late events.

🧠 Engineering knowledge (worked example: ordering constraints):  
If Trip has tasks [PICK_UP A, DROP A], server-side validation can enforce:
- allowed next task is the one with smallest `sequence_no` whose prerequisites are satisfied
- “arrived” is only valid near the task’s geo-fence

### Merging trips (efficiency)
In simple terms: Merging is turning multiple “jobs” into one DE route by interleaving tasks in a safe order.

📄 From the source: Platform can merge multiple trips, and the DE executes tasks in the provided sequence. The blog shows a 2-order transition diagram that’s not available here.

💭 Assumption / hypothetical: A concrete merged trip for two jobs `J-F-101` and `J-S-202`.

```mermaid
flowchart TD
  Trip["Trip T-9200 (DE-X)"] --> A1["PICK_UP @R1 (J-F-101)"]
  A1 --> B1["PICK_UP @S1 (J-S-202)"]
  B1 --> A2["DROP @C1 (J-F-101)"]
  A2 --> B2["DROP @C1 (J-S-202)"]
```

🧠 Engineering knowledge: Merge is where complexity hides.
- You need feasibility checks (time windows, capacity, SLA, cold-chain, payments, skill set).
- You need conflict-free updates (two jobs share one DE timeline).
- You need robust cancellation semantics (cancel one job without breaking the whole trip).

### Fission + hub & spoke (feasibility)
In simple terms: Fission splits a job so different DEs (or different stages) can handle different legs. Hub & spoke is a structured way to do that at scale.

📄 From the source: Platform can fission (break) jobs into multiple legs, and can use fission+merge to execute hub & spoke.

💭 Assumption / hypothetical: Hub & spoke with merge at the hub.

```mermaid
flowchart LR
  subgraph SpokesIn["Inbound spokes"]
    S1["Store S1"] --> H["Hub H1"]
    R1["Restaurant R1"] --> H
  end

  subgraph SpokesOut["Outbound spokes"]
    H --> C1["Customer C1"]
    H --> C2["Customer C2"]
  end

  %% Legs and trips (illustrative)
  S1 -. "Job_leg: S1->H1 (DE-A)" .-> H
  R1 -. "Job_leg: R1->H1 (DE-B)" .-> H
  H -. "Job_leg: H1->C1 (DE-C)" .-> C1
  H -. "Job_leg: H1->C2 (DE-D)" .-> C2
```

🧠 Engineering knowledge: Hub & spoke tends to need strong operational tooling:
- buffering and inventory at the hub (even if transient)
- reconciliation of handoffs (proof of transfer, timestamps)
- failure handling when an inbound leg is late or missing

### Three-tier service architecture (why tiers help)
In simple terms: Tiers are about **responsibility boundaries**. Utility is reusable, platform is core primitives, service is customization. That reduces “everything depends on everything.”

📄 From the source: Swiggy implemented event-driven service-oriented multi-tier architecture with tiers Utility/Platform/Service.

🧠 Engineering knowledge: Typical responsibilities (illustrative; not claimed to be Swiggy’s exact set):
- Utility: geo, identity, notifications, feature flags
- Platform: task lifecycle, trip management, allocation/orchestration, merge/fission engine
- Service: Food-specific rules (prep-time constraints), Instamart-specific rules (shopping/payment), Genie-specific rules (different PoD)

```mermaid
flowchart TD
  %% Visual inside this deep-dive subsection (rules-of-dependency view)
  S["Service tier\n(Food, Stores, Genie adapters)"] --> P["Platform tier\n(Jobs, Tasks, Trips, Merge/Fission)"]
  P --> U["Utility tier\n(Geo, Identity, Notifications, Feature flags)"]
  S -. "publish/consume events" .-> E["Event bus"]
  P -. "publish/consume events" .-> E
  U -. "optional events" .-> E
```

💭 Assumption / hypothetical (worked example): How “customization” can stay in the service tier without changing platform primitives.

| Service line | What’s custom | How it can be expressed using platform primitives |
|---|---|---|
| Food | Prep-time and restaurant pickup constraints | Create Job with tasks `[PICK_UP, DROP]` plus timing constraints metadata |
| Instamart/Stores | Shopping + payment + PoD | Create Job with tasks like `[PICK_UP, SHOP, PAY, DROP, CLICK_PHOTO]` |
| Genie | Different PoD and transaction patterns | Choose different task templates and validation rules per task type |

## 6. Scaling & performance math

📄 From the source: Legacy scaling issues included MySQL/Redis vertical scaling limits and partitioning difficulties.

💭 Assumption / hypothetical: Back-of-envelope to illustrate why partitioning matters.
- Daily deliveries: 5,000,000
- Peak window: 3 hours with 35% of volume
- Status updates per delivery: 8 (arrived/completed across pickup/drop plus a couple extra)

Compute peak update rate:
- Deliveries in peak: \(5{,}000{,}000 \times 0.35 = 1{,}750{,}000\)
- Updates in peak: \(1{,}750{,}000 \times 8 = 14{,}000{,}000\)
- Peak seconds: \(3 \times 3600 = 10{,}800\)
- Updates/sec: \(14{,}000{,}000 / 10{,}800 \approx 1296\) updates/sec

Why monolith hurts at this scale:
- One service owns too many write hotspots (orders, assignments, state changes).
- Sharding is hard when the data model is “one big entity” with many cross-cutting queries.

How the new model helps (conceptually):
- Partition by stable keys: `tenant_id`, `trip_id`, or `de_id` for DE-facing operations.
- Use events to reduce synchronous fan-out; one write emits events, consumers scale independently.

At 10x / 100x (what changes):
- **10x**: event ingestion and consumer lag become primary risks; you need backpressure and replay.  
- **100x**: hot partitions are guaranteed if the partition key is wrong; you need adaptive sharding and careful key design (e.g., include region/city and time bucketing).

## 7. Design decisions & alternatives

📄 From the source: Swiggy chose a platform paradigm (Task/Job/Job_leg/Trip) and an event-driven, service-oriented, multi-tier service architecture.

### Why Task/Job/Trip vs “DeliveryOrder” monolith entity
| Choice | Pros | Cons | When to choose |
|---|---|---|---|
| DeliveryOrder as one entity | Simple to reason about for one product | Rigid, hard to model sub-states and multi-leg | Single service line with stable workflow |
| Task/Job/Job_leg/Trip | Extensible, supports merge/fission, clearer ownership | More entities, more operational complexity | Multi-product logistics with evolving workflows |

### Event-driven vs synchronous orchestration
| Choice | Pros | Cons | When to choose |
|---|---|---|---|
| Synchronous calls everywhere | Easier immediate consistency | Tight coupling, cascading failures | Small system or very strict coupling needed |
| Event-driven (EDA) | Loose coupling, scalable consumers, replay | Event ordering, duplication, eventual consistency | Large distributed systems with many downstream reactions |

## 8. Failure scenarios & operations

🧠 Engineering knowledge: Once you add merge/fission and EDA, failures shift from “one service down” to “partial progress with retries and replays.”

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| DE app sends duplicate state update | Idempotency key or version conflict | Double transitions, wrong metrics | Deduplicate by `(task_id, event_id)` | Idempotency tokens, optimistic concurrency |
| Out-of-order task events | Validation rejects invalid transition | Trip appears stuck | Reorder by sequence, replay from durable log | Include sequence numbers, enforce state machine |
| Cancel one job in a merged trip | Job cancelled but trip still active | DE confusion, SLA issues | Recompute remaining route, remove cancelled tasks | Route recomputation pipeline, clear UI semantics |
| Fission handoff missing at hub | Hub reconciliation detects missing item | Downstream leg cannot start | Escalate, reassign, or cancel | Proof-of-transfer task, monitoring at hubs |
| Event bus consumer lag | Lag metrics, delayed projections | Late notifications, stale views | Scale consumers, replay | Backpressure, autoscaling, dead-letter queues |
| Hot partition for a city/time | Elevated latency on one shard | Delayed updates for that region | Split shard, rehash | Choose better partition keys, time bucketing |

## 9. Critical evaluation

**Strengths**
- 📄 From the source: Breakability (job legs) and composability (merge) unlock new business models.
- 🧠 Engineering knowledge: Clear primitives reduce “special cases” and simplify adding new workflows as sequences of tasks.

**Weaknesses / hidden assumptions**
- 💭 Assumption / hypothetical: Merge/fission algorithms can become the real bottleneck (optimization under constraints). The blog doesn’t describe how they compute sequences.
- 🧠 Engineering knowledge: Event-driven systems require rigorous operational discipline (schemas, versioning, replay safety).

**Improvements to consider**
- Formalize state machines per task type and generate validators from specs.
- Treat “handoff” as a first-class task in hub-and-spoke to improve auditability.
- Make multi-tenant isolation explicit in storage and observability (per-tenant SLOs).

## 10. Interview angle (Staff / Principal)

### How to present this design
Explain it as a domain-model refactor plus architecture modernization:
- Old model: one “delivery order” entity with an implicit 2-leg workflow.
- New model: explicit primitives (Task/Job/Job_leg/Trip) enabling merge, fission, and hub/spoke.
- Architecture: service-oriented tiers with event-driven propagation for scalability and autonomy.

### Follow-up questions (with model answers)

**Q1: Why is “Task” unbreakable?**  
<details><summary>Answer</summary>
Unbreakable means it is the smallest unit for routing, ownership, and state transitions. If you need more granularity (e.g., shopping/payment/photo), you add more tasks or define sub-states for that task type. This prevents partial-completion ambiguity and makes retries/idempotency clean.
</details>

**Q2: What key would you shard on?**  
<details><summary>Answer</summary>
For DE-facing write-heavy paths, shard by `de_id` or `trip_id` so all task updates for a DE/trip hit one shard. For client-facing read paths, you may also need secondary indexes by `job_id` and `tenant_id`. The choice depends on hottest operations and acceptable cross-shard queries.
</details>

**Q3: How do you handle partial cancellation in merged trips?**  
<details><summary>Answer</summary>
Model cancellation at the Job (and task) level, not the Trip level. When a job cancels, remove its remaining tasks from the trip plan, recompute ordering for remaining tasks, and push an updated route to the DE app. Make updates idempotent and use versioned trip plans.
</details>

**Q4: What’s the hardest part of hub-and-spoke operationally?**  
<details><summary>Answer</summary>
Handoffs. You need proof of transfer, timing, and reconciliation so an outbound leg does not start without confirmed inbound arrival. Treat hub handoff as explicit tasks/events with monitoring and exception workflows.
</details>

**Common mistakes**
- Keeping “delivery order” as the central entity and bolting on ad-hoc fields for new workflows.
- Underestimating event schema versioning and replay safety.
- Ignoring product semantics in merge (skill sets, payments, PoD, temperature constraints).

## 11. Key insights & reusable patterns

- **Separate intent from execution**: Jobs describe what must happen; Trips describe the DE’s execution.
- **Make breakability explicit**: job legs are a clean abstraction for multi-leg flows and hub/spoke.
- **Treat workflows as state machines**: explicit states/transitions reduce ambiguity and regressions.
- **Use tiers to control coupling**: utility/platform/service makes customization safer than branching core code.
- **Event-driven fan-out** scales better than synchronous “call everyone” as the system grows.

## 12. Common misconceptions

- “Multi-tenant means multiple databases.”  
  It can, but often starts with logical isolation in schemas, keys, authZ, and quotas.
- “Events remove the need for correctness.”  
  Events add flexibility, but state transitions still need strict validation and idempotency.
- “Merge is just concatenating tasks.”  
  Merge is constrained optimization with feasibility checks and robust cancellation/exception handling.

## 13. Revision cheat sheet

- **DeliveryOrder (legacy)**: one entity per consumer order, implicitly pickup+drop, hard to extend.  
- **Job**: client intent, sequence of tasks.  
- **Task**: atomic unbreakable step (pickup/drop/photo/payment).  
- **Job_leg**: slice of a job executed by one DE.  
- **Trip**: ordered tasks assigned to a DE; can contain tasks from multiple jobs (merge).  
- **Fission**: split into multiple legs.  
- **Hub & spoke**: use fission + merge around hubs.  
- **3 tiers**: utility (reusable), platform (core), service (service-line custom).  

## 14. Self-test questions

1) Why does a “delivery order” model make multi-leg delivery difficult?  
<details><summary>Answer</summary>
Because it bakes in the assumption that one entity represents one pickup+drop, and it isn’t breakable into independently assignable legs with separate ownership/execution.
</details>

2) What is the conceptual difference between a Job and a Trip?  
<details><summary>Answer</summary>
A Job is the requested work (client view). A Trip is the assigned execution plan for a delivery executive (DE view).
</details>

3) How does job fission enable hub & spoke?  
<details><summary>Answer</summary>
It turns a single end-to-end delivery into multiple legs with an intermediate hub, so different DEs can execute segments and the hub can consolidate flows.
</details>

4) Why can event-driven architectures improve scalability?  
<details><summary>Answer</summary>
They decouple producers from consumers so downstream processing scales independently. Producers emit one event; many consumers handle their own workload asynchronously.
</details>

5) What are two risks introduced by merging trips?  
<details><summary>Answer</summary>
Feasibility/constraint violations (SLA, capacity, skills) and complicated partial cancellation/update semantics when only one job changes.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + positioning | Re-architecting logistics to move from hunger saviors to convenience enablers | 📰 + TL;DR |
| Company evolution | Started in 2014 food delivery, expanded to Instamart/Stores/Genie | 📰 opening paragraphs |
| Background | Legacy “Delivery monolith” owned ~1/3 of critical business logic | 📰 + §2 |
| Conway’s law + monolith pain | Stack forked as team grew; maintainability/scaling/extensibility issues | 📰 + §2, §6 |
| 2018 trigger | July 2018 new verticals (Stores/Genie) drove redesign | 📰 + §2 |
| Vision statement | Multi-tenant, multi-service-line logistics platform | 📰 + §1 prerequisites |
| Definitions | Multi-tenant (logical isolation) and multi-service-line (Food/Stores/Genie) | 📰 + Keywords + §1, §3 |
| Paradigm shift | Needed a new delivery model | 📰 + §2 |
| Legacy model | Delivery order per consumer order with state machine (image) | §4 “Legacy state machine” (reconstructed) |
| Legacy limitations | Two-leg implicit model, not breakable, weak sub-state modeling | 📰 + §2, §5 |
| Platform paradigm definitions | Task, Job, Job_leg, Trip definitions | 📰 + Keywords + §5 |
| Single order + DE execution | PICK_UP and DROP tasks on one trip; DE marks arrived/completed | 📰 + §4 |
| Merged trips | Merge multiple trips, DE executes system-provided task order (image missing) | 📰 + §5 “Merging trips” |
| Hub & spoke | Fission jobs into legs, use fission+merge for hub/spoke | 📰 + §5 hub & spoke diagram |
| Architecture overview + future posts note | Event-driven SOA with Utility/Platform/Service tiers, more details promised later | Access notes + 📰 + §3, §5 |
| Capabilities launched | New verticals/product offerings unlocked, including single-leg jobs and multi-skill tasks | 📰 Impact section + Keywords |
| Future avenues | Round trips, scheduled/subscription, inter/intra-city, multi pit-stop | 📰 + TL;DR |
| Credits | Named contributors and team | 📰 (end) |

## References

- Swiggy Bytes: [Re-Architecting Swiggy’s logistics systems](https://bytes.swiggy.com/re-architecting-swiggys-logistics-systems-ddf301a29fa0)

