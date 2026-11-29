# The technology behind GitHub’s new code search — Explained

> **Source:** [The technology behind GitHub’s new code search](https://github.blog/engineering/architecture-optimization/the-technology-behind-githubs-new-code-search/) · GitHub · Feb 6, 2023
> **Concept:** 01-search-and-autocomplete
> **Related sources used:** none
> **Access notes:** Web access was blocked for this run, so this note was written from a locally saved copy of the article text in `sources/cache/github-code-search.md` (images not available, diagrams recreated from the text).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: GitHub launched a “technology preview” of a new code search experience, then a public beta at GitHub Universe, and users asked, “How does it work?” The post answers at a high level and sketches the core architecture.

📄 From the source: GitHub decided to build a code search engine from scratch, in Rust, specifically for code search. They call it **Blackbird**.

📄 From the source: Building a new search engine sounds questionable because there are many existing text-search products (open source and commercial). GitHub’s motivation was that previous attempts to use “general text search” for code search led to:
- Poor user experience
- Slow indexing
- High hosting cost

📄 From the source: They also say newer “code-specific” open source projects don’t work at GitHub’s scale.

📄 From the source: GitHub’s motivations for a bespoke design were:
1. A new user experience: ask “questions of code” and iterate by searching, browsing, navigating, and reading.
2. Code search differs from general text search:
   - You must search punctuation (like `.` or `(`)
   - You do **not** want stemming
   - You do **not** want stop words removed
   - You want regular expression (regex) search
3. Scale is unique:
   - When GitHub first deployed Elasticsearch, indexing all code took **months**, with **~8 million** repositories at the time.
   - Today it is **200+ million** repositories, and code is constantly changing.
   - In the beta you can search **~45 million** repositories, representing **115 TB** of code and **15.5 billion documents**.

📄 From the source: Before describing Blackbird, the post explores a brute force question: “Why don’t you just use grep?”

📄 From the source: GitHub did napkin math using **ripgrep** on **115 TB**:
- On an 8‑core Intel CPU, ripgrep can run an exhaustive regex query on a **13 GB** file cached in memory in **2.769 seconds**.
- That’s about **0.6 GB/sec/core**.

📄 From the source: Code search runs on **64‑core**, **32‑machine** clusters. If you somehow put **115 TB** in memory and perfectly parallelize:
- You saturate **2,048 CPU cores** for **96 seconds** to serve **one** query.
- Everyone else waits.
- That’s **~0.01 queries per second** (QPS).

📄 From the source: Even if you spend a lot of money, brute force still won’t meet their user experience goals. Conclusion: you need an **index**.

📄 From the source: The post gives an index primer:
- Precompute indices: “maps” from keys to sorted lists of document IDs (posting lists).
- Example: detect language per document, assign a doc ID, and build an inverted index mapping language → doc IDs.

📄 From the source: For code search, they need a special inverted index: an **ngram index** for substrings.
- An ngram is a sequence of characters of length \(n\).
- With trigrams (\(n=3\)), the content `"limits"` yields grams: `lim`, `imi`, `mit`, `its`.
- Searching intersects posting lists for the grams that cover the query substring.

📄 From the source: Indices are too large to fit in memory. Blackbird uses **iterators** over posting lists:
- Posting lists are sorted doc IDs (and doc IDs are assigned based on ranking).
- For each clause of a query, build lazy iterators that stream doc IDs.
- Combine them by intersection/union as needed.
- Read only far enough to produce the requested number of results, without loading full posting lists.

📄 From the source: Next problem: how to build the index for 45 million repositories fast.

📄 From the source: Two data insights drive their approach:
- Git uses **content-addressable hashing**.
- GitHub has a lot of **duplicate content**.

📄 From the source: Those insights lead to key design decisions:
1. **Shard by Git blob object ID (blob SHA)**:
   - Evenly distributes documents across shards
   - Avoids duplication
   - Avoids “hot servers” from special repositories
   - Scale shards up/down easily
2. **Model the index as a tree** and use **delta encoding**:
   - Reduce crawling
   - Optimize metadata size
   - Metadata includes “where a document appears” (path, branch, repo) and repo attributes (name, owner, visibility)
   - Popular content can make this metadata large

📄 From the source: They designed query results to be **commit-level consistent**:
- If a teammate is pushing while you search, results should not mix old and new commit content within a repository until the new commit is fully processed.
- Two users can page through global results and see different (prior) states, but each state is consistent.
- Blackbird treats this query consistency as a core design element.

📄 From the source: The post then sketches the ingest/indexing architecture:
- **Kafka** provides events telling the system to index.
- **Crawlers** interact with Git.
- A service extracts **symbols** from code.
- Documents are published to Kafka again, partitioned by shard.
- Each shard consumes at its own pace.
- Ordering in Kafka is used to gain query consistency.

📄 From the source: For initial ingest, they optimize ingest order to maximize delta encoding benefits using:
- A novel probabilistic data structure (like MinHash / HyperLogLog) called a **geometric filter** to compute repository similarity and symmetric differences.
- A graph of repository similarity where vertices are repos and edges are weighted by similarity.
- A **minimum spanning tree (MST)** of that graph, and then a **level-order traversal** of the MST to drive ingest order.
- The real graph would be enormous (millions of nodes, trillions of edges), so they compute an approximation in a few minutes, achieving **~90%** of the delta compression benefits.

📄 From the source: With this order, each repository is crawled by **diffing against its parent** in the delta tree, crawling only unique blobs (not the whole repo).
- Crawling fetches blob content, analyzes it to extract symbols, and creates “documents” for indexing.

📄 From the source: Indexing is decoupled from crawling by Kafka:
- Documents go to another Kafka topic.
- Data is partitioned between shards by Git blob SHA.
- Each shard consumes a single Kafka partition.
- Shards build indices (content/symbol/path grams, and other indices like languages, owners, repos).
- Shards serialize and flush to disk when enough work accumulates.

📄 From the source: Shards run **compaction**:
- Collapse many small index segments into larger ones that are more efficient to query and easier to move (read replicas, backups).
- Compaction **k‑merges** posting lists by score so relevant docs have smaller IDs (returned first by lazy iterators).
- During initial ingest, delay compaction and do one big run at the end.
- For incremental changes, compact on a shorter interval; compaction is where document deletions are handled.

📄 From the source: Then the post traces “life of a query” using a concrete example:
- Query: `/arguments?/ org:rails lang:Ruby`
- Architecture: GitHub.com frontend → a coordinating service that fans out to every shard host → shards → aggregation → frontend rendering
- Redis is used for quotas and caching some access-control data.

📄 From the source: Query processing:
- The frontend passes the query to the Blackbird query service.
- The service parses the query into an **AST** and rewrites it:
  - Resolve languages to canonical **Linguist language IDs**
  - Add clauses for permissions/scopes (public repos or private repos you can access)

📄 From the source: Example rewritten AST:
```text
And(
    Owner("rails"),
    LanguageID(326),
    Regex("arguments?"),
    Or(
        RepoIDs(...),
        PublicRepo(),
    ),
)
```

📄 From the source: Fanout:
- Send \(n\) concurrent requests, one to each shard.
- Because of the sharding strategy, a query must be sent to each shard.

📄 From the source: On each shard:
- Convert query into iterator lookups on indices.
- Regex becomes a series of substring queries on the gram indices (they use dynamic gram sizes, not pure trigrams).
- For this example, grams include `arg`, `rgu`, `gum`, and then either `ume` + `ment` or the 6‑gram `uments`.

📄 From the source: The shard runs iterators:
- `and` = intersect
- `or` = union
- Produces candidate documents
- Must double-check each document by fetching content:
  - validate matches
  - find match ranges for highlighting
- Then score, sort, return requested top results.

📄 From the source: The query service aggregates results from all shards, re-sorts by score, double-checks permissions, and returns the top 100.

📄 From the source: GitHub.com frontend still does syntax highlighting, term highlighting, pagination, and renders results.

📄 From the source: Performance:
- Individual shard p99 response times are **~100 ms**.
- Total response times are longer due to aggregation, permission checks, syntax highlighting.
- A query ties up **one CPU core** on an index server for that 100 ms.
- On a 64‑core host, that gives an upper bound of **~640 QPS**.
- Compared to grep (~0.01 QPS), that’s “screaming fast.”

📄 From the source: The post ends by revisiting ingest throughput and index size:
- Ingest pipeline publishes **~120,000 documents/sec**.
- Working through **15.5 billion documents** takes about **36 hours** at that rate.
- Delta indexing reduces crawled documents by **>50%**, so they can reindex the entire corpus in **~18 hours**.
- Content dedup + delta indexing reduces **115 TB** to **~28 TB** of unique content.
- The index is **~25 TB**, including the indices and a compressed copy of unique content.
- Total index size (including content) is roughly **a quarter** of original data.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Blackbird | GitHub’s code-search engine built in Rust, designed specifically for code search at GitHub scale. |
| Code search | Searching over source code with semantics like punctuation, regex, and no stemming/stop-word removal. |
| ripgrep | A fast grep-like search tool used for the “why not just grep?” napkin math. |
| grep approach | Brute-force scanning raw files for every query, without a precomputed index. |
| QPS | Queries per second, a throughput measure for serving search requests. |
| Search index | Precomputed data structures that allow fast lookup of documents matching a query. |
| Forward index | A mapping of doc ID → document content or fields, used conceptually to explain indexing. |
| Inverted index | A mapping of term/key → posting list of doc IDs containing that term/key. |
| Posting list | A sorted list of doc IDs associated with a term/key in an inverted index. |
| ngram | A contiguous substring of length \(n\) (here, character ngrams used for substring search). |
| Trigram index | An ngram index with \(n=3\), a common tradeoff for substring search selectivity vs space. |
| Sparse grams | GitHub’s approach to dynamic gram sizes to reduce false positives from common trigrams at scale. |
| False positive (grams) | A candidate doc that contains all grams somewhere but not the actual contiguous substring/regex match. |
| Iterator (posting list) | A lazy stream over a posting list that can be intersected/unioned without loading all IDs. |
| Intersection / union | Set operations on posting lists used to implement boolean query clauses (`and`/`or`). |
| Shard | A partition of the overall index across hosts, used to scale storage and query throughput. |
| Sharding by blob SHA | Partitioning documents by Git blob ID so duplicates map to the same shard and distribution is even. |
| Git blob | A Git object that stores file content, referenced by its hash (blob SHA). |
| Content-addressable hashing | Addressing objects (blobs) by hash of their content, enabling dedup and identity by content. |
| Delta encoding | Storing “differences” relative to a baseline/parent to reduce repeated work and repeated metadata. |
| Delta tree | A tree structure where each repo is compared against a parent repo to crawl only unique blobs. |
| Metadata (doc locations) | “Where this blob appears”: repository, branch, and path, plus associated repo attributes. |
| Commit-level consistency | Search results correspond to a consistent commit snapshot per scope, avoiding mixed states mid-push. |
| Kafka | The event log used to drive crawling and indexing and to decouple producers (crawlers) from consumers (indexers). |
| Kafka partition | An ordered log within a topic; ordering is used here to help provide consistent indexing visibility. |
| Crawler | A service that fetches blob content from Git (and diffs repos) to generate documents for indexing. |
| Symbol extraction | An analysis pass that extracts symbols (names, identifiers, etc.) from code to build symbol indices. |
| Compaction | Merging many small index segments into larger ones for query efficiency, movement, and deletion handling. |
| k‑way merge (k‑merge) | Merging \(k\) sorted posting lists/segments into one sorted list during compaction. |
| Score / ranking | A relevance ordering used so that “better” docs have lower IDs and appear earlier in iterator streams. |
| Redis (quotas/ACL cache) | Used to manage quotas and cache access-control related data in the query path. |
| AST (query) | Abstract Syntax Tree representation of a parsed user query, used for rewriting and execution planning. |
| Query rewriting | Normalizing and expanding the query (e.g., mapping language names to IDs, adding permission filters). |
| Linguist language ID | GitHub’s canonical ID for programming languages, used after rewriting. |
| Fanout | Sending a query request concurrently to every shard host and then aggregating results. |
| p99 latency | 99th percentile response time; here, shard p99 is ~100 ms in the source. |
| Geometric filter | GitHub’s probabilistic data structure (like MinHash/HyperLogLog class) to estimate repo similarity. |
| MinHash | A probabilistic technique for estimating set similarity (Jaccard), mentioned as a class peer to geometric filter. |
| HyperLogLog | A probabilistic structure for estimating cardinality, mentioned as a class peer to geometric filter. |
| Symmetric difference | Set operation \(A \triangle B\), representing elements in one set or the other but not both; used for “delta” size. |
| Minimum spanning tree (MST) | A tree connecting all repos with minimal total “distance/cost” (here, similarity-based cost) to guide traversal. |
| Level-order traversal | Breadth-first traversal of a tree; used to choose an ingest order that improves delta reuse. |

## TL;DR (5 bullets max)

- **GitHub built Blackbird**, a Rust code search engine, because off-the-shelf text search didn’t meet code-specific UX and GitHub-scale indexing needs.  
- **Brute-force grep doesn’t scale**: their napkin math lands at ~0.01 QPS on 115 TB even with huge parallelism.  
- **Core trick**: shard by **Git blob SHA** (dedup + even distribution) and index with **gram-based inverted indices** plus lazy iterator execution.  
- **Indexing at scale** uses **delta encoding** and an optimized ingest order derived from repository similarity (geometric filter + MST traversal).  
- **Queries fan out to every shard**; shards return candidates in ~100 ms p99, then GitHub aggregates and rechecks permissions to return results.  

## 1. Prerequisites — concepts you need first

### Inverted indexes & posting lists (why search isn’t “scan files”)
**What it is:** An inverted index maps a key (term, gram, language ID) to a sorted list of document IDs where that key occurs.  
**Why it matters here:** Blackbird’s whole speed story is “look up grams → intersect posting lists → verify candidates,” not “scan everything.”  
**How it works (tiny example):** Suppose docs contain:
1: `"limits"`  
2: `"limit"`  
With trigrams, `"limits"` → `lim, imi, mit, its`. If the index stores `lim -> [1,2]`, `imi -> [1]`, `mit -> [1]`, `its -> [1]`, then the query `"limits"` is:
- lookup four posting lists
- intersect them → `[1]`
- fetch/verify doc 1 for exact match and highlighting

### Character ngrams (substrate for substring + regex)
**What it is:** A character ngram is a contiguous substring of length \(n\). An ngram index maps grams to docs that contain them.  
**Why it matters here:** Code search needs substring matching (and regex can be reduced to substring constraints); grams provide an efficient candidate filter.  
**How it works (tiny example):** For `"limits"` and \(n=3\), grams are `lim, imi, mit, its`. For query `"lim"`, one lookup may be enough; for `"limits"`, you intersect grams that cover the string.

### Why iterators beat “load posting lists into RAM”
**What it is:** An iterator is a lazy cursor over a sorted posting list (doc IDs), supporting `next()` to stream IDs in order.  
**Why it matters here:** Posting lists at GitHub scale are too large to keep in memory; iterators let you read only as much as needed for top‑\(k\) results.  
**How it works (tiny example):** If you only need top 100 results, you stream intersections until you have 100 verified matches, without reading the entire tail of very long posting lists.

### Git blob SHA & content-addressable storage (dedup as a first-class primitive)
**What it is:** Git stores file contents as “blobs” addressed by hash of content (blob SHA). Identical content across repos shares the same blob ID.  
**Why it matters here:** Sharding and dedup hinge on “same content → same blob SHA,” letting GitHub avoid re-indexing duplicates and spread work evenly.  
**How it works (tiny example):** If 1,000 repos contain the same `LICENSE` file, its blob SHA is identical; indexing that blob once and attaching many “locations” is cheaper than indexing 1,000 copies.

### Kafka partitions (ordering as an engineering tool)
**What it is:** Kafka topics are split into partitions; each partition is an ordered log consumed sequentially.  
**Why it matters here:** The source claims Kafka ordering is used to help achieve commit-level query consistency while decoupling crawling from indexing.  
**How it works (tiny example):** If all docs for a logical “commit update” land in a shard’s partition in order, the shard can advance a “visible watermark” only after processing that ordered batch.

### Compaction & k-way merge (why “segment merging” matters to search)
**What it is:** Indexers often write many small segments and periodically merge them into bigger segments; merging posting lists is essentially a k‑way merge of sorted lists.  
**Why it matters here:** The source says compaction makes indices more query-efficient, easier to move (replicas/backups), and is where deletions are applied.  
**How it works (tiny example):** Merge segments \(S_1,S_2,S_3\) where each has a sorted posting list for gram `arg`; a k‑merge produces one sorted list and can also reassign doc IDs by score.

### Minimum spanning tree (MST) intuition (why a “tree of repos” helps ingest)
**What it is:** Given a weighted graph, an MST connects all vertices with minimum total edge cost; it is a compact structure that preserves “nearby neighbors.”  
**Why it matters here:** GitHub uses an MST over a similarity graph to pick an ingest order that maximizes delta reuse.  
**How it works (tiny example):** If repos A and B share lots of blobs, connect them with a low-cost edge; in an MST, B likely attaches near A, making “diff B against A” cheap.

## 2. The problem

📄 From the source: GitHub’s code search goals aren’t satisfied by general-purpose text search engines (UX, slow indexing, cost), and the scale is extreme and constantly changing.

### Requirements (functional)
- **Substring + regex search** across code, including punctuation-sensitive queries.
- **No stemming and no stop-word removal** (code is not natural language text).
- **Fast interactive UX** for iterative search → read → refine workflows.
- **Search across tens of millions of repositories**, with access control.

### Requirements (non-functional)
- **Indexing throughput** high enough to cover large corpus and continuous updates.
- **Query throughput/latency** good enough for many concurrent developers.
- **Commit-level consistent results** despite in-flight pushes.
- **Cost effectiveness** (storage + compute) at GitHub’s size.

### Why the previous approach broke
📄 From the source: Brute force scanning is infeasible at 115 TB scale (0.01 QPS napkin math).  
📄 From the source: Earlier iterations using general text search (including Elasticsearch) took months to index far fewer repos (~8M then), and GitHub is now 200M+ repos.

## 3. The solution at a glance

```mermaid
flowchart LR
  U["User (GitHub.com)"] --> Q["Blackbird query service\n(parse + rewrite + fanout)"]
  Q --> R["Redis\n(quotas + ACL cache)"]
  Q -->|concurrent fanout| S1["Shard host 1\n(query + verify + score)"]
  Q -->|concurrent fanout| S2["Shard host 2\n(query + verify + score)"]
  Q -->|concurrent fanout| S3["Shard host ...\n(query + verify + score)"]
  S1 --> Q
  S2 --> Q
  S3 --> Q
  Q --> U

  subgraph Ingest["Ingest + indexing (event-driven)"]
    K1["Kafka topic\n(index requests)"] --> C["Crawlers\n(diff repos, fetch blobs)"]
    C --> X["Symbol extraction\n(analyze code)"]
    X --> K2["Kafka topic\n(documents partitioned by blob SHA)"]
    K2 --> I1["Indexer shard 1\n(build indices + flush segments)"]
    K2 --> I2["Indexer shard 2\n(build indices + flush segments)"]
    K2 --> I3["Indexer shard ...\n(build indices + flush segments)"]
    I1 --> M["Compaction\n(merge segments, apply deletes,\nscore-ordered posting lists)"]
    I2 --> M
    I3 --> M
  end
```

In simple terms: GitHub turns Git blob content into indexed “documents” via an event-driven pipeline, stores the index sharded by blob SHA, and serves queries by rewriting them, fanning out to every shard, intersecting/unioning posting-list iterators, verifying matches, and aggregating results.

## 4. How it works — step by step

### Running example query
📄 From the source: We’ll follow:
- `/arguments?/ org:rails lang:Ruby`

We’ll keep it concrete by tracing:
- how this query is rewritten
- how it becomes gram lookups
- how a shard returns matches
- how GitHub aggregates them

### Step-by-step flow (end-to-end)

1. **User enters query** in GitHub.com’s code search UI.  
2. **GitHub.com sends query** to the Blackbird query service.  
3. **Quota / ACL helpers**: query service consults Redis for quotas and cached access-control data.  
4. **Parse into AST**: `/arguments?/ org:rails lang:Ruby` becomes a structured representation.  
5. **Rewrite the AST**:
   - `lang:Ruby` becomes a canonical `LanguageID(326)` using Linguist
   - permission clauses are added so results include public repos and private repos the user can access  
6. **Fan out to all shards concurrently** (one request per shard host).  
7. **On each shard, translate into index iterators**:
   - `Owner("rails")` becomes an iterator over docs for that owner
   - `LanguageID(326)` becomes a language iterator
   - `Regex("arguments?")` becomes gram iterators over content/path/symbol gram indices  
8. **Run boolean logic via iterator operations**:
   - `and` clauses intersect iterators
   - `or` clauses union iterators  
9. **Verify candidates**:
   - Fetch candidate content (or stored compressed content) to ensure the regex truly matches
   - Compute match ranges (for highlighting)  
10. **Score + return top results** from each shard.  
11. **Aggregate at query service**:
   - merge per-shard results, re-sort by score
   - re-check permissions (defense in depth)  
12. **GitHub.com renders results**:
   - syntax highlighting, term highlighting
   - pagination and UI rendering  

### Query fanout + aggregation (sequence)

```mermaid
sequenceDiagram
  participant UI as GitHub.com UI
  participant QS as Blackbird query service
  participant RD as Redis
  participant SH1 as Shard host 1
  participant SH2 as Shard host 2
  participant SHn as Shard host N

  UI->>QS: search("/arguments?/ org:rails lang:Ruby")
  QS->>RD: check quota, fetch cached ACL
  RD-->>QS: ok, ACL hints
  QS->>QS: parse to AST, rewrite with LanguageID + permissions
  par fanout
    QS->>SH1: execute rewritten query
    QS->>SH2: execute rewritten query
    QS->>SHn: execute rewritten query
  end
  SH1-->>QS: top K results + scores
  SH2-->>QS: top K results + scores
  SHn-->>QS: top K results + scores
  QS->>QS: aggregate, re-sort, re-check permissions
  QS-->>UI: top 100 results
```

## 5. Deep dive — internals

### 5.1 Why “just grep” collapses at GitHub scale

In simple terms: scanning raw bytes for every query is too expensive; indexing trades write-time work and storage for fast reads.

📄 From the source: Using ripgrep throughput (~0.6 GB/sec/core), a naive scan of 115 TB would take ~96 seconds even on 2,048 cores, delivering ~0.01 QPS.

🧠 Engineering knowledge: Even if the math improves with SIMD, better IO, or caching, the shape of the problem remains:
- You can’t reuse work across queries (every query rescans)
- You can’t serve many users concurrently (cores are tied up)
- You can’t meet “interactive” UX when p99 is measured in tens of seconds

Worked math (reproducing the blog’s point, using its numbers):
- Data: \(115\,\text{TB} \approx 115{,}000\,\text{GB}\)
- Per-core scan: \(0.6\,\text{GB/s}\)
- Total cores: \(64 \times 32 = 2048\)
- Cluster scan rate: \(0.6 \times 2048 \approx 1229\,\text{GB/s}\)
- Time for 115,000 GB: \(115{,}000 / 1229 \approx 93.6\,\text{s}\) (same order as the source’s ~96 s)

Recreated “grep scalability” snapshot (table):

| Quantity | Value (from source) | Why it hurts |
|---|---:|---|
| Data scanned per query | 115 TB | Every query touches *everything* |
| Effective scan rate | ~0.6 GB/s/core | Bounded by CPU+memory bandwidth |
| Total cores | 2,048 | Even huge parallelism still needs ~minute-scale wall time |
| Time per query | ~96 s | Interactive UX collapses |
| Throughput | ~0.01 QPS | Only one-ish query “in flight” across the cluster |

### 5.2 Index primer, but for execution (iterators + top‑k)

In simple terms: a query becomes “walk a few sorted lists,” not “read all data.”

📄 From the source: Posting lists are sorted doc IDs, and iterators lazily stream doc IDs; the engine intersects/unions iterators and only reads far enough to return the requested number of results.

🧠 Engineering knowledge: This is the core trick behind fast search engines:
- If you want top 100 results, you should avoid touching the bottom 99.999% of a long posting list.
- Sorting doc IDs by rank/score (or having per-term impacts) enables early termination.

Tiny worked example (iterator intersection):
- owners_iter("rails") yields: 3, 9, 14, 20, 25, ...
- languages_iter(326) yields: 1, 3, 8, 14, 19, 20, ...
- content_grams_iter("arg") yields: 2, 3, 4, 14, 20, 31, ...
Intersecting these three streams yields: **3, 14, 20, ...**  
Then each candidate (3, 14, 20, ...) is verified against the full regex.

### 5.3 Sharding by blob SHA (dedup + even distribution)

In simple terms: use Git’s “identity by content hash” to make duplicates collapse naturally and keep shards balanced.

📄 From the source: They shard by Git blob object ID (blob SHA) to evenly distribute documents between shards while avoiding duplication, with no hot servers from special repos.

🧠 Engineering knowledge: Sharding by blob SHA has two big properties:
- **Deduplication becomes structural**: same blob always maps to same shard, so indexing a blob once is enough.
- **Uniformity**: cryptographic hashes spread keys evenly, reducing hot-spot risk (assuming key distribution is hash-like).

ASCII sketch (where “locations” fan out):
```text
blob SHA = abc123 (content bytes)
  indexed once -> posting lists, content store
  locations:
    - (repo=rails/rails, branch=main, path=app/models/user.rb)
    - (repo=orgX/repoY, branch=dev,  path=src/user.rb)
    - ...
```

### 5.4 Delta indexing: a tree of repositories

In simple terms: crawl each repository as “what’s new compared to a similar parent,” rather than crawling everything from scratch.

📄 From the source: They model the index as a tree and use delta encoding to reduce crawling and optimize large metadata like where a document appears.

Recreated “delta tree” idea (conceptual):
```mermaid
flowchart TD
  R0["Root baseline\n(popular shared blobs)"]
  R0 --> R1["Repo A\n(diff vs parent)"]
  R0 --> R2["Repo B\n(diff vs parent)"]
  R1 --> R3["Repo C\n(more similar to A)"]
  R2 --> R4["Repo D\n(more similar to B)"]
```

🧠 Engineering knowledge: Delta encoding here is doing two things:
- **Crawling delta**: only fetch/analyze blobs that are unique to a repo relative to its parent in the tree.
- **Metadata delta**: represent “many repos reference the same blob” compactly, because the location list can be huge.

### 5.5 Optimizing initial ingest order (geometric filter + MST)

In simple terms: pick an order that makes “diff vs parent” cheap as often as possible.

📄 From the source: GitHub invented a probabilistic structure, the **geometric filter**, to compute set similarity and symmetric difference (logarithmic space). Sets are repo contents represented as \((path, blob\_sha)\) tuples.

📄 From the source: They build a similarity graph of repositories and compute an approximate MST in a few minutes, capturing ~90% of the delta compression benefits.

🧠 Engineering knowledge: Why this helps:
- If you diff a repo against a *similar* parent, the symmetric difference is small → fewer unique blobs to crawl and fewer metadata deltas.
- An MST tends to connect each node to a “near neighbor,” which is exactly what you want for building a delta tree.

Worked example (toy similarity graph):
```text
Repos with sets of blobs (very simplified):
  A: {x,y,z}
  B: {x,y,z,w}
  C: {x,y}

Symmetric differences:
  A△B = {w}        (small)
  A△C = {z}        (small)
  B△C = {z,w}      (bigger)

An MST will likely connect B to A and C to A, yielding cheap diffs.
```

💭 Assumption / hypothetical: The post doesn’t specify the exact similarity cost function (Jaccard-like vs symmetric-difference size), only that the geometric filter supports similarity and symmetric difference and that “similarity as cost” drives MST construction. The qualitative goal is clear: connect near neighbors to minimize deltas.

### 5.6 Ingest pipeline: Kafka decouples crawl from index

In simple terms: one part of the system discovers and produces “documents,” another part consumes and builds indices, and Kafka buffers between them.

📄 From the source: Kafka emits “go index something” events; crawlers interact with Git; symbol extraction runs; then documents are published to Kafka again and each shard consumes at its own pace.

Recreated ingest flow:
```mermaid
flowchart LR
  P["Git push\nor initial ingest driver"] --> Kreq["Kafka: index requests"]
  Kreq --> CR["Crawlers\n(diff + fetch blobs)"]
  CR --> SYM["Symbol extraction\n(parse/analyze)"]
  SYM --> DOC["Document builder\n(blob + symbols + metadata)"]
  DOC --> Kdoc["Kafka: documents\n(partitioned by blob SHA)"]
  Kdoc --> SH["Indexer shard\n(ngram + other indices)\n(flush segments)"]
  SH --> CMP["Compaction\n(merge segments, apply deletes)"]
  CMP --> DISK["Shard disk\n(index + compressed content)"]
```

🧠 Engineering knowledge: Decoupling helps:
- Crawlers can burst ahead (e.g., after a large push), while indexers catch up at their own pace.
- Kafka provides backpressure and buffering.
- Partitioning by shard key routes all docs for a shard through one ordered stream, which can be used for consistent visibility barriers.

### 5.7 Commit-level consistency (what it likely means mechanically)

In simple terms: users should not see a “half-indexed” commit mixed into results for that repository/scope.

📄 From the source: Query results are consistent on a commit-level basis; if code is being pushed, you shouldn’t see new commit docs until fully processed.

🧠 Engineering knowledge: A common way to implement this (conceptually) is a **visibility watermark**:
- Each repository update (commit) corresponds to a batch of “documents to index” plus a “commit done” marker.
- A shard only advances the “visible commit” for that repo once the marker is processed (meaning all earlier docs are indexed).
- Queries execute against the latest visible watermarks, not the newest arriving docs.

Recreated “watermark” flow (conceptual):

```mermaid
sequenceDiagram
  participant CR as Crawlers
  participant K as Kafka partition (shard)
  participant IX as Indexer shard
  participant QS as Query service

  CR->>K: docs for commit C1 (ordered)
  CR->>K: COMMIT_DONE(C1)
  CR->>K: docs for commit C2 (ordered)
  CR->>K: COMMIT_DONE(C2)

  IX->>K: consume next message
  K-->>IX: docs for C1
  IX->>IX: index docs
  IX->>K: consume next message
  K-->>IX: COMMIT_DONE(C1)
  IX->>IX: advance visible watermark to C1

  QS->>IX: query against visible snapshot
  IX-->>QS: results from watermark C1
```

💭 Assumption / hypothetical: The source says Kafka ordering “is how we gain query consistency,” but doesn’t spell out the exact watermark protocol. The simplest consistent mental model is “ordered stream + commit boundary markers + per-repo visibility state.”

### 5.8 Query parsing + rewriting (AST → executable plan)

In simple terms: user query strings are messy; rewrite them into a normalized boolean program that includes permissions and canonical IDs.

📄 From the source: The query service parses into an AST and rewrites it:
- resolve languages to Linguist language IDs
- add permission/scope clauses

Recreated AST view (from the source’s example):
```text
And(
  Owner("rails"),
  LanguageID(326),
  Regex("arguments?"),
  Or(RepoIDs(...), PublicRepo()),
)
```

🧠 Engineering knowledge: Rewrite is where a search system enforces invariants:
- all terms become the same internal representation
- missing constraints (like ACL scope) become explicit
- expensive features (like regex) can be planned into cheaper index probes (grams) + verification

### 5.9 Regex → gram constraints (candidates first, verification second)

In simple terms: don’t run full regex on the whole corpus; use grams to quickly narrow candidates, then run regex only on those candidates.

📄 From the source: On each shard, the regex is translated into a series of substring queries on gram indices, using dynamic gram sizes. Example grams: `arg`, `rgu`, `gum`, plus either `ume`+`ment` or `uments`.

Recreated shard-side boolean plan skeleton (mirroring the source’s idea):
```text
and(
  owners_iter("rails"),
  languages_iter(326),
  or(
    and(content_grams_iter("arg"),
        content_grams_iter("rgu"),
        content_grams_iter("gum"),
        or(and(content_grams_iter("ume"), content_grams_iter("ment")),
           content_grams_iter("uments"))),
    or(paths_grams_iter(...), symbols_grams_iter(...))
  ),
  ...
)
```

🧠 Engineering knowledge: This mirrors a standard two-phase regex search design:
1. **Filter**: cheap index operations produce a candidate set.
2. **Verify**: run the true regex on candidate content to eliminate false positives and find match offsets.

### 5.10 Sparse grams (why trigrams break at GitHub scale)

In simple terms: common trigrams like `for` match too many docs, so the candidate set explodes and verification becomes expensive.

📄 From the source: Trigrams are a known sweet spot, but at GitHub scale they cause problems:
- For common grams like `for`, trigrams aren’t selective enough → too many false positives → slow queries.
- A “false positive” example is a doc that contains each trigram but not next to each other (so you only find out after fetching/verifying).

📄 From the source: They tried follow masks (bitmasks for the character following the trigram, “halfway to quad grams”), but masks saturate too quickly to help.

📄 From the source: Their solution is **sparse grams**:
- Assign a weight function to bigrams
- Tokenize by selecting intervals where interior weights are strictly smaller than border weights
- Interval characters form an ngram
- Apply recursively until it naturally ends at trigrams
- At query time, run the same algorithm but keep only covering ngrams (others redundant)

Recreated sparse-gram tokenization (conceptual, since the slideshow image isn’t available):

💭 Assumption / hypothetical: The post gives the string `"chester"` and example bigram weights like 9 for `ch`, 6 for `he`, 3 for `es`, but doesn’t provide the full weight sequence or the exact interval selection outcome. Below is a faithful *shape* of the algorithm with illustrative numbers.

```text
String:  c  h  e  s  t  e  r
Bigrams: ch he es st te er
Weights: 9  6  3  7  4  5   (illustrative)

Pick an interval where inner weights are strictly smaller than border weights.
Example interval might cover "ches" if borders are high and interior lower.
That interval yields an ngram, then you recurse inside until reaching trigrams.
```

Why this helps (intuition):
- Common patterns get longer grams in places where shorter grams would be too frequent.
- Longer grams increase selectivity, shrinking candidate sets and making verification cheaper.

### 5.11 Compaction: score-ordered doc IDs + deletions

In simple terms: compaction is where the index becomes efficient and consistent over time, not a pile of tiny segments.

📄 From the source: Compaction merges small indices into larger ones, makes them easier to move (replicas/backups), and k‑merges posting lists by score so relevant docs have lower IDs and appear first in lazy iterators.

📄 From the source: During initial ingest, compaction is delayed and run once at the end; for incremental changes, compaction runs more frequently and handles deletions.

🧠 Engineering knowledge: Handling deletions typically means one of:
- tombstones + periodic merge that drops deleted docs
- maintaining “live doc” bitmaps per segment
The source doesn’t specify which; it only places deletion handling in compaction.

Recreated compaction sketch (segments → merged):

```mermaid
flowchart LR
  S1["Segment A\n(posting lists)"] --> C["Compaction\nk-way merge by score\napply deletions"]
  S2["Segment B\n(posting lists)"] --> C
  S3["Segment C\n(posting lists)"] --> C
  C --> S4["Segment Merged\n(fewer, larger)\n(score-ordered doc IDs)"]
```

### 5.12 Throughput + size: why the system is plausible operationally

In simple terms: the system’s reported ingest speed and index size show the design is economically feasible at GitHub’s scale.

📄 From the source: Reported outcomes:
- 120,000 docs/sec ingest publish rate → 15.5B docs in ~36h
- Delta indexing reduces crawl volume by >50% → full reindex in ~18h
- Dedup + delta reduces 115 TB to 28 TB unique content
- Index size is 25 TB including compressed unique content → total about one quarter of original data

Recreated “sanity check” table:

| Metric | Value (from source) | What it implies |
|---|---:|---|
| Searchable repos (beta) | ~45M | Large fanout + ACL complexity |
| Documents | 15.5B | Huge posting lists, must be lazy/streamed |
| Ingest publish rate | ~120k docs/s | Pipeline must be continuously backpressured and observable |
| Full scan publish time | ~36h | Reindex is plausible on “day-scale” timelines |
| Reindex w/ delta | ~18h | Delta encoding saves >50% crawl work |
| Raw code | 115 TB | Brute-force scan infeasible |
| Unique content | ~28 TB | Dedup is a first-order savings |
| Index size | ~25 TB | Index+content is economically plausible vs 115 TB raw |

## 6. Scaling & performance math

### Query throughput upper bound (from the source’s numbers)

📄 From the source: A shard’s p99 is ~100 ms and a query ties up one CPU core for that duration.  
Back-of-envelope:
- One core can do ~\(1/0.1 = 10\) queries/sec at 100 ms service time.
- 64 cores → \(64 \times 10 = 640\) queries/sec upper bound per host.

🧠 Engineering knowledge: Why this is an “upper bound”:
- Some cores are used for background work (compaction, IO, GC-like tasks in other languages, etc.)
- Fanout aggregation overhead exists
- Tail latency coordination and backpressure reduce achievable QPS
- Regex verification is variable cost depending on candidate set size

### Reindex time (source numbers, plus what it implies)

📄 From the source: 120,000 docs/sec × 15.5B docs → ~36 hours publish time.  
Quick check:
- \(15.5 \times 10^9 / 1.2 \times 10^5 \approx 129{,}167\,\text{s} \approx 35.9\,\text{h}\)

📄 From the source: Delta indexing reduces crawl by >50% → ~18 hours for full reindex.  
🧠 Engineering knowledge: This suggests crawler+symbol-extraction is a dominant component of end-to-end reindex time; reducing blobs crawled reduces CPU and Git fetch IO.

### Storage math (from the source’s numbers)

📄 From the source:
- Raw code searched: 115 TB
- Unique content after dedup+delta: 28 TB
- Index size (including compressed unique content): 25 TB

🧠 Engineering knowledge: Two takeaways:
- Index size being close to unique content size implies compression plus index overhead are balanced; grams are space-expensive, so compaction and careful encoding matter.
- Storing a compressed copy of unique content in the index is strategic: it avoids expensive Git fetches during verification/highlighting, at the cost of larger index storage.

### What changes at 10x / 100x

💭 Assumption / hypothetical: The source gives today’s scale; consider growth.
- **10x more code**: without architectural changes, storage dominates first (disk), then compaction time, then verification IO. Sharding by blob SHA scales horizontally if Kafka + compaction keep up.
- **100x more code**: regex/selectivity becomes critical; sparse grams (or even more advanced indexing) becomes mandatory to keep candidate sets small, otherwise verification cost explodes and shard p99 degrades.

## 7. Design decisions & alternatives

### Why build Blackbird vs using an existing engine

| Option | Pros | Cons (in this domain) | When you’d choose it |
|---|---|---|---|
| General text search (e.g., Elasticsearch) | Mature ecosystem, features, operational tooling | 📄 From the source: slow indexing at GitHub scale, expensive to host, poor code-search UX; also default text analyzers (stemming/stop words) fight code needs | Smaller scale, looser UX needs, when “good enough” text search is fine |
| “Just grep” (scan on query) | Simple mental model, no index build | 📄 From the source: collapses to ~0.01 QPS at 115 TB with huge parallelism | Very small datasets, local repos, offline search |
| Code-specific open source search | Better semantics than text analyzers | 📄 From the source: doesn’t work at GitHub scale (implied) | Org-scale code search, moderate corpus size |
| Bespoke engine (Blackbird) | Tailored to punctuation, regex, no stemming/stop words; sharding + dedup + delta indexing designed for GitHub’s data | High engineering cost, long-term maintenance | When your scale/UX/semantics are unique and cost justifies the investment |

### Key design choices in Blackbird (and what they buy)
- **Shard by blob SHA**: even distribution + dedup “for free.”  
- **Ngram + sparse grams**: substring/regex candidate filtering that remains selective at large scale.  
- **Kafka decoupling + ordering**: scalable ingestion, backpressure, and a path to commit-level consistency.  
- **Delta tree ingest order**: makes initial ingest and reindex feasible within hours, not months.  

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Kafka consumer lag on a shard | Rising lag metrics, increasing “time to visibility” | New commits take longer to appear; queries see older snapshots | Scale shard consumers, add partitions/shards, throttle crawlers | Capacity planning, backpressure, alerting on lag |
| Hot shard due to skew | Uneven CPU/IO, p99 spikes on one shard | Tail latency increases for all queries (fanout waits) | Rebalance shard mapping or add shards | Shard key with uniformity (blob SHA helps), continuous monitoring |
| Compaction backlog | Growing segment count, disk amplification | Query slows (many segments), disk usage grows | Increase compaction resources, temporarily reduce ingest | Schedule compaction, tune segment sizes, isolate compaction IO |
| Verification cost explosion (regex too broad) | High “candidates verified per query,” CPU spikes | p99 worsens; QPS drops | Adjust gram selectivity, enforce query limits | Sparse grams, query safeguards, caching, cost-based planning |
| ACL cache inconsistency | Permission-related errors, audit logs | Wrong results shown (security risk) or overly filtered results | Force permission re-check, invalidate caches | Defense-in-depth recheck, cache TTLs, correctness tests |
| Partial commit visibility bug | User reports mixed results mid-push | Violates commit-level consistency promise | Roll back to stricter visibility barrier | Explicit commit markers, per-repo watermarks, invariants in tests |
| Disk failure on shard | IO errors, missing segments | Shard unavailable → degraded search | Fail over to replica, rebuild from Kafka/backups | Replication, backups, shard rebalancing |

💭 Assumption / hypothetical: The source mentions read replicas/backups, but doesn’t describe the operational topology (replication factor, failover automation). The table above describes typical failure handling in a sharded search system consistent with the source’s components.

## 9. Critical evaluation

### Strengths
- **Data-aware sharding**: blob SHA leverages Git’s content-addressing to unify duplicates and balance shards.  
- **Indexing efficiency**: delta tree + optimized ingest order directly tackles the “months to index” problem.  
- **Query architecture fits the workload**: fanout + iterator execution + verification is a proven pattern for search at scale.  
- **Explicit consistency goal**: designing commit-level consistency in from day one avoids confusing “half updated” experiences.  

### Weaknesses / hidden assumptions
- **Fanout cost is permanent**: because the shard key is blob SHA, every query must hit every shard (source states this). This can limit scalability unless each shard is very fast and the coordinator is robust.  
- **Sparse grams complexity**: dynamic gram selection improves selectivity but adds algorithmic complexity and tuning risk.  
- **Verification and highlighting can dominate**: regex verification requires fetching content and running regex; if candidate sets are large, latency can spike.  
- **Operational complexity**: compaction scheduling, segment movement, and maintaining score-ordered IDs are non-trivial at 25 TB+ index sizes.  

### Improvements / questions you should ask in a design review
- Can we reduce fanout with an additional routing index for some query types (owner/repo scoping)?  
- How are commit boundaries represented in Kafka (markers, transactions, idempotency, dedup)?  
- What is the scoring model, and how stable is “doc ID order by score” under incremental updates?  
- How is the compressed content stored and retrieved efficiently (per-segment blobs, separate store, cache layers)?  

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview
Tell a story with constraints first:
- **Scale**: 45M repos, 115 TB, 15.5B docs (beta)  
- **Semantics**: punctuation + regex, no stemming/stop words  
- **Consistency**: commit-level snapshots  
Then present the architecture:
- Event-driven ingest (Kafka) → sharded indexers → compaction  
- Query rewrite → fanout → per-shard iterator execution → verify → aggregate  
Finally close on outcomes:
- ~100 ms shard p99, ~640 QPS per 64-core host upper bound, reindex in ~18h with delta indexing

### Follow-up questions (with model answers)

1) **Why shard by blob SHA if it forces fanout to all shards?**  
<details><summary>Answer</summary>
📄 From the source: blob SHA sharding avoids duplication and evenly distributes docs with no hot servers.  
🧠 Engineering knowledge: It trades routing efficiency for uniformity and dedup. If many queries are repo/owner-scoped, you might add higher-level routing (e.g., an owner→shards map) to reduce fanout, but blob-level sharding makes correctness and balance easier.
</details>

2) **How do you make commit-level consistency work in an async pipeline?**  
<details><summary>Answer</summary>
📄 From the source: Kafka ordering is used to gain query consistency.  
🧠 Engineering knowledge: A common solution is ordered “commit batches” plus a commit-complete marker; shard advances a visibility watermark only after processing the marker, so queries read from a consistent snapshot state.
</details>

3) **Why not just store trigrams—why invent sparse grams?**  
<details><summary>Answer</summary>
📄 From the source: common trigrams aren’t selective enough at GitHub scale and produce too many false positives; follow masks saturate.  
🧠 Engineering knowledge: Candidate explosion turns “filter+verify” into “verify everything,” so increasing selectivity with longer/dynamic grams is a direct lever on p99.
</details>

4) **Where do deletions get handled?**  
<details><summary>Answer</summary>
📄 From the source: deletions are handled during compaction in the incremental pipeline.  
🧠 Engineering knowledge: This often means tombstones or per-segment live bitmaps, later merged away. Compaction is the natural place to apply deletions without expensive in-place updates.
</details>

5) **What’s the bottleneck at 10x scale: CPU, disk, or network?**  
<details><summary>Answer</summary>
🧠 Engineering knowledge: Typically disk and IO become dominant (index size, compaction IO, content verification reads). CPU bottlenecks appear with heavy regex verification and large candidate sets. The architecture scales horizontally, but coordinator fanout and tail latency become key concerns.
</details>

6) **How would you test correctness for regex + grams?**  
<details><summary>Answer</summary>
🧠 Engineering knowledge: You need property-based tests that compare indexed execution to a ground-truth regex scan on a sampled corpus; plus targeted adversarial cases where grams match but the regex doesn’t (false positives), ensuring verification eliminates them and highlighting ranges are correct.
</details>

### Common mistakes (what to avoid saying)
- Claiming “grep is fast enough” without doing the throughput math.  
- Ignoring ACL in the architecture; permission filters must be part of query rewriting and enforcement.  
- Treating indexing as “just write docs” and forgetting compaction, deletions, and segment movement.  
- Forgetting that fanout makes tail latency a system-level problem, not just a per-shard problem.  

## 11. Key insights & reusable patterns

- **Exploit your data model**: Git’s blob SHA gives a natural shard key and dedup primitive.  
- **Separate filter from verify**: grams narrow candidates; regex verification ensures correctness and provides match ranges.  
- **Order + watermarks enable consistent reads**: ordered logs (Kafka partitions) can enforce snapshot visibility boundaries.  
- **Ingest is an optimization problem**: selecting a similarity-driven order (MST traversal) can dramatically reduce total work.  
- **Compaction is product performance**: query speed and deletion correctness depend on efficient merging and segment hygiene.  

## 12. Common misconceptions

- “A trigram index means you never need to read full documents.”  
  - You still must **verify** matches (especially for regex) and compute highlight ranges.  
- “Sharding always lets you route queries to only some shards.”  
  - Not if you shard by a key unrelated to the query’s scope; the source explicitly says Blackbird must fan out to every shard.  
- “Indexing time is just CPU.”  
  - At this scale, IO, dedup strategy, ingest order, and compaction policy dominate end-to-end time.  

## 13. Revision cheat sheet

- **Why build Blackbird**: code semantics + GitHub scale; off-the-shelf didn’t meet UX/indexing/cost needs.  
- **Why not grep**: 115 TB scan → ~96 s on 2,048 cores → ~0.01 QPS.  
- **Key data insight**: blob SHA (content-addressable) + lots of duplicates.  
- **Shard key**: blob SHA → dedup + balance, but requires fanout to all shards.  
- **Index types**: gram indices for content/symbol/path + language/owner/repo indices.  
- **Regex plan**: grams filter candidates → fetch/verify regex → score/sort.  
- **Sparse grams**: dynamic grams to reduce false positives from common trigrams.  
- **Consistency**: commit-level consistent snapshots, helped by Kafka ordering.  
- **Compaction**: merge segments, apply deletes, reorder posting lists by score (lower doc IDs first).  
- **Reported numbers**: shard p99 ~100 ms, ~640 QPS per 64-core host upper bound; 120k docs/s ingest; reindex ~18h with delta; index ~25 TB, unique content ~28 TB.  

## 14. Self-test questions

1) Why does brute-force grep scale poorly even with huge parallelism?  
<details><summary>Answer</summary>
Because each query must scan essentially all bytes, so serving one query ties up all cores for tens of seconds. With 115 TB and ~0.6 GB/s/core, even 2,048 cores still need ~96 s, yielding ~0.01 QPS in the source’s math.
</details>

2) What is a posting list, and why must it be sorted?  
<details><summary>Answer</summary>
A posting list is the list of doc IDs where a key occurs. Sorting enables efficient intersection/union via streaming iterators and supports early termination when doc IDs correlate with ranking.
</details>

3) Why shard by blob SHA instead of by repository?  
<details><summary>Answer</summary>
Blob SHA sharding collapses duplicates (same content hash) and gives uniform distribution, avoiding hot shards from popular repos. The tradeoff is that queries must fan out to all shards.
</details>

4) How does a gram index help implement regex search?  
<details><summary>Answer</summary>
You translate a regex into required substrings (grams) that any match must contain, intersect their posting lists to get candidates, then run the true regex on candidate content to eliminate false positives and compute match ranges.
</details>

5) What problem do sparse grams solve compared to trigrams?  
<details><summary>Answer</summary>
Common trigrams (e.g., `for`) match too many docs, producing huge candidate sets and slow verification. Sparse grams choose longer/dynamic grams in a data-driven way to improve selectivity and reduce false positives.
</details>

6) Why does ingest order matter for initial indexing?  
<details><summary>Answer</summary>
If you crawl repos in an order where each repo is similar to its parent, the delta (unique blobs/metadata) is small, so you crawl and index less. GitHub uses similarity estimates + an MST traversal to approximate this at large scale.
</details>

7) What role does compaction play beyond saving disk space?  
<details><summary>Answer</summary>
Compaction improves query efficiency by reducing segment count, applies deletions, and k‑merges posting lists by score so relevant docs appear first in iterator streams.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | New code search preview → beta; “how does it work?” | 📰 intro; §4 running example |
| Motivation | Built Blackbird in Rust; off-the-shelf didn’t work | 📰 motivations; §7 alternatives |
| Motivation #1 | Vision: iterative “ask questions of code” UX | 📰 motivations; §2 requirements |
| Motivation #2 | Code search differs: punctuation, no stemming/stop words, regex | 📰 motivations; §2 requirements; §5.9 |
| Motivation #3 | Scale: 8M repos then, 200M+ now; beta 45M, 115TB, 15.5B docs | 📰 motivations; §2; §5.12; §13 |
| “Just use grep?” | ripgrep on 13GB in 2.769s → 0.6GB/s/core | 📰 grep math; §5.1 |
| “Just use grep?” | Cluster math: 64-core × 32 machines, 2048 cores, 96s/query, 0.01 QPS | 📰 grep math; §5.1; §13 |
| Need an index | “We need to build an index.” | 📰; §2; §3 |
| Index primer | Indices map keys to posting lists; example language index | 📰 primer; §1 inverted index; §5.2 |
| Ngram index | Need ngram index for substrings; “limits” trigrams | 📰 primer; §1 ngrams; §5.2 |
| Intersection | Perform search by intersecting gram lookups | 📰 primer; §1; §5.2 |
| Too big for memory | Use iterators; read only far enough for requested results | 📰 primer; §5.2 |
| Indexing at scale | Two insights: content-addressable hashing + duplicates | 📰; §1 blob SHA; §5.3 |
| Decision #1 | Shard by Git blob ID; even distribution; avoid duplication/hot servers | 📰; §5.3 |
| Decision #2 | Index as tree; delta encoding for crawling + metadata | 📰; §5.4 |
| Consistency | Commit-level consistent results; can page through different consistent states | 📰; §5.7 |
| Build an index diagram | Kafka events, crawlers, symbol extraction, Kafka to shards | §3 diagram; §5.6 diagram |
| Initial ingest order | Optimize order to maximize delta encoding | 📰; §5.5 |
| Geometric filter | New probabilistic DS like MinHash/HyperLogLog; log space; similarity + symmetric difference | 📰 notes; §5.5; Keywords |
| Similarity graph | Repos as vertices; weighted edges; MST; level-order traversal | 📰 notes; §5.5; §1 MST |
| Approximation | MST approximation in minutes; 90% delta benefit | 📰; §5.5 |
| Diff vs parent | Crawl each repo by diffing against parent; crawl only unique blobs | 📰; §5.4; §5.6 |
| Partitioning docs | Publish docs to Kafka; partition by blob SHA; each shard consumes a partition | 📰; §5.6 |
| Shard indices | Build ngram indices for content/symbol/path + other indices; flush to disk | 📰; §5.6; §5.3 |
| Compaction | Merge small indices; easier to move; k-merge by score; doc IDs by relevance | 📰; §5.11 |
| Compaction policy | Delay for initial ingest; frequent for incremental; handle deletions | 📰; §5.11 |
| Query example | `/arguments?/ org:rails lang:Ruby` | §4 running example; §5.8–5.9 |
| Query architecture | Coordinator between GitHub.com and shards; Redis quotas + ACL cache | 📰; §4; §3 diagram |
| Parse + rewrite | AST + rewrite; resolve language to Linguist ID; add permission clauses | 📰; §5.8 |
| Rewritten AST snippet | And(Owner, LanguageID(326), Regex, Or(RepoIDs, PublicRepo)) | §4; §5.8 |
| Fanout requirement | Must send to each shard due to sharding strategy | 📰; §4; §9 |
| Regex → grams | Translate regex into gram iterators; dynamic gram sizes | 📰; §5.9; §5.10 |
| Gram example | Use `arg`,`rgu`,`gum`, and either `ume`+`ment` or `uments` | 📰; §5.9 |
| Iterator semantics | `and` intersect, `or` union; produce candidate docs | 📰; §5.2; §5.9 |
| Verification | Double-check docs, detect match ranges; then score/sort/return | 📰; §4 step 9; §5.9 |
| Aggregation | Coordinator re-sorts, re-checks permissions, returns top 100 | 📰; §4 steps 10–12 |
| Frontend work | Syntax highlighting, term highlighting, pagination | 📰; §4 step 12 |
| Latency numbers | Shard p99 ~100ms; total longer due to aggregation, perms, highlighting | 📰; §6 |
| CPU math | One query ties up one core for 100ms → 64 cores → ~640 QPS upper bound | 📰; §6 |
| Ingest rate | 120k docs/sec publish rate | 📰; §5.12; §6 |
| Reindex time | 15.5B docs → 36h; delta indexing reduces >50% → 18h | 📰; §5.12; §6 |
| Size wins | Dedup+delta: 115TB → 28TB unique; index 25TB including compressed content; ~quarter original | 📰; §5.12; §6 |
| Sparse grams notes | Trigrams sweet spot but fail at scale; follow masks saturate; sparse grams algorithm | 📰; §5.10 |

## References

- Timothy Clem. *The technology behind GitHub’s new code search.* GitHub Blog (Feb 6, 2023). (Local cached copy used for this note.)
