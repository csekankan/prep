# Creating the Notion API — Explained
> **Source:** [Creating the Notion API](https://www.notion.com/blog/creating-the-notion-api) · Notion · 2022-01-20
> **Concept:** 10-api-design-and-gateways
> **Related sources used:** [Notion data model — note](notion-data-model.md) · none (no web access)
> **Access notes:** Source text was provided locally (includes the full article text). Original images/lightbox diagrams were not captured, so diagrams below are reconstructed from the text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
📄 From the source: Notion’s team had an ongoing joke: every time Notion announced anything, users replied “Where is the API?” Even when the announcement had nothing to do with an API. The demand was real, because integrations are how Notion can fit into the “inter-connected world” of tools people already use.

📄 From the source: Many users assume “a REST API is well-trodden territory” and ask what could be hard about it. The core answer is that **Notion is unusually flexible**: a page can contain arbitrarily nested structures, and databases can have advanced computed properties. Turning that into a clean, stable API forces you to make decisions about:

- How to represent **rich text and many block types** in a portable way.
- How to retrieve **arbitrary deep block trees** efficiently (pagination).
- How to expose **database properties** including relations and rollups without unbounded latency.
- How to **version** an API for long-term evolution.

📄 From the source: Notion frames the main API-design problem as “how to translate arbitrary trees of richly-formatted user content into a consistent API that integrates readily with other workflows.” They break it into:

- **Text inside blocks** (inline formatting like bold, highlights, inline equations, mentions).
- **Hierarchy across blocks** (blocks can have children nested arbitrarily deep).

### Representing page content: Markdown vs custom JSON
📄 From the source: Notion considered two contenders for representing page content over the API:

- **Markdown**: low fidelity but high portability (many tools already exist).
- **Custom JSON**: high fidelity but lower portability (clients must transform it).

📄 From the source: Markdown had real advantages:

- Lower implementation/maintenance: Notion already had Markdown import/export.
- Fewer breaking changes: a low-fidelity format gives you wiggle room.

📄 From the source: But Markdown failed the key requirement: **it cannot express enough of Notion’s content model**. Notion explicitly calls out formatting/features that “no widely-used Markdown implementation supports,” such as:

- Underlined or colored text
- Block or inline equations
- Callout blocks and toggle blocks
- Dynamic user and date mentions

📄 From the source: They also observed that “Markdown” is not one thing: the canonical spec is limited, and modern features (tables, fenced code blocks, strikethrough) came from a “Cambrian explosion” of dialects (GitHub-flavored, CommonMark, etc.). Documents often render differently across implementations, which is unacceptable if you’re trying to preserve Notion content faithfully.

📄 From the source: So Notion chose **custom JSON for rich text**. They note you can always build conversion tools later.

📄 From the source (footnote): Some Markdown supports embedded HTML as an escape hatch, but then you inherit JSON-like complexity plus the complexity of parsing HTML, so they didn’t seriously consider it.

### Paginating block hierarchies: breadth-first vs depth-first
📄 From the source: Notion pages are **trees of blocks**. Most blocks can have unlimited children nested arbitrarily deep (think outline lists or nested subpages). This turns “fetch my page contents” into “how do we batch blocks in responses?”

📄 From the source: They compare:

- **Breadth-first pagination**: return top-level blocks without children; clients fetch children separately and reassemble the tree. Better for performance, more work for clients.
- **Depth-first pagination**: return complete subtrees; clients may need many requests to get further down the page; and a single deeply nested block could be unbounded work, undermining pagination.

📄 From the source: Notion chose **breadth-first** for performance. This decision also pushes toward JSON: blocks have UUIDs and structure, so paginating is straightforward. With Markdown (mostly just strings/newlines), pagination would require inventing markers/identifiers and lots of string manipulation — essentially inventing a new Markdown variant.

### Versioning: per-resource vs global (date-tagged)
📄 From the source: Choosing a representation led to “how to evolve the API.” They outline:

- **Per-resource versioning** (URI `/v2/users` or `Accept: application/notion.v2+json`): lets you change endpoints in isolation, but upgrades become messy when endpoints depend on each other.
- **Global versioning**: any breaking change increments a global version, and requests include a version header (or default to the version at token creation).

📄 From the source: Notion chose **global versioning**, using a **date-tagged version header** (Stripe/AWS style) rather than `/v2/` in the URL. The rationale: dates encourage smaller, safer bumps instead of big “v2→v3” mental models.

## Fetching page properties: relations, rollups, and pagination
📄 From the source: Notion isn’t only documents; it supports databases where pages have properties defined by a schema. Many properties are “simple values” (user, multiselect, date, text) and can be returned as JSON directly.

📄 From the source: The tricky part is **advanced properties**:

- **Relations**: connect pages across databases.
- **Rollups**: aggregate properties from related pages (sum/avg/count/etc.).

### Relations: normalized storage causes many lookups
📄 From the source: Internally, relations are stored in a **normalized form**: for a page, the relation is an array of related page UUIDs (foreign keys into the other database). You can’t show raw UUIDs to users, so **loading a relation requires looking up each related page** to fetch human-readable properties.

📄 From the source: That means a single relation property can trigger many lookups — one per related page.

### Rollups: relations plus aggregation state
📄 From the source: A rollup is configured with:

- Related database
- Property (from that database)
- Operation (Sum, Average, Count, Max, etc.)

📄 From the source: Computing a rollup starts by loading the underlying relation. Then, for each related page, extract the relevant property and aggregate. Some operations are straightforward (Count), others require intermediate state (Sum/Average).

📄 From the source: Practical implication: more relations and rollups included on a page → more lookups and marshaling → longer response times. At enterprise scale, unbounded latency is unacceptable.

### Paginating relations: cursor-based
📄 From the source: Pagination needs a stable ordering. They describe:

- **Offset pagination**: easy but can drift when data changes live.
- **Cursor pagination**: client sends “cursor”; server returns next cursor; cursor can encode query params or a server-side scroll reference.

📄 From the source: Because relations can change in real time, Notion chose **cursor-based pagination** for relation properties, so each response returns a bounded number of related pages and a cursor to fetch the next batch.

### Paginating numeric rollups: encode accumulator in the cursor
📄 From the source: You can reuse relation pagination logic for rollups, but there’s a catch: rollups are computed live, and when you load relation pages incrementally, you don’t yet have all inputs for the final rollup value.

📄 From the source: Notion’s approach: compute a **partial aggregate** for each batch, and **hash/encode the accumulator into the cursor**. For example, for a sum rollup they describe:

- First response: compute partial sum for first batch, and encode \([offset, sumSoFar]\) into the cursor (their example mentions a value like 71 with an offset like 2).
- Next request: decode cursor into aggregation state (e.g., `{ "sum": 71 }`), incorporate next batch into the sum, emit updated cursor.
- After all batches: accumulator equals the final rollup.

📄 From the source: This works for rollups where:

- **Embarrassingly parallel** (MapReduce-able): you can combine partial results (rules out Median unless globally ordered).
- **Sub-linear state**: accumulator state stays small enough to fit in a cursor (rules out “show unique values” because the set grows linearly).

📄 From the source: For rollups that can’t be MapReduced, Notion returns underlying relation values and lets the client compute.

📄 From the source: Rollups over relation properties are even more complex, because each related page may itself need to fetch relations, creating **two dimensions of pagination**. Notion uses a **two-dimensional cursor API** for those cases.

## Building for users: quality-first tradeoffs
📄 From the source: Notion says it would have been easy to ship quickly and sacrifice quality, but they wanted the API to “live up to the promise of Notion”: powerful and flexible. That meant taking the hard route:

- Custom JSON representation for pages
- Versioning before beta launch
- New pagination scheme to handle dependent computations (rollups)

📄 From the source: They close by encouraging developers to try the API beta and build with it.

📄 From the source (footnote): They considered using different formats for read vs write (Markdown read, JSON write). They rejected it because developers need to read, edit, and write back without format mismatch.

## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| Block | A typed node in Notion’s content tree, e.g., paragraph, heading, list item, page, database row, image, toggle, callout. |
| Block tree | The hierarchical structure formed when blocks can contain children, nested arbitrarily deep. |
| Rich text | Text with inline annotations (bold/italic/color), inline objects (mentions), and possibly inline equations. |
| Inline annotation | A formatting “mark” applied to a span of text (e.g., bold). In Notion’s API this is represented structurally in JSON. |
| Mention | A dynamic inline reference to an entity (user/date/page), not just static text. |
| Inline equation | An equation embedded inside a text run, e.g. \(f(x)=x^2+1\). |
| Block equation | A standalone equation block, not representable in typical Markdown without extensions. |
| Callout block | A Notion block type for highlighted content (often with an icon), typically not portable to vanilla Markdown. |
| Toggle block | A collapsible block that contains child blocks; requires structure beyond plain text. |
| Markdown dialect | One of many incompatible “Markdown” extensions (e.g., GitHub-flavored, CommonMark) that parse/render differently. |
| Fidelity | How precisely an API format can represent the original Notion content without losing information. |
| Portability | How easily an API format can be consumed by common tooling and other systems. |
| Custom JSON schema | A Notion-defined JSON structure that explicitly models blocks, rich text, and properties. |
| Pagination | Splitting a potentially huge result into bounded “pages” so requests have predictable time and size. |
| Breadth-first pagination | Pagination that returns top-level items first, deferring children to later fetches. |
| Depth-first pagination | Pagination that returns complete subtrees first, potentially skipping later siblings until later calls. |
| UUID | A globally unique identifier; Notion uses UUIDs for blocks/pages, enabling stable references in JSON. |
| Structural metadata | IDs and parent/child references needed to reconstruct a tree (e.g., block UUID, has_children). |
| Global API versioning | A single version number/date applies to all endpoints; breaking changes create a new version. |
| Date-tagged API version | Version identifiers like `2022-06-28` rather than `v2`; encourages smaller upgrades. |
| Version header | A request header selecting an API version (e.g., Notion-Version-style header). |
| Database (Notion) | A collection where each row is a page with a schema-defined set of properties. |
| Page properties | Per-page fields defined by a database schema: text, select, relation, rollup, formula, etc. |
| Relation property | A property that stores links to pages in another database (many-to-many like). |
| Rollup property | A computed property that aggregates values from related pages, e.g., sum of prices. |
| Normalized storage | Storing relations as foreign keys (UUID arrays) instead of duplicating readable data. |
| Foreign key | An ID that references a record in another table/collection; here, a page UUID referencing another database’s page. |
| N+1 lookups | A performance pitfall: one request triggers many dependent fetches (one per related page). |
| Cursor pagination | Pagination where the client supplies a cursor token from a previous response to fetch the next page. |
| Offset pagination | Pagination where the client supplies an index/offset; sensitive to inserts/deletes during navigation. |
| Accumulator | Small state representing a partial aggregate (sum/count/max), carried across batches. |
| MapReduce-able (embarrassingly parallel) | A computation can be split into independent subsets and combined using an associative merge. |
| Two-dimensional cursor | A cursor that tracks progress in two nested pagination loops, e.g., paginating relations and their relations. |

## TL;DR (5 bullets max)
- **Notion chose custom JSON over Markdown** because preserving Notion’s rich block + rich-text model needs high fidelity, and “Markdown” is too inconsistent across dialects.
- **They paginate page content breadth-first** (top-level blocks first) for bounded server work, enabled by structured JSON with stable UUIDs.
- **They picked global, date-tagged versioning** (Stripe/AWS style) to make upgrades small and predictable.
- **Relations and rollups create unbounded work** unless you paginate and manage state carefully, because relations are stored as UUIDs and require many lookups.
- **For numeric rollups, Notion encodes aggregation state into the cursor**, enabling incremental computation across pages (when the rollup is MapReduce-able and state is small).

## 1. Prerequisites — concepts you need first
### Blocks as a typed content tree
**What it is:** A page is a tree, not a string. Each node is a block (paragraph, list item, toggle, etc.), and blocks can have children.
**Why it matters here:** Pagination and representation decisions only make sense if you think in trees with IDs.
**How it works (tiny example):** Suppose a page starts with a toggle that contains two bullet items:
```text
Toggle("Groceries")
  - Bullet("Milk")
  - Bullet("Eggs")
```
A JSON API can return the toggle node with `has_children=true` and `id=<uuid>`; clients can fetch children by `id` later.

### Fidelity vs portability (formats tradeoff)
**What it is:** Fidelity preserves information; portability makes it easy to consume with existing tools.
**Why it matters here:** Markdown is portable but loses Notion-specific structure; JSON is precise but custom.
**How it works (tiny example):** Underlined, colored, mentioned text:
```text
"@Ada" (mention) in red + underlined
```
Markdown has no standard way to encode mention objects or color; JSON can represent `{type:"mention", user_id:...}` plus `{color:"red"}`.

### Cursor-based pagination vs offset-based pagination
**What it is:** Offset pagination uses numeric offsets; cursor pagination uses opaque tokens that encode “where you left off.”
**Why it matters here:** Notion chooses cursor pagination for relations because live edits can reorder/resize results.
**How it works (tiny example):** If you fetch 2 items at a time:
- Offset: `?limit=2&offset=2`
- Cursor: `?limit=2&start_cursor=BASE64(...)` (cursor survives inserts better if designed well).

### Normalization and the N+1 query problem
**What it is:** Normalized relations store only IDs; loading “human-readable” info requires joining/lookup.
**Why it matters here:** Relations/rollups can trigger many page lookups, threatening latency.
**How it works (tiny example):** A product’s `customers=[p1,p2,p3]`. Returning names requires looking up 3 customer pages (or doing a batched join).

🧠 Engineering knowledge: “Normalized” means you store the relationship as foreign keys, not as duplicated “display” data. That keeps writes consistent, but pushes work to reads:

- Normalized relation value stored on a page: `purchases = ["uuid-a", "uuid-b", "uuid-c", ...]`
- To show it, the API must fetch each referenced page’s “title” (and maybe price/status/etc.)

Why this becomes N+1:

- 1 request loads the base page (“Customer Doug”)
- N additional lookups load each related page (“Product 1…N”)

Worked numbers (to feel the pain):

💭 Assumption / hypothetical: A single page-property lookup costs 5 ms from storage at p50 (after caching/IO), and you need 500 related pages.

- Naive per-ID lookups: \(500 \times 5\text{ ms} = 2500\text{ ms}\) just in storage time (before JSON marshalling, permission checks, network, etc.)
- Batched lookups (e.g., fetch 100 IDs at a time): 5 batches → ~\(5 \times 5\text{ ms} = 25\text{ ms}\) + overhead

This is why the blog leans so heavily on **pagination + bounded batches**: even if storage can batch, returning 500 expanded pages at once is still a large payload and a large CPU/permission-check budget.

### Associative aggregation (why MapReduce works)
**What it is:** Aggregations like sum and count can combine partial results: \(\text{sum}(A \cup B)=\text{sum}(A)+\text{sum}(B)\).
**Why it matters here:** Notion encodes partial results into cursors; this only works when partials can be merged and state stays small.
**How it works (tiny example):** Batch1 sum=71, Batch2 sum=29 → total=100, without re-reading Batch1.

🧠 Engineering knowledge: The property you need is that your aggregation has a small “summary state” and a merge rule:

- **Sum:** state = `sum` (a number), merge = `sumA + sumB`
- **Count:** state = `count` (an integer), merge = `countA + countB`
- **Max:** state = `max` (a number), merge = `max(maxA, maxB)`
- **Average:** state must be `(sum, count)`, merge = `(sumA+sumB, countA+countB)`, final = `sum/count`

That’s exactly what the blog describes for paginating rollups: each page returns a partial state, and the cursor carries that state forward.

Counterexample (why median is hard, matching the blog’s point):

💭 Assumption / hypothetical: Batch1 values = \([1, 100]\), Batch2 values = \([2, 3]\).
- Median of Batch1 is 50.5, median of Batch2 is 2.5.
- Median of all values \([1,2,3,100]\) is 2.5.

There is no constant-size accumulator you can carry that lets you merge “partial medians” into a true median without retaining much more distribution information (or globally ordering everything).

## 2. The problem
📄 From the source: Notion needed an API because users wanted integrations, and Notion’s mission involves “toolmaking” across an ecosystem.

📄 From the source: What makes it hard is Notion’s flexibility:

- **Arbitrary rich content:** many block types and non-standard inline formatting (mentions, equations, toggles, callouts).
- **Arbitrary nesting:** pages can be huge trees with unlimited depth.
- **Database semantics:** pages in databases have properties including relations and rollups that may require many lookups and computations.

📄 From the source: Key non-functional requirement implied throughout: **bounded latency and predictable response size**, even for “enterprise-scale usage.” If an endpoint can take unbounded time (deep block subtree; huge relation; expensive rollup), it’s not safe in production.

🧠 Engineering knowledge: A public API also needs **stability** (versioning), **ergonomics** (clients can understand how to page through results), and **evolvability** (new block types and properties appear over time).

## 3. The solution at a glance
```mermaid
flowchart LR
  C["Client integration"] -->|"HTTP + version header"| A["Notion API"]

  subgraph Docs["Pages as block trees"]
    P["Page"] --> B1["Block (UUID)"]
    P --> B2["Block (UUID)"]
    B2 -->|"has_children"| BC["Children blocks (paged)"]
  end

  subgraph DB["Databases & properties"]
    R["Relation property"] -->|"UUID array"| L["Lookup pages"]
    L --> RU["Rollup computation"]
    RU -->|"cursor carries accumulator"| CP["Cursor pagination"]
  end

  A --> Docs
  A --> DB
```

In simple terms: Notion exposed a **structured JSON API** where content is modeled as **typed blocks with stable IDs**, large structures are returned in **bounded pages (breadth-first)**, advanced properties are paginated with **cursor tokens**, and breaking changes are controlled with a **global, date-based version header**.

## 4. How it works — step by step
Running example (we’ll use this throughout): you have two databases in Notion:

- 🔖 **Products**: each row is a product page with a `Price` number.
- 👥 **Customers**: each row is a customer page with a `Purchases` relation to Products.
- Customers also have a `Total Spend` rollup: `Sum(Products.Price)` via `Purchases`.

And you have a “Customer profile” page that contains a block tree with a toggle “Orders” and inside it a synced view of the customer’s purchases (lots of nested blocks).

### End-to-end flow (one request path)
1. **Client requests customer page blocks** (top-level only) from the API.
2. **API returns top-level blocks breadth-first**, each with UUID + `has_children`.
3. **Client fetches children** for blocks that matter (e.g., the “Orders” toggle) using their block UUIDs.
4. **Client requests page properties** for the customer page (including `Purchases` relation and `Total Spend` rollup).
5. **API loads relation in batches** (cursor-based). For each related product UUID in the batch, it looks up the product page properties needed (e.g., `Price`).
6. **API returns relation page** with a `next_cursor` if more products exist.
7. **For rollup**, API computes the batch’s partial sum and encodes accumulator state into the cursor so the next request can continue from the right offset with `sumSoFar`.
8. Client repeats until `has_more=false`. Final rollup equals the full sum.

### Sequence diagram (blocks + relations + rollup)
```mermaid
sequenceDiagram
  participant Dev as Client
  participant Api as Notion API
  participant Store as Notion storage

  Dev->>Api: List page blocks (page_id, page_size=50)
  Api->>Store: Fetch top-level blocks (breadth-first)
  Store-->>Api: Blocks[], has_more, next_cursor
  Api-->>Dev: Blocks skeleton (UUIDs, has_children)

  Dev->>Api: List block children (block_id=OrdersToggle, page_size=50)
  Api->>Store: Fetch child blocks (breadth-first)
  Store-->>Api: ChildBlocks[], next_cursor
  Api-->>Dev: Child blocks page

  Dev->>Api: Retrieve page properties (customer_page_id)
  Api->>Store: Load relation UUIDs (Purchases)
  Store-->>Api: ProductUUIDs batch, rel_cursor
  Api->>Store: Lookup product pages (Price fields)
  Store-->>Api: Product props batch
  Api-->>Dev: Relation page + rollup partial + next_cursor

  Dev->>Api: Next relation page (start_cursor=next_cursor)
  Api->>Store: Decode cursor, continue lookups, update accumulator
  Store-->>Api: Next product props batch
  Api-->>Dev: Updated partials until has_more=false
```

## 5. Deep dive — internals
### Custom JSON for rich text
In simple terms: Notion picked JSON so they can represent “Notion-specific” formatting and objects precisely, instead of flattening everything into an ambiguous string format.

🧠 Engineering knowledge: A typical rich-text JSON model is a list of “runs,” where each run has plain text plus annotations and embedded objects.

Worked example (hypothetical JSON consistent with the blog’s intent; not official wire format):

```json
{
  "type": "paragraph",
  "id": "b3c2...-uuid",
  "rich_text": [
    { "type": "text", "text": "Order total: ", "annotations": { "bold": false } },
    { "type": "equation", "expression": "f(x) = x^2 + 1" },
    { "type": "mention", "mention": { "type": "user", "user_id": "ada-uuid" },
      "annotations": { "color": "red", "underline": true } }
  ]
}
```

Why Markdown struggles (as implied by the source):

- Markdown has no standard object for “mention(user_id=…)” (you’d lose identity).
- Markdown dialect differences mean even “basic” constructs like tables vary.
- Supporting HTML-in-Markdown is effectively “build a DOM-like structure,” which is JSON complexity again.

### Paginating block trees breadth-first
In simple terms: the API returns a **skeleton** of the page (top-level blocks), then clients fetch children by block ID only when needed.

Reconstructed diagram from the blog (breadth-first vs depth-first):

```mermaid
flowchart TD
  subgraph BFS["Breadth-first pagination (Notion chose this)"]
    P1[Page] --> A1[A: toggle]
    P1 --> B1[B: paragraph]
    P1 --> C1[C: list]
    A1 -.->|children fetched later| A1c[A children]
    C1 -.->|children fetched later| C1c[C children]
  end

  subgraph DFS["Depth-first pagination (alternative)"]
    P2[Page] --> A2[A: toggle]
    A2 --> A2c[A children]
    P2 --> B2[B: paragraph]
    P2 --> C2[C: list]
  end
```

What “breadth-first” means operationally:

- **Response page size** bounds how many block objects are serialized.
- **Server work is bounded**: you don’t risk “one block has a million descendants” in a single response.
- **Client work increases**: clients may need extra calls and must rebuild the tree.

🧠 Engineering knowledge: JSON makes this tractable because each block has:

- Stable `id` (UUID)
- `parent` reference (implicitly or explicitly)
- `has_children` boolean

With those, a client can do deterministic insertion:

1. Build a map `id -> block`.
2. When child blocks arrive, attach them under the parent `id`.
3. Repeat until you have the depth you care about.

### Versioning strategy: global, date-tagged
In simple terms: instead of `/v2/...` URLs or per-endpoint versions, Notion uses one version for the entire API, selected by a request header that looks like a release date.

Why this reduces pain (as per the source’s argument):

- Per-resource versions interact badly: changing `/pages` might require `/databases` changes too.
- A date encourages “small bumps” rather than big versions that imply large rewrites.

🧠 Engineering knowledge: A date-tagged header also lets the provider:

- Keep URL stable (no `/v2` path migration).
- Route behavior by header at the edge/gateway.
- Deprecate versions with a clear timeline (“support last N dates”).

Concrete example (what a client request looks like):

💭 Assumption / hypothetical: The client sends a Notion-style version header (exact header name depends on the API, but the idea matches the blog).

```text
GET /v1/pages/<page_id>
Notion-Version: 2022-06-28
Authorization: Bearer <token>
```

Now the server can interpret the same URL under different compatibility contracts.

Reconstructed “version routing” diagram (generic pattern):

```mermaid
flowchart LR
  C["Client"] -->|"GET /pages, Version=2022-06-28"| G["API gateway"]
  G --> R["Version router"]
  R -->|"2022-06-28"| H1["Handlers + schemas (2022-06-28)"]
  R -->|"2022-11-01"| H2["Handlers + schemas (2022-11-01)"]
  H1 --> S["Storage layer"]
  H2 --> S
```

Quick comparison (why per-resource versioning can explode complexity):

| Approach | Client selects version | Risk |
|---|---|---|
| Per-resource | Different versions per endpoint (`/v2/users`, `/v3/pages`) | Endpoints depend on each other, so clients can end up with incompatible combinations. |
| Global | One header/date applies everywhere | Easier reasoning, but requires discipline to keep each change “small and safe.” |

### Relations: normalized storage and lookup fanout
In simple terms: relations store only IDs, so returning readable relation values requires looking up each related page.

Reconstructed relation diagram from the blog’s example:

```mermaid
flowchart LR
  subgraph Cust["👥 Customers database"]
    Ada["Ada Lovelace (page)"]
    Doug["Doug Engelbart (page)"]
  end

  subgraph Prod["🔖 Products database"]
    Tshirt["T-shirt (page)"]
    Jacket["Jacket (page)"]
    Loafers["Loafers (page)"]
  end

  Ada -->|purchases| Loafers
  Doug -->|purchases| Tshirt
  Doug -->|purchases| Jacket
  Doug -->|purchases| Loafers
```

What the API must do (per the source):

- Store: `Purchases = ["uuid-loafers", "uuid-jacket", ...]`
- API: for each UUID, load the related page’s properties (e.g., name/price)

🧠 Engineering knowledge: If you do naive per-ID queries, latency becomes:
\[
T \approx T_{\text{base}} + n \cdot T_{\text{lookup}}
\]
So a relation of 1,000 pages can be catastrophic unless you:

- Batch lookups (one query for many IDs)
- Cache page properties
- Paginate aggressively

### Rollups: incremental aggregation with cursor-carried state
In simple terms: Notion needs rollups to be fast even when there are many related pages, so they compute in chunks and carry partial results forward in the cursor.

Reconstructed rollup compute flow (“Total Spend”):

```mermaid
flowchart TD
  R[Purchases relation UUIDs] --> B1[Batch 1 UUIDs]
  R --> B2[Batch 2 UUIDs]
  B1 --> L1[Lookup product pages]
  B2 --> L2[Lookup product pages]
  L1 --> S1[Compute partial sum]
  L2 --> S2[Compute partial sum]
  S1 --> A[Accumulator in cursor]
  A --> S2
  S2 --> A2[Updated accumulator]
```

Concrete worked example (small numbers):

💭 Assumption / hypothetical: Doug purchased three products with prices \([30, 41, 29]\).

- Request 1 (`page_size=2`): load first two products \([30,41]\) → partial sum \(=71\). Cursor encodes `{ offset: 2, sum: 71 }`.
- Request 2 (cursor decoded): load next product \([29]\) → new sum \(=71+29=100\). `has_more=false`. Rollup result \(=100\).

Why `Average` needs extra state (as the source says):

If you only track sum, you can’t compute average until you know count. So cursor needs `{ sum, count }` to compute:
\[
\text{avg} = \frac{\text{sum}}{\text{count}}
\]

When this approach works (directly from the source, unpacked):

- **Embarrassingly parallel:** You can split and merge. Sum/max/count are mergeable; median isn’t unless you also preserve global ordering or a bigger summary structure (like a quantile sketch).
- **Sub-linear state:** Cursor must stay small. “Unique values so far” grows with the number of unique values, so cursors blow up.

Two-dimensional cursor (what it means, unpacked):

🧠 Engineering knowledge: If you have a rollup over a relation property, you’re effectively iterating:

1. Outer loop: pages in the relation (A → B pages)
2. Inner loop: for each B page, its own relation(s)

To paginate this without losing your place, the cursor needs to encode both:

- Where you are in the outer list
- Where you are in the inner list for the current outer item

## 6. Scaling & performance math
💭 Assumption / hypothetical: An integration loads a customer page with:

- 500 top-level blocks
- 5 blocks that each have 200 child blocks (1,000 child blocks total)
- A `Purchases` relation with 10,000 related product pages
- A `Total Spend` rollup over those products’ `Price`

### Block tree retrieval cost
If the API returns 50 blocks per page (a typical page size), breadth-first retrieval needs:

- Top-level: \(500 / 50 = 10\) requests
- Children: \(1000 / 50 = 20\) requests (only if needed)

Total: ~30 requests to fully materialize everything.

🧠 Engineering knowledge: This looks “worse” than a single giant response, but it keeps:

- server work per request bounded,
- response size bounded,
- tail latency bounded (critical for production SLOs).

### Relation lookups and bounded latency
Without pagination, returning 10,000 related pages might require 10,000 lookups and huge payloads.

With cursor pagination at page size 100:

- Relation pages: \(10,000 / 100 = 100\) requests
- Each request looks up 100 pages, which can be batched into 1–a few storage queries.

If each request budget is, say, 200 ms at p95, the integration can pipeline requests and decide when to stop (e.g., fetch first 300 for UI preview).

### Rollup computation cost
For rollups like sum:

- Work per batch is proportional to batch size (sum 100 numbers).
- State is constant (sum + offset, or sum+count+offset for average).

This means the API can keep per-request work bounded even for huge relations.

### The real bottleneck to watch
The bottleneck is usually **lookup fanout + serialization**, not the arithmetic:

- Loading 100 related pages can still be heavy if each page has many properties and permission checks.
- Returning related pages’ “human-readable properties” might require extra reads (title, status, etc.).

Mitigations consistent with the design:

- Cache frequently accessed page metadata.
- Limit which fields are expanded for relations (thin projections).
- Push clients toward incremental fetch patterns (cursor paging).

## 7. Design decisions & alternatives
| Decision in the blog | What they chose | Main alternative | Tradeoff (why it matters) |
|---|---|---|---|
| Page content format | Custom JSON | Markdown (or Markdown+HTML) | JSON preserves Notion-specific blocks/formatting; Markdown is portable but not expressive enough and inconsistent across dialects. |
| Page content pagination | Breadth-first | Depth-first | Breadth-first bounds server work per request but makes clients fetch/assemble trees. Depth-first is intuitive but can create unbounded work for deep subtrees. |
| Versioning | Global, date-tagged | Per-resource versions | Global avoids cross-endpoint dependency headaches; per-resource isolates changes but becomes brittle when resources depend on each other. |
| Relation pagination | Cursor-based | Offset-based | Cursors handle live updates better; offsets drift with inserts/deletes and can duplicate/skip items. |
| Rollup pagination | Cursor carries accumulator | Force client compute everything | Server-side incremental computation improves ergonomics/perf for common aggregates; some rollups still require client computation. |

When to choose what (general guidance):

- Choose **custom JSON** when your product’s “document model” isn’t a string (trees, mentions, inline objects) and you need round-trip editing.
- Choose **Markdown** when your content is mostly text and you optimize for wide interoperability over precision.
- Choose **breadth-first tree paging** when unbounded depth exists and you need strict per-request work limits.
- Choose **depth-first** only when you can cap subtree size or have server-side streaming with hard timeouts and truncation semantics.
- Choose **date-tagged global versioning** when you expect frequent small changes and want to make compatibility negotiation explicit and uniform.

## 8. Failure scenarios & operations
| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Cursor is malformed or tampered | Cursor decode fails, signature/HMAC check fails | 400 errors, paging breaks | Client retries from last good cursor or restarts paging | Sign cursors; make them opaque; document stability guarantees |
| Relation changes mid-pagination | Client sees duplicates or misses items | Incorrect rollup partials or inconsistent UI | Allow clients to restart; optionally provide “as-of” snapshot semantics | Cursor design that is resilient to inserts, or snapshotting per request |
| Hot relations (huge fanout) | Elevated p95 latency, storage read amplification | Slow endpoints, potential throttling | Throttle, degrade to “IDs only,” or require smaller page sizes | Default limits, field projections, caching, rate limits |
| Rollup not MapReduce-able | Server can’t compute incrementally | API can’t return rollup value directly | Return underlying relation values (as the source says) | Explicitly document which rollups are server-computed vs client-computed |
| Two-dimensional pagination bugs | Wrong cursor state, infinite loops | Missing data or endless paging | Add server-side invariants, cursor validation, telemetry | Property-based tests over nested paging; include offsets in cursor state |
| Breaking change without correct version header | Client mis-parses responses | Outages for integrations | Roll back or pin clients to older version | Require version header; deprecate versions gradually; clear changelog |
| Permission mismatch on related pages | Some related pages can’t be expanded | Partial relation expansions | Return redacted items + warnings | Permissions-aware relation expansion; consistent error model |

Operational signals to monitor (generic):

- Requests per endpoint + p95/p99 latency by page size
- Relation expansion fanout (related IDs per request)
- Cursor decode/validation failures
- Rollup compute time vs batch size

## 9. Critical evaluation
Strengths (supported by the blog’s reasoning):

- **Honest modeling:** JSON matches Notion’s internal semantics (blocks, mentions, toggles) better than Markdown.
- **Latency safety:** breadth-first paging + cursor paging avoids “unbounded work” traps.
- **Evolvability:** global version header keeps compatibility negotiation explicit.

Weaknesses / hidden costs:

- Client complexity increases (tree assembly, paging loops, cursor handling).
- Custom JSON reduces immediate portability; everyone must write conversion tooling.
- Cursor-carried accumulators require careful security design (tamper-proofing) and careful semantics under concurrent updates.

Improvements you might consider (general, not claimed by Notion):

- Offer optional “rendered markdown/html” read-only views for portability while keeping JSON as the canonical write format.
- Provide “consistent snapshot” options for relation paging (trade latency/cost for determinism).
- Provide batch endpoints for looking up many page titles/properties to reduce N+1 patterns.

## 10. Interview angle (Staff / Principal)
How to present this design in an interview:

- Start from requirements: preserve rich content, handle arbitrary depth/size, keep latency bounded, support long-term evolution.
- Explain the key tradeoffs and why “standard REST + Markdown” fails for Notion-like flexibility.
- Walk through one running example end-to-end (blocks + relation + rollup) and show where pagination and cursor state matter.

Follow-up questions (with model answers):

1. **Why not just export Markdown and call it a day?**  
   📄 From the source: Markdown can’t represent underlines, colors, mentions, equations, toggles/callouts consistently. 🧠 Engineering knowledge: a lossy format breaks round-trip edits and harms CMS/datastore use cases.

2. **Breadth-first paging seems annoying for clients. Why choose it?**  
   📄 From the source: performance and bounded work. 🧠 Engineering knowledge: depth-first can make one “page” unbounded if one node has huge descendants.

3. **How do you prevent cursor tampering if you encode accumulator state?**  
   🧠 Engineering knowledge: treat cursors as opaque, signed tokens (HMAC) or server-side stored scroll IDs; never trust client-provided accumulator without integrity checks.

4. **What rollups cannot be computed incrementally, and what do you do then?**  
   📄 From the source: non-MapReduce-able (e.g., median) or state that grows linearly (unique values). The API returns underlying relation values so the client can compute.

5. **Why global date versioning vs endpoint versioning?**  
   📄 From the source: dependencies between endpoints make per-resource versions painful. Date versions nudge small, safe increments.

6. **How do you handle live updates while paginating relations?**  
   🧠 Engineering knowledge: define semantics (best-effort, eventual, or snapshot), design cursors accordingly, and make clients resilient to duplicates/skips (idempotent merge by ID).

Common mistakes candidates make:

- Treating Notion pages as strings instead of trees, then proposing string-based pagination.
- Ignoring the N+1 lookup issue for relations/rollups.
- Hand-waving versioning (“we’ll just bump v2”) without a client migration story.

## 11. Key insights & reusable patterns
- Model your API on the **true shape of the data** (trees need structural IDs).
- When data can be arbitrarily large, design for **bounded per-request work** first, even if it costs client complexity.
- Cursor pagination can carry not only position, but also **small incremental computation state** (accumulators) when the function is mergeable.
- Version negotiation is part of API design; **date-tagged global versions** can reduce “big bang” upgrades.

## 12. Common misconceptions
- “Markdown is a standard.”  
  📄 From the source: it’s a family of dialects with inconsistent parsing/rendering, and the canonical spec is limited.

- “Depth-first paging is always better because it returns complete sections.”  
  📄 From the source: deep subtrees can be unbounded work, defeating pagination’s purpose.

- “Rollups are just a simple database aggregation.”  
  📄 From the source: rollups depend on relations, which require lookups, and paging means partial state must be managed carefully.

## 13. Revision cheat sheet
- **Representing rich content:** Markdown = portable but lossy, JSON = precise but custom.
- **Block trees:** arbitrary nesting → pick a paging strategy; Notion chose **breadth-first**.
- **Relations:** stored as UUID arrays → relation expansion = many lookups → paginate with **cursors**.
- **Rollups:** incremental paging needs **accumulator in cursor**; only for mergeable, small-state aggregates.
- **Versioning:** Notion chose **global date-tagged versions** over per-resource.

## 14. Self-test questions
1. Why is a Notion page “not just Markdown”?  
<details><summary>Answer</summary>Notion pages are trees of typed blocks with rich inline objects (mentions, equations, toggles) that Markdown cannot represent consistently across dialects, and lossy formats break round-trip editing.</details>

2. What is the key risk of depth-first pagination on block trees?  
<details><summary>Answer</summary>A single block may have an unbounded number of descendants, so “return a complete subtree” can take unbounded time/size, defeating pagination’s goal of bounded work.</details>

3. Why prefer cursor-based pagination for relations under live updates?  
<details><summary>Answer</summary>Offsets can drift when items are inserted/deleted/reordered, causing duplicates/skips. Cursors can encode a stable continuation token and be designed to handle changes more safely.</details>

4. How can the API compute a sum rollup without loading all related pages?  
<details><summary>Answer</summary>Compute partial sums per batch and encode the accumulator (sum so far + offset) into the cursor. Each subsequent request decodes state, adds the new batch’s sum, and returns an updated cursor.</details>

5. Which rollups break cursor-carried accumulator paging and why?  
<details><summary>Answer</summary>Rollups that aren’t mergeable (e.g., median without global order) or require linearly growing state (e.g., set of unique values) can’t be encoded efficiently into cursors.</details>

6. What’s the main operational concern with encoding state into cursors?  
<details><summary>Answer</summary>Security/integrity and semantics: cursors must be opaque and tamper-proof, and behavior under concurrent updates must be defined and monitored.</details>

7. Why can per-resource versioning become painful?  
<details><summary>Answer</summary>Endpoints depend on each other; changing one can force changes to others, leading to mismatched versions like `/v2/pages` needing `/v3/databases`, complicating client upgrades.</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro joke | Users ask “Where is the API?” on any announcement | 📰 Intro; §2 |
| Motivation | Notion must integrate with other tools | 📰 Intro; §2 |
| “REST is well trodden” question | Users ask why it’s hard | 📰 Intro; §2 |
| “What makes Notion different?” | Flexibility makes API design nuanced | 📰 Intro; §2 |
| Representing page content | Main design challenge: trees of rich content | 📰; §2; §3 |
| Notion data model summary | Everything is a block | 📰; §1 (Blocks) |
| Break problem in two | Inline formatting vs hierarchical structure | 📰 |
| Inline formatting examples | Includes highlights, equations `f(x)=x^2+1` | 📰; §5 (rich text) |
| Markdown vs JSON contenders | Tradeoff: fidelity vs portability | 📰; §1 (Fidelity vs portability) |
| Markdown pros | Leverage existing tooling; lower maintenance | 📰 (Markdown pros) |
| Markdown pros | Fewer breaking changes due to low fidelity | 📰 (Markdown pros) |
| Markdown insufficient | Not expressive enough for import/export, CMS, datastore use cases | 📰 (Markdown insufficient); §7 |
| Unsupported in Markdown | Underline/color, equations, callout/toggle, mentions | 📰 (unsupported list); Keywords |
| Markdown dialects | Cambrian explosion: GFM, CommonMark, etc. | 📰; Keywords |
| Dialect inconsistency | Docs render differently between apps | 📰; §12 |
| Decision | Choose custom JSON for rich text | 📰; §5 |
| Block hierarchy pagination | Unbounded children, arbitrary depth | 📰; §2; §5 |
| BFS vs DFS definitions | BFS returns skeleton, DFS returns subtrees | 📰; §5 (diagram) |
| BFS/DFS tradeoffs | BFS more requests + tree insertion for clients | 📰; §5 |
| DFS risk | Single deeply nested block can be unbounded time | 📰; §5 |
| Decision | Choose breadth-first for performance | 📰; §5 |
| JSON helps paging | UUIDs + structural metadata make paging straightforward | 📰; §5 |
| Markdown paging hard | Would require markers/IDs and string manipulation | 📰; §5 |
| Versioning approaches | Per-resource vs global | 📰; §5 (versioning) |
| Per-resource downside | URL/header upgrades + cross-endpoint dependencies | 📰; §5; §10 Q5 |
| Decision | Global versioning with date tags | 📰; §5; §7 |
| Fetching properties intro | Databases have schema-defined properties | 📰; §2 |
| Simple properties | Can return JSON directly (user, multiselect, date, text) | 📰; §2 |
| Advanced properties | Relations and rollups | 📰; §2 |
| Relation example | Customers ↔ Products purchases | 📰; §5 (relation diagram) |
| Rollup definition | Related DB + property + operation | 📰; §5 |
| Normalized relations | Stored as UUID array foreign keys | 📰; §1 (Normalization); §5 |
| Lookups needed | Must resolve UUIDs to human-readable properties | 📰; §5 |
| Latency implication | More relations/rollups → more lookups → longer response | 📰; §6 |
| Pagination primer | Offset vs cursor pagination | 📰; §1; §5 |
| Decision | Cursor pagination for relations due to live updates | 📰; §5 |
| Paginating numeric rollups problem | Partial data yields partial rollup value | 📰; §5 |
| Cursor accumulator solution | Encode partial sums/counts into cursor | 📰; §5 worked example |
| Works for many ops | Sum/Count/Max; Avg needs count too | 📰; §5 |
| Requirements | Embarrassingly parallel + sub-linear state | 📰; §5 |
| Median ruled out | Not subdividable without global ordering | 📰; §5 |
| Unique values ruled out | State grows linearly, cursor too big | 📰; §5 |
| Fallback | Return relation values for client compute | 📰; §5 |
| Relation rollups complexity | Two-dimensional pagination required | 📰; §5 |
| Closing principle | Quality-first decisions (JSON, versioning, pagination) | 📰; §11 |
| Footnote 1 | HTML in Markdown rejected due to complexity | 📰; §5 (rich text) |
| Footnote 2 | Markdown read + JSON write rejected; breaks read-edit-write loop | 📰; last paragraph; §9 improvements context |

## References
- Notion engineering blog: [Creating the Notion API](https://www.notion.com/blog/creating-the-notion-api)
- Local prerequisite note (if present): `notes/notion/notion-data-model.md`
