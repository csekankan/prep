# Lucene: Uber’s Search Platform Version Upgrade — Explained

> **Source:** [Lucene: Uber’s Search Platform Version Upgrade](https://www.uber.com/in/en/blog/lucene-version-upgrade/) · Uber Engineering · September 5, 2024  
> **Related sources used:**  
> - Lucene docs: [Index compatibility (N-1; N-2 read-only expert API)](https://lucene.apache.org/core/9_4_2/changes/Changes.html), [`DirectoryReader.open(..., minSupportedMajorVersion, ...)`](https://lucene.apache.org/core/9_4_2/core/org/apache/lucene/index/DirectoryReader.html), [`IndexUpgrader`](https://lucene.apache.org/core/9_4_2/core/org/apache/lucene/index/IndexUpgrader.html)  
> - Lucene kNN/HNSW APIs: [`KnnVectorField`](https://lucene.apache.org/core/9_0_0/core/org/apache/lucene/document/KnnVectorField.html), [`KnnVectorQuery`](https://lucene.apache.org/core/9_4_2/core/org/apache/lucene/search/KnnVectorQuery.html)  
> **Access notes:** Fully accessible via the source URL above.  
> **Reading time:** ~60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Uber's Search Platform team runs one shared, in-house search engine for the whole company. It powers 30+ internal use cases: matching riders to drivers, finding places on the map in the Uber app, and finding restaurants and dishes in Uber Eats. The engine is built on **Apache Lucene**, the open-source Java library that does the actual indexing and searching.

**The problem.** Since launching in 2019, the platform was stuck on Lucene **7.5.0**, about four years and two major versions old. Teams wanted **semantic search** (searching by meaning rather than exact words), which only arrived in Lucene 9. Uber decided to jump straight from **7.5.0 to 9.4.2** instead of going 7 → 8 → 9, because two separate upgrades would take too long and customers were asking for semantic search.

**Why this was hard.**
1. **Old indexes don't work with new Lucene.** Lucene only stays compatible one major version back. A Lucene 9 program cannot reliably read or write data files (indexes) created by Lucene 7, and Lucene 7 cannot read Lucene 9's. So you can't just swap the library and restart; every index has to be rebuilt in the new format, and the deploy system must never put a new binary next to an old index.
2. **Everything around Lucene also had to upgrade.** Lucene 9 needs Java 11, Spark 2 doesn't run on Java 11 so Spark had to move to 3.0, Spark 3 needs Scala 2.12, and the Flink ingestion jobs had to move to Java 11 too.
3. **Monorepo.** All of Uber's code lives in one giant repository. The upgrade touched 400+ files that weren't compatible with the main code, and Uber's monorepo uses rebasing instead of merging for big changes. Keeping a long-running upgrade branch up to date was a lot of manual work.
4. **Many different query styles.** Each of the 30+ use cases uses Lucene differently, so results and speed had to be checked for every one.

**What they built and did.**
- **Upgraded in phases.** First Java, Scala, Spark and Flink everywhere, then the Lucene library on its own. This kept each change small ("reduced blast radius").
- **Automated branch upkeep.** All Lucene 9 changes lived in a "Lucene 9 branch" with two scheduled jobs (crons). The *rebase cron* kept replaying the branch on top of the latest main code and messaged developers on Slack/email when there were conflicts. The *deploy cron* built the branch and deployed it to search machines receiving copied ("shadowed") production traffic. It ran about **700 times**, and humans had to fix conflicts only about **10%** of the time.
- **Built a validation framework, now reused for other releases.**
  - *Read check:* the routing service (the front door for search requests) copied a sample of real requests and their answers, compressed them, and put them on a queue. A validator replayed each request against a parallel Lucene 9 setup, compared the two answers, published mismatch metrics, and alerted when mismatches passed a threshold.
  - *Write check:* sampled real-time document updates were checked against both index versions.
  - *Noise:* sometimes an update reached one setup before the other, so answers differed for timing reasons only. They added retries, and **95%+ matching** was enough to proceed.
- **Rolled out with blue/green.** They borrowed extra machines, ran the old ("blue") and new ("green") versions side by side, and shifted traffic gradually by percentage through custom routing logic. The least business-critical use cases went first and the most critical last. For every customer they kept a **passive** copy on the old version, kept in sync with live data, for instant fallback. The whole effort took **about 6 months**.

**Results.** CPU usage dropped, so some clusters were shrunk to fewer machines. p95 latency fell by up to **30%**, index size by about **10%**, and index builds got faster. Semantic search became possible.

**Their lessons.** (1) Invest in automation and validation tools; they make future migrations easier too. (2) Upgrade regularly, because jumping two major versions is what made it painful. (3) Keep an active/passive setup for fast rollback. (4) Roll out by tier, least critical first.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Apache Lucene** | Open-source Java library that builds search indexes and runs queries against them. Elasticsearch, OpenSearch and Solr are built on it. |
| **Index (search index)** | The on-disk data structure that makes search fast, like the index at the back of a book: for each word, a list of documents containing it. |
| **Inverted index / postings** | The core Lucene structure: term → list of document IDs (the "postings list"), plus positions and frequencies used for scoring. |
| **Segment** | A Lucene index is split into many small, *immutable* (never edited) mini-indexes called segments. New data creates new segments; old ones are combined later. |
| **Merge / forceMerge** | Background process that combines several segments into one bigger segment, dropping deleted docs. `forceMerge` forces this and rewrites data, which is also how an index gets rewritten into a newer format. |
| **Codec** | The code that decides the exact byte layout of a segment on disk. New major versions change codecs, which is why old indexes become unreadable. |
| **Doc values / stored fields / norms** | Other per-document data inside segments: column-style values for sorting and filtering, the original field values to return, and length factors used in scoring. |
| **Binary compatibility** | Whether code compiled against one library version still runs with another version. |
| **Index compatibility** | Whether a library version can *open and update* indexes written by another version. Lucene supports only N and N-1 (the current major version and the one before). |
| **N-1 / N-2** | Version shorthand: N = current major version (9), N-1 = previous (8), N-2 = two back (7). Lucene 9.4.2 can open N-2 read-only through a special expert API, but cannot write to it. |
| **IndexUpgrader** | A Lucene tool that rewrites every segment of an existing index into the current format using a forced merge. |
| **Reindex / rebuild** | Throwing the old index away and building a new one from the original data (the "source of truth"). Uber's Spark jobs can do this in bulk. |
| **Semantic search** | Finding results by meaning, not exact words; for example "cheap noodles" matching "affordable ramen". Done by comparing embedding vectors. |
| **Embedding / dense vector** | A list of numbers (e.g. 384 or 768 numbers) produced by an ML model so that items with similar meaning get similar numbers. |
| **kNN (k-nearest neighbours)** | "Find the k vectors closest to this query vector." This is the operation behind semantic search. |
| **HNSW** | *Hierarchical Navigable Small World* graph: a layered graph of vectors that lets you find *approximately* nearest neighbours very fast, without comparing against every vector. Added to Lucene in version 9. |
| **ANN (approximate nearest neighbour)** | Trading a little accuracy (sometimes missing the true closest item) for a big speed gain. HNSW is an ANN method. |
| **`KnnVectorField` / `KnnVectorQuery`** | Lucene 9 APIs: one stores a vector in a document, the other searches for the nearest vectors. |
| **Routing service** | Uber's front-door search service. It receives a query, sends it to the right search machines, combines their answers, and balances load. |
| **Search node / shard** | A machine holding part of an index (a *shard*). A query goes to all shards and the partial results are merged. |
| **Read path / write path** | Read path = how a query is answered. Write path = how new or changed data gets into the index. |
| **Ingestion** | Feeding data changes into the index. Uber does this in real time with Flink. |
| **Apache Flink** | Stream-processing framework that continuously processes events (e.g. "restaurant menu changed") and updates the index within seconds. |
| **Apache Spark** | Batch-processing framework that crunches large datasets across many machines. Uber uses it to build full indexes offline. |
| **Scala 2.12** | The programming-language version Spark 3 depends on. Every library compiled for Scala 2.11 had to be rebuilt. |
| **Java Module System (Java 9+)** | Java's way of packaging code into explicit modules. Lucene 9 depends on it, so it can't run on Java 8. |
| **Monorepo / micro-repo** | Monorepo = all of a company's code in one repository. Micro-repo = one repository per service, where pinning different dependency versions per branch is easy. |
| **Rebase vs merge** | Two ways to combine Git branches. A *rebase* replays your commits on top of the latest main code, giving a clean history; a *merge* creates a join commit. Uber's monorepo uses rebase for large diffs. |
| **Long-lived branch** | A branch kept separate from main for weeks or months (here, the Lucene 9 branch). Risky, because it drifts from main unless it is updated constantly. |
| **Cron** | A job that runs on a schedule (e.g. every few hours). |
| **Shadow traffic / production-shadowed traffic** | Copies of real user requests sent to a test system whose answers are compared but never shown to users. |
| **Validator / validation framework** | Uber's tool that replays sampled requests on the new setup and compares answers with production. |
| **Mismatch threshold** | The allowed level of answer differences (Uber: proceed if 95%+ matched) before alerts fire or rollout stops. |
| **QPS** | Queries per second, the request rate. |
| **p95 latency** | The response time that 95% of requests beat. "30% lower p95" means the slow tail got faster. |
| **Blue/green deployment** | Running old (blue) and new (green) versions side by side and moving traffic between them. Rollback = send traffic back to blue. |
| **Active/passive** | The *active* setup serves traffic while a *passive* copy (here on the old version, kept in sync) waits, ready to take over instantly. |
| **Tiered rollout** | Upgrading users in order of business importance: least critical first, most critical last. |
| **Blast radius** | How much breaks if a change goes wrong. Smaller changes mean a smaller blast radius. |
| **Canary** | Sending a small percentage of traffic to the new version first to catch problems early. |
| **Source of truth** | The primary database the index is built from. The index is a derived copy that can always be rebuilt from it. |
| **Mismatch taxonomy** | A classification of differences into expected (timing races, tie-breaking) and unexpected (real bugs). |

## TL;DR (5 bullets max)

- **📄 Why upgrade mattered:** Uber’s search platform sat on Lucene **7.5.0** for ~4 years; Lucene 9+ unlocks **semantic search** (vector kNN via HNSW) and performance improvements.
- **📄 The hard constraint:** Lucene only guarantees index/binary compatibility **one major version ahead** (N and N-1). Jumping from 7→9 means **Lucene 9 can’t safely write Lucene 7 indexes** → rollout must avoid “old index + new binary” mismatches.
- **📄 Uber’s strategy:** decouple upgrades (Java/Scala/Spark/Flink first), then do Lucene upgrade in a **long-lived branch** with an **auto-rebase + auto-deploy** pipeline.
- **📄 Safety mechanism:** build a generic **validation framework** using **production-shadowed traffic**—sample real requests/responses, replay against Lucene 9 stack in parallel, compare outputs, alert on mismatches; accept ~95%+ match with retries to account for real-time updates.
- **📄 Rollout pattern:** use **blue/green capacity** and **tiered rollout** across 30+ use cases, keeping an **active/passive** fallback (old version kept warm) for fast mitigation.

## 1. Prerequisites — concepts you need first

- **Lucene index = segments**
  - **🧠 Engineering knowledge:** A Lucene index is composed of immutable **segments**. Updates create new segments; background merges rewrite them. Segment immutability is why Lucene can be fast and concurrent.

- **Codecs and index file formats**
  - **🧠:** A “codec” defines how postings, doc values, stored fields, norms, vectors, etc. are encoded on disk. When codecs change across major versions, the **on-disk format** changes.

- **Binary compatibility vs index compatibility**
  - **🧠:** “Binary compatibility” is about whether your code can link/run with a library version; “index compatibility” is about whether the library can **read/write existing on-disk indexes**.

- **Shadow traffic**
  - **🧠:** Duplicate a slice of real production requests to a “shadow” stack, compare results, and do not serve shadow outputs to users. Used to validate correctness/perf with real workloads.

- **Blue/green rollout**
  - **🧠:** Keep two complete stacks (“blue” old, “green” new). Gradually shift traffic percentage; instant rollback means routing back to blue.

## 2. The problem

- **📄 From the source:** Uber’s in-house search engine is built on Lucene, used across 30+ internal use cases (rider/driver matching, geo search, Uber Eats discovery, etc.). It ran on Lucene **7.5.0** since 2019.

- **📄 Why upgrading was difficult**
  - Lucene 9 introduces semantic search via HNSW vectors.
  - But Lucene compatibility policy makes large jumps risky: index formats and dependent stack versions (Java, Spark, Scala, Flink) also needed upgrades.
  - Uber uses a **monorepo**, making dependency/version branching and large diffs operationally complex.

## 3. The solution at a glance

**📄 From the source:** Uber’s search platform has:
- Serving layer (read): routing service + search nodes
- Ingestion layer (write): Flink updates indices in real time
- Offline processing: Spark builds/rebuilds indices

```mermaid
flowchart LR
  subgraph Read["Serving layer (read path)"]
    Route["Routing service (LB + aggregation)"]
    Search["Search service nodes (Lucene shards)"]
  end

  subgraph Write["Ingestion layer (write path)"]
    Flink["Flink ingestion jobs (real-time updates)"]
  end

  subgraph Offline["Offline processing"]
    Spark["Spark jobs (bulk build/rebuild)"]
  end

  Clients["Clients / product services"] --> Route --> Search
  Flink --> Search
  Spark --> Search
```

**One-paragraph intuition:** Upgrading Lucene at platform scale isn’t “just bump a dependency.” It’s a cross-stack migration with strict compatibility constraints. Uber minimized risk by (1) upgrading the dependent runtime stack first, (2) isolating Lucene 9 changes in a maintained branch, (3) continuously validating branch sanity with shadow traffic, and (4) rolling out with blue/green + tiering + fast fallback.

## 4. How it works — step by step

### Running example: query validation during the upgrade

We’ll trace one representative search request:

- Query: `"ramen near me"`
- Inputs: user location, filters (open now), ranking signals
- Output: list of restaurant documents with scores

During the upgrade, Uber wants:
- Lucene 7 (production) and Lucene 9 (shadow) to produce **functionally equivalent** results for the same request pattern (within expected tolerances), and
- No latency regressions.

### Step-by-step validation flow (read path)

**📄 From the source (paraphrased):**

1. Routing service receives production request; it aggregates shard responses.
2. Routing service samples some requests + responses, compresses them, pushes to a queue.
3. Validator consumes sampled requests and replays them to the parallel Lucene 9 stack.
4. Compare Lucene 7 production response vs Lucene 9 response; emit metrics; alert if mismatch threshold breached.
5. For discrepancies caused by real-time updates racing between stacks, retry matching; accept ~95%+ match for rollout confidence.

```mermaid
sequenceDiagram
  autonumber
  participant U as User/Product
  participant R as Routing service (prod)
  participant S7 as Search nodes "Lucene 7 (prod)"
  participant Q as Queue (samples)
  participant V as Validator
  participant S9 as Search nodes "Lucene 9 (shadow)"

  U->>R: Search request "ramen near me"
  R->>S7: Fan out to shards
  S7-->>R: Shard results
  R-->>U: Aggregated response (prod)
  R->>Q: Sample request + prod response (compressed)
  V->>Q: Consume sample
  V->>S9: Replay same request to Lucene 9 stack
  S9-->>V: Shadow response
  V-->>V: Compare responses, emit metrics/alerts
```

## 5. Deep dive — internals

### 5.1 Lucene index compatibility: why 7 → 9 is non-trivial

**📄 From the source:** Lucene only guarantees compatibility one version ahead for both binary and index formats; Lucene 7 indexes are incompatible with Lucene 9, and vice versa.

**📄 From Lucene docs:** Lucene’s backwards compatibility policy is effectively “N and N-1” for normal read/write. Lucene 9.4.2 also added an expert API that can open N-2 indexes read-only, but not write them. ([Lucene 9.4.2 changes](https://lucene.apache.org/core/9_4_2/changes/Changes.html), [`DirectoryReader` expert open](https://lucene.apache.org/core/9_4_2/core/org/apache/lucene/index/DirectoryReader.html))

**🧠 What this means operationally**
- If your search nodes upgrade to Lucene 9 but your index segments are still in Lucene 7 format, you can get hard failures:
  - reader refuses to open
  - writer refuses to update
- Therefore you need one of:
  - rebuild/reindex (produce new Lucene 9 indexes), or
  - carefully staged “upgrade 7→8→9” where each step upgrades segment formats (still expensive)

### 5.2 Segments, merges, and “index upgrade”

**🧠 Engineering knowledge:** Lucene segment formats change at major versions; “upgrading” an index typically means rewriting segments in the newer format. That rewriting can be done by:
- full reindex from source of truth (often preferred, if feasible), or
- running an upgrader / force-merge to rewrite segments.

**📄 From Lucene docs:** `IndexUpgrader` upgrades all segments to the current format by triggering a forceMerge via `IndexWriter` and an upgrade merge policy. It keeps only the last commit unless configured otherwise. ([IndexUpgrader docs](https://lucene.apache.org/core/9_4_2/core/org/apache/lucene/index/IndexUpgrader.html))

**🧠 Connection to Uber’s platform**
- Uber has an offline build pipeline (Spark) that can rebuild indices in bulk (**📄**), which is typically the cleanest way to “upgrade index formats” without relying on in-place segment rewriting on serving nodes.

### 5.3 Dependency chain: why Java/Spark/Scala/Flink upgrades were first

**📄 From the source:** Lucene 9 requires Java 11 (module system), Spark 2 is not compatible with Java 11 so they upgraded Spark to 3.0, which requires Scala 2.12; Flink ingestion also moved to Java 11. They did these first to reduce blast radius, then upgraded Lucene.

**🧠 Pattern:** decouple a risky migration into phases:
- Phase A: runtime/platform upgrades (Java, build tools, frameworks)
- Phase B: core library upgrade (Lucene), after everything can run it

### 5.4 Monorepo mechanics: long-lived upgrade branch + auto-rebase pipeline

**📄 From the source:** Uber:
- kept all upgrade changes in a “Lucene 9 branch”
- used Git rebase workflows (merging large diffs is hard in monorepo)
- built automation with two crons:
  - rebase cron: rebase the Lucene 9 branch on main, notify on conflicts
  - deploy cron: periodically build and deploy from the rebased branch to shadowed instances
- ran the automation ~700 times; only ~10% needed manual conflict resolution

**🧠 Why this matters**
- Without automation, engineers spend weeks on “rebasing + fixing drift.”
- The auto-deploy cron ensures your shadow validation always tests “Lucene 9 changes + latest main changes,” preventing a surprise integration cliff at the end.

### 5.5 Validation framework: why 100% match is unrealistic

**📄 From the source:** Sometimes production documents reflect real-time updates while the parallel stack is processing (or vice versa), causing discrepancies. They implemented retries and accepted ~95%+ match as sufficient.

**🧠 Engineering knowledge:** With asynchronous ingestion and distributed systems:
- “same request” at time \(t\) may see different index states across stacks
- background merges can change ranking edge cases
- floating-point changes and scoring differences can alter tie-breaking

So you need:
- a **mismatch taxonomy** (expected vs unexpected)
- a retry window to reduce false mismatches
- threshold-based gating for rollout

### 5.6 Semantic search (HNSW) as a motivator: what Lucene 9 adds

**📄 From the source:** Lucene 9+ introduces semantic search with HNSW graphs.

**📄 From Lucene docs:** You index dense vectors using `KnnVectorField`, and query with `KnnVectorQuery`. ([KnnVectorField](https://lucene.apache.org/core/9_0_0/core/org/apache/lucene/document/KnnVectorField.html), [KnnVectorQuery](https://lucene.apache.org/core/9_4_2/core/org/apache/lucene/search/KnnVectorQuery.html))

**🧠 Intuition**
- Each document can have an embedding vector (e.g., restaurant description embedding).
- kNN search finds nearest vectors to a query vector.
- HNSW is an approximate nearest neighbor graph, trading perfect recall for speed.

## 6. Scaling & performance math

### 6.1 Shadow traffic overhead

Let:
- \(Q\) = production query QPS
- \(p\) = sampling rate for validation
- \(C\) = average CPU cost per query on search nodes

Shadow validation adds roughly:
\[
Q \times p \times C
\]
additional compute on the shadow stack (plus validator overhead).

**💭 Assumption / hypothetical:** If \(Q=10{,}000\) QPS and \(p=1\%\), then you replay ~100 QPS into the shadow stack. That’s often enough to catch correctness regressions across diverse query patterns without mirroring full load.

### 6.2 Why CPU wins matter

**📄 From the source:** Uber observed CPU utilization reduction, allowing them to scale down clusters for some customers; they also saw up to ~30% reduction in p95 latency, ~10% index size reduction, and faster index builds.

**🧠 Interpretation (non-Uber-specific):**
- Search is commonly CPU-bound due to scoring, intersections, and candidate ranking.
- Improvements can come from better codecs, faster collectors, better vector implementations, and JDK improvements—hence the importance of keeping versions current.

## 7. Design decisions & alternatives

### 7.1 Jump 7 → 9 vs one major at a time

**📄 From the source:** Uber initially considered upgrading one major at a time but chose a direct jump due to effort and urgency for semantic search support.

**🧠 Tradeoff table**

| Strategy | Pros | Cons |
|---|---|---|
| One major at a time (7→8→9) | Smaller deltas; potentially fewer unknowns per step | Still long; operationally heavy; delays feature unlock |
| Direct jump (7→9) (**📄 Uber**) | Faster path to needed features; one “big migration” | Bigger compatibility cliff; requires stronger validation and rollout discipline |

### 7.2 Reindex vs segment upgrade

| Approach | Pros | Cons |
|---|---|---|
| Full reindex (offline rebuild) | Cleanest; lets you change analyzers/schema; avoids mixed segments | Requires source of truth + batch infra + time |
| In-place segment upgrade (forceMerge / IndexUpgrader) | Can be simpler for small indexes | Heavy IO; keeps only last commit by default; can reorder docs; tricky at scale (**📄 Lucene docs**) |

Uber’s architecture includes Spark offline rebuild jobs (**📄**), which strongly suggests full rebuild is a first-class tool in their platform.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Binary/index mismatch (Lucene 9 reading Lucene 7 index) | Startup failures; index open exceptions | Outage for that shard/use case | Roll back binary; rebuild indices | Strict rollout gating; blue/green; rebuild pipelines |
| Functional regression (ranking/filters) | Validator mismatch metrics (**📄**) | Incorrect search results | Roll back; fix; redeploy | Shadow traffic + thresholds; tiered rollout |
| Latency regression | p95/p99 metrics; CPU saturation | SLO violation | Shift traffic back to old stack | Canary + percent rollout |
| Real-time update races cause mismatches | Validator retry stats (**📄**) | False alarms | Retry window; mismatch taxonomy | Design validators to be index-state aware |
| Branch drift in monorepo | Rebase conflicts | Slowdown / merge risk | Manual conflict fix | Auto-rebase + sanity build automation (**📄**) |

## 9. Critical evaluation

- **Strengths**
  - **📄** Treated the upgrade as a platform migration (not a dependency bump).
  - **📄** Continuous rebasing + shadow deploys reduce end-game integration risk.
  - **📄** Validation framework is generic and reusable for future migrations.

- **Risks / hidden assumptions**
  - **🧠** A 95% match threshold needs careful governance: “Which 5% mismatches are okay?” Otherwise you can ship subtle correctness regressions.
  - **🧠** Shadow traffic must represent real query diversity; biased sampling can miss rare but critical queries.
  - **🧠** Extra capacity for blue/green is a cost; you need planning and budgeting.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Tell it as a migration narrative with constraints:

- Context: “Search platform unified 30+ use cases; stuck on Lucene 7.5.0; needed semantic search + perf wins.”
- Hard constraint: “Lucene index compatibility N-1; 7→9 is incompatible; dependent stack required Java 11.”
- Plan: “Upgrade runtime stack first; isolate Lucene changes in a maintained branch; automate rebases + shadow deploy; validate with production-shadowed traffic; rollout with blue/green and tiering; keep active/passive fallback.”
- Success metrics: “mismatch rates, latency/CPU, index size, build time, incident rate.”

### Follow-up questions with model answers

- **Q: Why can’t you just upgrade Lucene jars and restart?**  
  **A:** Because Lucene’s on-disk index format changes across major versions and compatibility is limited (typically N and N-1). Upgrading binaries without upgrading indexes can prevent the index from being opened or written.

- **Q: What’s the value of shadow traffic vs unit tests?**  
  **A:** Shadow traffic validates real query distributions, real data, and real production edge cases (filters, analyzers, scoring, latency) that unit tests rarely capture at scale.

- **Q: Why maintain a long-lived upgrade branch in monorepo?**  
  **A:** It lets you isolate incompatible changes while still pulling in mainline changes continuously; automation makes the branch stay “mergeable” and always testable.

### Common mistakes

- Ignoring index compatibility and shipping “new binary + old index.”
- Running shadow validation but not building a mismatch taxonomy (expected vs unexpected).
- Doing the upgrade as a “big bang” without blue/green or tiering.

## 11. Key insights & reusable patterns

- **Upgrades need production validation**: build a reusable shadow framework.
- **Automate branch maintenance** in monorepos for long migrations.
- **Decouple migrations into phases** to reduce blast radius.
- **Always keep a fast rollback path** (blue/green; active/passive).

## 12. Common misconceptions

- “Index compatibility is the same as binary compatibility.”  
  **🧠** You can compile and run code, yet still fail to open on-disk indexes.

- “100% response match is required.”  
  **🧠** In distributed systems with concurrent updates, exact match may be impossible; but you must explicitly define what mismatches are acceptable and why.

## 13. Revision cheat sheet

- **Components:** routing service (gateway/aggregation), search nodes (Lucene shards), Flink ingestion (real-time), Spark offline builds.
- **Constraint:** Lucene major version index compatibility is limited (N-1 typical).
- **Uber approach:** phased stack upgrade → Lucene branch + auto-rebase/deploy → shadow validation → blue/green + tiered rollout.
- **Validation:** sample requests/responses, replay to shadow, compare, retry to reduce race-induced mismatches, gate rollout on metrics.

## 14. Self-test questions

Q1: Why is Lucene major-version upgrade risky for a serving system?
<details><summary>Answer</summary>
Because on-disk index formats and codecs can change; Lucene typically only guarantees compatibility one major version back for normal read/write. A serving system must ensure upgraded binaries can read/write the indexes they will encounter.
</details>

Q2: What does a shadow validation framework catch that unit tests often miss?
<details><summary>Answer</summary>
Real production query diversity, data-dependent scoring quirks, rare filters, performance regressions under realistic conditions, and cross-component integration issues (routing, ingestion, offline builds).
</details>

Q3: Why did Uber decouple Java/Spark/Flink upgrades from Lucene upgrade?
<details><summary>Answer</summary>
Lucene 9 required Java 11 and forced upgrades in dependent tooling (Spark/Scala, Flink). Doing these first reduced the blast radius of the Lucene-specific upgrade and made the final dependency bump more contained.
</details>

## References

- Uber Engineering: [Lucene: Uber’s Search Platform Version Upgrade](https://www.uber.com/in/en/blog/lucene-version-upgrade/)  
- Lucene docs:
  - [Lucene 9.4.2 Changes (compatibility notes)](https://lucene.apache.org/core/9_4_2/changes/Changes.html)
  - [`DirectoryReader` expert open API](https://lucene.apache.org/core/9_4_2/core/org/apache/lucene/index/DirectoryReader.html)
  - [`IndexUpgrader`](https://lucene.apache.org/core/9_4_2/core/org/apache/lucene/index/IndexUpgrader.html)
  - [`KnnVectorField`](https://lucene.apache.org/core/9_0_0/core/org/apache/lucene/document/KnnVectorField.html)
  - [`KnnVectorQuery`](https://lucene.apache.org/core/9_4_2/core/org/apache/lucene/search/KnnVectorQuery.html)

