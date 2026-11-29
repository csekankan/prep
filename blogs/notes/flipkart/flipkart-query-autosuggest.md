# Predicting your next query even before you type! — Explained

> **Source:** [Predicting your next query even before you type!](https://blog.flipkart.tech/predicting-your-next-query-even-before-you-type-83487a34109d) · Flipkart Engineering · Jan 22, 2021
> **Concept:** 01-search-and-autocomplete
> **Related sources used:** none
> **Access notes:** Direct fetch was blocked (403), so the text was read in a browser from the live page, cached locally; images were not captured, diagrams are recreated from text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Flipkart describes how their **Autosuggest** system helps users form good search queries with less typing. When you tap into the search box, Flipkart shows a list of suggestions and a “**Discover More**” section that is **personalized** using your past shopping activity plus popular queries.

📄 From the source: The “behind the scenes” pipeline has an **offline** part and an **online** part.

- 📄 From the source (offline / “training-like”): Flipkart stores a user’s “shopping journey” as a stream of events (searches, product clicks, views, purchases, etc.). ETL pipelines aggregate search events and product clicks and feed them into a **Content Generation Framework (CGF)**. CGF builds relationships from a **source query** to multiple **destination queries** (“related searches”), computes a **relatedness score**, applies quality filters, and writes the final query→related-query lists into a **distributed key-value store**.
- 📄 From the source (online / inference): **Autosuggest** is a **stateless service**. For each request (as the user types a prefix, or even before typing), it invokes multiple **suggestion providers**, blends the results, and returns the final suggestions quickly (single-digit milliseconds).

📄 From the source: CGF finds candidate related queries in two main ways:

1. **Query reformulation transitions within a session**: if users often search “x” and then quickly change to “y” in the same session (and the intent is in the same category), that transition is a signal that \(y\) is a related destination query for \(x\).
2. **Co-clicked products**: if two different queries frequently lead users to click overlapping products, the overlap is a relatedness signal (users might be expressing the same intent in different words).

📄 From the source: CGF then **blends** candidates from both sources into a single list with final scores (currently equal weighting, but Flipkart expects to move toward learned weights).

📄 From the source: CGF also performs **candidate quality** checks:

- **Spell correction**: run candidate queries through Flipkart’s semantic spell module.
- **Deduplication**: remove duplicates like:
  - same stemmed tokens (e.g., “shirt for boys” vs “shirts for boy”, using Porter stemming)
  - same character stream with whitespace differences (e.g., “backpack” vs “back pack”)
  - keep the duplicate with higher relatedness score
- **Performance check**: filter destination queries by historic performance (CTR, popularity, etc.) using thresholds derived from historical distributions.

📄 From the source: CGF runs as **Spark** jobs orchestrated by **Airflow** on Flipkart’s data platform (FDP). Output at scale is “10s of million rows” and initially lands in HDFS, but Autosuggest needs **fast** serving reads under high QPS and **single-digit millisecond** latency.

📄 From the source: Flipkart evaluated in-memory caches (e.g., Guava Cache) for latency/QPS, but those do not scale to the dataset size. They chose a **distributed key-value store** that can scale for size, requests per second, and availability, and is updated periodically from CGF output.

📄 From the source: For the personalized “Discover More” feature, when the user taps the search box (even before typing), Autosuggest engages:

- **Personalized Suggestion Provider (PSP)**, and
- a **Popular Suggestions** provider.

📄 From the source: The PSP works like this:

- The client device keeps a **local activity queue**. Each request includes the user’s recent, relevant search history, so Autosuggest does not have to call another service to look up history (lower latency).
- PSP filters down to recent and relevant activities.
- A **Document Fetcher** bulk-gets related searches (and relatedness scores) from the distributed key-value store for each history query.
- A **Ranker** re-ranks destination queries online using **relatedness score** plus **recency**, with exponential decay by time since the history event. The weights are heuristic today; Flipkart plans to move toward machine-learned weights.

📄 From the source: Flipkart’s offline analysis says a typical user has ~15 relevant history activities. When PSP makes a bulk get call to the distributed key-value store, ~99.5% of requests take less than 4 ms to fetch CGF insights. This network call is executed on an isolated thread pool. They isolate failures from the data store using a bulkhead pattern (Hystrix).

📄 From the source: A lightweight **core layer** collects results from PSP and Popular Suggestions, blends them based on provider priority and provider scores, and returns the final list to the UI for rendering in Discover More.

📄 From the source (conclusion): Flipkart expects to improve relatedness scoring by experimenting with ML models and new features beyond reformulations and co-click overlaps (including better handling of typos and semantic similarity). They also plan to add more ranking features (demographics, location, affinities like brand and color) and to move online ranking away from heuristics toward learned weights.

📄 From the source: The post is authored by Pranjal Sanjanwala and Ritam Mallick (Search Autosuggest team at Flipkart).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Autosuggest | The online service that returns suggestions for a typed prefix (or empty prefix) by calling multiple providers and blending results, under tight latency constraints. |
| Query autosuggest | The UI+backend feature that predicts likely full queries to help users type less and discover items faster. |
| Zero-prefix suggestions | Suggestions shown when the user hasn’t typed anything yet (e.g., right after tapping the search box). “Discover More” is a zero-prefix surface in this post. |
| Discover More | A section below suggestions that shows personalized queries based on a user’s past activity plus global popularity signals. |
| Prefix | The partial string the user has typed in the search box (may be empty for zero-prefix). |
| Suggestion provider | A backend component that produces a set of suggestions (and scores) for a request, e.g., PSP or Popular Suggestions. |
| Candidate generation | The stage that proposes possible suggestion items (queries) to consider, usually trying to maximize recall. |
| Ranking | The stage that orders candidates and selects the top \(k\), usually trying to maximize user utility (CTR, conversions, etc.) under latency constraints. |
| Shopping journey store | The datastore that captures user event sequences on Flipkart (searches, clicks, views, purchases, etc.) used as offline signals. |
| Event stream | A time-ordered record of user actions; here it’s the raw material for learning query-to-query relationships. |
| ETL pipeline | Offline jobs that extract events, transform/aggregate them, and load them into derived datasets for CGF. |
| CGF (Content Generation Framework) | The offline system that computes query→related-query relationships, scores them, filters them, and publishes them for online consumption. |
| Source query / destination query | A query pair where the destination is a predicted “next” or related query for the source (e.g., “school bag” → “backpack”). |
| Query reformulation | A user changing one query to another in the same session; treated as a signal that the second query is related to the first. |
| Same category intent | A constraint in CGF where reformulations are only counted as related if they preserve the category intent (per the post). |
| Co-clicked products | A signal where two queries are considered related if they lead users to click overlapping products in search results. |
| Relatedness score | A numeric score \(R(q_s, q_d)\) capturing how strongly a destination query \(q_d\) is related to a source query \(q_s\). |
| Blender (in CGF) | The stage that merges candidates from reformulation and co-click sources to produce one scored list. |
| Spell correction | A quality step that fixes misspelled query candidates before publishing them. |
| Semantic spell module | Flipkart’s spell-correction system referenced in the post, used to correct query candidates. |
| Deduplication | A quality step that removes duplicate/similar queries, keeping the highest-scoring representative. |
| Porter stemmer / stemming | A heuristic algorithm that reduces words to stems (e.g., “shirts” → “shirt”) used to detect near-duplicates. |
| Performance check | A quality step that filters candidates using historic metrics like CTR/popularity and thresholds. |
| CTR (click-through rate) | A metric: clicks divided by impressions, used as a proxy for relevance/utility of a query suggestion. |
| Spark | A distributed compute engine used to run CGF as offline jobs. |
| Airflow | A workflow orchestrator used to schedule and manage the Spark jobs. |
| FDP | Flipkart’s data platform (named in the post) that runs the ETL/CGF pipelines. |
| HDFS | A distributed filesystem where CGF output is stored before being served from a KV store. |
| Distributed key-value store | The online datastore used to serve query→related-query lists at scale with single-digit millisecond latency. |
| Guava Cache | An in-memory cache library cited as a low-latency alternative that doesn’t scale to CGF dataset size by itself. |
| Bulk get | A single request to the KV store that fetches multiple keys (here, multiple history queries) at once to reduce per-call overhead. |
| Thread pool isolation | Running KV calls on a dedicated pool to limit blast radius and protect other work in the service. |
| Bulkhead pattern | A resilience pattern that isolates failures/latency in one dependency so it doesn’t sink the whole service. |
| Hystrix | A library (named in the post) used to implement bulkheads/circuit breaking around dependency calls. |
| Recency signal | A feature reflecting how recent a user event was; more recent history usually matters more in personalization. |
| Exponential decay | A function that downweights older events by multiplying by \(e^{-\lambda \Delta t}\) or similar. |
| Heuristic weights | Hand-tuned weights used in ranking/blending before switching to a learned model. |
| Machine-learned weights | Weights trained from data (e.g., logged clicks) instead of being set heuristically. |
| Online vs offline | Offline: batch pipelines computing published artifacts; online: request-time serving and ranking under latency budgets. |

## TL;DR (5 bullets max)

- **Flipkart’s “Discover More” is a zero-prefix autosuggest surface**: personalized queries appear the moment you tap the search box, before typing.
- **Offline CGF does candidate generation + scoring at scale** using session reformulations and co-clicked product overlap, then filters with spell correction, dedup, and performance thresholds.
- **Online PSP does fast inference-time ranking**: fetch related-query “documents” from a distributed KV store (99.5% < 4 ms for bulk-get), then re-rank using relatedness + recency (exponential decay).
- **A lightweight core layer blends providers** (PSP + Popular) into the final list under single-digit millisecond latency constraints.
- **The roadmap is “learn the weights and add richer features”** (semantic similarity, typo handling, demographics/location/affinities), replacing heuristics with ML where it pays off.

## 1. Prerequisites — concepts you need first

### Query autosuggest and zero-prefix suggestions

**What it is:** Autosuggest predicts likely full queries and shows them as you type; **zero-prefix** shows suggestions even when the input is empty (user only tapped the search box).

**Why it matters here:** Flipkart’s “Discover More” happens at zero-prefix, so the system must be useful with **no typed context** and must be extremely fast.

**How it works (tiny example):** Suppose a user’s recent searches are \(["blender", "harry potter", "fitbit"]\). On tap, the client sends those as context and the server returns suggestions like \(["harry potter books", "blender bottle", "fitbit bands"]\) without needing a prefix.

### Candidate generation vs ranking (and why they are separated)

**What it is:** Candidate generation proposes many plausible items; ranking orders them and selects top \(k\).

**Why it matters here:** Flipkart generates most candidates **offline** (cheap at request time) and ranks **online** (personalization + freshness).

**How it works (tiny example):**
- Candidate generation yields: “school bag” → \{(backpack, 80), (barbie school bags, 40), (back pack, 50)\}
- Ranking chooses top \(k=2\) after quality filters: \{(backpack, 80), (barbie school bags, 40)\}

### Serving-latency constraints and the “single-digit ms” budget

**What it is:** A strict time limit for producing results so the UI feels instant (especially while typing).

**Why it matters here:** Flipkart explicitly targets **single-digit milliseconds** for the Autosuggest request path, so every dependency call must be bounded and isolated.

**How it works (tiny example):** If the whole budget is 8 ms, and KV fetch consumes 4 ms (as the post reports for 99.5% of calls), you have ~4 ms left for filtering, ranking, blending, and serialization—so heavy models or extra network hops are hard to justify.

### Offline (batch) computation vs online (request-time) inference

**What it is:** Offline jobs precompute artifacts from large logs; online systems serve requests and make last-mile decisions quickly.

**Why it matters here:** CGF runs as Spark/Airflow jobs (offline), while PSP/Core run per request (online).

**How it works (tiny example):**
- Offline: from logs, compute “harry potter” → \[(“harry potter books”, 0.84), (“fantasy novels”, 0.22)\]
- Online: apply recency decay using the user’s timestamped history and select top \(k\) personalized suggestions.

### Relatedness signals: reformulation transitions and co-click overlap

**What it is:** Two families of signals that suggest query similarity/relatedness: users changing queries within a session, and different queries leading to clicks on overlapping products.

**Why it matters here:** These are the two concrete signals the post says CGF uses today.

**How it works (tiny example):** If many sessions go “harry potter” → “harry potter books”, that’s a transition signal. If “school bag” and “backpack” lead to clicks on many of the same product IDs, that’s an overlap signal.

### Bulkhead isolation (Hystrix) for dependency protection

**What it is:** A reliability pattern that prevents one slow/failing dependency from consuming all resources (threads, CPU) of a service.

**Why it matters here:** Flipkart calls the KV store on an isolated thread pool and uses Hystrix to isolate failures, keeping Autosuggest responsive even if the store is unhealthy.

**How it works (tiny example):** If the KV store starts timing out, Hystrix trips (or the pool saturates) and PSP can return fewer personalized suggestions while the Popular provider still serves, avoiding total outage.

## 2. The problem

📄 From the source: Users often have an intent in mind but iterate on queries across multiple visits. Autosuggest should reduce typing effort and help discovery, including surfacing personalized query ideas.

The practical requirements implied by the post are:

- **Functional requirements**
  - Show relevant suggestions as the user types (prefix autosuggest).
  - Show personalized, zero-prefix suggestions (“Discover More”) when the user taps the search box.
  - Use user history + global signals to propose “next queries” and related searches.

- **Non-functional requirements**
  - **Latency:** meet Autosuggest’s **single-digit millisecond** constraint (explicitly stated).
  - **Scale:** serve high request volume and “10s of million rows” of offline output.
  - **Freshness:** update periodically based on how quickly signals change (Spark/Airflow frequency).
  - **Resilience:** isolate KV-store failures with bulkheads (Hystrix) and thread-pool isolation.

Why the naive approach breaks:

- 🧠 Engineering knowledge: Doing heavy personalization computation online (e.g., large joins over logs, or expensive similarity searches) is too slow and too costly under a few-ms budget.
- 📄 From the source: Keeping everything in a per-service in-memory cache (like Guava) doesn’t scale to the size of CGF output.
- 🧠 Engineering knowledge: Calling an extra user-history service online adds a network hop and increases tail latency; it also increases blast radius in failures.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Offline_batch["Offline (batch): CGF builds query relations"]
    SJS["Shopping Journey Store\n(events: searches, clicks, views, purchases)"]
    ETL["ETL pipelines\n(aggregate over a period)"]
    CGF["Content Generation Framework (CGF)\n- find related queries\n- compute relatedness\n- quality filters\n- publish artifacts"]
    HDFS["HDFS (batch output)\n~10s of million rows"]
    KV["Distributed Key-Value Store\n(query -> related queries + scores)"]
    SJS --> ETL --> CGF --> HDFS --> KV
  end

  subgraph Online_serving["Online (request-time): Autosuggest serves in ms"]
    Device["Client device\n(local activity queue)"]
    AS["Autosuggest service (stateless)\ncore layer blends providers"]
    PSP["Personalized Suggestion Provider (PSP)\nDoc Fetcher + Ranker"]
    POP["Popular Suggestions provider"]
    UI["UI: Suggestions + Discover More"]
    Device -->|"request (prefix or empty)\n+ recent history"| AS
    AS --> PSP
    AS --> POP
    PSP -->|"bulk get"| KV
    AS -->|"final blended list"| UI
  end
```

In one sentence: Flipkart precomputes query→related-query “documents” offline with CGF, stores them in a distributed KV store for fast reads, and then does lightweight request-time ranking/blending (personalization + recency) in Autosuggest under a tight latency budget.

## 4. How it works — step by step

We’ll trace **one end-to-end user session** (zero-prefix “Discover More”), while explicitly separating **offline** (CGF) from **online inference** (PSP/Core).

### Running example (concrete data)

💭 Assumption / hypothetical: A user “U” used Flipkart recently and has these three searches in her device’s local activity queue:

| Event time (hours ago) | Search query |
|---:|---|
| 2 | `blender` |
| 26 | `harry potter` |
| 72 | `fitbit` |

📄 From the source: Offline analysis says typical relevant history size is ~15; we use 3 to keep the math small.

💭 Assumption / hypothetical: The KV store contains CGF output like:

- For `blender` → \[(`blender bottle`, 0.70), (`mixer grinder`, 0.45)\]
- For `harry potter` → \[(`harry potter books`, 0.85), (`fantasy novels`, 0.25)\]
- For `fitbit` → \[(`fitbit bands`, 0.65), (`smartwatch`, 0.30)\]

### Numbered flow (what happens)

1. **Offline (CGF publishes artifacts):**
   1. 📄 From the source: ETL aggregates search + click events from the shopping journey store.
   2. 📄 From the source: CGF generates related-query candidates via (a) session reformulations and (b) co-click overlap.
   3. 📄 From the source: CGF computes relatedness scores, blends sources, runs spell correction, dedup, and performance filters.
   4. 📄 From the source: CGF periodically writes query→related-query lists into a distributed KV store.
2. **Online (user taps search box):**
   1. 📄 From the source: Device attaches recent, relevant history to the Autosuggest request (avoids extra history-service call).
   2. 📄 From the source: Autosuggest core layer calls PSP and Popular provider in parallel.
   3. 📄 From the source: PSP’s document fetcher bulk-gets the related-query lists for each history query from the KV store.
   4. 📄 From the source: PSP’s ranker re-ranks destination queries using relatedness score and recency (exponential decay).
   5. 📄 From the source: Core layer blends PSP’s top \(k\) with Popular suggestions using provider priority and scores.
   6. Return the final list to the UI for “Discover More”.

### Sequence diagram (zero-prefix Discover More)

```mermaid
sequenceDiagram
  participant D as Device
  participant A as Autosuggest
  participant P as PSP
  participant K as KVStore
  participant O as PopularProvider

  D->>A: OpenSearchBox(prefix="", history=[q1,q2,q3])
  par Fetch personalized
    A->>P: GetSuggestions(history)
    P->>K: BulkGet(keys=[q1,q2,q3])
    K-->>P: RelatedDocs(q -> [(dest, R)...])
    P-->>A: PersonalizedTopK([(query, score)...])
  and Fetch popular
    A->>O: GetSuggestions(prefix="")
    O-->>A: PopularTopK([(query, score)...])
  end
  A-->>D: BlendedDiscoverMoreList
```

### Training vs inference (explicit)

- **Offline “training-like” computation (CGF):** learns/publishes relationships and base relatedness scores from aggregated logs. It can be heavy (Spark jobs) because it’s not in the request path.
- **Online inference (PSP/Core):** uses the precomputed artifacts plus user context (recency) to produce the final list within a few milliseconds.

## 5. Deep dive — internals

### Shopping journey store → ETL aggregates (signal extraction)

In simple terms: Flipkart records user actions as events, then batch jobs summarize those events into query-to-query signals CGF can use.

📄 From the source: The shopping journey store captures events like searches, product clicks, product views, and purchases. ETL pipelines capture search events and corresponding product clicks and aggregate them for a period.

🧠 Engineering knowledge: In practice, “aggregate them for a period” usually means building tables like:

- sessionized sequences of search queries per user session
- query → list of clicked product IDs with counts
- query → CTR/popularity distributions

💭 Assumption / hypothetical (small schema sketch):

| Field | Example |
|---|---|
| `user_id` | `U123` |
| `session_id` | `S9` |
| `event_ts` | `2026-11-29T10:03:00Z` |
| `event_type` | `search` / `click` |
| `query` | `harry potter` |
| `product_id` | `P555` (for click events) |

### CGF stage 1: Finding related queries (candidate generation)

In simple terms: CGF proposes destination queries for each source query using two log-derived signals: “users reformulated from A to B” and “A and B lead to clicks on similar products”.

📄 From the source: CGF derives related queries by:

1) **Immediate query-to-query reformulations** in a user session, and
2) **Common clicked products** between the search results of two queries (“co-clicked products”).

#### Reformulation transitions (session signal)

In simple terms: If many people search \(q_s\) and then quickly change to \(q_d\), \(q_d\) is a candidate “next query” for \(q_s\).

📄 From the source: From user journeys as a stream of events, CGF computes the probability of a user reformulating to the next query using search events; for source→destination pairs with the same category intent, it computes probability of reformulating to destination from source.

🧠 Engineering knowledge (how you’d compute it): sessionize search events, then count transitions:

\[
P(q_d \mid q_s) = \frac{\text{count of sessions where } q_s \rightarrow q_d}{\text{count of sessions where } q_s \text{ appears as a source}}
\]

💭 Assumption / hypothetical (tiny numbers): if “harry potter” is followed by “harry potter books” in 840 out of 1000 sessions where “harry potter” is followed by another query, then \(P = 0.84\).

#### Co-click overlap (product signal)

In simple terms: If two queries lead users to click many of the same products, they likely mean similar things.

📄 From the source: The extent of overlap between product clicks for different queries represents relatedness between queries; relatedness is a function of two probabilities.

🧠 Engineering knowledge (a concrete overlap score): given clicked-product sets \(C(q)\), you can use:

\[
\text{Overlap}(q_1, q_2) = \frac{|C(q_1) \cap C(q_2)|}{|C(q_1) \cup C(q_2)|}
\]

💭 Assumption / hypothetical (tiny example):

- \(C(\text{school bag}) = \{p1,p2,p3,p4\}\)
- \(C(\text{backpack}) = \{p2,p3,p5\}\)
- Overlap \(= 2/5 = 0.4\)

### CGF stage 2: Arriving at a relatedness score with a “blender”

In simple terms: CGF merges candidates from reformulations and co-click overlap into one scored list per source query.

📄 From the source: For a source query (example given: “harry potter”), candidates from both sources are merged to produce blended final scores; current blending weighs both sources equally, expected to evolve toward weighted (learned) function.

🧠 Engineering knowledge: A simple equal-weight blender might be:

\[
R(q_s, q_d) = 0.5 \cdot R_{\text{reform}}(q_s,q_d) + 0.5 \cdot R_{\text{coclick}}(q_s,q_d)
\]

💭 Assumption / hypothetical (worked example):

| Candidate destination | \(R_{\text{reform}}\) | \(R_{\text{coclick}}\) | \(R\) (equal blend) |
|---|---:|---:|---:|
| `harry potter books` | 0.84 | 0.60 | 0.72 |
| `fantasy novels` | 0.20 | 0.30 | 0.25 |

🧠 Engineering knowledge: In an ML upgrade, that blender becomes a learned model (e.g., logistic regression / GBDT / neural ranker) trained on clicked-suggestion labels; the “weights” become parameters learned from logs.

### CGF stage 3: Ensuring candidate quality (spell, dedup, performance filters)

In simple terms: After CGF proposes related queries, it cleans the list so users don’t see broken, duplicated, or historically poor-performing suggestions.

📄 From the source: Candidate quality steps are spell correction, deduplication, and performance check.

#### Spell correction

In simple terms: Fix misspellings in candidate queries so downstream systems treat them as the intended query.

📄 From the source: Queries in user journeys may be misspelled; all query candidates go through Flipkart Search’s Semantic Spell Module to rectify misspelled queries.

🧠 Engineering knowledge: Correcting offline helps both UX and statistics—otherwise “fitbit” and “fit bit” might split counts and degrade scoring.

#### Deduplication

In simple terms: Remove near-duplicates that differ by pluralization, spacing, or similar surface differences.

📄 From the source: Dedup detects duplicates by (a) same stemmed tokens using Porter stemmer and (b) same character stream (e.g., “backpack” vs “back pack”). Keep the query with higher relatedness score.

📄 From the source (example): `school bag` → (`backpack`, 80), (`back pack`, 50), (`barbie school bags`, 40), … and `back pack` is eliminated because 50 < 80.

#### Performance check

In simple terms: Even if something is related, if it historically performs poorly, filter it out.

📄 From the source: Fetch historic performance numbers (CTR, popularity, etc.) for destination queries and eliminate ones below thresholds (based on historic distribution).

🧠 Engineering knowledge: This is typically a guardrail against spammy, low-intent, or confusing queries, and it doubles as a safety layer before switching to an online ML ranker.

### Publishing artifacts: Spark/Airflow → HDFS → distributed KV store

In simple terms: CGF is run as scheduled batch jobs, but its output must be moved into a low-latency store so online Autosuggest can read it quickly.

📄 From the source: CGF runs as Spark jobs orchestrated via Airflow; frequency depends on freshness requirements and input-signal change rate; jobs run on FDP. CGF output is saved in HDFS and is “10s of million rows”.

📄 From the source: Autosuggest needs fast reads at high RPS with single-digit ms latency; in-memory caches (Guava) can meet latency but not size; so Flipkart uses a distributed key-value store, updated periodically with CGF output.

🧠 Engineering knowledge (why KV is a good fit): The online access pattern is “given a query key, return a small list of destinations + scores”. That’s exactly KV territory:

💭 Assumption / hypothetical (KV value schema):

```json
{
  "source_query": "harry potter",
  "updated_at": "2026-11-28T00:00:00Z",
  "destinations": [
    {"query": "harry potter books", "relatedness": 0.85},
    {"query": "fantasy novels", "relatedness": 0.25}
  ]
}
```

### Autosuggest online: providers + core blending

In simple terms: Autosuggest calls multiple systems that each propose suggestions, then merges them into one final list for the UI.

📄 From the source: Autosuggest is stateless; with changing text in the search box, it engages relevant suggestion providers, blends outcomes, and returns a final list.

📄 From the source: For zero-prefix (user tapped search box), providers include PSP and Popular Suggestions. A lightweight core layer aggregates multiple providers, handles presentation, and returns end results.

💭 Assumption / hypothetical (concrete provider contract sketch):

| Provider | Input | Output | Typical work |
|---|---|---|---|
| PSP | recent user history (queries + timestamps) | personalized queries with scores | KV bulk-get + recency-aware ranking |
| Popular Suggestions | prefix (may be empty) | globally popular queries with scores | cached retrieval + light ranking |
| Core layer | multiple provider lists | one blended list | interleave, dedup, apply priorities |

🧠 Engineering knowledge: The core layer’s blending policy is usually where you encode product decisions:

- personalization vs popularity trade-off
- diversity constraints (avoid near-duplicates)
- hard business rules (blocklists, category constraints)

### PSP component 1: Knowing user’s search history (client-attached context)

In simple terms: Instead of querying a “user history service” online, the device sends recent history with each request.

📄 From the source: Whenever a user performs activity on the app, it’s pushed to a local activity queue on the device, and the user’s history is attached with each request. Autosuggest filters out only recent and relevant activities before consuming it.

💭 Assumption / hypothetical (what “filter recent and relevant” can look like):

| Raw device activity | Keep? | Reason |
|---|---|---|
| Search: `blender` (2h ago) | ✅ | recent search |
| Search: `harry potter` (26h ago) | ✅ | still within a 7-day window |
| Click: product `P555` (1h ago) | ❌ | PSP may only use searches (per post focus) |
| Search: `fitbit` (72h ago) | ✅ | older but still relevant |
| Search: `camera` (40d ago) | ❌ | too old for personalization |

📄 From the source: They may not know activities on the user’s other devices; this is a known trade-off that will be addressed by a future user-context store.

🧠 Engineering knowledge: This is a latency optimization with a correctness trade-off:

- + fewer network hops, lower tail latency, less dependency risk
- − incomplete history across devices, and risk of client tampering (usually mitigated with signing / server-side sanity checks)

### PSP component 2: Document Fetcher (bulk-get from KV store)

In simple terms: For each history query, fetch the precomputed related-query list from the KV store—fast and in bulk.

📄 From the source: Document Fetcher uses search history as input and fetches corresponding related searches + relatedness score from the distributed key-value store.

📄 From the source: Typical user has ~15 relevant history activities. Bulk get to the KV store: ~99.5% of requests take < 4 ms. The network call happens on an isolated thread pool; failures are isolated with a bulkhead pattern (Hystrix).

🧠 Engineering knowledge (what “document” means here): A “document” is effectively:

- key: source query
- value: list of destination queries + base scores + metadata (timestamp, version)

💭 Assumption / hypothetical (fetcher pseudocode):

```text
inputs: history_queries = [q1, q2, ... qn]
docs = kv.bulk_get(history_queries)  // one network call
return docs  // each doc contains [(dest_query, relatedness_score)...]
```

### PSP component 3: Ranker (online inference-time scoring)

In simple terms: PSP turns “many destination queries across many history items” into a single ranked list, preferring both higher relatedness and more recent history.

📄 From the source: Ranking uses relatedness score and recency of the query. It applies exponential decay over scores based on time since the event; weights are heuristically derived. Top \(k\) become PSP output.

💭 Assumption / hypothetical (a workable scoring formula):

\[
\text{score}(q_d) = \max_{h \in \text{history}} \left( R(h.query, q_d) \cdot e^{-\lambda \cdot \Delta t_h} \right)
\]

Where:

- \(R(h.query, q_d)\) is CGF relatedness
- \(\Delta t_h\) is hours since the history event
- \(\lambda\) controls decay speed
- max means “the strongest supporting history event wins”

💭 Assumption / hypothetical (plug in numbers): choose \(\lambda = 0.03\) per hour.

- For `blender bottle`: base \(R=0.70\), \(\Delta t=2\) → multiplier \(e^{-0.06} \approx 0.94\) → score \(\approx 0.66\)
- For `harry potter books`: base \(R=0.85\), \(\Delta t=26\) → \(e^{-0.78}\approx 0.46\) → score \(\approx 0.39\)
- For `fitbit bands`: base \(R=0.65\), \(\Delta t=72\) → \(e^{-2.16}\approx 0.12\) → score \(\approx 0.08\)

💭 Assumption / hypothetical (same calculation as a table):

| Destination | Base \(R\) | History age \(\Delta t\) (h) | Decay | Final score |
|---|---:|---:|---:|---:|
| `blender bottle` | 0.70 | 2 | 0.94 | 0.66 |
| `harry potter books` | 0.85 | 26 | 0.46 | 0.39 |
| `fitbit bands` | 0.65 | 72 | 0.12 | 0.08 |

So the ranker’s top list would likely start with `blender bottle`, then `harry potter books`, then `fitbit bands`—a direct expression of “related + recent”.

🧠 Engineering knowledge: This “online re-ranking” is where you can safely add request-time features (recency, locale, device) without rebuilding the offline artifacts.

### Core-layer blending: personalized + popular

In simple terms: The core layer merges multiple ranked lists into a single list that matches product intent (some personalized, some global).

📄 From the source: Core layer blends PSP and Popular Suggestions based on provider priority and ranking scores, then hands off to components that handle user-facing rendering.

💭 Assumption / hypothetical (simple blender):

1. Take top \(k_p\) from PSP (personalized).
2. Take top \(k_o\) from Popular.
3. Interleave by priority (e.g., 2 personalized then 1 popular), skipping duplicates after normalization.

🧠 Engineering knowledge: This is also where you enforce UX constraints such as diversity across categories or avoiding near-duplicate strings.

## 6. Scaling & performance math

We’ll do back-of-envelope sizing focused on the blog’s key constraints: **single-digit ms latency** and a KV-backed serving path.

### Request-time work (PSP KV fetch)

📄 From the source: Typical user has ~15 relevant history activities; PSP uses bulk-get to the KV store; ~99.5% of calls take < 4 ms.

💭 Assumption / hypothetical (why bulk-get matters): If a single KV get has 0.3–0.5 ms overhead plus network jitter, doing 15 separate gets can easily exceed the latency budget. Bulk-get reduces per-call overhead to “one network round trip”.

### End-to-end latency budget (illustrative)

💭 Assumption / hypothetical: Suppose the Autosuggest SLO is 8 ms server-side.

| Component | Budget (ms) | Notes |
|---|---:|---|
| KV bulk-get (PSP) | 4.0 | 📄 From the source: 99.5% < 4 ms |
| PSP ranking | 1.0 | In-memory loops over small lists |
| Popular provider | 1.0 | Cached/fast path assumed |
| Core blending + serialization | 1.0 | Merge lists + format |
| Headroom | 1.0 | GC, scheduling, variance |

🧠 Engineering knowledge: This is why “online ML” must be extremely cheap (or done asynchronously). Even a single extra network hop can blow tail latency.

### Data size and why distributed KV beats local cache

📄 From the source: CGF output is “10s of million rows” in HDFS.

💭 Assumption / hypothetical: 30 million source queries, each storing 10 destinations on average.

- Store a destination query string (say 20 bytes avg after compression) + score (8 bytes) + overhead (say 20 bytes) → ~48 bytes per destination.
- Per source: \(10 \times 48 = 480\) bytes, plus key and metadata (say 50 bytes) → ~530 bytes.
- Total: \(30\text{M} \times 530 \approx 15.9\) GB raw payload, likely much higher with indexing/replication/overhead.

🧠 Engineering knowledge: Once you add replication, per-node overhead, and growth headroom, this quickly becomes “not a single-machine cache problem”.

### What changes at 10× / 100×

- **10× traffic:** Online compute per request stays similar, but you need more Autosuggest/PSP instances and enough KV capacity (throughput + tail latency). Bulkheads become more important to prevent cascading failures.
- **100× traffic:** Hot keys (popular queries) can dominate and create uneven load (hot partitions). You may need smarter key distribution, cache layers, or request coalescing.

## 7. Design decisions & alternatives

### Why this architecture is reasonable

📄 From the source: They chose a distributed KV store because they needed:

- fast retrieval for single-digit ms latency
- scalability for data size and RPS

🧠 Engineering knowledge: Separating offline candidate generation from online ranking is a standard pattern in high-scale search/autocomplete because it buys latency and cost predictability.

### Alternatives (and when they win)

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Serve from HDFS directly | Simple pipeline | Too slow for online, not built for ms reads | Rarely for autosuggest; maybe for offline analytics |
| Local in-memory cache only (e.g., Guava) | Ultra-low latency | Doesn’t scale to tens of millions of keys across fleet; cache warmup and consistency issues | Small catalogs or as an L1 in front of a distributed store |
| Distributed KV store (chosen) | Low latency, scalable, high QPS | Requires operational ownership and good key/partition design | Precomputed query→list serving at scale |
| Search index (e.g., inverted index) for related queries | Flexible queries, can support richer retrieval | Often slower than KV for point lookup; more complex | If you need complex filtering or full-text matching at serving time |
| Vector search for semantic similarity | Finds semantic neighbors | More expensive at query time; tuning + latency challenges | When co-click/reformulation signals are sparse or cold-start dominates |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| KV store latency spike | PSP timeout rates, tail latency metrics | Personalized suggestions missing/slow; overall Autosuggest may degrade | Use bulkheads/timeouts, fall back to Popular provider | Capacity planning, caching hot keys, isolate thread pools |
| KV store outage | KV error rate, Hystrix open circuit | PSP returns empty or partial; Popular still serves | Circuit break, degrade gracefully | Multi-AZ replication, chaos testing, runbooks |
| Client history missing/stale | Drop in personalization metrics, smaller history sizes | Less relevant Discover More | Still serve Popular and generic suggestions | Improve local queue reliability, add user-context store |
| Cross-device inconsistency | User reports mismatch across devices | Personalization less accurate | Accept trade-off until context store exists | Build server-side context store, merge signals |
| CGF pipeline lag/failure | Airflow alerts, missing partitions | Offline artifacts stale, suggestions degrade | Use last good snapshot, re-run failed jobs | Backfills, SLA monitoring, data quality checks |
| Bad quality candidates leak | Spike in low CTR, user complaints | Poor UX, potential trust loss | Rollback artifact version, tighten filters | Spell/dedup/perf guardrails, offline evaluation |
| Hot keys / partition skew | KV node CPU hot, uneven p99 | Tail latency increases | Repartition, add caching, shard hot keys | Key salting, adaptive caching, load testing |

## 9. Critical evaluation

Strengths:

- **Clear separation of concerns:** heavy computation offline, light inference online.
- **Latency-aware design:** bulk-get + client-attached history + isolation (Hystrix/thread pools).
- **Quality gates:** spell correction, deduplication, performance check before serving.

Weaknesses / hidden assumptions:

- **Client-attached history trust model:** 🧠 Engineering knowledge: if history comes from the client, the backend must defend against malformed or adversarial inputs (even if not mentioned in the post).
- **Heuristic weights can be brittle:** user behavior shifts, seasonality, and new categories can break hand-tuned blends.
- **Cold start:** users with little history need Popular (or other signals). The post doesn’t detail cold-start handling beyond Popular.

Improvements aligned with the post:

- 📄 From the source: move toward **machine-learned weights** for blending/ranking.
- 📄 From the source: add features for semantic similarity and typo tolerance beyond spell correction.
- 🧠 Engineering knowledge: add offline/online evaluation loops (A/B, counterfactual evaluation) with guardrails to prevent regressions.

## 10. Interview angle (Staff / Principal)

How to present this design in an interview:

- Start with the product goal (reduce typing + improve discovery) and the hard constraints (single-digit ms, high QPS, tens of millions of query rows).
- Explain the two-stage architecture: offline candidate generation (CGF) + online ranking/blending (PSP/Core).
- Call out the key latency tricks: client-attached context, bulk-get, thread-pool isolation, bulkheads, graceful fallback.

Follow-up questions (with model answers):

1) **Why not compute personalization purely online?**

<details><summary>Answer</summary>
Online compute is constrained by a single-digit ms budget. Heavy joins over logs or complex retrieval adds latency and cost, and increases tail latency risk. Precomputing related-query documents offline reduces online work to a bounded bulk-get plus lightweight ranking.
</details>

2) **How do you prevent the KV store from taking down Autosuggest?**

<details><summary>Answer</summary>
Use timeouts, thread-pool isolation, and bulkheads/circuit breakers (the post mentions Hystrix). Also ensure the system has a graceful degradation path: if PSP fails, serve Popular suggestions and return partial results quickly.
</details>

3) **What is the difference between candidate generation and ranking here?**

<details><summary>Answer</summary>
Candidate generation is mostly offline (CGF produces destination-query lists per source query from logs). Ranking is request-time inference (PSP reorders candidates using user-specific features like recency and then Core blends providers to pick the final top \(k\)).
</details>

4) **How would you evolve “equal blending” to learned blending safely?**

<details><summary>Answer</summary>
Collect labeled data from user interactions (impressions/clicks) with careful logging, train a simple interpretable model first (logistic regression/GBDT), validate offline, ship behind a feature flag, run A/B tests, and retain heuristic fallback. Add guardrails (blocklists, diversity, minimum performance thresholds).
</details>

5) **What are the biggest scaling bottlenecks at 100× traffic?**

<details><summary>Answer</summary>
Tail latency and hot-key skew in the KV store and increased contention in Autosuggest thread pools. Mitigate with caching, partitioning strategies, request coalescing, and strict bulkhead configurations.
</details>

6) **How do you handle missing cross-device history in this design?**

<details><summary>Answer</summary>
Treat it as incomplete context and rely more on Popular suggestions for those users. Longer term, introduce a server-side user-context store to merge device histories. In the meantime, keep the online model robust to sparse/partial history.
</details>

Common mistakes:

- Treating autosuggest as “just a model problem” instead of a latency + reliability problem.
- Ignoring tail latency (p99/p99.9) and only optimizing averages.
- Not separating offline candidate computation from online ranking.

## 11. Key insights & reusable patterns

- **Two-stage retrieval:** offline candidate generation + online lightweight ranking is the default pattern for autocomplete.
- **Zero-prefix is a distinct product surface:** it needs different signals (history, popularity) than prefix-based matching.
- **Protect the latency budget with architecture:** bulk-get, fewer network hops, isolation patterns, graceful degradation.
- **Quality gates before serving:** spell correction, dedup, and performance thresholds are “cheap insurance”.

## 12. Common misconceptions

- **Misconception:** “Autosuggest is basically the same as search.”  
  **Reality:** Autosuggest has much tighter latency budgets and different ranking objectives (predict next query, not retrieve documents).

- **Misconception:** “If you have a distributed KV store, you don’t need ranking.”  
  **Reality:** The KV store serves precomputed candidates; ranking is still needed to personalize and incorporate request-time context (recency, location, etc.).

- **Misconception:** “Zero-prefix is easy because there is no prefix.”  
  **Reality:** Zero-prefix is hard because there is less context, so personalization + popularity signals must carry more weight.

## 13. Revision cheat sheet

- **Offline (CGF):** build query→related-query lists from reformulations + co-click overlap, blend, spell-correct, dedup, performance-filter, publish to KV.
- **Online (PSP):** read client-attached history, bulk-get related docs from KV (<4 ms for 99.5% per post), re-rank with relatedness + recency decay, output top \(k\).
- **Online (Core):** blend PSP + Popular by priority and scores, dedup, return UI list.
- **Core constraints:** single-digit ms latency, huge artifact size (10s of millions rows), resilience via bulkheads.

## 14. Self-test questions

1) Why does the post use a distributed KV store instead of serving CGF output from HDFS?

<details><summary>Answer</summary>
Because Autosuggest needs single-digit millisecond retrieval at high QPS, and the data size is tens of millions of rows. HDFS is not designed for ms point lookups at serving time.
</details>

2) Name the two candidate-generation signals CGF uses in the post.

<details><summary>Answer</summary>
Immediate query-to-query reformulations within a session, and overlap of co-clicked products across queries.
</details>

3) What is the key latency optimization in how PSP obtains user history?

<details><summary>Answer</summary>
The device maintains a local activity queue and attaches recent history to the request, removing an online dependency on a separate user-history service.
</details>

4) What is the purpose of exponential decay in the PSP ranker?

<details><summary>Answer</summary>
To downweight older history events so that more recent user intent has more influence on the personalized suggestions.
</details>

5) What does “bulkhead pattern” protect against in this system?

<details><summary>Answer</summary>
It isolates the KV-store dependency so timeouts/latency spikes there don’t exhaust Autosuggest resources or cause a cascading outage; the system can degrade to Popular suggestions.
</details>

6) In one sentence, distinguish offline computation from online inference in this post.

<details><summary>Answer</summary>
Offline CGF computes and publishes related-query artifacts from logs, while online PSP/Core fetch those artifacts and apply request-time ranking/blending under a few-millisecond budget.
</details>

7) Give one reason deduplication is important for autosuggest UX.

<details><summary>Answer</summary>
It prevents near-identical suggestions like “backpack” and “back pack” from wasting slots in a short suggestion list, improving diversity and clarity.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro / motivation | Users iterate on shopping intent; autosuggest reduces typing and helps discovery | 📰 plain English; §2 |
| Autosuggest initiation screen | Suggestions appear when clicking search box | 📰 plain English; §1 “zero-prefix” |
| Discover More feature | Personalized queries below autosuggestions, based on past activity + popular queries | 📰 plain English; §1 keywords; §4 flow |
| “Behind the Scenes” overview | Shopping journey store → ETL → CGF → KV store → Autosuggest | 📰 plain English; §3 diagram |
| Autosuggest is stateless | Stateless service calls providers and blends results as text changes | 📰 plain English; §5 “Autosuggest online” |
| Shopping journey store events | Searches, clicks, views, purchases captured | 📰 plain English; §5 “Shopping journey store” |
| CGF purpose | Backbone of content for many touchpoints, converses to glean intent | 📰 plain English; §5 CGF sections |
| CGF stages | Find related queries, compute relatedness with blender, ensure quality | 📰 plain English; §5 stage subsections |
| Signal 1: reformulations | Use session query-to-query reformulations, same category intent, compute probability | 📰 plain English; §5 “Reformulation transitions” |
| Relatedness formula mention | Defines \(R\) as relatedness score for source/destination pair | §5 “Relatedness score” explanations |
| Signal 2: co-clicked products | Overlap in clicked products indicates relatedness; function of two probabilities | 📰 plain English; §5 “Co-click overlap” |
| Blender example | Merge candidates for “harry potter”; equal weights today; move to learned weights | 📰 plain English; §5 “blender” |
| Candidate quality: spell correction | Use semantic spell module to correct misspellings | 📰 plain English; §5 “Spell correction” |
| Candidate quality: dedup | Porter stemmer + character stream; keep higher relatedness; example “backpack” vs “back pack” | 📰 plain English; §5 “Deduplication” |
| Candidate quality: performance check | Filter by historic CTR/popularity thresholds | 📰 plain English; §5 “Performance check” |
| CGF execution platform | Spark jobs orchestrated by Airflow on FDP; frequency based on freshness | 📰 plain English; §5 “Publishing artifacts” |
| Output scale | Output in HDFS; ~10s of million rows | 📰 plain English; §5 “Publishing artifacts”; §6 math |
| Need for new datastore | Autosuggest needs low latency + scalable RPS; move HDFS output to KV store | 📰 plain English; §5 “Publishing artifacts”; §2 |
| Constraints list | Data retrieval fast enough for single-digit ms; scalable size and RPS | 📰 plain English; §1/§2/§6 |
| Guava cache mention | In-memory caches meet latency but not data size | 📰 plain English; §5 “Publishing artifacts” |
| KV store updates | KV updated periodically from CGF | 📰 plain English; §4 flow |
| Personalization example | User searched blender, Harry Potter, Fitbit; show corresponding suggestions | §4 running example; §5 PSP ranker |
| Providers engaged | PSP + popular suggestion provider for tap-on-search-box | 📰 plain English; §4 sequence diagram |
| Core layer role | Lightweight core aggregates provider suggestions and returns results | 📰 plain English; §5 “Core-layer blending” |
| Client-attached history | Push activities to local queue; attach history to request; filter recent/relevant | 📰 plain English; §5 “Knowing user history” |
| Cross-device trade-off | Other-device activity unknown; future user-context store | 📰 plain English; §5 “Knowing user history” |
| PSP components | Document Fetcher + Ranker | 📰 plain English; §5 PSP subsections |
| Document fetcher behavior | Bulk-get related searches + scores from KV store | 📰 plain English; §5 “Document Fetcher” |
| Offline analysis number | Typical user has ~15 relevant activities | 📰 plain English; §5 “Document Fetcher”; §6 |
| Latency number | 99.5% bulk-get requests take < 4 ms | 📰 plain English; §5 “Document Fetcher”; §6 |
| Isolation details | KV call on isolated thread pool; bulkhead pattern with Hystrix | 📰 plain English; §5 “Document Fetcher”; §1 bulkhead prerequisite |
| Ranker details | Use relatedness + recency; exponential decay; heuristic weights; top k output | 📰 plain English; §5 “Ranker” worked example |
| Final blending | Blend PSP + Popular by provider priority and scores, then render Discover More | 📰 plain English; §5 “Core-layer blending” |
| Conclusion roadmap | Experiment with ML models/features for relatedness, typo handling, semantic similarity; learn weights; add demographics/location/affinities | 📰 plain English; §9 improvements; §7 alternatives |
| Authors | Pranjal Sanjanwala & Ritam Mallick (Search Autosuggest team) | 📰 plain English; header |

## References

- Flipkart Engineering: “Predicting your next query even before you type!” (Jan 22, 2021). Source article (cached locally for this note).
- Hystrix (bulkhead/circuit breaker library) — referenced by name in the source.
- Apache Spark and Apache Airflow — referenced by name in the source as CGF execution/orchestration tools.
