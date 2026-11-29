# Design Search Autocomplete — Deep Dive

> **Source:** "Distributed Systems And Algorithms" — Design Search Autocomplete, by Akhil Sharma
> **Level:** Beginner to Advanced (progressive — each section starts simple, then goes deep)
> **Scope:** Typeahead under a 50 ms budget: range top-k, batch vs streaming aggregation, feedback loops, replicate-before-shard, split global/personal caching, and safety filtering that fails closed.

---

## Before You Read: What Makes Autocomplete Hard

Autocomplete **looks** like a simple problem — take a prefix, return 10 strings. But scale it to **500 million users a day**, across **30 countries**, speaking **50 languages**, and attackers actively trying to plant offensive suggestions.

The **suggestion lookup is trivial**. The **system around it** is where all the engineering lives:

```
┌──────────────────────────────────────────────────────────────┐
│                                                               │
│  "What should we suggest?"               ← Easy (top-k)      │
│                                                               │
│  "How do we know what's popular?"        ← Log aggregation   │
│  "What if someone poisons the data?"     ← Safety pipeline   │
│  "How do we update the index daily?"     ← Snapshot lifecycle │
│  "What if a suggestion must be removed?" ← Takedown SLO      │
│  "How do we respond in 50ms?"            ← Network + caching │
│  "How do we personalize?"                ← Split caching      │
│  "How do we serve multiple regions?"     ← Multi-region      │
│                                                               │
│  The trie takes care of itself.                               │
│  Design the SYSTEM, not the data structure.                   │
│                                                               │
└──────────────────────────────────────────────────────────────┘
```

### The three levels of understanding

| Level | What You See | What You Think About |
|---|---|---|
| **Junior** | "It's a trie with top-k at each node" | Data structure |
| **Senior** | "It's an index with a build pipeline, replication, and edge caching" | System architecture |
| **Staff/Principal** | "It's a content publishing system with a feedback loop, a takedown SLO, and asymmetric failure modes" | Product + safety + operations |

This guide walks you through all three.

---

## Table of Contents

1. [What Is Search Autocomplete?](#1-what-is-search-autocomplete)
2. [Clarify the Problem — Questions That Change the Architecture](#2-clarify-the-problem)
3. [Requirements](#3-requirements)
4. [Capacity Estimation](#4-capacity-estimation)
5. [API Design](#5-api-design)
6. [High-Level Design](#6-high-level-design)
7. [The Index — Stop Building Pointer Tries](#7-the-index--stop-building-pointer-tries)
8. [Aggregation — Offline vs Streaming and the Feedback Loop](#8-aggregation--offline-vs-streaming-and-the-feedback-loop)
9. [Sharding by Prefix — and When NOT To](#9-sharding-by-prefix--and-when-not-to)
10. [The 50 ms Budget Is Mostly Network](#10-the-50-ms-budget-is-mostly-network)
11. [Freshness — Snapshot Lifecycle and the Overlay](#11-freshness--snapshot-lifecycle-and-the-overlay)
12. [Personalization Without Losing the Edge](#12-personalization-without-losing-the-edge)
13. [Safety Filtering — Layered and Asymmetric on Failure](#13-safety-filtering--layered-and-asymmetric-on-failure)
14. [Multi-Region and Cost](#14-multi-region-and-cost)
15. [Failure Modes](#15-failure-modes)
16. [What to Build First vs Later](#16-what-to-build-first-vs-later)
17. [Trade-Offs and Summary](#17-trade-offs-and-summary)

---



## 1. What Is Search Autocomplete?

> **TL;DR:** Autocomplete = type a prefix, get 10 suggestions. The lookup is trivial (microseconds). The hard parts: 50ms latency budget eaten by network, ranking that feeds on its own output, a fresh path attackers target, and one bad suggestion becoming a lawsuit.

### The user's experience

You type "how to ma" in Google's search box. Before you finish, a dropdown shows:

```
┌──────────────────────────────────────┐
│ how to ma                            │
├──────────────────────────────────────┤
│ 🔍 how to make pancakes             │
│ 🔍 how to make money online         │
│ 🔍 how to manage a team             │
│ 🔍 how to make pasta                │
│ 🔍 how to make coffee               │
│ 🔍 how to make friends              │
│ 🔍 how to make rice                 │
│ 🔍 how to master python             │
└──────────────────────────────────────┘
```

That's autocomplete (also called typeahead or search suggestions).

### Why it looks simple but isn't

The **serving path** genuinely is small. A well-built suggestion index for a large market fits in the RAM of one commodity server, and a lookup takes microseconds. The hard parts are elsewhere:

| What Looks Easy | What's Actually Hard |
|---|---|
| "Take a prefix, return 10 strings" | 50 ms budget that network mostly eats before your code runs |
| "Just use a trie" | Ranking signal that feeds on its own output (feedback loop) |
| "Cache everything" | A freshness path that attackers target on purpose |
| "Show popular queries" | One bad completion becomes a screenshot, a news story, or a legal notice |

### What this design covers

```
NOT covered: the textbook trie. Every tutorial already does that.

Covered:
  1. An index layout that yields arbitrary top-K without pointer chasing
  2. Replicating before sharding (counterintuitive!)
  3. A batch/streaming split that keeps the stream from being poisoned
  4. Personalization that doesn't destroy edge cacheability
  5. Safety layers that fail closed on fresh content, fail open on reviewed content
```

---



## 2. Clarify the Problem

> **TL;DR:** Six questions that change the architecture: (1) query logs vs entity catalogue? (2) how many locales? (3) how fresh — daily batch or 10-min streaming? (4) personalized? (if yes, you must split global/personal or lose edge caching) (5) legal/safety posture? (takedown SLO drives denylist architecture) (6) 50ms server-side or 50ms keystroke-to-paint? (very different systems).

### The questions that actually change the architecture

Before designing anything, these questions determine what you build:

### Question 1: What is being completed?

```
Option A: Past queries from the population
  → Learns from logs
  → Inherits their abuse and privacy problems
  → "how to hack wifi" shows up if enough people searched it

Option B: Entities from a catalogue (products, people, places)
  → Closer to a small search engine with a curated corpus
  → "iPhone 15 Pro Max" shows up because it's in the product database
  → Safer, more controlled

Reality: Most systems BLEND both.
  Google: mostly query logs
  Amazon: mostly product catalogue
  The blend happens at rerank time.
```

### Question 2: One market or many?

```
Locale partitioning (language, script, region) is the MOST NATURAL
partition you will ever get. It arrives before any capacity-driven sharding.

Why:
  - "how to" in English has completely different completions than "कैसे" in Hindi
  - Japanese needs IME composition handling that English doesn't
  - German legal rules differ from US rules
  - Each locale has its own abuse patterns

Design decision: partition by locale FIRST, everything else SECOND.
```

### Question 3: How fresh is "fresh"?

```
"Yesterday's popular queries":
  → Daily batch job
  → Simple, well-understood, safe
  → Example: most autocomplete systems start here

"A breaking event shows up within 10 minutes":
  → Streaming pipeline with a safety gate
  → 10× more operational surface
  → Example: "earthquake california" trending during a live event

The freshness requirement determines whether you need
a streaming pipeline at all. Don't build it unless you need it.
```

### Question 4: Is personalization in scope?

```
Without personalization:
  Same response for everyone typing "how to ma"
  → CACHEABLE at the edge
  → CDN serves it, origin never touched
  → Simple, fast

With personalization:
  Alice sees "how to manage anxiety" (she searched it before)
  Bob sees "how to make money" (his history is different)
  → NOT cacheable (different per user)
  → Every request hits origin
  → Latency budget blown

This is a FIRST-ORDER architectural decision, not a feature toggle.
The solution: split global and personal (§12).
```

### Question 5: Legal and safety posture?

```
Questions to answer:
  - Are there completions on person names?
    (Germany's Federal Court ruled: must remove defamatory completions once notified)
  - Protected attributes, medical, financial topics?
  - Who can pull a completion, and how fast?
  - That turnaround time becomes an SLO.

Example:
  "<celebrity name> criminal" shows up in autocomplete
  → Legal notice received at 2 AM
  → How fast must it disappear from ALL users worldwide?
  → That answer (e.g., "within 15 minutes") drives the denylist architecture.
```

### Question 6: Where does 50 ms apply?

```
"Server-side p99" vs "keystroke-to-paint on a mid-range phone on cellular"

These are DIFFERENT systems.

Server-side 50ms:
  Your server has 50ms to respond.
  Achievable with basic optimization.

Keystroke-to-paint 50ms:
  JS event loop → network RTT → server → network RTT → render
  On 4G mobile: network alone is 40-100ms.
  You CANNOT achieve 50ms end-to-end without edge caching.

We design for keystroke-to-paint and derive server budget from it.
```

---



## 3. Requirements

> **TL;DR:** Functional: return top-k completions per prefix+locale, ranked by decayed popularity + trending + personal history, with safety filtering and emergency takedown. Non-functional: <50ms keystroke-to-paint, ≤24h batch staleness, 5-15min trending freshness, ≥N distinct-user privacy threshold. Fail-open for serving (empty dropdown is fine), fail-closed for content (no unfiltered suggestions).

### Functional

| # | Requirement | Why It Matters |
|---|---|---|
| F1 | Return up to k (8–10) completions for a normalized prefix, scoped by locale | Core functionality |
| F2 | Rank by time-decayed popularity + freshness (trending) + user's own history | Quality of suggestions |
| F3 | Suppress unsafe, defamatory, privacy-violating or manipulated completions | Legal and reputation |
| F4 | Support emergency takedown in minutes | Legal compliance |
| F5 | Log impressions, selections, submitted queries for learning | Feedback loop |

### Non-functional

| # | Requirement | Target | Why |
|---|---|---|---|
| N1 | Perceived latency | < 50 ms p99 keystroke-to-paint (good network) | User experience — suggestions must feel instant |
| N2 | Origin server budget | ~5-10 ms p99 | Network eats the rest of the 50ms |
| N3 | Availability | Higher than search itself | Autocomplete is an enhancement; if it fails, search box still works |
| N4 | Batch freshness | ≤ 24 hours stale | Daily rebuild is acceptable for most queries |
| N5 | Trending freshness | 5–15 minutes | Breaking events should surface quickly |
| N6 | Privacy | Query becomes global only if ≥ N distinct users issued it | k-anonymity-style threshold |
| N7 | Personal deletion | Immediate effect | User removes history → next keystroke must not show it |

### The availability asymmetry

**What does "fail-open" vs "fail-closed" mean?**

- **Fail-open** = when the system breaks, it defaults to ALLOWING access (keep serving what you have)
- **Fail-closed** = when the system breaks, it defaults to BLOCKING access (serve nothing rather than something dangerous)

```
Autocomplete is fail-open for SERVING:
  If autocomplete is down → show empty dropdown, search still works.
  Users don't even notice for a few seconds.

Autocomplete is fail-closed for CONTENT:
  If safety filtering is down → show nothing rather than unfiltered suggestions.
  One bad completion = screenshot = news story = lawsuit.
  An empty dropdown is better than a defamatory suggestion.
```

---



## 4. Capacity Estimation

> **TL;DR:** 500M searches/day × 6 requests each = 3B suggest requests/day (~100K peak QPS). 3B distinct queries in 28 days → after ≥N user threshold → only ~100M survive (97% killed). 100M queries = ~2.4 GB index. Fits in one server's RAM. Default: replicate, don't shard.

### The numbers (one large market)

| Quantity | Calculation | Result |
|---|---|---|
| Searches/day | Given | 500M |
| Suggest requests per search | ~20-char query, one-in-flight client | ~6 |
| Suggest requests/day | 500M × 6 | ~3B |
| Average QPS | 3B / 86,400 | ~35K |
| Peak QPS (~3×) | 35K × 3 | ~100K |
| Distinct queries in 28-day log | | ~3B |
| Eligible after ≥N distinct-user threshold | Long tail collapses | ~100M |
| Sorted query strings (front-coded) | 100M × ~12 bytes | ~1.2 GB |
| Static scores + range-max structure | 100M × 4B + ~2 × 100M × 4B | ~1.2 GB |
| Log ingest | 3B events × ~300 bytes | ~1 TB/day raw |

### Three numbers that shape the design

**1. The eligible corpus is SMALL.**

```
Raw distinct queries in 28 days:     ~3 BILLION
After distinct-user threshold (≥N):  ~100 MILLION

The threshold deletes the singleton long tail, which is:
  - 97% of the queries (by distinct count)
  - The privacy risk (one person's unique query)
  - The bulk of the bytes

After threshold + compact index layout: fits in a FEW GIGABYTES.
That's ONE commodity server's RAM.
```

**Why this matters:** The default should be **full replication per region**, not sharding. If the entire index fits in RAM, every replica can answer every query. No fan-out, no cross-shard merging.

**2. Serving costs almost nothing.**

```
At 100K peak QPS and ~tens of µs per in-memory lookup:
  Serving fleet = a handful of replicas per region
  Sized for REDUNDANCY, not throughput

What actually costs money:
  - ~1 TB/day log pipeline
  - Streaming tier running 24/7
  - Human safety review (the biggest line item!)
```

**3. Six requests per search = client protocol matters more than server optimization.**

```
User types "how to make":
  "h"         → request 1
  "ho"        → request 2
  "how"       → request 3
  "how "      → request 4
  "how t"     → request 5
  "how to"    → request 6
  ... etc

Halving requests per search (via one-in-flight, local narrowing)
is worth MORE than doubling per-node throughput.
```

---



## 5. API Design

> **TL;DR:** `GET /v1/suggest?q=<prefix>&loc=&seq=&gen=`. Key fields: `seq` (drop out-of-order responses), `complete:true` (client narrows locally — no more requests), `gen` (pin session to same index version), `src:"personal"` (client shows remove button), `ttl` (edge cache lifetime, constrained by takedown SLO). Global and personal can be split into two calls for better edge caching.

### The endpoint

```
GET /v1/suggest?q=<prefix>&loc=en-US&seq=17&gen=<index-generation>
Headers: Authorization (optional), X-Session-Id
```

### The response

```json
{
  "seq": 17,
  "gen": "2026-09-24T03:00Z#a91f",
  "prefix": "how to ma",
  "suggestions": [
    {"text": "how to make pancakes", "src": "global"},
    {"text": "how to make money online", "src": "global"},
    {"text": "how to manage a team", "src": "personal", "removable": true}
  ],
  "complete": false,
  "ttl": 300
}
```

### Every field explained

**`seq` — Sequence number (prevents going backward)**

```
Problem: responses arrive out of order.

User types fast:
  "how t"  → request seq=5, takes 80ms to return
  "how to" → request seq=6, takes 30ms to return

seq=6 arrives first → rendered ✅
seq=5 arrives second → client sees seq=5 < 6 → DROPPED ✅

Without seq: user sees "how to" suggestions, then they FLASH BACK
to "how t" suggestions. UI goes backward. Terrible UX.
```

**`complete: true` — Enables client-side narrowing (saves requests)**

```
User types "how to make blueberry":
  Server returns 3 completions: ["how to make blueberry pancakes",
                                  "how to make blueberry muffins",
                                  "how to make blueberry jam"]
  complete: true  (this is the FULL set, no more exist)

User types next character "how to make blueberry p":
  Client filters locally: ["how to make blueberry pancakes"]
  NO REQUEST TO SERVER. Zero latency.

CRITICAL: The client MUST NOT narrow a truncated list.
  If server returned top-10 for "fac" with complete: false,
  the true top-10 for "face" may include items OUTSIDE that top-10.
  Narrowing locally would show wrong answers.
  
  Only narrow when complete: true.
```

**`gen` — Index generation (for debugging and consistency)**

```
Problem: during rollout, different replicas serve different index versions.

Keystroke 1 "how t"   → hits replica A (generation v42) → suggestions X
Keystroke 2 "how to"  → hits replica B (generation v43) → suggestions Y

Suggestions FLICKER between keystrokes because the ranking changed
between generations. Users notice and file bugs.

Fix: client or load balancer can prefer same-generation replicas
within a session using the gen field.
```

**`src: "personal"` and `removable: true` — Personal suggestion handling**

```
Personal suggestions come tagged so the client can offer "Remove".

  🔍 how to make pancakes           [global]
  🔍 how to manage anxiety    ✕     [personal, removable]
  🔍 how to make money online       [global]

User clicks ✕ → DELETE /v1/history/{hash}
Must take effect on the VERY NEXT keystroke.
```

**`ttl` — Edge cache lifetime**

```
ttl: 300 → cache this response for 5 minutes at the CDN.

Trade-off:
  Higher TTL → better cache hit rate → lower origin load → lower latency
  Lower TTL  → fresher trending suggestions → faster takedowns

The takedown SLO constrains TTL:
  "Gone within 15 minutes" → TTL must be ≤ 15 minutes minus push time.
```

### Separate global and personal calls

```
The global part and the personal part are SEPARATELY CACHEABLE.

Option A: One call (common for most clients)
  GET /v1/suggest?q=how+to+ma&loc=en-US
  → Returns merged global + personal

Option B: Two calls (for advanced edge caching)
  GET /v1/suggest/global?q=how+to+ma&loc=en-US   ← cacheable at CDN
  GET /v1/suggest/personal?q=how+to+ma            ← never cached

This decision drives the entire edge strategy.
```

---



## 6. High-Level Design

> **TL;DR:** Two data planes: **batch** (trusted, daily, immutable snapshot, source of truth) and **fresh** (untrusted, minutes, small trending overlay, droppable). Merged at query time, never at write time. Client → Edge/CDN → Suggest service (batch index + fresh overlay + personal KV + denylist) ← fed by batch pipeline (Kafka → 28-day aggregation → snapshot) and streaming pipeline (Kafka → trend detection → strict safety gate → overlay).

### The two data planes

The entire system splits into **two planes with very different trust levels**:

```
┌─────────────────────────────────────────────────────────────┐
│                    BATCH PLANE (trusted)                     │
│                                                              │
│  Slow, reviewed, immutable.                                  │
│  Daily snapshot built offline, safety-checked,               │
│  canaried, and swapped atomically.                           │
│                                                              │
│  This is the source of truth.                                │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                    FRESH PLANE (untrusted)                   │
│                                                              │
│  Fast, small, untrusted by default.                          │
│  Only what the stream detected in the last hour.             │
│  Passes a STRICTER safety gate.                              │
│  Can be DROPPED ENTIRELY without anyone noticing             │
│  anything except slightly staler suggestions.                │
└─────────────────────────────────────────────────────────────┘
```

**The serving path merges them at query time. They are NEVER merged at write time.**

### Architecture overview

```
                    ┌─────────┐
                    │  Client │
                    │ one-in- │
                    │ flight, │
                    │ seq,    │
                    │ local   │
                    │ narrow  │
                    └────┬────┘
                         │
                    ┌────▼────┐
                    │  Edge / │
                    │  CDN    │ ← global, short prefixes cached
                    │  cache  │
                    └────┬────┘
                         │ miss or long prefix
                    ┌────▼──────────────────────────┐
                    │     Suggest Service            │
                    │     (stateless)                │
                    │                                │
                    │  ┌──────────────────────────┐  │
                    │  │ Batch index (mmap, immut.)│  │
                    │  │ Fresh overlay (trending)  │  │
                    │  │ Personal history KV       │  │
                    │  │ Denylist / kill switch     │  │
                    │  └──────────────────────────┘  │
                    └────────────────────────────────┘
                              ▲           ▲
                    ┌─────────┘           └──────────┐
              ┌─────▼─────┐                  ┌───────▼───────┐
              │   Batch   │                  │   Streaming   │
              │ Pipeline  │                  │   Pipeline    │
              │ (daily)   │                  │ (1-60 min)    │
              │           │                  │               │
              │ 28-day    │                  │ Trend detect  │
              │ window    │                  │ Strict gate   │
              │ Safety    │                  │ Fresh overlay │
              │ review    │                  │               │
              │ Snapshot  │                  │               │
              └─────┬─────┘                  └───────┬───────┘
                    │                                │
              ┌─────▼────────────────────────────────▼──────┐
              │              Event Log (Kafka)               │
              │    impressions, selections, submits          │
              └─────────────────────────────────────────────┘
```

**Mermaid version** (renders in GitHub / markdown preview):

```mermaid
flowchart LR
  C["Client (one-in-flight, seq, local narrowing)"] --> E["Edge / CDN cache (global, short prefixes)"]
  E -->|miss or long prefix| S["Suggest service (stateless)"]
  S --> IDX["Serving replicas: immutable batch index (mmap)"]
  S --> FR["Fresh overlay (trending, minutes old)"]
  S --> P["Personal history KV"]
  S --> DN["Denylist / kill switch (pushed)"]
  S -. "impressions, selections" .-> L["Event log (Kafka)"]
  L --> B["Batch aggregation (daily, 28-day window)"]
  L --> ST["Stream aggregation (1-60 min windows)"]
  B --> SAF1["Offline safety: classifiers + review"]
  SAF1 --> BLD["Index builder"]
  BLD --> OBJ["Snapshot store (versioned)"]
  OBJ --> IDX
  ST --> SAF2["Fresh-path safety gate (strict)"]
  SAF2 --> FR
```

---



## 7. The Index — Stop Building Pointer Tries

> **TL;DR:** Don't use a trie. Sort all 100M eligible queries alphabetically into a flat array. Find completions with binary search (two searches → contiguous range). Find top-k in that range with RMQ (pre-built max-lookup table, O(1) per query). Total: ~2.4 GB, a few microseconds, any K at query time. The file on disk IS the in-memory format (mmap). Rebuild daily, swap atomically.

### Why the textbook trie is bad in production

The textbook answer: a trie where every node stores precomputed top-k.

```
Textbook trie:
         (root)
        /      \
       h        w
      /          \
     o            h
    /              \
   w                a
  / \                \
 ' ' 't'             t
  |
 'to'
  |
 top-k: ["how to make pancakes", "how to lose weight", ...]
```

**Three problems:**

**Problem 1: Cache-hostile (pointer chasing)**

**What does "cache-hostile" mean?** Your CPU has a tiny, ultra-fast memory called a **cache** (not to be confused with CDN cache). When you read data from RAM, the CPU loads a whole neighborhood of bytes into its cache — like grabbing an entire page from a book instead of just one word. If the NEXT thing you need is on the same page (nearby in memory), it's already in cache — that's "cache-friendly." If the next thing is on a completely different page (random location in memory), the CPU has to go fetch it from slow RAM — that's "cache-hostile."

**What is "pointer chasing"?** A pointer is like a "go to page X" instruction. In a trie, each node says "to find the next letter, go to memory address X." But X could be ANYWHERE in memory. So every step is "go to a random page."

```
To look up "how to ma":
  Follow pointer: root → 'h'     (go to random memory location)
  Follow pointer: 'h' → 'o'      (go to another random location)
  Follow pointer: 'o' → 'w'      (another random location)
  Follow pointer: 'w' → ' '      (another random location)
  Follow pointer: ' ' → 't'      (another random location)
  ... 9 dependent loads (pointer chases)

Each pointer chase = a potential cache miss = ~100ns.
9 × 100ns = 900ns just for pointer chasing.

A sorted array with binary search: 2 searches × ~17 comparisons × ~5ns = ~170ns.
5× faster, and cache-friendly (data is next to each other in memory).
```

**Problem 2: Memory-hungry**

```
Most trie nodes sit on unbranching tails from single long queries.

Query: "how to make traditional south indian coconut chutney recipe"

This creates ~60 nodes, most with only ONE child.
Each node: 30-40 bytes for pointers, top-k lists, metadata.

100M queries × avg ~20 chars = ~2B nodes × ~35 bytes = ~70 GB.
vs. sorted array: ~2.4 GB (strings + scores + RMQ).
```

**Problem 3: Hard to update**

```
A score change on one query must re-sort the top-k list
of EVERY ancestor node (up to ~20 nodes per query).

Change score of "how to make pancakes":
  Update top-k at node "how to make pancake"
  Update top-k at node "how to make pancak"
  Update top-k at node "how to make panca"
  ... all the way up to root.

20 updates × lock contention = slow, error-prone.
```

### Better layout: Sorted array + Range Top-K (RMQ)

**The idea:** Sort all eligible queries alphabetically. Every prefix maps to one contiguous range in that array.

```
Sorted array (simplified):
  Index  Query                        Score
  ─────  ───────────────────────────  ─────
  0      how to bake bread            850
  1      how to boil eggs             720
  2      how to make coffee           950
  3      how to make money online     1200
  4      how to make pancakes         1500
  5      how to make pasta            890
  6      how to make rice             780
  7      how to manage a team         650
  8      how to master python         420

Prefix "how to ma":
  Binary search for "how to ma"  → lo = 2 (first match)
  Binary search for "how to mb"  → hi = 9 (first non-match)
  
  Range = [2, 9) → all queries starting with "how to ma"
  
  Now find top-k in this range using RMQ (Range Maximum Query).
```

### How RMQ (Range Maximum Query) works

**RMQ answers: "What's the maximum value in range [lo, hi)?" in O(1).**

Pre-build a **sparse table** or **segment tree** over the scores array:

```
Scores: [850, 720, 950, 1200, 1500, 890, 780, 650, 420]
Index:    0    1    2     3     4    5    6    7    8

RMQ query: max in range [2, 9) = ?
Answer: index 4, score 1500 ("how to make pancakes") ← O(1) lookup
```

### Getting top-K using RMQ (best-first expansion)

To get top-10, not just top-1:

```
Step 1: RMQ([2, 9)) → index 4, score 1500 → EMIT "how to make pancakes"
        Split range around index 4: [2, 4) and [5, 9)

Step 2: RMQ([2, 4)) → index 3, score 1200
        RMQ([5, 9)) → index 5, score 890
        Heap: [(1200, [2,4)), (890, [5,9))]
        Pop best: index 3, score 1200 → EMIT "how to make money online"
        Split [2, 4) around 3: [2, 3) and [4, 4)=empty

Step 3: RMQ([2, 3)) → index 2, score 950
        Heap: [(950, [2,3)), (890, [5,9))]
        Pop best: index 2, score 950 → EMIT "how to make coffee"
        
... continue until k items emitted.

Total: ~2k RMQ calls + O(k log k) heap work.
For k=10: a few microseconds. For K=200 (rerank): tens of microseconds.
```

### Why sorted array + RMQ wins

**Quick glossary for the table below:**
- **mmap** = "memory-map." Instead of loading a file into memory yourself, you tell the OS: "map this file into my address space." The OS loads pages from disk into RAM only when they're first accessed. Avoids upfront deserialization — the file on disk IS the in-memory format.
- **Immutable** = "never changes after creation." Like a printed book — you don't edit it, you print a new edition. This makes rollback trivial: just point back to the old edition.
- **Checksumable** = "you can verify the data isn't corrupted." Like a barcode on a package — scan it to confirm nothing was damaged in shipping.

| Feature | Pointer Trie | Sorted Array + RMQ |
|---|---|---|
| Memory (100M queries) | ~70 GB | ~2.4 GB |
| Lookup pattern | Pointer chasing (cache-hostile) | Binary search + sequential (cache-friendly) |
| Top-K flexibility | Fixed k (stored at each node) | **Any K at query time** |
| Update model | In-place, painful | Rebuild snapshot (immutable) |
| mmap-able? | No | **Yes** (two flat arrays) |
| Checksumable? | Hard | **Trivially** |
| Loads from object storage? | Needs deserialization | **Zero deserialization** |

### Why the trie uses the MOST memory

The trie creates one node per character. Nodes DO share common prefixes ("how to make pancakes" and "how to make pasta" share 13 nodes). But the long tail of unique queries creates many unshared nodes:

```
Popular prefixes: heavy sharing.
  "how to..." — millions of queries share these nodes. Efficient.

Tail queries: minimal sharing.
  "best dentist near 42 elm street" — shares almost nothing.
  Creates ~30 unique nodes.
  
After prefix sharing: ~500-800M total nodes for 100M queries.

Each node stores:
  - Child pointers:    ~50 bytes
  - Top-k list:        10 × 8 bytes = 80 bytes
  - Metadata:          ~20 bytes
                       ──────────
  Per node:            ~150 bytes

500M nodes × 150 bytes = ~75 GB
```

Sorted array: 100M entries × ~24 bytes = 2.4 GB. The trie has **5-8× more items, each 6× fatter**.

### What is mmap and why it matters

```
NORMAL FILE READ:
  data = file.read()          # copies 2.4 GB from disk into process memory
  Startup: seconds.
  Crash + restart: read 2.4 GB again.
  Two processes: 2.4 GB × 2 = 4.8 GB.

MMAP:
  data = mmap("index.dat")    # one syscall — OS maps file into address space
  
  NO data loaded yet. Instant.
  When you access data[5000000], OS loads JUST that 4 KB page from disk.
  Next access nearby: already in RAM.
  
  Startup: instant.
  Crash + restart: mmap again (pages likely still in OS cache).
  Two processes: OS shares the same physical pages. Still 2.4 GB total.
```

**Why mmap works for sorted arrays but NOT for tries:**

```
Sorted array: the file on disk IS the in-memory format.
  Bytes on disk = bytes in memory. No parsing. No construction.
  mmap it and start querying.

Trie: lives as runtime objects (Node structs with pointers).
  Pointer 0x7FFE12340000 is a memory address — meaningless after restart.
  You CANNOT save a trie to disk and mmap it back.
  Must REBUILD from scratch every restart: read data → new Node() 
  millions of times → populate pointers → takes MINUTES.
```

### Other index layouts

**FST (Finite-State Transducer):**

```
A minimal acyclic automaton sharing both prefixes AND suffixes.
Most compact of all layouts.

Used by: Lucene's suggesters
Pick when: very large or entity-heavy corpus, JVM/Lucene stack
Cost: strictly offline builds, top-k needs best-first search, opaque debugging
```

**Prefix → List KV:**

```
Store prefix → top-k list for every prefix up to length L in a key-value store.
One KV lookup per request, zero computation.

Pick when: must run on a generic KV (Redis, DynamoDB), or k is fixed and small
Cost: storage grows with (number of prefixes × k), rewrites millions of keys per build
```

### Comparison

| Layout | Memory (100M queries) | Top-K Flexibility | Update Model | Pick When |
|---|---|---|---|---|
| **Sorted array + RMQ** | Low (few GB) | Any K at query time | Rebuild snapshot | **Default: custom serving tier, rerank needed** |
| **FST** | Lowest | Any K, costlier search | Rebuild only | Very large or entity corpora, JVM/Lucene |
| **Prefix → list KV** | High (prefixes × k) | Fixed k | Rewrite keys | Must run on a generic KV |
| **Pointer trie + top-k** | Highest | Fixed k | In-place, painful | Rarely justified |

### Static retrieval + contextual rerank

The static score (decayed popularity) is what the index sorts by offline. Everything else is query-time context:

```
Static (offline):  decayed popularity score
Dynamic (runtime): freshness boost, personal history, locale, device, time of day
```

You CAN'T mix dynamic signals into the precomputed order. So:

```
Step 1: Retrieve top-K by static score (K ≈ 50–200)
        ← From batch index

Step 2: Add candidates from fresh overlay (trending)
        ← From streaming pipeline

Step 3: Add candidates from personal history
        ← From personal KV

Step 4: Union + dedup (by normalized form)

Step 5: Denylist filter

Step 6: Rerank all candidates (small model or linear blend, under 1ms)

Step 7: Return top-k to client
```

**The recall trap:** A candidate NOT in the static top-K can never be reranked into view. That's why fresh and personal items enter as **separate candidate sources**, not as boosts applied to the static list.

**How to size K:** Log how often the final top-k contains items from static rank > K/2. If that happens often, K is too small.

---



## 8. Aggregation — Offline vs Streaming and the Feedback Loop

> **TL;DR:** Count **distinct users**, not raw events (bot-resistant + privacy). Discount suggestion clicks vs typed queries (fixes the feedback loop where shown suggestions get clicked, boosting themselves forever). Use exponential time decay with a daily cap. **Two pipelines:** batch (daily, 28-day window, trusted, immutable snapshot) and streaming (minutes, trending only, strict safety gate, droppable). Don't rebuild full ranking in streaming — sketches can't rank the tail, trending is a ratio not a count, and the fresh path is the attack surface.

### What counts as a signal

Most autocomplete ranking bugs are defined **before anyone writes a pipeline**, in the answer to "what do we count?"

### Rule 1: Count distinct USERS, not events

```
BAD: Count raw events
  A bot submits "buy cheap viagra" 10,000 times → it becomes top suggestion.
  A stuck client retries the same query → inflated count.

GOOD: Count distinct users
  10,000 submissions from 1 user = 1 count.
  10,000 submissions from 10,000 users = 10,000 count.

Distinct-user counts are:
  - The BOT-RESISTANT primitive (bots are few accounts, many events)
  - The PRIVACY primitive (the ≥N threshold)
```

**Implementation challenge:**

**First, what is HyperLogLog (HLL)?** It's a probabilistic data structure for counting **distinct elements** using very little memory. It can tell you "approximately 47,000 different people searched this query" using only 1 KB of memory, instead of storing all 47,000 user IDs. The trade-off: it's an estimate with ~2% error, not an exact count.

```
Naive approach: one HyperLogLog per query per day
  ~3B distinct queries × ~1 KB per sketch = TERABYTES per day
  Almost all spent on queries seen by ONE user — wasteful.

Smart approach: sparse representation
  - For queries with <100 users: exact small set of hashed user IDs
    (Just remember the 7 people who searched "my cat mittens won't eat" — cheap!)
  - For queries with >100 users: upgrade to HyperLogLog sketch
    (Now it's worth using the statistical estimator)
  - The eligibility test only needs "is it ≥ N?"
  - For N in the tens, an exact set is cheaper and exact at the boundary
```

### Rule 2: Discount accepted suggestions (the feedback loop)

This is the most important and least understood aspect of autocomplete ranking.

```
The feedback loop:

  1. User types "how to ma"
  2. System shows "how to make money online" as #1 suggestion
  3. User clicks it (easier than typing the rest)
  4. System logs: "how to make money online" was submitted!
  5. System counts it as a popularity signal
  6. "how to make money online" gets an even HIGHER score
  7. It stays at #1 even if better completions exist
  
  → RICH GET RICHER. The system converges on its own past output.
  → New relevant queries can't break in.
  → Suggestion diversity drops over months.
  → Time-to-surface for new queries gets longer.
```

**How to detect it:** The loop is invisible on aggregate dashboards. It shows up as:
- Falling suggestion diversity
- Lengthening time-to-surface for genuinely new queries

**How to fix it:**

```
Option A: Weight typed-to-completion HIGHER than clicked suggestions

  User types full query and hits Enter → weight = 1.0
  User clicks a suggestion             → weight = 0.3

  Reasoning: typing the full query shows genuine intent.
  Clicking a suggestion might just be convenience.

Option B: Position-bias correction (inverse propensity scoring)

  Suggestion shown at position 1 → gets clicked 40% of the time
  Suggestion shown at position 5 → gets clicked 5% of the time

  A click at position 1 is less "impressive" than a click at position 5.
  Weight = 1 / P(click | position)

  This is the standard fix in learning-to-rank.
```

### Rule 3: Time decay — exponential and incremental

```
Formula: S = S_prev × e^(-λΔt) + new_weight

Each day:
  - Multiply yesterday's score by decay factor
  - Add today's contribution
  
  No need to rescan 28 days of data!

Example with half-life = 7 days:
  Day 0: query gets 1000 searches → S = 1000
  Day 7: S = 1000 × 0.5 = 500 (half-life)
  Day 14: S = 500 × 0.5 = 250
  Day 21: S = 250 × 0.5 = 125
```

**The spike problem:**

```
With half-life = 7 days:
  Steady-state score for a query with daily volume b:
    S ≈ b × 7 / ln(2) ≈ 10 × b

  A 100× spike keeps the score above 2× steady state for ~23 days.
  A 1,000× spike: ~46 days.

  A big news event occupies short prefixes for OVER A MONTH.
  
  Shortening half-life → steady ranking jitters with daily variance.
  No half-life fixes both.

Fix:
  - Cap each day's contribution at a multiple of trailing baseline
  - Let the FRESH OVERLAY carry the spike while it's live
  - Overlay drops off; batch absorbs the organic part naturally
```

### Two pipelines, different jobs

```
┌─────────────────────────────────────────────────────────────┐
│                    EVENT LOG (Kafka)                         │
│          impressions, selections, submits                    │
└───────────────┬─────────────────────────┬───────────────────┘
                │                         │
         ┌──────▼──────┐          ┌───────▼───────┐
         │   BATCH     │          │  STREAMING    │
         │  (daily)    │          │  (5-60 min)   │
         │             │          │               │
         │ Full 28-day │          │ "What is      │
         │ window      │          │  abnormally   │
         │ HLL distinct│          │  popular      │
         │ users       │          │  RIGHT NOW?"  │
         │ Decay scores│          │               │
         │ Threshold   │          │ Compare vs    │
         │ Safety +    │          │ seasonal      │
         │ human review│          │ baseline      │
         │             │          │ (from batch)  │
         │ → Immutable │          │               │
         │   snapshot  │          │ Strict safety │
         │   (daily)   │          │ gate          │
         │             │          │               │
         └─────────────┘          │ → Fresh       │
                                  │   overlay     │
                                  │   (small,     │
                                  │    TTL hours) │
                                  └───────────────┘
```

### Why NOT rebuild full ranking in streaming?

**Reason 1: Sketches can't rank the tail.**

**What's a sketch?** In data engineering, a "sketch" is a compact summary that trades perfect accuracy for massive memory savings. Instead of storing exact counts for billions of items, you store an approximation that's close enough for big numbers but unreliable for small ones. The **Count-Min Sketch** is one such tool — it uses multiple hash functions and a small grid to estimate how many times something appeared.

```
Count-Min Sketch error bound: at most εN (with probability 1−δ)

  What this means in plain English:
  N ≈ 100M events per hour, ε = 10⁻⁵ (error rate = 0.001%)
  Error bound: ~1,000
  
  So: the sketch might say "this query appeared 5,200 times"
  when it really appeared 4,300 times. Off by ~1,000.
  
  Good for: spotting "query jumped from 50 to 20,000/hour" (trending)
    → Off by 1,000? Doesn't matter. 19,000 or 21,000, it's still trending.
    
  Useless for: ordering queries with a few hundred hits (tail ranking)
    → Query A: 300 hits. Query B: 250 hits. Who's bigger?
    → With ±1,000 error, the sketch can't tell. It might say A=1,300, B=1,250.
    → So you can't use it to rank tail queries. Only batch can do that.
```

**Reason 2: Trending is a RATIO, not a count.**

```
"weather" is always high-volume → never trending.
"earthquake california" is low-baseline but spiking → trending!

Detection: compare observed window rate vs seasonal baseline.
  Expected μ = 40/hour, observed = 900 → Poisson surprise → trending!
  
The baseline comes from the batch job.
So the pipelines aren't independent — the stream CONSUMES batch output.
```

**Reason 3: The stream is the ATTACK SURFACE.**

```
Anyone who wants to plant "<brand> scam" targets the fresh path,
because it skips the 28-day accumulation.

Fresh gate must be STRICTER than batch:
  - Higher distinct-user threshold
  - Weight by account age and reputation
  - IP/ASN diversity requirement
  - Velocity-shape checks:
    Organic spikes RAMP UP gradually.
    Purchased spikes start as STEP FUNCTIONS.
```

Once a trending query survives the next day's batch job, it lives in the snapshot and ages out of the overlay. The overlay stays small (low thousands of entries per market).

---



## 9. Sharding by Prefix — and When NOT To

> **TL;DR:** "Shard by first letter" is the standard interview answer and it's wrong. The index is ~2.4 GB — it fits in RAM. Full replication gives one-hop lookups, no fan-out, no hot spots. Letter distributions are skewed ("w" gets 60× more traffic than "z"). Shard only when index exceeds ~1/3 of replica RAM with swap headroom. When you must shard: replicate the HEAD (top 10-20M queries) everywhere, range-shard only the TAIL.

### "Shard the trie by first letter" is WRONG

This is the standard interview answer, and it's wrong on two counts.

### Why it's usually unnecessary

```
§4 put the batch index at a FEW GB per market.

Full replication per region gives you:
  ✅ One-hop lookups (no fan-out)
  ✅ No cross-shard top-k merge
  ✅ Failure isolation for free (any replica answers any prefix)
  ✅ Simple operations

Shard for CAPACITY only when the index stops fitting in RAM
with a spare generation loaded (you need 2× during swaps).

Shard for THROUGHPUT? Never — add replicas instead.
```

### Why first-letter range sharding is hot and lumpy

```
Letter distributions in queries are heavily skewed:

  Letter  Share of queries
  ──────  ────────────────
  "w"     ~12%  (what, why, when, where, who, www)
  "h"     ~11%  (how, how to, how do)
  "s"     ~8%
  "c"     ~7%
  ...
  "x"     ~0.3%
  "z"     ~0.2%

If you shard by first letter:
  Shard "w" gets 60× the traffic of shard "z".
  A few prefixes ("how ", "what ", "www") are single hot keys.

Range boundaries balanced by KEY COUNT are unbalanced by TRAFFIC.
Traffic is what saturates nodes.
```

### When you DO have to shard: head/tail tiering

```
┌─────────────────────────────────────────────────────┐
│  HEAD INDEX (replicated to every serving node)      │
│                                                      │
│  Top ~10–20M queries by static score.                │
│  Answers the large majority of requests completely.  │
│  Short prefixes almost always satisfied from head.   │
└─────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────┐
│  TAIL INDEX (range-partitioned)                     │
│                                                      │
│  The remainder.                                      │
│  Queried ONLY when:                                  │
│    - Prefix is long enough (≥ 4 chars)              │
│    - Head returned fewer than k results              │
│  By then the prefix range is narrow →               │
│  each request touches ONE tail shard.                │
│  NO scatter-gather.                                  │
└─────────────────────────────────────────────────────┘
```

### Sharding strategy comparison

| Strategy | Requests per Lookup | Hot-Spot Risk | Use When |
|---|---|---|---|
| **Full replica, locale-partitioned** | 1 | None | **Default: index < ~1/3 of replica RAM** |
| **Head replicated + tail range-sharded** | 1, sometimes 2 | Low | Tail too large to replicate |
| **Range by first letter** | 1 | **High (skewed letters)** | Avoid |
| **Hash(prefix) → KV** | 1 | Single hot prefixes | Prefix→list KV layout |

### Hot prefixes don't get fixed by partitioning

```
A single hot prefix ("how ") gets ~2% of all traffic.
No partition split fixes this.

Fix: CACHING.
  - At the edge for the global part
  - In-process LRU on (locale, prefix) in the suggest service
  - Extraordinary hit rate for prefixes of 1–3 characters
```

---



## 10. The 50 ms Budget Is Mostly Network

> **TL;DR:** On 4G mobile, network RTT alone is 40-100ms — already over budget. Server processing is only 5-10ms. Most optimization must happen BEFORE the request reaches your server. Four levers (most to least effective): (1) `complete:true` local narrowing (zero requests), (2) edge-cached short prefixes (1-3 chars), (3) one-in-flight protocol (natural backpressure, replaces fixed debounce), (4) prefetch on focus.

### The budget breakdown

| Segment (p99) | Good Broadband | 4G Mobile |
|---|---|---|
| Keystroke → request dispatched (JS event loop) | 2–5 ms | 5–15 ms |
| RTT to edge PoP | 10–20 ms | 40–100 ms |
| Edge → origin (on miss) | 5–15 ms | 5–15 ms |
| Origin processing | 5–10 ms | 5–10 ms |
| Render | 2–5 ms | 5–10 ms |
| **Total** | **24–55 ms** | **60–150 ms** |

**On mobile, the network alone is over budget.** So the real design goal is to **avoid needing a round-trip for most keystrokes**.

### The levers (most to least effective)

**Lever 1: Local narrowing with `complete: true`**

Past a certain depth, the next keystrokes cost **zero requests**.

```
"how to make blueberry" → server returns complete: true with 3 results
"how to make blueberry p" → client filters locally → 0 ms latency
"how to make blueberry pa" → still local → 0 ms
"how to make blueberry pan" → still local → 0 ms
```

**Lever 2: Edge-cached short prefixes**

```
Alphabetic scripts: prefixes of 1–3 characters form a finite set.
  27³ ≈ 20K unique prefixes (before punctuation and digits)
  
These are requested CONSTANTLY and are the same for everyone.
Cache their global responses at the CDN with TTL of a few minutes.

CJK scripts: a single character is already selective.
  Thousands at length 1, so cut edge policy by observed prefix FREQUENCY,
  not by length.
```

**Lever 3: One-in-flight, latest wins (instead of fixed debounce)**

```
Traditional debounce (BAD):
  Wait 150ms after last keystroke → then send request.
  Adds 150ms to EVERY final keystroke.
  Does nothing for slow networks.

One-in-flight (GOOD):
  Only ONE request outstanding at a time.
  When response arrives, send the CURRENT prefix if it changed.
  
  Fast network: behaves like per-keystroke requests.
  Slow network: automatically collapses to fewer requests.
  
  This IS natural backpressure:
    When origin latency climbs during an incident,
    request volume DROPS instead of piling up.
```

**Example flow:**

```
User types: h, o, w, [space], t, o

With one-in-flight:
  Type "h"     → send seq=1 "h"
  Type "o"     → seq=1 still in flight, save "ho" as pending
  Type "w"     → seq=1 still in flight, save "how" as pending
  seq=1 returns → send seq=2 "how" (skipped "ho" entirely!)
  Type " "     → seq=2 still in flight, save "how " as pending
  seq=2 returns → send seq=3 "how "
  Type "t"     → seq=3 still in flight, save "how t" as pending
  seq=3 returns → send seq=4 "how t"
  Type "o"     → seq=4 still in flight, save "how to" as pending
  seq=4 returns → send seq=5 "how to"

Only 5 requests instead of 6. On slow networks, even fewer.
```

**Lever 4: Prefetch on focus**

```
When the search box gets focus (before any keystroke):
  → Fetch empty-prefix response (most popular queries)
  → Fetch personal history
  
By the time user types the first character, we already have data.
```

### Server-side tail latency

The origin work (binary search, RMQ, rerank) takes **microseconds**. The p99 is set by everything else:

**Problem 1: Snapshot page-fault storms**

```
An mmap'd index that was just swapped in is COLD.
First minutes of traffic: major page faults.
p99 jumps from 2ms to 50+ ms.

Fix: PRE-TOUCH the pages before marking the replica as ready.
  - Read one byte per page (forces pages into memory)
  - Replay a sample of recent production prefixes
  - Only then report the replica as ready to serve
```

**Problem 2: GC with large heaps (JVM)**

```
JVM holding the index as on-heap objects:
  GC pause time is a function of index size.
  
Fix: Keep the index OFF-HEAP or in an mmap'd file.
  The heap then only holds per-request garbage.
```

**Problem 3: Personal history fetch**

```
This is the ONLY remote dependency on the hot path.

Fix:
  - Hard budget: a few ms
  - Run in PARALLEL with the index lookup
  - On timeout: serve global-only
  - A slow personalization store degrades QUALITY, never LATENCY
```

**Problem 4: Tail latency amplification**

```
Hedging: once origin p95 is exceeded, send a duplicate to a second replica.
  Cheap here because requests are idempotent and tiny.
  Cap hedges at a few percent of traffic to avoid amplifying overload.
```

---



## 11. Freshness — Snapshot Lifecycle and the Overlay

> **TL;DR:** Batch index is immutable — never mutated, new generation built daily. Lifecycle: Built → Validated (golden-set diff + denylist leak check) → Staged (mmap + pre-touch) → Canary (5% traffic) → Live. Keep N generations for instant rollback. Fresh overlay: separate, small (few thousand entries), republished every 5 min, droppable via kill switch. Mixed generations during rollout cause flicker — use session-sticky routing.

### The batch index lifecycle

The batch index is **never mutated in place**. Each build produces a new **generation** — a complete, immutable snapshot. You never edit the current index; you build a new one and swap it in atomically:

```
Generation = {
  sorted_strings:      flat array of all eligible queries
  score_array:         parallel array of decayed popularity scores
  rmq_structure:       range maximum query structure over scores
  partition_boundaries: (if sharded)
  manifest:            checksums, metadata
}
```

### The lifecycle stages

**What is a "canary" deployment?** Send a small percentage of real traffic (e.g., 5%) to the new version first. If metrics look good, roll out to everyone. If something's wrong, only 5% of users were affected, not 100%. Quick rollback.

```
Built → Validated → Staged → Canary → Live → (Retained for rollback)
                 ↘
              Rejected (if validation fails)
```

**Stage 1: Built**

Pipeline produces the snapshot and writes to object storage.

**Stage 2: Validated**

**What is a "golden set"?** A fixed set of high-traffic test prefixes (like "how", "what is", "best") that you compare across every build. If the top-10 results for these prefixes change drastically between generations, it signals a pipeline bug — not organic behavior.

```
Two critical checks:

Check 1: Diff against previous generation
  Compare top-k for ~100K high-traffic prefixes (the "golden set").
  Normal day: small, stable fraction changes.
  
  RED FLAG: large share of top-10s changed.
  Almost always a pipeline bug:
    - A partition of logs missing
      (like losing a day's data — suddenly scores drop for affected queries)
    - A normalization change
      (like suddenly treating "How" and "how" differently — counts split)
    - A decay constant off by a factor
      (like accidentally setting half-life to 7 HOURS instead of 7 DAYS)
  
  → Block the build automatically.
  
  "A config push that touches everything is suspicious by default."

Check 2: Denylist leak check
  Run every term on the current denylist against the new snapshot.
  Any hit → block the build.
  The query-time filter would catch it anyway,
  but a hit here means an UPSTREAM filter is broken.
  Learn that from the build, not from a user.
```

**Stage 3: Staged**

Replicas download the snapshot, **mmap** it (memory-map it — tell the OS "treat this file as if it were RAM"), and **pre-touch** pages (read through every page to force the OS to load them from disk into actual RAM, so the first real query doesn't hit slow disk).

**Stage 4: Canary**

```
Small traffic share (e.g., 5%) directed to new-generation replicas.
Compare metrics vs previous generation:
  - CTR (click-through rate — what % of users click a suggestion)
  - Latency p50/p95/p99
    (p50 = median response time, p99 = the slowest 1% — the "worst case")
  - Error rate
  
If metrics are within bounds → promote to live.
If regression detected → reject, keep serving previous generation.
```

**Stage 5: Live**

All replicas serve the new generation.

### Operational gotchas

**Mixed generations cause flicker:**

```
During rollout:
  Keystroke 1 "how t"   → hits replica A (gen v42) → suggestions X
  Keystroke 2 "how to"  → hits replica B (gen v43) → suggestions Y

Suggestions reorder or vanish between keystrokes.
Users notice and file bugs.

Fix:
  - Session-sticky routing (hash X-Session-Id at load balancer) during rollout
  - Or roll out region by region, not replica by replica
```

**Memory headroom is 2×:**

```
Staging the next generation while serving the current one needs room for BOTH.
Most "we need to shard" conversations are really "we forgot swap headroom."
```

**Retain N generations on disk:**

```
Rollback must not depend on downloading anything.
During an incident, object storage is exactly what you shouldn't depend on.
Rollback = pointer flip to the previous generation. Instant.
```

### The fresh overlay

The opposite of the batch index: small, mutable, republished every few minutes.

```
Overlay = {
  trending queries: a few thousand entries per market
  published: every 5 minutes as a full replacement
}

Serving replicas pull or receive it and swap a pointer.
Because it's a separate candidate source, it NEVER touches the batch generation.

Kill switch: dropping the overlay removes trending suggestions
and nothing else. Safe degradation.
```

---



## 12. Personalization Without Losing the Edge

> **TL;DR:** Personalized responses are uncacheable (different per user), but the edge cache is the latency plan. Fix: split into global list (same for everyone, cached at CDN) + personal list (fetched ONCE on focus, matched client-side). Client merges them. Zero per-keystroke server cost for personalization. Deletion: client removes locally first (instant), then DELETE to server. Sensitive categories (health, sexuality) suppressed from personal suggestions.

### The conflict

```
Personalization improves suggestions (mostly through re-finding).
But personalized responses are UNCACHEABLE.
And §10 made the edge cache the latency plan.
```

### The solution: split global and personal

```
┌───────────────────────────────────────────────────────┐
│  GLOBAL LIST                                          │
│  Keyed by: (locale, normalized prefix, overlay ver)   │
│  Served from: edge (CDN) where possible               │
│  Same for: everyone                                    │
│  Cacheable: YES                                        │
└───────────────────────────────────────────────────────┘

┌───────────────────────────────────────────────────────┐
│  PERSONAL LIST                                        │
│  Small per-user set: last few hundred queries + ts     │
│  Fetched: ONCE on focus, held client-side for session  │
│  Matched against prefix: LOCALLY on client             │
│  Cacheable: NO (but doesn't need to be — it's local)  │
└───────────────────────────────────────────────────────┘
```

### How it works

```
1. User focuses on search box
   → Client fetches personal history (authenticated, one call)
   → Client receives: last 200 queries with timestamps

2. User types "how to ma"
   → Client sends: GET /v1/suggest/global?q=how+to+ma&loc=en-US
     → Edge cache HIT (same for everyone) → instant
   → Client matches "how to ma" against local personal list
     → Finds "how to manage anxiety" from 2 days ago

3. Client merges:
   At most 2–3 personal entries, placed above global ones, deduped.
   
   🔍 how to manage anxiety    ✕  [personal]
   🔍 how to make pancakes        [global]
   🔍 how to make money online    [global]
   🔍 how to make pasta           [global]
```

**Zero per-keystroke server work for personalization.** The personal list is already on the client.

### Deletion semantics

```
User clicks ✕ on "how to manage anxiety"

Step 1: Client removes it locally at once (no server wait)
        → Next keystroke: already gone ✅

Step 2: Client sends: DELETE /v1/history/{hash}
        → Server tombstones the entry
        → Other devices pick up the change within a short window
```

**The hard question:** Does the deleted query still count toward the global aggregate?

```
If the query is above the distinct-user threshold (≥N users searched it):
  The aggregate isn't about any one person.
  Keeping it in the global index is defensible.

But: privacy counsel should sign off explicitly.
And: "delete my account" pipelines must cover:
  - Personal KV
  - Raw logs within retention window
  - Any per-user feature stores
```

### Sensitive history

```
A personal suggestion shows up in front of whoever is holding the device.

Categories the safety classifier flags as sensitive:
  - Health conditions
  - Sexuality
  - Financial distress

These should be INELIGIBLE for surfacing as personal suggestions,
even though they are the user's own searches.

Cheap to implement, prevents a specific kind of harm:
  Someone else picks up your phone → sees "depression symptoms"
  in the autocomplete dropdown.
```

### Cold-start and logged-out users

```
No personal history → use cohort-level signals:
  - Locale
  - Coarse location
  - Time of day

WARNING: Each dimension you add to the global cache key
DIVIDES the edge hit rate.

  (locale) → 20 variants
  (locale, country) → 200 variants
  (locale, country, time_bucket) → 4800 variants
  
Budget it. Don't let every team add "just one more" context parameter.
```

---



## 13. Safety Filtering — Layered and Asymmetric on Failure

> **TL;DR:** Three layers: (1) build-time — classifiers, lexicons, human review (expensive, thorough), (2) query-time denylist — pushed to every replica with per-replica ACK, (3) prefix-context rules — "<name> is a" + "fraud" where neither half is banned alone. **Asymmetric failure:** batch fails OPEN (stale but safe), fresh fails CLOSED (drop unreviewed content), denylist fails CLOSED (refuse to serve if denylist version is behind). Takedown SLO = denylist push + edge purge + client version stamp. Edge TTL computed backwards from the takedown SLO.

### Why safety matters more for autocomplete than search

```
Search result: user ASKED for it.
Autocomplete: the system VOLUNTEERED it.

"<person name> criminal" in search results → user's query
"<person name> criminal" in autocomplete → system suggesting it

Legal precedent: Germany's Federal Court (2013) ruled that an
autocomplete operator must REMOVE a defamatory completion once notified.
```

### Three layers

```
┌──────────────────────────────────────────────────────────────┐
│  LAYER 1: BUILD TIME (expensive, reviewed)                   │
│                                                               │
│  - Lexicons (known bad terms)                                │
│  - ML classifiers (hate, sexual, violence, self-harm)         │
│  - Person-name detection (entity recognizer)                  │
│  - Sampled human review (new eligible queries only —          │
│    small daily delta, not the whole corpus)                    │
│                                                               │
│  Can afford minutes per decision.                             │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│  LAYER 2: QUERY TIME — DENYLIST (fast, pushed)               │
│                                                               │
│  - Set of normalized strings and patterns                     │
│  - Pushed to every serving replica                            │
│  - Checked on every response                                  │
│  - Must propagate globally within minutes                     │
│  - Per-replica acknowledgment tracking:                       │
│    "we pushed it" ≠ "every replica has it"                    │
│  - After a legal notice, you need to PROVE the latter.        │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│  LAYER 3: QUERY TIME — PREFIX-CONTEXT RULES                  │
│                                                               │
│  Some completions are only harmful next to what precedes.     │
│                                                               │
│  "<name> is a" + "fraud"    → neither half is on any denylist │
│  "<group> are" + slur       → neither half is banned alone    │
│                                                               │
│  Rules: (entity class of prefix) × (completion template)     │
│  Evaluated on the ~k final candidates.                        │
│                                                               │
│  Pragmatic policy: suppress ALL completions after certain     │
│  prefix templates ("why are <group>", "<name> is a")          │
│  → costs little utility, removes a whole class of incidents.  │
└──────────────────────────────────────────────────────────────┘
```

### The takedown SLO is NOT the denylist SLO

```
You push the denylist in 2 minutes. Every replica has it. Done?

NO. The completion is STILL visible in:

  1. Edge caches (TTL of ~5 minutes)
  2. Client's local-narrowing cache (open sessions)

Worst-case exposure:
  push convergence + edge TTL + client session lifetime

Takedown must ALSO:
  (1) Purge edge keys for every cached prefix of the offending completion
      With a 1–3 character edge policy: at most 3 keys per locale.
      Enumerate and purge rather than waiting out TTL.
      
  (2) Stamp every response with denylist version.
      Clients discard any locally held list older than newest version seen.
      
Set the edge TTL from the takedown SLO backwards:
  "Gone within 15 minutes" + 2 min push + 3 min purge
  → Edge TTL must be ≤ 10 minutes.
```

### Asymmetric failure modes — THE key design decision

**Why "asymmetric"?** The batch path and fresh path fail in OPPOSITE directions. This is deliberate — you choose which way a door swings based on what's behind it:

| Path | On Failure | Why |
|---|---|---|
| **Batch path** | **Fail OPEN** — keep serving last reviewed snapshot | Batch content has already been classified, human-reviewed, and tested. Stale but safe. |
| **Fresh path** | **Fail CLOSED** — drop the overlay entirely | Fresh content has only been auto-classified. Unreviewed trending content is the HIGHEST-RISK content you have. |
| **Denylist check** | **Fail CLOSED per response** — stop serving until confirmed | A server that "might" have the denylist is worse than one that's definitely offline. Peers take the traffic. |

```
Think of it this way:

  Batch content has been:  reviewed → classified → human-sampled → tested
  If safety is down: keep serving it. It was already checked.

  Fresh content has been: counted → velocity-checked → auto-classified
  If safety is down: DROP IT. It hasn't been properly checked.
  Users get slightly staler suggestions. Nobody notices.
```

### Manipulation (separate from offensiveness)

```
Paid campaigns to plant "<competitor> lawsuit"
Reputation-laundering for a person
Crowd-worker farms typing a phrase

These produce INOFFENSIVE-LOOKING text with ORGANIC-LOOKING volume.
Classifiers don't catch them. Traffic analysis does:

  - Distinct-user counts weighted by account age and history
  - ASN/IP diversity (real users come from many ISPs)
  - Device diversity
  - Velocity curve shape:
      Organic spikes RAMP UP
      Purchased spikes START as STEP FUNCTIONS
  - Fraction of submissions from suggestion clicks vs typed

Most effective single control:
  Make the batch path's distinct-user threshold HIGH ENOUGH
  that planting a suggestion needs THOUSANDS of aged accounts.
  Make the fresh path's threshold HIGHER STILL.
```

---



## 14. Multi-Region and Cost

> **TL;DR:** Snapshots flow outward (build region → regional caches → replicas). Logs flow inward (regions → build region, unless residency rules block it). Denylist is the only globally coordinated state — needs its own push-and-ACK control plane. Cost: serving is cheap (~20 cores). Logs pipeline is significant (~1TB/day × 28 days). Human safety review is the LARGEST cost (~25 reviewer-hours per market per day).

### Distribution model

```
┌──────────────┐
│ Build Region │
│              │
│ Aggregation  │───push+ack──→ Region A snapshot cache → replicas
│ Builder      │───push+ack──→ Region B snapshot cache → replicas
│ Snapshot     │───push+ack──→ Region C snapshot cache → replicas
│ Store        │
└──────┬───────┘
       │
       │ logs flow INWARD (residency-aware)
       │
  Region A logs ──→ Build Region
  Region B logs ──→ Build Region
  Region C logs ──→ Build Region (or stays local if residency rules)
```

**Key points:**

- **Snapshots flow outward** through regional caches. A region can keep serving and roll back even if the build region is unreachable.
- **Logs flow inward**, and residency rules can stop that. If some markets' query logs can't leave the region, run aggregation there and export only thresholded aggregates.
- **The denylist is the only globally coordinated state** and needs its own control plane with acknowledgments. Don't piggyback it on daily snapshot distribution.

### Cost proportions (illustrative)

```
SERVING:
  100K peak QPS × ~200µs CPU per request = ~20 cores
  Fleet sized for REDUNDANCY (N+2 per region), not throughput
  → Rounding error in total cost

LOGS:
  ~1 TB/day raw × 28-day retention = ~28 TB hot storage
  + batch job rescanning it
  + streaming tier running 24/7
  → Significant infrastructure cost

HUMAN REVIEW:
  100M eligible queries × 0.2% newly eligible per day = 200K queries
  Classifiers clear most.
  ~1% sample + classifier-flagged → ~3,000 human decisions/day
  ~30 seconds each → ~25 reviewer-hours per market per day
  7 days/week, native-language coverage, legal-response rota
  × multiple markets
  → THE LARGEST LINE ITEM BY FAR

Optimizing serving CPU is rarely where the money is.
```

---



## 15. Failure Modes

> **TL;DR:** Key failures: bad build (golden-set diff blocks it), cold mmap after swap (pre-touch + gradual rollout), feedback loop (discount suggestion clicks + monitor diversity), fresh-path poisoning (strict gate + fail closed), denylist not converged (push-and-ACK), takedown outlives denylist (purge edge + client version stamp), personal KV slow (hard budget + global-only fallback), mixed-generation flicker (session-sticky routing).

| Failure | How It Unfolds | Mitigation |
|---|---|---|
| **Bad build (missing log partition)** | Scores for a slice of queries collapse; top-10s churn across many prefixes; CTR drops next morning | Golden-set diff blocks the build; retain N generations; pointer-flip rollback |
| **Cold mmap after swap** | p99 jumps 10× for minutes after each daily rollout; looks like a capacity problem | Pre-touch + replay recent prefixes before readiness; gradual rollout |
| **Feedback loop** | Suggestion diversity declines over months; new queries take longer to surface; nothing alerts | Discount accepted-suggestion submits; position-bias correction; monitor diversity |
| **Fresh-path poisoning** | Coordinated accounts push a phrase into trending; appears within one window | Strict fresh gate (reputation, ASN diversity, velocity shape); fail closed; overlay kill switch |
| **Denylist not converged** | Takedown "done" but a lagging region still serves the completion for hours | Push-and-ack control plane; replicas refuse to serve below denylist version floor |
| **Takedown outlives denylist** | Every replica acked, legal told "done", but completion renders from edge caches and open clients' local lists | Purge edge keys; stamp responses with denylist version; clients drop older local lists |
| **Personal KV slow** | Hot-path dependency drags p99; whole suggest service degrades | Hard budget, parallel fetch, global-only fallback |
| **Mixed-generation flicker** | Suggestions reorder between keystrokes during rollout | Session-sticky routing during rollout; region-by-region rollouts |
| **Edge key explosion** | New context parameter in cache key; edge hit rate drops; origin QPS multiplies | Cache-key review as launch gate; high-cardinality context out of global request |
| **Normalization change** | Casefold or Unicode rule change; historical counts split across two forms | Version normalizer with snapshot; re-aggregate under new normalizer before cut-over |
| **IME composition logged** | CJK partial compositions logged as queries; garbage prefixes enter corpus | Clients don't send or log during composition; drop events flagged mid-composition |

---



## 16. What to Build First vs Later

> **TL;DR:** Phase 1 (weeks): daily batch job, sorted-array+RMQ index, full replicas, edge cache, one-in-flight client, lexicon+classifier, pushed denylist with ACKs. Phase 2 (quarter): rerank stage, personal history, golden-set validation, pre-touch, local narrowing, position-bias correction. Phase 3 (only with evidence): streaming overlay, head/tail tiering, learned rerank, regional aggregation.

### Phase 1: First (weeks)

```
✅ Daily batch job: distinct-user counts, high eligibility threshold
✅ Sorted-array index with range top-K (RMQ)
✅ Full replicas per region
✅ Edge cache for short prefixes
✅ One-in-flight client protocol with seq
✅ Lexicon + classifier at build time
✅ Pushed denylist with acknowledgments  ← DON'T SKIP THIS

"Skipping the denylist control plane to save time
 is the classic mistake. It's the part you'll need
 at 2 AM after a legal notice."
```

### Phase 2: Next (a quarter)

```
✅ Static top-K plus a rerank stage
✅ Personal history with client-side matching
✅ Golden-set build validation
✅ Pre-touch readiness
✅ complete: true local narrowing
✅ Position-bias correction in aggregation
```

### Phase 3: Later (only with evidence)

```
⚠️ Streaming overlay (when you can STAFF the fresh gate, not before)
⚠️ Head/tail tiering (when index outgrows ~1/3 of replica RAM)
⚠️ Learned rerank
⚠️ Regional aggregation for residency

Each adds a way to put something harmful on screen
or silently take something away.
Ship it only once your monitoring can tell which happened.
```

---



## 17. Trade-Offs and Summary

> **TL;DR:** Replicate before shard. RMQ over precomputed trie. Keep fresh path small, gated, droppable. Split global/personal, merge on client. Discount suggestion clicks. Autocomplete is really three systems: (1) log aggregation with privacy threshold, (2) publishing pipeline with atomic versioned releases, (3) content moderation with takedown SLO — all under a latency budget that pushes work to client and edge.

### Key trade-offs

| Decision | Choice A | Choice B | Recommendation |
|---|---|---|---|
| **Replicate vs shard** | Full replicas (simple, one-hop) | Shard by prefix (complex, hot spots) | **Replicate** until index + swap headroom no longer fits |
| **Precompute vs query-time** | Precomputed per-prefix lists (fixed k) | Sorted array + RMQ (any K) | **RMQ** — enables reranking, a few µs cost |
| **Freshness vs safety** | Faster time-to-surface | More review time | **Keep fast path small, gated, and droppable** |
| **Personalization vs cacheability** | Personalized response | Edge-cacheable response | **Split global and personal; merge on client** |
| **Counting vs causing** | Count all submissions equally | Discount suggestion-caused clicks | **Discount** — otherwise the system converges on its own past output |

### The through-line

```
The serving index is the easy 10%.

Autocomplete is really THREE systems:

  1. A log-aggregation system with a privacy threshold
  2. A publishing pipeline with atomic versioned releases
  3. A content-moderation system with a takedown SLO

...with a latency budget that forces most of the work onto
the CLIENT and the EDGE.

Design those three pipelines and the failure asymmetry
between them deliberately, and the trie takes care of itself.
```

### The one-line summary for each major decision

| # | Decision | One-Liner |
|---|---|---|
| 1 | Index layout | Sorted array + RMQ: mmap-able, any K, a few µs |
| 2 | Replication | Replicate before shard; the corpus is small after thresholding |
| 3 | Client protocol | One-in-flight with seq; saves more QPS than any server optimization |
| 4 | Edge caching | Short prefixes (1–3 chars) cached globally; personal merged on client |
| 5 | Batch vs stream | Batch is truth; stream is trending-only with a strict gate |
| 6 | Feedback loop | Discount suggestion clicks; monitor diversity and time-to-surface |
| 7 | Safety | Three layers; fresh path fails closed, batch path fails open |
| 8 | Takedowns | Denylist + edge purge + client version stamp; SLO includes caches |
| 9 | Freshness | Immutable snapshots with canary; fresh overlay is separate and droppable |
| 10 | Build order | Denylist control plane in week 1, not "later" |

---



## 18. Interview Questions — What They Really Test

### Q1: "Design autocomplete for Google Search."

**What the interviewer is testing:** Can you identify that the hard problem isn't the trie?

```
Bad answer (Junior):
  "I'll build a trie, store top-10 at each node, shard by first letter."

OK answer (Senior):
  "I'll use a sorted array index, replicate per region,
   cache short prefixes at the edge, and build a daily pipeline."

Great answer (Staff):
  "Before I design anything, let me clarify: is this query completion
   or entity completion? How fresh does it need to be? What's the
   safety posture — are we completing person names?
   
   The serving is simple — a sorted array with RMQ fits in a few GB
   after thresholding. The real architecture is three pipelines:
   a batch aggregation system, a gated streaming overlay, and a
   safety/takedown system with asymmetric failure modes.
   
   Let me walk through why I'd replicate before sharding..."
```

**Red flags the interviewer watches for:**
- Jumping to "shard the trie" without sizing the corpus
- Ignoring the 50ms budget breakdown (network vs compute)
- No mention of safety/denylist
- No mention of the feedback loop

---

### Q2: "How would you handle a spike — say, a celebrity dies and everyone searches their name?"

**What they're testing:** Batch vs streaming separation, and safety awareness.

```
Good answer:
  "This is a trending event. The batch index won't know about it
   for up to 24 hours. The streaming pipeline detects the spike by
   comparing observed rate against the seasonal baseline.
   
   But: the person's name might autocomplete to harmful phrases
   ('<name> cause of death drugs'). So the trending overlay has a
   STRICTER safety gate than batch. The fresh gate checks:
   
   1. Distinct users above a higher threshold
   2. Account-age diversity (not a coordinated campaign)
   3. Classifier approval on the completion text
   
   If ANY of those fail, the trending entry doesn't surface.
   If the gate itself is unhealthy, we drop the entire overlay.
   Users get yesterday's suggestions. Nobody dies.
   
   Once the query survives the next day's batch job with enough
   organic volume, it enters the snapshot and ages out of the overlay."
```

---

### Q3: "How do you prevent someone from gaming autocomplete?"

**What they're testing:** Your threat model and the difference between offensiveness and manipulation.

```
Good answer:
  "There are two threat models:
   
   1. OFFENSIVE content: '<group> are <slur>'. This is caught by
      classifiers and lexicons at build time (Layer 1), and
      prefix-context rules at query time (Layer 3).
   
   2. MANIPULATION: '<competitor> lawsuit'. This is inoffensive
      text with organic-looking volume. Classifiers miss it.
      
   For manipulation, I use traffic analysis:
   - Distinct-user counts weighted by account age
   - ASN/IP diversity (real users come from many ISPs)
   - Device diversity
   - Velocity curve shape (organic ramps up, purchased is a step)
   - Ratio of typed vs clicked submissions
   
   The most effective single control: make the eligibility threshold
   high enough that planting a suggestion requires THOUSANDS of
   aged accounts. The fresh path's threshold is HIGHER STILL.
   
   And I make the fresh path fail-closed: if reputation signals
   or the classifier are degraded, the overlay drops entirely."
```

---

### Q4: "Your autocomplete shows a defamatory completion. Legal sends an urgent takedown. Walk me through what happens."

**What they're testing:** Do you understand the full takedown chain, including caches?

```
Good answer:
  "The takedown chain has four steps, not one:
   
   1. DENYLIST PUSH: Add the normalized string to the denylist.
      Push to every serving replica. Track per-replica acknowledgment.
      Target: all replicas confirmed within 2 minutes.
      
   2. EDGE PURGE: The completion is cached at the CDN for prefixes
      of 1-3 characters. With our edge policy, that's at most 3
      cache keys per locale. Enumerate and purge them.
      Don't wait for TTL expiry — that's 5 more minutes.
      
   3. CLIENT INVALIDATION: Open sessions have local-narrowing caches
      with the old response. Stamp every response with the denylist
      version. Clients discard locally held lists older than the
      newest version they've seen.
      
   4. VERIFICATION: Confirm the completion is no longer visible
      from multiple regions. Log the timestamp of confirmed removal
      for legal's records.
   
   Worst-case exposure = push time + edge purge time + one client TTL.
   We set the edge TTL working BACKWARDS from the takedown SLO.
   
   If the SLO is 'gone within 15 minutes':
     2 min push + 3 min purge + buffer = TTL must be ≤ 10 minutes."
```

---

### Q5: "Why not just use Redis for the whole thing?"

**What they're testing:** Can you evaluate a "simple" solution against production requirements?

```
Good answer:
  "Redis works for the prefix→list KV layout. One GET per request,
   no custom index code. It's the right answer when:
   - You don't want a custom serving tier
   - k is fixed and small
   - You don't need reranking (no top-K flexibility)
   
   But there are three problems at scale:
   
   1. NO RERANKING: Redis stores a fixed top-10 per prefix.
      You can't retrieve top-200 and rerank with context signals.
      The sorted-array + RMQ layout does this for a few µs extra.
   
   2. EXPENSIVE UPDATES: Every rebuild rewrites hundreds of millions
      of keys. An mmap'd sorted array is a single file swap.
   
   3. MEMORY: prefixes × k entries. For 100M queries with an average
      of 10 characters, that's ~1B prefix-key pairs × ~100 bytes
      = ~100 GB. The sorted array + RMQ: ~2.4 GB.
   
   Redis is great for the personal history KV (small, per-user, mutable).
   For the main index, a custom in-memory sorted array wins on every
   dimension except operational simplicity."
```

---

### Q6: "How do you handle CJK (Chinese, Japanese, Korean) input differently?"

**What they're testing:** Do you think beyond English/Latin scripts?

```
Good answer:
  "CJK changes three things:
   
   1. IME COMPOSITION: In Japanese, typing 'ta' produces た, but
      the user might be composing a longer word. The client must NOT
      send suggest requests during IME composition — otherwise partial
      compositions get logged as queries and pollute the corpus.
      
   2. EDGE CACHE POLICY: In English, 1-3 character prefixes are a
      finite, manageable set (27³ ≈ 20K). In Chinese, a single
      character is already semantically meaningful and there are
      thousands of them. So the edge cache policy should cut by
      OBSERVED PREFIX FREQUENCY, not by character length.
      
   3. NORMALIZATION: NFKC normalization, handling of full-width vs
      half-width characters, and script-specific casefold rules.
      Japanese has three scripts (hiragana, katakana, kanji) that
      the same word might appear in. Normalization must collapse
      these before counting."
```

---

### Q7: "Walk me through exactly what happens when I type 'h', 'o', 'w' quickly on a slow 4G connection."

**What they're testing:** Do you understand the one-in-flight protocol and why it matters?

```
Good answer:
  "With a 4G RTT of ~80ms and one-in-flight:
   
   t=0ms:    User types 'h'. Client sends seq=1 'h'.
   t=20ms:   User types 'o'. seq=1 still in flight. Save 'ho' as pending.
   t=40ms:   User types 'w'. Still in flight. Update pending to 'how'.
   t=80ms:   seq=1 returns (suggestions for 'h').
             Client renders them.
             Pending exists ('how'), so immediately send seq=2 'how'.
             (We SKIPPED 'ho' entirely — never sent.)
   t=100ms:  User types ' '. seq=2 in flight. Save 'how ' as pending.
   t=160ms:  seq=2 returns (suggestions for 'how').
             Client renders them. Send seq=3 'how '.
   
   Only 3 requests instead of 4. On a 200ms RTT, we'd send even fewer.
   
   Key insight: this is NATURAL BACKPRESSURE. When the network is slow,
   we automatically send fewer requests. When origin latency spikes
   during an incident, request volume DROPS instead of piling up.
   This is the opposite of a fixed debounce, which adds fixed latency
   to every final keystroke and does nothing for slow networks.
   
   Also: if seq=1 returns AFTER seq=2 (out of order), the client
   drops it because seq=1 < last rendered seq=2. No UI glitching."
```

---

### Q8: "You said 'replicate before shard.' But what if the index grows 10× next year?"

**What they're testing:** Can you evolve the architecture without over-engineering upfront?

```
Good answer:
  "Today: 100M eligible queries × ~24 bytes = ~2.4 GB.
   10× growth: 1B queries × ~24 bytes = ~24 GB.
   With 2× swap headroom: 48 GB needed per replica.
   
   A commodity server has 128-256 GB RAM. We're fine.
   
   But let's say the corpus grows to 5B queries (50× growth):
   ~120 GB + 2× headroom = 240 GB. Now we're tight.
   
   Step 1: RAISE THE THRESHOLD. The distinct-user eligibility threshold
   does most of the work. Going from ≥5 users to ≥10 users can cut
   the corpus in half. The long tail is almost all singletons.
   
   Step 2: HEAD/TAIL TIERING. Replicate top 500M queries everywhere
   (head index, ~12 GB). Range-shard the rest (tail index).
   Tail queried only for prefixes ≥4 characters where head returned <k.
   No scatter-gather — by that prefix length, the range is narrow.
   
   Step 3: Only if those fail — range-shard the whole corpus.
   Cut boundaries on 2-3 character prefixes weighted by TRAFFIC QPS,
   not key count. Recompute boundaries weekly as part of the build.
   
   I would NOT pre-build sharding infrastructure today. It adds
   fan-out, cross-shard merge, hot-spot management, and rebalancing —
   all for a problem we don't have."
```

---

### Q9: "How do you measure if autocomplete is working well?"

**What they're testing:** Product thinking — metrics, not just engineering.

```
Good answer:
  "Five metrics, from most to least obvious:
   
   1. ACCEPTANCE RATE: fraction of searches where the user clicked
      a suggestion vs typed manually. ~30-50% is typical for mature systems.
   
   2. PREFIX LENGTH AT ACCEPTANCE: how many characters the user typed
      before clicking. Lower = better predictions. Track by locale.
   
   3. SUGGESTION DIVERSITY: how many unique queries appear in the top-k
      across all prefixes in a given period. If this drops, the feedback
      loop is winning.
   
   4. TIME-TO-SURFACE: how many hours/days after a query first exceeds
      the popularity threshold does it appear in suggestions? If this
      grows, new queries can't break into the top-k.
   
   5. SAFETY INCIDENT RATE: number of reported offensive/defamatory
      completions per million impressions. This should trend toward zero.
      Any spike means a pipeline is broken.
   
   The non-obvious ones (3 and 4) are the feedback-loop detectors.
   Without them, the system can degrade for months before anyone notices."
```

---

### Q10: "What would you change if this was for Amazon product search instead of Google web search?"

**What they're testing:** Can you adapt the architecture to different domains?

```
Good answer:
  "Three major changes:
   
   1. CORPUS: Entity completion from the product catalogue, not query logs.
      'iPhone 15 Pro' comes from the product database, not from people
      searching for it. This means:
      - No privacy threshold needed (products are public)
      - Corpus is curated, not learned from logs
      - Updates happen on product catalog changes, not search volume
      - Safety is mostly about counterfeit/recalled products, not defamation
   
   2. RANKING: Revenue signal replaces popularity.
      'iPhone 15 Pro Max 256GB' might rank above 'iPhone 15 case'
      because it has higher purchase value, not more searches.
      Also: in-stock products rank above out-of-stock.
      This is a BUSINESS rule, not a popularity rule.
   
   3. HYBRID: Blend product entities with query completions.
      Type 'ip' → show 'iPhone 15 Pro' (product) AND
      'ipad vs laptop' (query completion).
      
      The blend happens at rerank time:
      - Product matches from a product index (entity search)
      - Query completions from the query log index
      - Union + dedup + rerank with a model that knows about
        purchase intent signals
   
   The infrastructure is similar (sorted index, replication, edge cache),
   but the data pipeline, ranking signals, and safety concerns are
   fundamentally different."
```

---



## 19. Progressive Complexity — The Same System at Three Levels

### Level 1: Junior (the whiteboard sketch)

```
User types prefix → Trie lookup → Return top-10 → Done

  Client ──→ Server (trie in memory) ──→ Response
  
  Data: all popular queries stored in a trie
  Ranking: precomputed popularity count at each node
  Updates: rebuild the trie periodically
```

**What's right about this:** The basic data flow is correct.

**What's missing:** Everything that makes it work in production.

---

### Level 2: Senior (the system architecture)

```
┌────────┐     ┌───────┐     ┌──────────────┐     ┌───────────┐
│ Client │ ──→ │  CDN  │ ──→ │   Suggest    │ ──→ │   Index   │
│        │     │ (edge)│     │   Service    │     │  (mmap'd  │
│ seq,   │     │       │     │  (stateless) │     │  sorted   │
│ 1-in-  │     │ cache │     │              │     │  array +  │
│ flight │     │ short │     │  rerank      │     │  RMQ)     │
│        │     │ prefix│     │  denylist    │     │           │
└────────┘     └───────┘     │  personal    │     └───────────┘
                              └──────────────┘
                                    ▲
                              ┌─────┘
                        ┌─────▼─────┐
                        │   Daily   │
                        │  Pipeline │
                        │  (batch)  │
                        └───────────┘
                              ▲
                        ┌─────┘
                        │  Kafka  │
                        │  (logs) │
                        └─────────┘
```

**What this adds:**
- CDN edge caching for short prefixes
- One-in-flight client protocol with sequence numbers
- Sorted array + RMQ instead of pointer trie
- Daily batch pipeline for aggregation
- Denylist at query time
- Immutable snapshots with rollback

---

### Level 3: Staff/Principal (the operational system)

Everything from Level 2, PLUS:

```
BATCH PLANE (trusted, slow, reviewed):
  Daily pipeline → distinct-user counts → decay scores
  → threshold → classifier + human review → immutable snapshot
  → golden-set validation → canary → gradual rollout
  → retain N generations for rollback
  
FRESH PLANE (untrusted, fast, droppable):
  Streaming pipeline → trending detection (observed vs baseline)
  → strict gate (reputation, ASN diversity, velocity shape)
  → small overlay (few thousand entries) → TTL hours
  → kill switch drops it entirely
  
SAFETY PLANE (fail-closed on fresh, fail-open on batch):
  Build-time: lexicons, classifiers, person-name detection, human review
  Query-time: denylist (push-and-confirm), prefix-context rules
  Takedown: denylist push + edge purge + client version stamp
  SLO computed backwards from legal requirement through all cache layers
  
PERSONALIZATION (doesn't destroy edge cache):
  Global list: cached at edge, same for everyone
  Personal list: fetched once on focus, matched client-side
  Merge on client with deterministic rule
  Sensitive categories suppressed from personal suggestions
  
FEEDBACK LOOP DEFENSE:
  Discount accepted-suggestion clicks
  Position-bias correction (inverse propensity)
  Monitor: suggestion diversity, time-to-surface for new queries
  Cap daily contribution at multiple of trailing baseline
  
OPERATIONS:
  Pre-touch pages before readiness
  Session-sticky routing during rollout
  2× memory headroom for generation swap
  Normalization versioned with snapshot
  IME composition events filtered at client
```

**The difference between levels is not more boxes on a diagram. It's knowing which failures will wake you up at 2 AM and designing them out before they happen.**

---



## 20. Cheat Sheet — One Page Summary

```
┌────────────────────────────────────────────────────────────────┐
│              DESIGN SEARCH AUTOCOMPLETE                        │
├────────────────────────────────────────────────────────────────┤
│                                                                │
│  INDEX: Sorted array + RMQ. mmap-able. Any K at query time.   │
│         Pointer tries are cache-hostile, memory-hungry, rigid. │
│                                                                │
│  SCALE: 100M queries after threshold = few GB. REPLICATE,     │
│         don't shard. Shard only when index > 1/3 replica RAM.  │
│                                                                │
│  BUDGET: 50ms = 40ms network + 10ms server. Most optimization │
│          is CLIENT-SIDE: one-in-flight, local narrowing, edge. │
│                                                                │
│  PIPELINE: Two planes. Batch (trusted, daily, immutable).     │
│            Fresh (untrusted, minutes, droppable). Never merge  │
│            at write time. Merge at query time.                 │
│                                                                │
│  SAFETY: Three layers. Build-time (classifiers + humans).     │
│          Query-time (denylist + context rules).                │
│          Asymmetric: fresh fails CLOSED, batch fails OPEN.    │
│                                                                │
│  PERSONALIZATION: Split global (edge-cached) and personal     │
│                   (client-side). Merge on client.             │
│                                                                │
│  FEEDBACK LOOP: System counts behavior it caused. Discount    │
│                 suggestion clicks. Monitor diversity.          │
│                                                                │
│  TAKEDOWN: Denylist push + edge purge + client stamp.         │
│            SLO = push time + purge time + client TTL.         │
│            Design edge TTL working BACKWARDS from SLO.        │
│                                                                │
│  BUILD ORDER: Denylist control plane in week 1, not "later."  │
│               Streaming overlay only when you can staff the    │
│               safety gate.                                     │
│                                                                │
│  THE THROUGH-LINE:                                             │
│    Autocomplete = log aggregation + content publishing +       │
│    content moderation with a takedown SLO. The trie takes      │
│    care of itself. Design the pipelines and the failure        │
│    asymmetry between them deliberately.                        │
│                                                                │
└────────────────────────────────────────────────────────────────┘
```
