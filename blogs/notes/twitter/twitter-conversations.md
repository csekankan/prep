# Building and serving conversations on Twitter — Explained

> **Source:** [Building and Serving Conversations on Twitter](https://blog.x.com/en/engineering/building-and-serving-conversations-on-twitter) · Twitter Engineering · 2017-03-25  
> **Related sources used:** [How Twitter Uses Redis To Scale (Haplo)](http://highscalability.com/blog/2014/9/8/how-twitter-uses-redis-to-scale-105tb-ram-39mm-qps-10000-ins.html), [Tree data structure (for background)](https://en.wikipedia.org/wiki/Tree_(data_structure))  
> **Access notes:** The source post was accessible via `r.jina.ai` mirror (canonical host blocks some automated fetches). The post focuses on the capacity limitation and omits many implementation details (storage engine, APIs, ranking/pagination). Those omitted parts are explained as 🧠 engineering knowledge and marked as 💭 when hypothetical.  
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## TL;DR (5 bullets max)

- **📄 From the source:** Twitter conversation threads form a **tree** where replies can attach to almost any Tweet, not just the root.
- **📄 From the source:** A Tweet’s payload doesn’t contain enough info to build the whole tree; it only has **conversation ID (root Tweet ID)** and **in-reply-to Tweet ID (parent)**.
- **📄 From the source:** Twitter stores conversation graph metadata in **persistent graph storage** and in a **timeline cache called Haplo** (customized Redis).
- **📄 From the source:** For speed, they cache “all Tweets in the conversation” under a single key by conversation ID and build the tree on read.
- **📄 From the source:** Very large conversations can exceed cache limits (thousands of Tweets), causing **missing entries → missing replies** in the rendered thread.

## 1. Prerequisites — concepts you need first

- **Tree**: nodes (Tweets) connected by parent pointers (`in_reply_to`), with one root (the root Tweet).
- **Conversation ID**: the ID of the root Tweet of the thread.
- **Adjacency / parent-pointer representation**: store edges as “child → parent”.
- **Cache key hot-spotting**: one popular conversation ID attracts massive QPS (a hot key).
- **Timeout-driven partial results**: when a cache request times out, you may return partial data or omit entries.

## 2. The problem

### Context and requirements (functional + non-functional)

- **📄 From the source:** Users sometimes reply to a Tweet but don’t see the reply in the conversation view.
- **📄 From the source:** Conversations are highly flexible: replies can attach to “almost any Tweet” in the tree, meaning inserts can happen anywhere under the root.
- **Non-functional requirements (🧠):**
  - fast Tweet-page loads (tight latency budgets)
  - handle extreme hot keys (viral threads)
  - correctness: show replies in the right structural position
  - scalability: avoid unbounded reads on every page view

### Previous architecture and why it broke

- **📄 From the source:** Rendering the Tweet page pulls conversation data mostly from **Haplo**, a cache backed by customized Redis.
- **📄 From the source:** They cache conversation membership compactly (Tweet ID, author ID, parent ID).
- **📄 From the source:** Their simple caching strategy stores **all Tweets for a conversation ID under one key**, and on every load they fetch the full set and build the tree.
- **📄 From the source:** For very large conversations, the cache read becomes too large: request latency spikes, timeouts increase, and the cache omits entries beyond “thousands of Tweets per conversation”.

### Why the new solution is necessary

- **📄 From the source:** When entries are omitted, the tree-building step lacks edges/nodes, which causes missing replies in the UI.
- **🧠 Engineering knowledge:** The core issue is an **unbounded read pattern**: “fetch the whole conversation every time” does not scale with thread size or hot-key QPS.

## 3. The solution at a glance

The post mostly explains the limitation and a UI mitigation (better messaging). To understand the system design implications, it helps to visualize the current architecture:

```mermaid
flowchart LR
  U["User loads Tweet page"] --> FE["Tweet page service"]
  FE --> H["Haplo cache<br/>(custom Redis)"]
  FE --> G["Persistent graph storage"]
  H --> FE
  G --> FE
  FE --> U
```

- **📄 From the source:** Haplo serves the majority of Tweet page requests, but persistent graph storage exists as the durable representation.
- **🧠 Engineering knowledge:** A typical production design uses cache-first reads, with graph storage as fallback for cache misses and rebuilds.

## 4. How it works — step by step

### Running example

Assume a conversation rooted at Tweet `R`:

- `R` (root)
  - `A` replies to `R`
    - `B` replies to `A`
  - `C` replies to `R`
  - `D` replies to `B` (deep branch)

Each Tweet stores:

- `conversation_id = R`
- `in_reply_to_tweet_id = parent`

### Step-by-step read flow (Tweet page render)

1. **📄 From the source:** Tweet page service needs the entire conversation tree to show parents + replies in context.
2. **📄 From the source:** It reads a single cache key for `conversation_id = R` from Haplo.
3. **📄 From the source:** The cached value contains compact entries (Tweet ID, author ID, parent ID) for many Tweets in the conversation.
4. **📄 From the source:** Service builds a tree in memory: nodes are Tweets; edges are `in_reply_to` pointers.
5. **📄 From the source:** If the cache omits entries (because the conversation is too large), the service can’t place some nodes correctly → replies can appear missing.

### Sequence diagram

```mermaid
sequenceDiagram
  participant U as User
  participant S as Tweet page service
  participant H as Haplo cache
  participant G as Graph store

  U->>S: Load Tweet page (root R)
  S->>H: GET conversation_id=R
  alt cache hit and small enough
    H-->>S: All nodes (id, author, parent)
  else cache omits entries or times out
    H-->>S: Partial nodes only
    S->>G: Optional fallback read (missing nodes)
    G-->>S: Missing edges/nodes
  end
  S-->>U: Render conversation tree
```

## 5. Deep dive — internals

## 5.1 Why a single Tweet can’t reconstruct a conversation

- **📄 From the source:** A Tweet carries only:
  - `conversation_id` (root ID)
  - `in_reply_to_tweet_id` (parent ID)
- **📄 From the source:** From a leaf Tweet you can walk *up* via parent pointers to find ancestors, but you can’t discover *children/siblings* without an index of “what replies exist”.
- **🧠 Engineering knowledge:** That missing index is the conversation graph store: it’s effectively an inverted mapping from parent → children (or root → all nodes with parents).

## 5.2 Storage model implied by the post

- **📄 From the source:** “Persistent graph storage” stores compact metadata for each conversation Tweet.
- **📄 From the source:** Haplo cache stores the same compact metadata, under a single conversation ID key.

**🧠 Engineering knowledge (likely representation choices):**

- **Conversation membership**: `conversation_id -> {tweet_id, author_id, parent_id}*`
- **Tree building**: build `parent_id -> [child_ids...]` adjacency lists in memory.

**💭 Assumption / hypothetical schema:**

```text
conversation_nodes(conversation_id, tweet_id, author_id, parent_tweet_id, created_at)
PRIMARY KEY (conversation_id, tweet_id)
INDEX (conversation_id, parent_tweet_id)
```

The index on `(conversation_id, parent_tweet_id)` is what makes “get children of X within this conversation” cheap.

## 5.3 Why “store all nodes under one cache key” becomes a tail-latency trap

- **📄 From the source:** Viral conversations lead to **hot keys** and can exceed a “thousands of Tweets” cap.
- **🧠 Engineering knowledge:** Even if the average conversation is small, tail cases dominate:
  - a single cache key read becomes megabytes
  - network + serialization cost grows with thread size
  - cache server CPU spikes, increasing latency for everyone
  - timeouts cause partial reads, which create correctness problems

**Worked example (bytes on the wire):**

- **💭 Assumption / hypothetical:** each cached node entry needs:
  - Tweet ID (8 bytes)
  - author ID (8 bytes)
  - parent Tweet ID (8 bytes, or 0/null)
  - overhead (encoding + separators), say 16 bytes
  - total ~40 bytes/node
- For 5,000 nodes, payload ~200 KB (plus protocol/metadata).  
  At high QPS (viral thread), this quickly becomes a bandwidth + CPU amplifier.

## 5.4 Hot-key detection and “aggressive in-service caching”

- **📄 From the source:** Haplo includes **hot-key detection** and can “aggressively cache responses in-memory within services.”
- **🧠 Engineering knowledge:** This is effectively a second-level cache:
  - L1: in-process memory cache in the Tweet page service
  - L2: Haplo distributed cache
  - L3: persistent graph storage
  It reduces pressure on the cache cluster during hot spikes but does not solve the unbounded-read issue for very large keys.

## 5.5 What to do about “unbounded conversation reads” (design options)

The post does not describe the backend fix, but here are common approaches, with tradeoffs:

### Option A: Cap the tree and rank replies

- **🧠 Engineering knowledge:** Don’t try to show “all replies” for huge threads; show:
  - a ranked subset (Top replies)
  - recent replies
  - direct replies to the viewed Tweet
- **Tradeoff:** correctness vs product expectations; you must clearly message what’s omitted (the post mentions UI messaging changes).

### Option B: Shard the conversation cache key

- **🧠 Engineering knowledge:** Instead of one key per conversation, store multiple shards:
  - `conv:R:shard:0`, `conv:R:shard:1`, ...
  - or `conv:R:parent:A -> child_ids`
- **Benefit:** smaller per-request payloads; can fetch only needed portions.
- **Tradeoff:** more cache keys and more cache operations per render; needs careful latency engineering.

### Option C: Page the conversation and expand on demand

- **🧠 Engineering knowledge:** Render a partial tree initially and fetch deeper branches when the user expands them.
- **Tradeoff:** adds client complexity and extra round trips; must preserve a good UX.

### Option D: Precompute “thread slices” for viral conversations

- **🧠 Engineering knowledge:** When a conversation becomes hot, run a background job that:
  - computes a compact renderable structure
  - stores it in an optimized format (e.g., prebuilt adjacency lists + ordering)
- **Tradeoff:** complexity; must handle continuous new replies and edits/deletes.

## 6. Scaling & performance math

### 6.1 The real bottleneck: tail conversation size × hot-key QPS

- **📄 From the source:** Only a “small number” of conversations exceed the cache limit, but they are observed regularly.
- **🧠 Engineering knowledge:** Those are the conversations that become hot and drive:
  - cache timeouts
  - service tail latency
  - correctness regressions (missing replies)

### 6.2 Latency budget sketch (Tweet page)

- **💭 Assumption / hypothetical:** If Tweet page total budget is 200 ms at p95:
  - cache read must be ~10–30 ms
  - tree build in memory maybe ~1–10 ms for a few thousand nodes
  - rendering/serialization and other calls consume the rest
- For very large threads, cache read dominates and times out; the system chooses availability (return partial) over completeness.

## 7. Design decisions & alternatives

| Goal | Current approach (per post) | Alternative | Tradeoffs |
| --- | --- | --- | --- |
| Fast common-case loads | Cache conversation under one key | Sharded keys | More requests but bounded payload |
| Handle viral threads | Hot-key detection + in-service caching | Separate “viral conversation” path | Complexity but safer tail behavior |
| Correct tree structure | Build from full node set | Page/expand tree | UX + additional fetches |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Hot conversation key | Key-QPS metrics, cache CPU | Timeouts, missing replies | In-service caching; degrade gracefully | Shard keys; rate limits; precompute |
| Cache partial omission | Missing-node counters | Reply not shown | Fallback to graph store; message user | Avoid unbounded reads |
| Graph store overload (fallback storm) | Graph read QPS spikes | Wider outage | Circuit breaker; serve degraded | Ensure cache can absorb spikes |
| Inconsistent graph edges | Integrity checks | Broken tree ordering | Rebuild from source-of-truth | Idempotent writes + audits |

## 9. Critical evaluation

- **Strengths**
  - **📄 From the source:** Clear explanation of the data model constraints: parent pointers are insufficient; you need whole-tree storage.
  - Uses caching + hot-key detection for the common case.
- **Weaknesses**
  - The single-key “store everything” cache strategy creates an unbounded-read tail-latency cliff.
  - Public post doesn’t specify the long-term backend fix (beyond UI messaging).
- **Improvements (💭)**
  - Move to “fetch only what you need”: sharded keys or parent→children adjacency caching.
  - Add explicit product semantics for huge threads (ranked/paged views).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start from the data model: tree structure with arbitrary inserts below root.
- Explain why naive reconstruction is impossible from a single Tweet.
- Show the cache-first architecture and why it fails on tail cases (unbounded reads + hot keys).
- Propose a principled fix: bounded payloads (shard/paginate), graceful degradation, and a migration plan.

### Follow-up questions with model answers

- **Q: Why not just query “replies to Tweet X” dynamically?**  
  **A:** You need a fast index for children; doing it on the fly without precomputed adjacency or caching becomes too expensive under hot threads. Also, you usually need more context than direct children (ranking, ancestors).

- **Q: How would you design the cache keys?**  
  **A:** Prefer bounded reads: cache adjacency lists per parent (or chunked by ranges), and fetch only the pieces needed for the current render, with prefetch for nearby nodes.

- **Q: What metrics would you watch?**  
  **A:** per-key QPS distribution, cache payload size, cache latency by payload bucket, timeout rate, missing-node rate, and graph-store fallback QPS.

### Common mistakes

- Assuming “cache everything under one key” is always simpler and safe.
- Ignoring tail behavior and hot-key amplification.
- Not defining product semantics for “too large to show everything”.

## 11. Key insights & reusable patterns

- Parent pointers alone don’t make a navigable tree; you need a child index.
- Unbounded reads are the enemy of tail latency.
- Hot-key detection helps, but doesn’t fix fundamental payload growth.
- Design for graceful degradation: correctness messaging + bounded work.

## 12. Common misconceptions

- **“Only a small % of keys are huge, so it’s fine.”** Those keys often dominate traffic and incidents.
- **“Caching bigger values is free if RAM is big.”** Network + serialization + CPU become the bottleneck first.

## 13. Revision cheat sheet

- Tweet contains: `conversation_id` (root), `in_reply_to` (parent)
- Stored in: persistent graph storage + Haplo (custom Redis cache)
- Cached strategy: all nodes under one conversation key
- Failure mode: huge conversations → cache latency/timeouts → omitted nodes → missing replies

## 14. Self-test questions

<details><summary>Why can’t you build the full conversation tree from a Tweet’s payload alone?</summary>
Because you can only walk up the parent chain. To discover replies (children/siblings) you need an index of child edges for many Tweets in the conversation.</details>

<details><summary>What makes “one cache key per conversation” dangerous?</summary>
The read size grows with conversation size. For viral threads that become hot keys, this amplifies bandwidth/CPU and pushes cache reads into timeouts, causing partial/incorrect renders.</details>

<details><summary>What’s a principled way to make conversation rendering scale?</summary>
Bound the work per request: shard cached data (e.g., parent→children lists), page/rank replies, and fetch only needed subtrees, with well-defined UX semantics for very large threads.</details>

## References

- Twitter Engineering: [Building and Serving Conversations on Twitter](https://blog.x.com/en/engineering/building-and-serving-conversations-on-twitter)
- HighScalability: [How Twitter Uses Redis To Scale (Haplo)](http://highscalability.com/blog/2014/9/8/how-twitter-uses-redis-to-scale-105tb-ram-39mm-qps-10000-ins.html)
- Wikipedia: [Tree (data structure)](https://en.wikipedia.org/wiki/Tree_(data_structure))
