# Leverage graph technology for real-time Fraud Detection and Prevention — Explained

> **Source:** [Leverage graph technology for real-time Fraud Detection and Prevention](https://medium.com/booking-com-development/leverage-graph-technology-for-real-time-fraud-detection-and-prevention-438336076ea5) · Booking.com · 2024-07-10
> **Concept:** 12-payments-fraud-and-security
> **Related sources used:** none
> **Access notes:** Full text was read from a locally cached Freedium mirror (`freedium-mirror.cfd`) of the Medium post (the first line of the cached file contains the mirror URL). The original Medium page was not fetched in this run. Images were not captured in the cache, so all figures are recreated below from the article’s text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Booking.com’s Trust & Safety work spans many threats: payment fraud, fake hotels and reviews, and abuse of marketing campaigns. Fraud is hard because adversaries adapt quickly, so defenses must be agile and incorporate newly observed information fast.

📄 From the source: They already use multiple approaches: machine learning models, manual investigations by fraud domain experts, and heuristic rules.

📄 From the source: A key insight is that fraud attacks are often **interconnected**. Many “things” involved in an attack—accounts, cards, emails, and requests—are linked. Example: an email address previously used in fraud is useful context for scoring a new request.

📄 From the source: Graphs are a natural way to represent this link data. Booking.com invested in a **graph technology service** that provides **real-time link information** for fraud detection and prevention.

📄 From the source: They build a graph from historical events such as reservation requests:
- **Nodes** represent identifiers involved in transactions (e.g., account number, credit card details).
- **Edges** connect identifiers that have been observed together in the same request in the past.
- This is stored in a **graph database**.

📄 From the source: At scoring time, they query the graph database to build a **local graph** centered around the identifier(s) from the incoming request. That local neighborhood can reveal suspicious patterns that are hard to see from the current request alone.

📄 From the source: The article illustrates how the graph evolves with a small example over time.

📄 From the source: **Time step 1** — a reservation request arrives with `account 1` and `credit card 1`.
- Create nodes for `account 1` and `credit card 1`.
- Create an edge between them.

Recreated Figure 1 (time step 1):

```mermaid
flowchart LR
  A1["account 1"] --- CC1["credit card 1"]
```

📄 From the source: **Time step 2** — a new reservation request arrives for `account 1` but now with `credit card 2`.
- Add a node for `credit card 2`.
- Add edge (`account 1` ↔ `credit card 2`).

Recreated Figure 2 (time step 2):

```mermaid
flowchart LR
  A1["account 1"] --- CC1["credit card 1"]
  A1 --- CC2["credit card 2"]
```

📄 From the source: **Time step 3** — a request arrives for `account 2` with `credit card 2`.
- Add node `account 2`.
- Add edge (`account 2` ↔ `credit card 2`).

Recreated Figure 3 (time step 3):

```mermaid
flowchart LR
  A1["account 1"] --- CC1["credit card 1"]
  A1 --- CC2["credit card 2"]
  A2["account 2"] --- CC2
```

📄 From the source: **Time step 4** — they get a notice from the issuing bank that `credit card 1` was used fraudulently.
- Add a node indicating fraudulent status.

The article describes this as “a node that indicates the fraudulent status”. A concrete way to model that is a special “fraud notice” node linked to the identifier it marks.

Recreated Figure 4 (time step 4):

```mermaid
flowchart LR
  A1["account 1"] --- CC1["credit card 1"]
  A1 --- CC2["credit card 2"]
  A2["account 2"] --- CC2
  CC1 --- F1["fraud notice (card 1)"]
```

📄 From the source: **Time step 5** — a request arrives for `account 2` with `credit card 3`, and they need a fraud risk estimate.
- Add node `credit card 3` and edge (`account 2` ↔ `credit card 3`).
- Even if the request entities are not directly flagged as fraud, they might be a few links away from known fraud, which can indicate participation in a broader scheme (or not).
- The point: the graph service surfaces this linkage **in real time**; without graph building, this information is hard to surface.

Recreated Figure 5 (time step 5):

```mermaid
flowchart LR
  A1["account 1"] --- CC1["credit card 1"]
  A1 --- CC2["credit card 2"]
  A2["account 2"] --- CC2
  A2 --- CC3["credit card 3"]
  CC1 --- F1["fraud notice (card 1)"]
```

📄 From the source: They also show two real examples produced by the graph service:
- A small graph where the central identifier (green star) connects to only a couple identifiers which are otherwise isolated.
- A large and deep graph where the central identifier connects to many identifiers.

📄 From the source: In that anecdote, the small graph was later non-fraudulent; the large deep graph was fraudulent. Conclusion: **graph shape and size** can contribute signal for fraud risk estimation.

Recreated Figure 6 (conceptual “small vs large neighborhood”):

```mermaid
flowchart LR
  subgraph Small["Example A: small neighborhood (later: non-fraudulent)"]
    S0["central id ★"] --- S1["id"]
    S0 --- S2["id"]
  end

  subgraph Large["Example B: large, deep neighborhood (later: fraudulent)"]
    L0["central id ★"] --- L1["id"]
    L0 --- L2["id"]
    L0 --- L3["id"]
    L1 --- L4["id"]
    L1 --- L5["id"]
    L2 --- L6["id"]
    L3 --- L7["id"]
    L5 --- L8["id"]
    L6 --- L9["id"]
  end
```

📄 From the source: To use graphs in fraud systems, they need to represent/quantify graph structure as information a model or rules can consume. One straightforward approach is to compute **graph features** (descriptive numeric values).

📄 From the source: They give simple examples of features:
- Node-type counts (e.g., how many accounts, cards, fraud notices).
- `hops_to_fraud`: the shortest distance (“fewest edges”) from the request’s central node to a nearby fraud notice node (if any).

📄 From the source: For the Figure 5 fictitious graph, counts would be:
- `count_accounts = 2`
- `count_cards = 3`
- `count_fraud = 1`

📄 From the source: For that same graph, `hops_to_fraud` from the request nodes would be `hops_to_fraud = 4`.

📄 From the source: More advanced graph features can capture more nuanced properties and therefore more advanced fraud behaviors (they don’t enumerate them in the post).

📄 From the source: The relationship between feature values and fraud risk is typically learned by a machine learning model or defined by a fraud expert. The graph service itself focuses on producing the graph / features, not on the risk model logic.

📄 From the source: For real-time screening, they must generate graphs synchronously during request processing. That implies a **low-latency** requirement, even though the graph is built from “a very large database of historically observed identifiers”.

📄 From the source: With optimizations and database indexing, they achieved **p99 response time of 300 ms** for graph generation + feature computation.

📄 From the source: Their serving architecture has:
- Fraud Detection Service (needs a fraud prediction while processing a request).
- Graph Service (builds neighborhood graph + computes graph features).
- JanusGraph (graph DB engine) with a Cassandra backend (stores the graph).

📄 From the source: At request time:
- Fraud Detection Service calls Graph Service with request identifiers.
- Graph Service writes request identifiers and their edges into the graph DB (if missing).
- Graph Service runs a breadth-first search (BFS) in JanusGraph to fetch connected identifiers around the request.
- Graph Service computes features from that neighborhood graph and returns them.
- Fraud Detection Service uses those features in risk estimation (ML model and/or expert rules).

📄 From the source: They conclude that graph technology is relevant for fraud detection, can surface hard-to-represent information, and their real-time graph service has provided valuable graph information to models and fraud experts “for years” to maintain platform trust.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Graph | A set of nodes (things) and edges (links) used to represent who/what has been observed together. |
| Node (vertex) | An entity in the graph, here typically a transaction identifier (e.g., an account or a card). |
| Edge | A relationship between two identifiers that were previously observed together in the same request. |
| Identifier | A value that identifies an actor/attribute in a transaction (account number, credit card, email, etc.). |
| Local graph / neighborhood | The subgraph fetched around an incoming request’s identifier(s), rather than the entire historical graph. |
| Graph database | A database optimized for storing and traversing node/edge relationships (vs. joining relational tables). |
| JanusGraph | An open-source graph database engine that supports graph traversals while using a separate storage backend. |
| Cassandra backend | Apache Cassandra as the storage layer underneath JanusGraph, storing the persisted graph data. |
| Breadth-first search (BFS) | A traversal that expands neighbors level-by-level, useful for “within N hops” neighborhoods. |
| Hop | One edge traversal in a graph. “4 hops away” means four edges on the shortest path. |
| Shortest path | The minimum-hop path between two nodes; `hops_to_fraud` uses this idea. |
| Fraud notice node | A node representing a signal that an identifier (e.g., a card) was used fraudulently (as reported by an issuer). |
| Issuing bank notice | External feedback from the card issuer that a card was used fraudulently. |
| Graph feature | A numeric descriptor computed from the neighborhood graph (counts, distances, shape metrics). |
| Feature engineering | Choosing and computing features from raw data so a model/rule system can use them. |
| Risk estimation / scoring | Producing a fraud risk prediction during request processing (synchronous decision point). |
| Synchronous screening | Fraud checks happen inline on the request path, so latency directly impacts the user flow. |
| p99 latency | The 99th percentile response time. “p99 = 300 ms” means 99% of calls are ≤ 300 ms. |
| Indexing (graph/DB) | Data structures that speed up lookups/traversals (e.g., finding neighbors quickly). |
| Connected component | A set of identifiers that are reachable from each other via edges; fraud rings often form larger components. |
| Degree | The number of edges connected to a node. High-degree identifiers can cause traversal blow-ups. |
| Branching factor | Average number of neighbors expanded per node during BFS; drives traversal cost. |
| Upsert | Insert-if-missing / update-if-present behavior; needed when writing nodes/edges on the request path. |
| Idempotency | Ensuring retries don’t create duplicate edges/nodes or inconsistent feature outputs. |
| Hot key / hot partition | A skewed identifier (high traffic or high degree) that overloads a shard/partition in storage. |

## TL;DR (5 bullets max)

- **Graphs help fraud because fraud is connected**: links between accounts/cards/etc. surface context you can’t see in a single request.
- **Booking.com’s Graph Service builds a request-centered neighborhood** in a graph DB and returns **graph features** (counts, `hops_to_fraud`, etc.).
- **They use JanusGraph + Cassandra** to store historical identifiers/edges and run **BFS traversals** at request time.
- **Latency is the product constraint**: fraud screening is synchronous; they report **p99 = 300 ms** with optimizations/indexing.
- **Graph “shape” is signal**: small shallow neighborhoods often look benign; large deep neighborhoods can indicate coordinated fraud.

## 1. Prerequisites — concepts you need first

### 1.1 Graphs as “link memory” for fraud

**What it is:** A graph stores entities as nodes and observed relationships as edges. For fraud, the key idea is: “if two identifiers ever appeared together, connect them”.

**Why it matters here:** A new request might not be flagged, but its identifiers may be near known-bad identifiers (few hops away), or may belong to a dense component shaped like a fraud ring.

**How it works (tiny example):** If requests are pairs `(account, card)`, you get a bipartite graph:

```mermaid
flowchart LR
  A["account 2"] --- C2["card 2"]
  A --- C3["card 3"]
```

Now if later `card 2` is linked to a fraud notice, `account 2` becomes “close” to fraud even if it never had a direct fraud label.

### 1.2 BFS, hops, and `hops_to_fraud`

**What it is:** Breadth-first search expands a graph in waves: first all 1-hop neighbors, then all 2-hop neighbors, etc. The first time you encounter a target node, you’ve found a shortest path in terms of hop count.

**Why it matters here:** The graph service uses a BFS traversal to fetch a neighborhood graph, and a shortest-path distance to compute `hops_to_fraud`.

**How it works (tiny worked example):** From `account 2` in Figure 5, a shortest path to the fraud notice is:

`account 2 → card 2 → account 1 → card 1 → fraud notice`

That’s 4 edges, so `hops_to_fraud = 4`.

### 1.3 Percentiles (p99) and why “tails” matter in synchronous fraud

**What it is:** p99 is a tail-latency metric: the response time threshold that 99% of requests complete under.

**Why it matters here:** Fraud checks run inline during request processing. A few “slow” traversals can degrade user experience and operational stability (timeouts, retries, load spikes).

**How it works (tiny worked example):** If you process 10,000 graph lookups and p99 is 300 ms, then the slowest 100 lookups can still be > 300 ms. You must design for the tail, not just the median.

### 1.4 Feature engineering: turning graph structure into numbers

**What it is:** Feature engineering produces numeric summaries a model or rule engine can use.

**Why it matters here:** The fraud model can’t directly “consume” a raw graph easily in a typical tabular scoring pipeline; graph features are a bridge.

**How it works (tiny example):** From Figure 5 you can compute:
- `count_accounts = 2`, `count_cards = 3`, `count_fraud = 1`
- `hops_to_fraud = 4`

These become inputs to the downstream fraud prediction step.

### 1.5 Graph databases: adjacency-first storage for fast traversals

**What it is:** Graph DBs optimize for “given node X, fetch neighbors quickly”, which is the core operation for BFS.

**Why it matters here:** The whole system depends on fetching neighborhoods quickly from a very large historical dataset.

**How it works (tiny example):** An adjacency-list view stores for each node ID: a list of connected neighbor IDs. BFS repeatedly reads adjacency lists.

### 1.6 JanusGraph + Cassandra: separating graph engine from storage

**What it is:** JanusGraph is a graph layer that supports traversals and indexing, while Cassandra stores the underlying data.

**Why it matters here:** The article states they use JanusGraph “in combination with a Cassandra backend”, so operational behavior (latency, partitions, hotspots) depends on both.

**How it works (tiny example):** A traversal is conceptually:
1. JanusGraph receives “neighbors of node X”.
2. It reads neighbor lists from Cassandra partitions.
3. It returns neighbors to the traversal engine, which decides what to expand next.

## 2. The problem

📄 From the source: Fraud is adaptive and interconnected. If defenses can’t quickly incorporate newly learned connections (e.g., “this card was fraudulent”), they miss emerging patterns.

📄 From the source: The key requirement is **real-time** fraud screening: for every incoming reservation request, the system must:
- **Find relevant historical link context** (who/what this request is connected to).
- **Return that context fast enough** to be used synchronously during request processing.

📄 From the source: The challenge is that the relevant historical context lives in “a very large database of historically observed identifiers”. Traversing that data while keeping latency low is hard.

🧠 Engineering knowledge: There are two tensions to reconcile:
- **Coverage vs latency**: deeper/wider traversals find more context but can explode in cost.
- **Freshness vs stability**: writing edges during the request path increases write load and tail latency, but improves freshness.

## 3. The solution at a glance

📄 From the source: The solution is a **Graph Service** that stores identifier links in a graph database and returns computed graph features at scoring time.

High-level architecture (recreated from the article’s system description):

```mermaid
flowchart LR
  R["Reservation request"] --> FDS["Fraud Detection Service"]
  FDS -->|"needs fraud prediction"| FDS
  FDS -->|"graph features request (identifiers)"| GS["Graph Service"]
  GS -->|"upsert nodes/edges"| JG["JanusGraph (graph engine)"]
  JG -->|"persist/read graph"| CAS["Cassandra (storage backend)"]
  GS -->|"BFS neighborhood + feature computation"| JG
  GS -->|"graph features response"| FDS
```

One-paragraph explanation:

📄 From the source: When a request arrives, the Fraud Detection Service asks the Graph Service for graph-derived signals. The Graph Service first records the request’s identifiers and their linkage in JanusGraph (backed by Cassandra), then runs a BFS traversal to fetch the connected neighborhood and computes graph features (counts, `hops_to_fraud`, etc.). It returns those features to the Fraud Detection Service, which uses them as inputs to a model or expert rules.

## 4. How it works — step by step

We’ll trace the same running example as the blog: accounts and cards, plus a fraud notice signal on one card.

### 4.1 Running example: 5 time steps of requests + a fraud notice

We model each reservation request as a pair `(account_id, card_id)`:

1. `t1`: (`account 1`, `card 1`)
2. `t2`: (`account 1`, `card 2`)
3. `t3`: (`account 2`, `card 2`)
4. `t4`: external signal: `card 1` is fraudulent (issuing bank notice)
5. `t5`: (`account 2`, `card 3`) — this is the request we need to score

At `t5`, the graph service should reveal that `account 2` is only a few hops away from known fraud (through shared `card 2` and shared `account 1`).

### 4.2 Numbered request flow (what happens on the live request path)

📄 From the source:

1. **Fraud Detection Service receives a reservation request** and must compute a fraud prediction synchronously.
2. It calls **Graph Service** with the identifiers from the request (at least `account 2` and `card 3`; in real life this can include many identifiers).
3. **Graph Service upserts nodes** for each identifier into the graph DB if they don’t exist.
4. **Graph Service upserts edges** connecting identifiers that co-occur in the request (e.g., connect `account 2` ↔ `card 3`).
5. **Graph Service runs BFS** in JanusGraph to fetch connected identifiers around the request identifiers.
6. **Graph Service computes graph features** from the fetched neighborhood (counts, `hops_to_fraud`, etc.).
7. **Graph Service returns features** to Fraud Detection Service.
8. **Fraud Detection Service uses features** (plus other signals) to score fraud risk (ML model and/or expert rules) and continues the request flow.

🧠 Engineering knowledge: Step (3)–(5) must be carefully bounded (depth/width caps, timeouts) to protect tail latency.

### 4.3 Sequence diagram (synchronous scoring path)

```mermaid
sequenceDiagram
  participant Client as Client
  participant FDS as FraudDetectionService
  participant GS as GraphService
  participant JG as JanusGraph
  participant CAS as Cassandra

  Client->>FDS: Reservation request (account_id, card_id, ...)
  FDS->>GS: GetGraphFeatures(identifiers)
  GS->>JG: UpsertVerticesEdges(identifiers, cooccurrence_edges)
  JG->>CAS: Write graph mutations
  GS->>JG: BFSNeighborhood(roots, depth_limit, budget)
  JG->>CAS: Read adjacency and properties
  GS->>GS: ComputeFeatures(neighborhood)
  GS->>FDS: Graph features (counts, hops_to_fraud, ...)
  FDS->>FDS: Predict fraud risk (model/rules)
  FDS->>Client: Continue request (allow/step-up/deny)
```

## 5. Deep dive — internals

### 5.1 Modeling identifiers and co-occurrence edges

In simple terms: every time two identifiers appear in the same request, you connect them so future requests can “inherit context” through those links.

Recreated schema sketch (bipartite accounts↔cards; generalizes to many identifier types):

```mermaid
flowchart TD
  subgraph Identifiers
    ACC["Account(id)"]
    CARD["Card(id)"]
    FRAUD["FraudNotice(id, type, ts)"]
  end
  ACC ---|"used_with"| CARD
  CARD ---|"flagged_by"| FRAUD
```

🧠 Engineering knowledge: In production you usually have multiple identifier types (account, card, email, phone, device fingerprint, IP subnet, address, hotel partner id, etc.). Graph models commonly use:
- A “typed” node label (or a property) to distinguish types.
- Edges representing co-occurrence and external signals (chargebacks, confirmed fraud, manual decisions).

💭 Assumption / hypothetical: To avoid exploding the graph, you may choose to:
- Only add edges between certain pairs (e.g., account↔card, account↔email), not “every pair of identifiers in a request”.
- Use time windows or TTLs for some edge types (e.g., IP links decay).

### 5.2 Upserts on the request path (freshness vs tail latency)

In simple terms: before you traverse, you first make sure the current request’s identifiers and relationships are recorded in the graph.

📄 From the source: The Graph Service’s first step is to insert nodes for request identifiers if missing and add an edge between them if missing.

🧠 Engineering knowledge: Doing writes inline creates common engineering concerns:
- **Idempotency**: if Fraud Detection retries the call, upserts must not create duplicates.
- **Concurrency**: two requests might add the same vertex/edge at the same time.
- **Consistency**: reads immediately after writes may or may not see the latest updates depending on storage consistency settings.

Worked example (idempotent upsert under retry):

| Item being written | Natural idempotency key | What “correct” looks like after 2 identical calls |
|---|---|---|
| Vertex for an identifier | `(type, value)` e.g. `(card, "cc_123")` | Exactly 1 vertex exists |
| Co-occurrence edge | `(edge_type, endpointA, endpointB)` normalized | Exactly 1 edge exists, not 2 parallel duplicates |
| Fraud notice edge | `(edge_type, card_id, notice_id)` | Notice linkage exists once; repeated notice doesn’t multiply edges |

💭 Assumption / hypothetical: A typical idempotent edge upsert uses a deterministic edge key such as:

`edge_key = hash(min(nodeA,nodeB), max(nodeA,nodeB), edge_type)`

So the same co-occurrence doesn’t create multiple identical edges.

### 5.3 BFS neighborhood building (why it’s the core latency driver)

In simple terms: BFS repeatedly asks “who is connected to this node?” and expands outward; this can grow very fast if nodes have many neighbors.

📄 From the source: The Graph Service performs BFS in JanusGraph to fetch the network of identifiers connected to the request’s identifiers.

Worked example: BFS from `account 2` in Figure 5 (depth 4) discovers the fraud notice:

| BFS depth | Discovered nodes (example) |
|---|---|
| 0 | `account 2` |
| 1 | `card 2`, `card 3` |
| 2 | `account 1` (via `card 2`) |
| 3 | `card 1` (via `account 1`) |
| 4 | `fraud notice (card 1)` |

🧠 Engineering knowledge: To keep BFS safe in production, systems typically enforce:
- **Depth limit** (e.g., up to N hops).
- **Node/edge budget** (stop after expanding K nodes/edges).
- **Type filters** (only traverse allowed edge types).
- **Degree caps** (don’t fully expand extremely high-degree nodes).
- **Timeouts** (return partial features if time budget exhausted).

💭 Assumption / hypothetical: If average branching factor is \(b\) and depth is \(d\), naive BFS work can scale like \(O(b^d)\). Even small increases in \(b\) or \(d\) can break your p99.

### 5.4 Feature computation: from neighborhood to model inputs

In simple terms: once you have the local graph, you compute a small vector of numbers that summarize it.

📄 From the source: The blog explicitly mentions:
- Counts of different node types.
- `hops_to_fraud` (shortest distance to a fraud notice node).
- “More advanced features” (not listed) to capture nuanced behaviors.

#### A concrete feature vector for Figure 5

📄 From the source: For Figure 5, they give:
- `count_accounts = 2`
- `count_cards = 3`
- `count_fraud = 1`
- `hops_to_fraud = 4`

Here is how you’d compute `hops_to_fraud` mechanically:
1. Run BFS from the request’s central node(s) until you find any fraud notice node.
2. The BFS depth at first encounter is your hop distance.
3. If no fraud notice found within limits, encode as “missing” (or a sentinel like large value).

💭 Assumption / hypothetical: If your request has multiple “root” identifiers, you can compute:
- Min hops across roots: `min_hops_to_fraud`
- Count of fraud notices within 1–2 hops: `fraud_notices_within_2`

#### What “advanced features” might mean (examples)

🧠 Engineering knowledge: Common advanced graph features for fraud-like problems include:
- **Degree-based**: max degree in neighborhood, average degree, high-degree node counts.
- **Component shape**: neighborhood size at depth 1/2/3, depth at which expansion explodes.
- **Heterogeneity**: number of unique identifier types connected (cards, emails, devices, IPs).
- **Recency**: time-decayed counts (many recent links can be more suspicious than old links).
- **Motifs**: repeated small patterns (many accounts sharing one card; many cards used by one account).

📄 From the source: The post does not claim they used any specific advanced feature; treat the above list as general possibilities.

### 5.5 JanusGraph + Cassandra: what this implies operationally

In simple terms: JanusGraph runs the traversal logic, but Cassandra determines storage latency/throughput, and both affect p99.

📄 From the source: They use JanusGraph with a Cassandra backend to store graph data.

🧠 Engineering knowledge: Practical implications often include:
- **Partitioning and hotspots**: a high-degree node (e.g., a reused identifier) can map to a small set of partitions and become hot.
- **Read amplification**: BFS requires many neighbor reads; each expansion step can trigger multiple storage reads.
- **Index tradeoffs**: indexes speed up certain lookups but add write overhead (relevant because they upsert on the hot path).

Recreated operational sketch (where latency comes from):

```mermaid
flowchart LR
  GS["Graph Service"] --> JG["JanusGraph traversal engine"]
  JG -->|"expand frontier nodes"| JG
  JG -->|"neighbor lookups (many small reads)"| CAS["Cassandra"]
  CAS -->|"adjacency + properties"| JG
  JG -->|"more frontier nodes"| JG
  JG -->|"stop at budget or depth"| GS
```

💭 Assumption / hypothetical: A common mitigation is to store and retrieve adjacency lists in a way that minimizes round-trips, plus enforce traversal budgets so the worst neighborhoods don’t destroy tail latency.

### 5.6 Why “graph size and shape” correlate with fraud (mechanism intuition)

In simple terms: coordinated fraud reuses infrastructure (cards, devices, emails, IPs), creating dense, shared link structures; benign users are often more isolated.

📄 From the source: They observed an example where a small neighborhood later corresponded to a non-fraudulent request and a large deep neighborhood later corresponded to a fraudulent request.

🧠 Engineering knowledge: This intuition can fail in both directions:
- False positives: shared networks (families, corporate cards, travel agents) can create large graphs.
- False negatives: sophisticated fraud can mimic “small graphs” by avoiding reuse.

So the best practice is: treat graph features as **signals**, not proof; feed them into a calibrated model or into expert rules with careful exceptions.

## 6. Scaling & performance math

📄 From the source: They report **p99 response time of 300 ms** for the Graph Service, achieved with optimizations and indexing.

To reason about why graph traversal is expensive, we’ll do back-of-envelope math.

### 6.1 Traversal growth (why BFS needs hard limits)

💭 Assumption / hypothetical: Suppose a request-root identifier has average degree \(b = 20\) (20 neighbors), and you traverse depth \(d = 4\).

An upper bound on the number of nodes visited by BFS is roughly:
\[
1 + b + b^2 + b^3 + b^4 \approx b^4 = 160{,}000
\]

Even if you deduplicate visited nodes and the real number is much smaller, the point stands: neighborhood expansion can be explosive, so you must cap it.

### 6.2 Latency budget decomposition (where 300 ms goes)

💭 Assumption / hypothetical: A 300 ms p99 budget might be split like:
- 30 ms: request parsing + auth + routing
- 70 ms: upserts (writes) to graph DB
- 150 ms: BFS reads + traversal logic
- 50 ms: feature computation + serialization

🧠 Engineering knowledge: In practice, the BFS read path dominates tails because:
- it does many small random reads (latency sensitive),
- it suffers from hotspots and fan-out,
- it can be slowed by a few very large components.

### 6.3 What changes at 10× / 100× scale

🧠 Engineering knowledge: If request QPS grows 10×:
- Your **write amplification** increases (more edges/upserts).
- Your **read load** increases (more traversals).
- Tail latency often worsens nonlinearly due to queueing (p99 is sensitive to bursts).

💭 Assumption / hypothetical: At 100×, you may need architectural changes, not just tuning:
- Precompute or cache some neighborhood features.
- Introduce asynchronous enrichment (but then you lose strictly synchronous freshness).
- Partition by identifier type, apply stronger degree caps, or change how co-occurrence edges are recorded.

## 7. Design decisions & alternatives

### 7.1 Why a graph service (vs. only tabular history)

📄 From the source: Graphs represent interconnected fraud data naturally and can surface “few links away” patterns that are otherwise hard to detect.

🧠 Engineering knowledge: Alternatives and tradeoffs:

| Approach | What you get | Pros | Cons / risks |
|---|---|---|---|
| Graph DB traversal (this blog) | Neighborhood structure, hop distances, dense components | Powerful relationship queries; intuitive features like `hops_to_fraud` | Tail latency risk, fan-out blowups, operational complexity |
| Relational DB joins | Explicit link queries via joins | Mature tooling | Multi-hop joins at low latency are hard at scale; join explosions |
| Key-value “association lists” | For each identifier, store neighbors list | Fast 1-hop lookups | Multi-hop traversals still tricky; needs careful updates and dedupe |
| Streaming aggregation | Maintain counts/features per identifier continuously | Predictable request-time latency | Harder to answer arbitrary “how connected is this request?” questions; freshness/coverage tradeoffs |
| GNN / graph embeddings | Learn representations of neighborhoods | Can capture complex patterns | Hard to deploy in strict real-time; training/serving complexity; explainability challenges |

### 7.2 When to choose which

- Choose **graph traversals** when multi-hop relationship context is crucial and you can enforce strict traversal budgets.
- Choose **streaming aggregation** when you mostly need stable per-identifier features (e.g., “how many unique cards per account in 24h”).
- Choose **GNN/embeddings** when you can afford more complexity and want richer pattern capture, typically with offline computation and careful online integration.

## 8. Failure scenarios & operations

The blog doesn’t enumerate failure modes, so the following is 🧠 Engineering knowledge inferred from the architecture it describes.

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Graph traversal blow-up (huge component) | p99/p999 spikes, timeouts, large neighborhood metrics | Slower fraud decisions, retries, possible degraded user flow | Return partial features with a “truncated” flag; fall back to simpler features | Depth/budget caps, degree caps, type filters, timeouts |
| Cassandra hotspot (hot partition) | Uneven node latencies, high CPU on some nodes, elevated read/write | Tail latency, increased error rate | Reroute, scale out, rebalance, temporarily tighten traversal budgets | Better partitioning, caching, detect high-degree nodes |
| Write contention on upserts | Increased write latency, conflicts, retries | Slower scoring path | Backoff retries, accept “eventual edge” insertion | Idempotent keys, batching, tune consistency |
| Stale/missing fraud notices | Drift between reality and graph | False negatives (missed fraud connections) | Backfill notices, repair pipelines | Reliable ingestion of issuer signals; monitoring completeness |
| Partial outage of graph service | Elevated errors from Fraud Detection Service dependency | Fraud scoring degrades | Circuit breaker + fallback scoring without graph features | Redundancy, graceful degradation plan, SLOs |
| Inconsistent read-after-write | Request edge not visible to BFS immediately | Slight feature inconsistency | Retry read or accept eventual consistency | Choose consistency level, avoid relying on immediate visibility for correctness |

Operational metrics to track (🧠 Engineering knowledge):
- Graph Service: QPS, p50/p95/p99, timeout rate, error rate, “budget truncated” rate.
- Traversal: average visited nodes/edges, max visited nodes/edges, depth reached distribution.
- Storage: Cassandra read/write latency distributions, hot partitions, compaction pressure.

## 9. Critical evaluation

**Strengths (📄 + 🧠):**
- 📄 Captures interconnected fraud behavior naturally; can surface “few hops away” risk.
- 📄 Clear separation of responsibilities: graph service provides features; downstream model/rules decide risk.
- 📄 Demonstrated feasibility for real-time use with **p99 = 300 ms**.

**Weaknesses / hidden assumptions (🧠):**
- Assumes traversal can be bounded safely under worst-case graphs (attackers may intentionally create blow-ups).
- “Large graph = fraud” is not universally true; legitimate shared behavior can be dense.
- The system’s value depends on reliable ingestion of external fraud signals (e.g., issuer notices).

**Improvements to consider (🧠):**
- Emit an explicit **“truncated traversal”** indicator feature so the model can interpret partial neighborhoods.
- Separate “always-on cheap features” from “expensive deep traversal” and run deep traversal only for borderline cases.
- Add monitoring and automated mitigation for high-degree nodes and large components (rate limits, edge sampling).

## 10. Interview angle (Staff / Principal)

### 10.1 How to present this design

Frame it as a latency-bounded real-time enrichment service:
- Business goal: reduce fraud by leveraging connected behavior.
- Core mechanism: build a link graph across identifiers; compute bounded neighborhood features.
- Key constraint: synchronous scoring ⇒ tail latency budgets ⇒ traversal safety limits.
- System design: Graph Service + JanusGraph/Cassandra; upsert + BFS + feature compute.

### 10.2 Follow-up questions (with model answers)

**Q1: Why do you upsert edges on the request path instead of offline ingestion?**  
<details><summary>Answer</summary>
📄 From the source: They insert identifiers and edges at request time if they didn’t exist.  
🧠 Engineering knowledge: This maximizes freshness: the current request immediately contributes to the graph neighborhood. The downside is added tail latency and write load, so you need idempotency and strict budgets.
</details>

**Q2: What’s the main risk of BFS in production fraud scoring?**  
<details><summary>Answer</summary>
🧠 Engineering knowledge: Fan-out blowups and hot partitions create huge tail latencies and timeouts. Attackers can also exploit this by forcing traversals into giant components. You mitigate with depth limits, edge/node budgets, degree caps, type filters, and timeouts with partial results.
</details>

**Q3: How would you compute `hops_to_fraud` efficiently?**  
<details><summary>Answer</summary>
📄 From the source: They compute hop distance to a fraud notice node using the neighborhood graph.  
🧠 Engineering knowledge: Do a multi-source BFS from the request roots and stop early once any fraud notice is encountered. Maintain a visited set to avoid re-expansion. Enforce a traversal budget to cap work.
</details>

**Q4: If Cassandra becomes the bottleneck, what can you do?**  
<details><summary>Answer</summary>
🧠 Engineering knowledge: Add caching for neighbor lists, reduce traversal depth, increase replication/read capacity, fix partition key hotspots, and implement adaptive budgets. Long-term, redesign adjacency storage or introduce precomputed features to reduce random reads.
</details>

**Q5: How do you avoid “dense legitimate graphs” causing false positives?**  
<details><summary>Answer</summary>
🧠 Engineering knowledge: Use the graph features as inputs to a calibrated model, add features capturing legitimate patterns (e.g., stable travel agents), incorporate recency and diversity signals, and include explainability workflows for fraud experts to tune rules.
</details>

**Q6: What’s one production readiness signal you’d require before shipping?**  
<details><summary>Answer</summary>
🧠 Engineering knowledge: A hard SLO with tail-latency monitoring (p99/p999), plus “traversal budget exceeded” telemetry. Without these, you can’t control or debug the worst-case behavior.
</details>

### 10.3 Common mistakes

- Treating graph outputs as ground truth instead of a probabilistic signal.
- Forgetting tail latency: optimizing for average traversal cost but ignoring worst-case components.
- Not making upserts idempotent (duplicates corrupt feature values).
- Not separating graph-service concerns from model concerns (hard to evolve independently).

## 11. Key insights & reusable patterns

- **Graph-as-context**: store co-occurrence relationships to make hidden link structure queryable at decision time.
- **Neighborhood features**: convert a complex neighborhood into bounded numeric features for ML/rules.
- **Tail-latency-first design**: BFS traversals must be bounded by budgets and timeouts, especially in synchronous flows.
- **Separation of concerns**: feature generation service vs. decision-making service.

## 12. Common misconceptions

- “If it’s near fraud in the graph, it’s fraud.”  
  Not necessarily; proximity is a signal and needs calibration and context.

- “A graph DB automatically makes traversal fast.”  
  Traversals still depend on fan-out, storage latency, hotspots, and traversal limits.

- “More depth always means better detection.”  
  Deeper traversals can add noise and destroy p99; you need measured tradeoffs.

## 13. Revision cheat sheet

- Graph model: identifiers → nodes, co-occurrence → edges, external signals → special nodes/edges.
- Online flow: upsert nodes/edges → BFS neighborhood → compute features → return to scoring service.
- Core features: counts, `hops_to_fraud`, neighborhood size/shape metrics.
- Hard constraint: synchronous fraud scoring ⇒ budgeted traversals ⇒ protect p99.
- Key risk: huge components / high-degree nodes ⇒ fan-out blowups and hotspots.

## 14. Self-test questions

1) Why is a graph representation useful for fraud detection compared to using only the current request fields?  
<details><summary>Answer</summary>
Because fraud behaviors reuse infrastructure across requests. A graph captures historical co-occurrence links so you can detect “few hops away” connections and dense components that a single request view misses.
</details>

2) In the blog’s running example, what is the shortest path from `account 2` to the fraud notice at time step 5, and why is `hops_to_fraud = 4`?  
<details><summary>Answer</summary>
`account 2 → card 2 → account 1 → card 1 → fraud notice`. This path has 4 edges, so the hop distance is 4.
</details>

3) Why does BFS threaten p99 latency in production?  
<details><summary>Answer</summary>
Because traversal cost can grow explosively with branching factor and depth, and real graphs contain high-degree nodes and large components that create worst-case fan-out and many random storage reads.
</details>

4) What kinds of limits would you implement to keep traversals safe?  
<details><summary>Answer</summary>
Depth limits, node/edge budgets, degree caps, type filters, and timeouts that return partial features plus a “truncated” indicator.
</details>

5) The blog reports p99 = 300 ms. What does that mean, and why is it a more useful constraint than average latency for this system?  
<details><summary>Answer</summary>
It means 99% of graph feature calls complete within 300 ms. Tail latency matters because fraud scoring is synchronous; the slowest calls drive user-facing timeouts and cascading retries.
</details>

6) Give two examples of graph features (one simple, one more advanced) relevant to fraud.  
<details><summary>Answer</summary>
Simple: count of cards in the neighborhood, or `hops_to_fraud`. Advanced: maximum degree in the neighborhood, neighborhood growth rate by depth, or time-decayed unique neighbor counts.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Graph tech for real-time fraud detection/prevention | Title; §§2–4 |
| Date + authors | July 10, 2024; Deepak Patankar and Mathijs de Jong | Source line; 📰 |
| Introduction: threat types | Payment fraud, fake hotels/reviews, marketing abuse | 📰 (opening) |
| Introduction: fraud is hard | Fraudsters evolve; need adaptable systems using new info quickly | 📰; §2 |
| Introduction: existing tools | ML, manual investigations, heuristic rules | 📰 |
| Problem statement: interconnected fraud | Actors/identifiers/requests are linked; email linked to prior fraud helps | 📰; §2; §1.1 |
| Problem statement: graph is natural | Graph is natural representation for link data; invested in graph service | 📰; §3 |
| Represent requests in graph | Nodes are identifiers; edges connect co-observed identifiers; stored in graph DB | 📰; §5.1 |
| Scoring time: local graph | Query graph DB to build local graph centered on request identifier | 📰; §§3–4 |
| Time step 1 | account 1 with card 1, create nodes + edge | 📰 + Figure 1; §4.1 |
| Time step 2 | account 1 with card 2, add node + edge | 📰 + Figure 2; §4.1 |
| Time step 3 | account 2 with card 2, add node + edge | 📰 + Figure 3; §4.1 |
| Time step 4 | Issuing bank says card 1 fraudulent; add fraud status node | 📰 + Figure 4; §4.1 |
| Time step 5 | account 2 with card 3; graph shows links a few hops away from fraud | 📰 + Figure 5; §4.1–4.2 |
| Figure 6: real graphs | Small neighborhood vs large deep neighborhood; later benign vs fraud | 📰 + Figure 6; §5.6 |
| Graph size/shape is signal | Large/deep can indicate fraud; small can be benign (in example) | 📰; TL;DR; §5.6 |
| Represent & quantify structures | Need representation of graph structures for fraud systems | 📰; §5.4 |
| Simple features: counts | Counts of node types; example counts for Figure 5 | 📰; §5.4 |
| Simple feature: hops_to_fraud | Shortest distance to fraud notice; example value 4 for Figure 5 | 📰; §1.2; §5.4 |
| Advanced features | More advanced features can capture nuanced properties/behaviors | 📰; §5.4 (advanced examples clearly labeled) |
| Relation to risk | Relation learned by ML model or set by fraud expert; out of scope for graph service | 📰; §5.4; §3 |
| Real-time requirement | Screening is synchronous; needs low latency | 📰; §2; §4 |
| Scale challenge | Uses very large historical identifier database; adds complexity | 📰; §2; §5.5 |
| Performance number | With optimizations/indexing, p99 response time 300 ms | 📰; TL;DR; §6 |
| Components | Graph Service, Fraud Detection Service, JanusGraph | 📰; §3 diagram |
| Storage choice | JanusGraph with Cassandra backend | 📰; §3 diagram; §5.5 |
| Request flow: call graph service | Fraud Detection calls Graph Service for graph building | 📰; §4.2; §4.3 |
| Step 1: insert nodes | Graph Service inserts identifiers as nodes if missing | 📰; §4.2; §5.2 |
| Step 1: add edges | Graph Service adds edges between request identifiers if missing | 📰; §4.2; §5.2 |
| Step 2: BFS in JanusGraph | Graph Service performs BFS to fetch connected identifiers | 📰; §4.2; §5.3 |
| Step 3: compute features | Use fetched local graph to compute features returned | 📰; §4.2; §5.4 |
| Use in fraud prediction | Fraud Detection uses graph features to predict fraud | 📰; §4.2; §3 |
| Conclusion | Graph tech is relevant; service has helped ML models and experts for years | 📰; §9 strengths |

## References

- Cached Freedium mirror text (local): `/Users/kjana/Downloads/blogs/sources/cache/booking-graph-fraud-detection.md`
- Original Medium URL (as given in the assignment): `https://medium.com/booking-com-development/leverage-graph-technology-for-real-time-fraud-detection-and-prevention-438336076ea5`
