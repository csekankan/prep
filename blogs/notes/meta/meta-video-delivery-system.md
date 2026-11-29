# Inside Facebook’s video delivery system — Explained

> **Source:** [Inside Facebook’s video delivery system](https://engineering.fb.com/2024/12/10/video-engineering/inside-facebooks-video-delivery-system/) · Meta · 2024-12-10
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** [Toward Efficient Multicodec Streaming](https://www.reznik.org/papers/JMI23_Multi_Codec_Streaming.pdf) · [Video on Demand](https://www.syntaqx.com/books/user-generated-platforms/video-on-demand)
> **Access notes:** Direct fetch output was truncated mid-article, so I used `https://r.jina.ai/https://engineering.fb.com/2024/12/10/video-engineering/inside-facebooks-video-delivery-system/` to capture the full text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Meta defines “video delivery” broadly: the end-to-end system that delivers **relevant, personalized, timely, and responsive** video experiences at Facebook’s scale. The post frames the system as three cooperating parts:
- **Ranking (RecSys)** picks video candidates and their order under strict latency budgets, with a bias toward **freshness** (how recently ranking generated the candidates).
- **Server (WWW)** brokers between clients and ranking, owning business logic like **pagination**, **deduplication**, signal collection, **caching**, and **throttling**.
- **Mobile clients (FB4A/FBiOS)** optimize UX “beyond the pixels,” including mechanisms like **client-side ranking (CSR)** to refine delivery at the moment of consumption.

📄 From the source: A key enabler was a **two-year “video unification” effort**. Previously, Facebook Watch (long-form / VOD) and Reels (short-form, immersive) had separate stacks, which fragmented UX and slowed engineering iteration. Unification happened in ordered steps:
- **Unify client + server technical stacks** (about a year) without changing UI. Meta highlights the risk profile (billions of users), very large codebases, and the need to preserve sensitive logging/metrics while product teams kept shipping (“moving goal posts”), including a staffing cutoff tradeoff impacting ~**50 product engineers**.
- **Migrate Watch users to the immersive Reels UI** (another year), iterating through **hundreds of tests** to ensure both long-form and short-form needs were met.
- **Unify ranking** (shipped **Aug 2024**), after UI unification so the meaning of UI-derived signals is consistent. Meta gives an example: “Like” exists in both UIs but in different contexts, so ranking needs the right interpretation to avoid degradation. Ranking was also adapted to handle mixed Reels + VOD inventory without length bias.
- **Ship the unified video tab**, using immersive UI + unified ranking + unified infrastructure to recommend Reels, long-form VOD, and live videos.

📄 From the source: Meta also mentions a precursor attempt to modernize Watch UI that taught them two lessons: infra consolidation across layers matters, and ranking must be treated as a first-class dependency early—informing the later “order of operations.”

📄 From the source: Meta’s delivery principles are: prioritize freshness, let ranking decide order, **vend** as little as possible (only move items from memory into UI when needed), make fetching deterministic, and only show more content when there’s a clear intent signal.

📄 From the source: The request lifecycle is:
- On mobile, **prefetch** can fire shortly after app start (tab-only), **head load** fires when user enters the surface, and **tail loads** are triggered by scrolling but only issued when the **in-memory pool** of *network* stories is low (Meta’s concrete rule: tail-load only when there are **3 or fewer** network stories; if there are 4 network stories, don’t request; if there are 4 cache stories, do request). Prefetch and head load can race; the client vends whichever returns first, or cache content if both are slow.
- On the server, the request flows through **GraphQL** (schema + execution), a generalized **video delivery stack**, and the shared **Feed stack** before calling the ranking backend. The server also does throttling, caching, model-input gathering, and latency tracing.
- Ranking is a **graph-based execution service** that runs retrieval → filtering → point-wise ranking → list-wise ranking → diversity control, plus features like **root video** contextualization and **elastic ranking** (load-aware query variants).
- Ranking returns **video IDs + metadata**; the server loads entities from **TAO**, runs **privacy checks**, and GraphQL **materializes** requested fields. Meta calls out privacy+materialization as a meaningful share of global CPU.
- The client adds stories to its pool, orders by **server sort key** + viewed state, vends into UI, and does **media prefetching** to make swipes seamless.

📄 From the source: Two knobs discussed explicitly are **dynamic pagination** (ranking can decide how many items to rank, while the server keeps a small fixed page size to clients as a deterministic guardrail) and **real-time ranking**, which depends on how quickly session engagement signals arrive via async pipelines or synchronous piggybacking on tail-load requests.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Video unification (Watch + Reels) | Multi-year effort to consolidate formerly separate products/stacks into one unified surface + infrastructure. |
| Watch / Reels / VOD / immersive UI | The pre-unification long-form (Watch/VOD) and short-form (Reels) experiences and the full-screen swipe UI they converged on. |
| Ranking (RecSys) + freshness | Recommender system that orders candidates under latency budgets, biased toward recently-generated (“fresh”) results. |
| Server (WWW) | Server broker that owns pagination/dedupe/signal collection and manages caching/throttling/observability. |
| Mobile clients (FB4A/FBiOS) + CSR | Android/iOS apps; include client-side ranking and delivery logic to optimize UX at point of consumption. |
| GraphQL + schema + materialization | Typed API execution that validates queries and resolves fields; assembling the response (“materialization”) can be CPU-heavy. |
| Video delivery stack + Feed stack | Reusable server layers: generalized video serving + shared feed infrastructure used across many Facebook surfaces. |
| Ranking serving graph | Graph-based orchestration of retrieval → filtering → point-wise → list-wise → diversity stages to output ranked IDs + metadata. |
| Root video | Context video used to anchor/contextualize the next recommendations. |
| Elastic ranking | Load/capacity-aware variants of ranking queries to stay within latency budgets under stress. |
| TAO + entity loading | Backing store for video entities; server loads entities by ID after ranking returns IDs. |
| Privacy checks | Server-side access control enforcement; must be applied after ranking to ensure viewer can see each item. |
| Prefetch / head load / tail load | Three client request types: startup prefetch, initial head load, and scroll-driven tail loads (with guardrails). |
| In-memory pool + vend | Client buffer of ready stories; “vend” means move an item from memory into UI only when needed. |
| Deterministic fetching | Predictable fetch behavior that helps debugging, caching efficiency, and stable capacity. |
| Server sort key | Ordering key returned to the client (from ranking) used to order stories in the pool. |
| Media prefetching | Downloading media bytes ahead of time to make the next swipe start playback instantly. |
| Dynamic pagination + fixed client page size | Ranking can choose how many items to rank internally, but server enforces a small deterministic page size to clients. |
| Real-time ranking + signals | Adjusting ranking based on session engagement signals; effectiveness depends on signal latency/completeness. |
| Async pipelines + piggybacking | Two ways to transport signals: background pipelines or bundling signals in the next request payload. |
| ABR streaming + manifests (HLS/DASH) + renditions | How playback is typically delivered: multiple renditions described in a manifest/playlist so the player adapts bitrate. (Related sources.) |
| Multicodec streaming | Serving different codecs to different devices (and sometimes switching codecs) while keeping manifests/client behavior consistent. (Related sources.) |

## TL;DR (5 bullets max)

- **Meta “video delivery” is a feed-serving problem first**: ranking chooses video IDs + metadata under strict latency, the server enforces business logic + privacy + determinism, and mobile vends/prefetches to hide latency.
- **Two years of “unification” simplified everything**: one unified surface (immersive UI), one stack, and (as of Aug 2024) one unified ranking layer across Reels + Watch inventory.
- **The client intentionally fetches *less***: it keeps an in-memory pool and only tail-loads when there are \(\le 3\) network stories, to balance freshness against capacity costs.
- **The server’s “boring” work is huge at scale**: privacy checks + GraphQL materialization are called out as a meaningful portion of global CPU, so small optimizations save real power.
- **Dynamic pagination + elastic ranking are capacity knobs**: personalization decides how many items to rank, and ranking can adapt query complexity based on load without breaking deterministic client contracts.

## 1. Prerequisites — concepts you need first

### 1.1 Feeds, cursors, and “page size” contracts

**What it is:** A feed is an ordered list you can extend as you scroll. Servers usually paginate (split) the feed into “pages” so clients don’t download everything at once.

**Why it matters here:** Meta’s core idea is that **different layers want different page sizes**: ranking may want a big batch to optimize quality, while the client wants a tiny stable chunk to stay fast and predictable.

**How it works (tiny example):**  
💭 Assumption / hypothetical: the client always wants 10 stories at a time, but ranking sometimes needs to score 60 to choose the best 10.
- Client → server: “give me the next 10 after cursor C”
- Server → ranking: “rank 60 candidates for this person starting at C”
- Ranking → server: 60 ranked IDs
- Server → client: top 10 + next cursor

The trick: **server and client keep a fixed contract (10)** even if ranking’s internal batch size changes.

### 1.2 GraphQL (why “materialization” can be expensive)

**What it is:** GraphQL lets a client request exactly the fields it needs. The server resolves those fields by running “resolvers” that load entities and compute/assemble response objects.

**Why it matters here:** Meta explicitly says **privacy checks + GraphQL materialization are a meaningful chunk of data-center CPU**. That implies:
- Lots of GraphQL requests
- Many fields per story
- Many resolvers touching storage/caches

**How it works (tiny example):**  
💭 Assumption / hypothetical simplified query:

```graphql
query VideoTab($cursor: String!) {
  video_tab(after: $cursor, first: 10) {
    edges {
      sort_key
      node {
        id
        playback_url
        creator { id name }
        privacy { can_view }
      }
    }
    page_info { end_cursor }
  }
}
```

Materialization means: for each returned `id`, the server loads the entity, checks access, then assembles the exact fields. Multiply by billions of users and you have a CPU bottleneck.

### 1.3 Recommendation serving pipelines (retrieval → ranking → re-ranking)

**What it is:** At scale, you don’t score every possible video. You:
- Retrieve a manageable candidate set from specialized models/sources
- Filter policy/quality constraints
- Rank with ML models
- Apply list-level rules (diversity, dedupe, exploration)

**Why it matters here:** Meta describes multiple stages (retrieval, filtering, point-wise, list-wise, diversity) and says the ranking stack is **graph-based orchestration**—a common pattern for modular serving.

**How it works (tiny example):**  
💭 Assumption / hypothetical:
- Retrieval returns 2,000 candidates.
- Filters remove 800 (policy, already seen, blocked).
- Point-wise model scores remaining 1,200.
- List-wise step enforces diversity and returns 60.
- Server returns only 10 to the client right now.

### 1.4 Caching vs freshness (why “stale” is sometimes worse than “slow”)

**What it is:** Caching stores results so you don’t recompute or refetch. Freshness means using recent signals and recently computed ranking outputs.

**Why it matters here:** Meta says “prioritize fresh content” but also says “vend cache content if prefetch/head load take too long.” That is a deliberate **latency vs relevance tradeoff**.

**How it works (tiny example):**  
💭 Assumption / hypothetical latency budget: user will abandon if first video takes >700 ms.
- If network response in 250 ms → show fresh ranked content.
- If ranking/server takes 900 ms → show cached (stale) first video immediately, then swap in fresh content once ready.

### 1.5 ABR streaming and why clients prefetch media bytes

**What it is:** ABR (adaptive bitrate) playback uses multiple renditions and a manifest (HLS playlist / DASH MPD) so the player can switch renditions based on bandwidth. (Related sources cover this.)

**Why it matters here:** Meta’s post focuses on **which stories to show and when**, but it also mentions **media prefetching**—that only makes sense if the client can pre-download segments and buffer them.

**How it works (tiny example):**  
💭 Assumption / hypothetical:
- Video has renditions: 240p@300 kbps, 540p@900 kbps, 720p@1800 kbps.
- Manifest lists segment URLs every 2 seconds.
- Client observes bandwidth ~1 Mbps → prefetch 540p segments for the next story.

This turns “swipe” into “instant start,” at the cost of extra bandwidth if the user never swipes.

## 2. The problem

📄 From the source: Facebook needs to deliver video that is **relevant, personalized, timely, and responsive** at massive scale. That creates tensions:

- **Relevance vs latency**: ranking needs time + features to choose well, but users abandon if there’s visible waiting.
- **Freshness vs caching**: cached lists are fast but can be stale; fresh ranking results are relevant but slower and more expensive.
- **Capacity cost vs product quality**: fetching too often increases data-center and network cost; fetching too little increases staleness and hurts engagement.
- **Determinism vs adaptivity**: adaptive ranking/pagination helps utilization, but non-deterministic client behavior makes debugging and fairness hard.

📄 From the source: The “previous architecture” problem was also organizational/technical:
- Watch and Reels were separate stacks across mobile/server/ranking.
- Fragmentation slowed iteration, created inconsistent UX, and prevented sharing improvements.
- For creators/advertisers it created overhead and duplicated work.

📄 From the source: The new unified design is necessary because it enables:
- One unified surface (immersive video tab) spanning short-form, long-form, live.
- Shared infrastructure across layers.
- Unified ranking that can mix inventories without bias (shipped Aug 2024).
- Deeper end-to-end optimizations (dynamic pagination, real-time ranking, elastic ranking) that depend on unified signals and shared assumptions.

## 3. The solution at a glance

📄 From the source: The core “solution” is an end-to-end architecture where:
- Mobile issues prefetch/head/tail requests based on deterministic triggers + in-memory pool thresholds.
- The server routes requests through GraphQL → video delivery stack → feed stack → ranking backend, while enforcing caching/throttling/logging and later privacy + materialization.
- Ranking runs a multi-stage serving graph and can adapt its work (elastic ranking) and batch sizing (dynamic pagination).

```mermaid
flowchart LR
  subgraph M["Mobile client (FB4A/FBiOS)"]
    UI["Video tab UI\n(immersive feed)"]
    Pool["In-memory pool\n(network + cache stories)"]
    Prefetch["Prefetch / Head load / Tail load\nrequest logic"]
    MediaPrefetch["Media prefetching\n(ABR segments)"]
    UI --> Pool
    Pool --> UI
    Prefetch -->|"GraphQL request"| S
    S -->|"GraphQL response\n(stories + sort keys)"| Pool
    Pool --> MediaPrefetch
  end

  subgraph S["Server (WWW)"]
    GQL["GraphQL framework\n+ schema"]
    VDS["Video delivery stack\n(generalized)"]
    Feed["Feed stack\n(video tab feed impl)"]
    Cache["Caching + throttling\n+ latency tracing"]
    Privacy["Privacy checks"]
    Mat["Field materialization\n(GraphQL resolvers)"]
    GQL --> VDS --> Feed --> Cache --> Rank
    Rank --> Cache --> Privacy --> Mat --> GQL
  end

  subgraph R["Ranking (RecSys)"]
    Rank["Ranking backend service\n(serving graph)"]
    Stages["Retrieval → filtering →\npoint-wise → list-wise → diversity"]
    Elastic["Elastic ranking\n(load-aware variants)"]
    DynPage["Dynamic pagination\n(rank page size)"]
    Rank --> Stages
    Rank --> Elastic
    Rank --> DynPage
  end

  TAO["TAO database\n(video entities)"]
  Privacy --> TAO
```

One-paragraph intuition: **ranking decides “what and in what order,” the server decides “what you are allowed to see and what fields you asked for,” and the mobile client decides “when to fetch and when to show,” using a small in-memory buffer to keep the UI smooth while limiting cost.**

## 4. How it works — step by step

We’ll trace one concrete session end-to-end.

### Running example: Riya opens the unified video tab

💭 Assumption / hypothetical: Riya opens Facebook on iPhone on cellular. Her app tries to keep **1–3 “ready” stories** buffered in memory and prefetches the next story’s first few seconds of media.

#### Step-by-step flow (numbered)

1. **App startup triggers a prefetch** (tab-only).
   - 📄 From the source: prefetch is triggered a short time after app startup, before surface is visible.
2. **Riya taps the video tab → head load request** is fired.
   - 📄 From the source: head load triggers when navigating to the surface.
3. **Prefetch and head load race**.
   - 📄 From the source: both can be in flight; the client vends whichever returns first; if both are slow, it vends cached stories.
4. **Server receives GraphQL request**.
   - 📄 From the source: GraphQL framework + schema are first; then generalized video delivery stack; then feed stack for the video tab.
5. **Server prepares ranking call**.
   - 📄 From the source: server may gather model input data, pass client parameters, cache/throttle, and do latency tracing.
6. **Ranking executes serving graph**.
   - 📄 From the source: stages include retrieval from multiple models, filtering, point-wise, list-wise, diversity; plus root video and elastic ranking variants.
7. **Ranking returns a ranked list of video IDs + metadata**.
8. **Server loads entities from TAO + runs privacy checks**.
   - 📄 From the source: privacy logic lives on server; ranking can only use heuristics.
9. **GraphQL materializes fields** and returns response.
   - 📄 From the source: privacy + materialization are CPU-expensive globally.
10. **Client stores stories in the in-memory pool**.
    - 📄 From the source: client prioritizes by server sort key + viewed status.
11. **Client vends the top story into UI**.
    - 📄 From the source: “vend as little as possible” principle—show only what’s needed now.
12. **Client prefetches media bytes for the next story**.
    - 📄 From the source: media prefetching makes swipes seamless.
13. **Riya swipes**.
    - If pool has enough network stories, no tail load yet.
14. **Tail load condition triggers** only when pool has \(\le 3\) network stories.
    - 📄 From the source: if 4 network stories, do not request; if 4 cache stories, do request.
15. **Tail load piggybacks engagement signals**.
    - 📄 From the source: tail load can send user signals to ranking; real-time ranking can use async pipelines or piggybacked signals.

### Sequence diagram (who talks to whom)

```mermaid
sequenceDiagram
  participant C as Client (FBiOS)
  participant W as Server (WWW)
  participant Q as GraphQL layer
  participant V as Video delivery stack
  participant F as Feed stack
  participant R as Ranking (RecSys)
  participant T as TAO (entities)

  Note over C: Prefetch shortly after app startup
  C->>W: Prefetch GraphQL request (video tab)
  Note over C: Head load when user opens tab
  C->>W: Head load GraphQL request (video tab)

  W->>Q: Parse + validate query
  Q->>V: Resolve video-tab root field
  V->>F: Execute feed implementation
  F->>R: Rank request + features + params
  R-->>F: Ranked video IDs + metadata
  F-->>V: IDs + server sort keys
  V->>T: Load entities by ID
  T-->>V: Entities
  V->>V: Privacy checks (viewer can see?)
  V->>Q: Materialize requested fields
  Q-->>W: Response payload
  W-->>C: GraphQL response (fixed page size)

  C->>C: Add to in-memory pool, prioritize by sort key
  C->>C: Vend first story to UI
  C->>C: Prefetch media for next story

  Note over C: Tail load only if pool has <=3 network stories
  C->>W: Tail load request + piggybacked engagement signals
  W->>R: Rank request (real-time adjusted)
  R-->>W: Ranked IDs
  W-->>C: Next page (fixed size)
```

## 5. Deep dive — internals

### 5.1 Unification as a systems project (why it took two years)

In simple terms: unification wasn’t “just UI.” It was **merging contracts** across mobile/server/ranking while keeping metrics stable for billions of users.

📄 From the source: The hardest parts were:
- Preserving logging semantics across surfaces.
- Migrating while product teams still shipped changes.
- Auditing hundreds of features so the unified stack kept “best of both.”
- Choosing a cutoff date for moving ~50 product engineers without freezing product progress.

Visual: “contract layers” that had to remain stable while internals changed.

```mermaid
flowchart TD
  UI["User-visible UI contract\n(button positions, gestures,\nfeature semantics)"]
  Logs["Metrics & logging contract\n(event names + parameters)"]
  API["API contract\n(GraphQL shapes, sort keys,\npagination behavior)"]
  RankSig["Ranking signal contract\nmeaning of Like, view time,\nwatch completion etc."]
  Impl["Implementation\n(old Watch + old Reels → unified)"]

  UI --> Logs --> API --> RankSig --> Impl
  Note1["If any contract changes unexpectedly,\nmetrics move immediately at scale."]
  UI -.-> Note1
  Logs -.-> Note1
  API -.-> Note1
  RankSig -.-> Note1
```

🧠 Engineering knowledge: Large unifications usually fail not because of code merge difficulty, but because **measurement and behavioral contracts drift**. Meta explicitly highlights logging sensitivity because the only way to prove “nothing regressed” is to trust the metrics pipeline.

### 5.2 Mobile request types: prefetch vs head load vs tail load

In simple terms: the client uses **different triggers** to hide latency while avoiding wasteful fetching.

📄 From the source: The triggers:
- Prefetch: shortly after startup, before surface is visible (tab-only).
- Head load: when user navigates to surface.
- Tail load: when user scrolls, but issued only when network pool is low.

Visual: a small state machine for issuing requests.

```mermaid
flowchart TD
  Start["App start"] --> Prefetch["Schedule prefetch (tab only)"]
  Prefetch --> Race["Prefetch in flight"]
  Tap["User taps Video tab"] --> Head["Head load request"]
  Head --> Race

  Race -->|"fast response"| VendNet["Vend network content"]
  Race -->|"both slow"| VendCache["Vend cache content"]

  VendNet --> Scroll["User scrolls/swipes"]
  VendCache --> Scroll

  Scroll --> Check["Check in-memory pool:\n#network stories <= 3?"]
  Check -->|"yes"| Tail["Issue tail load + send signals"]
  Check -->|"no"| NoReq["No request, keep vended content"]
  Tail --> Scroll
  NoReq --> Scroll
```

🧠 Engineering knowledge: The important subtlety is that “tail load attempted every time” does not mean “always requested.” Meta’s explicit thresholds (3 or fewer) show a **cost guardrail**: the client is effectively rate-limited by local buffer state, not only by scroll events.

### 5.3 The “in-memory pool” and why it’s a reliability tool

In simple terms: the in-memory pool is a **shock absorber** between variable network latency and a smooth UI.

📄 From the source: The pool stores “video stories ready for viewing.” The client vends from it as needed and uses it to decide when to tail-load.

Worked example (small numbers):  
📄 From the source: “Issue tail load only if pool has three or fewer network stories.”

| Pool state | # network stories | # cache stories | Tail load issued? | Why |
|---|---:|---:|---|---|
| A | 5 | 0 | No | Plenty of fresh network items buffered. |
| B | 4 | 0 | No | 📄 Explicit rule: 4 network stories → don’t issue. |
| C | 3 | 0 | Yes | Network buffer low; fetch to avoid running dry. |
| D | 0 | 4 | Yes | 📄 Explicit rule: 4 cache stories → still issue network fetch to refresh. |

🧠 Engineering knowledge: This pool also improves **failure tolerance**:
- If ranking is slow, the client can still show cached items.
- If the server throttles due to DR, the client can degrade gracefully (cache-first).
- Deterministic thresholds reduce “thundering herd” patterns caused by UI-driven request storms.

### 5.4 Server layers: GraphQL → video delivery stack → feed stack

In simple terms: the server is a composition of frameworks. Each layer exists so one “video tab” implementation can reuse shared infra patterns.

📄 From the source: The layers are:
- GraphQL framework + schema
- Video delivery stack (generalized)
- Feed stack (common infra used for many feeds)
- Ranking backend call

Visual: what each layer contributes.

| Layer | What it mainly does | Why it exists |
|---|---|---|
| GraphQL framework + schema | Validate/execute the client query, enforce typed fields, call resolvers | Lets clients ask for precise fields; provides a stable API contract. |
| Video delivery stack | General “serve video in any experience,” route to backing sources | Avoid re-implementing video serving per surface. |
| Feed stack | Feed configuration, pagination mechanics, feed-specific policies | Standardizes “feed building” across many products. |
| Ranking integration | Call ranking backend, pass features, handle cache/throttle/trace | Central point to manage latency and capacity knobs. |

🧠 Engineering knowledge: Layering is a scalability technique. It lets teams improve one layer (e.g., caching, tracing, pagination) and “inherit” improvements across many surfaces.

### 5.5 Privacy checks and why they dominate CPU at scale

In simple terms: after ranking returns IDs, the server must ensure the viewer can see each video; then it must build the exact GraphQL response fields. Both are CPU-heavy when multiplied globally.

📄 From the source: Key facts:
- Ranking returns IDs + metadata.
- Server loads video entities from TAO.
- Server executes privacy checks (logic is server-defined).
- GraphQL materializes requested fields.
- Privacy + materialization are a “meaningful portion” of global CPU usage.

Worked example (why CPU multiplies):  
💭 Assumption / hypothetical: one request returns 10 stories; each story needs:
- 1 TAO fetch (or cache hit)
- 3 privacy rules (block list, audience, age gating)
- 12 GraphQL field resolvers (creator, captions, playback URLs, etc.)

Even if each step is “fast,” the total CPU per request can be large. If you handle millions of requests per second globally, shaving 1 ms of CPU per request becomes huge in fleet cost and power.

🧠 Engineering knowledge: This is a classic “**ranking is not the only expensive part**” lesson. Companies often optimize ranking models while the true bottleneck is:
- entity hydration,
- access control,
- response assembly,
- serialization/compression,
- and cache misses in the middle layers.

### 5.6 Ranking as a “graph-based execution service”

In simple terms: ranking is described as a workflow engine: nodes are stages (retrieve, filter, rank, diversify), edges define dependencies, and the graph outputs a ranked list.

📄 From the source: The stages include:
- Candidate retrieval from multiple retrieval ML models
- Filtering
- Point-wise ranking
- List-wise ranking
- Heuristic diversity control

Visual: a simplified serving graph.

```mermaid
flowchart LR
  Req["Rank request\n(user + context + signals)"] --> Feat["Feature fetch\n(model-input data)"]
  Feat --> Ret["Candidate retrieval\n(multiple models)"]
  Ret --> Fil["Filtering\n(policy, eligibility)"]
  Fil --> Pw["Point-wise ranking\n(score each candidate)"]
  Pw --> Lw["List-wise ranking\n(optimize list)"]
  Lw --> Div["Diversity + dedupe\n(heuristics)"]
  Div --> Out["Output: ranked video IDs\n+ metadata + sort keys"]
```

🧠 Engineering knowledge: Graph-based serving is common because it makes:
- A/B testing different nodes easy,
- parallelism explicit (independent retrieval paths),
- and instrumentation per node straightforward (latency + quality metrics).

### 5.7 Elastic ranking: quality knobs under load

In simple terms: when the system is overloaded, ranking can choose a “lighter” workflow variant to stay within latency/capacity budgets.

📄 From the source: Elastic ranking allows dynamic variants of ranking queries based on system load and capacity.

Worked example (load shedding without breaking contracts):  
💭 Assumption / hypothetical variants:
- Variant A (normal): 4 retrieval models + heavy list-wise + deep diversity.
- Variant B (degraded): 2 retrieval models + simpler list-wise + shallow diversity.

The key is that **the client still gets a fixed page size** and deterministic behavior, but quality may degrade gracefully instead of timing out.

### 5.8 Dynamic pagination: “rank big, ship small”

In simple terms: ranking picks how many items to score; server always sends a small fixed number to the client.

📄 From the source: Contracts:
- Ranking ↔ server: dynamic page size.
- Server ↔ client: fixed smallest possible page size (deterministic guardrail).

Worked example (concrete numbers):  
💭 Assumption / hypothetical:
- Client fixed page size: 10.
- Ranking dynamic ranked set: 20 for a new user, 80 for a heavy user.

| User type | Ranking returns (dynamic) | Server sends to client (fixed) | Why |
|---|---:|---:|---|
| New or uncertain preference | 20 | 10 | Avoid overfetch; reduce wasted work if user bounces. |
| Heavy consumer | 80 | 10 (now) + keeps 70 server-side | Ranking has more options to pick high-quality next pages quickly. |

🧠 Engineering knowledge: This pattern often implies the server maintains an internal “**ranked reservoir**” with a cursor, so it can respond to future tail loads without re-ranking from scratch, while still allowing refresh for freshness.

### 5.9 Real-time ranking: signal latency and “why nothing changes sometimes”

In simple terms: ranking can only respond to new engagement if it can see those signals before the next ranking request.

📄 From the source: Signals can come via:
- Async pipelines, or
- Piggybacked signals in tail load.

📄 From the source: If the snapshot of signals between two requests is similar, ranking can’t adjust much.

Tiny timeline example:

| Time | Event | Does ranking see it for next request? |
|---|---|---|
| t0 | Rank request #1 | N/A |
| t0+2s | User watches 2.0s | Maybe (depends on pipeline delay) |
| t0+3s | Tail load request #2 | If piggybacked, yes; if async delayed, maybe not |
| t0+4s | Like event | Often too late for request #2 |

🧠 Engineering knowledge: This is why many systems “piggyback” critical session signals: it turns unknown pipeline latency into an upper bound (next request), improving responsiveness.

## 6. Scaling & performance math

All numbers here are 💭 Assumption / hypothetical unless explicitly stated by Meta.

### 6.1 Why “vend as little as possible” saves capacity

Suppose:
- 💭 200M daily active users open the video tab at least once/day.
- 💭 Each open would naïvely fetch 30 stories “just in case.”
- 💭 Each story’s metadata response averages 4 KB (IDs, fields, URLs, etc).

Naïve daily metadata egress:
- \(200M \times 30 \times 4KB \approx 24{,}000{,}000{,}000KB \approx 24TB\) of response payload/day

If instead the client uses a fixed small page size of 10 and only tail-loads when needed:
- \(200M \times 10 \times 4KB \approx 8TB/day\)

That’s a 3× reduction in just metadata traffic, before considering downstream ranking and storage reads.

### 6.3 The likely real bottleneck: CPU in “hydration + materialization”

📄 From the source: Meta says privacy checking + materialization is a meaningful portion of global CPU.

A simplified CPU budget:
- 💭 Ranking time: 40 ms CPU per request (distributed).
- 💭 Entity load + privacy + materialization: 25 ms CPU per request (server-side).

If you shave 10% off the latter (2.5 ms), you reduce server CPU by 2.5 ms/request. At very high request volume, that’s enough to remove thousands of cores from the fleet and save power—exactly what Meta hints at.

## 7. Design decisions & alternatives

### 7.1 Client-driven thresholds vs server-driven rate limiting

📄 From the source: Meta uses a client-side in-memory pool threshold (issue tail load only if \(\le 3\) network stories).

Comparison:

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| Client-side threshold (pool-based) | Simple, deterministic, reduces request storms, adapts to user behavior naturally | Requires correct client implementation across iOS/Android versions | When you control clients and need strict capacity control at UI edge. |
| Server rate limiting / quotas | Centralized control, easy to change without app release | Can cause janky UI if client expects responses | When clients are diverse/untrusted or you need emergency overrides. |
| Token-bucket per session | Smooth request pacing and fairness | More stateful complexity | When you need to prevent abuse and smooth bursts across layers. |

### 7.2 Fixed client page size (Meta’s choice) vs variable client page size

📄 From the source: Meta keeps the **server→client page size fixed** (smallest possible) for determinism, and keeps variability behind the server boundary via **dynamic pagination** between ranking and server.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Ranking backend overload | Latency tracing shows increased P95/P99; timeouts | Head load slow → user churn; tail loads delayed | Elastic ranking variant (lighter queries); serve cached stories; throttle | Capacity planning; isolate heavy models; circuit breakers |
| Data-center capacity crunch / DR mode | Infra signals; throttling enabled | Fewer fresh results; more cache use | Server throttles; client falls back to cache | Multi-region capacity; DR playbooks; load shedding |
| TAO latency / partial outage | Storage latency metrics spike | Entity load slows; privacy/materialization stalls | Serve partial fields if allowed; retry with backoff; degrade | Multi-layer caching; hedged reads; warm caches |
| Privacy check bug | Sudden policy violations; audits | Potential data exposure | Immediate rollback; disable affected surface | Strong testing; invariant checks; defense-in-depth |
| Client bug in pool threshold | Request storm or starvation | Capacity spike or stale content | Server-side throttling; hotfix app | Canary releases; remote config; guardrails |
| Real-time signals delayed | Gap between interactions and content changes | Less responsive ranking | Piggyback signals; increase pipeline priority | Pipeline SLOs; prioritization; sampling |

🧠 Engineering knowledge: The repeated pattern is “degrade gracefully”: cache fallback + throttling + elastic ranking variants keep the UI responsive under stress, while fixed contracts prevent cascading complexity.

## 9. Critical evaluation

### Strengths
- 📄 From the source: **Determinism** in fetching and fixed server→client contracts simplify debugging and capacity control.
- 📄 From the source: **Layered architecture** (GraphQL, video delivery stack, feed stack) maximizes reuse.
- 📄 From the source: Explicitly recognizing CPU hotspots (privacy + materialization) is mature systems thinking.
- 🧠 Engineering knowledge: Dynamic pagination and elastic ranking are “knobs” that let the system degrade gracefully.

### Weaknesses / risks / hidden assumptions
- 💭 Assumption / hypothetical: Client-side thresholds assume broad client version coverage; old clients may behave differently.
- 🧠 Engineering knowledge: Unifying ranking signals across surfaces is subtle; “same signal” in different UI contexts remains tricky even after unification.
- 🧠 Engineering knowledge: Cache fallback risks showing stale or less safe content unless cached results respect privacy and policy changes.

### Improvements / questions an interviewer should ask
- How is “deterministic fetching” enforced (state machine, request IDs, idempotency keys)?
- How does the server store/reuse the “dynamic ranking batch” between client tail loads without becoming stale?
- What are the main optimization tactics for privacy checks (vectorized checks, batching, memoization, precomputed ACLs)?
- How is elastic ranking configured (SLO-driven, load-driven, or cost-driven)? What guardrails prevent quality collapse?

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Describe it as a **three-layer delivery control loop**:
- **Ranking** optimizes content utility under budgets.
- **Server** enforces correctness (privacy) and stable contracts (GraphQL, pagination).
- **Client** enforces UX smoothness via buffering/prefetch, while containing cost via deterministic thresholds.

Then highlight the “Staff-level” insights:
- The performance bottleneck is often in “boring” entity hydration/materialization, not just in ML.
- Determinism is a scaling feature.
- Unification is about contracts and metrics, not just code consolidation.

### Follow-up questions (with answers)

1) **Why keep server→client page size fixed but ranking→server dynamic?**  
<details><summary>Answer</summary>
Fixed page size makes client behavior predictable: memory usage, UI behavior, request frequency, and debugging are stable. Dynamic ranking batch size stays internal so ranking can amortize compute for heavy consumers or reduce wasted work for new users without forcing client changes.
</details>

2) **How does the client decide whether to show cached stories vs wait for network?**  
<details><summary>Answer</summary>
It’s a latency budget tradeoff. Meta’s post says if prefetch/head load are slow, vend cache. Practically, you pick a threshold based on abandonment curves (how many users drop off after X ms) and update it via experiments or remote config.
</details>

3) **Why can’t ranking do privacy checks?**  
<details><summary>Answer</summary>
Meta says privacy logic is defined on the server. Ranking systems are often optimized for fast scoring on feature vectors, not for complex access-control graphs with policy evaluation. Keeping privacy in the server enforces a single correctness layer, while ranking can only use heuristics to avoid waste.
</details>

### Common mistakes
- Treating “video delivery” as only CDN/media bytes and ignoring feed serving/selection latency.
- Over-optimizing ranking models while ignoring entity hydration + privacy + response assembly.
- Making the client too “smart” without deterministic rules, causing unpredictable load patterns.

## 11. Key insights & reusable patterns

- **Deterministic edge behavior is a scalability feature.**
- **Rank big, ship small**: keep variability inside the datacenter boundary; keep client contracts stable.
- **Use buffers as cost controls**: an in-memory pool threshold is both a UX smoother and a rate limiter.
- **Have graceful degradation knobs**: elastic ranking variants, cache fallback, throttling.
- **Unification is about contracts**: UI signals, logging semantics, and feature meaning must be aligned before ranking can be unified.

## 12. Common misconceptions

- “Caching always improves UX.”  
  Caching improves latency, but can reduce relevance if it serves stale content; Meta explicitly balances this with freshness.

- “Ranking is the only expensive piece.”  
  Meta calls out privacy checks + GraphQL materialization as a meaningful CPU cost.

- “Variable page sizes are always better.”  
  Variable sizes can destabilize clients; Meta keeps the client contract fixed and moves variability behind the server boundary.

## 13. Revision cheat sheet

- **Three major systems**: ranking (RecSys), server (WWW), mobile (FB4A/FBiOS).
- **Unification steps**: unify tech stack (~1y) → migrate Watch to Reels UI (~1y) → unify ranking (Aug 2024) → ship unified video tab.
- **5 operating principles**: freshness, ranking decides order, vend minimal, deterministic fetching, show content only with clear intent signals.
- **Request types**: prefetch (startup), head load (open surface), tail load (scroll, but only if network pool \(\le 3\)).
- **Server layers**: GraphQL → video delivery stack → feed stack → ranking → TAO + privacy → materialization.
- **Capacity knobs**: caching + throttling + elastic ranking + dynamic pagination.

## 14. Self-test questions

1) Why does Meta emphasize “deterministic fetching,” and what breaks if fetching is non-deterministic?  
<details><summary>Answer</summary>
Determinism stabilizes request patterns, increases cache efficiency, and makes debugging reproducible. Non-determinism fragments caches, creates irreproducible bugs, and can amplify load via inconsistent retries/prefetching across clients.
</details>

2) What’s the difference between “dynamic pagination” and “fixed page size,” and why does Meta use both?  
<details><summary>Answer</summary>
Dynamic pagination is ranking deciding how many items it should rank/prepare internally per user (variable). Fixed page size is the server-to-client contract (constant, smallest possible). Meta uses both so ranking can amortize compute and personalize batch sizing without destabilizing client behavior.
</details>

3) Why can privacy checks dominate CPU even if ranking is sophisticated?  
<details><summary>Answer</summary>
Every request returns multiple IDs; for each, the server must fetch entities and evaluate access control rules, then build requested GraphQL fields. This multiplies per story, per request, at global volume; it becomes a fleet-wide CPU hotspot.
</details>

4) Why does the client only issue tail loads when the in-memory pool has \(\le 3\) network stories?  
<details><summary>Answer</summary>
To avoid overfetching (capacity cost) while still preventing the UI from running out of fresh content. It acts as a deterministic local rate limiter driven by buffer state.
</details>

5) When would real-time ranking “not change anything” after user interactions?  
<details><summary>Answer</summary>
If the new engagement signal snapshot available to ranking between two requests is similar (because the user didn’t do much, or because signals haven’t arrived due to pipeline latency), ranking has little new information to adjust the list.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Post bullets (top) | Explains end-to-end systems; mentions unification, mobile delivery details, and new features | 📰 intro; TL;DR; §2–§5 |
| “Video unification on Facebook” | Two-year unification enabled capabilities referenced later | 📰; §5.1 |
| “Ranking (RecSys)” | RecSys optimizes interests, supports flexibility, tight latency budgets, freshness bias | 📰; Keywords; §5.6 |
| “Server (WWW)” | Server brokers between mobile/web and RecSys; owns pagination/dedupe/signal collection; caching/throttling | 📰; §3; §5.4 |
| “Mobile … (FB4A/FBiOS)” | Mobile optimized beyond pixels; CSR enables local optimization sometimes | 📰; Keywords |
| “Why unify?” | Fragmentation hurts UX/dev velocity; prevents shared improvements; creator/advertiser overhead | 📰; §2; §5.1 |
| “Mobile and server technical stack unification” | Unify data models + architectures without UI changes; took a year; complex variables | 📰; §5.1 |
| Image 1 (Facebook-video-delivery-1) | Diagram illustrating stack unification (referenced visually) | Recreated conceptually in §5.1 diagram |
| Unification complexity bullets | Billions of users, huge codebases, audits, logging sensitivity, moving goal posts, ~50 engineer cutoff tradeoff, hundreds of logging params | 📰; §5.1 |
| “Migrating Watch users to a Reels surface” | Move VOD feed-chaining to immersive UI; ran hundreds of tests; took a year | 📰; §2 |
| “Unifying ranking across Reels and Watch” | Shipped Aug 2024; needed same UI signals; Like button example; mixed inventory without length bias | 📰; §2; Keywords |
| “The unified video tab” | New tab ships immersive UI + unified ranking + infra; includes Reels, VOD, live | 📰; TL;DR; §3 |
| “Video unification precursor” | Earlier attempt modernized Watch UI; learned infra not consolidated; ranking changes late; informed later ordering | 📰; §2 |
| “How … works” 5 principles | Freshness; ranking decides order; vend minimal; deterministic fetch; show content with clear signal | 📰; TL;DR; §13 |
| “Lifecycle … network request” | Introduces end-to-end request flow | 📰; §4; §3 diagram |
| Image 3 (lifecycle diagram) | Diagram of end-to-end request flow | §3 architecture diagram; §4 sequence diagram |
| Mobile sends request: prefetch/head/tail | Defines triggers; prefetch after startup; head load on navigation; tail load on scroll | 📰; §4; §5.2 |
| Prefetch+head load in flight | Vend whichever returns first; or cache if both slow | 📰; §4; §5.2 |
| Tail load threshold | Only request if in-memory pool has \(\le 3\) network stories; 4 network no; 4 cache yes | 📰; §5.3; TL;DR |
| Server receives request layers | GraphQL + schema; generalized video delivery stack; multiple backing sources; feed stack; ranking backend call | 📰; §5.4 |
| Server business logic list | Throttling, caching ranking results, gather model inputs, latency tracing, pipe client params | 📰; §5.4; §8 |
| Ranking receives request | Graph-based execution service orchestrates serving workflow | 📰; §5.6 |
| Ranking stages list | Retrieval, filtering, point-wise, list-wise, diversity control | 📰; §5.6 |
| Root video | Contextualize top stories for UX | 📰; Keywords; §5.6 |
| Elastic ranking | Dynamic ranking variants based on load/capacity | 📰; §5.7; TL;DR |
| Server receives response from ranking | Ranking returns IDs + metadata; server loads TAO; privacy checks; GraphQL materializes fields | 📰; §4; §5.5 |
| CPU usage callout | Privacy + materialization meaningful portion of global CPU; optimization reduces demand/power | 📰; §6.3 |
| Mobile receives response | Add to in-memory pool; prioritize by server sort key + viewed; defer to ranking; balance freshness vs performance/cost; media prefetching | 📰; §4; §5.3; §5.2 |
| “Dynamic pagination” section | Ranking controls ranked page size; server enforces deterministic fixed size to client; personalize by confidence; conserve capacity | 📰; §5.8; §7.2 |
| Image 4 (video-delivery-3) | Diagram illustrating dynamic pagination approach | §5.8 worked example + table |
| “Real-time ranking” section | Use async pipelines or piggyback signals; depends on latency/completeness; similar snapshot yields little adjustment; supports dedupe/diversity/exploration; defines responsiveness | 📰; §5.9; §7.3; §8 |
| YouTube video link | Embedded explainer video | Mentioned in 📰 as source media; not needed for understanding beyond text |

## References

- Meta Engineering — “Inside Facebook’s video delivery system” (2024-12-10): `https://engineering.fb.com/2024/12/10/video-engineering/inside-facebooks-video-delivery-system/`
- Yuriy A. Reznik — “Toward Efficient Multicodec Streaming” (SMPTE Motion Imaging Journal, 2023): `https://www.reznik.org/papers/JMI23_Multi_Codec_Streaming.pdf`
- Syntaqx — “Video on Demand” (user-generated platforms book chapter): `https://www.syntaqx.com/books/user-generated-platforms/video-on-demand`
