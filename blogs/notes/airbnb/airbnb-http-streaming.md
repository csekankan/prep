# Improving Performance with HTTP Streaming (Airbnb) — Explained

> **Concept:** 09-scalability-performance-and-reliability
> **Source:** [Improving Performance with HTTP Streaming](https://medium.com/airbnb-engineering/improving-performance-with-http-streaming-ba9e72c66408) · Airbnb Engineering (Victor Lin) · 2023-05-17
> **Related sources used:** none
> **Access notes:** Source was provided as local cached text at `sources/cache/airbnb-http-streaming.md` (first line contains the URL). Medium images were not captured, so diagrams are recreated from the article’s descriptions.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Airbnb wanted to get bytes for Airbnb.com pages into the browser **faster**, so users see content sooner. The technique is **HTTP streaming**, where the server sends a response **in chunks as soon as each chunk is ready**, instead of generating the whole response first and only then sending it.

📄 From the source: The post uses a simple analogy: either you fill a cup and then pour it (a **buffered** strategy), or you connect the spigot directly to the tube (a **streaming** strategy). Buffered is sequential (generate everything → send everything). Streaming is parallel (generate chunk 2 while chunk 1 is already being transmitted, and the browser can start parsing earlier).

📄 From the source: Streaming isn’t always easy because you must split a page into pieces that can be produced independently. If all your HTML depends on one slow query, there’s nothing meaningful to send early.

📄 From the source: Airbnb focused on a streaming use case that is widely applicable: **reducing network waterfalls**. A network waterfall is when downloading one resource triggers another request, which triggers another, creating **sequential** dependencies. The most common example is HTML downloading first, and only then the browser discovers linked **CSS** and **JavaScript**, and starts fetching them.

📄 From the source: A best practice is to place CSS/JS tags near the start of the HTML in the `<head>` so the browser sees them earlier. Streaming can do even better: it can send the beginning of `<head>` immediately, so the browser starts downloading CSS/JS sooner.

### Early Flush

📄 From the source: The simplest streaming technique is to split the response into two parts and send (“flush”) the first part early. Airbnb calls this **Early Flush**.

📄 From the source: Airbnb’s early chunk contains fast-to-compute tags, including fonts, CSS, and JavaScript tags. The late chunk contains the rest, including content that depends on API/database queries.

📄 From the source: Implementing this required restructuring their server-side rendering (SSR) setup. Airbnb uses an **Express-based Node.js server** rendering pages with **React**. Previously, they had one React component that rendered the entire HTML document.

📄 From the source: That monolithic component caused two issues:
- You can’t easily produce incremental chunks with partial/unclosed HTML tags (like `<html><head>` opened in chunk 1 and closed in chunk 2) using standard React render functions.
- You can’t render the full document component until you have all the data.

📄 From the source: Airbnb solved this by splitting the monolithic component into three components:
- an **Early Head** component (fast tags)
- a **Late Head** component (head tags that depend on data)
- a **Body** component

📄 From the source: They then “stitch” the page together manually by writing open/close tags directly to the HTTP response stream. The high-level server process is:
1. Write `<html><head>`
2. Render and write Early Head
3. Wait for data
4. Render and write Late Head
5. Write `</head><body>`
6. Render and write Body
7. Write `</body></html>` and finish

📄 From the source: In experiments, Early Flush reduced **First Contentful Paint (FCP)** by about **100 ms** on every page tested, including the Airbnb homepage.

### Data Streaming (Deferred Data)

📄 From the source: Early Flush helps start CSS/JS earlier, but users may still stare at a blank page until the `<body>` arrives.

📄 From the source: A tempting idea is to render the app without waiting for data, so you can show a **loading state**. Airbnb already had loading states for client-side routing.

📄 From the source: But doing that introduced another network waterfall: the browser receives SSR output, then JavaScript runs and triggers a **client-side data fetch**. In Airbnb’s testing, that made total load time slower.

📄 From the source: Instead, Airbnb asked: what if the server includes that data in the HTML, so **SSR and data fetching happen in parallel**? With Early Flush already splitting the page, Airbnb introduced a third chunk called **Deferred Data**.

📄 From the source: The three chunks become:
- **Early chunk**: `<html><head>` plus preload/style/meta tags
- **Body chunk**: the visible HTML content plus script tags
- **Deferred Data chunk**: a `<script type="application/json">` blob containing fetched data, placed after visible content so it does not block rendering

📄 From the source: On the server, Airbnb executes the backend requests and streams their responses into the Deferred Data chunk.

📄 From the source: On the client, they used a **MutationObserver** (an efficient DOM change observer) to detect when the Deferred Data JSON element appears in the DOM. When detected, they parse it and inject it into the app’s network data store. From the application’s perspective, it looks like a normal network request completed.

#### Watch out for `defer`

📄 From the source: In the Deferred Data design, they moved script tags from the early chunk to the end of the body chunk and removed the `defer` attribute.

📄 From the source: Why? `defer` delays script execution until after HTML download and parsing. With Deferred Data, by the end of the body chunk you already have all visible content, so render-blocking is less of a concern. But moving scripts later can re-introduce a network waterfall.

📄 From the source: Airbnb solved that by adding `<link rel="preload" as="script" ...>` tags into the early chunk so the browser starts downloading scripts earlier, even though the actual `<script>` tags appear later.

### Implementation challenges

📄 From the source: Early Flush has hard production constraints.

📄 From the source: **Status codes and headers**: Once you flush bytes, you effectively commit the response headers and status code. In React + Node.js apps, redirects and errors are often decided inside the React app after data is fetched. That breaks if you already flushed an early `<head>` and a `200 OK`.

📄 From the source: Airbnb moved redirect and error logic out of the React app and into Express middleware that runs before attempting Early Flush.

📄 From the source: **Buffering**: Airbnb found that **nginx buffers responses by default**. Buffering can be good for resource utilization, but it defeats streaming because the proxy might wait to accumulate data before sending. Airbnb disabled buffering in the relevant services and saw negligible resource impact.

📄 From the source: **Response delays (~200 ms)**: Early Flush responses had an unexpected ~200 ms delay when gzip was enabled. Disabling gzip removed the delay.

📄 From the source: The cause was an interaction between **Nagle’s algorithm** and **Delayed ACK**. Both optimize for throughput by sending fewer, larger packets, but can add latency when you send small writes. The issue was easier to hit with **jumbo frames** (bigger max packet sizes). gzip made writes small enough that they didn’t fill a packet, triggering the latency.

📄 From the source: Airbnb fixed it by disabling Nagle’s algorithm in their **HAProxy** load balancer.

📄 From the source: Airbnb concludes HTTP streaming was successful and feasible to retrofit into an existing React app not originally designed for it. They also note broader ecosystem trends: GraphQL `@defer` and `@stream`, and streaming SSR in Next.js.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| HTTP streaming | Serving an HTTP response in multiple chunks as they’re produced, so the client can start processing earlier. |
| Buffered response | The server renders the full response into memory (or an internal buffer) before sending any bytes to the client. |
| Chunk | A partial segment of the HTTP response body written and flushed to the client before the full response is complete. |
| Flush / Early Flush | Sending the first chunk immediately (e.g., the start of `<head>`) before waiting for slow data. |
| Network waterfall | A chain of dependent requests where later requests can’t start until earlier ones complete (sequential discovery). |
| Chrome Network Waterfall | A timeline visualization showing request start/finish; useful to see sequential vs parallel fetches. |
| `<head>` | The HTML section that contains metadata and resource links (CSS/JS/fonts). Browsers parse it early. |
| `<body>` | The HTML section that contains visible page content. Users generally see something after body content arrives. |
| Render-blocking | A resource or script execution that delays painting visible content. |
| CSS | Stylesheets that typically must be downloaded/parsed before correct rendering, often affecting FCP. |
| JavaScript (JS) | Scripts that can trigger data fetching and interactivity; placement/attributes affect execution timing. |
| `defer` | A script attribute that delays execution until after HTML is downloaded and parsed, avoiding render blocking. |
| Preload | A `<link rel="preload">` hint that tells the browser to start fetching a resource early, before discovery. |
| First Contentful Paint (FCP) | A browser performance metric: time until the first text/image content is painted. |
| SSR (Server-Side Rendering) | Rendering React (or similar) on the server into HTML, sent to the browser for faster first paint/SEO. |
| CSR (Client-Side Rendering) | Rendering primarily in the browser, often requiring JS download/execution before showing content. |
| Express | A Node.js web framework used by Airbnb’s server to handle routes and middleware. |
| Node.js | JavaScript runtime used on the server to run Express and SSR logic. |
| React | UI framework used at Airbnb for rendering pages. |
| Monolithic HTML component | A single React component that renders the entire document (`<html><head><body>...</body></html>`). |
| Partial/unclosed HTML tags | Temporarily invalid HTML where an opening tag appears in one chunk and closes in a later chunk. |
| Middleware | Express logic that runs before the main handler, used to decide redirects/errors before flushing bytes. |
| Status code | HTTP response status (e.g., 200, 302, 404); must be decided before headers are committed. |
| Headers | HTTP metadata (cookies, caching, redirects) that is typically fixed once the body starts streaming. |
| Redirect | An HTTP response that tells the browser to navigate elsewhere (often a 3xx status). |
| nginx buffering | Proxy behavior where nginx accumulates upstream response data before sending it downstream. |
| Buffering (proxy) | Holding response data temporarily (for throughput/resource reasons), which can defeat streaming latency wins. |
| gzip compression | Compressing response bytes to reduce size; can change write sizes and interact with TCP behaviors. |
| Nagle’s algorithm | TCP optimization that coalesces small writes to send fewer packets, potentially adding latency. |
| Delayed ACK | TCP behavior where ACKs can be delayed briefly to piggyback acknowledgments, affecting small transfers. |
| Jumbo frames | Network frames with larger MTU than standard Ethernet, changing how quickly packets “fill up.” |
| HAProxy | A load balancer/proxy in Airbnb’s stack where they disabled Nagle to remove the ~200 ms delay. |
| MutationObserver | Browser API to efficiently observe DOM changes, used to detect when Deferred Data arrives. |
| DOM | The browser’s in-memory representation of HTML, which changes as streaming chunks are parsed. |
| Deferred Data | Airbnb’s name for a late chunk containing server-fetched data embedded in HTML as JSON. |
| `application/json` script tag | A common trick to embed JSON payloads in HTML without executing as JS. |
| Network data store | The client-side cache/state where fetched API data is stored, as if a request completed. |
| Waterfall reduction | Reducing sequential dependencies so the browser can start downloads earlier and overlap work. |
| Backpressure | When the network/socket can’t accept more writes immediately, forcing the server to pause writes. |
| Streaming SSR (ecosystem) | Modern frameworks (e.g., Next.js) increasingly support streaming HTML from the server. |
| GraphQL `@defer` / `@stream` | GraphQL features to deliver parts of query results incrementally rather than all at once. |

## TL;DR (5 bullets max)

- **HTTP streaming** lets the server send HTML in chunks, overlapping server render work with network transfer and browser parsing.
- **Early Flush** streams the start of `<head>` immediately, reducing **CSS/JS discovery waterfalls** and cutting **FCP by ~100 ms** (Airbnb’s reported result).
- **Deferred Data** adds a third chunk: server-fetched data embedded late in the HTML, avoiding a slower **SSR → client fetch** waterfall.
- Production gotchas: **headers/status codes become fixed after flush**, **reverse proxies buffer by default**, and small writes can hit **Nagle + Delayed ACK** latency (Airbnb saw ~200 ms).
- Key pattern: move “must decide before bytes” logic (redirects/errors) **ahead of streaming**, and control proxies/TCP settings so “streaming” is real.

## 1. Prerequisites — concepts you need first

### HTTP responses and “committing” headers

**What it is:** In HTTP/1.1, the server sends a status line and headers, then a body. Once the body starts (or the server flushes), intermediaries and clients treat the headers/status as decided.

**Why it matters here:** Early Flush means you send body bytes early, so you can no longer decide later that the response should be a redirect (302) or error (500).

**How it works (tiny example):**
- Server wants to respond 302 or 200 depending on auth.
- If you write `<html><head>` to the socket first, most stacks will have already sent headers like `HTTP/1.1 200 OK`.
- Any later attempt to change to `302 Found` is too late: the browser will parse the body it already received.

### Network waterfalls (resource discovery)

**What it is:** A waterfall happens when request B can only start after request A completes because the browser learns about B only after reading A.

**Why it matters here:** HTML often contains `<link rel="stylesheet">` and `<script src=...>`. If the browser doesn’t see them until late, CSS/JS start downloading late.

**How it works (tiny example):**
- 💭 Assumption / hypothetical: HTML takes 200 ms to download.
- If CSS is only discovered at the end, CSS starts at 200 ms.
- If streaming delivers `<head>` at 50 ms, CSS can start at 50 ms, saving up to 150 ms of “idle” time.

### Browser parsing is incremental

**What it is:** Browsers parse HTML as it arrives. They can discover resources and begin fetching them before the full document is received.

**Why it matters here:** Streaming only helps if the browser sees meaningful tags early (preload, CSS links, etc.).

**How it works (tiny example):**
- Bytes arrive: `<html><head><link rel="stylesheet" href="app.css">`.
- The browser can enqueue `app.css` immediately.
- The rest of the HTML can keep streaming while CSS downloads.

### SSR vs client-side data fetch

**What it is:** SSR returns HTML for a route. Client-side JS often then fetches data to hydrate or update the UI.

**Why it matters here:** If SSR sends a loading shell and JS then fetches data, you can create a second waterfall: SSR must arrive before JS runs, and JS must run before data fetch begins.

**How it works (tiny example):**
- SSR response completes at 300 ms.
- JS downloads/executed by 500 ms.
- Data fetch starts at 500 ms and returns at 900 ms.
- Streaming data can overlap so data is already available by the time JS runs.

### TCP small-write latency: Nagle and Delayed ACK

**What it is:** TCP has optimizations that reduce packet overhead by coalescing small writes and delaying ACKs.

**Why it matters here:** Streaming often sends small early chunks. If those chunks are too small, TCP may wait, adding latency (Airbnb observed ~200 ms).

**How it works (tiny example):**
- App writes 1 KB, then waits.
- TCP may delay sending while waiting for more data (Nagle) and the peer may delay ACKs (Delayed ACK).
- The combination can add a noticeable delay before the first bytes are actually delivered.

### Proxy buffering (nginx)

**What it is:** Reverse proxies often buffer upstream responses before forwarding downstream.

**Why it matters here:** If nginx buffers, your “streamed” chunks are accumulated and only delivered later, eliminating the benefit.

**How it works (tiny example):**
- Server writes chunk A at 20 ms and chunk B at 200 ms.
- If proxy buffers until it has (say) 32 KB, it might hold chunk A and deliver both at 200 ms.

## 2. The problem

📄 From the source: Airbnb wanted to improve real user performance by delivering HTML and dependent resources sooner.

- **Context & requirements**
  - **Faster first paint:** reduce user-perceived latency (FCP).
  - **Work with an existing stack:** Express + Node.js + React SSR.
  - **Don’t require rewriting the whole app:** streaming must be retrofit-friendly.

- **Previous architecture (why it broke for streaming)**
  - A single React component rendered the entire HTML document.
  - That forced a “wait for all data, then render full HTML, then send” pattern.

- **Why the new design is necessary**
  - **Network waterfalls** happen because the browser can’t fetch CSS/JS until it sees the relevant tags.
  - If server waits for data before sending any HTML, resource discovery is delayed.
  - If server sends a loading shell, the browser may still do a slower SSR → JS → client fetch waterfall.

## 3. The solution at a glance

Airbnb’s approach is to **split the HTML response into chunks** so that the browser can begin work earlier, and optionally stream **data** as a late chunk to avoid a client-side data fetch waterfall.

```mermaid
flowchart TD
  C["Browser"] -->|"HTTP GET /page"| L["Edge / Load balancer"]
  L --> N["Node.js + Express SSR server"]

  subgraph N
    M["Express middleware
(redirect/error decisions)" ]
    H1["Early Head component
(font/CSS/preload/meta)" ]
    W["Wait for data
(API/DB queries)" ]
    H2["Late Head component
(data-dependent head tags)" ]
    B["Body component
(visible HTML + scripts)" ]
    D["Deferred Data chunk
(<script type=application/json>)" ]
  end

  N -->|"Chunk 1: <html><head> + Early Head"| C
  N -->|"Chunk 2: Late Head + <body> + Body"| C
  N -->|"Chunk 3: Deferred Data JSON + </body></html>"| C

  C -->|"MutationObserver detects JSON
then inject into data store"| C
```

## 4. How it works — step by step

We’ll use one running example throughout.

💭 Assumption / hypothetical running example: A user opens `GET /rooms/123`. Rendering the page needs:
- Fast, static tags: CSS/JS/font links.
- Slow data: room details from an API/DB call that takes 400 ms.

### Step-by-step flow (Early Flush + Deferred Data)

1. **Request arrives** at the Node.js Express server.
2. **Middleware runs first** to decide redirects/errors *before any bytes are flushed*.
3. Server **writes** `<html><head>` and then renders **Early Head** (CSS/font/preload tags).
4. Browser begins **downloading CSS/JS** as soon as it parses those tags.
5. In parallel, the server starts **data fetching** for `/rooms/123`.
6. Once enough is known for visible content, server writes the **Body chunk** (including visible HTML, and script tags placed at the end of body chunk).
7. Server finishes the slow queries and writes the **Deferred Data chunk**: a `<script type="application/json">` element containing the fetched data.
8. Browser’s **MutationObserver** detects that JSON element, parses it, and injects it into the app’s data store.
9. App transitions from loading state to real content without requiring a separate client data fetch waterfall.

### What the browser “sees” over time (recreated from the blog)

```mermaid
sequenceDiagram
  participant U as User
  participant Br as Browser
  participant Lb as Load balancer
  participant S as Express SSR server

  U->>Br: Navigate to /rooms/123
  Br->>Lb: GET /rooms/123
  Lb->>S: Forward request

  Note over S: Decide redirects/errors in middleware
  S-->>Br: Chunk 1, <head> with CSS/font/preload
  Note over Br: Starts fetching CSS/JS immediately

  Note over S: Run API/DB queries in parallel
  S-->>Br: Chunk 2, body HTML + script tags
  Note over Br: Can paint visible HTML sooner

  S-->>Br: Chunk 3, Deferred Data JSON
  Note over Br: MutationObserver parses JSON and fills data store
```

### The waterfall before vs after (ASCII recreation)

📄 From the source: The blog shows waterfalls to illustrate sequential vs parallel.

**Before (buffered HTML, discovery delayed):**

```
Time --->
HTML:  [===========================]
CSS:                             [===========]
JS:                              [===========]
```

**After Early Flush (head arrives early, discovery earlier):**

```
Time --->
HTML:  [==chunk1==][====rest of HTML================]
CSS:        [===========]
JS:         [===========]
```

**Bad variant (SSR shell then client fetch waterfall):**

```
Time --->
SSR HTML: [================]
JS exec:                  [===]
Data fetch:                  [===========]
```

**Deferred Data (SSR and server data fetch overlap):**

```
Time --->
SSR HTML (shell/visible): [=========]
Server data fetch:        [===========]
Deferred JSON arrives:               [=]
```

## 5. Deep dive — internals

### Early Flush: splitting HTML into stitchable pieces

In simple terms: **send the beginning of `<head>` immediately**, then fill in data-dependent head/body later, even if it means temporarily “unclosed” HTML.

📄 From the source: Airbnb couldn’t generate partial/unclosed tags using standard React rendering for a single monolithic document component, so they split rendering into `Early Head`, `Late Head`, and `Body` components and wrote wrapper tags directly to the response stream.

A conceptual server-side pseudocode (illustrative):

```js
// 💭 Assumption / hypothetical pseudocode (not from Airbnb's repo)
app.get('/rooms/:id', async (req, res) => {
  // 0) must decide status/redirect before flushing
  // middleware runs before this handler in practice

  res.status(200)
  res.setHeader('Content-Type', 'text/html; charset=utf-8')

  // 1) open document and flush early head
  res.write('<html><head>')
  res.write(renderEarlyHead())
  res.flush?.() // depends on stack

  // 2) fetch data (slow)
  const dataPromise = fetchRoomData(req.params.id)

  // 3) late head once data is available
  const data = await dataPromise
  res.write(renderLateHead(data))

  // 4) open body + visible markup
  res.write('</head><body>')
  res.write(renderBodyShell())

  // 5) deferred data chunk at the end
  res.write(`<script type="application/json" id="deferred-data">${escapeJson(data)}</script>`)

  res.end('</body></html>')
})
```

Why “unclosed tags” are okay in streaming HTML:
- 🧠 Engineering knowledge: Browsers build the DOM incrementally and can tolerate receiving an opening `<head>` without its closing tag yet, because the stream continues.
- 🧠 Engineering knowledge: The HTML parser effectively treats the stream as “document is still coming,” so it can still discover resources as tags arrive.

### Choosing what goes into Early Head

In simple terms: Put things in the early chunk that are **fast to compute** and that **help the browser start critical downloads early**.

📄 From the source: Airbnb included tags for fonts, CSS, and JavaScript (and later, preload hints).

A worked example of early head content (simplified):

| Tag | Why it helps | Where it goes |
|---|---|---|
| `<link rel="stylesheet" href="app.css">` | Starts CSS fetch sooner, reducing FCP | Early chunk |
| `<link rel="preload" as="script" href="app.js">` | Starts JS download early even if script tag is later | Early chunk |
| `<meta charset="utf-8">` | Cheap static metadata | Early chunk |

### Deferred Data: streaming data without blocking rendering

In simple terms: Put the **data payload** at the end of the HTML as JSON, so you can render a shell immediately and fill in data when it arrives—without making the browser do another network request.

📄 From the source: Airbnb’s Deferred Data chunk is a `<script type="application/json"> ... </script>` element after visible content.

Recreated chunk structure (from the blog’s examples, normalized quotes/spacing):

```html
<!-- Early chunk -->
<html>
  <head>
    <link rel="preload" as="script" href="/static/app.js" />
    <link rel="stylesheet" href="/static/app.css" />
    <!-- lots of other <meta> and other tags -->

<!-- Body chunk -->
    <!-- <head> tags that depend on data go here -->
  </head>
  <body>
    <!-- visible body content here -->
    <script src="/static/app.js"></script>

<!-- Deferred Data chunk -->
    <script type="application/json" id="deferred-data">
      {"roomId":123, "title":"Sunny studio", "price":189}
    </script>
  </body>
</html>
```

Important nuance: The JSON element arrives **after** visible HTML so it does not block painting.

### MutationObserver: detecting when the data chunk arrives

In simple terms: The browser watches the DOM for the JSON `<script>` element to appear, then parses it and updates state.

📄 From the source: Airbnb used MutationObserver to detect the Deferred Data chunk and inject it into the app’s network data store.

An illustrative client-side snippet (hypothetical):

```js
// 💭 Assumption / hypothetical code
const observer = new MutationObserver(() => {
  const el = document.getElementById('deferred-data')
  if (!el) return
  observer.disconnect()
  const data = JSON.parse(el.textContent || '{}')
  networkStore.ingest(data) // make it look like a request completed
})
observer.observe(document.documentElement, { childList: true, subtree: true })
```

Why this avoids the SSR → client fetch waterfall:
- 🧠 Engineering knowledge: If the client fetch starts only after JS loads/executed, it’s inherently sequential.
- With Deferred Data, the server fetch runs during SSR, and the payload is delivered over the *same* response stream.

### Script placement and the `defer` tradeoff

In simple terms: When you move scripts later to avoid delaying rendering, you can reintroduce a download waterfall—so you pair it with `preload`.

📄 From the source: Airbnb moved script tags to the end of the Body chunk and removed `defer`. They added preload tags in the early chunk to start script downloading earlier.

A quick timing sketch:

| Strategy | JS download starts when | JS executes when | Typical risk |
|---|---|---|---|
| `<script defer src=...>` in head | early (discovered in head) | after HTML parse | can delay “data ready” if execution waits for parse |
| `<script src=...>` at end of body + preload | early (via preload) | near end of body | must ensure preload present, otherwise download starts late |

### Headers/status codes: moving decisions earlier

In simple terms: Anything that might change the status code or headers must happen **before** you stream the first bytes.

📄 From the source: Airbnb moved redirect and error logic out of the React app and into Express middleware before Early Flush.

A conceptual middleware flow:

```mermaid
flowchart LR
  R["Request"] --> A["Auth / routing middleware"]
  A -->|"redirect"| X["Send 302 + Location"]
  A -->|"error"| E["Send 4xx/5xx"]
  A -->|"ok"| S["Start streaming chunks"]
```

### Proxy buffering: making sure streaming reaches the browser

In simple terms: If your proxy buffers, the client doesn’t see “early” chunks early.

📄 From the source: Airbnb found nginx buffers by default and disabled buffering, observing negligible impact.

Practical checklist (general, not specific config):
- 🧠 Engineering knowledge: Confirm buffering is disabled (or sufficiently reduced) on reverse proxies and CDNs for routes using streaming.
- 🧠 Engineering knowledge: Measure **time to first byte** and **time to first chunk** at the client; don’t assume server writes imply client receives.

A tiny worked example (why buffering defeats Early Flush):

💭 Assumption / hypothetical: your SSR server writes an early `<head>` chunk of 4 KB immediately, then writes the rest of the page 200 ms later. If an intermediate proxy buffers until it has (say) 32 KB, the browser may not receive the early 4 KB at all until much later.

``
Time --->
Server writes:  [4KB early]...................[rest of HTML]
Proxy sends (buffering ON):  ..................[4KB early + rest]
Proxy sends (buffering OFF): [4KB early].......[rest of HTML]
``

What to validate in practice (client-side):

| Check | What you expect when streaming works | What you see when buffering is still on |
|---|---|---|
| Waterfall for HTML response | first bytes/chunks arrive early, then more later | one big delivery near the end |
| Time to first chunk | noticeably smaller than time to full response | close to time to full response |


### The ~200 ms delay: gzip + Nagle + Delayed ACK

In simple terms: Compression changed chunk sizes so they became “too small,” triggering TCP behaviors that delayed packet delivery.

📄 From the source: With gzip enabled, Airbnb saw ~200 ms delay for Early Flush; disabling gzip removed it. Root cause was Nagle’s algorithm + Delayed ACK, worsened by jumbo frames. Fix: disable Nagle in HAProxy.

A simplified packet-level intuition:

| Step | Without the issue | With Nagle + Delayed ACK (problematic small write) |
|---|---|---|
| Server writes | big enough chunk, packet sent immediately | very small chunk, TCP tries to coalesce |
| Receiver ACKs | promptly | ACK may be delayed briefly |
| Result | first bytes arrive quickly | extra latency (Airbnb saw ~200 ms) |

🧠 Engineering knowledge: Disabling Nagle is commonly `TCP_NODELAY` at some layer, which forces small packets to be sent immediately (trading throughput efficiency for latency).

## 6. Scaling & performance math

These numbers are illustrative to build intuition. Airbnb’s only reported number is the **~100 ms FCP reduction** from Early Flush.

### Why early `<head>` can shave ~100 ms off FCP

💭 Assumption / hypothetical:
- RTT (round-trip time) to user: 40 ms
- Download bandwidth: 10 Mbps ( 1.25 MB/s)
- Total HTML compressed size: 80 KB
- “Early Head” size: 6 KB
- CSS size: 40 KB

**Buffered case (resource discovery late):**
- Browser can’t start CSS until it receives enough HTML to parse `<link rel="stylesheet">`.
- If `<link>` is only encountered after, say, 60 KB of HTML, that’s about 60 KB / 1.25 MB/s  48 ms of transfer time, plus scheduling/RTT effects.

**Early Flush case:**
- Browser sees `<link>` after 6 KB: 6 KB / 1.25 MB/s  5 ms.
- Best-case overlap: CSS download starts ~40 ms earlier (or more, depending on where the `<link>` originally appeared), which can plausibly translate into ~100 ms FCP improvements in real pages where CSS is critical.

📄 From the source: Airbnb measured a flat ~100 ms FCP reduction across tested pages from Early Flush.

### 10× and 100× scale thinking

- **10× traffic:** streaming increases the number of concurrent open responses. Ensure load balancers, Node servers, and proxies handle many long-lived connections without running out of file descriptors or memory.
- **100× traffic:** you may need more aggressive connection management (timeouts, keepalive tuning) and careful capacity planning for proxies that previously relied on buffering to smooth bursts.

🧠 Engineering knowledge: Streaming often shifts pressure from “peak bandwidth bursts” to “more concurrent sockets,” which changes what becomes the bottleneck.

## 7. Design decisions & alternatives

### Why this design (Early Head + Deferred Data) is attractive

- **Works with an existing SSR app:** you can retrofit by splitting components and stitching tags.
- **Targets common waterfalls:** CSS/JS discovery and SSR→client fetch.
- **Keeps rendering unblocked:** visible HTML arrives before the big JSON payload.

### Alternatives (and when to use them)

| Approach | What it gives you | Pros | Cons | When to choose |
|---|---|---|---|---|
| Buffered SSR (baseline) | Simple SSR response | simplest ops | worst waterfalls | low complexity, low perf sensitivity |
| Early Flush only | earlier CSS/JS discovery | smaller change than full data streaming | still can be blank until body arrives | when CSS/JS waterfall is main issue |
| CSR + API calls | minimal server rendering | cheap server compute | slow first paint, SEO issues | highly interactive apps, less SEO |
| Framework-native streaming SSR (e.g., React 18/Next.js) | structured streaming primitives | less manual stitching | migration effort, constraints | greenfield or willing to migrate |
| HTTP/2 server push | push resources proactively | can eliminate discovery | complex, often discouraged now | rare cases, careful measurement |

📄 From the source: The blog highlights ecosystem movement toward streaming (GraphQL `@defer`/`@stream`, Next.js streaming SSR).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Redirect/error decided after Early Flush | Logs show “headers already sent” or incorrect status codes | Wrong status (e.g., 200 instead of 302), broken UX | Fallback to client redirect/error page | Move decisions to middleware before flush (Airbnb’s fix) |
| Proxy buffering still enabled | Client traces show chunks arrive together | No streaming benefit, worse TTFB | Disable buffering, bypass for streaming routes | Validate at client: first-chunk timing |
| gzip introduces tiny writes | Compare with/without gzip; packet traces | Extra latency (~200 ms in Airbnb’s case) | Tune TCP, disable Nagle where needed | Watch chunk sizes, tune proxy/socket options |
| Load balancer timeouts for long responses | 504s, resets, increased error rate | Partial pages | Retry, show error | Tune timeouts for streaming endpoints |
| Client MutationObserver never fires (element missing/id mismatch) | JS errors, missing hydration data | App stays in loading state | Fallback to client fetch | Contract tests for HTML shape, robust selectors |
| JSON payload too large | Increased HTML size, slower parse | Slower overall load | Split payload, compress, paginate | Keep deferred data minimal, stream multiple chunks |
| Backpressure on response stream | Node warnings, slow writes | Increased latency, memory growth | Pause/resume writes, drop noncritical chunks | Use proper streaming APIs, monitor memory |
| Caching/CDN interaction | Cache misses/hits differ by chunking | Unexpected cache bypass | Adjust caching strategy | Explicit cache headers, vary rules |
| HTML invalidity breaks some clients | Browser quirks, parsing errors | Broken layout | Serve buffered fallback | Test across browsers, keep structure predictable |

Operational metrics to watch:
- **FCP / LCP** (real-user monitoring)
- **Time to first byte / first chunk** (synthetic + RUM)
- **Chunk sizes and counts** (server logs)
- **Proxy buffering indicators** (client sees chunked arrival vs “all at once”)
- **Error rates for redirects/headers**

## 9. Critical evaluation

**Strengths**
- 📄 From the source: Measurable improvement (Early Flush: ~100 ms FCP reduction).
- Retrofit-friendly: split components + manual stitching is less invasive than rewriting.
- Addresses both resource discovery and data fetching overlap.

**Weaknesses / risks**
- Manual stitching creates correctness risk (invalid intermediate HTML, tricky edge cases).
- Operational complexity: proxies/TCP settings must be correct end-to-end.
- Observability is harder: you now care about “first chunk arrival,” not just “response finished.”

**Hidden assumptions**
- Users benefit when CSS/JS is on the critical path for FCP (often true, but not always).
- Deferred Data JSON is parseable and safe (requires careful escaping, size control).

**Improvements to consider (general)**
- Use framework-native streaming primitives if available to reduce manual HTML management.
- Add robust client fallbacks if Deferred Data is missing or malformed.
- Make chunk boundaries explicit and testable (contract tests for streaming HTML shape).

## 10. Interview angle (Staff / Principal)

### How to present this design

- Start with the symptom: **network waterfalls** and delayed resource discovery.
- Explain the mechanism: browsers parse incrementally, so streaming early `<head>` can start critical downloads sooner.
- Call out production constraints: **status/headers become fixed after flush**, **proxy buffering**, **TCP small-write latency**.
- Show measurement: Airbnb reported **~100 ms FCP improvement** with Early Flush.

### Follow-up questions (with model answers)

**Q1: Why not just put all tags at the top of `<head>` and keep buffering?**
<details><summary>Answer</summary>
Buffered responses still force you to wait for all server-side data before sending any HTML. Even if your `<head>` is at the top, the browser can’t see it until the server sends it. Streaming can send the top of `<head>` before slow backend work completes, reducing the waterfall.
</details>

**Q2: What breaks when you flush early?**
<details><summary>Answer</summary>
Once bytes are sent, you typically can’t change headers/status codes reliably. Any redirects, error status decisions, or certain header mutations must happen before the first flush. Airbnb moved redirect/error logic into Express middleware before Early Flush.
</details>

**Q3: How do you confirm streaming is actually happening?**
<details><summary>Answer</summary>
Measure at the client: time to first byte and time to first meaningful chunk, and verify in a network waterfall that the HTML response delivers data earlier (not all at once). Also check proxies/CDNs for buffering.
</details>

**Q4: Why can gzip make streaming slower?**
<details><summary>Answer</summary>
Compression can reduce write sizes so the server emits very small chunks. TCP optimizations (Nagle, Delayed ACK) may then delay sending/acknowledging small packets, adding latency. Airbnb observed ~200 ms delay and fixed it by disabling Nagle in HAProxy.
</details>

**Q5: Why embed Deferred Data in HTML instead of calling an API from the browser?**
<details><summary>Answer</summary>
If the browser must wait for SSR, then download/execute JS, and only then start an API call, that’s a sequential waterfall. Embedding server-fetched data late in the same HTML response overlaps data fetching with SSR and avoids the extra round trip.
</details>

**Q6: What’s the main scalability concern with streaming?**
<details><summary>Answer</summary>
Streaming can increase the duration a connection stays open and the number of concurrent open responses. This shifts bottlenecks toward sockets/file descriptors, proxy connection handling, and memory under backpressure.
</details>

### Common mistakes

- Flushing early and then trying to redirect later.
- Forgetting that nginx/CDNs buffer and defeat streaming.
- Sending tiny chunks without considering TCP behaviors.
- No client fallback if the Deferred Data element is missing.

## 11. Key insights & reusable patterns

- **Move decisions earlier:** anything that changes headers/status must be decided before streaming begins.
- **Stream what unlocks parallelism:** early `<head>` unlocks early fetches; deferred data unlocks overlap with rendering.
- **Measure from the browser:** the server “writing” doesn’t mean the user receives early chunks.
- **Beware the stack:** proxies, compression, and TCP can erase or reverse gains.

## 12. Common misconceptions

- “Streaming always helps.” It helps only if there’s meaningful work the client can start earlier (resource discovery, progressive rendering).
- “If I call `res.write`, the browser gets it immediately.” Proxies and buffering can delay delivery.
- “Compression is always good for latency.” Smaller writes can trigger TCP delays for streaming workloads.

## 13. Revision cheat sheet

- **Goal:** reduce waterfalls by making the browser discover critical resources sooner.
- **Early Flush:** stream `<head>` early (fonts/CSS/preload/meta), then late head/body after data.
- **Deferred Data:** stream JSON payload at end; use MutationObserver to ingest.
- **Hard constraint:** headers/status/redirects must be decided before first flush.
- **Ops gotchas:** nginx buffering, gzip chunk sizing, Nagle + Delayed ACK (~200 ms), LB timeouts.

## 14. Self-test questions

**1) What is a network waterfall, and why does HTML discovery matter?**
<details><summary>Answer</summary>
A network waterfall is a chain of sequential requests caused by dependencies. HTML must be downloaded and parsed before the browser learns about linked CSS/JS, so if discovery is late, downloads start late.
</details>

**2) Why does Early Flush reduce FCP in many SSR pages?**
<details><summary>Answer</summary>
It delivers the beginning of `<head>` earlier, letting the browser start downloading CSS/JS/fonts sooner. Since CSS is often critical for first paint, starting it earlier can reduce FCP.
</details>

**3) Why can’t you always stream meaningful content immediately?**
<details><summary>Answer</summary>
If all visible content depends on slow data, you may only be able to stream boilerplate (like the start of `<head>`). Streaming helps only when you can produce useful chunks independently.
</details>

**4) What operational setting can completely defeat streaming?**
<details><summary>Answer</summary>
Proxy buffering (e.g., nginx buffering upstream responses) can hold early chunks and forward them later, eliminating the “early” delivery.
</details>

**5) How does Deferred Data avoid the SSR→client fetch waterfall?**
<details><summary>Answer</summary>
The server fetches data while rendering, then streams the result as JSON in the same HTML response. The client just ingests it when it arrives, instead of starting a separate fetch only after JS executes.
</details>

**6) Why did Airbnb see a ~200 ms delay, and what fixed it?**
<details><summary>Answer</summary>
gzip made early writes small, triggering TCP latency from Nagle’s algorithm + Delayed ACK (more likely with jumbo frames). Disabling Nagle in HAProxy removed the delay.
</details>

**7) What must happen before you flush the first chunk?**
<details><summary>Answer</summary>
Any logic that may change headers or status codes (redirects, auth failures, errors) must run before the first flush.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title / premise | Use HTTP streaming to improve page performance and enable it on an existing codebase | 📰 intro, §§2–5 |
| Introduction: streaming analogy | Buffered “cup” vs streaming “spigot,” sequential vs parallel | 📰 intro |
| Definition of streaming | Break response into chunks; server and client work in parallel | 📰 intro; §4 |
| Why streaming is hard | Need independent chunks; can’t send anything if everything depends on slow query | 📰 intro; §2 |
| Universally applicable use case | Use streaming to reduce network waterfalls | 📰 intro; §2; §1 prerequisites |
| Waterfall visualization mention | Chrome network waterfall illustrates sequential cascade | 📰; §4 ASCII waterfall |
| Best practice without streaming | Put CSS/JS tags early in `<head>` to be discovered sooner | 📰; §5 “Choosing what goes into Early Head” |
| Streaming improvement | Send that part of `<head>` first to reduce delay further | 📰; §3–4 |
| Early Flush definition | Split response into two parts; flush early one | 📰 Early Flush; §5 Early Flush |
| Early chunk content | Fonts/CSS/JS tags included in early part at Airbnb | 📰; §5 “Choosing what goes into Early Head” |
| Late chunk content | Rest of page depends on API/DB data | 📰; §4 running example |
| Prior Airbnb architecture | Express-based Node.js server + React SSR; monolithic HTML component | 📰; §2 |
| Problem 1 | Partial/unclosed tags are invalid HTML; standard React render can’t produce it | 📰; §5 Early Flush |
| Problem 2 | Can’t render component until all data exists | 📰; §2; §5 |
| Solution components | Split into Early Head, Late Head, Body components | 📰; §5 |
| Stitching steps | Write `<html>`; render Early Head; wait; render Late Head; write `<body>`; render Body; close | 📰; §4 flow; §5 pseudocode |
| Data Streaming motivation | Early Flush still blank until body; want loading state | 📰 Data Streaming |
| Client fetch waterfall | SSR then JS triggers data request; slower total load in tests | 📰; §4 waterfall sketches |
| Parallel goal | Include data in HTML so SSR and data fetch happen in parallel | 📰; §4; §5 Deferred Data |
| Deferred Data chunk | Add third chunk after visible content with JSON | 📰; §5 Deferred Data |
| Client mechanism | Use MutationObserver to detect JSON element, parse, inject into store | 📰; §5 MutationObserver |
| `defer` warning | Reorder script tags: move to body end, remove `defer` | 📰 watch out for defer; §5 script placement |
| Preload workaround | Moving scripts later adds waterfall; add preload in early chunk | 📰; §5 script placement |
| Challenge: status/headers | Early flush prevents changing status/headers later | 📰 challenges; §1 headers; §5 headers/status |
| Airbnb fix: middleware | Move redirect/error logic to Express middleware before Early Flush | 📰; §5 headers/status |
| Challenge: buffering | nginx buffers by default; disable buffering; negligible resource impact | 📰; §1 proxy buffering; §5 proxy buffering |
| Challenge: response delays | ~200 ms delay disappears when gzip disabled | 📰; §5 ~200 ms delay |
| Root cause | Nagle + Delayed ACK interaction, worse with jumbo frames; gzip shrank writes | 📰; §1 TCP prerequisite; §5 ~200 ms delay |
| Fix | Disable Nagle in HAProxy | 📰; §5 ~200 ms delay; self-test Q6 |
| Conclusion: success | Streaming improved performance; feasible/robust retrofit | 📰 conclusion; §9 |
| Reported number | Early Flush reduced FCP by ~100 ms across pages (incl. homepage) | 📰; §6; TL;DR |
| Data streaming effect | Eliminated FCP costs of slow backend queries | 📰; TL;DR; §4 |
| Ecosystem trend | GraphQL `@defer`/`@stream` and Next.js streaming SSR | 📰; §7 |
| Acknowledgments | Names of contributors | References (below) |

## References

- 📄 From the source: Victor Lin, “Improving Performance with HTTP Streaming,” Airbnb Engineering, 2023-05-17. `https://medium.com/airbnb-engineering/improving-performance-with-http-streaming-ba9e72c66408`
- 📄 From the source: Acknowledgments section: Elliott Sprehn, Aditya Punjani, Jason Jian, Changgeng Li, Siyuan Zhou, Bruce Paul, Max Sadrieh, and others.
