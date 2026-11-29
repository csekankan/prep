# Search Data Engineering: The Bike Chain of Search — Explained

> **Source:** [Search Data Engineering: The Bike Chain of Search](https://www.godaddy.com/resources/news/search-data-engineering) · GoDaddy · Dec 2023
> **Concept:** 01-search-and-autocomplete
> **Related sources used:** none
> **Access notes:** Fetched directly from local cache, images not captured, diagrams recreated from text. The cached source did not include an explicit author line, I attribute authorship to “GoDaddy” as shown in the article text. The cached source did not include an explicit publish date, the month and year are taken from the in-article image URL path `.../uploads/2023/12/...`. No other series parts are referenced in the cached text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: GoDaddy’s domain search experience has three “pillars”: back end engineering (availability, global serving), a recommendation engine (ML models that suggest alternative domains), and data engineering (pipelines that transform and connect data so search + ML + measurement work together).

📄 From the source: The post argues data engineering is like the **bike chain**: without it, the “wheels” (back end + ML) still move, but you can’t efficiently power the whole system across real terrain. With it, you can build a full search experience, continuously improve it, and measure it.

📄 From the source: The customer-facing search has two “front end” scenarios:

- **Exact domain available**: user types a keyword or full domain (with a top-level domain, TLD), back end checks registries for exact availability, the recommendation engine generates personalized suggestions, and results appear as an ordered list.
- **Exact domain taken**: if it’s already registered, GoDaddy may show an expected acquisition cost and still suggests other relevant available domains; results are again ordered by relevance.

📄 From the source: While the user searches and later buys, GoDaddy collects “several data points” (navigation, clicks, adds-to-cart, etc.) to improve both the ML models and the back end search experience.

📄 From the source: The core concept is the **search lifecycle**: a customer might search now, return days/weeks later, and purchase without ever logging in. The purchase session alone doesn’t capture the decision journey. The data engineering goal is to **associate a later purchase with earlier searches and interactions**, even without login.

📄 From the source: The lifecycle is built by instrumenting:

- what the customer searched for,
- what experience the system offered (exact match + suggestions),
- and how the customer reacted (clicks, carts, purchases),

and analyzing lifecycles across millions of customers to find meaningful signals (“calls to action”) and measure suggestion quality.

📄 From the source: On the **back end search** side, multiple services collaborate:

- one checks exact-domain availability with registries,
- another fetches pricing for an available exact match,
- if the user types only a name (no TLD), services choose a best TLD based on location and past interests,
- the recommendation engine generates hundreds of candidate suggestions, but instead of checking every candidate with registries (slow/costly), it checks “pseudo zone files” that list **unavailable domains**, and returns roughly **40 available suggestions** with term and price, plus the exact match’s availability and price if available.

📄 From the source: Because many services contribute to the final result, GoDaddy performs **extensive instrumentation** (request/response logging per component) to create an end-to-end “search map” (the first part of the lifecycle). It logs:

- zone responses,
- suggestions returned,
- calls to action (clicks, cart adds, conversion),
- and customer mapping from IDs to the actual shopper to correlate searches with purchases.

📄 From the source: Instrumentation is also used for:

- filtering bad/spammy threat actors (security + availability),
- measuring response times and detecting unusual scenarios,
- enabling BI and data science to study behavior and test models on customer groups identified by IDs,
- personalization using a cookie-stored `visitor_id`, possibly mapped to a logged-in `shopper_id`.

📄 From the source: GoDaddy names a key analytics store the **SERP Datamart** (SERP = “search engine results page”, i.e., the UI page). The SERP Datamart:

- stores and analyzes user interactions with the SERP,
- “listens to” multiple endpoints related to “Domain Find” and “Domain Search”,
- correlates search-level outcomes (revenue per search, which suggestions led to carted domains),
- performs TLD-level analytics (.com vs .co, conversion rates, revenue),
- and surfaces results as multiple tables in the data lake.

📄 From the source: They optimized SERP Datamart performance by monitoring and recalibrating:

- Amazon EC2 instance sizes,
- PySpark configuration parameters,
- caching and page swapping,

and by collecting pipeline metrics and continuously tuning.

📄 From the source: For **data collection and processing**, the architecture is:

- services run in multiple global regions,
- to keep instrumentation close to customers, GoDaddy deploys artifacts/infrastructure in the nearest region using an AWS Lambda function named **Usher**,
- all services continuously write requests/responses to **Amazon Kinesis** streams,
- **Kinesis Data Firehose** buffers logs into files of **128 MB or 5 minutes** (whichever comes sooner) and delivers them to **S3** buckets,
- in processing, a **CloudWatch** event invokes Usher every **10 minutes**; every **two hours**, Usher checks for newly landed S3 objects; when it finds new objects, it applies schemas and converts data to **ORC** (columnar format) into an output S3 bucket,
- if a proper schema can’t be applied, the object is written to an **error partition** for later reprocessing,
- an **AWS Glue crawler** crawls the ORC files, creates/updates a table and partitions,
- downstream pipelines consume raw logs to create a datamart, “construct one search” from events, process cart/purchase signals, and associate them back to the constructed search to complete the lifecycle.

📄 From the source: The post closes by arguing “search data engineering” is under-discussed, and GoDaddy’s scale and domain-specific constraints mean strong data engineering is a differentiator in the domains space.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Domain search | The user flow where a customer types a domain name (or keyword) and GoDaddy returns availability, prices, and suggested alternatives. |
| TLD (top-level domain) | The ending like `.com` or `.co` that is appended to a second-level name to form a full domain (e.g. `example.com`). |
| Exact match | The specific domain the user typed (e.g. `bluebikeshop.com`) rather than suggested alternatives. |
| Domain registry / registries | External authoritative systems that determine whether a domain is available to register, consulted for exact availability checks. |
| Recommendation engine | GoDaddy’s ML-driven suggestion system that proposes alternative domain names. |
| Candidate suggestions | The large list (hundreds) of possible alternative names produced before filtering down to the final list shown to the customer. |
| Pseudo zone files | 📄 From the source: cached files that contain *unavailable* domain names, used to filter suggestions quickly without contacting registries for each candidate. |
| Availability filtering | The step that removes unavailable suggested domains so the final list contains only registerable (or otherwise available) options. |
| SERP (search engine results page) | 📄 From the source: the front end UI page showing search results and suggestions. |
| SERP Datamart | 📄 From the source: a GoDaddy internal analytics store/pipeline that collects SERP interaction data and produces search-level and TLD-level analytics tables. |
| Datamart | A curated analytics dataset designed for a specific business domain (here, search), typically built from raw logs and events. |
| Data lake | The storage layer (here, on S3) holding raw and curated tables for analytics and model training. |
| Instrumentation | Logging of requests/responses and user actions so you can observe, measure, and improve systems and models. |
| End-to-end search map | 📄 From the source: a stitched view of the request flow across multiple services, built from instrumentation, used as part of the search lifecycle. |
| Search lifecycle | 📄 From the source: the end-to-end story from searches through interactions to eventual purchase, possibly spanning weeks and multiple sessions. |
| Call to action | 📄 From the source: a measurable user action (click, cart add, purchase) used as a signal of relevance/quality. |
| `visitor_id` | 📄 From the source: an ID stored in a cookie to identify a browsing visitor across sessions, even without login. |
| `shopper_id` | 📄 From the source: an ID for a logged-in customer, used to link activity to an account when available. |
| Identity mapping | The process of associating `visitor_id` activity with a `shopper_id` once the user logs in or purchases. |
| Threat actor / spammy actor | 📄 From the source: abusive traffic that instrumentation can help identify and filter to protect uptime and quality. |
| Region | A geographic deployment location (AWS region) where services run close to users to reduce latency and keep logs local. |
| Usher | 📄 From the source: a GoDaddy internal AWS Lambda function that deploys instrumentation artifacts/infrastructure in the region closest to the customer and also participates in log processing scheduling. |
| Amazon Kinesis (Data Streams) | AWS streaming service used here as the ingestion layer for continuous logs of requests/responses. |
| Kinesis Data Firehose | AWS managed delivery service used here to buffer streaming records into larger files and land them in S3. |
| Buffering rule “128MB or 5 minutes” | 📄 From the source: Firehose emits an S3 object when either size or time threshold is met, trading off latency vs object count. |
| Amazon S3 | Object storage used here as the landing zone for raw logs and the location of ORC outputs. |
| CloudWatch event | AWS scheduling/trigger mechanism used here to periodically invoke the processing Lambda (Usher). |
| Schema files | 📄 From the source: definitions used to parse raw log objects into structured columns for ORC conversion. |
| ORC (Optimized Row Columnar) | Columnar file format optimized for analytics scans, used here for structured raw logs. |
| Error partition | 📄 From the source: a dedicated S3 partition where records land when schema application fails, to be reprocessed later. |
| AWS Glue crawler | Service that infers/crawls data layout and updates Glue Data Catalog tables and partitions for query engines to use. |
| Partition (data lake) | A directory-like grouping (e.g. by date/region) that limits scans and speeds up analytics queries. |
| PySpark | Python interface to Spark, used for batch processing; mentioned as a tuning target for SERP Datamart performance. |
| EC2 instance sizing | Choosing VM shapes and counts to meet compute/memory needs for Spark jobs and data processing pipelines. |
| Page swapping | OS behavior where memory pages are moved between RAM and disk; mentioned as a performance factor for pipeline tuning. |
| “Construct one search” | 📄 From the source: sessionization-style stitching of many events (requests/responses/actions) into a single logical search record in analytics. |

## TL;DR (5 bullets max)

- **Data engineering is the “bike chain”** that connects GoDaddy’s domain-search backend, ML suggestions, and analytics so the system can improve continuously at scale.
- **The hard problem is attribution across time**: connect a purchase back to searches and interactions that happened days/weeks earlier, even if the user never logged in.
- **They log everything to streaming ingestion**: services write requests/responses to Kinesis, Firehose batches to S3 (128MB or 5min), then a Lambda (“Usher”) converts to ORC and registers partitions via Glue.
- **They build a SERP Datamart** to correlate search → suggestions → carts → revenue and do TLD-level analysis (.com vs .co), feeding both BI and ML.
- **They optimize cost/latency** by checking candidate suggestion availability against “pseudo zone files” rather than registry calls for every suggested domain.

## 1. Prerequisites — concepts you need first

### 1.1 Search suggestions vs exact match availability

**What it is:** Most search systems split “exact result” (what you typed) from “suggestions” (nearby alternatives). The exact result can be checked precisely; suggestions are generated in bulk and must be filtered fast.

**Why it matters here:** 📄 From the source: GoDaddy checks registries for the exact match, but uses pseudo zone files to filter hundreds of suggested candidates down to ~40.

**How it works (tiny example):** If a model proposes `bluebikeshop.com`, `blue-bike-shop.com`, `bluebikeshop.co`, you can’t afford three registry calls per query at scale. Instead, keep a fast “unavailable set” and drop candidates present in it.

### 1.2 Instrumentation as a feedback loop

**What it is:** Instrumentation is structured logging of inputs/outputs and user actions that lets you debug, measure, and learn.

**Why it matters here:** 📄 From the source: instrumentation creates an end-to-end search map and the “search lifecycle” that trains models and supports BI.

**How it works (tiny example):** Log `query=bluebikeshop`, `suggestions=[...]`, then later log `clicked=bluebikeshop.co` and `cart_add=true`. Aggregate over many users to estimate “suggestion quality”.

### 1.3 Identity: `visitor_id` vs `shopper_id`

**What it is:** `visitor_id` is an anonymous browser identifier (cookie). `shopper_id` is an account identifier (login). Mapping ties browsing to account when possible.

**Why it matters here:** 📄 From the source: the system must reconstruct lifecycles even without login, then map to a shopper when they do log in or purchase.

**How it works (tiny example):** A cookie stores `visitor_id=v123`. Days later the user logs in as `shopper_id=s987`. From then on you can attribute earlier `visitor_id` events to `shopper_id` when building the lifecycle.

### 1.4 Streaming ingestion vs batch processing

**What it is:** Streaming ingestion captures events continuously; batch jobs periodically transform raw events into queryable datasets.

**Why it matters here:** 📄 From the source: logs go into Kinesis continuously, then every so often they’re transformed into ORC and cataloged for analytics.

**How it works (tiny example):** Events arrive one-by-one (stream). Firehose groups them into 128MB files (micro-batch). A scheduled job converts and partitions them (batch transform).

### 1.5 Columnar formats (ORC) and partitions

**What it is:** Columnar formats store data by column, making analytics queries faster when you read only a few columns. Partitions reduce how much data you scan.

**Why it matters here:** 📄 From the source: Usher converts raw objects to ORC and Glue updates partitions, which is a typical “analytics-ready” pattern.

**How it works (tiny example):** If you query only `query_text` and `purchase_amount`, columnar storage reads those columns without scanning large `payload_json` blobs. Partitioning by `dt=2026-11-29` avoids scanning other dates.

### 1.6 Datamarts for decision-making

**What it is:** A datamart is a curated, domain-specific dataset that makes it easy to answer business/product questions.

**Why it matters here:** 📄 From the source: SERP Datamart enables correlations like revenue per search and TLD-level conversion rates.

**How it works (tiny example):** Build a table keyed by `search_id` with columns like `query`, `suggestions_shown`, `clicked_domain`, `carted_domain`, `purchased_domain`, `revenue`.

## 2. The problem

📄 From the source: GoDaddy’s domain search is the entry point for customers starting a business. The experience depends on multiple systems: availability/pricing backends, ML suggestions, and data engineering.

The data engineering problem has two intertwined parts:

- **Lifecycle attribution across time:** 📄 From the source: customers can search multiple times over weeks/months, and the purchase session alone doesn’t describe what led to purchase. The system must connect earlier behavior to later purchase, even when the user never logs in.
- **Measuring and improving quality:** 📄 From the source: to train ML models and improve results, GoDaddy needs high-quality signals (search queries, suggestions shown, clicks, carts, purchases) at massive scale, and it must filter spam/threat actors to preserve service health.

Non-functional constraints implied by the post:

- **Scale:** 📄 From the source: the pipelines process **500 TB** and **1+ billion data objects** (time window not specified).
- **Latency/cost:** 📄 From the source: checking availability for hundreds of suggested domains via registries would be too slow and too expensive.
- **Global serving:** 📄 From the source: services run in multiple regions, and instrumentation should run close to the customer’s region.

## 3. The solution at a glance

```mermaid
flowchart TD
  U["Customer browser\n(serp page, visitor_id cookie)"] -->|search query| FE["Front end search UI (SERP)"]

  subgraph SearchServices["Back end search services (multi-region)"]
    AV["Exact availability checker\n(calls registries)"]
    PR["Pricing service\n(for exact match)"]
    TLD["TLD chooser\n(if no TLD provided)"]
    REC["Recommendation engine\n(ML suggestions)"]
    PZF["Pseudo zone files\n(unavailable set cache)"]
  end

  FE --> AV
  FE --> PR
  FE --> TLD
  FE --> REC
  REC --> PZF

  subgraph ObservabilityAndPipelines["Instrumentation + data engineering"]
    KDS["Kinesis streams\n(requests/responses, actions)"]
    FH["Kinesis Data Firehose\n(128MB or 5min)"]
    S3RAW["S3 buckets\n(raw log objects)"]
    USH["Usher (Lambda)\n(schema apply + ORC convert)"]
    S3ORC["S3 buckets\n(ORC outputs + error partition)"]
    GLUE["Glue crawler\n(tables + partitions)"]
    DL["Data lake tables\n(raw + curated)"]
    DM["SERP Datamart\n(search analytics tables)"]
    ML["ML training + evaluation\n(uses lifecycle signals)"]
  end

  SearchServices -->|log req/resp| KDS
  FE -->|log clicks/carts| KDS
  KDS --> FH --> S3RAW --> USH --> S3ORC --> GLUE --> DL
  DL --> DM
  DM --> ML
  DM --> SearchServices
```

In one paragraph: 📄 From the source: GoDaddy instruments the end-to-end search path (requests/responses + user actions), streams logs into Kinesis, batches them to S3, periodically converts them into ORC with schemas (via a Lambda called Usher), registers partitions via Glue, and builds the SERP Datamart so analysts and ML pipelines can correlate searches → suggestions → carts → purchases → revenue and continuously improve search.

## 4. How it works — step by step

Running example (concrete data): a customer wants a bike store domain.

- Query attempt 1: user types `bluebikeshop` (no TLD) from India.
- Query attempt 2 (a week later): user returns and types `bluebikeshop.co` (full domain).
- Purchase: user finally buys `bluebikeshop.co` after seeing it earlier.

### 4.1 User + services flow (numbered)

1. **User loads SERP** (the search page). The browser has a cookie `visitor_id=v123` (anonymous).
2. **User submits query** `q=bluebikeshop` (no TLD).
3. **TLD chooser runs**: 📄 From the source: a service picks likely TLDs based on location and interests (e.g. prioritize `.co` in this region).
4. **Exact availability check runs**: for each chosen exact candidate (`bluebikeshop.co`, `bluebikeshop.com`), the availability checker contacts registries (authoritative).
5. **Recommendation engine generates candidates**: hundreds of alternative names (e.g. `mybluebikeshop.co`, `blue-bike.co`, …).
6. **Fast availability filtering**: 📄 From the source: instead of registry calls for every candidate, the system checks pseudo zone files (unavailable list) and keeps only candidates not marked unavailable.
7. **Price/term enrichment**: the response includes registration term and prices for final suggestions plus exact match availability and price if applicable.
8. **SERP response rendered** as an ordered list by relevance (exact + ~40 available suggestions).
9. **Instrumentation logs**: 📄 From the source: zone responses, suggestions returned, request/response timings, and user actions (clicks, cart adds).
10. **User carts but doesn’t buy**: the user clicks and adds `bluebikeshop.co` to cart, then leaves.
11. **A week later, user returns** (still `visitor_id=v123`) and types `bluebikeshop.co` directly.
12. **Purchase happens**: they complete checkout. If logged in, the system has `shopper_id=s987`; if not, it still has visitor-level signals.
13. **Lifecycle construction**: 📄 From the source: the datamart/pipelines “construct one search” and associate cart/purchase signals to earlier searches so analytics and ML training see the full journey, not only the final session.

### 4.2 Sequence diagram (request + logging + processing)

```mermaid
sequenceDiagram
  participant B as Browser (visitor_id=v123)
  participant S as SERP UI + API gateway
  participant A as Availability service (registries)
  participant R as Recommender (ML)
  participant P as Pseudo zone files cache
  participant K as Kinesis streams
  participant F as Firehose
  participant O as S3 (raw logs)
  participant U as Usher (Lambda)
  participant C as S3 (ORC outputs)
  participant G as Glue crawler
  participant D as SERP Datamart

  B->>S: Search q=bluebikeshop
  S->>A: Check exact availability
  S->>R: Generate candidate suggestions
  R->>P: Filter against unavailable set
  R-->>S: Return ~40 available suggestions
  S-->>B: Render ordered results

  S->>K: Log request and response metadata
  B->>K: Log clicks and cart adds
  K->>F: Stream records
  F->>O: Deliver 128MB or 5min objects

  U->>O: Periodically scan for new objects
  U->>C: Convert to ORC, write error partition on schema failure
  G->>C: Crawl partitions, update tables
  D->>C: Build search lifecycle tables
```

## 5. Deep dive — internals

### 5.1 Pseudo zone files (fast suggestion filtering)

In simple terms: 📄 From the source: GoDaddy avoids expensive registry calls for every ML-suggested candidate domain by using a fast local dataset (“pseudo zone files”) that lists domains that are already taken, and filtering them out.

🧠 Engineering knowledge: A real “zone file” is a DNS-related concept, but here the post uses “pseudo zone files” to mean a **cache/lookup structure** that answers “is this domain known unavailable?” very quickly.

Worked example (tiny):

| Candidate | In pseudo zone file (unavailable)? | Keep? |
|---|---:|---:|
| `bluebikeshop.com` | yes | no |
| `bluebikeshop.co` | no | yes |
| `blue-bike-shop.com` | yes | no |
| `trybluebikeshop.net` | no | yes |

Design tradeoff:

- **Pros:** low latency, low cost, enables filtering hundreds of candidates in-memory or via a fast key-value lookup.
- **Cons:** the unavailable set must be kept fresh, and it may have false negatives (domain becomes taken but not yet in the pseudo zone file), so the system may still need a final check during purchase flows.

### 5.2 Instrumentation: what gets logged and why

In simple terms: 📄 From the source: GoDaddy logs the “search map” end-to-end: inputs/outputs across services plus user actions, then uses it to understand quality, reliability, and conversion.

What the source explicitly says they log:

- 📄 From the source: zone responses,
- 📄 From the source: suggestions returned,
- 📄 From the source: calls to action (clicks, cart adds, conversion),
- 📄 From the source: customer mapping (ID to the actual shopper).

A practical event schema (illustrative, not claimed as GoDaddy’s exact schema):

```json
{
  "ts": "2026-11-29T10:03:12Z",
  "visitor_id": "v123",
  "shopper_id": null,
  "request_id": "req-abc",
  "query": "bluebikeshop",
  "geo_region": "ap-south-1",
  "exact_candidates": ["bluebikeshop.com", "bluebikeshop.co"],
  "suggestions_shown": ["bluebikeshop.co", "trybluebikeshop.net"],
  "latency_ms": 120
}
```

🧠 Engineering knowledge: If you don’t log both “what you showed” and “what the user did next”, you can’t compute reliable training labels (click-through, add-to-cart rate) or do causal evaluation of experiments.

### 5.3 Identity mapping: `visitor_id` and `shopper_id`

In simple terms: 📄 From the source: a cookie `visitor_id` can track a browsing user; when the user logs in, a `shopper_id` can be used to connect searches to purchases and build the full lifecycle.

Why two IDs exist:

- `visitor_id`: exists even without authentication, so it captures the decision journey across anonymous sessions.
- `shopper_id`: stable account identity used for purchases and logged-in behavior.

Worked example: lifecycle stitching (illustrative):

| Time | ID context | Event |
|---|---|---|
| Day 0 | `visitor_id=v123` | Search `bluebikeshop`, add `bluebikeshop.co` to cart |
| Day 7 | `visitor_id=v123` | Search `bluebikeshop.co` exact |
| Day 7 | `visitor_id=v123`, `shopper_id=s987` | Login then purchase `bluebikeshop.co` |

Lifecycle association rule (conceptual):

- If `shopper_id` exists at purchase time, attach preceding `visitor_id` events within a window to the same lifecycle record.

💭 Assumption / hypothetical: A common implementation is a “mapping table” that records `visitor_id -> shopper_id` once observed, and backfills recent events for analytics.

### 5.4 SERP Datamart (GoDaddy-internal)

In simple terms: 📄 From the source: the SERP Datamart is a GoDaddy-internal analytics layer that ingests SERP-related interactions and produces tables that answer questions like “revenue per search” and “conversion by TLD”.

What it “listens to” (as written in the post):

- 📄 From the source: GoDaddy endpoints related to **Domain Find** and **Domain Search**.

🧠 Engineering knowledge: This likely means those endpoints produce logs/events that the datamart consumes, not that the datamart sits in the request path.

A concrete “datamart-style” output table design (illustrative):

| Column | Type | Meaning |
|---|---|---|
| `search_id` | string | Unique ID for a logical search (stitched from multiple events). |
| `visitor_id` | string | Anonymous visitor identity. |
| `shopper_id` | string/null | Logged-in identity if known. |
| `query` | string | Search term/domain typed. |
| `exact_domain` | string | Exact match candidate displayed. |
| `suggestions` | array<string> | Suggested domains shown on SERP. |
| `clicked_domain` | string/null | Domain clicked from results. |
| `carted_domain` | string/null | Domain added to cart. |
| `purchased_domain` | string/null | Domain purchased, if any. |
| `revenue_usd` | number/null | Revenue attributed to that purchase/search. |
| `tld` | string | TLD for analysis (`com`, `co`, …). |

Performance tuning mentioned by the source:

- 📄 From the source: EC2 sizing,
- 📄 From the source: PySpark configs,
- 📄 From the source: caching + page swapping.

🧠 Engineering knowledge: Spark performance often bottlenecks on shuffles (group-bys/joins), memory pressure, and small-file overhead in data lakes; the post’s tuning list is consistent with those failure modes.

### 5.5 Usher (GoDaddy-internal Lambda)

In simple terms: 📄 From the source: Usher is a GoDaddy-named AWS Lambda that helps deploy instrumentation artifacts in the closest region and is also invoked on a schedule to process S3 log objects into ORC.

Two roles described in the post:

- **Regional deployment for instrumentation:** “deploy the required artifacts and infrastructure in the region closest to the customer”.
- **Processing orchestrator:** invoked periodically to find new S3 objects, apply schemas, and convert to ORC.

🧠 Engineering knowledge: The “deploy nearest artifacts” behavior sounds like a control-plane action (setting up stream delivery, schemas, buckets, or configs per region). The “ORC conversion” behavior is data-plane batch processing. In many systems these roles are separated for safety, but the post uses one internal name (Usher) for both responsibilities.

Visual: pipeline scheduler view (conceptual)

```mermaid
flowchart LR
  CW["CloudWatch schedule\n(every 10 min)"] --> USH["Usher (Lambda)"]
  USH -->|"list new objects"| RAW["S3 raw prefix\n(region/date)"]
  USH -->|"apply schema + convert"| ORC["S3 ORC prefix\n(region/date)"]
  USH -->|"schema missing"| ERR["S3 error partition"]
```

### 5.6 Kinesis streams and Firehose buffering

In simple terms: 📄 From the source: every service writes logs to Kinesis; Firehose buffers them into larger files so S3 doesn’t get overwhelmed by tiny objects, and so downstream jobs can scan efficiently.

Why buffering matters:

- If you wrote every event as one S3 object, you’d create an enormous object count and high per-request overhead.
- 📄 From the source: Firehose emits objects at **128MB or 5 minutes**, which is a typical micro-batching strategy.

Worked example (small math):

💭 Assumption / hypothetical: Suppose the system produces 50 MB/min of logs in a region.

- The “5 minutes” threshold yields \(50 \times 5 = 250\) MB, which would exceed the 128MB threshold.
- So in practice Firehose would cut files around 128MB (size threshold), producing ~2 files per 5 minutes for that region.

### 5.7 Schema application → ORC → Glue partitions

In simple terms: 📄 From the source: raw logs are converted into structured columnar ORC files using schema files; records that don’t match a schema go to an error partition; Glue crawls ORC outputs to expose them as queryable tables and partitions.

Why schema-on-write (ORC conversion) helps:

- Schema validation catches malformed events early.
- Columnar storage makes BI and model feature pipelines cheaper/faster.
- Partitions keep queries from scanning irrelevant data.

Error partition purpose:

- 📄 From the source: if Usher can’t apply a schema, it doesn’t drop the data; it routes it to an error partition for later correction, preventing silent data loss.

Visual: “happy path” vs “schema failure” (conceptual)

```mermaid
flowchart TD
  RAW["Raw S3 object\n(unstructured / semi-structured)"] --> USH["Usher schema apply"]
  USH -->|"schema ok"| ORC["ORC file written\n(partitioned prefix)"]
  USH -->|"schema missing or mismatch"| ERR["Error partition\n(quarantine)"]
  ORC --> GLU["Glue crawler updates\ncatalog + partitions"]
```

### 5.8 “Construct one search” (turning events into a lifecycle record)

In simple terms: 📄 From the source: downstream pipelines take raw logs from different APIs and signals, then build a single logical “search” record and attach cart/purchase outcomes.

🧠 Engineering knowledge: This is usually a **sessionization + join** problem:

- group events by identity (`visitor_id`, `shopper_id`) and time windows,
- identify boundaries between distinct searches,
- join impression-like events (“suggestions shown”) with action events (“clicked”, “carted”, “purchased”),
- output a “fact table” keyed by `search_id`.

Worked example logic (illustrative):

1. Group all events by `visitor_id=v123`.
2. For each event, assign it to a `search_id` based on nearest preceding “search request” within 30 minutes.
3. When a purchase happens, attach it to the most recent carted domain search, possibly with a longer window (days) if the product behavior supports it.

💭 Assumption / hypothetical: The post doesn’t state exact time windows or matching rules; these are common approaches for lifecycle construction.

## 6. Scaling & performance math

📄 From the source: the system processes **over 500 TB** of **over 1 billion data objects** (time window not specified).

### 6.1 Average object size (bounded by the source numbers)

We can compute an average size per object without assuming a time window:

\[
\text{avg object size} \approx \frac{500\ \text{TB}}{1{,}000{,}000{,}000} \approx 500\ \text{KB/object}
\]

📄 From the source: Firehose emits files at **128MB** or **5 minutes**. If the “objects” referred to include these Firehose-delivered files, then an average of 500KB suggests the “1B objects” are likely smaller logical records (events) rather than only the final S3 files. The post doesn’t clarify, so treat this as a scale indicator, not a precise storage model.

### 6.2 Small-files pressure (why batching + ORC matter)

💭 Assumption / hypothetical: Suppose the pipeline ultimately stores 500 TB in S3 as 128MB objects.

- Objects \( \approx \frac{500\ \text{TB}}{128\ \text{MB}} \approx \frac{500 \times 1024 \times 1024}{128} \approx 4{,}096{,}000\) objects.

That’s millions of objects—manageable, but only if partitioning is sensible and the compute layer is tuned to avoid listing/scanning overhead. This motivates:

- 📄 From the source: buffering into larger chunks (Firehose),
- 📄 From the source: converting to ORC (efficient scans),
- 📄 From the source: tuning Spark/EC2/caching (SERP Datamart performance).

### 6.3 Bottleneck: joining and sessionization at scale

🧠 Engineering knowledge: The expensive part of lifecycle analytics is rarely just reading logs; it’s the **joins/group-bys** needed to stitch:

- requests/responses across microservices,
- user actions (click/cart/purchase),
- identity mapping (`visitor_id` to `shopper_id`),
- and long time windows (weeks).

That implies heavy shuffle workloads in Spark-like systems, which aligns with the post’s mention of PySpark configs, EC2 sizing, and memory/page-swapping tuning.

### 6.4 What changes at 10x / 100x scale

At 10x scale (hypothetical), you typically hit:

- metadata and listing overhead in S3 and Glue partition counts,
- Spark shuffle spill to disk (page swapping),
- longer SLA windows for batch processing, making “freshness” worse.

At 100x scale (hypothetical), you likely need:

- stricter event schemas and evolution rules (to reduce error partition load),
- incremental processing (avoid reprocessing full history),
- more aggressive partition strategies (by date/hour/region/service),
- and possibly streaming feature computation for near-real-time feedback.

## 7. Design decisions & alternatives

Comparison (conceptual, not claiming GoDaddy evaluated all of these explicitly):

| Decision area | Choice in the post | Why it fits here | Common alternatives | Tradeoffs |
|---|---|---|---|---|
| Ingestion | Kinesis streams + Firehose | Managed AWS-native ingestion and delivery to S3; easy regional setup | Kafka, Pulsar, direct-to-S3 | Kafka gives more control but higher ops burden; direct-to-S3 often creates tiny-file problems |
| Storage format | ORC | Columnar analytics-friendly format | Parquet, Delta/Iceberg/Hudi table formats | Parquet is more common; table formats add ACID/time travel but more complexity |
| Availability checks for suggestions | Pseudo zone files (unavailable set) | Fast and cheap filtering of hundreds of candidates | Registry calls for each candidate; cached registry responses | Registry calls are accurate but expensive/slow; cache staleness is a risk |
| Analytics layer | SERP Datamart | Domain-focused, queryable tables for BI + ML | General data lake only; OLAP warehouse | Datamarts simplify business queries but require ongoing ownership and definitions |
| Global deployment | Multi-region instrumentation with “Usher” | Keeps data capture close to users and reduces latency | Single central region | Central simplifies ops but increases latency and cross-region transfer |

When to choose what:

- Choose **pseudo zone file filtering** when suggestion candidates are large and registry calls are a dominant cost/latency driver.
- Choose **ORC/Parquet + partitions** when you need large-scale analytics scans and model feature generation.
- Choose **datamarts** when many teams need consistent “source of truth” metrics (conversion, revenue per search, TLD-level breakdowns).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Firehose delivery lag or failure | Lag metrics, missing S3 objects, error logs | Missing raw data leads to incomplete lifecycle and broken metrics | Replay from Kinesis retention (if configured), re-drive to S3 | Capacity planning, alarms on delivery errors, multi-AZ resilience |
| Schema mismatch causes many records in error partition | Spike in error-partition volume | Analytics freshness drops; gaps in downstream tables | Patch schema files and reprocess quarantined data | Schema evolution policies, contract tests between producers and schemas |
| Glue crawler misses partitions or corrupt catalog | Partition counts stale, query failures | BI dashboards and jobs fail or scan more data than needed | Re-run crawler, repair partitions, rebuild catalog entries | Stable partition naming, crawler scheduling, validation checks |
| Spark jobs for SERP Datamart slow down (spill/page swap) | Job runtime metrics, executor OOMs, disk spill | Delayed reports and model training signals | Tune executors, adjust instance type, rerun job | 📄 From the source: calibrate EC2 sizing, PySpark configs, caching |
| Pseudo zone files go stale | Sudden mismatch between “available” suggestions and purchase-time reality | User sees suggestions that are no longer available | Refresh pseudo zone files, add final availability validation step | Regular refresh cadence, fallback checks for high-value actions |
| Threat actor traffic not filtered | Elevated error rates, latency spikes | Customer experience degraded; cost spikes | Add/adjust rules, throttle suspicious traffic | 📄 From the source: instrumentation + categorization for filtering |
| Identity mapping breaks (`visitor_id` to `shopper_id`) | Drop in attributed conversions, anomalies in lifecycle tables | Under-counting conversion and poor training labels | Backfill mapping, re-run lifecycle stitching | Strong ID propagation, privacy-safe joining rules, monitoring attribution rates |

## 9. Critical evaluation

Strengths (based on what’s in the post):

- 📄 From the source: clear focus on **lifecycle attribution** (hard, high-impact).
- 📄 From the source: end-to-end instrumentation, enabling both reliability engineering and ML improvement.
- 📄 From the source: pragmatic cost/latency tradeoff via pseudo zone files.
- 📄 From the source: strong data platform patterns (stream ingestion → S3 → columnar → Glue → datamart).

Gaps / questions the post leaves open (important in real systems):

- **Time windows and correctness:** The post doesn’t define how long they link earlier searches to purchases or how they handle multiple candidate searches.
- **Privacy and compliance:** Identity mapping across sessions needs careful privacy controls; the post doesn’t discuss it.
- **Dual role of Usher:** Combining “regional deployment” and “data processing” under one named Lambda suggests a broad responsibility; in practice you may split control-plane from data-plane for safety and least privilege.
- **Data freshness expectations:** The schedule mentions 10-minute invocations but 2-hour object checks; this may be fine for analytics, but the desired freshness for ML feedback loops isn’t stated.

## 10. Interview angle (Staff / Principal)

How to present this design succinctly:

- Start with the product goal: “domain search suggestions that convert”.
- Explain the hard problem: “link purchases back to earlier searches across anonymous sessions”.
- Present the architecture: “instrument everything → stream ingestion → data lake tables → SERP datamart → ML + BI feedback loops”.
- Highlight the cost/latency optimization: “pseudo zone files avoid registry calls for suggestions”.
- Close with operations: “schema evolution, error partitions, Spark tuning, threat filtering”.

Follow-up questions (with model answers):

1) **How would you “construct one search” from logs?**  
<details><summary>Answer</summary>
Use a search-request event as an anchor, group by identity (`visitor_id` and/or `shopper_id`), and assign subsequent impressions/clicks/cart actions to the nearest preceding request within a bounded session window (e.g. 30 minutes). If you need cross-session attribution (days), define explicit linking rules (cart persistence, saved items, or last-touch within a longer window), and measure ambiguity rates.</details>

2) **Why use pseudo zone files instead of registry calls for all suggestions?**  
<details><summary>Answer</summary>
Registry calls per candidate explode cost and latency. A fast “unavailable set” lets you filter hundreds of candidates quickly. You accept some staleness risk, but you can mitigate by refreshing frequently and validating availability before checkout.</details>

3) **What’s the biggest scaling bottleneck in this pipeline?**  
<details><summary>Answer</summary>
Joining and sessionizing at scale: stitching events across services, identities, and time windows creates expensive shuffles in Spark. Small-file/partition explosion can also hurt. That’s why you tune EC2 sizing, executor memory, caching, and partition strategies.</details>

4) **How do you prevent silent data loss when schemas evolve?**  
<details><summary>Answer</summary>
Use explicit schema versioning, contract tests for producers, and an error partition/quarantine path (as described in the post). Monitor error-partition volume and reprocess after schema fixes. Prefer additive schema changes and backward-compatible parsing.</details>

5) **How would you use instrumentation to fight threat actors?**  
<details><summary>Answer</summary>
Log per-request metadata (rate, IP/device fingerprints, abnormal query patterns), classify traffic, and apply throttling/blocks. Keep a feedback loop so detections are measurable (false positives/negatives) and tie back to service health metrics (latency/error rates).</details>

Common mistakes candidates make:

- Confusing “logging” with “analytics-ready datasets” (you still need schema, format, partitions, and lifecycle stitching).
- Ignoring identity mapping complexity (anonymous to logged-in association, ambiguity, privacy).
- Treating availability filtering as purely ML (it’s a systems + data problem).

## 11. Key insights & reusable patterns

- **Lifecycle > session:** Measure journeys across time, not just the final session that contains purchase.
- **Show → react → learn loop:** Record what you showed (impressions) and how users reacted; that’s the foundation for ML improvement.
- **Stream-in, batch-curate:** Continuous capture + periodic transformation into columnar datasets is a common, effective architecture.
- **Quarantine bad data:** Error partitions avoid silent loss and let you fix schemas safely.
- **Cache expensive truth:** Use fast local datasets (pseudo zone files) to avoid repeated expensive external checks.

## 12. Common misconceptions

- “If we log purchases, we know what worked.”  
No: you also need the *context* (what was searched, what suggestions were shown, what was clicked) to learn and improve.

- “A datalake automatically gives you good analytics.”  
No: without consistent schemas, partitioning, lifecycle stitching, and clear definitions, you get expensive and inconsistent results.

- “Suggestion availability is just a search problem.”  
It’s a systems cost/latency problem too, because external truth sources (registries) are slow and costly at suggestion scale.

## 13. Revision cheat sheet

- **Exact match**: check registries, return availability + price.
- **Suggestions**: ML generates hundreds → filter via pseudo zone files → show ~40 available.
- **Lifecycle**: instrument query + results + actions; stitch across sessions with `visitor_id` and `shopper_id`.
- **Pipelines**: Kinesis → Firehose (128MB or 5min) → S3 raw → Usher (schema + ORC) → Glue partitions → SERP Datamart.
- **Ops**: monitor schema errors, Spark spill, Glue partitions, threat traffic, attribution rate.

## 14. Self-test questions

1) Why is “purchase session only” an incomplete view of customer behavior in domain search?  
<details><summary>Answer</summary>
Because a customer can search, compare, and decide over days/weeks, and may purchase later without repeating all the earlier actions in the final session.</details>

2) What two kinds of data do you need to train/improve a suggestion model from logs?  
<details><summary>Answer</summary>
You need exposure data (what suggestions were shown) and reaction/label data (clicks, cart adds, purchases) to compute outcomes per suggestion.</details>

3) What does the Firehose buffering rule “128MB or 5 minutes” accomplish?  
<details><summary>Answer</summary>
It micro-batches streaming records into S3 objects large enough for efficient processing while keeping data reasonably fresh for downstream jobs.</details>

4) Why convert raw logs into ORC (columnar) instead of querying raw JSON logs directly?  
<details><summary>Answer</summary>
Columnar formats speed up analytics scans, reduce IO, and pair well with partitioning and schema enforcement for reliable downstream processing.</details>

5) What is the operational purpose of an error partition?  
<details><summary>Answer</summary>
It quarantines records that fail schema application so you don’t silently drop data, and you can reprocess after fixing schemas.</details>

6) What’s the key tradeoff in pseudo zone file filtering?  
<details><summary>Answer</summary>
You trade some freshness/accuracy risk for major latency/cost reduction by avoiding registry calls for every candidate suggestion.</details>

7) What’s likely to be the biggest compute bottleneck when building the search lifecycle table?  
<details><summary>Answer</summary>
Large joins and group-bys (sessionization, identity mapping, impression-to-action matching) which cause heavy shuffles and spill in Spark-like systems.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | “Search Data Engineering: The Bike Chain of Search” | Title |
| Intro: domain search importance | Domain search is the main entry point for customers starting a business | 📰, §2 |
| 3 pillars | Back end engineering, recommendation engine (ML), data engineering | 📰, Keywords, §2 |
| Motivation | Data engineering in search is less documented | 📰, §11 |
| Scale claim | “process over 500 terabytes of over 1 billion data objects” | 📰, §2, §6 |
| Bike chain analogy | Data engineering connects/powers the “wheels” | 📰, §11 |
| Front end scenario: available | Exact check + personalized suggestions + ordered results | 📰, §4 |
| Front end scenario: taken | Show expected acquisition cost and recommend alternatives | 📰 |
| Lifecycle definition | Associate actions across weeks/months, even without login | 📰, Keywords, §2, §4 |
| Example in lifecycle | User returns later and types previously seen available domain | 📰, §4 running example |
| Lifecycle instrumentation bullets | Instrument search, experience offered, and reaction | 📰, §5.2 |
| Back end search components | Multiple services: availability, pricing, TLD selection | 📰, §3 diagram, §4 |
| Suggestions not registry-checked | Suggestions aren’t checked with registries for speed/cost | 📰, §5.1 |
| Pseudo zone files | Filter out unavailable domains using pseudo zone files | 📰, Keywords, §5.1 |
| Candidate volume and final list | Hundreds of candidates → ~40 available suggestions | 📰, TL;DR, §4, §5.1 |
| Instrumentation logs list | Zone responses, suggestions, calls to action, mapping | 📰, §5.2 |
| Threat actor filtering | Instrumentation helps filter spammy actors | 📰, §8, §10 |
| Performance measurement | Instrumentation measures response times, detects unusual scenarios | 📰, §5.2, §8 |
| Personalization via IDs | Use cookie `visitor_id`, map to `shopper_id` when logged in | 📰, Keywords, §5.3 |
| SERP Datamart definition | Datamart stores interactions and provides analytics | 📰, Keywords, §5.4 |
| SERP Datamart inputs | Listens to endpoints related to Domain Find and Domain Search | 📰, §5.4 |
| SERP Datamart outputs | Correlations: revenue per search, carted domains, TLD conversion | 📰, §5.4 |
| Optimizations list | Tune EC2 sizing, PySpark params, caching/page swapping | 📰, §5.4, §8 |
| Multi-region deployment | Services deployed in multiple regions globally | 📰, §3 diagram |
| Usher purpose (regional) | Lambda “Usher” deploys artifacts closest to customer | 📰, Keywords, §5.5 |
| Collection: Kinesis | Services write requests/responses to Kinesis streams | 📰, §3, §5.6 |
| Collection: Firehose buffers | Firehose buffers 128MB or 5 minutes | 📰, §3, §5.6, §6 |
| Collection: S3 landing | Firehose delivers logs to S3 buckets | 📰, §3 |
| Processing: schedule | CloudWatch invokes Usher every 10 mins; every 2 hours checks S3 | 📰, Keywords, §5.5 |
| Processing: ORC conversion | Apply schemas and convert to ORC | 📰, Keywords, §5.7 |
| Processing: error partition | If schema can’t be applied, write to error partition | 📰, Keywords, §5.7, §8 |
| Glue crawler | Crawls ORC, creates/updates table and partitions | 📰, Keywords, §5.7 |
| Datamart build | Pipelines consume raw logs to create DataMart | 📰, §3 diagram, §5.4 |
| Lifecycle completion | Construct one search, associate cart/purchase signals | 📰, §5.8 |
| Conclusion: differentiation | Data engineering in domains search is a differentiator | 📰, §11, §9 |

## References

- `https://www.godaddy.com/resources/news/search-data-engineering` (original article URL, accessed via local cache)
- `https://docs.aws.amazon.com/firehose/` (Kinesis Data Firehose product docs)
- `https://docs.aws.amazon.com/kinesis/` (Kinesis Data Streams product docs)
- `https://docs.aws.amazon.com/s3/` (Amazon S3 product docs)
- `https://docs.aws.amazon.com/lambda/` (AWS Lambda product docs)
- `https://docs.aws.amazon.com/glue/` (AWS Glue and Glue crawler docs)
