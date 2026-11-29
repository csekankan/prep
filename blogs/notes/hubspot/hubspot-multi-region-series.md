# HubSpot’s Journey to Multi-Region (5-part series) — Explained

> **Source:** [Part 1 — Our Journey to Multi-Region, An Introduction](https://hubspot.engineering/blog/developing-an-eu-data-center/) · [Part 2 — Our Journey to Multi-Region, Routing API Traffic](https://hubspot.engineering/blog/routing-api-traffic/) · [Part 3 — Our Journey to Multi-Region, VTickets, Hublet-Compatible MySQL Auto-Increment](https://hubspot.engineering/blog/our-journey-to-multiregion-vtickets/) · [Part 4 — Our Journey to Multi-Region, Cross Datacenter MySQL Data Replication](https://product.hubspot.com/blog/mysql-data-replication) · [Part 5 — Our Journey to Multi-Region, Supporting Cross-Region Kafka Messaging](https://product.hubspot.com/blog/kafka-aggregation) · HubSpot · Mar–Jul 2022
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** Images from the sources were not captured in the local cache. Any diagrams referenced as “View full screen” are recreated here from the text and explained.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

### Part 1 — Introduction (why multi-region, what “Hublets” are)

📄 From the source: Before July 2021, HubSpot ran its platform in a single AWS region (`us-east-1`), spread across 3 availability zones. In July 2021, HubSpot launched an EU data center, and that launch was the result of a year-long effort to redesign the platform for multi-region.

📄 From the source: The project scale was huge: **10,000+ pull requests**, contributions from **nearly all 1,000+ engineers**.

📄 From the source: HubSpot started with four goals:
- **Data location control**: customers should control where their data is processed and stored.
- **Performance**: customers outside the US should see lower latency (today every frontend API call round-trips to `us-east-1`).
- **Failure isolation**: avoid “one region outage takes down 100% of customers”.
- **Easier scaling**: scale the platform by adding independent capacity, rather than stretching a single region forever.

📄 From the source: They chose a “pod architecture”, but to avoid confusion with Kubernetes “Pods” they introduced a HubSpot-specific name: **Hublet**. A Hublet is “a full copy of the HubSpot platform” that serves a subset of customers.

📄 From the source: Hublet guardrails:
- Each Hublet runs a full platform copy (infra, databases, backend systems).
- Each Hublet lives in a single AWS region; backups replicate to a secondary region.
- Hublet names are geographic + number (e.g., `na1`, `eu1`, eventually `na2`, `eu2`, …).
- External traffic routes via **Hublet-specific DNS** (example given: EU customers use `app-eu1.hubspot.com` which calls `api-eu1.hubspot.com`).
- Each Hublet gets its own AWS account + VPC.
- Databases are locked down at the network level to prevent cross-Hublet traffic by accident.
- Hublets should not communicate or depend on each other “to the extent possible”.
- Secrets are Hublet-unique and stored only inside that Hublet.
- Each HubSpot account lives in exactly one Hublet, chosen at creation time (no “half in EU, half in US”).
- Existing infrastructure becomes `na1`, so existing customers start on `na1`.

📄 From the source: Trade-offs they accept (for now):
- A region-level outage still causes downtime for customers in that region (Hublets isolate blast radius, they don’t eliminate it).
- Customers must choose one account location; global companies won’t get low latency for every employee.

📄 From the source: They took an incremental approach: first milestone was launching `eu1`, and doing the one-time work to “Hublet-ize” systems so future Hublets are easier.

### Part 2 — Routing API Traffic (how `api.hubapi.com` stayed global without breaking customers)

📄 From the source: HubSpot exposes a public API on a global domain: `api.hubapi.com`. Requests authenticate via **OAuth tokens** or a HubSpot API key (**hapikey**).

📄 From the source: Multi-region makes this tricky: US customers’ API calls should go to `na1`; EU customers’ calls should go to `eu1`. The “simple” idea—split the domain into `api-na1.hubapi.com` and `api-eu1.hubapi.com`—would require every external developer to change code, effectively breaking existing integrations.

📄 From the source: They explicitly avoided “tangling” this big infrastructure project with a separate ecosystem-wide migration. (They call out “detangling” as a key lesson: don’t block the EU launch on tangential work.)

📄 From the source: A central router (in the US) that inspects each request and forwards it to the right Hublet would functionally work, but it fails their goals:
- **Performance**: EU calls would hairpin through the US (hundreds of ms extra latency).
- **Reliability**: the router becomes a global point of failure.
- **Data localization**: EU API calls (which can contain PII) would transit the US.

📄 From the source: They noticed they already run all incoming API traffic through **Cloudflare** (for DDoS protection and WAF). They used **Cloudflare Workers** (code running at the edge) to implement a “thin facade” for `api.hubapi.com`:
- The Worker runs in Cloudflare’s **250+ edge data centers**.
- It decides the target Hublet and forwards the request to `api-na1.hubapi.com` or `api-eu1.hubapi.com`.
- To avoid adding latency and failure modes, the Worker should make the routing decision **without any network calls**, based only on request data.

📄 From the source: To make that possible, HubSpot embedded the Hublet identity into new API keys and OAuth tokens. Tokens created before the change are treated as `na1`.

📄 From the source: After QA testing, they shipped to production, and for **more than a year** all `api.hubapi.com` API calls have flowed through this Worker.

📄 From the source: One implementation gotcha: the Worker initially changed the URL / host when forwarding, which broke endpoints that do **signature validation** (clients sign `api.hubapi.com`, but the backend saw `api-na1.hubapi.com`). Fix: use Cloudflare’s `resolveOverride` so the request routes to the right origin without changing the Host header.

📄 From the source: Longer term, they still want to move traffic off `api.hubapi.com` onto more granular domains to use Cloudflare features like Regional Services and Geo Key Manager for stronger data localization.

### Part 3 — VTickets (globally unique auto-increment IDs across isolated Hublets)

📄 From the source: HubSpot has a large MySQL footprint built on **Vitess** (a MySQL clustering system): **~5,000 tables** across **800+ MySQL databases** (Vitess “keyspaces”). **75%** of those keyspaces have at least one table using an **auto-increment primary key**.

📄 From the source: Hublets replicate the entire MySQL/Vitess topology per Hublet. That is great for isolation and scaling, but it breaks a hidden assumption: auto-increment counters are independent per MySQL server. Without coordination, two Hublets can both create `id=123` in the same logical table (e.g., a `Files` table in `na1` and in `eu1`).

📄 From the source: “Why do we care if Hublets are isolated?” Because some IDs must be globally unique (example: HubSpot customer IDs), especially for centralized internal systems like billing. Also, future **Hublet migrations** (copying data from `na1` to `eu1`) would hit unique key violations if IDs collide.

📄 From the source: Replacing auto-increment everywhere (e.g., moving thousands of tables to UUIDs) was tempting, but would “tangle” the EU launch with many other migrations. So they built a cross-datacenter ID system that preserves auto-increment semantics: **VTickets**, an extension to Vitess.

📄 From the source: Constraints VTickets must satisfy:
1. Not impact write latency
2. Keep working when other data centers are down/unreachable
3. Preserve MySQL auto-increment behavior, especially **monotonicity**
4. Conserve ID space (many tables use **32-bit IDs**)

📄 From the source: Why not Vitess Sequences? It can generate unique IDs but relies on a single, unsharded database in one datacenter, so EU inserts would call NA: bad for latency/reliability, and also Hublets have separate Vitess topologies.

📄 From the source: How VTickets hooks in:
- **VTGate** (Vitess proxy) can rewrite queries and already has a concept of generating IDs for sharded databases.
- HubSpot adds a configuration (**VSchema**) indicating which tables need VTickets.
- VTGate annotates inserts that need a VTicket.
- **VTTablet** (sidecar per MySQL instance) sees the annotation and replaces it with a generated ID before the query reaches MySQL, so MySQL doesn’t generate anything.

📄 From the source: They track the “highest issued ID” (“high watermark”) in **ZooKeeper** per database/table (example: `Users/names` highest is 100). A service increments that watermark to allocate IDs.

📄 From the source: The naive “call the VTicket service per insert” preserves monotonicity but adds latency and a single point of failure.

📄 From the source: Improved design: two layers + caching.
- A single **global VTickets service** backed by ZooKeeper.
- A **datacenter-level VTickets service** in each datacenter that caches batches from global.
- Database primaries also keep an in-memory cache and refill asynchronously, so inserts don’t block.

📄 From the source: Cache sizing was the hardest operational part. First they tried sizing by “database performance class” (small/medium/large), but it didn’t correlate well with insert rates and didn’t vary by table. They moved to **QPS-based sizing**:
- Track insert QPS per table over the last 15 minutes.
- Use an **exponentially weighted average** to set batch sizes and refill thresholds.

📄 From the source: Outcomes:
- Some high-insert databases maintain a cache size of **6 million IDs**.
- They’ve seen a single table request “several million IDs in one go”; other tables fluctuate from **200 to 5k**.
- VTickets has run on **800+ production databases** for **over a year**, supporting databases doing **tens of thousands of inserts/sec**.

📄 From the source: They quantify reliability vs ID burn:
- With ~15 minutes of IDs in memory and one primary swap/day, they “burn” **1.04%** more IDs (15/1440).
- With two swaps/day and 30 minutes cached, they burn **4.16%** more IDs (60/1440).
- With one swap every two days and 15 minutes cached, burn is **0.52%** more IDs (15/2880).

### Part 4 — Cross-datacenter MySQL replication (making some datasets global)

📄 From the source: As Hublets rolled out, HubSpot found “happy path” violations: some use cases require **global data** shared across Hublets. Example: an app marketplace where integrators create/update/delete apps via API; customers expect a single global marketplace, not per-Hublet copies.

📄 From the source: They found “a few dozen” global-data use cases. The simplest approach—one central NA database for all reads/writes—works functionally but is slow/unreliable for EU reads.

📄 From the source: They dug into characteristics and found global-data use cases are:
- relatively small datasets
- low write volume
- can tolerate stale reads

📄 From the source: Chosen approach:
- **All writes** go to a central database in North America (NA).
- Writes are **replicated asynchronously** to other Hublets.
- Other Hublets do **local reads**, improving performance/reliability.

📄 From the source: Mechanics: use MySQL native replication with `replicate-do-table` (replica only applies changes for specified tables).

📄 From the source: HubSpot intentionally does **not** set up direct cross-datacenter replication connections. Instead, they distribute filtered binlogs via a **cross-account S3 bucket** to preserve isolation and reduce operational complexity.

📄 From the source: On the NA side, they run a replicate-do-table configured “mini-replica” with a cron job that uploads binlogs. They call this the **binlog processor**.
- Binlogs are **timestamped**, **md5’d**, **compressed**, and uploaded.
- Uploads include a “well known” **meta index** file tracking file ordering.
- Filtered binlogs are “pretty small and compress well”.

📄 From the source: On destination Hublets, a cron job reads the meta index and applies unseen binlogs using `mysqlbinlog`. (“That’s basically it!”)

📄 From the source: Error/corruption handling:
- MySQL replication with **GTIDs** handles many duplicate transaction cases.
- Still, missing files, replication bugs, or unintended writes can happen.
- Destinations can request a **table dump** from the source via cross-datacenter HTTP.
- Dumps are represented as special meta-index entries.
- To create a dump: pause replication, flush binlogs, lock tables, run `mysqldump`.
- Restore uses a **shadow table** and an atomic `RENAME` swap.
- They do GTID comparisons to ensure destinations don’t go backwards, and deduplicate dump requests.
- Side effect: while dumping, replication to other DCs pauses, causing a temporary “freshness” spike.

📄 From the source: Schema migrations:
- Basic `ALTER TABLE` statements replicate automatically.
- HubSpot uses **gh-ost** for most online migrations (shadow table + backfill + cutover).
- To support gh-ost, they replicate tables following the gh-ost naming convention so destinations see the same operations.
- They redefine “cutover” for global tables to require application-level backward compatibility until all DCs are migrated; enforced in tooling.
- A bug in `mysqlbinlog` with gh-ost and `DEFAULT CURRENT_TIMESTAMP` columns has been the primary reason they needed dumps.

📄 From the source: Adding new tables to replication is non-trivial because tables often already exist.
Their process:
1. Restore the binlog processor from a main-cluster backup (the new table’s on-disk state is inconsistent otherwise).
2. Upload a special “mandatory” dump of all tables; destinations must apply it. They track table sets in the meta index and a special table in the stream.
3. After that, update permissions to prevent writes to the replicated table.

📄 From the source: The system has run for over a year and is widely adopted. Biggest issues have been **table growth** impacting freshness restore speed; they’re working on ideas.

### Part 5 — Cross-region Kafka messaging (aggregating and deaggregating a few topics)

📄 From the source: Kafka is core at HubSpot. As of July 2022: **~4,000 topics** across **80 clusters**.

📄 From the source: Hubletization plan for Kafka: copy each Kafka cluster per Hublet and copy each topic per Hublet. Apps produce/consume locally by default, so isolation, performance, and data localization “just work” without changing application code.

📄 From the source: But some systems are centralized, not Hubletized. Example: HubSpot’s internal **billing system** only runs in `na1` and manages billing for all customers globally (simpler integrity for billing data and general ledger).

📄 From the source: This creates two Kafka problems:
- Apps in `eu1` can’t see billing events produced in `na1`.
- Billing consumers in `na1` can’t see events produced in `eu1` that billing needs.

📄 From the source: They considered existing cross-cluster tools (Kafka MirrorMaker, Confluent Replicator) but decided the number of use cases and volume were low enough that it wasn’t worth new dependencies. They built a simple in-house aggregation system using existing building blocks.

📄 From the source: Aggregation (many Hublets → one centralized consumer):
- For a topic like `trial-events` that exists per Hublet, create an `trial-events-aggregated` topic that exists only in `na1` and contains the union of messages.
- Run an **aggregation consumer** in each Hublet that consumes the local topic and sends message batches to a **Kafka aggregation API** in `na1` (one cross-Hublet call).
- The API produces the batch to the aggregated topic.
- They used an API hop instead of producing directly due to cross-Hublet network/credential guardrails; API calls are “the recommended way”.
- The aggregation consumer isn’t latency sensitive and can retry indefinitely; offsets allow at-least-once retry behavior.
- They attempt to preserve message order in the aggregated topic.

📄 From the source: Deaggregation (central producer → per-Hublet topic):
- Billing produces to a topic only in `na1` like `purchase-events-aggregated`.
- Each Hublet has a `purchase-events` topic containing only messages relevant to customers in that Hublet.
- Billing must tag each message with the customer’s Hublet.
- A consumer in `na1` reads aggregated messages and calls the **Kafka deaggregation API** running in each Hublet; that API produces to the local Hublet’s topic.
- They run separate deaggregation-consumer instances per Hublet so one Hublet’s issues don’t block the rest.

📄 From the source: Guardrails: aggregation/deaggregation moves data between Hublets so it requires approvals (topic owner, Hublets team, Kafka team). They also review the message schema to ensure it contains **no PII or customer data**.

📄 From the source: It’s been running in production for **more than a year** and “very smoothly”. Current implementation uses the high-level consumer API with one process per topic consumer (good isolation, resource-inefficient). Future: move to low-level consumer API and run multiple consumers in one process for better hardware utilization, at the cost of complexity.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Hublet | HubSpot’s term for an isolated “pod” running a full copy of the platform in one AWS region (not a Kubernetes Pod). |
| `na1`, `eu1` | Hublet names: geographic prefix + number. `na1` is the original North America Hublet; `eu1` is the first EU Hublet. |
| Hublet-ize | Make a system run independently per Hublet: separate infra, databases, secrets, and default-local traffic. |
| Hublet guardrails | Rules HubSpot set to keep Hublets isolated: separate AWS accounts/VPCs, network restrictions, unique secrets, avoid cross-Hublet calls. |
| Data localization | Guaranteeing where data is processed/stored (e.g., EU customers’ data stays within the EU). |
| Cloudflare | CDN/edge provider HubSpot already used for WAF/DDoS; also provides Workers at many edge PoPs. |
| Cloudflare Worker | Edge-executed code used to route `api.hubapi.com` requests to the correct Hublet close to the caller. |
| Edge data center / PoP | A Cloudflare location close to users where a Worker runs, reducing latency by deciding routing “near the user”. |
| GeoDNS | DNS that routes clients based on geography. Mentioned as a possible approach, but HubSpot leveraged Workers instead. |
| OAuth token | Auth token used by integrators; HubSpot embedded Hublet info into tokens to route without extra lookups. |
| `hapikey` | HubSpot API key for authenticating public API requests; also contains embedded Hublet info after the change. |
| Token “Hublet embedding” | Encoding the account’s Hublet in the key/token so routing can be done purely from the request. |
| `resolveOverride` | Cloudflare directive used to route to a different origin without changing the Host header (fixing signature validation). |
| Signature validation | Endpoints where clients sign a request based on the host/URL; host changes can break verification. |
| Detangling | HubSpot’s principle: avoid coupling (“tangling”) unrelated migrations to the EU Hublet launch. |
| MySQL auto-increment | A per-table counter in MySQL; independent per MySQL instance by default, so separate Hublets can collide. |
| Monotonicity | Property that generated IDs increase over time (preserving the “feel” of auto-increment IDs). |
| 32-bit IDs | Some tables store IDs in 32-bit integer types; wasting ID space can cause exhaustion sooner. |
| Vitess | A MySQL clustering system (keyspaces, sharding, proxying) used by HubSpot at large scale. |
| Keyspace | Vitess term for a logical MySQL database (HubSpot has 800+ of them). |
| VTGate | Vitess proxy between clients and databases; can rewrite queries (HubSpot uses it to annotate inserts needing VTickets). |
| VTTablet | Vitess sidecar per MySQL instance; HubSpot uses it to replace VTickets annotations with concrete IDs. |
| VSchema | Vitess configuration describing schema/sharding/auto-increment behavior; HubSpot marks which tables require VTickets. |
| VTickets | HubSpot’s Vitess extension for globally unique, auto-increment-like IDs across multiple datacenters/Hublets. |
| ZooKeeper | Coordination store used here to persist the “high watermark” (max issued ID) per table. |
| High watermark | Stored “max issued ID so far” for a table; incremented to allocate new IDs/batches. |
| Batch allocation | Issuing ranges of IDs at once (e.g., `[101,201)`) to reduce per-insert overhead and tolerate outages. |
| Asynchronous cache refill | Refilling ID caches in the background so inserts usually never block waiting for new IDs. |
| QPS-based sizing | Choosing cache sizes based on recent insert rate (QPS) per table, using an exponentially weighted average. |
| `replicate-do-table` | MySQL replication setting that filters which tables are applied on a replica (used to replicate only “global tables”). |
| Binary log (binlog) | MySQL’s log of row/statement changes; used as the replication stream HubSpot distributes to other Hublets. |
| Binlog processor | HubSpot’s special replica that filters binlogs (by table), then uploads them to S3 with a meta index. |
| Meta index | Ordered index file describing which binlog (or dump) files exist and their order, used by destinations to apply safely. |
| `mysqlbinlog` | Tool used to apply binlog files on destination Hublets. |
| GTID | Global transaction IDs in MySQL that help replication deduplicate/avoid reapplying transactions. |
| `mysqldump` | Tool used to take a logical dump of small tables for correction/reseeding. |
| Shadow table + `RENAME` swap | Restore strategy: load dump into a new table and atomically rename it into place to minimize inconsistency windows. |
| gh-ost | Online schema migration tool HubSpot uses: backfills a shadow table then performs a cutover swap. |
| Kafka topic / cluster | Kafka topics exist inside clusters; HubSpot runs many clusters and replicates them per Hublet. |
| Consumer offsets | Kafka consumer position tracking; allows retries without losing ordering within a partition and enables “retry indefinitely”. |
| Aggregation / deaggregation | HubSpot’s custom cross-Hublet Kafka bridging for a small set of topics (unioning or fan-out by Hublet tag). |
| Aggregated topic | Topic that exists only in `na1` and contains the union of per-Hublet messages (e.g., `trial-events-aggregated`). |
| Hublet tag (Kafka) | Field on a message indicating which Hublet the relevant customer belongs to, used for deaggregation routing. |

## TL;DR (5 bullets max)

- **HubSpot shipped `eu1` by “Hublet-izing” the whole stack**: isolated copies of the platform per region (separate AWS account/VPC/secrets/databases), aiming for better latency, failure isolation, and scale.
- **They kept `api.hubapi.com` global** by routing at Cloudflare’s edge using a Worker that inspects auth tokens/keys with embedded Hublet info, avoiding a central router and preserving data-local processing.
- **They preserved auto-increment IDs across isolated datacenters** by extending Vitess with **VTickets**: batch-allocated IDs tracked in ZooKeeper and cached at multiple layers so inserts don’t block.
- **They made “small, low-write, stale-tolerant” datasets global** via filtered binlog replication (table-level) distributed through S3, plus controlled dump/repair and migration support.
- **They bridged a handful of Kafka topics across Hublets** with simple aggregation/deaggregation services (API-based cross-Hublet calls), with strict approvals because it weakens isolation.

## 1. Prerequisites — concepts you need first

### Hublets (isolated “pods” per region)
**What it is:** A Hublet is a full, region-contained copy of a product platform that serves only a subset of customers.  
**Why it matters here:** Every problem in this series comes from “we want isolation” colliding with “some things were implicitly global”.  
**How it works (tiny example):** Customer `AcmeEU` is created in `eu1`, so their app hits `app-eu1...` and their data lives in `eu1` databases. A different customer is created in `na1`, and their traffic/data never needs to touch `eu1`.

### Edge routing vs central routing (latency and failure domains)
**What it is:** You can route requests centrally (one router) or at the edge (many routers close to users).  
**Why it matters here:** A central router becomes both a latency hairpin and a single point of failure for a “global” domain like `api.hubapi.com`.  
**How it works (tiny example):** If an EU client’s request goes EU → US router → EU, you add a transatlantic round trip twice. Edge routing makes the decision in EU and goes directly EU → EU.

### Embedding routing metadata into tokens/keys
**What it is:** Put “where should this go?” data inside an auth credential so routers don’t need to call a database to decide.  
**Why it matters here:** HubSpot wanted the Worker to make routing decisions without any network calls (for speed and reliability).  
**How it works (tiny example):** A hapikey might include `hublet=eu1`. The Worker reads it, then forwards to the `eu1` API origin.

### Auto-increment IDs vs globally unique IDs
**What it is:** MySQL auto-increment generates sequential IDs per table, per MySQL instance. It is not globally unique across independent instances.  
**Why it matters here:** Hublets each have independent MySQL, so auto-increment counters can collide, breaking centralized systems and future migrations.  
**How it works (tiny example):** `na1.Files` inserts `id=123`; `eu1.Files` also inserts `id=123`. If you later merge data, you hit unique key conflicts.

### Batch ID allocation + caching (how to avoid per-write latency)
**What it is:** Instead of asking a central allocator for one ID per insert, allocate ranges (batches) and hand out IDs locally from cache.  
**Why it matters here:** VTickets must not add to write latency and must keep working during outages.  
**How it works (tiny example):** Global service gives `eu1` the range `[1_000_000, 1_100_000)`. `eu1` then hands out IDs locally for many inserts without talking to global.

### MySQL binlogs and filtered replication
**What it is:** Binlogs describe changes to MySQL data. Replication replays binlogs elsewhere. Filtering applies only certain tables.  
**Why it matters here:** HubSpot wanted a few “global tables” replicated to every Hublet while keeping most data Hublet-local.  
**How it works (tiny example):** Only `marketplace_apps` table changes are shipped; `contacts` stays local to each Hublet.

### Kafka consumers, offsets, and retries
**What it is:** Kafka consumers track offsets; if processing fails they can retry because offsets only advance when you commit.  
**Why it matters here:** HubSpot’s cross-Hublet Kafka bridge relies on “retry indefinitely” behavior for the one cross-region hop.  
**How it works (tiny example):** The aggregator reads messages 100–200, POSTs them to an API; if the call fails it retries, and only then commits offset 200.

### Isolation vs “necessary global state”
**What it is:** Isolation is a reliability tool (small blast radius), but some business workflows need shared state (billing, marketplace).  
**Why it matters here:** The series is mostly about carefully poking holes in isolation—only where needed—and making those holes controlled and observable.  
**How it works (tiny example):** Billing remains centralized in `na1`, but selected events are replicated so `eu1` product code can act on purchases.

## 2. The problem

- **Functional requirements (from the series):**
  - Support customers choosing where their account data is processed and stored (e.g., EU customers on `eu1`).
  - Route a single global API domain (`api.hubapi.com`) to the correct Hublet without breaking existing integrations.
  - Keep some datasets truly global (marketplace-like use cases) even though Hublets are isolated.
  - Preserve MySQL auto-increment semantics while avoiding ID collisions across Hublets.
  - Make Kafka “just work” within Hublets, but still support a small set of cross-Hublet flows for centralized systems.

- **Non-functional requirements (explicit and implied):**
  - **Latency:** avoid forced cross-Atlantic round trips for EU customers.
  - **Reliability:** avoid global points of failure; failures should be isolated to a Hublet.
  - **Data localization:** EU customer requests should not transit the US unless strictly necessary.
  - **Operational scalability:** make it easier to add future Hublets, with clear scaling limits per Hublet.

- **Why the previous architecture broke:**
  - A single region (`us-east-1`) meant all API calls and data access globally depended on one region.
  - Global domains and implicit “global uniqueness” assumptions (IDs, marketplace state, billing events) were baked into many systems.
  - Many platform subsystems were never designed to run in multiple isolated copies.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Edge["Cloudflare edge (250+ PoPs)"]
    W["Worker for api.hubapi.com<br/>(reads hublet from OAuth/hapikey)"]
  end

  subgraph NA["Hublet na1 (AWS region)"]
    NAAPI["API gateway + services"]
    NAMy["Vitess + MySQL (na1)"]
    Bill["Central billing system<br/>(runs only in na1)"]
    AggAPI["Kafka aggregation API (na1)"]
    AggTopic["Kafka: *-aggregated topics (na1 only)"]
    RepSrc["Global tables MySQL primary (na1)"]
    BinProc["Binlog processor (na1)<br/>filters + uploads"]
    S3["Cross-account S3 bucket<br/>(binlogs + meta index)"]
  end

  subgraph EU["Hublet eu1 (AWS region)"]
    EUAPI["API gateway + services"]
    EUMy["Vitess + MySQL (eu1)"]
    DCVTSvc["DC VTickets service (eu1)"]
    EUKafka["Kafka cluster (eu1)"]
    AggConsEU["Aggregation consumer (eu1)<br/>reads local topic"]
    DeaggAPI["Kafka deaggregation API (eu1)"]
    RepDst["Global tables MySQL replica (eu1)"]
  end

  W -->|"forward (resolveOverride, host preserved)"| NAAPI
  W -->|"forward (resolveOverride, host preserved)"| EUAPI

  EUAPI --> EUMy
  NAAPI --> NAMy

  EUMy -->|"ID batches"| DCVTSvc
  DCVTSvc -->|"ID batches"| NAMy

  BinProc --> S3
  S3 --> RepDst

  AggConsEU -->|"batch POST"| AggAPI
  AggAPI --> AggTopic

  Bill --> AggTopic
  AggTopic -->|"consume + route by hublet tag"| DeaggAPI
  DeaggAPI --> EUKafka
```

In one paragraph: HubSpot split the platform into **Hublets** (`na1`, `eu1`, …), each with its own infra, databases, and Kafka. They preserved the global public API domain by routing at Cloudflare’s edge using token/key-embedded Hublet identity. They kept “mostly isolated” semantics but built controlled bridges: **VTickets** for globally unique IDs without latency, a **filtered binlog replication** pipeline for small “global data” tables, and **Kafka aggregation/deaggregation** for a small set of centralized-system flows.

## 4. How it works — step by step

We’ll trace **one running example** end-to-end across all five parts:

💭 Assumption / hypothetical: A new EU customer account named `AcmeEU` signs up and is assigned to Hublet `eu1`. They have:
- **Customer ID**: an auto-increment-like integer (must be globally unique).
- **An integration**: a third-party app using `api.hubapi.com` with a hapikey/OAuth token tied to `AcmeEU`.
- **Global marketplace visibility**: their account must see marketplace apps that were created anywhere.
- **Billing events**: purchases and trials must be processed by centralized billing in `na1`, but `eu1` product services must still react to those events.

### Step-by-step flow (numbered)

1. **Account placement:** `AcmeEU` is created on `eu1`. From now on, their customer data is stored/processed in EU systems by default.  
2. **API call arrives globally:** The integrator calls `https://api.hubapi.com/...` with a hapikey or OAuth token.  
3. **Edge routing decision:** A Cloudflare Worker running near the caller extracts `hublet=eu1` from the credential and chooses the EU origin.  
4. **Forward without host rewrite:** The Worker forwards to `api-eu1.hubapi.com` using `resolveOverride` so the backend still sees `Host: api.hubapi.com` (signature-safe).  
5. **Write hits Vitess:** The request triggers an insert into a table that uses auto-increment IDs (e.g., `customers`).  
6. **VTickets annotation:** `VTGate` rewrites the insert (based on VSchema) and annotates the ID column as “needs a VTicket”.  
7. **Local ID from cache:** `VTTablet` replaces the annotation with an ID from the MySQL primary’s in-memory VTickets cache (no network call in the common case).  
8. **Durable “global uniqueness”:** The caches were filled from a per-datacenter VTickets service which was filled from the global service backed by ZooKeeper high watermarks—so IDs don’t collide with `na1`.  
9. **Reading global marketplace data locally:** When `AcmeEU` views the app marketplace, `eu1` reads from its local “global tables” replica (freshness can be slightly stale).  
10. **Replication pipeline keeps it updated:** Changes to selected tables are written in `na1`, filtered into binlogs by the binlog processor, shipped via S3 + meta index, and applied in `eu1` via `mysqlbinlog`.  
11. **EU → NA aggregation for billing:** A product service in `eu1` produces a trial event to local Kafka `trial-events`. The `eu1` aggregation consumer reads it and POSTs batches to the `na1` aggregation API, which produces to `trial-events-aggregated` in `na1`. Billing consumes globally from the aggregated topic.  
12. **NA → EU deaggregation for purchases:** Billing produces a `purchase-events-aggregated` message tagged `hublet=eu1`. A `na1` deaggregation consumer routes it to the `eu1` deaggregation API, which produces to local `purchase-events` in `eu1`, so EU services can react locally.

### Sequence diagram (request + DB write)

```mermaid
sequenceDiagram
  participant C as Client integration
  participant E as Cloudflare edge
  participant W as Worker api.hubapi.com
  participant A as API in eu1
  participant G as VTGate
  participant T as VTTablet
  participant P as MySQL primary eu1
  participant D as DC VTickets svc eu1
  participant Z as ZooKeeper high watermarks

  C->>E: HTTPS request + OAuth/hapikey
  E->>W: Invoke Worker at edge
  W->>W: Extract hublet from credential
  W->>A: Forward request, resolveOverride used
  A->>G: INSERT needing auto-id
  G->>G: Add VTicket annotation via VSchema
  G->>T: Send rewritten query
  T->>P: Check local ID cache
  alt Cache has IDs
    T->>P: INSERT with concrete id
  else Cache low or empty
    T->>D: Request batch
    D->>Z: Allocate range, bump watermark
    Z-->>D: Range granted
    D-->>T: Batch returned
    T->>P: INSERT with concrete id
  end
  P-->>C: Success response
```

## 5. Deep dive — internals

### Hublets and isolation guardrails

In simple terms: Hublets are “many copies of the platform” with strong default isolation, so most traffic and failures stay local to a region.

| Guardrail (📄) | What it prevents | Why it matters |
|---|---|---|
| Separate AWS account + VPC per Hublet | Accidental shared-network access | Keeps blast radius small and reduces “oops we coupled regions” risk |
| DB network lockdown | Cross-Hublet DB calls | Makes “local by default” enforceable, not aspirational |
| Unique secrets per Hublet | Key reuse across regions | Reduces correlated compromise / leakage risk |
| Avoid cross-Hublet dependencies | A service in EU waiting on NA | Preserves performance + reliability goals |

🧠 Engineering knowledge: This set of guardrails is what makes later solutions (Kafka aggregation API hop, S3-based replication, etc.) “feel a little indirect”—they are constrained by intentional isolation boundaries.

### Part 2: Cloudflare Worker routing for `api.hubapi.com`

In simple terms: HubSpot turned a global API hostname into a thin edge “router” that forwards requests directly to the right regional API without adding a central choke point.

#### Why the edge is the right place

📄 From the source: A central router breaks three goals (latency, reliability, localization). The edge has two key properties:
- **Close to callers** (latency benefit).
- **Many independent instances** (no single global failure domain).

💭 Assumption / hypothetical (to make the trade-off concrete): If a transatlantic RTT is ~90–120 ms, then “EU → US → EU” adds ~180–240 ms of pure propagation delay to every call, before any work happens. That is the kind of “sluggish UI” the project wanted to eliminate.

#### The worker logic (from the source, with commentary)

📄 From the source: The Worker decides the target purely from the request, then forwards:

```js
async function forwardRequest(request) {
  let targetHublet;
  if (hasApiKey(request)) {
    targetHublet = extractHubletFromApiKey(request);
  } else if (hasOAuthToken(request)) {
    targetHublet = extractHubletFromOAuthToken(request);
  } else {
    return new Response('Request is missing auth', { status: 401 });
  }

  return fetch(request, {
    cf: { resolveOverride: `api-${targetHublet}.hubapi.com` },
  });
}

addEventListener('fetch', event => {
  event.respondWith(forwardRequest(event.request));
});
```

🧠 Engineering knowledge: `resolveOverride` is doing something subtle but crucial: it changes which origin Cloudflare connects to, while allowing the request’s Host header to remain `api.hubapi.com`. That is why signature validation keeps working.

#### Local testing and observability

📄 From the source: They call out pain points here, and that Cloudflare is investing in Worker developer experience.  
🧠 Engineering knowledge: For edge code, the hard parts are often (a) reproducing production routing behavior locally, and (b) correlating edge logs/traces with origin logs/traces. In practice you want:
- explicit request IDs forwarded to origin
- edge logs with sampling
- dashboards on routing decisions (hublet distribution, unknown-token rate)

### Part 3: VTickets — globally unique, auto-increment-like IDs

In simple terms: VTickets turns “per-MySQL auto-increment” into “globally coordinated ID ranges” while keeping inserts fast by serving IDs from caches.

#### Where VTickets plugs into Vitess

📄 From the source: VTickets uses Vitess’s existing query rewrite + sharded auto-ID injection path:

```mermaid
flowchart LR
  C["App client"] --> G["VTGate<br/>(adds VTicket annotation)"]
  G --> T["VTTablet<br/>(replaces annotation with id)"]
  T --> M["MySQL"]
```

Key detail (📄): the ID is inserted **before** MySQL sees the query, so MySQL’s own auto-increment doesn’t run and doesn’t need cross-Hublet coordination.

#### The three-level allocation and caching stack

📄 From the source: There are three layers that can hand out IDs:
1. **Global VTickets service** (backed by ZooKeeper high watermarks)
2. **Datacenter-level VTickets service** (per datacenter cache of batches)
3. **MySQL primary in-memory cache** (per table, refilled asynchronously)

```mermaid
flowchart TD
  Z["ZooKeeper<br/>(high watermark per table)"] --> G["Global VTickets service"]
  G --> EUDC["DC VTickets service (eu1)"]
  G --> NADC["DC VTickets service (na1)"]
  EUDC --> EUPrim["MySQL primary cache (eu1)"]
  NADC --> NAPrim["MySQL primary cache (na1)"]
  EUPrim --> EUIns["INSERTs in eu1"]
  NAPrim --> NAIns["INSERTs in na1"]
```

🧠 Engineering knowledge: This is a classic “hi/lo” or “range allocation” pattern:
- “High” watermark is the authoritative counter (ZooKeeper).
- Each consumer gets a “low-range” chunk and spends it locally.
- The trick is tuning the chunk sizes and refill thresholds so you don’t block and you don’t waste space.

#### Monotonicity and “wasted IDs” trade-off

📄 From the source: HubSpot cares about monotonicity (IDs keep increasing) and also about conserving 32-bit space. Caching burns IDs on restarts/failovers.

Worked example using the source’s math (📄):
- If you keep 15 minutes of IDs cached and swap primaries once/day, you burn \(15/1440 = 1.04\%\) extra IDs.
- If you keep 30 minutes cached and swap twice/day, you burn \(60/1440 = 4.16\%\).

🧠 Engineering knowledge: This is a direct reliability “insurance premium” you can quantify:
- Bigger caches tolerate longer dependency outages and bigger QPS spikes.
- Bigger caches lose more IDs on restarts (and may approach int32 limits sooner on high-churn tables).

#### Cache sizing via per-table QPS and EWMA

In simple terms: Instead of guessing cache size from “DB class”, VTickets learns each table’s insert rate and sizes the cache just big enough to stay ahead of demand.

📄 From the source: They track insert QPS over 15 minutes and use an exponentially weighted average so recent behavior matters more than old behavior.

💭 Assumption / hypothetical (concrete EWMA example): Suppose a table’s insert QPS history is:
- last minute: 100 QPS
- earlier steady state: 10 QPS
An EWMA might quickly increase predicted QPS so the next batch request is large enough that inserts don’t block.

### Part 4: Global data via filtered binlogs distributed through S3

In simple terms: HubSpot kept Hublets isolated, but for a few “global tables” they replicate NA writes outward by shipping filtered binlogs through S3 and applying them asynchronously.

#### Why this “odd” model exists

📄 From the source: Teams wanted global tables that are joined with local tables in each datacenter. That’s “odd” because you’re mixing:
- replicated state (global tables)
- independent state (local tables)

🧠 Engineering knowledge: This is a pragmatic hybrid:
- Put “true global” in one write-master region to avoid multi-master conflicts.
- Replicate outward to satisfy local read latency and resilience.
- Accept staleness because the dataset is small and low-write.

#### The replication pipeline

```mermaid
flowchart LR
  NAW["NA global-table primary<br/>(writes happen here)"] --> BP["Binlog processor (NA)<br/>replicate-do-table filter"]
  BP -->|"timestamp + md5 + compress"| S3["Cross-account S3 bucket"]
  S3 --> MI["Meta index<br/>(ordered file list)"]
  MI --> EUC["EU cron applier"]
  S3 --> EUC
  EUC -->|"mysqlbinlog apply"| EUR["EU replicas for global tables"]
```

📄 From the source: They avoided direct DC-to-DC replication connections to preserve isolation and reduce error-prone topology management.

#### Repair via “dump request” entries in the stream

In simple terms: When a destination detects corruption or missing data, it asks NA for a consistent snapshot of a small table, then swaps it in atomically.

| Step (📄) | What happens | Why it’s done |
|---|---|---|
| Pause replication | Stop applying binlogs temporarily | Ensure a consistent snapshot boundary |
| Flush binlogs + lock tables | Create a stable dump point | Prevent partial/in-flight writes |
| `mysqldump` at source | Create logical dump | Small tables make this feasible |
| Restore to shadow table | Load without breaking readers | Avoid serving half-restored data |
| Atomic `RENAME` swap | Switch new table into place | Minimize inconsistency window |
| GTID checks | Ensure destinations don’t go backwards | Prevent “time travel” restores |

📄 From the source: Side effect is replication freshness pause while dump occurs, which they accept for now.

#### Schema migrations (gh-ost) and replication

In simple terms: Because gh-ost creates temporary tables and a cutover rename, the replication stream must include those artifacts in the right order so destinations converge.

📄 From the source: They replicate gh-ost convention tables, and redefine “cutover” to require app-level backward compatibility across datacenters until completion (enforced in tooling).

### Part 5: Kafka aggregation and deaggregation

In simple terms: HubSpot kept Kafka local-per-Hublet by default, then built a narrow, permissioned bridge for a few topics that must cross Hublets due to centralized systems.

#### Aggregation (Hublet topics → one NA aggregated topic)

```mermaid
flowchart LR
  subgraph EU1["eu1"]
    T1["Kafka topic trial-events (eu1)"]
    C1["Aggregation consumer (eu1)"]
  end
  subgraph NA1["na1"]
    API["Aggregation API (na1)"]
    TA["Kafka topic trial-events-aggregated (na1)"]
    BILL["Billing consumes aggregated topic"]
  end

  T1 --> C1
  C1 -->|"batch POST (retryable)"| API
  API --> TA
  TA --> BILL
```

📄 From the source: They preserve message order in the aggregated topic (as produced) and rely on consumer offsets to retry indefinitely without losing track.

#### Deaggregation (NA aggregated topic → per-Hublet topic)

```mermaid
flowchart LR
  subgraph NA1["na1"]
    PA["Kafka topic purchase-events-aggregated (na1)"]
    DC["Deaggregation consumer (na1)<br/>routes by hublet tag"]
  end
  subgraph EU1["eu1"]
    DAPI["Deaggregation API (eu1)"]
    PE["Kafka topic purchase-events (eu1)"]
  end

  PA --> DC
  DC -->|"call deagg API for eu1"| DAPI
  DAPI --> PE
```

📄 From the source: They run one deaggregation consumer per Hublet so issues in one Hublet don’t stop others.

#### Governance: “poking holes in isolation”

📄 From the source: Enabling aggregation/deaggregation is non-trivial and needs approvals (topic owner + Hublets team + Kafka team) and schema review to ensure no PII / customer data.

🧠 Engineering knowledge: This is the right instinct: “cross-region pipes” tend to grow over time. Guardrails keep the exceptions from becoming the default, which would recreate the global coupling the Hublet architecture is trying to eliminate.

## 6. Scaling & performance math

### Latency improvements from edge routing (Part 2)

💭 Assumption / hypothetical:
- EU↔US RTT is ~100 ms.
- An API call is often in the critical path of a UI interaction.

Central router hairpin would add approximately:
- EU client → US router: +100 ms
- US router → EU origin: +100 ms
So **~200 ms** added per call, plus the work time.

Edge Worker routing aims for:
- EU client → nearby Cloudflare PoP: low
- PoP → EU origin: low
So you avoid the transatlantic hairpin for EU customers.

### VTickets throughput and “ID burn” (Part 3)

📄 From the source: VTickets supports **tens of thousands of inserts/sec** on some databases, because inserts usually don’t wait for ID allocation (served from cache).

The main quantitative trade-off the source gives is ID burn (restated):
- With \(15\) minutes cached and one primary swap/day: burn rate +\(1.04\%\).
- With \(30\) minutes cached and two swaps/day: burn rate +\(4.16\%\).

Practical takeaway: you can pick a target “dependency outage tolerance” (minutes of IDs cached) and compute its cost in ID space, then decide if int32 exhaustion is a real risk for that table.

### Global-table replication throughput (Part 4)

📄 From the source: Global datasets are small and low write volume, so shipping filtered binlogs via S3 and applying via cron is acceptable, and compresses well.

🧠 Engineering knowledge: The scaling bottleneck here is usually not CPU; it’s the “freshness window”:
- How quickly can destinations apply the backlog after an outage?
- How long does a dump/repair pause replication?
Table growth increases both.

### Cross-Hublet Kafka bridging cost (Part 5)

📄 From the source: Use cases are low volume. The bridge design concentrates cross-Hublet traffic in one place per topic direction (the consumer making API calls), which is:
- easy to reason about
- easy to throttle / observe
- easy to retry

💭 Assumption / hypothetical: If you only bridge a handful of topics, running one consumer process per topic is acceptable. If you bridge hundreds, it becomes resource-inefficient, matching the authors’ note and motivating consolidation via a low-level consumer API.

## 7. Design decisions & alternatives

| Problem | HubSpot’s choice (📄) | Obvious alternative | Why the alternative loses here |
|---|---|---|---|
| Route a global API domain to the right region | Cloudflare Worker at edge, with Hublet embedded in tokens/keys | Central routing service | Adds latency hairpin, becomes global SPOF, violates localization |
| Keep API hostname stable | Preserve `api.hubapi.com` facade | Force developers to choose `api-eu1` vs `api-na1` | Breaks all existing integrations and creates long migration tail |
| Global unique IDs with auto-increment semantics | VTickets (batch allocation + caches) | UUID everywhere | Tangled migration across thousands of tables, perf/storage changes |
| Global data availability | NA write-master + async replicate to other Hublets | Full multi-master cross-region DB | Complex conflict resolution, higher latency, larger blast radius |
| Kafka cross-region flows | Custom aggregation/deaggregation for a few topics | MirrorMaker / Confluent Replicator | Extra dependencies + ops cost not worth it for low use-case volume |

When to choose what (rule of thumb):
- Choose **edge routing** when you can decide with request-local info and need global hostname stability.
- Choose **batch-allocated IDs** when you need integer-like IDs without per-write coordination cost.
- Choose **async replication for small stale-tolerant datasets** when you want local reads but can centralize writes.
- Choose **full replication products** (MirrorMaker/Replicator) when cross-cluster flows are numerous and you need a standardized, feature-rich pipeline.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Cloudflare Worker bug (bad routing) | Increased 4xx/5xx, wrong-hublet traffic, signature failures | API calls misrouted or rejected | Roll back Worker, add canary routing rules | Strong testing + observability (source notes pain points) |
| Worker changes Host header | Signature validation failures | Some endpoints break | Use `resolveOverride` to preserve Host (📄) | Contract tests for signature endpoints |
| Global VTickets service outage | DC services failing to refill | Inserts could block once caches deplete | Serve from cached batches until refill needed (📄) | Size caches to tolerate expected outages |
| DC VTickets service outage | MySQL primaries can’t refill | Inserts block if primary cache drains | Continue serving from primary cache; restore service | Async refill + monitoring on cache depth |
| ZooKeeper corruption/unavailability | VTickets allocation stuck | Risk of duplicate IDs if mishandled | Halt allocation, recover ZK quorum | ZooKeeper operational hardening, backups, quorum design |
| Missing/corrupt binlog files | Destination lag or incorrect tables | Stale or wrong global data reads | Request dump via meta index entry (📄) | Checksums (md5), meta index integrity checks |
| Dump request pause | Replication freshness temporarily worsens | Increased staleness window | Complete dump, resume, catch up | Keep tables small; schedule dumps; improve tooling |
| gh-ost + mysqlbinlog bug | Replication breaks during migrations | Destinations diverge | Table dumps (📄) | Avoid affected patterns, patch tooling, validate migrations |
| Aggregation API outage (na1) | Aggregation consumers retry, lag grows | Billing sees delayed global events | Restore API; consumers replay from offsets | Autoscale API, rate limit, monitor consumer lag |
| Deaggregation API outage (eu1) | Deagg consumer retries; eu1 lag grows | EU services delayed reacting to billing events | Restore API; replay | Per-hublet consumer isolation (📄), lag alerts |

## 9. Critical evaluation

- **Strengths:**
  - 📄 Clear goals and explicit guardrails. Isolation is enforced (accounts/VPC/DB lockdown), not assumed.
  - 📄 Smart “detangling”: they avoided breaking external integrators to hit the EU launch milestone.
  - 📄 Pragmatic hybridization: mostly local-by-default, with controlled exceptions (global tables, Kafka bridges).
  - 📄 VTickets is a thoughtful “meet the system where it is” solution (keep MySQL semantics, don’t rewrite thousands of tables).

- **Weaknesses / hidden assumptions:**
  - 🧠 Edge routing relies on credential-embedded metadata. Any bugs in encoding/decoding, key rotation, or backward compatibility can misroute traffic.
  - 🧠 Centralized billing stays a cross-region dependency for some flows. Kafka bridging reduces pain but doesn’t remove the architectural coupling.
  - 🧠 The global-table replication pipeline is simple, but cron-based systems can hide lag and partial failure modes unless heavily monitored.
  - 📄 Table growth is already a pain point; as “global datasets” grow, the staleness window and dump times can become unacceptable.

- **Improvements worth considering:**
  - 🧠 Formal SLOs for “global table freshness” and “bridged Kafka lag”, with clear paging policies.
  - 🧠 Strong schema governance: “global tables” and “bridged topics” should be rare and reviewed regularly.
  - 🧠 Consider partial Hubletization of billing over time if cross-region event volume grows beyond the “few topics” design point.

## 10. Interview angle (Staff / Principal)

How to present it: Start with the four goals (localization, latency, failure isolation, scale). Then describe the “Hublet baseline” (isolated full-stack copies) and walk through the three “exceptions” you must solve to make it usable: global API routing, global IDs, global data/event flows.

Follow-up questions (with model answers):

1) **Why not just deploy active-active multi-region for everything?**  
<details><summary>Answer</summary>
Because “everything active-active” forces you into hard distributed systems problems (cross-region transactions, conflict resolution, global ordering, and larger blast radius). HubSpot chose isolation-first Hublets and then selectively reintroduced cross-region flows where necessary, based on data characteristics (small, low-write, stale-tolerant) and business constraints (central billing).
</details>

2) **What makes the Cloudflare Worker approach safe from adding a new SPOF?**  
<details><summary>Answer</summary>
The Worker runs in many edge locations and makes decisions without calling backends, so it doesn’t introduce a single centralized dependency. The key operational risk shifts to correctness and observability of edge code, so you need canaries, routing decision metrics, and rollback capability.
</details>

3) **How do VTickets avoid increasing write latency?**  
<details><summary>Answer</summary>
They batch-allocate ID ranges and cache them at multiple layers (datacenter service and MySQL primary). Inserts are served from in-memory caches in the common case, while refills happen asynchronously. Blocking calls only happen if the cache is empty, which is what sizing is designed to avoid.
</details>

4) **What’s the biggest risk with the “global tables replicated by binlogs” approach?**  
<details><summary>Answer</summary>
Freshness and divergence. If binlog shipping or applying stalls silently, you serve stale data. If corruption happens, you may need dumps that pause replication. You mitigate via checksums/meta index integrity, lag dashboards, and a robust repair workflow (dump requests + shadow-table swap).
</details>

5) **Why build custom Kafka aggregation instead of MirrorMaker?**  
<details><summary>Answer</summary>
Because the required set of cross-Hublet flows was small and low volume, and they already had building blocks. A full replication product adds dependencies and operational complexity. They kept it narrow: one cross-Hublet call point, retryable via offsets, and strict approvals.
</details>

6) **If you had 10× more cross-Hublet Kafka topics, would this design still hold?**  
<details><summary>Answer</summary>
Probably not. “One consumer process per topic” becomes expensive, and custom glue accumulates operational burden. At higher scale you’d likely prefer a standardized replication layer (MirrorMaker/Replicator) or consolidate consumers with a low-level API (as the source suggests) plus stronger multi-tenant isolation controls.
</details>

Common mistakes to avoid in an interview:
- Treating “multi-region” as only a DNS problem; the hard parts are implicit globals (IDs, shared datasets, centralized systems).
- Proposing “global router in one region” without quantifying latency and failure-domain impact.
- Ignoring governance: cross-region pipes proliferate unless you control them.

## 11. Key insights & reusable patterns

- **Isolation-first architecture, then selectively punch holes** with explicit approvals and narrow interfaces.
- **Edge decision-making**: make routing decisions where latency is low and reliability is high, ideally without backend lookups.
- **Range allocation with caching** for distributed ID generation that preserves integer semantics.
- **Write-master + async replicate** for small datasets that can tolerate staleness, enabling local reads everywhere.
- **Offsets as a retry primitive**: Kafka consumer offsets let you build robust “retry forever” bridges for non-latency-sensitive pipelines.

## 12. Common misconceptions

- “Multi-region means every database must be multi-master.” (Often false; many datasets tolerate stale reads and centralized writes.)
- “Auto-increment is trivial.” (It becomes hard the moment you have independent datacenters and any notion of global uniqueness.)
- “CDN/edge is only for static content.” (Edge compute can safely route dynamic API traffic if decisions are request-local.)
- “If Hublets are isolated, no IDs need to be globally unique.” (Centralized business systems and future migrations often require global uniqueness.)

## 13. Revision cheat sheet

- **Hublet**: isolated full-stack copy per AWS region (`na1`, `eu1`), separate account/VPC/secrets/DBs.
- **API routing**: `api.hubapi.com` → Cloudflare Worker decides hublet from token/key → forwards with `resolveOverride`.
- **VTickets**: VTGate annotates inserts → VTTablet replaces with ID → IDs come from cached ranges allocated via ZooKeeper high watermarks.
- **Global data**: NA write-master for selected tables → filtered binlogs via binlog processor → S3 + meta index → `mysqlbinlog` apply in other Hublets → dump requests repair.
- **Kafka bridge**: aggregation (Hublet topics → `*-aggregated` in `na1`) and deaggregation (`*-aggregated` in `na1` → per-Hublet topics), approvals required.

## 14. Self-test questions

1) Why does a centralized API router violate the series’ goals?  
<details><summary>Answer</summary>
It adds cross-ocean latency for non-US users, becomes a global point of failure, and causes EU requests (potentially containing PII) to transit the US.
</details>

2) What property does VTickets preserve that “random UUIDs everywhere” does not?  
<details><summary>Answer</summary>
Auto-increment-like monotonicity and compatibility with existing integer primary key schemas.
</details>

3) In VTickets, why are there both datacenter-level caches and MySQL-primary caches?  
<details><summary>Answer</summary>
Datacenter caches reduce dependence on the global allocator and tolerate cross-DC failures; primary caches eliminate per-insert network calls so write latency is unaffected.
</details>

4) What makes a dataset a good fit for HubSpot’s “global table replication” approach?  
<details><summary>Answer</summary>
It is relatively small, low write volume, and can tolerate stale reads, so async replication with occasional dumps is acceptable.
</details>

5) Why is `resolveOverride` important in the Worker forwarding logic?  
<details><summary>Answer</summary>
It routes to the correct Hublet origin while preserving the Host header (`api.hubapi.com`), which avoids breaking signature validation done by clients.
</details>

6) Where is the only cross-Hublet network call in Kafka aggregation, and why is that acceptable?  
<details><summary>Answer</summary>
It’s in the aggregation consumer making an API call to `na1`. It’s acceptable because it’s not latency sensitive and can retry indefinitely using Kafka offsets.
</details>

7) Why is governance (approvals + schema review) necessary for Kafka aggregation/deaggregation?  
<details><summary>Answer</summary>
Because it moves data between Hublets and can undermine isolation. Reviews ensure the use case is justified and that messages don’t contain PII/customer data.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| **Part 1 — Introduction** |  |  |
| Title / framing | 5-part series about reworking for multi-region | 📰 Part 1; §§2–4 |
| Launch milestone | EU data center launched July 2021 after a year-long project | 📰 Part 1; §2 |
| Project scale numbers | 10,000+ PRs, 1,000+ engineers involved | 📰 Part 1 |
| Goal 1 | Customer control over where data is processed/stored | 📰 Part 1; §2 |
| Goal 2 | Improve performance for non-US customers; reduce API round trips | 📰 Part 1; §§2,6 |
| Goal 3 | Failure isolation; avoid global outages | 📰 Part 1; §§2,8 |
| Goal 4 | Scale the platform more easily | 📰 Part 1; §2 |
| Hublet definition | “Pod architecture”, renamed Hublet to avoid K8s confusion | 📰 Part 1; Keywords `Hublet` |
| Hublet guardrails list | Full copy per hublet, single region + secondary backups, naming (`na1`/`eu1`), DNS routing, separate account/VPC, DB lockdown, avoid cross-hublet comms, unique secrets, one account per hublet, `na1` is existing | 📰 Part 1; §5 Hublets table |
| Trade-offs | Region outage still causes downtime for that hublet; customers choose one location | 📰 Part 1; §2 |
| Incremental approach | First milestone is EU hublet `eu1`, one-time “Hublet-ize” cost | 📰 Part 1 |
| **Part 2 — Routing API Traffic** |  |  |
| Global API domain | Public API on `api.hubapi.com` with OAuth or hapikey auth | 📰 Part 2; Keywords OAuth/hapikey |
| Naive split domain rejected | `api-na1` / `api-eu1` would break external developer code | 📰 Part 2; §2 |
| Detangling lesson | Avoid yak shaving / tangled dependency web | 📰 Part 2; Keywords `Detangling`; §7 |
| Central router rejected | Fails latency/reliability/localization goals | 📰 Part 2; §§1,2,6 |
| Edge worker approach | Use Cloudflare Workers as distributed router in 250+ DCs | 📰 Part 2; §5 Worker deep dive |
| No network calls constraint | Worker should decide routing without network calls | 📰 Part 2; §1 prerequisite “Embedding metadata” |
| Embed hublet in tokens | API keys + OAuth tokens contain hublet; old tokens assumed `na1` | 📰 Part 2; §§1,4 |
| QA → prod + duration | Worked in QA, rolled out to production; >1 year using this path | 📰 Part 2 |
| Signature validation bug | Host/URL changes broke signatures; fix via `resolveOverride` | 📰 Part 2; §5 Worker deep dive |
| Future improvement | Move off `api.hubapi.com` for Cloudflare regional features | 📰 Part 2; 📰 Part 2 end |
| **Part 3 — VTickets** |  |  |
| Vitess/MySQL footprint numbers | ~5,000 tables, 800+ keyspaces, 75% with auto-increment | 📰 Part 3 |
| Collision example | Same table in `na1` and `eu1` can both have `id=123` | 📰 Part 3; §1 prerequisites |
| Why collisions matter | Global uniqueness expectations (customer IDs), centralized billing, future hublet migrations | 📰 Part 3; §2; §5 VTickets |
| Avoid UUID migration | Detangle EU launch from thousands of table migrations | 📰 Part 3; §7 |
| VTickets constraints | No write latency impact, works with DC outage, monotonic, conserve 32-bit | 📰 Part 3; §5 VTickets |
| Sequences rejected | Would require EU→NA call; separate vitess topologies | 📰 Part 3 |
| Vitess components explained | VTGate proxy, VTTablet sidecar, query rewriting | 📰 Part 3; Keywords VTGate/VTTablet |
| VSchema annotation | VTGate adds annotation for inserts needing VTickets | 📰 Part 3; §5 VTickets plug-in |
| ZooKeeper high watermarks | Store highest issued IDs per db/table | 📰 Part 3; Keywords; §5 diagrams |
| Naive per-insert calls rejected | Single point of failure and latency | 📰 Part 3; §5 |
| Two-layer services | Global + per-DC VTickets services with caching | 📰 Part 3; §5 diagrams |
| Primary caching + async refill | MySQL primary caches IDs; refills async to avoid blocking | 📰 Part 3; §5 |
| Cache sizing evolution | Perf-class heuristic failed; moved to per-table QPS + EWMA | 📰 Part 3; §5 cache sizing |
| Results numbers | Cache sizes up to 6 million; batch requests from 200 to 5k or millions; running on 800+ DBs; tens of thousands inserts/sec; over a year | 📰 Part 3; §6 |
| Reliability vs burn math | 1.04%, 4.16%, 0.52% examples | 📰 Part 3; §5 monotonicity trade-off |
| **Part 4 — MySQL replication** |  |  |
| Motivation quote | “Odd” requirement to replicate only some tables globally | 📰 Part 4; §5 global data intro |
| Global data example | Marketplace apps should be global across hublets | 📰 Part 4; §4 running example; §5 |
| Global data characterization | Small datasets, low write volume, stale reads OK | 📰 Part 4; §4; §5 |
| Chosen design | Writes to NA, async replicate to other hublets for local reads | 📰 Part 4; §4 steps; §5 |
| replicate-do-table | Use MySQL filtered replication per table | 📰 Part 4; Keywords; §5 |
| No direct DC replication | Use cross-account S3 to distribute binlogs for isolation | 📰 Part 4; §5 pipeline |
| Binlog processor mechanics | Mini-replica + cron uploads timestamped/md5/compressed binlogs + meta index | 📰 Part 4; §5 pipeline |
| Destination apply | Cron reads meta index and applies via mysqlbinlog | 📰 Part 4; §5 pipeline |
| Error strategy | Destinations can request table dumps; dumps are meta index entries | 📰 Part 4; §5 repair table |
| Dump mechanics | Pause replication, flush binlogs, lock tables, mysqldump, shadow table restore + atomic rename, GTID comparisons | 📰 Part 4; §5 repair |
| Side effect | Dumps pause replication causing freshness spike | 📰 Part 4; §5 repair |
| Schema migrations | ALTER TABLE replicates; gh-ost used; replicate gh-ost tables; cutover requires backwards compat; enforced in tooling | 📰 Part 4; §5 schema migrations |
| Bug note | mysqlbinlog bug with gh-ost + DEFAULT CURRENT_TIMESTAMP caused dumps | 📰 Part 4; §5 schema migrations |
| Adding tables steps | Restore binlog processor from backup; mandatory dump; track table sets; update permissions | 📰 Part 4; §5 adding tables |
| Conclusions | Operating >1 year; issues mainly around table growth affecting freshness | 📰 Part 4; §9 |
| **Part 5 — Kafka aggregation** |  |  |
| Kafka scale numbers | ~4,000 topics across 80 clusters | 📰 Part 5; §6 |
| Default hubletization | Copy clusters/topics per hublet; apps produce/consume locally without code changes | 📰 Part 5; §§2,5 |
| Centralized billing context | Billing system runs only in na1 for integrity simplicity | 📰 Part 5; §2; Keywords billing |
| Kafka problem statement | EU can’t see NA billing events; NA billing can’t see EU events | 📰 Part 5; §2 |
| Alternatives considered | MirrorMaker / Confluent Replicator evaluated but rejected | 📰 Part 5; §7 |
| Aggregation design | Aggregated topic in na1; per-hublet aggregation consumers batch POST to aggregation API; API produces union | 📰 Part 5; §5 aggregation diagram |
| API hop rationale | Direct produce is hard due to network/credential guardrails; API calls recommended | 📰 Part 5; §5 aggregation |
| Ordering + retries | Preserve message order; consumer offsets allow retry indefinitely | 📰 Part 5; §1 prerequisites; §5 |
| Deaggregation design | Billing produces aggregated topic; messages tagged with hublet; na1 consumer routes to per-hublet deaggregation APIs; APIs produce locally | 📰 Part 5; §5 deaggregation diagram |
| Isolation by hublet | One deaggregation consumer per hublet so other hublets keep moving | 📰 Part 5; §5 |
| Governance | Approvals required; schema review to ensure no PII/customer data | 📰 Part 5; §5 governance |
| Ops results + future | Running >1 year smoothly; high-level API with one process per topic; future consolidate with low-level API | 📰 Part 5; 📰 Part 5 closing; §6 |

## References

- HubSpot Engineering — “Our Journey to Multi-Region: An Introduction” (Mar 23, 2022): `https://hubspot.engineering/blog/developing-an-eu-data-center/`
- HubSpot Engineering — “Our Journey to Multi-Region: Routing API Traffic” (Apr 21, 2022): `https://hubspot.engineering/blog/routing-api-traffic/`
- HubSpot Engineering — “Our Journey to Multi-Region: VTickets, Hublet-Compatible MySQL Auto-Increment” (Jun 8, 2022): `https://hubspot.engineering/blog/our-journey-to-multiregion-vtickets/`
- HubSpot Product Blog — “Our Journey to Multi-Region: Cross Datacenter MySQL Data Replication” (Jun 24, 2022): `https://product.hubspot.com/blog/mysql-data-replication`
- HubSpot Product Blog — “Our Journey to Multi-Region: Supporting Cross-Region Kafka Messaging” (Jul 25, 2022): `https://product.hubspot.com/blog/kafka-aggregation`

