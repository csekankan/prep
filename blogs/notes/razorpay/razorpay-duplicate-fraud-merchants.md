# How Razorpay Capital Detects Duplicate or Fraud Merchants — Explained

> **Source:** [How does Razorpay Capital Detect Duplicate or Fraud Merchants?](https://engineering.razorpay.com/how-does-razorpay-capital-detect-duplicate-or-fraud-merchants-5ddc67e1535a) · Razorpay (Shruti Wadnerkar) · 2023-03-22
> **Concept:** 12-payments-fraud-and-security
> **Related sources used:** [Elasticsearch fuzzy query docs](https://www.elastic.co/guide/en/elasticsearch/reference/current/query-dsl-fuzzy-query.html), [Elasticsearch joining queries docs](https://www.elastic.co/guide/en/elasticsearch/reference/current/joining-queries.html)
> **Access notes:** The article text was accessible via `engineering.razorpay.com`. Several diagrams are embedded as images that could not be fetched as structured data here, so the diagrams below are **reconstructed from the surrounding text** and labeled as such.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
📄 From the source: Razorpay Capital is Razorpay’s lending business, offering products like cash advances, instant settlements, and corporate cards for SMBs.
📄 From the source: Because this is **unsecured credit**, they must avoid onboarding merchants likely to default or commit fraud, so underwriting checks “ability to pay” and “intent to pay”.
📄 From the source: A big signal for “intent” is whether this applicant (or closely related identities) is already known in the ecosystem: defaulters, previously flagged fraud, or relationships to blocklisted/allowlisted entities.
📄 From the source: This is hard at scale: they have **millions** of customers, details change over time (multiple founders, new phone numbers), and they began onboarding merchants **outside** the Razorpay ecosystem, raising risk.
📄 From the source: Two risks the blog highlights are (1) **re-onboarding after being blocklisted** by applying for a different product with “fresh” documents, and (2) **missed duplicates** causing over-lending and higher NPA.
📄 From the source: Their solution is a dedicated dedupe service that checks every onboarding request against multiple parameters (phone/PAN/GSTIN, etc.) and supports both exact and fuzzy matches; clear red flags auto-reject, and ambiguous matches are shown to underwriters with rich evidence.
📄 From the source: They extended a duplication engine to classify matches as **good / bad / grey**, support repeat checks for application edits, **snapshot** outcomes for audit, and manage multiple team-specific lists (media blocklist, 90-day defaulter list, strategy whitelist).
📄 From the source: Implementation-wise, customer data lives in multiple sources: Payments data is already in Elasticsearch (over **7 million** merchants), while Capital application data is stored separately in RDS; they build async ingestion into multiple Elasticsearch indices plus a separate list-management index.
📄 From the source: They chose Elasticsearch over RDS/Hive/DynamoDB because it supports fast multi-field search at scale plus fuzzy matching, and they work around the lack of cross-index joins by querying customer indices first, then list index, then doing an **in-memory join** on the small candidate set.
📄 From the source: They persist a snapshot (match type + matched parameters) and expose it via a `Get` endpoint for instant disbursal flows and an underwriting dashboard.
📄 From the source: Reported impact so far is ~**5%** applications flagged (≈ **30 crores INR** avoided bad loans, ≈ **3.6M USD**) and ~**44%** identified as existing ecosystem customers; next, they plan to integrate 3rd-party fraud vendors and credit bureaus.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Razorpay Capital | Razorpay’s lending business that provides credit products to merchants. |
| Merchant | A business customer on Razorpay’s ecosystem, typically identified by a merchant ID and KYC details. |
| Onboarding | The process of evaluating and accepting a new applicant into a product (cash advance, card, etc.). |
| Underwriting | A lender’s risk evaluation of a borrower’s ability and intent to repay. |
| Unsecured credit | Loans without collateral, so defaults directly become losses. |
| Default | Failure to repay as scheduled. |
| NPA (Non-Performing Asset) | A loan that is not paying back as expected, increasing credit losses. |
| Duplicate merchant | Two “applications” that are actually the same underlying person/business. |
| Fraud merchant | A merchant trying to intentionally game the system (fake identity, re-onboard after block, etc.). |
| Blocklist | A list of identities/attributes that should cause rejection (e.g., known fraud). |
| Allowlist / whitelist | A list of identities/attributes that should be allowed or treated specially (e.g., large enterprise group). |
| Grey match | A match that is uncertain, requiring manual review rather than auto-approve/reject. |
| Match type (good/bad/grey) | A categorization of matches to guide automated decisions and underwriting. |
| Exact match | Equality match on a stable identifier like PAN or phone number. |
| Fuzzy match | Approximate match on fields like name/address where small edits should still match. |
| PAN | India’s Permanent Account Number, used as a strong identity signal for individuals/entities. |
| GSTIN | India’s tax identifier for businesses, useful as a strong business identity signal. |
| MID | Merchant ID (as referenced in the blog), used to identify a customer record in indices. |
| Parameter-level listing | Blocklisting/allowlisting not just “merchant”, but also specific attributes (phone/PAN/GSTIN). |
| Dedupe service | The service described in the blog that runs duplication/fraud checks on onboarding requests. |
| Snapshot | Persisted record of “what matched and why” for auditing and downstream consumers. |
| Auditability | Ability to explain and review why a decision was made later (who matched, via what fields). |
| Ingestion pipeline | Asynchronous data flow that copies/normalizes data from source systems into search indices. |
| Eventual consistency | Writes take time to propagate; reads may temporarily see stale data. |
| Elasticsearch | Distributed search/indexing system used for fast multi-field queries and fuzzy matching. |
| Index | Elasticsearch’s logical collection of documents, roughly analogous to a table but optimized for search. |
| Mapping / schema | Elasticsearch’s field definitions; “non-rigid” still benefits from consistent mappings. |
| Query DSL | Elasticsearch’s JSON query language; libraries can help build these queries safely. |
| Bool query (must/should/filter) | Common pattern to combine strict filters with optional scoring clauses. |
| Highlighting | Elasticsearch feature that can return matched snippets, useful for UI display and explainability. |
| Cross-index join | SQL-like join between datasets stored in different indices; Elasticsearch discourages this due to cost. |
| In-memory join | Joining small intermediate results in the application process rather than inside the database. |
| RDS / Postgres | Relational database used by the Capital application system for transactional storage. |
| Hive (OLAP) | Batch analytics system, not suitable for real-time onboarding checks. |
| DynamoDB | NoSQL key-value/document store that was considered but didn’t meet fuzzy multi-field search needs. |
| Go (Golang) | Language used for the service and for Elasticsearch client libraries in the blog. |
| Olivere Elasticsearch client | A Go client offering a query builder/DSL, used for complex queries in this system. |
| Upsert | Update-or-insert operation used for ingesting/updating documents in Elasticsearch. |
| Dashboard | UI used by underwriters to review match outputs during manual underwriting. |
| Instant disbursal | Flow where the product wants to approve/reject quickly, relying on automated checks. |
| Open market vs non-open market | In the blog’s phrasing, “non-open market” indicates customers already in Razorpay’s ecosystem. |

## TL;DR (5 bullets max)

- **Razorpay Capital built a dedupe/fraud-matching service** that checks every onboarding application against multiple identity signals (PAN/phone/GSTIN + fuzzy name/address) and team-managed lists.
- **Elasticsearch is the core query engine** because it supports fast multi-field search over \(>7M\) merchants and fuzzy matching, with acceptable eventual consistency.
- **They avoid cross-index joins by design**: query customer indices first, then query list indices for the small match set, then join results in-memory.
- **They persist “snapshots” of match outcomes** so underwriters can audit decisions and handle application edits cleanly.
- **Reported impact**: ~5% applications flagged, ~30 crores INR (≈ 3.6M USD) potentially bad loans avoided, plus ~44% identified as existing ecosystem customers.

## 1. Prerequisites — concepts you need first

### Identity matching vs “entity resolution”

**What it is:** Entity resolution is deciding whether two records refer to the same real-world entity (a person or business), even if some fields differ.
**Why it matters here:** Fraud and “duplicate merchants” are entity-resolution problems: the same merchant tries to look different to get more credit.
**How it works (tiny example):**
If application A has PAN `ABCDE1234F` and application B has PAN `ABCDE1234F`, that’s a high-confidence same entity.
If PAN differs but address and name are similar, you may still treat it as “possible same entity” (grey match).

### Exact matching vs fuzzy matching

**What it is:** Exact matching checks equality (phone equals phone).
Fuzzy matching allows small edits and still matches (typos, abbreviations).
**Why it matters here:** Names and addresses are messy.
Fraudsters also intentionally introduce minor edits.
**How it works (tiny example):**
`"Shruti Wadnerkar"` vs `"Shruti Wadnerker"` differ by one character.
📄 From the source: the system supports fuzzy matching for name/address.
🧠 Engineering knowledge: Elasticsearch “fuzzy” queries use edit distance (Levenshtein) to match similar terms.

### Blocklists, allowlists, and “parameter-level” lists

**What it is:** A blocklist is a set of disallowed identities.
An allowlist is an explicitly allowed set.
Parameter-level lists can list not only a merchant, but also a specific attribute (phone, PAN, GSTIN).
**Why it matters here:** If the *phone number* is known-bad, you want to catch it even if the merchant record is “new”.
**How it works (tiny example):**
Blocklist contains phone `+91-90000-11111`.
New application has that phone → reject (even if PAN is new).

### Eventual consistency and ingestion lag

**What it is:** Eventual consistency means recent writes may not be visible to reads immediately.
**Why it matters here:** The dedupe decision is made in real time, but data arrives asynchronously into Elasticsearch.
So the system must tolerate small staleness windows.
**How it works (tiny example):**
At time T0 a merchant is blocklisted.
At time T0+30s the list-management index is updated.
Applications in that 30s window might not see the update unless the system compensates (e.g., retries, or reads from the source-of-truth too).
📄 From the source: they explicitly accept eventual consistency for writes.

### Why “joins” are hard in distributed search

**What it is:** A join needs data from two datasets to be combined for a single query result.
In a distributed system, that can require moving lots of data across nodes.
**Why it matters here:** The blog’s “clever trick” is specifically a join workaround.
**How it works (tiny example):**
You search payments index and get 10 candidate MIDs.
Then you look up list-status only for those 10.
This avoids scanning/joining across 7 million merchants.
🧠 Engineering knowledge: Elasticsearch docs explicitly note full SQL-style joins are prohibitively expensive, offering limited join-like features within a single index instead.

### Latency budgets in risk checks

**What it is:** In an onboarding/credit flow, risk checks add to user-visible latency.
**Why it matters here:** The system is required to support “instant” approve/reject with minimal latency.
**How it works (tiny example):**
If the product needs to respond in 2 seconds, and dedupe takes 1.5 seconds, you can’t add more checks later.
So dedupe must be fast and predictable (bounded query cost, timeouts, caching).

## 2. The problem

📄 From the source: Razorpay Capital needs to avoid lending to:
- Known defaulters.
- Fraudsters.
- Or the same entity masquerading as multiple entities.

📄 From the source: Requirements implied by the post:
- **High recall for known-bad identities:** if someone is on a blocklist, they must be caught.
- **Reasonable precision:** avoid false positives that block good merchants.
- **Explainability:** underwriters need to see “what matched” and “why”.
- **Auditability:** store snapshots because applications can be edited and decisions must be reviewed later.
- **Extensibility:** new data sources and new lists must be pluggable over time.
- **Latency:** decisions must be usable in instant disbursal paths.
- **Scale:** search across \(>7M\) merchants, with more arriving daily.

📄 From the source: Previous/adjacent solution existed in the payment gateway business:
- Elasticsearch-based match against predefined blocklists.
- But too limited (didn’t cover match types, lists, snapshotting, richer ingestion, etc.).

📄 From the source: Why the new design is needed now:
- They expanded from serving only existing ecosystem merchants to onboarding “outside” customers.
- That increases the “unknown applicant” risk surface and makes dedupe/fraud checks more critical.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Sources["Customer data sources (systems of record)"]
    P["Payments system"]
    C["Capital applications (RDS)"]
    L["List management service (custom lists)"]
  end

  subgraph Ingest["Async ingestion (reconstructed)"]
    PI["Payments ingestor"]
    CI["Capital ingestor"]
    LI["List ingestor"]
  end

  subgraph ES["Elasticsearch cluster"]
    ESp["Payments index"]
    ESc["Capital index"]
    ESl["List management index"]
  end

  subgraph Dedupe["Dedupe / duplication check service"]
    API["Check API (onboarding call)"]
    Join["In-memory join + decision"]
    Snap["Snapshot store (match + reasons)"]
    Get["Get endpoint"]
  end

  Onb["Onboarding system"] -->|"dedupe check"| API
  API -->|"query"| ESp
  API -->|"query"| ESc
  API -->|"candidates (MIDs/params)"| Join
  Join -->|"query list status"| ESl
  Join -->|"write snapshot"| Snap
  Get -->|"read snapshot"| Snap
  Onb -->|"Get snapshot"| Get
  Dash["Underwriting dashboard"] -->|"Get snapshot"| Get

  P --> PI --> ESp
  C --> CI --> ESc
  L --> LI --> ESl
```

In simple terms: Razorpay copies merchant/application/list data into Elasticsearch for fast search.
When a new application arrives, the dedupe service searches the customer indices for matches, looks up list status for the small set of matches, joins the results in the service, then returns a decision and persists a snapshot for audit and UI.

## 4. How it works — step by step

We’ll trace one running example end-to-end.
This example is **illustrative** but matches the blog’s described fields and flows.

### Running example: new corporate card application

💭 Assumption / hypothetical: A merchant applies for a corporate credit card with:
- MID: `cap_app_8821` (application identifier)
- Name: `Aarav Trading Pvt Ltd`
- Address: `12 MG Road, Bengaluru`
- Phone: `+91-90000-11111`
- PAN: `AAECA1234K`
- GSTIN: `29AAECA1234K1Z5`

📄 From the source: the system matches on multiple parameters like phone, PAN, GSTIN, and supports fuzzy matches on name/address.

### Step-by-step flow

1. **Onboarding calls dedupe** with the application payload.
2. **Dedupe chooses match strategies** based on which parameters exist:
   - exact: phone, PAN, GSTIN
   - fuzzy: name, address
3. **Dedupe queries Payments index** to find candidate merchants:
   - exact match query on phone/PAN/GSTIN
   - plus optional fuzzy query clauses on name/address
4. **Dedupe queries Capital index** similarly (because capital data is stored separately and may have different history).
5. **Dedupe unions candidates** and extracts a small set of identifiers (e.g., MIDs) and matching parameters.
6. **Dedupe queries list-management index** to learn list status:
   - Is any matched MID blocklisted?
   - Is the phone/PAN/GSTIN itself blocklisted?
   - Is it allowlisted/whitelisted?
7. **Dedupe joins results in-memory** and decides:
   - **bad match** → auto-reject
   - **grey match** → manual review, show evidence
   - **good match** → allow (or treat as an existing ecosystem customer)
8. **Dedupe writes a snapshot** capturing:
   - all matches found
   - match types and matched fields
   - list hits
9. **Consumers fetch snapshot** via `Get` endpoint:
   - onboarding uses it for instant decisions
   - underwriting dashboard uses it for review and audit

### Sequence diagram (reconstructed from text)

```mermaid
sequenceDiagram
  participant O as Onboarding
  participant D as DedupeService
  participant EP as ElasticPaymentsIndex
  participant EC as ElasticCapitalIndex
  participant EL as ElasticListIndex
  participant S as SnapshotStore

  O->>D: Check(application fields)
  D->>EP: Search exact + fuzzy matches
  EP-->>D: Candidate merchants (small set)
  D->>EC: Search exact + fuzzy matches
  EC-->>D: Candidate applications (small set)
  D->>EL: Lookup list status for candidates
  EL-->>D: Listing hits (block/allow)
  D->>S: Persist snapshot (matches + reasons)
  S-->>D: Snapshot ID
  D-->>O: Decision + snapshot reference
  O->>D: Get(snapshot ID)
  D-->>O: Snapshot detail for UI and audit
```

## 5. Deep dive — internals

### 5.1 Data model: what counts as “the same customer”?

In simple terms: the system needs a robust notion of identity.
Some fields are stable (PAN/GSTIN), some are noisy (name/address), and some can change legitimately (phone).

📄 From the source: Matching is done on multiple parameters like phone number, PAN, GSTIN, and fuzzy on name/address.
📄 From the source: Data may differ across time (e.g., founders using different phone numbers under the same account).

🧠 Engineering knowledge: A practical approach is to treat signals differently:
- **Strong identifiers** (PAN, GSTIN) → exact match, high confidence.
- **Medium identifiers** (phone) → exact match but allow legitimate changes.
- **Weak identifiers** (name/address) → fuzzy match, used to support but not solely decide.

Tiny signal-strength table (illustrative):
| Signal | Match | Typical decision use |
|---|---|---|
| PAN/GSTIN | exact | can drive auto-reject/auto-allow (high confidence) |
| Phone | exact | strong evidence, but often needs context |
| Name/address | fuzzy | supporting evidence, commonly leads to grey |

💭 Assumption / hypothetical: A match policy might look like:
- PAN exact match OR GSTIN exact match → “high confidence same entity”.
- Phone exact match + fuzzy name match → “medium confidence”.
- Only fuzzy name/address → “low confidence / grey”.

This is consistent with the blog’s “good/bad/grey” concept, but the exact thresholds are not specified.

### 5.2 Ingestion pipelines and schema normalization

In simple terms: they copy data from multiple systems into Elasticsearch and keep field schemas aligned so the dedupe service can query all sources consistently.

📄 From the source: Payments data is already in Elasticsearch and has \(>7M\) merchants.
📄 From the source: Capital application data is stored in RDS (separate to avoid overrides).
📄 From the source: Each source asynchronously feeds an Elasticsearch cluster into its own index.
📄 From the source: Ingestors ensure the same schema is maintained across source indexes.
📄 From the source: A list management service pushes list data to a separate list-management index.

Reconstructed ingestion sketch:

```mermaid
flowchart TD
  P["Payments DB/services"] -->|"async feed"| PI["Payments ingestor"]
  C["Capital RDS"] -->|"async feed"| CI["Capital ingestor"]
  L["List management service"] -->|"async feed"| LI["List ingestor"]

  PI -->|"upsert docs"| ESp["ES: payments index"]
  CI -->|"upsert docs"| ESc["ES: capital index"]
  LI -->|"upsert docs"| ESl["ES: list index"]

  Note["Schema normalization: common field names for phone/PAN/GSTIN/name/address"] --- PI
  Note --- CI
```

🧠 Engineering knowledge: Schema normalization matters because “query once across multiple indices” only works cleanly when:
- Field names match (`pan`, not sometimes `PAN` or `tax_id`).
- Field types are consistent (keyword vs text, normalizers, analyzers).
- Canonicalization is applied (phone formatting, address normalization, uppercasing PAN).

💭 Assumption / hypothetical: Typical normalization steps:
- Phone: remove spaces, store E.164 variant, also store last-10 digits.
- PAN: uppercase and validate pattern.
- GSTIN: uppercase and validate checksum.
- Name: store as analyzed text + a normalized keyword.
- Address: store as analyzed text + tokenized components (city/state/pincode).

### 5.3 Database choice: why Elasticsearch fits the requirement

In simple terms: they need fast, flexible, multi-field matching (including fuzzy matching) over millions of records, and Elasticsearch is designed for that query pattern.

📄 From the source: They needed:
- Search across all customers with differing schemas.
- Multi-column search over ~7 million records.
- Read-heavy, eventual consistency acceptable.
- Fuzzy matching on address.
📄 From the source: They ruled out RDS/Postgres and Hive.
📄 From the source: They compared DynamoDB vs Elasticsearch and chose Elasticsearch.

🧠 Engineering knowledge: The key functional difference is “search” vs “lookup”:
- DynamoDB is excellent for key-based lookups (partition key), and some secondary indexes, but not for arbitrary fuzzy text search across many fields.
- Elasticsearch indexes tokens in inverted indices, making multi-field search fast, and supports fuzziness and analyzers.

Mini worked example (illustrative):

| Need | Elasticsearch | RDS |
|---|---|---|
| Find “similar” name/address | fuzzy + analyzers | custom FTS tuning |
| Score candidates across fields | `should` scoring | harder to express/scale |

### 5.4 Matching algorithm as a two-stage search + join

In simple terms: stage 1 finds a small candidate set, stage 2 enriches it with list status, then the service decides.

📄 From the source: The service queries source indexes first and then queries list-management index, joining results in-memory to work around cross-index join limitations.

Why this “two-stage” approach is a good fit:
- Stage 1 is the expensive “search across 7M” part.
- Stage 2 becomes cheap because it only touches a small number of candidates.

#### Stage 1: candidate search

💭 Assumption / hypothetical: A simplified Elasticsearch query shape for the running example might be:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "terms": { "status": ["active"] } }
      ],
      "should": [
        { "term": { "pan.keyword": "AAECA1234K" } },
        { "term": { "gstin.keyword": "29AAECA1234K1Z5" } },
        { "term": { "phone_e164.keyword": "+919000011111" } },
        { "fuzzy": { "name": { "value": "Aarav Trading Pvt Ltd", "fuzziness": "AUTO" } } },
        { "fuzzy": { "address": { "value": "12 MG Road Bengaluru", "fuzziness": "AUTO" } } }
      ],
      "minimum_should_match": 1
    }
  }
}
```

🧠 Engineering knowledge (grounded by docs): Elasticsearch “fuzzy” queries expand the search term within a Levenshtein edit distance and then match expansions.
The docs warn that large expansion counts can hurt performance (e.g., `max_expansions` too high).

#### Stage 2: list lookup

📄 From the source: List management data is stored in a separate list management index.
The system queries it after finding candidates.

💭 Assumption / hypothetical: A list index document model could be:
- One document per “listed item”:
  - `list_type`: `media_blocklist`, `defaulter_90d`, `strategy_whitelist`
  - `entity_type`: `mid` or `pan` or `phone` or `gstin`
  - `entity_value`: e.g., `AAECA1234K`
  - `reason` and timestamps

Then the dedupe service can lookup list entries for:
- candidate MIDs
- the incoming application’s PAN/phone/GSTIN
- any matched attributes discovered in stage 1

#### Why “in-memory join” is the right workaround

📄 From the source: Elasticsearch does not support cross-index joins and they overcome it by joining in-memory over a small subset.
🧠 Engineering knowledge (grounded by docs): Elasticsearch docs highlight that SQL-style joins are prohibitively expensive; join-like features are constrained and designed to scale.

### 5.5 Good / bad / grey: decision logic and explainability

In simple terms: the output needs to drive automation when confident, and drive humans when uncertain.

📄 From the source: The service categorizes matches into good/bad/grey.
📄 From the source: Red flags lead to auto-rejection, ambiguity leads to a rich UI for underwriters.

One pragmatic way to implement this is a rules + score hybrid:

| Match evidence | Likely decision | Why |
|---|---|---|
| PAN blocklisted OR MID blocklisted | **Bad** | Strong identifier directly flagged. |
| PAN exact match to previously defaulted MID | **Bad** or **Grey** | Depends on the “defaulted” definition and recency policy. |
| Phone matches blocklisted phone | **Bad** | Parameter-level listing catches reuse attacks. |
| Fuzzy name+address match only | **Grey** | Too noisy to auto-reject safely. |
| Exact PAN match to an allowlisted “group” record | **Good** | Strategy whitelist supports enterprise structures. |

💭 Assumption / hypothetical: The actual thresholds are organization-specific; the blog does not publish exact scoring/rules.

### 5.6 Snapshots: supporting edits and auditing

In simple terms: every check result is persisted so later reviewers can see what happened at that point in time, even if data changes.

📄 From the source: They “enable multiple checks in case of application edits and snapshot the results for ease of auditing.”
📄 From the source: Once results are calculated, a snapshot is created storing match type and matching parameters and is returned via the Get endpoint.

🧠 Engineering knowledge: Snapshotting solves two common problems:
- **Time travel:** data in Elasticsearch changes (new lists, updated merchant profile), but you want the decision based on what was known when you decided.
- **Repeatability:** if an underwriter asks “why did we reject?”, you can show the stored evidence rather than recomputing.

💭 Assumption / hypothetical: Snapshot record fields:
- `snapshot_id`, `application_id`, timestamps
- raw input fields (normalized)
- list hits (which list, which entity, reason)
- candidates returned (MID, matched fields, scores)
- final decision (good/bad/grey) and explanation

Minimal snapshot example (illustrative):

```json
{"snapshot_id":"snap_001","application_id":"cap_app_8821","decision":"bad",
 "matched_on":["pan","phone"],
 "list_hits":[{"entity_type":"phone","entity_value":"+919000011111","list_type":"media_blocklist"}]}
```

### 5.7 Query-building in Go: hybrid client strategy

In simple terms: complex Elasticsearch queries are easy to get wrong as hand-built JSON strings, so they used a DSL builder for complex queries and the official client for simpler ones.

📄 From the source: They evaluated official Go library vs Olivere.
📄 From the source: They used a hybrid approach:
- Official library for simple queries like upsert (wrapped).
- Olivere for complex queries (wrapped).
📄 From the source: Motivation included speed of delivery and easier future upgrades.

🧠 Engineering knowledge: Wrapping clients is a classic “dependency firewall”:
- You expose your own interface like `SearchCustomers(ctx, querySpec)`.
- Internally you map it to a particular client’s types.
- If you swap libraries later, only the adapter changes.

Tiny interface sketch (illustrative):

```go
type DedupeSearch interface { SearchCandidates(ctx context.Context, q QuerySpec) ([]Candidate, error) }
```

### 5.8 Underwriting dashboard: making matches actionable

In simple terms: humans need structured evidence, not just “matched = true”.

📄 From the source: Underwriters use a dashboard, and the blog shows a sample screenshot.
📄 From the source: They check fraud matches alongside bank statements, bureaus, and other details.

🧠 Engineering knowledge: A good UI for this tends to show:
- the matched entity (MID / application)
- matched fields with highlights (e.g., address lines)
- list hits (which list and why)
- confidence levels and “why grey”

Example “matches” table (illustrative):

| Candidate | Evidence | Suggested action |
|---|---|---|
| `mid_123` | PAN exact match + defaulter list hit | reject |
| `mid_991` | fuzzy name/address only | manual review |

Because the screenshot itself can’t be parsed here, the exact UI layout is not reproduced.

## 6. Scaling & performance math

The blog gives one hard scale number and one impact number.
We’ll use those plus clearly labeled assumptions to reason about bottlenecks.

### Known facts from the post

📄 From the source: Payments world has more than **7 million merchants** in Elasticsearch.
📄 From the source: The workload is read-heavy and eventual consistency for writes is acceptable.
📄 From the source: Dedupe flagged ~**5%** of applications, ~**30 crores INR** potentially bad loans avoided.

### What’s the bottleneck likely to be?

🧠 Engineering knowledge: For Elasticsearch-backed services, bottlenecks are usually:
- query fan-out across shards/indices
- high-cardinality fuzzy queries (expensive expansions)
- heap pressure from large result sets or heavy aggregations
- ingestion backpressure (indexing throughput vs refresh)

This system is optimized by design to avoid huge result sets:
it wants a *small* candidate set and then enriches it via stage 2.

### Back-of-envelope latency budget (illustrative)

💭 Assumption / hypothetical: Suppose an onboarding flow allocates ~200 ms to dedupe at p95.
Breakdown could look like:
- 60 ms: search payments index
- 60 ms: search capital index
- 20 ms: list lookup
- 20 ms: in-memory join + scoring
- 40 ms: snapshot write + response overhead

If fuzzy queries are used aggressively, they can dominate latency.
The Elasticsearch docs warn that fuzzy expansion parameters can cause poor performance at high expansions.

### Throughput growth: 10x and 100x

💭 Assumption / hypothetical: If onboarding request rate grows 10x:
- The ES clusters need more capacity (more data nodes, better shard planning).
- The service should reduce query cost:
  - prefer exact matches first, only do fuzzy if needed
  - cap fuzzy expansions
  - early-stop once a “bad” blocklist hit is found

At 100x:
- You likely need stronger prefilters:
  - deterministic keys (PAN/GSTIN/phone) in dedicated keyword fields
  - routing by a stable key so queries hit fewer shards
- You may need a separate “fast-path” key-value store for the strongest signals (PAN/phone → MID).
This is an architectural extension, not described in the blog.

## 7. Design decisions & alternatives

### Elasticsearch vs relational DB vs DynamoDB (why ES wins here)

| Option | Pros | Cons | Fit for this system |
|---|---|---|---|
| RDS/Postgres | Strong transactions, joins, constraints, easy auditing | Hard to do fast fuzzy text search; schema rigidity; multi-field search at scale is awkward | 📄 From the source: ruled out |
| Hive / OLAP | Great for large batch analytics | Not real-time | 📄 From the source: ruled out |
| DynamoDB | Great predictable key lookups and scaling | Not designed for fuzzy multi-field search across many attributes | 📄 From the source: considered, not chosen |
| Elasticsearch | Designed for multi-field search + fuzzy; flexible schema; proven at Razorpay | Operational overhead; fuzzy queries can be expensive; no cross-index joins | 📄 From the source: chosen |

### Alternative architecture: key-index first, then ES

🧠 Engineering knowledge: Another common approach for identity matching is:
- maintain a deterministic “identity index” (PAN→entity, phone→entity) in a KV store
- use ES only for fuzzy/weak signals

This can reduce ES load and make worst-case latency more predictable.
But it adds data model complexity and consistency challenges.
The blog’s approach keeps one main query engine (ES) and applies in-memory join for list status.

### Alternative to in-memory join: denormalize list status into customer docs

🧠 Engineering knowledge: You could denormalize list flags into the Payments/Capital documents.
Then a single query could answer “is this MID listed”.
Tradeoffs:
- faster reads
- but harder writes: list changes must fan out to many customer docs
- potential inconsistencies during propagation

The blog’s design chooses a separate list index and does enrichment after finding candidates.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Ingestion lag from sources to Elasticsearch | Metrics: ingest queue depth, indexing latency, document freshness | Missed matches (false negatives) if data not yet indexed | Retry check, or consult system of record for critical signals | Backpressure handling, SLOs on lag, alerting |
| Elasticsearch cluster overload | Elevated search latency, timeouts, node CPU/heap, rejected threads | Slow onboarding, degraded instant approval | Degrade gracefully (exact-only mode), increase capacity | Query cost caps, shard planning, circuit breakers |
| Fuzzy query explosion (too many expansions) | Query profiling, high CPU, slow search | High latency and unpredictable p95/p99 | Tighten fuzziness, increase prefix length, reduce fields | Use exact-first, tune mappings/analyzers |
| Bad schema drift between indices | Matching failures, missing fields | False negatives/positives | Reindex with corrected mappings | Strong schema contracts + ingestion validation |
| List-management data incorrect (wrong listing) | Human reports, anomaly detection | Wrong rejects (false positives) or wrong approvals | Roll back list entry, re-run checks, audit snapshots | Access controls, approvals for list edits, logging |
| Snapshot store unavailable | Error rates, failed writes | Lost audit trail, UI can’t show evidence | Fallback to returning inline response, retry async | Highly available storage, write buffering |
| Dedupe service bug in join logic | Mismatch between search candidates and list hits | Wrong decisions | Rollback release, replay test corpus | Property tests, golden datasets, canarying |
| Duplicate records across sources | Multiple candidates for one entity | Grey matches increase, underwriting load rises | Improve entity resolution rules | Better canonicalization + dedupe at ingest |

## 9. Critical evaluation

### Strengths

- 📄 From the source: The system is designed around real underwriting needs (good/bad/grey + rich evidence).
- 📄 From the source: Snapshotting is a strong operational choice for auditing and edits.
- 📄 From the source: The two-stage query + in-memory join avoids expensive joins and keeps query costs bounded.
- 🧠 Engineering knowledge: Reusing existing Elasticsearch infrastructure accelerates delivery and reduces operational unknowns.

### Weaknesses / risks

- 📄 From the source: Eventual consistency is acceptable, but in fraud detection, staleness windows can be costly.
- 🧠 Engineering knowledge: Fuzzy matching can create false positives, increasing manual underwriting load or rejection errors.
- 🧠 Engineering knowledge: If too many attributes are matched across too many fields, “grey” may dominate, reducing automation value.

### Improvements (clearly not claimed by the blog)

💭 Assumption / hypothetical improvements:
- Maintain a deterministic “strong-signal index” (PAN/GSTIN/phone → entity) to reduce ES queries.
- Implement adaptive query plans: start with exact, only add fuzzy if exact returns nothing.
- Use model-based scoring (learned weights) to reduce grey matches while controlling false positives.
- Add continuous evaluation: labeled datasets of known fraud/duplicates, measuring precision/recall drift.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start from the business risk: unsecured credit needs strong guardrails.
- Define the identity resolution problem: detect re-onboarding and duplicates across millions of merchants.
- Explain why search is the right tool: multi-field, fuzzy matching, fast reads.
- Emphasize the two-stage pattern:
  - search to get a small candidate set
  - enrich from list index
  - decide + snapshot
- Close with operational concerns: latency, staleness, explainability, auditability.

### Follow-up questions (with model answers)

**Q1: How do you control false positives in fuzzy matching?**
<details><summary>Answer</summary>
Use fuzzy matches as supporting evidence, not sole reject criteria.
Require at least one strong-signal match (PAN/GSTIN/phone) for auto-reject.
Tune analyzers, `prefix_length`, `max_expansions`, and keep a manual-review path (grey).
</details>

**Q2: Why not just store everything in Postgres and query it?**
<details><summary>Answer</summary>
Because the core query is “search across many fields, including fuzzy text search, at low latency over millions of records”.
Postgres can do text search, but at this scale and flexibility it’s operationally harder and typically slower.
The blog explicitly chose Elasticsearch for indexing and fuzziness.
</details>

**Q3: How do you handle data freshness if Elasticsearch is eventually consistent?**
<details><summary>Answer</summary>
You measure ingestion lag and treat it as a reliability SLO.
For critical blocklist updates you may add a fast path (write-through cache or direct lookup to source of truth).
You also snapshot decisions so you can later see what was known at decision time.
</details>

**Q4: Why is an in-memory join safe here?**
<details><summary>Answer</summary>
Because the join is only over the small candidate set returned by stage-1 search.
You’re not joining 7 million docs, you’re joining maybe tens of candidates with a small set of list hits.
This avoids expensive distributed joins inside Elasticsearch.
</details>

**Q5: What are the key metrics you’d monitor?**
<details><summary>Answer</summary>
Search latency (p50/p95/p99) by query type, error rates, ES cluster health, ingestion lag per source, snapshot write success rate, and decision distribution (good/bad/grey) over time.
Also monitor false-positive and false-negative rates with a labeled evaluation set.
</details>

**Q6: How do you make this system resilient during ES outages?**
<details><summary>Answer</summary>
Define a degraded mode: exact-only checks or only the strongest blocklist signals.
Use circuit breakers and timeouts so onboarding doesn’t hang.
For critical decisions, fail closed (manual review) rather than fail open (approve), depending on product requirements.
</details>

### Common mistakes candidates make

- Treat fuzzy matching as “magic” without discussing cost and false positives.
- Ignore data freshness and ingestion lag.
- Skip explainability/auditability even though underwriting needs it.
- Assume joins are free in distributed systems.

## 11. Key insights & reusable patterns

- **Two-stage search + enrichment**: search big dataset to get a small set, then do richer lookups on that small set.
- **Snapshot for audit**: persist decision evidence to support edits and later review.
- **Parameter-level lists**: block/allow on attributes, not only on entity IDs.
- **Dependency firewall**: wrap third-party clients to reduce upgrade risk.

## 12. Common misconceptions

- “If it’s in Elasticsearch it’s always up-to-date.”  
  Eventual consistency means you must measure and manage staleness.

- “Fuzzy matching always improves fraud detection.”  
  It can also increase false positives and latency if not constrained.

- “You need joins to combine datasets.”  
  Many systems instead use denormalization or staged queries + application-side joins.

## 13. Revision cheat sheet

- **Goal**: prevent lending to known fraud/defaulters and avoid duplicate identities getting extra credit.
- **Core engine**: Elasticsearch search over Payments + Capital indices.
- **Signals**: exact (PAN, phone, GSTIN) + fuzzy (name, address).
- **Lists**: custom block/allow lists, even at parameter level.
- **Join trick**: search first, then list lookup, then in-memory join.
- **Operational glue**: snapshots + Get endpoint + underwriting dashboard.
- **Impact**: ~5% flagged, ~30 crores INR avoided, ~44% existing ecosystem identified.

## 14. Self-test questions

**1) Why is this an “entity resolution” problem and not just a simple blocklist check?**
<details><summary>Answer</summary>
Because the same real-world merchant can appear under multiple records with partially different fields, and fraudsters exploit that.
A single static blocklist check misses relationships and near-duplicates.
</details>

**2) Why does Elasticsearch fit better than DynamoDB for fuzzy matching?**
<details><summary>Answer</summary>
DynamoDB is optimized for key lookups, not approximate text matching across many fields.
Elasticsearch is built for text search with analyzers and fuzziness.
</details>

**3) What’s the performance benefit of doing the join in-memory?**
<details><summary>Answer</summary>
You join over the tiny candidate set, not the full dataset.
This avoids an expensive distributed join across many shards/nodes.
</details>

**4) Why snapshot results instead of recomputing them whenever needed?**
<details><summary>Answer</summary>
Snapshots preserve “what was known then”, support auditing, and handle application edits without losing prior decisions.
Recomputing later can produce different results after data changes.
</details>

**5) Give one reason fuzzy matching can be dangerous operationally.**
<details><summary>Answer</summary>
It can increase query cost and tail latency due to expansions, and it can raise false positives, pushing more work to manual underwriting or rejecting good merchants.
</details>

**6) What’s one concrete mitigation for eventual consistency in this design?**
<details><summary>Answer</summary>
Monitor ingestion lag and treat it as an SLO, add retries or a fast path for critical list updates, and bias toward “manual review” when data freshness is uncertain.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + What is Razorpay Capital? | Duplicate/fraud detection for a lending business offering cash advances, instant settlements, and cards | 📰 plain English, TL;DR |
| Problem statement | Unsecured credit, need underwriting and guardrails | 📰 plain English, §2 |
| Underwriting + intent-to-pay relationships | Ability + intent checks, including known defaulters and block/allow relationships | 📰 plain English, §2 |
| Scale challenge | Millions of customers, changing patterns | 📰 plain English, §2 |
| Business expansion | Offering outside ecosystem raises risk | 📰 plain English, §2 |
| Importance scenarios | Re-onboarding after blocklist and missed duplicates leading to excess credit (NPA risk) | 📰 plain English |
| Legacy systems issue | Multiple blocklists + checks become complex | 📰 plain English |
| Proposed solution | Service checks every onboarded customer across parameters | 📰 plain English, §3 |
| Matching parameters | Phone, PAN, GSTIN, etc. | 📰 plain English, §4 |
| Auto reject vs manual | Red flags reject, ambiguity shown to underwriting | 📰 plain English, §5.5 |
| Solution building list | good/bad/grey, exact+fuzzy, snapshots, custom lists, low latency | 📰 plain English, §5.5–§5.6 |
| Existing internal service | Payment gateway service used ES + blocklist | 📰 plain English, §2 |
| Iterative approach | Phase 1 MVP then Phase 2 custom lists | 📰 plain English |
| Phases 1–2 details | MVP reuse (PAN+phone, some manual) then custom lists and automated matching | 📰 plain English, Keywords |
| Design and Data | Data spread across sources, changes over time, founder example | 📰 plain English, §5.1 |
| Scale fact | Payments has >7 million merchants in ES | 📰 plain English, §6 |
| Capital storage | Capital app data stored in RDS to avoid overrides | 📰 plain English, §5.2 |
| Multi-source ingest | Async feeds to ES indices, registered with dedupe | 📰 plain English, §5.2 |
| List management index | List service pushes to separate index | 📰 plain English, §5.4 |
| Ingestion pipelines figure | Diagram of ingestors and indices | §3 + §5.2 (reconstructed Mermaid) |
| DB choice criteria | Schema differences, 7M+ records, read-heavy, eventual consistency, fuzzy address | 📰 plain English, §5.3 |
| Ruled out RDS/Hive | RDS and Hive not suitable | 📰 plain English, §5.3 |
| DynamoDB vs ES | Compared; ES meets needs | 📰 plain English, §7 |
| Cross-index join limitation | ES lacks cross-index joins; solve with in-memory join | 📰 plain English, §5.4 |
| Matching approach flow figure | Query source indices then list index then join | §4 sequence + §5.4 |
| Snapshot + Get endpoint | Store match type/params, expose via Get | 📰 plain English, §5.6 |
| Query building | Official Go client vs Olivere; hybrid wrappers | 📰 plain English, §5.7 |
| Output consumption | Instant disbursal + underwriting dashboard | 📰 plain English, §5.8 |
| Dashboard screenshot figure | Sample UI screenshot shown | §5.8 (not reproduced, explained) |
| Impact | ~5% flagged; ~30 crores INR avoided; ~44% non-open market | 📰 plain English, TL;DR, §6 |
| Future plan | Integrate 3rd party fraud vendors + credit bureaus | 📰 plain English |

## References

- Razorpay Engineering: [How does Razorpay Capital Detect Duplicate or Fraud Merchants?](https://engineering.razorpay.com/how-does-razorpay-capital-detect-duplicate-or-fraud-merchants-5ddc67e1535a)
- Elasticsearch docs: [Fuzzy query](https://www.elastic.co/guide/en/elasticsearch/reference/current/query-dsl-fuzzy-query.html)
- Elasticsearch docs: [Joining queries](https://www.elastic.co/guide/en/elasticsearch/reference/current/joining-queries.html)
