# Scaling Ads Serving: Find and Eliminate Redundant Operations — Explained

> **Source:** [Scaling Ads Serving: Find and Eliminate Redundant Operations](https://www.reddit.com/r/RedditEng/comments/1gzua17/scaling_ads_serving_find_and_eliminate_redundant/) · Reddit Engineering · (post date shown as “2y ago” in fetch)
> **Related sources used:** (none required beyond the post; added background is labeled 🧠)
> **Access notes:** Source was fully accessible via `reddit.com` WebFetch.
> **Reading time:** ~45–60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Reddit’s **Ad Serving Platform** team explains a scaling project inside Reddit’s ad-serving stack. Their job is to keep the core serving workflow reliable and elastic so that many “vertical” ads product teams can plug in models and business logic without breaking the system.

**What the system does (their basic requirements).** The ad server’s functional requirements are: accept front-end requests, select ads, and integrate multiple product teams’ models so ads maximize advertiser ROI while keeping users engaged.

**How the architecture evolved.** They started with a single service, then hit scaling limits as advertisers grew. They responded by **sharding their customer base** and iterating through multiple redesign phases. In the then-current **v2.1** architecture, a front-door service called **Ad Selector** validates/enriches requests, fans out to **Ad Shards**, and aggregates shard results. Heavy targeting and modeling can live in shard services that scale independently.

**The scaling problem: multi-slot requests created hidden \(O(N)\) work.**
1. To fill multiple ad **slots** (placements) on a page, the system originally sent **slot-specific context** to shards so they could do eligibility filtering and ranking per slot.
2. That design was easy to implement because it reused the single-slot workflow: “do the pipeline for slot 0, then slot 1, …”.
3. But it had a big unintended cost: most of the shard pipeline work (candidate sourcing, many filters, heavy model inference, networking/middleware overhead) was repeated once per slot.
4. As a result, shard workload scaled as \(O(N)\), where \(N\) is the number of slots in the request — not because the algorithms were bad, but because the workflow was structured to repeat too much work.

**Why “just add infrastructure” wasn’t enough.** They point out several practical limits: clusters can hit scheduling/capacity constraints, adding more shards can increase upstream load, and the latency/availability tradeoff becomes harder as the workflow grows longer (more operations = more chances for timeouts/failures).

**Their key insight.** Only a *small slice* of the overall workflow truly needs slot-level information. They call out that:
- in the sourcing stage, slot context doesn’t matter (user context does),
- in filtering, **less than 5%** of actions really need to be slot-aware (examples: brand safety checks, negative keyword filters tied to adjacency/placement rules),
- heavy model execution can often be made effectively slot-independent by using a different, lower-cardinality feature to avoid repeated invocations,
- final ranking must remain slot-aware.

**The fix: split the pipeline into global vs slot-aware work.**
1. **Global stage (once per request):** do candidate sourcing, do slot-independent filtering, and run heavy model inference once.
2. **Slot-aware stage (per slot):** run only the necessary slot-aware eligibility checks, then do final ranking per slot.
3. With this rewrite, the dominant heavy stages stop scaling with slot count: the shard pipeline’s work goes from \(O(N)\) to \(O(1)\) with respect to slots, and networking/middleware load drops accordingly.

**How they rolled it out safely (two phases).**
- **Phase 1 (compatibility):** introduce **new Thrift APIs** that separate global vs slot-specific metadata. Send the new requests to shards, but translate them into multiple legacy requests and run the old pipeline in parallel. Merge the legacy outputs back into the new response format, leaning on the existing integration test suite.
- **Phase 2 (behavior change):** remove the loop and legacy translations, replacing them with the new pipeline that computes global work once and then applies slot-aware filtering/ranking.

**Results they report (all numbers below are from the post).**
- Shard pipeline QPS dropped by about **50%**.
- Shard network-in dropped by about **50%** and network-out by about **35%**.
- Heavy model inference server QPS dropped by about **42%**.
- Resource allocation dropped by about **30%** for Ad Selector, nearly **50%** for shards, and around **35%** for inference servers.
- Availability increased (they attribute this to fewer per-request operations and therefore fewer opportunities for failures).
- They describe the savings as “**millions** in annual infrastructure savings” and say the extra capacity unblocked compute for other product development.

**Their lesson.** The big takeaway is that **request-pattern design** (what you repeat and what you don’t) can drive fundamental scaling improvements — sometimes much more than low-level code optimization.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Reddit Ad Serving Platform team** | The infrastructure team responsible for the core serving workflow and scaling/availability for ads selection. |
| **Ad serving** | The backend process that selects which ads to show in response to a front-end request. |
| **Ad Serving Infrastructure** | The compute + networking + operational system that runs ad selection reliably and elastically. |
| **Ad Serving Platform** | The “integration layer” that makes it easy for multiple ads product teams to plug in models and logic. |
| **Vertical teams** | Separate product teams shipping specific ads products/models that run within the shared platform. |
| **Ad Selector** | Front-door service: validates/enriches requests, fans out to shards, and aggregates results. |
| **Ad Shard / Ad Shards** | Backend services that run heavy actions (targeting, model inference, ranking) for a partition of advertisers. |
| **Sharding** | Splitting advertisers/customers across multiple shard instances to scale horizontally. |
| **Architecture v2.1** | The “current” architecture described where heavy work runs in scalable shard services behind Ad Selector. |
| **Slot / placement** | A single ad opportunity on a page; one request can ask for multiple slots. |
| **Multi-slot request** | A request that needs ads for multiple placements, which can unintentionally multiply work if handled naively. |
| **Slot-specific context** | Features describing a particular placement (position, adjacency constraints) used for eligibility and ranking. |
| **Candidate sourcing** | The stage that gathers possible ads to consider before filtering/ranking. |
| **Filtering / eligibility** | Steps that remove ineligible ads based on constraints (policy, targeting, business rules). |
| **Brand safety** | Rules preventing ads from appearing next to unsafe or sensitive content; often depends on slot adjacency. |
| **Negative keyword filtering** | A filter that excludes ads based on forbidden keywords in nearby content; can be slot-aware. |
| **Ranking** | Ordering candidate ads by predicted value (relevance, engagement, ROI), which must consider slot context. |
| **Heavy model** | A compute-expensive ML model used to score candidates; reducing invocations yields large savings. |
| **Inference server** | The service that runs heavy model scoring requests from shards. |
| **Lower-cardinality feature** | A feature with fewer distinct values; using it can reduce the number of distinct model invocations needed. |
| **Workflow orchestration** | How the end-to-end request stages are organized (who calls whom, in what order). |
| **Redundant operations** | Work repeated per slot that doesn’t change outcomes (or adds no business value) at the per-slot level. |
| **\(O(N)\) vs \(O(1)\)** | Here, how per-request work scales with number of slots \(N\): old repeated most work per slot, new runs heavy work once. |
| **Networking / middleware load** | Extra overhead from more RPCs, more serialization, more connections, and more retries when work repeats. |
| **Fanout** | Sending parallel shard requests from Ad Selector to multiple shard instances. |
| **Aggregation** | Merging shard responses into the final set of ads to return to the front end. |
| **Thrift** | RPC framework used for evolving request/response APIs across services. |
| **Thrift API** | The interface contract between Ad Selector and shards (and internal stages), used to introduce global vs slot metadata. |
| **RPC** | Remote procedure call; a network call between services that adds latency and failure surface. |
| **Legacy request** | The old per-slot request format that Phase 1 translated into while keeping behavior stable. |
| **Pipeline** | The ordered stages inside shards that source candidates, filter, run models, and rank ads. |
| **Compatibility layer** | Phase 1 approach: new APIs map into old behavior so rollout can be validated safely. |
| **Integration tests** | Existing end-to-end tests they relied on to validate Phase 1 without changing shard behavior. |
| **Stages (selector refactor)** | They introduced explicit stages in Ad Selector returning structs for unit testing and diagnostics. |
| **Analytics / diagnostics** | Instrumentation added during migration to measure outputs stage-by-stage and detect regressions. |
| **QPS** | Queries per second; used to quantify how much traffic/workload services handle (shards/inference). |
| **Availability** | The fraction of requests successfully served; improves when fewer operations can fail/timeout per request. |
| **Long-tail requests** | Slow “tail” requests that dominate p95/p99 latency and resource usage; reduced by removing repeats. |
| **Resource allocation** | Provisioned CPU/memory capacity for services; they report large reductions after the refactor. |
| **Infrastructure cost** | Cluster spend; they report the optimization translated into “millions” in annual savings. |

## TL;DR (5 bullets max)

- **📄 Core idea:** Multi-slot ad requests accidentally turned “evaluate candidates per slot” into “re-run most of the pipeline per slot,” making shard work scale as \(O(N)\) in number of slots.
- **📄 Fix:** Split the pipeline into **global** work (slot-independent) and **slot-aware** work (eligibility + final ranking), so heavy work runs once per request → \(O(1)\) heavy stages.
- **📄 Migration:** Introduce new Thrift APIs + staged rollout: first wrap/translate into legacy requests in parallel, then replace the legacy looping pipeline.
- **📄 Outcome:** ~50% drop in shard QPS, ~42% drop in inference QPS, availability up, and large infra cost reductions (selector, shard, inference).
- **🧠 Reusable pattern:** Treat “more opportunities” (more slots) as a scaling dimension; explicitly decide which computations should scale with slots vs. stay request-global.

## 1. Prerequisites — concepts you need first

- **Ad selector vs shard** (🧠): A common ads-serving pattern where a front-door service (“selector”) validates/enriches the request and fans out to one or more backend “shards” that do expensive candidate selection and scoring.
- **Fanout + aggregation** (🧠): Sending parallel RPCs to multiple backends and combining results. Often the biggest tail-latency and availability driver.
- **“Slot” / “placement”** (🧠): A page can have multiple ad opportunities (slots). Each slot can have distinct constraints (position, adjacency rules, content sensitivity).
- **Big‑O in production** (🧠): \(O(N)\) here is about how *work per request* grows as the number of slots \(N\) grows, not about algorithm textbooks.
- **Thrift RPC** (🧠): IDL + codegen RPC framework; the post uses it for evolving APIs safely.

## 2. The problem

### Context and requirements (functional + non-functional)

- **📄 Functional:** Accept a front-end ad request and produce a curated set of ads.
- **📄 Functional:** Integrate multiple ads products and models so they can influence selection.
- **📄 Non-functional:** Scale with growth in DAUs, advertisers, and stricter SLAs; keep availability high and cost sane.

### Previous architecture and why it broke

- **📄 Architecture v2.1:** Expensive targeting/modeling lives in a dedicated, scalable service (an “ad shard”) that handles a subset of advertisers; the selector fans out to shards and aggregates.
- **📄 Multi-slot requests:** To fill multiple slots, the system sent *slot-specific context* to shards so they could filter and score for that slot.

**The hidden scaling bug (the “redundant work”):**

- **📄** Slot-specific processing increased shard load sharply because many expensive actions were re-run for each slot.
- **📄** Only a small subset of actions truly needed slot-level context, but the way the workflow was structured caused far more work to scale with slots than necessary.

### Why the new solution is necessary

- **📄** Throwing more infra at the problem has limits (scheduler/capacity, upstream backpressure, availability tradeoffs).
- **📄** The team realized “workflow shape” (what repeats, what doesn’t) can dominate performance more than micro-optimizations.

## 3. The solution at a glance

### High-level diagram

```mermaid
flowchart LR
  FE["Frontend"] --> AS["Ad Selector"]
  AS -->|fanout RPC| SH["Ad Shards"]
  SH --> INF["Heavy model inference service"]
  SH --> AS
  AS --> FE
```

### One-paragraph explanation

- **📄** The team refactored multi-slot selection so that slot-independent stages (candidate sourcing, most filtering, heavy model execution with a lower-cardinality feature) run once per request, and only the genuinely slot-aware stages (a small slice of filtering + final ranking) run per slot. This turns the dominant shard workload from \(O(N)\) to \(O(1)\) with respect to slot count, while preserving slot-specific ranking quality.

## 4. How it works — step by step

### Running example

💭 **Hypothetical running example (numbers for clarity):**

- A Home feed page needs **3 ad slots**: `slot0` (top), `slot1` (middle), `slot2` (bottom).
- The selector fans out to **K shards** (e.g., per advertiser partitioning).
- Each shard runs:
  - candidate sourcing,
  - filtering,
  - heavy model scoring,
  - ranking,
  - returns “local winners” back to the selector.

### Old behavior (before): slot loop drives redundant work

**📄** The design “just provide slot-specific context to each shard request” was straightforward, but it implicitly made most shard actions happen once per slot.

1. Selector receives request and enriches with user context.
2. For each slot \(i \in \{0,1,2\}\):
   1. Selector sends shard RPCs with slot context.
   2. Shards re-run large portions of sourcing/filtering/model execution.
   3. Selector aggregates per-slot results.

**Result:** Work roughly scales with number of slots \(N\) → \(O(N)\) pipeline work per request.

### New behavior (after): separate global vs slot-aware stages

**📄** Key observation: “only a small slice” of the workflow is truly slot-aware.

1. **Global stage (once per request):**
   - **📄 Candidate sourcing:** slot context not needed.
   - **📄 Filtering:** only <5% of actions need slot context.
   - **📄 Heavy model execution:** use a lower-cardinality feature that preserves results while reducing invocations.
2. **Slot-aware stage (per slot):**
   - **📄 Slot-aware filtering:** brand safety / negative keyword checks tied to slot adjacency rules.
   - **📄 Final ranking:** must be slot-aware.

### Sequence diagram (conceptual)

```mermaid
sequenceDiagram
  participant FE as Frontend
  participant AS as Ad Selector
  participant SH as Ad Shard
  participant INF as Inference service

  FE->>AS: Request (needs N slots)
  AS->>SH: Global RPC (user context, not per-slot)
  SH->>INF: Heavy model scoring (once/request)
  INF-->>SH: Scores
  SH-->>AS: Global candidates + scores
  loop "for each slot i"
    AS->>SH: Slot-aware filter/rank RPC (slot context i)
    SH-->>AS: Slot i winners
  end
  AS-->>FE: Ads for all slots
```

## 5. Deep dive — internals

## 5.1 Where the redundancy came from

- **📄** Multi-slot selection was implemented by “reusing most of the single-slot workflow” and adding slot context, which unintentionally made:
  - upstream RPC/middleware load scale with \(N\),
  - storage lookups repeat per slot,
  - heavy model inference repeat per slot,
  - long-tail latency worsen (more operations → more failure/timeout surface).

🧠 **Engineering lens:** When a workflow is repeated per slot, it often repeats:

- network work (RPC fanout, connection pools),
- CPU work (feature building, scoring),
- cache misses (keyed on slot features),
- and *risk* (more opportunities for “one of N things fails”).

## 5.2 Classifying stages by “slot dependency”

**📄 From the source:**

- **Candidate sourcing:** slot-independent; depends on user context.
- **Filtering:** mostly slot-independent; a small subset is slot-aware.
- **Heavy model execution:** can often be made slot-independent by using a lower-cardinality feature (so fewer distinct invocations).
- **Ranking:** slot-aware.

🧠 **A practical technique:** Write down each stage’s inputs and ask:

- Does the output change if we change *only* the slot position?
- If yes, is it because of *hard constraints* (eligibility) or because of *preference* (ranking)?

This is the key step that turns “we need slot context” into “we need slot context only here.”

## 5.3 Migration strategy: evolve APIs first, then change semantics

**📄 Phase 1 (compatibility layer):**

- Introduce new Thrift APIs separating global vs slot-specific metadata.
- Send new requests to shards, translate into multiple legacy requests, run old pipeline in parallel.
- Parse/merge local auction results into the new response type.
- In selector: introduce explicit “stages” where each returns a struct → better unit tests + analytics/diagnostics.

**📄 Phase 2 (remove the loop):**

- Remove looping logic + legacy request translation.
- Implement a new shard pipeline that does global candidate selection once, then slot-specific filtering/ranking.

🧠 **Why this is a strong migration pattern:**

- You decouple *interface change* (new request/response types) from *behavior change* (new semantics).
- You minimize blast radius by leaning on existing integration tests.
- You make correctness measurable (stage-by-stage analytics).

## 6. Scaling & performance math

### 6.1 What \(O(N)\) vs \(O(1)\) means here

Let:

- \(N\) = number of ad slots requested,
- \(C_s\) = average cost of “slot-independent” work,
- \(C_p\) = average cost of “per-slot” work,
- Old design does \((C_s + C_p)\) per slot.

**💭 Hypothetical model:**

- Old cost per request: \(N \cdot (C_s + C_p)\)
- New cost per request: \(C_s + N \cdot C_p\)

If most cost is in \(C_s\) (candidate sourcing + heavy inference), you get close to “\(O(1)\) expensive work.”

### 6.2 Source-reported wins (use as the “ground truth”)

- **📄** QPS to shard pipeline: ~50% reduction.
- **📄** Network-in to shards: ~50% reduction; network-out: ~35% reduction.
- **📄** QPS to heavy inference server: ~42% reduction.
- **📄** Resource allocation: selector down ~30%; shards down ~50%; inference down ~35%.

🧠 **Availability intuition:** Fewer operations per request reduces the probability that *any* sub-operation times out or errors, so end-to-end availability rises even if component error rates are unchanged.

## 7. Design decisions & alternatives

| Decision | Why it works here | Alternative | Tradeoffs |
| --- | --- | --- | --- |
| **Separate global vs slot-aware stages** | 📄 Most stages don’t need slot context | Cache per-slot results | Cache keys explode with slot features; invalidation is hard |
| **Lower-cardinality feature for heavy model** | 📄 Reduces repeated inference calls | Batch inference across slots | Needs careful batching; still repeats feature building |
| **Two-phase migration with compatibility layer** | 📄 Safer correctness + faster rollout | “Big bang” rewrite | Hard to validate; bigger outage risk |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **Global/slot split changes outcomes** | Stage-by-stage diff metrics (📄 analytics/diagnostics) | Relevance regression | Roll back to legacy pipeline | Canary + shadow execution (Phase 1) |
| **Slot-aware filters applied in wrong stage** | Eligibility mismatch alerts | Brand-safety/compliance risk | Hotfix stage ordering | Explicit “slot-dependent” classification reviews |
| **Reduced inference calls cause drift** | Offline eval + online A/B | ROI drop | Adjust feature choice; revert | Versioned models + guardrail metrics |
| **RPC fanout overload** | p99 latency + error spikes | Availability loss | Shed load; degrade gracefully | Fewer RPCs via global stage (📄) |

## 9. Critical evaluation

- **Strength:** 📄 Addresses the dominant cost driver (workflow repetition), not micro-optimizations.
- **Strength:** 📄 Migration plan is correctness-first and test-friendly.
- **Risk (🧠):** “Lower-cardinality feature” can be a hidden coupling: if it’s too coarse, it may under-personalize or bias scoring. Needs continuous monitoring.
- **Opportunity (🧠):** This pattern generalizes: for multi-entity requests (multi-slot, multi-item, multi-region), explicitly decide which stages are request-global.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with the scaling symptom (shard QPS and inference QPS rising with slots).
- Show the key insight: only a small fraction of work truly depends on slot context.
- Explain how you proved it (instrumentation + stage diffs).
- Describe the rollout: API evolution + shadow traffic + staged removal of legacy loop.
- Close with measured wins (the source’s % reductions).

### Follow-up questions with model answers

1. **How do you decide if a stage is slot-dependent?**  
   🧠 Treat the slot context as a variable and run “counterfactual” tests: keep everything fixed and change only slot features; if outputs differ, the stage is slot-dependent. Then ask whether the dependence is required (hard constraint) or optional (ranking preference).

2. **How do you migrate safely in a multi-team codebase?**  
   📄 Introduce new APIs first and translate to legacy behavior; rely on existing integration tests; add stage boundaries with unit tests and analytics.

3. **How does this improve availability?**  
   🧠 With fewer RPCs and fewer repeated operations, you reduce the number of chances for timeouts/errors. Tail latency and partial failures drop.

## 11. Key insights & reusable patterns

- **“Slot explosion” is a scaling axis.** If you don’t design for it, you’ll pay \(N\times\) costs silently.
- **Separate correctness from preference.** Eligibility checks are different from ranking; don’t mix them in a way that forces repeats.
- **Migrate by decoupling API change from behavior change.**

## 12. Common misconceptions

- **“Just cache it.”** Caching can help, but if slot context is part of the cache key, you may rebuild the same explosion in cache space and invalidation complexity.
- **“Model inference is the only expensive part.”** 📄 The post highlights network/middleware and repeated pipeline steps as major contributors too.

## 13. Revision cheat sheet

- **Goal:** Convert multi-slot selection from “repeat pipeline per slot” to “global once + slot-aware minimal per slot.”
- **Technique:** Classify stages by slot dependency; move slot-independent stages ahead of the slot loop.
- **Migration:** New Thrift APIs → shadow/translate → remove legacy loop.
- **Win metrics:** shard QPS, inference QPS, network in/out, availability, resource allocation.

## 14. Self-test questions

1. What makes a computation “slot-aware” vs “request-global”?  
<details><summary>Answer</summary>Slot-aware outputs change when only slot context changes (position/adjacency/placement constraints). Request-global outputs depend only on shared request context (user/query/session) and can be computed once.</details>

2. Why can removing redundant work increase availability even if code correctness is unchanged?  
<details><summary>Answer</summary>Because each additional RPC/stage adds a new chance to time out or error; fewer operations reduce the overall failure surface and tail latency.</details>

3. Why is “change the API first” often safer than “change behavior first”?  
<details><summary>Answer</summary>It lets you keep semantics stable while introducing observability, tests, and compatibility layers, then flip semantics with lower risk and easier rollback.</details>

## References

- 📄 Reddit Engineering: [Scaling Ads Serving: Find and Eliminate Redundant Operations](https://www.reddit.com/r/RedditEng/comments/1gzua17/scaling_ads_serving_find_and_eliminate_redundant/)

