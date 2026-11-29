# How Walmart rebuilt Autocomplete backend (prefix-hash + Memcached) — Explained

> **Source:** [How we rebuilt the Walmart Autocomplete Backend](https://medium.com/walmartglobaltech/how-we-rebuilt-the-walmart-autocomplete-backend-10efe71d624a) · Walmart Global Tech (Medium) · Jan 6, 2021  
> **Related sources used:**  
> - Memcached design constraints (no native replication): [Memcached Documentation](https://docs.memcached.org/)  
> - Memcached protocol/TTL semantics: [Basic Text Protocol](https://docs.memcached.org/protocols/basic/)  
> - Target comparison note (same workspace): [Target AutoComplete: Real Time Item Recommendations at Target](https://tech.target.com/blog/target-autocomplete)  
> **Access notes:** Fully accessible via the source URL.  
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**What problem Walmart is solving.** Search **autocomplete** must return suggestions extremely fast—ideally on *every keystroke*. That creates a traffic pattern where autocomplete QPS can exceed search QPS (because a single user query becomes many prefix queries: `"a"`, `"ap"`, `"app"`, …).

**The legacy system.** Walmart’s original autocomplete service used a **trie-like structure**—specifically a **TST (ternary search trie)**—built once per day:

- An offline job produces a data file of `(suggestion, score)` pairs (scores reflect popularity/frequency, etc.).
- Once per day, the service parses the file and constructs an in-memory TST.

As grocery became important, Walmart “forked” the service: one autocomplete for e-commerce and another for online grocery. Both ran on-prem.

**Why it became painful.** The legacy approach created four main issues:

1. **Memory-bound:** Total suggestions were limited by a single server’s memory.
2. **Latency tax via reverse proxy:** To increase capacity, they scaled horizontally behind a reverse proxy, adding network hops and latency.
3. **Operational friction:** Deploy/rollback was difficult.
4. **Unnecessary routing split:** Mobile/web routes were separated without a strong need.

**What Walmart wanted from the rebuild.**

- Unify into **one multi-tenant backend** (e-commerce + grocery, and “Omni Search” variants).
- Containerize and deploy to the cloud (Kubernetes).
- Scale without reverse proxy and without being limited by per-pod memory.
- Make feature work easier by moving the data structure to an external distributed cache.

**Core idea: serialize the trie into a prefix-hash key/value store.**

Instead of storing the trie nodes in memory and doing per-request traversal + sorting, Walmart:

- Builds a hash table keyed by prefixes.
- Stores only the **top \(S\)** suggestions per prefix, **pre-sorted**.
- Uses **Memcached** as the distributed cache for these key/value pairs.

The blog calls this structure a **prefix hash tree**.

**Why this changes latency big‑O.** The blog breaks trie retrieval into:

- Traverse prefix length \(N\): \(O(N)\)
- Collect completions \(M\): \(O(M)\) (assuming bounded word length tail)
- Sort by score: \(O(M \log M)\)

Then it notes that in real UI:

- You only show top \(S\) suggestions (e.g., 8–10).
- Users rarely type more than \(N\) ~ 20–30 chars before autocomplete becomes irrelevant.

So Walmart’s trick is:

- During offline build, keep a bounded top \(S\) set for each prefix (via a bounded priority queue).
- Persist each prefix’s top \(S\) as a pre-sorted array.

That yields \(O(1)\) lookup and \(O(1)\) return of the top \(S\) suggestions.

**Handling multiple datasets (multi-tenancy + experiments).** Autocomplete results differ by:

- Experience: e-commerce vs grocery vs omni.
- Category filters (electronics vs all).
- A/B test variant.

So Walmart prefixes the cache key with a compact code, e.g.:

- `'aeE~app'`: A/B variant `a`, e-commerce `e`, electronics `E`, prefix `app`
- `'bg0~app'`: variant `b`, grocery `g`, all categories `0`, prefix `app`

**Capacity planning result.** Walmart measured the cache footprint by JSON-ifying the hash table and provisioned **3×** buffer for growth and A/B tests. They report:

- **~65 million** key/value pairs stored in **8 GB**
- ≈ **125 bytes per pair**

**Latency result (including remote cache hop).**

- Majority of requests served in **< 10 ms** vs legacy **12–14 ms**.
- Cache read itself was **< 1 ms**; remaining **8–9 ms** was network round trip.
- They replicated caches by geography (co-locating customer-facing services and the cache) and built redundancy within each geo.

**Final architecture.** Two components:

- **Writer service (cron):** daily job that builds the prefix-hash structure and populates the cache.
- **Reader service:** front-end-facing API that fetches top suggestions from the nearest cache cluster and returns results in near-constant time.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Autocomplete** | Search suggestions returned as the user types a prefix, ideally on every keystroke. |
| **Suggestion** | A candidate query string (e.g., “apple iphone”) paired with a score. |
| **Score** | Precomputed ranking score (popularity, frequency, etc.) used to sort suggestions. |
| **Trie** | Tree where each node is a prefix; supports prefix lookup by traversing characters. |
| **TST (ternary search trie)** | Trie variant where each node stores one character and has three children (less/equal/greater). Used in Walmart’s legacy system. |
| **Prefix** | The typed string so far (e.g., “app”). |
| **Prefix length \(N\)** | Number of characters in the prefix to look up. |
| **Completions \(M\)** | Number of suggestions matching a prefix before limiting to top \(S\). |
| **Top \(S\)** | Number of suggestions returned to the UI (commonly 8–10). |
| **Big‑O** | Asymptotic time complexity; used here to compare trie traversal+sort vs hash lookup. |
| **Hash table** | Key/value map with \(O(1)\) average lookup. |
| **Priority queue (PQ)** | Data structure that returns highest-score items efficiently, commonly implemented with a heap. |
| **MaxHeap** | Heap where the maximum key is at the top; used by the PQ in the blog. |
| **Bounded PQ** | PQ capped at size \(S\), dropping lower-score items during offline build. |
| **Prefix hash tree** | Walmart’s name for `HashTable<prefix, sorted top-S array>`. |
| **Serialize** | Convert an in-memory structure into bytes/JSON to store in a cache. |
| **Memcached** | Distributed in-memory key/value cache used to store prefix → suggestions arrays. |
| **Kubernetes** | Container orchestrator running the reader/writer services in the new architecture. |
| **Cron job** | Scheduled batch job; here it rebuilds the dataset and repopulates cache daily. |
| **Multi-tenant** | One service that serves multiple datasets/experiences via namespacing keys. |
| **A/B testing** | Serving different variants of suggestions to evaluate impact; increases data footprint. |
| **Reverse proxy** | Network hop used previously for horizontal scaling; removed in new design to reduce latency. |
| **Geo locality** | Deploying caches close to users/services in each region to reduce network RTT. |
| **Redundancy** | Multiple cache instances per geo so a single node failure doesn’t cause outage. |

## TL;DR (5 bullets max)

- **📄 Legacy:** Daily-built in-memory **TST** limited by RAM; scaling added reverse-proxy hops and latency.  
- **📄 New core data structure:** Precompute `prefix → top-S pre-sorted suggestions` (a “prefix hash tree”) and store it in **Memcached**.  
- **📄 Complexity win:** Move \(O(N) + O(M) + O(M \log M)\) per request into offline build; online becomes ~\(O(1)\).  
- **📄 Reported numbers:** **65M** key/value pairs in **8GB** (~**125 bytes** each); majority latency **<10ms** vs legacy **12–14ms**, cache read **<1ms**.  
- **🧠 Target comparison:** Walmart’s system is **prefix-query suggestion retrieval**, while Target TAC is a **basket/session ML recommender**; both rely on precomputation to meet latency SLOs, but the “query → suggestions” signals differ.

## 1. Prerequisites — concepts you need first

- **Prefix lookup vs full-text search**
  - **🧠 Engineering knowledge:** Autocomplete typically returns “popular completions for a prefix,” not “documents relevant to a query.” It’s closer to a specialized key/value retrieval problem than full ranking over an index.

- **Why keystroke latency is different**
  - **🧠:** If users type ~10 characters, that’s ~10 requests. A 10 ms p95 per request compounds into visible lag quickly, so the system must be aggressively optimized.

- **Hash lookup and precomputation**
  - **🧠:** When you can do heavy work offline (building, sorting), you can make online work constant-time: lookup and return a precomputed result.

- **Bounded top‑k maintenance**
  - **🧠:** Maintaining only top \(S\) items while building saves both space and time. Typical approach: keep a min-heap of size \(S\) or a max-heap with controlled eviction.

## 2. The problem

- **Context and requirements (functional + non-functional)**
  - **📄 From the source:** Autocomplete must respond on every keystroke and gets very high traffic.
  - **📄:** Walmart needed to support multiple experiences (e-commerce, grocery, omni, category filters, A/B variants).
  - **🧠 Non-functional:** Very low latency, predictable p95/p99, and elastic scaling without being capped by per-pod RAM.

- **Previous architecture and why it broke**
  - **📄 From the source:** Once-a-day job builds a file; service loads it into an in-memory TST.
  - **📄 Problems:** memory limits total suggestions; reverse proxy adds latency; two codebases after grocery fork; deploy/rollback complexity.

- **Why the new solution is necessary**
  - **📄 From the source:** They wanted a unified service on cloud/Kubernetes and to scale suggestion volume by using an external distributed cache.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Offline["Offline build (daily)"]
    Data["Input file: (suggestion, score)"]
    Build["Build HT<prefix, bounded PQ top-S>"]
    Final["Convert to HT<prefix, sorted Array>"]
    Write["Write key/value pairs to cache"]
  end

  subgraph Online["Online serving (per keystroke)"]
    FE["Frontend / API gateway"]
    Reader["Reader service (Kubernetes)"]
    Cache["Memcached (nearest region)"]
  end

  Data --> Build --> Final --> Write --> Cache
  FE --> Reader --> Cache --> Reader --> FE
```

**One-paragraph intuition:** You can’t afford to traverse a large trie and sort thousands of candidate strings on every keystroke at Walmart scale. So Walmart shifts almost all compute to the offline writer job: for each prefix, keep only the top \(S\) suggestions already sorted, store them in Memcached, and serve each request as a single key lookup.

## 4. How it works — step by step

### Running example: user types “app”

Suppose suggestions with scores are:

- `apple (40)`
- `app (10)`
- `apron (25)`
- `application (30)`
- `appetizer (5)`

The UI only needs top \(S=3\) suggestions.

### Offline: building the prefix hash tree

**📄 From the source:**

1. Read the dataset of `(suggestion, score)` pairs.
2. For each suggestion string, generate prefixes for the first \(N\) characters (cap prefix length at \(N\)).
3. Insert the suggestion into `HT<prefix, PQ>` where each PQ is bounded to size \(S\) (drop low-score items).
4. Convert each PQ to a sorted array `HT<prefix, Array>`; serialize and store in Memcached.

### Online: serving a keystroke request

1. Reader service builds the cache key (including tenant/category/variant prefix).
2. Reader reads `key → [topS suggestions]` from the nearest Memcached cluster.
3. Reader returns suggestions to the client.

```mermaid
sequenceDiagram
  autonumber
  participant U as User
  participant FE as Frontend
  participant R as Reader service
  participant MC as Memcached

  U->>FE: types 'a'
  FE->>R: GET /autocomplete?prefix=a
  R->>MC: get(key="...~a")
  MC-->>R: ["apple", "amazon", ...] (top-S)
  R-->>FE: suggestions

  U->>FE: types 'p' (prefix='ap')
  FE->>R: GET /autocomplete?prefix=ap
  R->>MC: get(key="...~ap")
  MC-->>R: ["apple", "apparel", ...]
  R-->>FE: suggestions
```

## 5. Deep dive — internals

### 5.1 Trie lookup complexity vs prefix-hash complexity

**📄 From the source (trie/TST path):**

- Traverse \(N\) prefix chars: \(O(N)\)
- Enumerate \(M\) completions: \(O(M)\) (assuming bounded tail length)
- Sort by score: \(O(M \log M)\)

So per request is: \(O(N) + O(M) + O(M \log M)\).

**📄 From the source (prefix-hash path):**

- Hash lookup: \(O(1)\)
- Return stored array of size \(S\): \(O(1)\) (or \(O(S)\), but \(S\) is a constant like 8–10)

The shift is: **do expensive work offline, do trivial work online**.

### 5.2 Why “bounded PQ” matters

**📄 From the source:** They use a bounded PQ to keep only top \(S\) suggestions per prefix. That turns “maintain sorted order of large \(M\)” into “maintain best \(S\)” during offline build.

**🧠 Engineering knowledge:** Implementation detail to watch:

- The blog says “MaxHeap underneath,” but for a bounded top‑\(S\) you often use a **min-heap of size \(S\)** (evict the smallest when a larger score arrives). Either can work, but eviction logic differs.
- The practical point stands: cap per-prefix storage and avoid huge per-prefix sorting costs.

### 5.3 Multiple datasets: key namespace design

**📄 From the source:** Key names are augmented to encode:

- A/B variant
- Experience (e-commerce vs grocery vs omni)
- Category (electronics vs all)

This is a classic “**multi-tenant namespacing**” pattern:

```
key = <variant><experience><category>~<prefix>
value = ["suggestion1", "suggestion2", ...]  // already sorted
```

**🧠 Engineering knowledge:** Watch key size:
- Memcached keys are limited (ASCII protocol max key length is 250 bytes).
- Prefix + namespace is usually safe, but adding too many dimensions can push you toward “hashed key” designs.

### 5.4 Cache replication: what Memcached does vs what you must build

**📄 From the source:** They say they created replicas for geo locality and redundancy.

**🧠 Engineering knowledge (important nuance):** Memcached servers are “disconnected” and do not replicate data natively; replication typically requires:

- independent cache clusters per region, populated by the writer job into each region, or
- a proxy/sidecar that fans out writes, or
- a managed caching layer that provides replication semantics on top.

**📄 From Memcached docs:** “Servers are disconnected from each other… no synchronization… no replication.” (See [Memcached Documentation](https://docs.memcached.org/).)

So treat “self replicates” as an implementation detail of Walmart’s infrastructure rather than a Memcached property.

## 6. Scaling & performance math

### 6.1 Prefix explosion vs bounded prefix length \(N\)

For a suggestion string of length \(k\), the number of prefixes is \(k(k+1)/2\) if you generate all substrings, but the blog’s build only generates prefixes up to a fixed maximum \(N\):

- per suggestion: \(\min(N, k)\) prefixes

So total keys is bounded by:
\[
\text{keys} \le \sum_{s \in \text{suggestions}} \min(N, |s|)
\]

**Tradeoff:** larger \(N\) increases cache size, but improves relevance for long prefixes.

### 6.2 Storage estimation from reported numbers

**📄 From the source:** 65M key/value pairs stored on 8GB ⇒ ~125 bytes/pair.

**🧠 What “125 bytes/pair” hides:**
- key bytes + value bytes
- serialization overhead (JSON adds quotes, commas, etc.)
- Memcached item overhead (metadata + slab allocator effects)

**💭 Assumption / hypothetical:** If average key is 16 bytes and average value is 80 bytes serialized, plus overhead, 125 bytes/pair is plausible. The key engineering lesson: measure with your actual serialization format and provision buffer (they used 3×).

### 6.3 Latency: compute vs network

**📄 From the source:** Cache read < 1 ms, but overall majority < 10 ms due to 8–9 ms network RTT.

**🧠 Engineering knowledge:** Once compute is \(O(1)\), the dominant term becomes network. The next optimizations are:
- co-locate reader and cache
- keep connections warm (pooling)
- reduce payload size (compress or fewer suggestions)

## 7. Design decisions & alternatives

### 7.1 Trie-in-memory vs distributed prefix-hash

| Design | Pros | Cons |
|---|---|---|
| In-memory trie/TST | No network hop; simple lookup | Memory-bound; rebuild/deploy complexity; hard multi-tenant/AB at scale |
| Prefix-hash in cache (Walmart) | Scales with cache capacity; enables multi-tenant namespacing; constant-time reads | Adds network RTT; cache footprint can be large; requires robust writer pipeline |

### 7.2 Alternative: use a search engine suggester

**🧠 Engineering knowledge:** Elasticsearch/OpenSearch completion suggesters and n-gram indexes can power autocomplete. Tradeoffs:
- pros: reuse search infra; ranking + filtering features
- cons: potentially higher latency per keystroke, operational coupling to search clusters

Walmart chose a specialized cache-backed data structure to keep per-keystroke latency very low.

### 7.3 Brief comparison with Target’s TAC

- **Walmart autocomplete (this post):** query-prefix → suggestions. Heavy offline precompute; online is key/value lookup.
- **Target TAC (Target blog):** cart session → item recommendations. Offline model training; online computes session embedding and ranks items.

**Shared pattern:** both move expensive work offline and keep online serving predictable under p95 latency pressure.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Writer job fails | Missing daily refresh; monitoring alerts | Stale suggestions, poor UX | Rerun job; roll back dataset | Idempotent writer; canary validation |
| Cache node failure | Memcached errors/miss spike | Elevated latency or empty suggestions | Failover to redundant pool | Redundancy per region; client retry |
| Cache stampede after restart | Miss storm | Backend overload, latency spikes | Throttle; warm cache | Rolling restarts; warmup keys |
| Key namespace bug (AB/category) | Wrong suggestions served | Experiment invalid, bad UX | Fix + purge keys | Key format tests; versioning prefixes |
| Payload too large | Memcached item limits | Missing keys, errors | Split values; reduce S | Enforce max result size |

## 9. Critical evaluation

- **Strengths**
  - **📄** Great fit for keystroke-driven latency constraints: online path is one cache lookup.
  - **📄** Unifies datasets into a multi-tenant architecture and simplifies feature delivery.

- **Risks / hidden assumptions**
  - **🧠** Cache footprint grows with \(N\), dataset size, and number of variants; AB testing can multiply keys quickly.
  - **🧠** Network RTT becomes the main bottleneck; “O(1)” compute won’t help if cache is far away.
  - **🧠** Daily rebuild means suggestion freshness is limited by batch cadence unless you invest in incremental updates.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Describe it as: “turn autocomplete into a deterministic key/value retrieval system.”

- Offline: build `prefix → top-S suggestions` for each dataset.
- Online: compute dataset namespace + prefix key, fetch from cache, return.
- Show how you’d scale: multi-region caches, writer fan-out, capacity planning, observability.

### Follow-up questions with model answers

- **Q: Why not keep the trie in memory and just scale pods?**  
  **A:** Memory limits still cap suggestions per pod; duplicating huge tries wastes memory, and reverse-proxy hops add latency. The cache approach decouples capacity from per-pod RAM and simplifies multi-tenant variants.

- **Q: How do you handle “hot prefixes” like ‘a’ or ‘s’?**  
  **A:** Hot keys are perfect for caches; scale cache throughput, ensure connection pooling, consider replicating hot shards, and keep the payload tiny (top \(S\) only).

- **Q: What’s the hardest operational part?**  
  **A:** Keeping the writer job correct and reliable, validating outputs, and managing cache footprint and multi-region consistency.

### Common mistakes

- Ignoring cache key explosion from AB tests and category dimensions.
- Treating Memcached as a database (it’s a cache; data can vanish).
- Underestimating the network RTT component after moving data out of process.

## 11. Key insights & reusable patterns

- If online SLO is per-keystroke, do **offline precompute** and keep online constant.
- Build multi-tenant features via **key namespacing**, not separate codebases.
- Once compute is \(O(1)\), optimize **network locality** and connection pooling.

## 12. Common misconceptions

- “A trie is always the best autocomplete structure.”  
  **🧠** Tries are great in-memory, but at huge scale and many datasets, a cache-backed precompute can be simpler and faster end-to-end.

- “Memcached replication is built in.”  
  **📄/🧠** Memcached servers are disconnected; replication requires extra infrastructure or managed behavior.

## 13. Revision cheat sheet

- **Legacy:** daily-built in-memory TST, reverse proxy, duplicated services.
- **New:** build prefix hash tree offline, store `prefix → top-S array` in Memcached.
- **Online path:** one cache lookup per keystroke (dominant cost becomes network).
- **Multi-tenancy:** encode variant/experience/category into key prefix.

## 14. Self-test questions

Q1: In the legacy trie/TST approach, where does the \(O(M \log M)\) term come from?
<details><summary>Answer</summary>
From sorting the \(M\) matching suggestions by score at request time to pick the top results.
</details>

Q2: How does Walmart’s prefix-hash approach remove \(O(M \log M)\) from the online path?
<details><summary>Answer</summary>
It precomputes and stores only the top \(S\) suggestions per prefix (already sorted) during the offline build, so the online request returns a constant-size array.
</details>

Q3: After moving to a remote cache, what usually becomes the dominant latency term?
<details><summary>Answer</summary>
Network round-trip time (RTT) to the cache (plus connection overhead), since compute is now trivial.
</details>

## References

- Walmart Global Tech (Medium): [How we rebuilt the Walmart Autocomplete Backend](https://medium.com/walmartglobaltech/how-we-rebuilt-the-walmart-autocomplete-backend-10efe71d624a)  
- Memcached: [Memcached Documentation](https://docs.memcached.org/)  
- Memcached: [Basic Text Protocol](https://docs.memcached.org/protocols/basic/)  
- Target Tech Blog: [Target AutoComplete: Real Time Item Recommendations at Target](https://tech.target.com/blog/target-autocomplete)  
