# How Hashnode is using Rate Limits on Stellate — Explained

> **Source:** [How Hashnode is using Rate Limits on Stellate](https://engineering.hashnode.com/how-hashnode-is-using-rate-limits-on-stellate) · Hashnode · May 10, 2023
> **Concept:** 10-api-design-and-gateways
> **Related sources used:** none
> **Access notes:** The live `engineering.hashnode.com` was down (HTTP 500/504), so the text was read from the Internet Archive snapshot of Oct 10 2024; images not captured, diagrams recreated from text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

This Hashnode engineering post is about **adding rate limits at the GraphQL edge** using **Stellate**.

📄 From the source: Hashnode operates “quite a lot of public and unprotected APIs”, so they need rate limiting. They say **IP-based** limiting is easy with **Amazon API Gateway** and **Amazon WAF**, but limiting by other identifiers (like **user IDs in JWTs** or **Authorization headers**) gets tricky. They use **Stellate’s rate-limiting feature** to solve this.

### Our Architecture

📄 From the source: Hashnode has **two ways** to access their API:
- **Client calls** (from the browser / app)
- **Server-side rendered (SSR) calls from Vercel**

📄 From the source: Both routes pass through **Stellate’s Edge Cache**, and then (now) also use Stellate’s **rate limiting**. After Stellate, requests go to **AWS API Gateway**.

### Why not only IP?

📄 From the source: Hashnode gets asked: why not rate limit only by IP?

📄 From the source: IP is often a **misleading identifier** because many networks **share IP addresses**:
- Mobile carriers / ISPs share IPs across “several zones” (carrier-grade NAT style sharing).
- Universities, dorms, and companies commonly have many users behind one public IP.

📄 From the source: If Hashnode applied a strict IP-based limit, “the whole university couldn’t access Hashnode anymore”. That’s not what they want.

### Why Rate Limits?

📄 From the source: Hashnode gives two main reasons.

#### Impact on the Database

📄 From the source: They want to secure their database: letting people “hit your database constantly” incurs cost and can lead to downtime.

📄 From the source: They acknowledge **caching** as “number one” (and say Stellate & Vercel are already helping). But rate limiting adds an extra line of defense to make sure nobody bombards the API.

📄 From the source: Anything not cached (they give the example of **GraphQL mutations**) “hits the DB directly”, so they want to avoid abuse there.

#### Impact on your Business

📄 From the source: They also don’t want the product abused (example: “automatic generation of posts running in a script”).

📄 From the source: Their summary: rate limits help prevent abuse that would impact both the business and the database.

### Stellate Rate Limiting

📄 From the source: Stellate is “a CDN for GraphQL”. It offers:
- Caching GraphQL requests on the edge
- Analytics and errors about your API
- Rate limiting

📄 From the source: Stellate rate limiting was in **public beta** at the time of writing.

📄 From the source: To enable rate limiting, Hashnode adds a `rateLimits` field to the Stellate config (TypeScript-supported). Their example config defines:
- A rule named **IP limit**
- `groupBy: 'ip'`
- `state: 'dryRun'`
- `type: 'RequestCount'`, `window: '1m'`, `budget: 50`

📄 From the source: This means **50 requests per minute per IP** (for that example rule). Dry run means the dashboard shows what *would* be blocked, but Stellate doesn’t actually block.

### Dry Run

📄 From the source: Dry run is positioned as a way to pick appropriate limits: enable it, then check the rate limiting dashboard to see how many requests/customers *would have* been blocked.

📄 From the source: You can test from Stellate’s playground or tools like cURL/Postman/Insomnia and check the “remaining budget”.

📄 From the source: In their example query, the results show a rule (spelled in the blog as “Unatuehtnicated IP Limit - Request Count”) was applied, and they have **1998 of 2000 requests remaining**.

### Rate Limits (what Hashnode actually uses)

📄 From the source: Hashnode mainly distinguishes between:
- **Authenticated access**
- **Unauthenticated access**

#### Authenticated Access

📄 From the source: Authenticated access means “a token in a cookie or header is present”.

📄 From the source: If the token is present, they use a limit of **500 requests per minute**, grouped by the header token (they show `groupBy: req.headers['token']`).

📄 From the source: They show an example query where the remaining limit is **499 of 500** after a request.

#### Unauthenticated Access

📄 From the source: Unauthenticated access means no authentication token. They group by **IP address** and allow **2000 requests per minute**.

📄 From the source: They justify the larger unauthenticated budget:
- These requests are “typically cheaper” (example: “querying a blog” vs “creating a blog”).
- IP sharing is common, so they don’t want the budget “too tight”.

### Rate Limits & Server-Side Rendering

📄 From the source: Hashnode uses Vercel and SSR heavily. With SSR, many customers can visit blogs rendered from the **same server**, which makes them appear as the same IP and can break IP-based limits.

📄 From the source: They list solutions:
- Ignore SSR for rate limits
- Forward the public IP & Authorization header to Stellate
- (New) With “Vercel Secure Compute”, assign a fixed IP to Vercel and whitelist it

📄 From the source: Hashnode chose to **ignore SSR calls** for rate limits. Their reason: they wanted rate limiting to address **API abuse**, and this was also a preparatory step toward making their API publicly available. It wasn’t intended specifically to rate limit client usage.

📄 From the source: Their approach is to define a **secret between Vercel and Stellate** (for example a header). They warn it must be treated as a secret and only be sent server-side, not from the client.

📄 From the source: In Stellate, they show logic that checks for the secret header (`req.headers['ssr-call'] === "123"`) and returns `[]` (no rate limit) for those requests.

### Block IPs

📄 From the source: Hashnode says they face attacks “quite frequently” and often from a single IP. Stellate rate limiting makes blocking an IP “incredibly simple”: match `req.ip` against a block list, and return a rule with **budget 0** (effectively blocking).

### That’s it 🎉

📄 From the source: Hashnode closes by saying that rate limits “already saved us from a huge abusive spike in traffic” and were easy to implement. (They do not provide a numeric spike value.)

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Rate limiting | A control that caps how many requests an identity can make in a time window, so the system stays available and abuse is limited. |
| Edge | Compute and caching that runs close to users (often in many regions), before traffic reaches your origin services. |
| GraphQL | An API style where the client sends a query specifying exactly what fields it wants, and the server resolves those fields. |
| Stellate | A GraphQL CDN that sits in front of your GraphQL endpoint, caching query responses and (in this post) enforcing rate limits. |
| CDN | A distributed network of servers that accelerates content delivery and can enforce policies (cache, routing, sometimes auth or limits). |
| Edge cache | A cache located at the CDN/edge so repeated requests can be served without hitting the origin. |
| API Gateway (AWS) | An AWS-managed front door for APIs (routing, auth, throttling, observability), sitting before your backend compute. |
| AWS WAF | A web application firewall used to block/filter requests (IP reputation, patterns, rate rules, etc.). |
| Identity (for rate limiting) | The “who” you count against, e.g. IP address, API key, user ID, or token. |
| Group key (`groupBy`) | The value you compute from a request that defines which bucket/counter to decrement (e.g. `ip`, or a token). |
| Budget | The number of allowed requests/tokens within the limit definition (e.g. 500 per minute). |
| Window | The time period over which you count requests (e.g. `1m`). |
| RequestCount | A “count requests” limiter, where each request consumes 1 unit from the budget. |
| Fixed window | A simple limiter that counts requests in discrete buckets (e.g. 12:00:00–12:00:59). |
| Sliding window | A limiter that counts over the last \(T\) seconds, smoothing boundary spikes compared to fixed windows. |
| Token bucket | A limiter where tokens refill over time; each request consumes a token, allowing bursts up to the bucket size. |
| SSR (server-side rendering) | Rendering HTML on a server (Vercel) per request, which can make many end users appear as one IP to downstream systems. |
| Vercel | A hosting platform often used for Next.js, supporting SSR and edge deployment. |
| NAT | Network Address Translation, where many devices share a single public IP, making IP a poor user identifier. |
| CGNAT | Carrier-grade NAT, ISP-scale NAT where large groups of subscribers can share a small set of public IPs. |
| Shared IP | Any environment (university, dorm, office, ISP) where many legitimate users share one egress IP. |
| Whitelisting | Allowing traffic based on identity (e.g. a known fixed IP) so it bypasses controls. |
| Secret header | A header value only your servers know, used to distinguish trusted internal calls (like SSR) from untrusted client traffic. |
| Dry run | A mode where the system evaluates limits and records what would happen, but doesn’t actually block. |
| Blocklist | A list of identities (here IPs) that should be denied service immediately. |
| Origin | The backend service behind the CDN (Hashnode’s API behind API Gateway). |
| Mutation (GraphQL) | A GraphQL operation that changes data; it is typically not cacheable and often hits the database. |
| Query (GraphQL) | A GraphQL read operation that often *is* cacheable at the edge. |
| Abuse | Automated or malicious usage that harms availability or cost (e.g. scripts generating posts). |

## TL;DR (5 bullets max)

- **Hashnode enforces rate limits at the GraphQL edge** using Stellate, before requests reach their AWS API Gateway and backend.
- **IP-only limits can punish legitimate users** (NAT/CGNAT, campuses) and break under SSR (many users share a server IP).
- **Hashnode uses two main limits**: authenticated \(500 requests/minute per token\) and unauthenticated \(2000 requests/minute per IP\).
- **Dry run is key**: you can see who would be blocked before you actually enforce, reducing accidental outages.
- **They exempt SSR calls via a secret header**, and can also block known attacker IPs with a budget of 0.

## 1. Prerequisites — concepts you need first

### Rate limiting vs caching (they solve different problems)

**What it is:** Caching avoids repeated work by serving a stored response. Rate limiting caps how much work any identity can cause in a period.

**Why it matters here:** 📄 From the source: Hashnode says caching is “number one” and they already cache at Stellate/Vercel, but rate limits protect what isn’t cached (especially mutations) and reduce abuse.

**How it works (tiny example):** Suppose a query `GetBlogTitle(slug: "asha")` is cacheable and hit 10,000 times.
- With a cache hit, the edge returns the stored response and the origin sees ~0 of those 10,000 requests.
- With rate limiting only, the origin might still see requests until the limit blocks.
Combining both means: cache absorbs “normal repeated reads”, rate limiting caps “unusual bursts / scripts”.

### Fixed window and sliding window counters

**What it is:** Both count how many requests happened “recently”, but define “recently” differently.
- **Fixed window:** count per bucket like “this minute”.
- **Sliding window:** count over the last \(T\) seconds/minutes regardless of minute boundaries.

**Why it matters here:** 📄 From the source: Hashnode config uses `window: '1m'` and a `RequestCount` limit. Many systems implement that as a windowed counter; the algorithm affects burstiness at boundaries.

**How it works (tiny example):** Budget \(= 50\) per 60 seconds.
- Fixed window: A user can do 50 requests at 12:00:59 and 50 more at 12:01:00 → 100 requests in ~1 second.
- Sliding window: At 12:01:00, those 50 at 12:00:59 are still in the “last 60s”, so most of the second burst is blocked.

### Token bucket (the burst-friendly limiter)

**What it is:** A bucket holds tokens. Tokens refill at a steady rate. Each request spends 1 token. If the bucket is empty, requests are blocked or delayed.

**Why it matters here:** Edge rate limiting often needs to allow short bursts (page loads can trigger multiple queries) while still preventing sustained abuse. Token bucket is a common approach because it decouples “steady rate” from “burst capacity”.

**How it works (tiny example):** 💭 Assumption / hypothetical: budget 500/min per token could be represented as:
- refill rate \(r = 500/60 \approx 8.33\) tokens/sec
- bucket capacity \(B = 500\) tokens
If a client is idle for a while, the bucket fills up to 500 and can burst 500 requests quickly, then must slow down to ~8.33 req/sec to stay under the sustained rate.

### Why IP-only limiting fails (NAT/CGNAT + shared egress)

**What it is:** With NAT, many users share one public IP. With CGNAT, ISPs share IPs across large subscriber populations.

**Why it matters here:** 📄 From the source: Hashnode explicitly calls out mobile carriers and shared institutions (universities, companies). An IP-based limit can block many legitimate users at once.

**How it works (tiny example):** 💭 Assumption / hypothetical: If a university has 300 active students behind one IP, and you set 50 req/min per IP, then the per-student average becomes \(50/300 \approx 0.17\) req/min (one request every ~6 minutes) — effectively unusable.

### SSR and “many users behind one server IP”

**What it is:** In SSR, the server (Vercel) calls your API to render pages. To downstream services, those calls appear to come from the SSR server, not the end user.

**Why it matters here:** 📄 From the source: Hashnode says SSR can cause many customers’ API calls to come from the same IP, breaking IP-based rate limits.

**How it works (tiny example):** A thousand users open blog pages. If SSR triggers API calls and they all come from one Vercel IP, an IP-based 2000/minute limit could start blocking normal traffic, even though each end-user only did one page view.

### GraphQL edge caching and rate limiting (why Stellate fits)

**What it is:** GraphQL CDNs cache query responses at the edge. Some also enforce policies (like rate limits) at the same entry point.

**Why it matters here:** 📄 From the source: Hashnode’s traffic goes through Stellate Edge Cache and uses Stellate’s rate limiting. That’s an API-gateway-like control plane optimized for GraphQL queries at the edge.

**How it works (tiny example):** A query `GetBlogBySlug(slug)` is identical for many readers. The edge can cache the response. A mutation `CreatePost(...)` is unique and changes state, so it bypasses caching and would hit the origin. Rate limiting at the edge caps both, protecting the origin and the database.

## 2. The problem

- **Context & requirements (functional):**
  - 📄 From the source: Hashnode runs public/unprotected APIs and needs to limit abusive traffic.
  - 📄 From the source: They want limits that can be applied by **IP** *and* by **other identifiers** (token/user identity).

- **Context & requirements (non-functional):**
  - 📄 From the source: Protect the database from high load and cost.
  - 📄 From the source: Prevent product abuse (scripts generating posts).
  - 🧠 Engineering knowledge: Avoid false positives that lock out legitimate groups (shared IPs, SSR).

- **Previous approach and why it broke:**
  - 📄 From the source: IP-based rate limiting is easy with API Gateway/WAF.
  - 📄 From the source: IP is often misleading due to shared IPs; strict IP limits would block legitimate groups.
  - 📄 From the source: SSR causes many end users to appear as one IP (Vercel server IP), which can cause accidental blocking.

- **Why a new solution is necessary:**
  - 📄 From the source: Hashnode wants to rate limit based on token/user identifiers, not only IP, and to do so in a system that sits in front of both client and SSR traffic.
  - 🧠 Engineering knowledge: A single enforcement point at the edge simplifies consistency (one place to count) and reduces origin load.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Clients
    B["Browser / mobile client"]
  end

  subgraph Vercel
    V["Vercel SSR (server-side rendering)"]
  end

  E["Stellate Edge Cache + Rate Limits"]
  G["AWS API Gateway"]
  A["Hashnode API (GraphQL origin)"]
  D["Database"]

  B -->|"GraphQL queries/mutations"| E
  V -->|"SSR GraphQL calls"| E
  E -->|"allowed requests"| G --> A --> D
  E -->|"blocked (429 / deny)"| B
  E -->|"blocked (429 / deny)"| V
```

📄 From the source: Hashnode routes both client calls and Vercel SSR calls through Stellate. Stellate provides edge caching plus rate limiting, and then forwards to AWS API Gateway. Hashnode configures different rate limits for authenticated vs unauthenticated traffic, exempts SSR calls with a secret header, and can block specific IPs.

## 4. How it works — step by step

We’ll trace one running example end-to-end:

💭 Assumption / hypothetical: A reader named **Asha** visits `asha.blog` (a Hashnode blog). She is sometimes logged out (unauthenticated reads) and sometimes logged in (authenticated writes). Attackers may try to spam `CreatePost` mutations from scripts.

### The running example request shapes (concrete)

**Unauthenticated query (cacheable):**

```graphql
query GetBlogHome($slug: String!) {
  blog(slug: $slug) {
    title
    tagline
  }
}
```

**Authenticated mutation (not cacheable):**

```graphql
mutation CreatePost($input: CreatePostInput!) {
  createPost(input: $input) {
    id
    title
  }
}
```

### Step-by-step flow

1. **Asha opens the blog page.**
   - If the page is SSR-rendered, Vercel makes GraphQL requests to render HTML.
   - If it’s client-rendered or revalidating, the browser makes GraphQL requests directly.

2. **The request enters Stellate at the edge.**
   - 📄 From the source: This is where Hashnode applies Stellate rate limits.

3. **Stellate decides which rate-limit rule(s) apply.**
   - 📄 From the source: Hashnode distinguishes **authenticated vs unauthenticated**.
   - 📄 From the source: SSR calls can be exempted by a secret header and return `[]` (no limits).

4. **If the request is allowed, Stellate forwards to AWS API Gateway.**
   - 📄 From the source: After Stellate, calls go to API Gateway.

5. **The origin GraphQL API resolves the query/mutation and may hit the database.**
   - 📄 From the source: Mutations are called out as an example of uncached operations that can hit DB directly.

6. **The response returns to Stellate.**
   - 🧠 Engineering knowledge: If the operation is cacheable and configured, the edge can cache and serve future identical queries without origin calls.

### Sequence diagram (including SSR exemption and two identities)

```mermaid
sequenceDiagram
  participant U as User browser
  participant S as Vercel SSR
  participant E as Stellate edge
  participant G as AWS API Gateway
  participant O as GraphQL origin
  participant DB as Database

  rect rgb(240, 248, 255)
    U->>E: Query GetBlogHome, unauthenticated
    E->>E: Apply unauthenticated rule, groupBy IP, budget 2000 per 1m
    E->>G: Forward allowed request
    G->>O: Route to origin
    O->>DB: Read blog data
    DB-->>O: Rows
    O-->>G: GraphQL response
    G-->>E: Response
    E-->>U: Response (cacheable)
  end

  rect rgb(255, 250, 240)
    S->>E: SSR query with secret header ssr-call=123
    E->>E: Recognize SSR secret, return []
    E->>G: Forward without rate limits
    G->>O: Route to origin
    O->>DB: Read blog data
    DB-->>O: Rows
    O-->>G: GraphQL response
    G-->>E: Response
    E-->>S: SSR response
  end

  rect rgb(245, 245, 245)
    U->>E: Mutation CreatePost with token header
    E->>E: Apply authenticated rule, groupBy token, budget 500 per 1m
    E->>G: Forward allowed request
    G->>O: Route to origin
    O->>DB: Write post
    DB-->>O: Commit ok
    O-->>G: Mutation result
    G-->>E: Response
    E-->>U: Response
  end
```

## 5. Deep dive — internals

### Stellate rate-limit rules: what you configure

In simple terms: you declare a list of “rules”, each rule says **how to group requests** and **how many requests per time window** are allowed.

📄 From the source: Hashnode enables rate limiting by adding a `rateLimits` array to their Stellate config. The blog shows a minimal example:

```ts
import { Config } from 'stellate'

const config: Config = {
  config: {
    rateLimits: [
      {
        name: 'IP limit',
        groupBy: 'ip',
        state: 'dryRun',
        limit: {
          type: 'RequestCount',
          window: '1m',
          budget: 50,
        },
      },
    ],
  },
}
export default config
```

🧠 Engineering knowledge: A “rate limit rule” needs three parts:
- **Matcher / applicability**: when does this rule apply? (Hashnode uses conditional logic later for SSR/blocking.)
- **Identity extractor (`groupBy`)**: what key identifies the caller? (IP vs token)
- **Limiter definition**: what do you decrement? (request count) and over what time window?

### How `RequestCount` limits are implemented (common algorithms)

In simple terms: the edge keeps a per-identity counter (or token state). Every request updates that state and is allowed/blocked based on the result.

🧠 Engineering knowledge: A typical `RequestCount` limiter can be implemented as any of these:

| Algorithm | State per identity | Pros | Cons |
|---|---:|---|---|
| Fixed window counter | `count` + `window_start` | Very simple, fast | Boundary bursts; uneven enforcement |
| Sliding window log | Timestamps of recent requests | Precise sliding behavior | Can be memory-heavy |
| Sliding window counter | Two adjacent fixed windows | Good approximation | More complex; approximate |
| Token bucket | `tokens` + `last_refill_time` | Smooth; allows bursts | Needs careful time math |

🧠 Engineering knowledge (worked example): Fixed window with budget 500/minute:
- Key = `token=abc...`
- State = `{ windowStart: 12:03:00, count: 499 }`
- New request at 12:03:12 increments to 500 → allowed.
- Next request increments to 501 → blocked until the window resets at 12:04:00.

🧠 Engineering knowledge (worked example): Sliding window counter approximation:
- Keep counts for current and previous window, weight the previous by overlap.
- This avoids the “100 requests in 1 second across a boundary” effect.

### Choosing the identity: IP vs token (and why Hashnode uses both)

In simple terms: choose an identity that maps 1:1 to a real user whenever possible, but still have a fallback for unauthenticated traffic.

📄 From the source: Hashnode says IP-only limiting is misleading due to shared IPs. But unauthenticated traffic has no user token, so they still group unauthenticated requests by IP and give a larger budget (2000/min).

📄 From the source: For authenticated access, Hashnode groups by a token header and sets 500/min.

🧠 Engineering knowledge: Common identity options and tradeoffs:
- **IP**: easy, but high false positives (shared IP) and SSR issues.
- **API key**: good for public APIs, but you must issue/manage keys.
- **User ID**: best for logged-in traffic, but requires authentication at/above the limiter.
- **JWT**: you can parse user ID from JWT, but the limiter must be able to validate it (or trust a gateway that did).

🧠 Engineering knowledge (worked example: same “user”, different keys): consider Asha doing 3 requests:

| Request context | Possible `groupBy` key | What goes wrong if you pick it |
|---|---|---|
| Logged-in browser calling API | `token=abc...` (or `userId=42` parsed from JWT) | If token rotates too frequently, the user can look like many identities and evade limits |
| Logged-out browser behind university NAT | `ip=203.0.113.10` | One “identity” can represent hundreds of users, causing false positives |
| Vercel SSR calling API for many users | `ip=<vercel-egress-ip>` | One SSR server can represent thousands of end users, so IP-based limits become meaningless |

🧠 Engineering knowledge: This is why many systems use a **tiered identity**:
- If authenticated, prefer **user/token identity**.
- Else, fall back to **IP** with a looser budget and careful monitoring.

### Why SSR breaks IP-based limits, and Hashnode’s “secret header” exemption

In simple terms: SSR makes many end users look like one caller, so you must either forward end-user identity, assign fixed egress, or exempt SSR.

📄 From the source: Hashnode lists three approaches and chooses to **ignore SSR calls** for rate limiting.

📄 From the source: They implement this by agreeing on a secret header between Vercel and Stellate. If the header matches, Stellate returns no rate limits:

```js
if (
  req.headers['ssr-call'] &&
  req.headers['ssr-call'] === "123"
) {
  return [];
}
```

🧠 Engineering knowledge: This is essentially an **internal trust boundary**:
- The header proves “this request came from our SSR backend”.
- Because it’s a secret, it must not be settable by browsers, otherwise attackers could bypass limits.

🧠 Engineering knowledge (what to double-check in a real system):
- Ensure the header is only added server-side (Hashnode warns this explicitly).
- Restrict origin access so that clients can’t bypass Stellate and hit API Gateway directly.
- Monitor SSR exemption volume so it can’t be abused as a “limit bypass channel”.

### Authenticated vs unauthenticated budgets (Hashnode’s specific values)

In simple terms: unauthenticated reads are allowed a larger budget, while authenticated usage is tracked per user token and given a smaller budget.

📄 From the source: Hashnode uses:
- **Authenticated:** 500 requests/minute grouped by token header
- **Unauthenticated:** 2000 requests/minute grouped by IP

📄 From the source: They say unauthenticated requests are “typically cheaper” (blog query vs create blog) and IP sharing means they need more headroom.

🧠 Engineering knowledge (practical implication): This design is trying to make two things simultaneously true:
- A single abusive client can’t overwhelm the API (limits cap sustained rate).
- Legitimate shared-IP populations don’t get locked out too easily (bigger unauthenticated budget).

📄 From the source (values, summarized):

| Traffic class | Identity used | Budget | Window |
|---|---|---:|---|
| Authenticated | token in cookie/header | 500 | 1 minute |
| Unauthenticated | IP address | 2000 | 1 minute |

🧠 Engineering knowledge (worked example: remaining budget counters): if an authenticated user has a 500/min budget:
- Start of minute: remaining \(= 500\)
- After 1 request: remaining \(= 499\) (the blog shows an example like this)
- After 501 requests in the same minute: remaining \(< 0\) → requests start getting blocked until the next minute (or until the sliding window/tokens refill, depending on algorithm)

### Dry run: how to roll out safely

In simple terms: “dry run” lets you observe who *would* have been blocked before you start blocking anyone.

📄 From the source: Hashnode calls dry run “excellent” for understanding appropriate limits. You can see on the dashboard how many requests/customers would be blocked, without actually blocking.

📄 From the source: They mention testing via Stellate playground or API clients and checking “remaining budget” in responses.

🧠 Engineering knowledge (rollout playbook):
- Start with dry run and record: top identities, endpoints/operations, times of day, and how close identities get to 0.
- Adjust budgets to reduce false positives.
- Enable gradually (per environment, per operation type) if the platform supports it.

🧠 Engineering knowledge (worked example: what dry run tells you): imagine you deploy an unauthenticated IP limit of 2000/min in dry run and observe this:

| Identity (IP) | Peak requests/min | Would block? | Interpretation |
|---|---:|---|---|
| `203.0.113.10` | 2100 | Yes (100 over) | Could be a crawler or a shared campus egress, investigate before enforcing |
| `198.51.100.77` | 120 | No | Normal user traffic |
| `192.0.2.55` | 20000 | Yes (massively over) | Likely abuse, candidate for blocking / WAF rules |

This is the core value: you get **data to tune budgets** and avoid accidentally rate-limiting legitimate shared-IP populations.

### Blocking known attacker IPs with a budget of 0

In simple terms: if you have a list of bad IPs, you can attach a rule that always denies them.

📄 From the source: Hashnode shows:

```js
if (ipListToBlock.includes(req.ip)) {
  return [
    {
      name: 'Blocked IP limit',
      groupBy: 'ip',
      state: 'enabled',
      limit: {
        type: 'RequestCount',
        budget: 0,
        window: '1m'
      }
    }
  ];
}
```

🧠 Engineering knowledge: Budget 0 is effectively “deny all”. In production, you typically also:
- keep an audit trail of who/why an IP was blocked,
- add an expiry (temporary blocks) to avoid permanent collateral damage,
- combine with other signals (ASN reputation, geo, bot fingerprints).

## 6. Scaling & performance math

📄 From the source: Hashnode’s specific configured limits are 500/min per authenticated token and 2000/min per unauthenticated IP. They do not publish traffic volumes, QPS, or database capacity. The math below is illustrative and labelled as hypothetical.

### What the limits cap (upper bounds)

💭 Assumption / hypothetical: Suppose an attacker obtains 1 valid token and tries to spam mutations.
- Authenticated cap: \(500\) requests/minute \(= 8.33\) requests/second sustained for that token.
- Over 10 minutes, max allowed mutations per token: \(500 \times 10 = 5000\).

Why this matters: even without caching, that cap is a hard upper bound on database write pressure per token (assuming mutations pass auth and are counted).

💭 Assumption / hypothetical: For unauthenticated traffic from a single IP:
- Unauthenticated cap: \(2000\) requests/minute \(= 33.33\) requests/second sustained per IP.

### The real bottleneck this design targets

📄 From the source: Hashnode calls out that uncached operations (mutations) can “hit the DB directly”. The rate limiter’s job is to cap worst-case origin/DB work.

🧠 Engineering knowledge: For GraphQL, the *expensive* thing is not “requests” but “resolver work” (fields) and DB queries. But request-rate limits are still valuable because they:
- bound the amount of work even if each request is expensive,
- stop simple abuse scripts quickly,
- reduce cascading failures (thread pools, DB connections, cache stampedes).

### What changes at 10x / 100x usage

💭 Assumption / hypothetical:
- At 10x usage, you’ll see more shared-IP populations (more users behind CGNAT), so IP-based false positives become more likely. That pushes you toward identity-based limiting (tokens, API keys) and/or better SSR identity forwarding.
- At 100x usage, you often need *multiple dimensions* of limits: per identity, per operation (mutation vs query), and sometimes per cost unit (GraphQL complexity) rather than just per request.

## 7. Design decisions & alternatives

### Why “edge rate limiting” (Stellate) vs “only at API Gateway/WAF”

📄 From the source: Hashnode says IP limiting is easy in API Gateway/WAF, but other identifiers (user IDs/JWT/headers) are tricky. Stellate helps here.

🧠 Engineering knowledge (comparison):

| Approach | Best at | Weak at | When to choose |
|---|---|---|---|
| API Gateway / WAF rate rules | IP rules, DDoS-ish filtering, centralized AWS control | Deep GraphQL awareness, nuanced identities when traffic is aggregated (SSR) | If you mainly need IP and geo/ASN rules, or want AWS-native controls |
| Edge limiter (Stellate) | Enforcing limits where GraphQL requests enter, closer to users, can incorporate GraphQL context | Requires careful trust boundaries (headers), and depends on vendor features | If you already use a GraphQL CDN and want consistent edge enforcement |
| Application-level limiter | Per-user/business-rule logic, can include DB cost and GraphQL complexity | More origin load (requests reach app), harder to protect DB from floods | If limits depend on app semantics and you can afford to evaluate them in-app |

### Alternatives to “ignore SSR calls”

📄 From the source: Hashnode lists alternatives and chose to ignore SSR.

🧠 Engineering knowledge (tradeoffs):
- **Ignore SSR**: simplest, but SSR becomes a bypass for rate limits.
- **Forward end-user IP and auth**: best fidelity, but requires careful header integrity (trusted proxy chain) and platform support.
- **Fixed egress IP + whitelist**: avoids mixing identities, but concentrates traffic and still doesn’t separate end users unless you forward identity.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Too-strict unauthenticated IP budget blocks legitimate shared-IP users | Spike in 429s for a small set of IPs, user reports from campuses/ISPs | Readers can’t load content | Increase budget, switch to sliding window/token bucket, add per-route tuning | Start in dry run, analyze top shared-IP offenders, treat IP as weak identity |
| SSR traffic accidentally counted as one IP and blocks page loads | Many SSR requests show same source IP, 429s during traffic peaks | Page rendering fails for many users | Exempt SSR (as Hashnode did) or forward identity | Use secret headers, or platform-supported secure forwarding |
| Secret SSR header leaks to clients | Requests with the header appear from browsers, limits bypassed | Attackers bypass edge limits | Rotate the secret, block client egress paths | Keep secret only server-side, lock down CORS/proxies, monitor header presence |
| Attack from a single IP floods unauthenticated budget | One IP consumes near 2000/min constantly | Increased origin load; potential downtime | Add IP to blocklist rule (budget 0) | Automated detection + temporary blocks + WAF integration |
| Token theft enables authenticated abuse (500/min per stolen token) | Unusual traffic per token, abnormal mutation patterns | Cost and potential data integrity issues | Revoke token, force logout/session rotation | Short-lived tokens, anomaly detection, per-operation limits |
| Rate limiter state store becomes unavailable | Edge errors, rate-limit evaluation failures | Either over-block or fail-open | Fail-open for availability or fail-closed for protection, depending on risk | Highly available limiter store, fallback behavior documented and tested |

## 9. Critical evaluation

- **Strengths**
  - 📄 From the source: Different policies for authenticated vs unauthenticated traffic acknowledges identity quality differences.
  - 📄 From the source: Dry run supports safe rollout without harming users.
  - 📄 From the source: SSR exemption handles a real operational issue with IP-based rate limits.
  - 🧠 Engineering knowledge: Putting limits at the edge reduces the chance that overload reaches the origin/DB.

- **Weaknesses / hidden assumptions**
  - 🧠 Engineering knowledge: Ignoring SSR calls means SSR can become a high-volume channel that bypasses limits. You need compensating controls (cache, SSR-only routes, internal quotas).
  - 🧠 Engineering knowledge: `groupBy: req.headers['token']` assumes a stable, trustworthy token header and that it is consistently present/validated.
  - 🧠 Engineering knowledge: Request-count limits don’t map perfectly to GraphQL “work”; one query can be cheap or very expensive.

- **Improvements (if you were extending this design)**
  - 🧠 Engineering knowledge: Add **per-operation** limits (mutations stricter than queries) and/or GraphQL complexity budgets.
  - 🧠 Engineering knowledge: For SSR, prefer forwarding end-user identity securely (if possible) over blanket exemption.
  - 🧠 Engineering knowledge: Add expiry for IP blocks and an appeal/review process to avoid long collateral damage.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain the story as: “We needed to protect the DB and prevent abuse for a public GraphQL API. IP-only limits caused false positives (NAT/CGNAT) and failed with SSR traffic aggregation. We moved enforcement to the GraphQL edge (Stellate) where we could apply limits per token for authenticated traffic, looser IP limits for unauthenticated traffic, and safely roll out via dry run.”

### Follow-up questions (with model answers)

**Q1: Why not just use AWS API Gateway throttling?**  
**Answer:** 📄 From the source: IP rules are easy in API Gateway/WAF, but limits based on tokens/JWT/headers are trickier. 🧠 Engineering knowledge: edge enforcement also blocks closer to the user and reduces origin load earlier.

**Q2: How do you choose between fixed window, sliding window, and token bucket?**  
**Answer:** Fixed window is simplest but has boundary bursts. Sliding window smooths but can be heavier. Token bucket is a good default when you want to allow bursts (page load spikes) but cap sustained abuse.

**Q3: What’s the risk of exempting SSR from limits?**  
**Answer:** 🧠 Engineering knowledge: SSR becomes a bypass channel. You must ensure the SSR path is protected by caching, internal quotas, and secret integrity so clients can’t spoof it.

**Q4: How do you prevent a client from spoofing the SSR secret header?**  
**Answer:** 📄 From the source: treat the header as a secret and only send server-side. 🧠 Engineering knowledge: restrict who can set it, rotate it, and monitor for appearance on client traffic.

**Q5: How do you handle shared IP false positives for unauthenticated users?**  
**Answer:** 📄 From the source: Hashnode uses a larger unauthenticated budget because IPs are shared. 🧠 Engineering knowledge: start with dry run, tune by observed distributions, and move to better identities (API keys, device IDs, signed cookies) where possible.

**Q6: How would you make GraphQL rate limiting more “fair” than per-request counts?**  
**Answer:** Use cost-based limits: count by GraphQL complexity (field counts, resolver cost), stricter limits for mutations, and separate budgets per operation family.

### Common mistakes

- Treating IP as a reliable user identity and accidentally blocking campuses/ISPs.
- Rolling out enforced limits without a dry run / measurement period.
- Allowing direct origin access (bypassing the edge limiter).
- Exempting SSR without monitoring it, creating an unbounded bypass channel.

## 11. Key insights & reusable patterns

- **Rate limit at the earliest shared chokepoint** (edge/CDN) to protect origins.
- **Use the best identity available**: token/user ID when authenticated, fallback to IP with higher budgets and caution.
- **Dry run before enforce** to avoid surprise outages.
- **SSR is identity aggregation**: either forward identity securely, assign fixed egress, or explicitly treat SSR differently.
- **Blocklists are just “limits with budget 0”** (a useful unification).

## 12. Common misconceptions

- **Misconception:** “If we cache, we don’t need rate limits.”  
  **Reality:** 📄 From the source: mutations and uncached operations still hit the DB, and rate limits help prevent bombardment and abuse.

- **Misconception:** “IP uniquely identifies a user.”  
  **Reality:** 📄 From the source: IPs are shared across carriers, dorms, universities, and companies.

- **Misconception:** “SSR traffic is ‘the user’.”  
  **Reality:** 📄 From the source: SSR can make many users look like one IP. You need explicit handling.

## 13. Revision cheat sheet

- **Two knobs**: identity (`groupBy`) + budget/window (e.g. 500/min).
- **Three common algorithms**: fixed window (simple), sliding window (smooth), token bucket (burst-friendly).
- **Hashnode’s policy (from the post)**:
  - Authenticated: 500/min per token
  - Unauthenticated: 2000/min per IP
  - SSR: exempt via secret header
  - Attacker IP: block with budget 0

## 14. Self-test questions

1) Why can IP-only rate limiting harm legitimate users?  
<details><summary>Answer</summary>
📄 From the source: Many legitimate users share one IP (carriers, universities, companies), so an IP limit can block an entire group. SSR can also aggregate many users behind one server IP.
</details>

2) What is the main purpose of “dry run” for rate limits?  
<details><summary>Answer</summary>
📄 From the source: It lets you see which requests/users would be blocked without actually blocking, so you can pick a safer budget.
</details>

3) What boundary problem can fixed windows create?  
<details><summary>Answer</summary>
🧠 Engineering knowledge: Fixed windows allow “double bursting” across boundaries (e.g. 50 requests at 12:00:59 and 50 at 12:01:00).
</details>

4) How does token bucket differ from a fixed window counter?  
<details><summary>Answer</summary>
🧠 Engineering knowledge: Token bucket refills continuously over time and allows bursts up to the bucket size, while fixed windows reset at discrete boundaries.
</details>

5) Why are GraphQL mutations commonly a focus for rate limiting?  
<details><summary>Answer</summary>
📄 From the source: Mutations typically aren’t cached and can hit the database directly, so they are costlier and easier to abuse.
</details>

6) What is the security risk of using a secret header to exempt SSR calls, and how do you mitigate it?  
<details><summary>Answer</summary>
📄 From the source: The header must be treated as a secret and only sent server-side. 🧠 Engineering knowledge: rotate it, restrict origin access, and monitor for client-side appearance.
</details>

7) How does “budget 0” act as an IP block?  
<details><summary>Answer</summary>
📄 From the source: A rule with budget 0 allows no requests in the window, effectively denying all traffic from that identity.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + framing | Hashnode uses rate limits, especially for public/unprotected APIs | 📰 intro; §2 |
| IP-only is easy, other IDs tricky | API Gateway/WAF make IP limits easy, JWT/header limits tricky, Stellate helps | 📰 intro; §7 |
| “Our Architecture” heading | Two access methods: client calls and SSR calls from Vercel | 📰 Our Architecture; §3; §4 |
| Architecture flow | Both pass through Stellate Edge Cache and rate limits, then AWS API Gateway | 📰 Our Architecture; §3 diagram |
| “Why not only IP?” heading | IP rate limiting can be misleading | 📰 Why not only IP; §1 (IP-only fails) |
| Shared IP examples | Carriers, universities, dorms, companies share IPs | 📰 Why not only IP; §1 |
| “Why Rate Limits?” heading | Two reasons to rate limit | 📰 Why Rate Limits; §2 |
| Impact on DB | Protect DB from constant hits, cost, downtime; caching helps but isn’t enough | 📰 Impact on DB; §1 (cache vs limit); §6 |
| Uncached ops | Mutations hit DB directly | 📰 Impact on DB; §4; §5; §14 Q5 |
| Impact on business | Prevent abuse like automated post generation scripts | 📰 Impact on business; §2; §11 |
| Stellate as GraphQL CDN | Stellate is a GraphQL CDN providing caching, analytics/errors, rate limiting | 📰 Stellate Rate Limiting; §1 (GraphQL edge) |
| Beta mention | Rate limiting feature is public beta | 📰 Stellate Rate Limiting |
| Example config snippet | `rateLimits` in TS config with IP groupBy, dryRun, RequestCount window 1m budget 50 | §5 (rules config) |
| Dry run explanation | Dry run shows would-be blocked traffic in dashboard without blocking | 📰 Dry Run; §5 (Dry run rollout) |
| Testing methods | Use playground/cURL/Postman/Insomnia and see remaining budget | 📰 Dry Run; §5 (Dry run rollout) |
| Remaining budget example | Example shows rule applied and 1998/2000 remaining | 📰 Dry Run |
| “Rate Limits” heading | Hashnode distinguishes authenticated vs unauthenticated | 📰 Rate Limits; §4; §5 |
| Authenticated definition | Token present in cookie or header | 📰 Authenticated access |
| Authenticated rule | 500 requests/min grouped by token header | 📰 Authenticated access; §5 (budgets) |
| Auth remaining example | Example shows 499/500 remaining | 📰 Authenticated access |
| Unauthenticated definition | No auth token; group by IP | 📰 Unauthenticated access |
| Unauthenticated rule | 2000 requests/min grouped by IP | 📰 Unauthenticated access; §5 |
| Why larger unauth budget | Unauth requests cheaper; IP sharing needs headroom | 📰 Unauthenticated access; §5 |
| SSR rate limiting problem | Many customers SSR from same server IP | 📰 Rate Limits & SSR; §1 (SSR) |
| SSR solution options | Ignore SSR, forward public IP/auth, fixed IP + whitelist | 📰 Rate Limits & SSR; §7 |
| Hashnode’s choice | They ignore SSR calls to focus on API abuse and prep public API | 📰 Rate Limits & SSR; §5 (SSR exemption) |
| Secret header warning | SSR header must be secret and server-side only | 📰 Rate Limits & SSR; §5 (SSR exemption) |
| SSR exemption snippet | If `ssr-call` header matches secret, return `[]` | §5 (SSR exemption) |
| Block IP feature | Block individual IPs via rate limits, attacks often from single IP | 📰 Block IPs; §5 (budget 0); §8 |
| Block IP code snippet | `ipListToBlock.includes(req.ip)` returns a rule with budget 0 | §5 (Blocking) |
| Closing claim | Saved from a huge abusive spike, easy to implement | 📰 That’s it; §11 |

## References

- Stellate product/docs (for general context): `https://stellate.co/`
- AWS API Gateway throttling concepts: `https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-request-throttling.html`
- AWS WAF rate-based rules: `https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based.html`
- Token bucket and leaky bucket background (general): `https://en.wikipedia.org/wiki/Token_bucket`
- NAT and shared IP background: `https://en.wikipedia.org/wiki/Network_address_translation`
