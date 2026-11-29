# A Better Way to Upload Images (Squarespace) — Explained

> **Source:** [A Better Way to Upload Images](https://engineering.squarespace.com/blog/2022/a-better-way-to-upload-images) · Squarespace · Aug 10, 2022
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** Source was provided from a local cache file (`sources/cache/squarespace-image-uploads.md`). “Related posts” teasers at the end were ignored. Images were not captured, so diagrams below are reconstructed from the text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Squarespace noticed a real-world friction while watching users in live 1:1 research interviews: people often edit their Squarespace site on a desktop browser, but the photos they want to upload are on their phone. Users worked around this with third-party drive tools, cables, or emailing photos to themselves.

📄 From the source: Squarespace set out to create a “beautiful and frictionless” way to move photos **from phone → desktop browser editor → website**, using the **Squarespace Mobile App**, with **no third-party services** in the middle.

📄 From the source: They first tried a straightforward approach.

- 📄 From the source: **Attempt #1: “Mobile Image Uploader”** — add an image uploader in the mobile app so users can pick images from their phone camera roll and upload them into the Squarespace **Asset Library** (the user’s repository of uploaded images/videos/files hosted on Squarespace servers).
- 📄 From the source: After shipping it, engagement wasn’t as high as projected.
- 📄 From the source: Their hypothesis for why: too much friction in the end-to-end flow (open app → find uploader → later go back to the web → open the Image Library → locate the recently uploaded image).
- 📄 From the source: They still kept this feature because it becomes “an important piece of our final solution.”
- 📄 From the source: The key missing element: users wanted an immediate flow **at the moment** they are editing on desktop.

📄 From the source: Then they pivoted to a coordinated “handshake” between the desktop editor and the phone.

- 📄 From the source: **Attempt #2: “Web–Mobile Handshake”**
  1. While adding an image on the web editor, show “Upload Photos From Mobile”.
  2. If the app is installed, send a **push notification** prompting the user to select a photo to import.
  3. If the app is not installed, show steps to install it via a **QR code**.
  4. When upload finishes, the image automatically appears on the web.

📄 From the source: Because the approach was novel and required significant investment, Squarespace did **concept testing** first: a designer mocked up product flows, then showed them in live interviews to collect feedback. They got strong positive quotes like:

- 📄 From the source: “I think it was seamless - I think it was very cutting-edge.”
- 📄 From the source: “This is a feature that I NEED. You have exceeded my expectations”

📄 From the source: With concept confidence, they built a technical architecture with careful coordination across **desktop web**, **mobile apps (iOS + Android)**, and a server-side coordination component. They recap the user flow like this:

1. Desktop web editor shows “Upload From Mobile”.
2. That triggers a push notification to the mobile app asking the user to upload images from their camera roll.
3. After mobile uploads to the Asset Library, it sends back the **image reference** to the desktop editor.
4. Desktop editor uses that reference to apply the image.

📄 From the source: A key early design decision was choosing the communication channel between desktop and mobile.

📄 From the source: **WebSockets** were an “obvious first choice” because they’re full-duplex. But Squarespace decided against them for two main reasons:

- 📄 From the source: **Network routing + security/auth complexity** between a desktop browser client and a mobile app client.
- 📄 From the source: **Cost** of keeping long-lived connections alive “didn’t justify” the needs because the messages are “extremely light and highly sporadic.”

📄 From the source: Instead they chose **polling jobs**:

- 📄 From the source: The server maintains **long running job instances** with a few **state variables**.
- 📄 From the source: Clients communicate by **posting** and **fetching** state updates to that job.
- 📄 From the source: Why it fit them:
  - uses standard REST APIs (simpler, cheaper to implement in their infra)
  - only a few state changes (not constant chatter)
  - payloads are lightweight, so a temporary server cache is sufficient
  - polling intervals can be wide enough not to overwhelm client networks

📄 From the source: Then they describe the full end-to-end flow (“Steps for a successful image upload”), involving three main components:

- the Squarespace editor in a desktop browser
- the “image polling server” (the server implementing the polling job)
- the Squarespace iOS & Android apps

📄 From the source: **Desktop initiates**:

- In the image uploader UI, the user clicks a new button (“Upload from Device” / “Upload From Device” in the text).
- Behind the scenes, the browser asks the polling server to start a **unique job instance**.
- The polling server returns a **jobID** to the browser.
- At the same time, the polling server sends a push notification to the mobile app with **jobID** and **websiteID** as payload.
- Now both desktop and mobile use the jobID to communicate via REST polling.

📄 From the source: **Mobile acknowledges + fulfills**:

- User taps the push notification, launching the Squarespace mobile app into an uploader screen.
- The user picks a photo from the phone camera roll and uploads it to the Squarespace Asset Library (using the earlier “Mobile Image Uploader” feature).
- After upload, the Asset Library returns an **assetID** (the unique reference to the uploaded image).
- The mobile app posts an update to the polling job: jobID + assetID (i.e., “this job is fulfilled with assetID X”).

📄 From the source: **If the mobile app isn’t installed** (or if the user doesn’t get a push notification, e.g., notifications disabled), Squarespace added a troubleshooting menu. One feature in that menu is a **unified QR code**:

- 📄 From the source: It can detect iOS vs Android and route to the correct app store download page, or open the app if already installed.

📄 From the source: **Browser finishes**:

- The desktop browser is polling the polling server using jobID.
- Once the polling job receives the uploaded image’s assetID, it returns it on the next poll.
- The browser then uses assetID to fetch the image from the **CDN** and applies it to the site.

📄 From the source: Finally, Squarespace calls out the organizational side:

- coordinating iOS, Android, web, and server teams
- prioritizing ruthlessly to avoid scope creep and ship an MVP
- listening to user feedback during planning and after launch

📄 From the source: **Launch**: the feature is rolled out to all users and is available by adding an Image Block to your website.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Asset Library | Squarespace’s hosted repository for user-uploaded assets (images, videos, files). In this design, mobile uploads to the Asset Library and returns an `assetID`. |
| Asset (image asset) | A stored image object managed by Squarespace, referenced by an `assetID`. |
| `assetID` | Unique identifier returned after an image upload; used by the browser to retrieve the image (via CDN) and place it on the page. |
| Squarespace editor (desktop web) | The in-browser website builder UI where the user adds/edits content, including inserting an image block. |
| Image Block | A website element users add to show an image; the feature is accessible when adding an Image Block. |
| Squarespace Mobile App | The iOS/Android app acting as a “companion tool” to the desktop editor, used to select images from the phone and upload them. |
| Camera Roll | The phone’s local photo library selection UI that the mobile app uses as an image source. |
| Web–mobile handshake | The coordinated flow where desktop triggers a push to mobile, mobile fulfills by uploading, and desktop learns the result via the polling job. |
| Push notification | A message delivered to the phone OS (iOS/Android) that can launch the app into the correct flow when tapped. |
| APNs | Apple Push Notification service, the delivery system for iOS push notifications (supporting term). |
| FCM | Firebase Cloud Messaging, commonly used for Android push delivery (supporting term). |
| Polling job | A server-side long-running job instance holding minimal state, updated via REST `POST` and read via REST `GET` polling by clients. |
| Image polling server / service | Squarespace’s server component that creates and tracks polling jobs, sends push notifications, and returns job state to polling clients. |
| Long-running job instance | A job object with a lifecycle (created → pending → fulfilled/failed/expired) that persists long enough for web + mobile to coordinate. |
| Job state variables | The minimal state stored for each job (e.g., `status`, `assetID`, timestamps, error codes). |
| `jobID` | Unique identifier for a polling job instance; shared with browser and mobile and used to fetch/update job state. |
| `websiteID` | Identifier for which Squarespace site/workspace the upload is intended for; included in the push payload per the blog. |
| Polling interval | How frequently the browser calls the polling server to check job state. The blog notes intervals were “wide enough” to be safe. |
| REST API | The HTTP-based endpoints used by web/mobile to create jobs, update job state, and poll for job completion. |
| WebSocket | A full-duplex long-lived connection approach they considered but rejected due to complexity/cost for sporadic messages. |
| Full-duplex | Two-way communication where both endpoints can send messages at any time (supporting term). |
| Authentication | Proving the caller is a legitimate Squarespace user/app/browser; mentioned as a challenge for WebSockets in their environment. |
| Authorization | Verifying that a caller can operate on a given `websiteID` and job. Crucial because `jobID` is a capability. |
| Capability (capability URL/ID) | Treating a hard-to-guess identifier like `jobID` as a “key” to access a resource; requires careful protection and TTL. |
| Temporary server cache | Short-lived storage (e.g., Redis-like) that holds job state, sufficient because payloads are small and transient (as per the blog). |
| TTL (time-to-live) | A job expiration time after which the polling server deletes the job state to bound cost and risk (engineering knowledge). |
| CDN | Content Delivery Network serving uploaded images for fast retrieval by the browser using the `assetID`. |
| QR code | A scannable code shown on desktop that routes to the correct app store/open-app flow for iOS/Android (“unified QR code”). |
| Deep link / universal link | A URL mechanism that opens the installed app to a specific screen; likely used by the unified QR code routing (engineering knowledge). |
| Idempotency | Designing endpoints so retries don’t create duplicate jobs/uploads, important because mobile/web networks are unreliable (engineering knowledge). |
| Backoff | Increasing delay between polls/retries to reduce load during slow or failed flows (engineering knowledge). |
| Scope creep | Uncontrolled growth in features/requirements; Squarespace avoided it to ship an MVP. |
| Concept testing | User research method where a mock flow is tested with users to validate desirability before building. |

## TL;DR (5 bullets max)

- **User problem**: desktop editing + phone photos forced clunky workarounds; users wanted “right now” importing from phone into the editor.  
- **Key idea**: a **web–mobile handshake** where desktop triggers a push notification, mobile uploads, and desktop learns the resulting `assetID`.  
- **Core system**: an **image polling server** hosting **polling jobs** identified by `jobID`, updated by mobile and polled by the browser via REST.  
- **Why polling, not WebSockets**: messages are **sporadic + lightweight**, and WebSockets added **routing/security/auth complexity** plus **keep-alive cost**.  
- **Product resilience**: troubleshooting flow with a **unified QR code** when the app isn’t installed or pushes don’t arrive.  

## 1. Prerequisites — concepts you need first

### Push notifications as a “wake up and deep link” mechanism

**What it is:** A push notification is an OS-delivered message that can alert the user and (when tapped) open your app into a specific workflow.  
**Why it matters here:** The desktop browser can’t directly read the phone’s photo library. Push is how the system “reaches” the phone at the exact moment the user needs it.  
**How it works (tiny example):** The server sends payload `{ jobID: "J123", websiteID: "W9" }` through APNs/FCM. The app receives it and navigates to an uploader screen pre-bound to `jobID=J123`.

### WebSockets vs polling for sporadic coordination

**What it is:** WebSockets keep a long-lived connection for real-time bidirectional messages; polling repeatedly asks the server “any update yet?” via HTTP.  
**Why it matters here:** The blog’s flow needs only a few state transitions (request created → fulfilled), not continuous streaming.  
**How it works (tiny example):** Browser polls `GET /jobs/J123` every 5s until it sees `{ status: "FULFILLED", assetID: "A77" }`. This avoids holding a connection open the whole time.

### Long-running job state machines (and why caches work)

**What it is:** A job is a small state machine stored server-side so multiple clients can coordinate without talking directly.  
**Why it matters here:** The desktop and mobile don’t need direct routing to each other. They both talk to the polling server using the same `jobID`.  
**How it works (tiny example):** The job starts as `PENDING`. Mobile sets it to `FULFILLED(assetID=A77)`. Browser reads that and finishes.

### Capability security: `jobID` is a secret you must defend

**What it is:** If knowing an ID grants access, the ID behaves like a password (a “capability”).  
**Why it matters here:** If an attacker can guess or steal a `jobID`, they might learn another user’s upload outcome or inject an `assetID`.  
**How it works (tiny example):** Use long random `jobID`s (e.g., 128-bit), bind them to a user + `websiteID`, enforce auth on every `GET/POST`, and set a short TTL (e.g., 10 minutes).

### `assetID` + CDN retrieval as a two-step “upload then use” pattern

**What it is:** Upload returns a stable reference (`assetID`), and content is later fetched from a CDN using that reference.  
**Why it matters here:** The browser doesn’t receive raw image bytes from mobile; it receives a reference and fetches the image efficiently via the CDN.  
**How it works (tiny example):** Mobile uploads bytes → Asset Library returns `assetID=A77` → Browser requests `https://cdn/.../A77` and places it in the editor.

## 2. The problem

- **Context (user workflow):** Users often edit their Squarespace site on desktop but capture photos on mobile. Moving photos to desktop first introduces friction and time. (📄 From the source)
- **Requirements (functional):**
  - initiate from the desktop editor at the point of need (📄)
  - select from phone camera roll (📄)
  - upload to Squarespace-hosted Asset Library (📄)
  - automatically make the image appear in the desktop editor once uploaded (📄)
  - handle “app not installed” and “no notification” scenarios (📄)
  - avoid third-party services in the middle (📄)
- **Requirements (non-functional):**
  - secure/authenticated coordination between web and mobile (📄 mentions security/auth concerns)
  - low operational cost for sporadic traffic (📄)
  - work across iOS, Android, web, and server components (📄)
- **Previous approach and why it broke:** Attempt #1 required users to do too many steps and context switches (open mobile app, then later find the image in the web library). Engagement didn’t hit projections. (📄)
- **Why the new design is needed:** The user wants a just-in-time experience while editing on desktop, which requires a cross-device handshake and coordination layer. (📄)

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Desktop["Desktop browser"]
    Editor["Squarespace editor\n(image picker UI)"]
  end

  subgraph Server["Squarespace backend"]
    Poll["Image polling server\n(job state in temporary cache)"]
    Push["Push notification gateway\n(APNs, FCM)"]
    Asset["Asset Library\n(image storage + metadata)"]
    CDN["CDN\n(image delivery)"]
  end

  subgraph Mobile["User phone"]
    App["Squarespace Mobile App\n(image uploader)"]
    Photos["Camera Roll\n(photo library)"]
  end

  Editor -->|"1) Create job"| Poll
  Poll -->|"2) jobID"| Editor
  Poll -->|"3) send push\n(jobID, websiteID)"| Push
  Push -->|"4) notify"| App
  App -->|"5) user picks"| Photos
  App -->|"6) upload bytes"| Asset
  Asset -->|"7) assetID"| App
  App -->|"8) POST job update\n(assetID)"| Poll
  Editor -->|"9) poll job state"| Poll
  Poll -->|"10) assetID"| Editor
  Editor -->|"11) fetch image"| CDN
  CDN -->|"12) image bytes"| Editor
```

One server component (the polling server) acts as a rendezvous point. Desktop creates a job and polls it. Mobile receives a push containing the job’s ID, uploads the photo, then updates the job with the resulting `assetID`. The desktop then uses that `assetID` to fetch the image from the CDN and apply it.

## 4. How it works — step by step

### Running example

💭 Assumption / hypothetical: You’re editing website `websiteID=W9`. You want to insert a photo called `beach.jpg` stored on your phone. The system creates `jobID=J123` and the Asset Library returns `assetID=A77`.

### Numbered end-to-end flow

1. **User clicks “Upload From Mobile”** in the desktop editor’s image picker UI. (📄 From the source)
2. **Browser calls polling server to create a job.** (📄)
3. **Polling server stores job state** (initially pending) in a temporary cache and returns `jobID=J123` to the browser. (📄 says temporary cache is enough)
4. **Polling server sends push notification** to the user’s phone with payload including `jobID=J123` and `websiteID=W9`. (📄)
5. **User taps push notification**, opening the mobile app into the image uploader bound to this job. (📄)
6. **User selects `beach.jpg`** from Camera Roll and confirms upload. (📄)
7. **Mobile uploads image to Asset Library**, receives `assetID=A77`. (📄)
8. **Mobile updates the polling job**: `POST /jobs/J123/update` with `assetID=A77`. (📄 says it posts jobID + assetID)
9. **Browser polls**: `GET /jobs/J123` every few seconds. (📄)
10. **Polling server returns fulfilled state** with `assetID=A77` on the next poll after the mobile update. (📄)
11. **Browser fetches from CDN** using `assetID=A77`, then applies the image to the page. (📄)

### Sequence diagram

```mermaid
sequenceDiagram
  participant B as Browser editor
  participant P as Polling server
  participant N as Push gateway
  participant M as Mobile app
  participant L as Asset Library
  participant C as CDN

  B->>P: CreateJob(websiteID=W9)
  P->>B: jobID=J123
  P->>N: SendPush(jobID=J123, websiteID=W9)
  N->>M: Push delivered
  M->>L: UploadImage(bytes)
  L->>M: assetID=A77
  M->>P: UpdateJob(jobID=J123, assetID=A77)
  loop Poll until fulfilled
    B->>P: GetJob(jobID=J123)
    P->>B: status=PENDING or FULFILLED(assetID)
  end
  B->>C: FetchImage(assetID=A77)
  C->>B: image bytes
```

## 5. Deep dive — internals

### The polling job as the system’s “meeting point”

In simple terms: the polling job is a tiny shared mailbox. Desktop writes “I need an upload,” mobile writes “here is the result,” and desktop reads until it sees the result.

#### A concrete job state model (reconstructed)

📄 From the source: “server maintains long running job instances with some state variables” and clients post/fetch updates.

💭 Assumption / hypothetical: a minimal job record could look like:

| Field | Type | Example | Why it exists |
|---|---|---|---|
| `jobID` | string | `J123` | join key for both clients |
| `websiteID` | string | `W9` | bind job to a site context |
| `requesterUserID` | string | `U5` | authorization checks |
| `status` | enum | `PENDING` | drives client behavior |
| `assetID` | string? | `A77` | set when fulfilled |
| `createdAt` | timestamp | `...` | TTL and audit |
| `expiresAt` | timestamp | `...` | automatic cleanup |
| `errorCode` | string? | `PUSH_DISABLED` | troubleshooting UX |

#### A simple state machine

```mermaid
flowchart TD
  New["CREATED\n(job stored, push sent)"] --> Pending["PENDING\n(waiting for mobile)"]
  Pending --> Fulfilled["FULFILLED\n(assetID set)"]
  Pending --> Failed["FAILED\n(errorCode set)"]
  Pending --> Expired["EXPIRED\nTTL elapsed)"]
  Fulfilled --> Expired
  Failed --> Expired
```

🧠 Engineering knowledge: The TTL is what makes “temporary cache is enough” true. If jobs always expire (and clients stop polling after a time budget), you can store job state in cache instead of a durable database.

### Desktop editor: initiating and polling without melting the server

In simple terms: the browser starts a job, then periodically asks the server “done yet?” until it gets an `assetID`.

#### Likely REST endpoints (example)

💭 Assumption / hypothetical:

```json
POST /image-import/jobs
{
  "websiteID": "W9",
  "clientRequestID": "uuid-1",
  "imageSlot": { "blockID": "B42" }
}
```

Returns:

```json
{
  "jobID": "J123",
  "expiresAt": "2026-11-29T09:10:00Z"
}
```

Poll:

```json
GET /image-import/jobs/J123
{
  "status": "PENDING"
}
```

Then eventually:

```json
GET /image-import/jobs/J123
{
  "status": "FULFILLED",
  "assetID": "A77"
}
```

🧠 Engineering knowledge: The `clientRequestID` enables idempotency for job creation. If the browser retries the `POST` (tab reload, network hiccup), the server can return the same `jobID` instead of creating duplicates.

#### Polling strategy: make it robust and cheap

🧠 Engineering knowledge: A safe polling strategy typically uses:

- **Backoff**: start at 1–2s for the first few polls (fast success), then back off to 5–10s (cost control).
- **Deadline**: stop polling after, say, 2–5 minutes and prompt the user with troubleshooting.
- **Jitter**: randomize intervals slightly so many clients don’t align and spike traffic.

This matches the blog’s constraint: “required polling intervals were wide enough that it wouldn’t overwhelm the client's network.” (📄)

### Push notification payload and delivery constraints

In simple terms: the polling server can’t guarantee when (or whether) the phone sees the push, so it must design for “push is best-effort.”

📄 From the source: the polling server sends push with `jobID` and `websiteID`.

#### Payload example

💭 Assumption / hypothetical:

```json
{
  "type": "IMAGE_IMPORT_REQUEST",
  "jobID": "J123",
  "websiteID": "W9"
}
```

🧠 Engineering knowledge: Push delivery is not guaranteed:

- device may be offline
- OS may throttle background delivery
- user may disable notifications

So the design needs fallback UX (which Squarespace added) and job TTLs so you don’t keep waiting forever.

### Mobile app flow: reuse the “Mobile Image Uploader” as a building block

In simple terms: the mobile app already knows how to upload an image to the Asset Library; the handshake feature just launches that uploader at the right time and connects it to a `jobID`.

📄 From the source: Attempt #1 became a “very important piece of the puzzle.”

#### Why reusing Attempt #1 matters technically

🧠 Engineering knowledge: Reuse gives you:

- a known-good upload path (permissions, photo picker integration, upload progress UI)
- a stable backend API to store images (Asset Library)
- predictable output (`assetID`) that web can consume

This reduces the number of new failure modes introduced by the handshake feature.

#### The mobile “job update” call

📄 From the source: “The Mobile App posts a jobID and assetID to the Image Polling Service.”

💭 Assumption / hypothetical:

```json
POST /image-import/jobs/J123/update
{
  "assetID": "A77",
  "websiteID": "W9",
  "clientRequestID": "uuid-2"
}
```

🧠 Engineering knowledge: This endpoint should be idempotent too: if the app retries, it should not flip the job into inconsistent states. A simple rule is: once `FULFILLED`, additional updates return the same state.

### Asset Library and CDN: reference-based handoff

In simple terms: only the mobile app uploads bytes. Everyone else passes around the reference (`assetID`) and fetches the image via the CDN.

📄 From the source: after upload, Asset Library returns `assetID`, and browser uses it to fetch from CDN.

#### Why this is a good split

🧠 Engineering knowledge:

- The browser shouldn’t need a direct upload path from the phone.
- CDNs are optimized for many reads; the browser can display the image quickly and consistently.
- `assetID` also decouples “upload completes” from “image becomes visible everywhere,” which helps with caching and replication.

#### Worked example: “bytes once, reference everywhere”

💭 Assumption / hypothetical:

| Step | Caller → Callee | Data sent | Data returned |
|---|---|---|---|
| 1 | Mobile app → Asset Library | raw image bytes for `beach.jpg` | `assetID=A77` |
| 2 | Mobile app → Polling server | `jobID=J123`, `assetID=A77` | `200 OK` |
| 3 | Browser → Polling server | `GET jobID=J123` | `status=FULFILLED`, `assetID=A77` |
| 4 | Browser → CDN | `GET /assets/A77` | image bytes + cache headers |

This “upload once, reference many times” shape is what makes it feasible to keep the polling job payload extremely light (just identifiers), matching the blog’s “light and highly sporadic” communication. (📄)

### “App not installed” and “no push received”: unified QR code troubleshooting

In simple terms: when the push path fails, the web UI teaches the user how to get the app and resume the flow.

📄 From the source: they added a troubleshooting menu and a unified QR code that routes based on platform (iOS/Android), and can open the app if already installed.

#### A reconstructed QR routing design

💭 Assumption / hypothetical: the QR code encodes a single URL like:

`https://sqsp.app.link/install-or-open?jobID=J123&websiteID=W9`

Then:

- if app installed → open deep link, navigate to uploader for `jobID=J123`
- else → route to correct app store page

🧠 Engineering knowledge: This is commonly implemented with “universal links” on iOS and “app links” on Android, backed by a redirect service that can detect the platform and choose the correct destination.

#### Routing logic sketch (what the unified QR code “does”)

```mermaid
flowchart TD
  Scan["User scans QR code\non desktop screen"] --> Link["Open link\ninstall-or-open?jobID=J123"]
  Link --> Detect{"Detect platform\nand app installed"}
  Detect -->|"iOS + installed"| OpenIOS["Open iOS app\nto uploader screen"]
  Detect -->|"Android + installed"| OpenAndroid["Open Android app\nto uploader screen"]
  Detect -->|"iOS + not installed"| StoreIOS["Open iOS App Store\nSquarespace app page"]
  Detect -->|"Android + not installed"| StoreAndroid["Open Play Store\nSquarespace app page"]
```

📄 From the source: Squarespace explicitly calls this out as “unified” because it works across iOS and Android and can also open the app if already installed.

### Why WebSockets were rejected (and how to reason about it)

In simple terms: WebSockets shine when you have frequent messages, but for a handful of state transitions they can be more expensive and harder to secure than REST polling.

📄 From the source: the two issues were (1) routing/security/auth complexity and (2) keep-alive cost not justified.

#### What “routing/security/auth complexity” usually means

🧠 Engineering knowledge: For web ↔ mobile WebSockets, you typically must solve:

- connection authentication (tokens refresh, session binding)
- keeping connections alive through NATs and mobile networks
- server-side fanout/routing to the correct device/tab
- handling reconnects without losing “messages” (delivery semantics)

Polling sidesteps much of this by centralizing state in a job record retrievable by standard authenticated HTTP calls.

#### Comparison table: where complexity shows up

| Dimension | WebSockets | Polling jobs (chosen) |
|---|---|---|
| “Where is state?” | Often split across connected sockets + in-memory routing tables | Centralized in a job record (`jobID` → state variables) |
| Reconnect semantics | Must handle resubscribe, missed messages, ordering | Retry is just another `GET jobID` |
| AuthZ surface | Long-lived sessions, token refresh on connection | Per-request auth checks (`GET/POST`) |
| Baseline cost | Keep-alives + per-connection memory even when idle (📄) | Cost only when polling; bounded by backoff + TTL |

This is the blog’s core reasoning: when updates are “extremely light and highly sporadic,” the operational and security overhead of WebSockets tends not to pay off. (📄)

## 6. Scaling & performance math

💭 Assumption / hypothetical: consider peak concurrent desktop editors using this feature = 50,000 globally. Average job lifetime while user selects and uploads = 60 seconds. Browser polls every 5 seconds.

### Polling server request load

- Polls per job per minute: \(60 / 5 = 12\) polls
- Total polling QPS during peak: \(50{,}000 \times 12 / 60 \approx 10{,}000\) requests/second

This is high but tractable for stateless HTTP + cache reads if:

- responses are tiny (status + maybe assetID)
- cache lookup is O(1)
- polling endpoints are protected with rate limiting and backoff

🧠 Engineering knowledge: In practice you’d likely reduce this with adaptive polling (fast at first, slower later) and stop polling early when the tab is inactive.

### Why WebSockets could be more expensive here

💭 Assumption / hypothetical: each concurrent WebSocket connection costs ~50 KB of memory on the server (buffers, TLS state, bookkeeping). With 50,000 connections:

- memory = \(50{,}000 \times 50 \text{ KB} = 2.5 \text{ GB}\) of RAM just for connection overhead (not counting application state).

Even if the per-connection footprint differs, the key point matches the blog: you pay a baseline cost continuously even when messages are rare.

### The real bottleneck: coordination under failure

The core performance risk is not CPU, it’s **tail latency and retries**:

- push not delivered quickly → browser polls longer → more load
- mobile upload slow → job stays pending longer → more load

Mitigations (engineering knowledge):

- enforce job TTL and max polls per job
- shift to “long polling” (server holds request until state changes) to reduce total requests while keeping responsiveness
- use exponential backoff + jitter

### What changes at 10x and 100x

If peak jobs become 500k (10x) or 5M (100x):

- naive polling QPS scales linearly (100k QPS or 1M QPS), which becomes expensive
- long polling or push-to-web (SSE) from the polling server becomes more attractive
- you may need sharded caches and strict per-user limits to avoid hotspots

## 7. Design decisions & alternatives

### Communication channel options

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| WebSockets | Real-time bidirectional, fewer round trips once connected | Complex routing/auth, reconnect semantics, keep-alive cost (📄) | High-frequency interactions, chatty coordination, streaming updates |
| Simple polling (chosen) | Simple REST, fits existing infra (📄), easy auth per request | More HTTP requests, slower “instant” updates | Few state transitions, lightweight payloads, tolerance for seconds-level latency |
| Long polling | Fewer requests than polling, still REST-like | Holds connections per pending request | When you want responsiveness but must bound request rate |
| Server-Sent Events (SSE) | One-way server→browser push, simpler than WebSockets | Still needs long-lived connections, browser-only | When mobile updates are rare but browser wants instant completion |

### Where to store job state

| Storage | Pros | Cons | Fit here |
|---|---|---|---|
| Temporary cache (chosen, implied) | Fast, cheap, TTL-friendly (📄) | Not durable across cache loss | Works if jobs are short-lived and failure falls back to retry UX |
| Durable DB | Survives restarts, easier audit | Higher latency/cost, schema/migrations | Choose if jobs last long or must never be lost |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Push not delivered (offline, OS throttle) | Job stays `PENDING`, browser polls until timeout | User waits, may abandon | Show troubleshooting menu and QR flow (📄) | Encourage notification permissions, show fallback early |
| Notifications disabled | Same as above, plus app never opens on tap | Flow stalls | Offer QR/open-app instructions (📄) | Detect permission status in app and educate user |
| App not installed | User can’t fulfill on phone | Flow stalls | Unified QR code routes to app store or opens app (📄) | Show install CTA before starting job if detectable |
| JobID leaked or guessed | Unauthorized access or injection | Security incident | Revoke/expire jobs, monitor anomalies | Strong random IDs, bind to user+website, auth on every call, TTL |
| Mobile upload fails mid-way | Asset Library never returns `assetID` | Job remains pending | Mobile shows error + retry; browser keeps polling then times out | Resumable upload, clear error propagation to job |
| Duplicate updates (retry) | Same `UpdateJob` received multiple times | Potential inconsistent state | Make update idempotent | Use `clientRequestID`, write-once semantics for `assetID` |
| Cache eviction / restart | Job disappears before completion | Browser polls get “not found” | Browser asks to retry, create new job | TTL sizing, avoid eviction, optionally fallback to DB for active jobs |
| Polling overload | Elevated latency / 5xx on polling server | Users see delays | Backoff, rate limit, autoscale | Adaptive polling, long polling, per-user caps |

## 9. Critical evaluation

- **Strengths:**  
  - 📄 From the source: aligns with real observed user pain, validated via concept testing.  
  - Clear separation of responsibilities: mobile handles bytes, desktop handles editing, server coordinates.  
  - Polling jobs keep state small and transient, reducing storage complexity.

- **Weaknesses / hidden assumptions:**  
  - Assumes push delivery and user action happen quickly enough that polling stays cheap.  
  - The blog implies temporary cache is sufficient, which assumes job loss is acceptable UX-wise.  
  - Security depends heavily on correct auth checks and job binding, because `jobID` is powerful.

- **Improvements (engineering knowledge):**
  - Use long polling to reduce request volume while keeping responsiveness.  
  - Add an explicit `CANCELLED` state when the user dismisses the flow.  
  - Emit structured metrics per state transition to tune TTLs/poll intervals and spot regressions.

## 10. Interview angle (Staff / Principal)

### How to present this design

Frame it as: **cross-device just-in-time upload** with **server-coordinated rendezvous**.

- Start with the user journey and why attempt #1 was insufficient (friction and timing).
- Explain the handshake and why a coordination layer is necessary.
- Justify polling jobs over WebSockets with cost + complexity + message sparsity.
- Call out security (capability IDs), idempotency, TTLs, and failure UX.

### Follow-up questions (with model answers)

**Q1: Why not have mobile call the browser directly?**  
Answer: Direct addressing is hard across NATs, mobile networks, and multi-tab browser contexts. A server-held job record provides a stable rendezvous point with standard auth and retries.

**Q2: How do you prevent one user from completing another user’s job?**  
Answer: Treat `jobID` as a capability but don’t rely on secrecy alone. Bind the job to `(userID, websiteID)`, require authenticated requests, and validate that the caller is authorized for that website and job before allowing updates/reads.

**Q3: What happens if the polling server restarts and loses the cache?**  
Answer: The job may vanish. The browser should handle “job not found” by prompting the user to retry, and the mobile should be able to restart the upload flow. If loss is unacceptable, persist active jobs in a durable store.

**Q4: How do you pick polling intervals and TTLs?**  
Answer: Start with product constraints (typical time to open app + select photo + upload), then instrument distribution percentiles and set TTL to cover, say, p99 plus buffer. Use backoff so polling rate is highest early and decreases over time.

**Q5: How do you avoid duplicated uploads when the user taps twice or retries?**  
Answer: Make job creation idempotent via `clientRequestID`, and keep job update idempotent (write-once `assetID`). On the Asset Library side, use upload session IDs so retries resume rather than duplicate.

**Q6: If usage grows 100x, what changes first?**  
Answer: Replace naive polling with long polling or SSE, aggressively back off, and shard the job store. The bottleneck becomes the volume of polling requests and long-lived pending jobs.

### Common mistakes

- Overfocusing on “real-time” and choosing WebSockets without justifying message frequency.  
- Forgetting that `jobID` is a security boundary.  
- Not planning for push delivery failures and leaving users stuck.  
- Missing idempotency, causing duplicate jobs and confusing UI outcomes.

## 11. Key insights & reusable patterns

- **Rendezvous via a job record**: when two clients can’t reach each other reliably, let them meet through shared server state.  
- **Build blocks first, then orchestrate**: attempt #1 wasn’t the final UX, but it became the upload primitive used by the orchestration.  
- **Choose comms to match message frequency**: sporadic state changes usually don’t justify long-lived bidirectional channels.  
- **Product fallback is part of reliability**: troubleshooting menus and QR install flows are reliability features, not “nice-to-haves.”

## 12. Common misconceptions

- **“Polling is always bad.”** Polling is costly when frequent and unbounded, but for low-frequency, short-lived state changes it can be a pragmatic choice—especially with backoff and TTLs.  
- **“Push notifications are reliable delivery.”** Push is best-effort; you must design for delays and misses.  
- **“A random ID is enough security.”** Randomness helps, but you still need authentication/authorization and tight TTLs.

## 13. Revision cheat sheet

- **Problem:** Desktop editor needs phone photos immediately.  
- **Primitive:** Mobile app can upload to Asset Library and get `assetID`.  
- **Orchestration:** Desktop creates a job, server pushes `jobID` to mobile, mobile uploads + posts `assetID`, desktop polls and then fetches image via CDN.  
- **Key choices:** Polling jobs over WebSockets due to sporadic payloads and reduced routing/auth complexity.  
- **Reliability:** TTLs, idempotency, backoff, troubleshooting + unified QR code.

## 14. Self-test questions

1. Why does this design need a server-side polling job instead of web and mobile talking directly?
<details><summary>Answer</summary>The polling job provides a stable rendezvous point reachable via authenticated HTTP from both clients, avoiding direct routing challenges between browser and phone across NATs, reconnects, and device addressing.</details>

2. In the blog’s flow, what are the only two “values” the browser really needs back to finish the upload?
<details><summary>Answer</summary>The `jobID` (to know what to poll) and then the `assetID` (to fetch the image from the CDN and apply it).</details>

3. What two reasons does Squarespace give for not using WebSockets?
<details><summary>Answer</summary>WebSockets added routing/security/authentication complexity, and the cost of keeping long-lived connections alive wasn’t justified because the messages are light and sporadic.</details>

4. Why is a temporary cache a reasonable storage choice for job state?
<details><summary>Answer</summary>Because job state is small and short-lived. With TTLs and bounded polling, losing a job can be handled via retry UX, so durable storage isn’t strictly required.</details>

5. Give one concrete way to make `CreateJob` and `UpdateJob` idempotent.
<details><summary>Answer</summary>Use a `clientRequestID` so a retried `CreateJob` returns the same `jobID`, and make `UpdateJob` write-once for `assetID` so duplicate updates return the existing fulfilled state.</details>

6. What is the main load driver for the polling server, and what mitigations help?
<details><summary>Answer</summary>The number of polling requests while jobs remain pending. Mitigations include backoff and jitter, deadlines, long polling, and strong TTLs to bound job lifetimes.</details>

7. How does the unified QR code improve reliability?
<details><summary>Answer</summary>It provides a deterministic fallback when push delivery fails or the app isn’t installed by routing users to install/open the correct app and continue the flow.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro scenario | Desktop editing but photos on phone leads to awkward transfers | 📰 plain English; §2 The problem |
| User research insight | Pain discovered via live 1:1 interviews and regular customer conversations | 📰 plain English |
| Quote about workaround | Photographer messages photos then sync to desktop | 📰 plain English |
| Goal statement | Directly access phone photo library from desktop editor, using mobile app, no third-party services | 📰 plain English; §2 |
| Attempt #1 heading | “Mobile Image Uploader” idea | 📰 plain English |
| Asset Library definition | Repository of uploaded images/videos/files on Squarespace servers | 📰 plain English; Keywords (`Asset Library`) |
| Scope note | Focus on images as majority of assets and MVP focus | 📰 plain English |
| Attempt #1 result | Engagement not as projected | 📰 plain English |
| Attempt #1 hypothesis | Too much friction across app + web library steps | 📰 plain English; §2 |
| Attempt #1 retained | Necessary feature, important piece later | 📰 plain English; §5 Mobile app flow |
| Attempt #2 heading | “Web - Mobile Handshake” | 📰 plain English; Keywords |
| Attempt #2 step 1 | Web shows “Upload Photos From Mobile” | 📰 plain English; §4 flow |
| Attempt #2 step 2 | If app installed, push notification to select photo | 📰 plain English; §1 push prereq; §5 push |
| Attempt #2 step 3 | If app not installed, QR code install steps | 📰 plain English; §5 QR deep dive |
| Attempt #2 step 4 | Finished upload automatically appears on web | 📰 plain English; §4 |
| “Magical sneak peek” image | Visual preview of flow | Recreated as §3 architecture + §4 sequence |
| Concept testing heading | They ran concept testing to de-risk investment | 📰 plain English |
| Concept testing method | Designer mock flows + live interviews for feedback | 📰 plain English |
| Concept testing quote 1 | “seamless… cutting-edge” | 📰 plain English |
| Concept testing quote 2 | “feature that I NEED…” | 📰 plain English |
| Technical architecture recap | 4-step recap from desktop button to push to asset reference to applying image | 📰 plain English; §3; §4 |
| Communication channel heading | Need continuous channel between desktop and mobile | 📰 plain English; §7 |
| WebSockets explanation | WebSockets are full-duplex between endpoints | §1 WebSockets vs polling |
| WebSockets challenge 1 | Routing complexity + security/auth issues | 📰 plain English; §5 WebSockets rejected |
| WebSockets challenge 2 | Cost of keeping connections alive not justified | 📰 plain English; §6 math |
| Polling jobs explanation | Server maintains long-running jobs with state; clients post/fetch updates | 📰 plain English; §5 job deep dive |
| Polling jobs reasons list | REST simplicity, few state changes, cache enough, wide intervals | 📰 plain English; §5; §6 |
| Steps section intro | Connect 3 components: desktop editor, polling server, mobile apps | 📰 plain English; §3 diagram |
| Desktop initiates heading | Desktop shows new button in uploader | 📰 plain English; §4 |
| Behind the scenes detail | Browser requests polling server start job and gets jobID | 📰 plain English; §4; §5 desktop |
| Push payload detail | Server sends push with jobID + websiteID | 📰 plain English; Keywords; §5 push |
| Mobile acknowledges heading | Tap push opens uploader | 📰 plain English; §4 sequence |
| Mobile uses uploader | Same uploader from Attempt #1 is key | 📰 plain English; §5 mobile reuse |
| Mobile uploads to Asset Library | Upload to Asset Library and get assetID | 📰 plain English; §5 asset library |
| Mobile posts update | Post jobID + assetID to polling service | 📰 plain English; §5 mobile update |
| App not installed heading | Multiple reasons push not received, includes app not installed | 📰 plain English; §8 failures |
| Troubleshooting menu | Added menu to help users | 📰 plain English; §5 QR; §8 |
| Unified QR code feature | Detect iOS/Android, route to app store or open app | 📰 plain English; §5 QR deep dive |
| Browser finishes heading | Browser polls until it receives assetID | 📰 plain English; §4 |
| CDN detail | Use assetID to fetch image from CDN and apply | 📰 plain English; §1 assetID+CDN prereq; §5 asset library |
| Challenges and learnings heading | Coordination across platforms and teams | 📰 plain English |
| Scope prioritization | Ruthlessly prioritize to avoid scope creep | 📰 plain English; Keywords; §10 common mistakes |
| Listening to feedback | Critical during planning and post launch | 📰 plain English; §9 strengths |
| Opportunities statement | Integration opens more web-mobile handshake use cases | 📰 plain English; §11 patterns |
| Launch heading | Feature launched to all users | 📰 plain English |
| Access path | Available by adding an Image Block | 📰 plain English; Keywords |
| Congrats note | Shout-out to mobile and web assets teams | 📰 plain English |

## References

- Squarespace Engineering Blog — “A Better Way to Upload Images” (Aug 10, 2022). (Primary source; see Source link above.)
