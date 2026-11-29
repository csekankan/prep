# Hashnode’s Overall Architecture — Explained

> **Source:** [Hashnode's Overall Architecture](https://engineering.hashnode.com/hashnodes-overall-architecture) · Hashnode · Oct 10, 2023 (read via Internet Archive snapshot)
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none (note: Hashnode’s EDA deep dive is covered separately in `notes/hashnode/hashnode-event-driven-architecture.md`)
> **Access notes:** The live URL returned `500` at the time of writing. This note was written from the Internet Archive snapshot from Nov 2024 (Wayback URL is the first line of the saved source file).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: This post is an overview of how Hashnode runs its web product “(almost) completely serverless”. It walks a request through the main components, focusing on **caching** and **event-driven cache invalidation**.

📄 From the source: Hashnode has two user-facing “frontends”:
- **Blog frontend** (example: `engineering.hashnode.com`)
- **Community frontend** (`hashnode.com` and sub-pages)

📄 From the source: A request starts at the user’s browser. The very first hop depends on the route:
- `hashnode.com` (community) is protected by **Cloudflare**.
- `blog.hashnode.dev` and **custom domains** (blogs) hit **Vercel** directly.

📄 From the source: Hashnode relies heavily on custom domains. Using **Vercel’s custom domain API**, Hashnode can add domains and Vercel handles certificate provisioning and routing the domain to the right Vercel project. Hashnode says they are “one of the biggest customers on Vercel” for this custom-domain feature.

📄 From the source: Cloudflare also provides **DDoS protection** and acts as Hashnode’s **DNS**.

📄 From the source: After entering via Vercel, Hashnode’s next big layer is a **page cache** at the edge. Hashnode intentionally has *two* cache layers:
- **Page cache**: caches the full rendered HTML page at the edge for fast end-user performance.
- **API cache**: caches API responses (GraphQL queries and some serverless API routes).

📄 From the source: Hashnode adopted Vercel caching after `getServerSideProps` (SSR) became available, using a **very short revalidation time**. At the time, they couldn’t revalidate via an API, so they relied on time-based staleness.

📄 From the source: When Vercel introduced **Incremental Static Regeneration (ISR)**, it became possible to invalidate the cache via an API. Hashnode says there are issues that prevent them from using ISR “effectively” (to be detailed in the future), so they instead:
- keep the **page cache revalidation period very short**, and
- keep the **API cache always up to date** (via cache invalidation events), so stale pages still render with fresh API data.

📄 From the source: The cache strategy is **stale-while-revalidate (SWR)**. Their example header values are `max-age=5` and `swr=10`.
- Content is *fresh* for 5 seconds.
- After that, for another window, the cache can return *stale* content while it refreshes in the background.

📄 From the source: After the page cache, the request reaches **Next.js servers** (separate Next.js apps for community vs blogs). The Next.js layer can:
- server-side render pages
- statically render pages
- client-side render

📄 From the source: Hashnode mostly uses the **pages directory**, and is slowly migrating to the **app directory**.

📄 From the source: Then, when the Next.js server needs data, it hits **API caches**. Hashnode uses two kinds:
- **GraphQL edge caching with Stellate**: Stellate caches GraphQL queries at the edge.
- **Vercel serverless function caching**: legacy Next.js API routes cached on Vercel.

📄 From the source: Both caches also use SWR. But Hashnode says SWR-based refreshing is not ideal: best case is caching data for a long time and refreshing **only on certain events**.

📄 From the source: That event-based refresh is where their **event-driven architecture (EDA)** comes in. Each user action emits events (examples: publishing a post, liking a post, updating custom domains). Consumers listen and run business logic. Many of these consumers call Stellate’s purge API to invalidate cached GraphQL entries.

📄 From the source: With this approach, Hashnode can cache for a very long time and “only hit our origin if it is really necessary.”

📄 From the source: Hashnode currently has multiple APIs. For core business logic they have 3 (mainly for legacy reasons):
- **Express REST API** on AWS Lightsail (legacy)
- **Next.js API routes** on Vercel (legacy)
- **GraphQL API** on AWS API Gateway + AWS Lambda (new)

📄 From the source: The GraphQL API stack is:
- **SST (Serverless Stack)** for deployment and development
- **API Gateway**
- **Lambda** for execution
- **Apollo Server 4** as the GraphQL server
The GraphQL API is also public.

📄 From the source: All APIs emit events. These events are the “backbone” of Hashnode’s EDA.

📄 From the source: Hashnode also has an additional **analytics API** for tracking page views, publication visits, and more.

📄 From the source: Data is stored in three datastores:
- **MongoDB Atlas**: main database
- **Google Firestore**: holds drafts (chosen early in the company’s history)
- **Redis (Upstash)**: custom caches, especially pre-calculating personalized feeds

📄 From the source: Hashnode calls asynchronous processing the “heart and backbone” of the architecture. Synchronous work is user-facing request/response, e.g. publishing a post used to require waiting for the full chain `Vercel → Next.js → AWS → MongoDB → back`.

📄 From the source: Asynchronous processing runs in the background. Hashnode emits an event per user action. Example event types include `post_published`, `publication_pro_access_changed`, `user_signed_up`, `post_liked`, “…and 62 more!”

📄 From the source: After `post_published`, Hashnode may:
- purge caches
- send newsletters (if enabled)
- update analytics
- re-calculate the feed
- etc.

📄 From the source: They run their EDA serverlessly using AWS services such as:
- EventBridge
- Lambda
- SQS
- SNS
- Step Functions
- “…and many more”

📄 From the source: The post ends by saying the goal was a broad overview, and asks readers what they’d like to learn next.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Edge | Compute/storage close to users (CDN POPs) to reduce latency and offload origins. |
| CDN | A global network that serves cached content and sometimes runs edge functions. |
| Cloudflare | CDN/security provider used by Hashnode for DNS and DDoS protection, in front of `hashnode.com`. |
| DNS | Maps domain names to endpoints, and can route traffic through providers like Cloudflare. |
| DDoS | Flooding a service with traffic; mitigation involves filtering/absorbing at the edge. |
| Vercel | Hosting platform for Next.js, edge caching, serverless functions, and custom domain management. |
| Custom domain | A user’s own domain mapped to Hashnode’s hosted blog, with managed TLS certificates. |
| TLS certificate | Needed for HTTPS; Vercel provisions it for custom domains (📄 from the source). |
| Page cache | Cache of the full rendered HTML response (not just API JSON), typically at the CDN edge. |
| Revalidation | Making cached content “fresh” again by re-fetching/regenerating after a TTL or an explicit purge. |
| SWR (stale-while-revalidate) | Serve stale cached content immediately while refreshing in the background. |
| `max-age` | Cache freshness window in seconds (in HTTP cache-control semantics). |
| `swr` | A window allowing stale responses while background revalidation happens (provider-specific semantics; explained here by example). |
| Next.js | React framework Hashnode uses for its community/blog frontends (SSR/SSG/CSR). |
| SSR | Server-side rendering: HTML is generated on the server for each request (or cached and revalidated). |
| SSG | Static site generation: HTML is generated ahead of time at build or regeneration points. |
| CSR | Client-side rendering: browser fetches data and renders after loading JS. |
| `getServerSideProps` | Next.js pages-router hook for SSR data fetching (📄 from the source). |
| Pages directory | Next.js routing model (`pages/`), which Hashnode mostly uses (📄 from the source). |
| App directory | Newer Next.js routing/data-fetching model (`app/`) that Hashnode is migrating toward (📄 from the source). |
| ISR (Incremental Static Regeneration) | Next.js/Vercel feature: regenerate static pages after a time window or via an API trigger. |
| API cache | Cache of API responses (GraphQL query results and legacy serverless API routes). |
| GraphQL | API style where clients ask for exactly the fields they need via a query. |
| Query shape | The exact query + variables and selected fields, which often determines cache keys in GraphQL caching. |
| Stellate | A managed GraphQL edge caching layer used to cache GraphQL query responses. |
| Purge / invalidate | Removing cache entries so next reads fetch from origin. |
| Vercel serverless function caching | Caching responses of serverless functions / Next.js API routes at Vercel (legacy in Hashnode). |
| Origin | The “source of truth” backend (APIs/databases) behind caches. |
| EDA (event-driven architecture) | Emit events for user actions; independent consumers react asynchronously. |
| Event consumer | Code that subscribes to events and performs work (purges, emails, analytics updates, etc.). |
| Cache invalidation | Updating caches when underlying data changes, ideally event-driven rather than time-driven. |
| Express REST API | Legacy Node.js REST backend, hosted on AWS Lightsail (📄 from the source). |
| AWS Lightsail | Simpler VM-like hosting product used for the legacy Express API (not fully serverless). |
| API Gateway | AWS managed API front door that routes HTTP requests to Lambda. |
| AWS Lambda | Serverless compute used to run GraphQL business logic (📄 from the source). |
| Apollo Server 4 | GraphQL server implementation running inside Lambda (📄 from the source). |
| SST (Serverless Stack) | Framework Hashnode uses for serverless development/deployment (📄 from the source). |
| MongoDB Atlas | Managed MongoDB; Hashnode’s main database (📄 from the source). |
| Aggregation pipeline | MongoDB feature for server-side transformations/aggregations (📄 from the source). |
| Firestore | Managed document database used by Hashnode for drafts (📄 from the source). |
| Redis | In-memory datastore used here for custom caches like precomputed feeds (📄 from the source). |
| Upstash | Managed Redis provider used by Hashnode (📄 from the source). |
| Personalized feed | User-specific ranking/list that can be expensive to compute, so it’s precomputed and cached (📄 from the source). |
| Analytics API | Separate API for tracking page views and visits (📄 from the source). |
| EventBridge | AWS event bus used for EDA plumbing (📄 from the source). |
| SQS | AWS queue used for decoupling and buffering async work (📄 from the source). |
| SNS | AWS pub/sub used for fanout notifications in async workflows (📄 from the source). |
| Step Functions | AWS workflow orchestrator used for multi-step async workflows (📄 from the source). |
| Cold start | Latency when a serverless function instance is created before handling a request (relevant in serverless designs). |

## TL;DR (5 bullets max)

- **Hashnode’s architecture is built around caching**: a Vercel edge **page cache** for HTML + **API caches** for GraphQL and legacy API routes.
- **SWR is the default refresh mechanism**, but Hashnode prefers **event-driven cache invalidation** so they can cache longer and hit origin less.
- **Core business logic is moving to a serverless GraphQL API** (API Gateway + Lambda + Apollo 4, deployed with SST), while older Express/Vercel API routes still exist for legacy reasons.
- **MongoDB Atlas is the primary datastore**, with Firestore for drafts and Upstash Redis for custom caches like precomputed personalized feeds.
- **Asynchronous EDA (EventBridge/Lambda/SQS/SNS/Step Functions)** runs the “after-effects” of user actions (purges, newsletters, analytics, feed recompute) without blocking user requests.

## 1. Prerequisites — concepts you need first

### Stale-while-revalidate (SWR)

**What it is:** A cache policy where the cache can return a stale entry immediately, while refreshing it in the background.

**Why it matters here:** Hashnode uses SWR for the **page cache** and for **API caches**, so a cache miss or refresh doesn’t create a traffic spike on the origin for every user request.

**How it works (tiny worked example):**
- 💭 Assumption / hypothetical: An HTML page response is cached at time \(t=0\) with `max-age=5` and `swr=10` (📄 from the source).
- Requests:
  - \(t=3\): served as **fresh** from cache.
  - \(t=6\): served as **stale** from cache, and the cache triggers a background refresh to origin.
  - \(t=11\): served as **fresh** again (assuming refresh completed).

```mermaid
flowchart LR
  A["User request at t=6"] --> B["Edge cache has entry, but stale"]
  B -->|"Return stale immediately"| C["User gets fast response"]
  B -->|"Background fetch"| D["Origin recomputes page/data"]
  D --> E["Cache entry updated"]
```

### Edge caching vs origin

**What it is:** “Edge” caches live close to users (CDN POPs). “Origin” is your actual app/API/databases behind the CDN.

**Why it matters here:** Hashnode’s performance strategy is: **serve from edge** whenever possible, and keep origin traffic low with layered caching and event-driven invalidation.

**How it works (tiny worked example):**
- User requests `engineering.hashnode.com/post/x`.
- If the edge has cached HTML: **no API call is needed**.
- If the edge needs to render or revalidate: origin is contacted (Next.js + APIs), then the result is cached again.

### SSR, SSG, ISR (in Next.js terms)

**What it is:**
- **SSR**: render HTML on the server for the request (or for a cached-and-revalidated path).
- **SSG**: render HTML ahead of time.
- **ISR**: regenerate SSG pages after some time or via an explicit trigger.

**Why it matters here:** Hashnode’s “page cache” sits on top of Next.js behavior (`getServerSideProps`, ISR) and they call out tradeoffs that forced them into short revalidation windows.

**How it works (tiny worked example):**
- SSR route renders HTML by calling GraphQL, then returns HTML.
- With ISR-like caching, you can keep a page cached for longer and refresh on schedule or trigger.
- 📄 From the source: Hashnode can invalidate via an API with ISR, but can’t use ISR “effectively” for reasons not detailed yet.

### GraphQL caching and cache keys

**What it is:** GraphQL requests are often cached by the query text + variables + authenticated user context (because those determine the response).

**Why it matters here:** Hashnode caches GraphQL queries at the edge with Stellate. If you don’t design cache keys/invalidation well, you either serve wrong data or you can’t cache effectively.

**How it works (tiny worked example):**
- Query:
  - `GetPublicationHome(publicationId="eng")`
- Cache key (simplified):
  - `hash(queryText + variables + viewerRole)`
- Invalidation:
  - When a post is published, you purge keys whose responses include “latest posts” for that publication.

### Event-driven cache invalidation (EDA for caches)

**What it is:** Instead of time-based refresh (SWR/TTL), you emit an event on data change and consumers purge or update specific cache entries.

**Why it matters here:** 📄 From the source: Hashnode wants to cache for “a very long time period” and only hit origin when necessary, which requires invalidation tied to real write events.

**How it works (tiny worked example):**
- User publishes a post → emit `post_published`.
- Consumer calls Stellate purge API for impacted queries (e.g., “latest posts” lists).
- Next read is a cache miss → origin recomputes once → edge caches again.

### Serverless request handling (API Gateway + Lambda)

**What it is:** API Gateway receives HTTP requests and invokes a Lambda function that runs your code for that request.

**Why it matters here:** 📄 From the source: Hashnode’s “new” GraphQL API is serverless on AWS, so performance, scaling, and operational behaviors are different from a long-running server.

**How it works (tiny worked example):**
- API Gateway routes `POST /graphql` to Lambda.
- Lambda runs Apollo Server + resolvers, reads MongoDB, returns JSON.
- Scaling happens by creating more concurrent Lambda instances (subject to limits), but cold starts can add latency.

## 2. The problem

📄 From the source: Hashnode’s goal is to run at scale while staying “(almost) completely serverless”.

🧠 Engineering knowledge: In a serverless + global product, the hard problems cluster around:
- **Latency** (users everywhere, dynamic pages)
- **Cost** (origin calls, database load, function invocations)
- **Traffic spikes** (posts go viral; cache stampedes can melt origins)
- **Correctness** (caches must update when data changes)
- **Operational simplicity** (small team, fewer servers to babysit)

📄 From the source: Hashnode ended up with **two cache layers**:
- page cache (HTML)
- API cache (GraphQL + legacy functions)

🧠 Engineering knowledge: A single cache layer often isn’t enough because:
- HTML caching gives instant pages, but dynamic personalization and freshness can be tricky.
- API caching reduces backend load, but the page renderer still has to run if HTML isn’t cached.

📄 From the source: They cannot rely only on ISR-based invalidation, so they keep a very short page cache revalidation period and depend on having an always-fresh API cache.

🧠 Engineering knowledge: That combination is a common compromise:
- Let the page cache be slightly stale but short-lived.
- Ensure the APIs backing the rendering are correct and fast, even under revalidation churn.

## 3. The solution at a glance

```mermaid
flowchart TD
  U["User browser"] --> R{"Which route?"}

  R -->|"hashnode.com (community)"| CF["Cloudflare (DNS, DDoS)"]
  CF --> VCommunity["Vercel (community project)"]

  R -->|"blog.hashnode.dev or custom domain (blogs)"| VBlogs["Vercel (blogs project)"]

  VCommunity --> PC["Edge page cache (HTML, SWR)"]
  VBlogs --> PC

  PC --> NX{"Next.js app"}
  NX -->|"SSR/SSG/CSR"| Page["HTML + JS"]

  NX --> Data{"Needs data?"}

  Data -->|"GraphQL"| ST["Stellate edge cache (GraphQL, SWR)"]
  Data -->|"Legacy API routes"| VSF["Vercel serverless function cache (legacy, SWR)"]

  ST -->|"cache miss"| GQL["GraphQL API (API Gateway + Lambda + Apollo 4)"]
  VSF -->|"cache miss"| Legacy["Legacy APIs (Express on Lightsail, Next.js API routes)"]

  GQL --> MDB["MongoDB Atlas"]
  Legacy --> MDB
  Legacy --> FS["Firestore (drafts)"]

  GQL --> Events["Event bus (EDA)"]
  Legacy --> Events
  Events --> Consumers["Async consumers (Lambda, SQS, SNS, Step Functions)"]
  Consumers --> Redis["Upstash Redis (custom caches, feed precompute)"]
  Consumers --> Purge["Cache purge APIs (e.g., Stellate purge)"]
```

In simple terms: **Serve pages from edge caches**, and when data changes, **emit events** so background consumers can purge/update caches, send emails, update analytics, and precompute expensive feed data—without making end users wait.

## 4. How it works — step by step

We’ll trace one running example end-to-end:
- **Read path:** a user loads `engineering.hashnode.com` (a blog frontend) to read a publication homepage.
- **Write path:** an author publishes a new post, and Hashnode propagates the change via events to keep caches fresh.

### 4.1 Read path (user opens a blog page)

💭 Assumption / hypothetical: The publication homepage HTML is cacheable at the edge, but the “latest posts” list must be fresh within seconds.

1. The browser requests `https://engineering.hashnode.com/`.
2. Because this is a blog frontend/custom domain route, the request hits **Vercel directly** (📄 from the source).
3. Vercel’s **page cache** checks if it has cached HTML.
4. If the HTML is **fresh**, Vercel returns it immediately.
5. If the HTML is **stale**, Vercel returns the stale HTML **and** triggers a background revalidation (SWR).
6. If HTML must be re-rendered, the request reaches the **Next.js server** for the blog frontend.
7. Next.js fetches data:
   - For GraphQL data it goes through **Stellate** (edge GraphQL cache).
   - For legacy API routes it goes through the Vercel serverless function cache (legacy).
8. On cache misses, the origin APIs run:
   - GraphQL API: API Gateway → Lambda → Apollo 4 → MongoDB Atlas.
   - Some legacy flows may still involve Express on Lightsail / Next.js API routes.
9. The rendered HTML is returned to Vercel and cached at the edge for subsequent users.

```mermaid
sequenceDiagram
  participant B as Browser
  participant V as Vercel edge
  participant N as Next.js server
  participant S as Stellate edge cache
  participant G as GraphQL API (AWS)
  participant M as MongoDB Atlas

  B->>V: GET / (engineering.hashnode.com)
  alt Page cache hit (fresh)
    V-->>B: 200 HTML (from edge)
  else Page cache hit (stale)
    V-->>B: 200 HTML (stale)
    V->>N: Revalidate page in background
    N->>S: GraphQL query
    alt GraphQL cache hit
      S-->>N: Query result (cached)
    else GraphQL cache miss
      S->>G: Forward query
      G->>M: Read documents
      M-->>G: Results
      G-->>S: JSON
      S-->>N: JSON
    end
    N-->>V: Updated HTML
  else Page cache miss
    V->>N: Render page
    N->>S: GraphQL query
    S->>G: Forward on miss
    G->>M: Read documents
    M-->>G: Results
    G-->>S: JSON
    S-->>N: JSON
    N-->>V: 200 HTML
    V-->>B: 200 HTML
  end
```

### 4.2 Write path (author publishes a post)

📄 From the source: Publishing a post used to be “synchronous workload”: user waits for `Vercel → Next.js → AWS → MongoDB → back`.

📄 From the source: Hashnode emits events for user actions (e.g., `post_published`) and runs consumers that purge caches, send newsletters, update analytics, and recalculate feeds.

1. Author clicks “Publish”.
2. The publish request reaches the appropriate API (in newer flows, the GraphQL API on API Gateway + Lambda).
3. The API writes the new post into **MongoDB Atlas**.
4. The API emits an event like `post_published`.
5. Async consumers react:
   - purge relevant GraphQL cache keys at Stellate (so “latest posts” updates)
   - update analytics
   - enqueue newsletter sends if enabled
   - recompute personalized feeds and store results in Redis
6. The next reader request sees a cache miss (or revalidation refresh) and computes the new state once, then caches again.

```mermaid
sequenceDiagram
  participant A as Author browser
  participant V as Vercel
  participant N as Next.js
  participant G as GraphQL API (AWS)
  participant M as MongoDB Atlas
  participant E as Event bus
  participant C as Consumers
  participant P as Purge APIs
  participant R as Upstash Redis

  A->>V: Publish post (UI action)
  V->>N: API call / mutation
  N->>G: GraphQL mutation publishPost
  G->>M: Write new post
  M-->>G: OK
  G->>E: Emit post_published
  G-->>N: Success
  N-->>A: UI shows published

  E->>C: Deliver post_published
  C->>P: Purge affected cache keys
  C->>R: Recompute and store feed cache
```

## 5. Deep dive — internals

### 5.1 Entry layer: Cloudflare vs Vercel routing

In simple terms: Hashnode has two “front doors” depending on the hostname—Cloudflare for the community site, Vercel directly for blogs/custom domains (📄 from the source).

📄 From the source:
- `hashnode.com` is protected by Cloudflare.
- Blogs/custom domains hit Vercel directly.
- Cloudflare is also their DNS and provides DDoS protection.
- Vercel manages custom domains, certificates, and routing to the correct Vercel project.

```mermaid
flowchart TD
  U["User browser"] --> H{"Hostname?"}
  H -->|"hashnode.com"| CF["Cloudflare (DNS, DDoS)"]
  CF --> VC["Vercel community project"]
  H -->|"blog.hashnode.dev / custom domain"| VB["Vercel blogs project"]
  VC --> PC["Edge page cache"]
  VB --> PC
```

🧠 Engineering knowledge (why split it this way):
- A single “front door” is simpler, but product constraints sometimes force splits:
  - community and blogs may be different Vercel projects
  - custom domains may be tied to Vercel’s domain product
  - Cloudflare may be kept as DNS provider regardless

**What runs where (high-level):**
- Cloudflare POPs: DNS + DDoS + (optionally) caching for `hashnode.com`
- Vercel edge: caching + request routing + (some) execution for Next.js/serverless

### 5.2 Layer 1 caching: the Vercel page cache (HTML)

In simple terms: Hashnode caches the entire HTML page on the edge so most page loads don’t trigger any API or DB work.

📄 From the source: This is the first of their two caching layers (page cache + API cache).

🧠 Engineering knowledge (why HTML caching is powerful):
- Most user requests are reads.
- HTML caching collapses many requests into one origin render per cache key.
- It’s the best latency lever because it avoids round-trips to APIs/datastores.

**Worked example: “short page TTL, fresh APIs”**
- 📄 From the source: Hashnode uses a “very short page cache revalidation period”.
- 💭 Assumption / hypothetical: TTL is 5 seconds with SWR.
- Consequence: You will revalidate often, so your **API layer must be stable** under revalidation traffic.

**A common pitfall: cache stampede**
- 🧠 Engineering knowledge: If the cache expires for a hot page and many requests arrive, you can overload the origin.
- SWR reduces this because stale can be served while one revalidation runs.

### 5.3 Next.js server responsibilities (and why two apps)

In simple terms: Next.js renders pages and calls APIs. Hashnode uses different Next.js servers for community vs blogs (📄 from the source).

📄 From the source: Next.js handles SSR, static rendering, and CSR. Hashnode is mostly on the pages directory and migrating to app directory.

| Rendering mode | What happens | Caching implication in Hashnode’s shape |
|---|---|---|
| SSR | Server generates HTML “on demand” (often with edge caching in front) | Page cache can store full HTML; revalidation frequency matters |
| Static render (SSG/ISR) | HTML is generated ahead of time or regenerated | Edge can cache for long periods if invalidation is reliable |
| CSR | Browser fetches data and renders after JS loads | HTML shell can be cached, but data fetches must be fast/cached |

🧠 Engineering knowledge: Two Next.js apps often implies:
- different routing and layouts
- different auth/session needs
- different caching behavior
- separate deployments/blast radius

**Practical consequence for caching**
- Page cache keys differ per hostname (community vs a specific publication custom domain).
- Some pages might be personalized; those need careful caching (or no caching).

### 5.4 Layer 2 caching: GraphQL edge caching with Stellate

In simple terms: Stellate sits in front of the GraphQL API and caches query results at the edge.

📄 From the source: Hashnode uses Stellate for edge caching GraphQL queries.

🧠 Engineering knowledge: GraphQL caching is tricky because:
- responses depend on query shape, variables, auth, and sometimes request headers
- “one big endpoint” encourages many unique queries that fragment cache hit rates

**A small cache-key example**

💭 Assumption / hypothetical: Publication home is fetched via:
- Query name: `PublicationHome`
- Variables: `{ publicationId: "engineering" }`

Then a simplified cache key might be:
- `key = hash("PublicationHome" + "engineering" + viewerRole)`

If a viewer’s role changes (e.g., member vs anonymous), that should be part of the key or the response could be incorrect.

**Why Stellate + SWR isn’t “optimal”**

📄 From the source: SWR refresh-by-time is “not optimal”; ideally cache for very long and update only on events.

🧠 Engineering knowledge: Time-based refresh causes:
- background refresh load even when data didn’t change
- uneven traffic patterns (synchronized expirations)
- “stale windows” that may violate correctness expectations

### 5.5 Legacy caching: Vercel serverless function caching

In simple terms: Some legacy Next.js API routes are cached directly by Vercel.

📄 From the source: Hashnode still uses serverless APIs in Next.js and caches them on Vercel, mostly for legacy reasons.

**Worked example: caching a legacy API route**

💭 Assumption / hypothetical:
- A legacy Next.js API route `GET /api/publication-home?publicationId=engineering` returns JSON.
- Vercel caches the function response with SWR semantics similar to the page cache.

Result: even if HTML is revalidated frequently, this API response can be served from cache for most requests, reducing load on the underlying origin (legacy API or GraphQL).

🧠 Engineering knowledge: Over time, teams move toward:
- a single coherent API surface (here: GraphQL)
- fewer “API route” fragments inside frontend deployments
because API routes can become hard to version, observe, and scale independently.

### 5.6 Cache invalidation via events (the “freshness engine”)

In simple terms: When data changes, Hashnode emits an event and consumers purge caches so readers see fresh data without relying on short TTLs.

📄 From the source:
- both GraphQL cache and function cache follow SWR
- Hashnode wants long-lived caches with event-based updates
- user actions emit events (publish/like/update domain)
- consumers call the purge API of Stellate to invalidate cached queries

🧠 Engineering knowledge: Event-driven invalidation typically needs three design pieces:
1. **A stable event contract** (event name + payload schema).
2. **A mapping from events → cache keys** that may be affected.
3. **Idempotent consumers** (replaying an event should be safe).

**Worked example: mapping `post_published` to cache keys**

💭 Assumption / hypothetical:
- Cache keys:
  - `PublicationHome(publicationId="engineering")`
  - `PublicationPosts(publicationId="engineering", sort="latest")`

When `post_published` happens for publication `engineering`, the purge consumer invalidates those keys (and possibly the specific post page if pre-rendered/cached).

**Why this reduces origin traffic**
- Without invalidation: caches must refresh frequently “just in case”.
- With invalidation: caches stay valid until a real write occurs.

### 5.7 API layer evolution: from Express/Next.js routes to serverless GraphQL

In simple terms: Hashnode ended up with three business-logic APIs due to history, but the direction is toward a dedicated serverless GraphQL API.

📄 From the source: The three business APIs are:
- Express REST API on Lightsail (legacy)
- Next.js API routes on Vercel (legacy)
- GraphQL API on API Gateway & Lambda (new)

📄 From the source: GraphQL stack uses SST, API Gateway, Lambda, Apollo 4. It’s public.

| Layer | Where it runs | Why it likely exists (per the post) |
|---|---|---|
| Express REST API | AWS Lightsail | Legacy starting point |
| Next.js API routes | Vercel | Legacy after moving to Vercel |
| GraphQL API | AWS API Gateway + Lambda | New dedicated API for business logic |

```mermaid
flowchart LR
  NX["Next.js server"] -->|"GraphQL query/mutation"| AGW["API Gateway"]
  AGW --> L["Lambda (Apollo 4)"]
  L --> MDB["MongoDB Atlas"]
  L --> EV["Emit events (EDA)"]
```

🧠 Engineering knowledge (why serverless GraphQL is attractive):
- scale-to-zero for low traffic
- managed infra (no servers to patch)
- burst scaling for spikes

🧠 Engineering knowledge (what you must watch out for):
- cold start latency
- connection management to datastores (pooling doesn’t work the same way)
- request size/time limits
- observability across distributed hops

**Where events come from**

📄 From the source: “All APIs emit certain events. This is the backbone of Hashnode EDA.”

🧠 Engineering knowledge: This implies event emission must be consistent across legacy and new APIs, or you’ll get gaps where caches aren’t invalidated for some write paths.

### 5.8 Datastores: MongoDB, Firestore drafts, Redis caches

In simple terms: MongoDB is the main “source of truth”, Firestore is used for drafts, and Redis is used for computed/cacheable views like personalized feeds.

📄 From the source:
- MongoDB Atlas is main DB; aggregation pipelines used for basic aggregations.
- Firestore holds drafts (historical reason).
- Redis is used for custom caches; personalized feed computation is heavy, so it’s precomputed for daily active users.
- Upstash is the Redis provider.

**Why three datastores can make sense**

🧠 Engineering knowledge:
- MongoDB: flexible schema for a content/community product.
- Firestore: real-time-ish document collaboration patterns can fit drafts, but running two primary stores increases complexity.
- Redis: great for caching and precomputed views with fast reads.

**Worked example: precomputing a feed**

💭 Assumption / hypothetical:
- Feed function: `feed(userId) -> [postId...]`
- Computing it requires ranking across many signals and can take 200ms+ and many DB reads.

So you store a Redis key:
- `feed:{userId}` → JSON list of post IDs

Then the read path becomes:
- read `feed:{userId}` from Redis (fast)
- fetch post summaries by IDs (batched) from MongoDB/GraphQL

### 5.9 Asynchronous processing: what “serverless EDA” buys you

In simple terms: Instead of doing every side-effect during the user request, Hashnode does most side-effects in the background using AWS managed services.

📄 From the source:
- async processing + EDA is the “heart and backbone”
- examples of events include `post_published`, `publication_pro_access_changed`, `user_signed_up`, `post_liked`, “…and 62 more!”
- example post-publish actions: purge caches, send newsletter, update analytics, recalculate feed
- AWS services mentioned: EventBridge, Lambda, SQS, SNS, Step Functions

🧠 Engineering knowledge: Common patterns for these services:
- EventBridge for routing/filtering events to consumers
- SQS for buffering work and smoothing spikes
- SNS for pub/sub fanout (or bridging to other systems)
- Step Functions for long-running workflows with retries/timeouts

**A concrete “publish” breakdown**

🧠 Engineering knowledge: A robust publish pipeline often:
- commits the post to the database (transaction)
- emits an event that is durable
- performs all side effects asynchronously with retries

If a newsletter send fails, you don’t want to rollback the post publish; you want the consumer to retry or dead-letter that one side effect.

> Note: This post references Hashnode’s EDA, but the full deep dive will live separately in `notes/hashnode/hashnode-event-driven-architecture.md`. This note focuses on how EDA supports **caching and system shape**, not the full event system design.

## 6. Scaling & performance math

The post doesn’t give QPS/latency numbers, so we’ll do back-of-envelope math with clearly labeled assumptions.

### 6.1 Why page caching dominates performance

💭 Assumption / hypothetical:
- Global traffic: 1,000 requests/sec to popular blog pages at peak.
- Without edge HTML caching: each request triggers:
  - one Next.js render + GraphQL query
  - one or more MongoDB reads

If one render path costs:
- 30ms compute in Next.js
- 50ms GraphQL+Mongo
then origin work is significant and also geographically far from users.

With HTML edge caching and a 95% hit rate:
- origin renders drop to 50 req/sec
- database load drops similarly
- user latency is mostly edge RTT

### 6.2 The “short revalidation” tradeoff

📄 From the source: Hashnode keeps a very short page cache revalidation window.

💭 Assumption / hypothetical:
- TTL 5 seconds for a hot page.
- That page receives 100 req/sec.

Even with SWR, you may revalidate frequently:
- In the worst case, you might revalidate once every TTL window per edge POP.

🧠 Engineering knowledge: This creates a “background refresh tax”.
Mitigations include:
- request coalescing (only one refresh in flight per key)
- event-driven invalidation so TTLs can be much longer
- careful cache partitioning to avoid per-user variance

### 6.3 Serverless scaling bottlenecks to watch

🧠 Engineering knowledge:
- API Gateway and Lambda scale well, but practical bottlenecks are often:
  - downstream DB connection limits (MongoDB connections)
  - thundering herd from cache invalidation events
  - cold starts for low-traffic paths

💭 Assumption / hypothetical:
- Lambda concurrency spikes to 2,000 during a viral moment.
- Each Lambda opens (or reuses) MongoDB connections.

If connection reuse is poor, MongoDB may hit connection limits and become the bottleneck. This is why many serverless architectures add:
- connection pooling proxies, or
- careful client reuse within the runtime, or
- rate limits/backpressure at the edge.

### 6.4 What changes at 10x / 100x

At 10x traffic:
- caching hit rate and cache correctness become more important than micro-optimizing DB queries.
- purge storms become real: one event can invalidate many hot keys.

At 100x:
- you need stronger control of:
  - cache key cardinality (avoid per-user caches unless necessary)
  - event fanout and dedupe
  - multi-region datastore latency and replication behavior

## 7. Design decisions & alternatives

### 7.1 Two-layer caching (HTML + API) vs only API caching

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| HTML page caching at edge + API caching | Best user latency, lowest origin load; can survive origin brownouts if cached | Harder invalidation; personalization complicates caching | Content-heavy sites with many anonymous reads |
| Only API caching (no HTML caching) | Simpler; HTML always “fresh” by render | Next.js renders run for most requests; higher cost | Highly personalized UIs where HTML caching is low hit-rate |

📄 From the source: Hashnode uses both, leaning on page cache for performance and on API caches for correctness during short revalidations.

### 7.2 SWR-based freshness vs event-driven invalidation

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| SWR + short TTL | Simple; no event plumbing needed | More origin refresh traffic; can still serve stale | Early-stage systems; when correctness tolerates small staleness |
| Event-driven invalidation | Cache can live “forever” until change; fewer origin hits | Requires event contracts, mapping, idempotency, monitoring | Mature systems with high read traffic and clear mutation events |

📄 From the source: Hashnode uses SWR but wants event-driven invalidation, and uses EDA to purge Stellate caches.

### 7.3 API surface: many legacy APIs vs a unified GraphQL API

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| Legacy REST + Next.js API routes | Fast to iterate early; colocated with frontend | Sprawl; inconsistent auth/observability; harder caching | Prototyping; early product stages |
| Dedicated GraphQL API | Strong contract; one surface for clients; centralized auth/caching | Needs careful schema governance; caching complexity | Multi-client products; complex data graphs |

📄 From the source: Hashnode is on the “dedicated serverless GraphQL API” path, but retains legacy APIs for now.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Stellate cache purge fails | Consumer errors, purge API non-200 | Users see stale GraphQL data longer | Retry with backoff; dead-letter and replay | Idempotent purges; alerting on purge error rate |
| Event delivery lag (EDA backlog) | Queue depth, EventBridge delivery metrics | Cache invalidations and side effects delayed | Scale consumers; drain backlog | Separate priority lanes for invalidations |
| Vercel page cache misconfiguration | Sudden origin load, low cache hit rate | Higher latency and cost | Roll back headers/config | Automated canaries for cache headers |
| Cache stampede on hot pages | Origin QPS spikes when TTL expires | Timeouts, 5xx | Enable request coalescing; serve stale longer | Longer TTL + event invalidation |
| Lambda cold start spikes | P99 latency regressions | Slower mutations/queries | Provisioned concurrency (if used) | Keep handlers small; reuse connections |
| MongoDB Atlas connection exhaustion | DB rejects connections; slow queries | API errors | Throttle; reduce concurrency; pool better | Connection reuse; limit concurrency; optimize queries |
| Redis/Upstash outage | Feed/personalized views unavailable | Degraded UX | Fallback to on-demand compute (slower) | Circuit breakers; multi-region strategy |
| Firestore drafts issues | Draft save/load fails | Authors impacted | Retry; fallback to local draft | Offline-first client; periodic backups |

🧠 Engineering knowledge: In a cache-heavy architecture, operational excellence is mostly about:
- cache hit-rate dashboards
- purge success/latency
- event lag and consumer retries
- origin saturation signals (DB, Lambda concurrency, API Gateway 5xx)

## 9. Critical evaluation

**Strengths**
- 📄 From the source: Strong focus on edge performance with full HTML caching.
- 📄 From the source: Event-driven invalidation lets them cache longer and reduce origin load.
- 📄 From the source: Moving business logic to serverless GraphQL reduces infra management.

**Weaknesses / hidden assumptions**
- 📄 From the source: They can’t use ISR “effectively”, but the reason is not disclosed. That missing detail matters because it drives short revalidation windows and potential refresh tax.
- 🧠 Engineering knowledge: Event-driven invalidation correctness depends on:
  - emitting events on every write path (including legacy APIs),
  - accurate mapping from events to cache keys,
  - and reliable event delivery without duplication bugs.

**Improvements to consider (hypothetical)**
- 💭 Assumption / hypothetical: If short TTL exists due to certain pages being hard to purge, introduce:
  - better cache tagging (purge by tag instead of by explicit key list),
  - or isolate the problematic dynamic fragments into client-rendered widgets while keeping shell HTML cached longer.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as: “A serverless product needs *edge-first performance* and *event-driven correctness*.”

1. Start with the user problem: fast global reads, low ops burden.
2. Show the two-layer caching strategy (HTML + API).
3. Explain SWR and why it’s a great default.
4. Explain why event-driven invalidation is better at scale.
5. Close with operational concerns: purge reliability, event lag, and datastore bottlenecks.

### Follow-up questions (with model answers)

**Q1: Why have both a page cache and an API cache?**

Answer: HTML caching is the biggest latency win because it avoids API/DB calls entirely. API caching keeps the system stable during page revalidation and supports other clients. Two layers prevent origin overload and keep perceived performance high.

**Q2: What’s the biggest risk in event-driven cache invalidation?**

Answer: Correctness gaps—if an event isn’t emitted for a write path, or if the consumer doesn’t purge all affected keys, you serve stale data “forever” because caches can be long-lived. You need comprehensive event emission + idempotent, observable consumers.

**Q3: How would you avoid cache stampedes with short TTLs?**

Answer: SWR is one part. You also need request coalescing (one refresh in flight per key), jittered expirations, and ideally event-driven invalidation so TTLs can be longer and not synchronized.

**Q4: What serverless scaling issue is most likely to show up first?**

Answer: Downstream datastore limits (e.g., MongoDB connections and query latency). Lambda can scale quickly, but the DB may not. The fix is connection reuse, concurrency limits, and designing caches to minimize DB reads.

**Q5: How do you test cache invalidation correctness?**

Answer: Treat it like a distributed system: integration tests that publish mutations and then assert affected queries are purged/updated; replay events; inject failures into purge calls; monitor “staleness SLOs” (time from write to cache refresh).

**Q6: If ISR exists, why not rely entirely on ISR?**

Answer: ISR can be great, but product-specific constraints can make it insufficient (e.g., complex invalidation semantics, personalization, or operational issues). When ISR can’t cover all pages reliably, you fall back to a combination of short revalidation + event-driven API cache freshness (as Hashnode describes).

### Common mistakes
- Explaining caching without discussing invalidation.
- Ignoring legacy paths: “we have GraphQL now” while some writes still go through REST/Next.js API routes.
- Treating serverless as “infinite scale” and forgetting datastore bottlenecks.

## 11. Key insights & reusable patterns

- **Two-layer caching** (HTML + API) is a strong pattern for content-heavy apps.
- **SWR** is a practical default to smooth traffic and hide revalidation latency.
- **Event-driven invalidation** is the path to long TTLs and stable origins.
- **Async side-effects** (newsletters, analytics, feed recompute) should not block user requests.
- **Serverless doesn’t remove bottlenecks**; it shifts them to datastores, cache correctness, and event plumbing.

## 12. Common misconceptions

- “If it’s cached at the edge, invalidation is easy.”  
  It’s often the hardest part; you need event contracts and precise purge targeting.

- “Serverless means no ops.”  
  You still operate queues, events, cache correctness, and DB performance.

- “GraphQL is always harder to cache than REST.”  
  It can be, but with stable query patterns and proper keys/tags, edge caching can be very effective.

## 13. Revision cheat sheet

- **Entry routing**: `hashnode.com` → Cloudflare, blogs/custom domains → Vercel (📄).
- **Cache layers**: page cache (HTML) + API cache (GraphQL via Stellate, legacy functions via Vercel) (📄).
- **Freshness**: SWR (`max-age=5`, `swr=10` example) + event-driven invalidation via EDA (📄).
- **APIs**: Express on Lightsail (legacy), Next.js API routes (legacy), GraphQL on API Gateway + Lambda + Apollo 4 (new) (📄).
- **Datastores**: MongoDB Atlas (main), Firestore (drafts), Upstash Redis (custom caches/feed) (📄).
- **EDA services**: EventBridge, Lambda, SQS, SNS, Step Functions (📄).

## 14. Self-test questions

<details><summary>1) Why does SWR help prevent origin overload?</summary>
It allows serving stale content immediately while only a limited number of background refreshes hit the origin, reducing the chance of many concurrent origin renders on expiry.</details>

<details><summary>2) What’s the key difference between HTML page caching and API caching?</summary>
HTML caching avoids most downstream work entirely by serving the full page. API caching still requires a renderer (or client) to assemble a page, but reduces backend load per data fetch.</details>

<details><summary>3) Why is event-driven cache invalidation better than short TTLs at high scale?</summary>
TTL-based refresh creates background refresh traffic even when data didn’t change and can synchronize into spikes. Event-driven invalidation refreshes only when writes happen, enabling long TTLs with correctness.</details>

<details><summary>4) In a serverless GraphQL API, what often becomes the real bottleneck?</summary>
Downstream resources like database connections and query latency. Lambda concurrency can grow faster than your database can handle, so connection reuse and backpressure matter.</details>

<details><summary>5) What correctness risk appears when you have multiple legacy APIs?</summary>
Some write paths might not emit the right events or might bypass purge logic, causing caches to go stale indefinitely for those updates.</details>

<details><summary>6) Give two examples of post-publish async tasks from the source.</summary>
Purging caches, sending newsletters (if enabled), updating analytics, and recalculating feeds.</details>

<details><summary>7) What does Hashnode store in Firestore vs MongoDB?</summary>
Firestore holds drafts, while MongoDB Atlas is the main database for the product.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title & goal | Overview of Hashnode’s architecture at scale, almost serverless | 📰 plain English; §2 |
| “Blog frontend vs community frontend” | Two frontends, different hostnames | 📰 plain English; §5.1 |
| Domain & DDoS Protection | Cloudflare for `hashnode.com`, Vercel direct for blogs/custom domains | 📰 plain English; §5.1; cheat sheet |
| Custom domains | Vercel API provisions certs, routes to correct Vercel project | 📰 plain English; §5.1 |
| Cloudflare roles | DDoS protection and DNS | 📰 plain English; §5.1 |
| Page Cache | Page cache on Vercel, and “why another caching layer” | 📰 plain English; §5.2 |
| Two cache layers | Page cache + API cache | 📰 plain English; §2; §3 diagram |
| `getServerSideProps` era | Used short revalidation due to lack of API revalidation | 📰 plain English; §2 |
| ISR exists | ISR allows API invalidation but can’t be used effectively (reason TBD) | 📰 plain English; §1 SSR/ISR; §9 |
| SWR definition | Stale-while-revalidate approach described | §1 SWR prerequisite; §5.2 |
| SWR header example | `max-age=5 swr=10` example timeline | 📰 plain English; §1 SWR; cheat sheet |
| Next.js server | Separate Next.js servers for community vs blogs | 📰 plain English; §5.3 |
| Next.js responsibilities | SSR, static rendering, CSR | 📰 plain English; §5.3 |
| Pages → app migration | Mostly pages directory, migrating to app directory | 📰 plain English; keywords; §5.3 |
| API caches types | GraphQL edge caching with Stellate; serverless function caching with Vercel | 📰 plain English; §3 diagram; §5.4–§5.5 |
| Stellate | Edge caches GraphQL queries | 📰 plain English; §5.4 |
| Vercel function caching | Cache legacy serverless APIs on Vercel | 📰 plain English; §5.5 |
| Cache invalidation motivation | SWR is not optimal, want long cache with event-based updates | 📰 plain English; §5.6; §7.2 |
| User action events examples | publishing, liking, updating custom domains | 📰 plain English; §1 EDA; §5.6 |
| Purging Stellate | Consumers call purge API to invalidate cache | 📰 plain English; §5.6; failures table |
| Result of invalidation | Cache long, hit origin only when necessary | 📰 plain English; §7.2 |
| APIs list | Express Lightsail legacy, Next.js API routes legacy, GraphQL API Gateway+Lambda new | 📰 plain English; §5.7 |
| GraphQL stack | SST, API Gateway, Lambda, Apollo 4 | 📰 plain English; §5.7 |
| Public API | GraphQL API is public | 📰 plain English; §5.7 |
| Analytics API | Extra analytics API for tracking | 📰 plain English; keywords; §8 ops |
| Datastores list | MongoDB Atlas main, Firestore drafts, Redis custom caches | 📰 plain English; §5.8 |
| MongoDB rationale | Flexibility of NoSQL + aggregation pipelines | 📰 plain English; keywords; §5.8 |
| Firestore rationale | Used early; holds drafts | 📰 plain English; §5.8 |
| Redis rationale | Feed computation heavy; precompute for daily active users; Upstash provider | 📰 plain English; §5.8 |
| Async processing definition | Background work; synchronous publish path example | 📰 plain English; §4.2; §5.9 |
| Event examples | `post_published`, `publication_pro_access_changed`, `user_signed_up`, `post_liked`, “…62 more” | 📰 plain English; §5.9 |
| Post publish side effects | purge caches, send newsletter, update analytics, re-calculate feed | 📰 plain English; §4.2; §5.9 |
| AWS async services | EventBridge, Lambda, SQS, SNS, Step Functions, more | 📰 plain English; keywords; §5.9 |
| Closing | Post says it’s an overview, asks for topics | 📰 plain English (closing paragraph) |

## References

- Internet Archive snapshot (used to write this note): `https://web.archive.org/web/20241105001835/https://engineering.hashnode.com/hashnodes-overall-architecture`
- Next.js docs (background): `https://nextjs.org/docs`
- Vercel caching / ISR concepts (background): `https://vercel.com/docs`
- Apollo Server 4 (background): `https://www.apollographql.com/docs/apollo-server/`
- AWS API Gateway & Lambda (background): `https://docs.aws.amazon.com/`
