# Stripe payment API design (Charges → Sources → PaymentIntents) — Explained

> **Source:** [Payment API design](https://stripe.dev/blog/payment-api-design) · Stripe Engineering · (date not shown on page)
> **Related sources used:** [How Payment Intents work (lifecycle)](https://docs.stripe.com/payments/paymentintents/lifecycle) · [Payment status updates + webhooks guidance](https://docs.stripe.com/payments/payment-intents/verifying-status) · [Idempotent requests](https://docs.stripe.com/api/idempotent_requests)
> **Access notes:** All sources above were fully accessible via WebFetch.
> **Reading time:** ~65 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Stripe explains how its public payments API evolved over ~a decade, and why the modern abstraction centers on **PaymentIntents** (a lifecycle/state-machine) rather than the older “just create a **Charge**” approach.

**The origin story: “seven lines of code.”** A Bloomberg Businessweek cover popularized the meme that Stripe payments were “seven lines of code.” Stripe says the precise seven lines don’t matter—the point was that a developer could run a tiny `curl` snippet, see a successful card payment, and feel like a complex domain had been made approachable.

**The underlying reality.** Payments vary by method along two axes:
- **Who initiates the payment:** merchant-initiated (no extra customer action) vs customer-initiated (redirects, out-of-band steps).
- **When it’s finalized:** immediately vs hours/days later.

Stripe’s blog walks through three major abstraction eras and the “pits of failure” that forced each redesign.

**Era 1 — Cards in the US (2011–2015): `Token` + `Charge`.**
1. Stripe introduced **Stripe.js** (browser JS) to collect card details and create a **`Token`** using a **publishable key**.
2. The merchant server used a **secret key** to create a **`Charge`** from that Token.
3. This reduced **PCI** compliance burden because raw card details didn’t need to hit the merchant servers.

**Era 2 — Add ACH + Bitcoin (2015): “pending” and new resources.**
- **ACH debit** settles **days** later. Stripe expanded `Token` to represent bank accounts and added a **`pending`** state to `Charge`. Merchants had to move fulfillment to “later,” typically triggered by a **webhook** when the charge succeeded.
- **Bitcoin** required **customer action** and finalized later. Stripe introduced **`BitcoinReceiver`**, a temporary receptacle with a simple state machine (`filled: true/false`). Once filled, merchants created a `Charge` from the receiver. Stripe notes “finality” as **6 blocks (about an hour)**.

**Era 3 — Unify with Sources (2015–2017): `Source` + `Charge`.**
- Stripe didn’t want a different `BitcoinReceiver`-like object for every new payment method.
- They merged “token + receiver” ideas into a single client-side state machine called **`Source`**: on creation it might be immediately `chargeable` or `pending` depending on method.
- Server-side stayed “simple”: create a `Charge` from the `Source`.

**Why Sources caused real production pain (their flagship example is iDEAL).**
1. Customer creates a `Source` and is redirected to a bank app/site (e.g., **iDEAL**).
2. The browser loses connectivity / tab closes / customer doesn’t return.
3. The server never creates the `Charge`, even though the customer believes they paid.
4. Stripe eventually refunds the Source funds after a few hours → **conversion nightmare**.

Stripe recommended server polling or reacting to **`source.chargeable`** webhooks to create the `Charge`, but this forced merchants to reason about **two interacting state machines** (`Source` and `Charge`) with method-specific branching, time-sensitive webhook handlers, and bookkeeping to avoid double-charging if multiple Sources became chargeable for one order.

**The key insight.** “Global payment methods aren’t different; **cards are**.” The original abstractions were optimized for the simplest quadrant (merchant-initiated + immediate finality), and everything else became a pile-on of exceptions.

**Redesign from first principles (late 2017–early 2018).** Stripe paused further changes to Sources/Charges and “locked themselves in a room” for **three months**. A team of **five** (**four engineers + a PM**) walked through every payment method (and future ones), wrote hypothetical integration guides, and used that as the design validator. The room was named **Lynx**, and the blog explicitly calls out practices like closing laptops, pacing questions, and using shapes/colors to avoid premature naming.

**The new primitives (2018): PaymentIntents + PaymentMethods.**
- **PaymentMethods** represent static payment credentials/scheme (the “how”).
- **PaymentIntents** represent transaction-specific intent (the “what”) and track the end-to-end payment attempt lifecycle in one predictable state machine.

**The PaymentIntent lifecycle (their simplified explanation).**
- `requires_payment_method`: pick/attach a method.
- `requires_confirmation`: “confirm” means “make money go,” sometimes with a pause point.
- `requires_action`: do the specified next step (generic **`redirect_to_url`** or method-specific actions like **`oxxo_display_details`** for an OXXO voucher).
- `processing`: waiting for async rails.
- `succeeded`: payment finalized (safe to fulfill).
- If an attempt fails, the PaymentIntent returns to `requires_payment_method` so the same object can be retried with a different method (instead of introducing a terminal “failed” state for the whole intent).

**Why migration took ~two years (2018–2020).** Replacing a foundational public API is not just code. Stripe couldn’t break existing integrations or force a “big bang” rewrite. They observed that many merchants have:
- one integration that creates Stripe objects (checkout),
- other integrations that consume Stripe objects (analytics/support/reporting), sometimes owned by different teams.

**A key compromise: layer PaymentIntents over Charges.** Stripe chose to create a `Charge` object for each PaymentIntent attempt so legacy downstream systems could keep working while checkout flows migrated.

**Product debt in numbers.** The blog gives a concrete example: from **2011 → 2018**, the `Charge` object grew from **11 to 36 properties**, and `Charge` creation expanded from **5 to 14 parameters**.

**Keeping `Charge` from getting worse.** Stripe introduced **`payment_method_details`**, a polymorphic typed hash on `Charge` for method-specific details, to keep top-level schemas stable.

**The “keep it simple” packaging.** Normalizing across all methods made simple card-only flows feel harder (webhooks + flipping client/server call order). Stripe eventually introduced a “simple” integration path via **`error_on_requires_action`**, which errors if extra user action is required (a clear tradeoff: you’re choosing not to handle `requires_action`).

**Their last lesson: an API product is more than the API.** Stripe closes by emphasizing all the surrounding work: docs, samples, support, tutorials, tooling (like the **Stripe CLI** for webhooks), dashboard UX, and ongoing deliberate redesign as the product scales.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Stripe** | Payments platform whose public API merchants integrate with to accept payments. |
| **Payments API** | The endpoints/resources a merchant uses to take payment, track status, and determine when it’s safe to fulfill. |
| **Charge / `Charge`** | Stripe’s older “attempted payment” object; originally fit card payments well but accumulated complexity over time. |
| **Token / `Token`** | Client-created handle for sensitive payment details; lets the merchant server charge without directly handling raw credentials. |
| **Stripe.js** | Stripe’s browser JavaScript library used for collecting payment details and confirming modern payment flows. |
| **Publishable key** | Client-side Stripe API key type (safe to embed) used for tokenization/confirmation. |
| **Secret key** | Server-side Stripe API key type used to create/update Stripe objects; must be kept private. |
| **PCI (PCI DSS)** | Payment-card data compliance requirements; tokenization reduces the merchant’s PCI scope. |
| **ACH debit** | US bank-account network; debits can finalize days later, forcing asynchronous handling. |
| **Bitcoin** | Cryptocurrency payment rail used as a historical example; requires customer action and delayed finality. |
| **Finalized / finality** | “Funds are guaranteed enough to ship,” even though reversals can still happen later (fraud/refunds). |
| **Asynchronous payment method** | A method where completion/finality happens later; your system must wait for later signals. |
| **Pending** | Older Charges-era state meaning “not finalized yet” for async methods like ACH/Bitcoin. |
| **Webhook** | Server-to-server event callback from Stripe to the merchant, used for authoritative payment status updates. |
| **At-least-once delivery** | Delivery model where the same webhook can be delivered multiple times; handlers must be idempotent. |
| **Fulfillment** | Shipping goods/providing service; should occur only after a reliable “succeeded/finalized” signal. |
| **State machine** | Explicit lifecycle states + transitions used to model a multi-step asynchronous workflow. |
| **BitcoinReceiver** | Legacy Stripe resource representing customer-side actions for Bitcoin payments, separate from the Charge. |
| **Source / `Source`** | Stripe’s 2015–2017 unified client-side state machine for many payment methods (superseded by PaymentIntents). |
| **`source.chargeable`** | Stripe event indicating a Source is ready to be charged; handling it correctly is operationally tricky. |
| **Redirect payment method** | A payment method where the customer must be redirected to an external site/app (often a bank) to complete payment. |
| **iDEAL** | Dutch redirect-based bank payment method used as the blog’s key “conversion nightmare” example. |
| **Conversion** | Checkout completion rate; fragile state-machine splits can cause paid customers to be refunded unintentionally. |
| **OXXO** | Cash payment method example where the customer pays out-of-band using a voucher; confirmation arrives later. |
| **Voucher** | Printable details/code a customer uses to pay offline (e.g., at an OXXO store). |
| **PaymentMethod / `PaymentMethod`** | Stripe object representing *how* the customer will pay (static credentials/scheme). |
| **PaymentIntent / `PaymentIntent`** | Stripe object representing *what* the merchant wants to collect; tracks the full payment attempt lifecycle as one state machine. |
| **`requires_payment_method`** | PaymentIntent status meaning no usable method is attached yet. |
| **`requires_confirmation`** | PaymentIntent status meaning it’s ready to be confirmed (attempt payment). |
| **`requires_action`** | PaymentIntent status meaning extra customer action is needed (3DS, redirect, voucher display). |
| **`processing`** | PaymentIntent status meaning the payment is in progress on asynchronous rails; don’t fulfill yet. |
| **`succeeded`** | PaymentIntent status meaning the payment is finalized enough to fulfill the order. |
| **`next_action`** | Field that tells the client what to do next (redirect, display voucher details, etc.) to advance the PaymentIntent. |
| **`redirect_to_url`** | A generic “next action” type telling the client to redirect the user to a URL. |
| **`oxxo_display_details`** | A method-specific action example in the blog, describing how to show OXXO voucher details. |
| **SCA** | Strong Customer Authentication regulation that often forces step-up authentication flows. |
| **3DS / 3D Secure** | Card authentication challenge flow that can require user interaction (often producing `requires_action`). |
| **Migration / backward compatibility** | Rolling out new APIs without breaking existing integrations; Stripe layered PaymentIntents over Charges to ease migration. |
| **Product debt** | “API complexity debt” accumulated by bolting features onto old abstractions because migrations are hard. |
| **Polymorphic typed hash (`payment_method_details`)** | Pattern used to keep top-level objects stable by nesting method-specific fields under a typed sub-object. |
| **Stripe CLI** | Stripe tool mentioned in the blog that makes developing and debugging webhooks easier. |
| **Stripe Dashboard** | Stripe’s UI for viewing and debugging payment objects like PaymentIntents and their state transitions. |
| **Idempotency / idempotent request** | API property making retries safe; Stripe returns the original response for the same idempotency key. |
| **Idempotency key (`Idempotency-Key`)** | Caller-provided key used to dedupe create/update retries; Stripe enforces parameter consistency and prunes keys after ≥24h. |
| **UUID (v4)** | Common random identifier format; Stripe suggests UUIDv4-like strings for idempotency keys. |
| **API v1** | Stripe API version mentioned in idempotency docs describing how Stripe caches the first response for a key. |
| **Retry / timeout** | Network failures that cause clients/servers to repeat requests; can cause duplicates without idempotency. |
| **DLQ (dead-letter queue)** | Ops pattern referenced in the note: a queue for webhook events that failed processing so they can be retried/backfilled. |
| **DB (database)** | Merchant persistence layer used to store PaymentIntent IDs, fulfillment markers, and state transitions reliably. |

## TL;DR (5 bullets max)

- **Stripe’s payment API evolved to match reality:** payments are often asynchronous, multi-step, and require user actions (3DS, redirects, bank delays), so “create a charge” wasn’t a sufficient abstraction. (📄 + Stripe docs)
- **PaymentIntents are a state machine** that represents the full payment lifecycle and can safely handle retries, next actions, and delayed confirmation methods. (📄)
- **Idempotency keys are mandatory for correctness under retries**: Stripe caches the first response for a key (v1), enforces parameter consistency, and prunes keys after ~24h. (📄)
- **Webhooks are the reliable source of truth for fulfillment**: fulfill on `payment_intent.succeeded`, not on client-side “success,” because users can drop out mid-flow. (📄)
- **The design pattern is “separate intent from attempts”**: create intent early, attach/confirm later, track all attempts and outcomes without duplicating charges. (📄 + 🧠)

## 1. Prerequisites — concepts you need first

- **Idempotency**
  - 📄 From Stripe docs: Provide `Idempotency-Key` on create/update to safely retry without duplication; Stripe stores the first response body/status after execution begins and returns it on retry; it errors if parameters differ; keys pruned after at least 24 hours. (idempotent requests)

- **Webhooks**
  - 📄 From Stripe docs: Don’t fulfill on the client; use webhooks and listen for `payment_intent.succeeded` / `payment_intent.payment_failed`. (verifying status)
  - 🧠 Engineering knowledge: Webhooks are asynchronous, at-least-once delivery; your handler must be idempotent and tolerant of reordering.

- **State machines**
  - 📄 From Stripe docs: A PaymentIntent has statuses like `requires_payment_method`, `requires_action`, `processing`, `succeeded`, etc. (lifecycle + verifying status)
  - 🧠 Engineering knowledge: State machines are how you make asynchronous workflows explicit and testable.

- **Asynchronous payment methods**
  - 📄 From Stripe docs: Some payment methods can take days to confirm; during `processing` you should keep orders pending. (lifecycle + verifying status)

## 2. The problem

### Context and requirements

📄 From the source: Stripe’s API design had to support:

- different payment methods (cards, redirects, bank debits),
- required authentication (e.g., SCA/3DS),
- retries and network failures,
- evolving regulations and partner behaviors.

📄 From Stripe docs: Payment flows can require additional steps (`requires_action`) or asynchronous completion (`processing`). (lifecycle + verifying status)

🧠 Engineering knowledge: A “payments API” must uphold correctness invariants:

- **No double charges** even with client retries and timeouts.
- **Accurate finality**: you must know when you can fulfill goods/services.
- **Traceability**: a single checkout session should map to a single “intent,” even if there are multiple attempts.

### Why “create a charge” breaks down

🧠 Engineering knowledge (framing):

- In synchronous card-only worlds, charging looked atomic: request → immediate approval/decline.
- In the real world:
  - you might need user authentication (3DS),
  - the user might leave the page mid-auth,
  - bank debits might settle days later,
  - retries can race and create duplicates.

This is why Stripe evolved the abstraction.

## 3. The solution at a glance

```mermaid
flowchart LR
  App["Merchant app"] --> PI["PaymentIntent (intent object)"]
  PI --> PM["Attach/collect payment method"]
  PM --> CF["Confirm (may require next_action)"]
  CF -->|sync success| SUC["succeeded"]
  CF -->|step-up| ACT["requires_action"]
  CF -->|async| PRO["processing"]
  ACT --> CF
  PRO --> SUC
  PRO --> FAIL["payment_failed"]
  SUC --> WH["Webhook: payment_intent.succeeded"]
  FAIL --> WH2["Webhook: payment_intent.payment_failed"]
```

A PaymentIntent represents the merchant’s intent to collect a specific amount for a specific checkout/session. The PaymentIntent’s status evolves as the customer provides a payment method, completes required actions, and as asynchronous methods finalize. Webhooks provide authoritative completion events for fulfillment.

## 4. How it works — step by step

### Running example: “single checkout session, multiple attempts”

We’ll trace one checkout session:

- Cart `cart_9f…` is worth \( \$42.00 \).
- The user might retry checkout due to network errors.
- The payment method might require 3DS.
- We want exactly one final successful payment, and we fulfill only once.

### Step-by-step flow (recommended pattern)

1. **Create PaymentIntent early (server-side)**
   - 📄 From Stripe docs: Create the PaymentIntent as soon as you know the amount so Stripe can record attempted payments. (lifecycle)
   - 🧠 Engineering knowledge: Use the cart/session ID as your internal “source of truth” and store the PaymentIntent ID with it.

2. **Use an idempotency key on creation**
   - 📄 From Stripe docs: Use an idempotency key (suggested v4 UUID); Stripe returns the saved response on retry; parameters must match; keys pruned after at least 24h. (idempotent requests)
   - 🧠 Engineering knowledge: A good idempotency key is `create_pi:<cart_id>` so client retries (or server retries) don’t create duplicates.

3. **Confirm the PaymentIntent**
   - 📄 From Stripe docs: After payment info is provided, the PI can be `requires_confirmation`; most integrations skip this because they confirm with payment method info. (lifecycle)
   - 📄 From Stripe docs: `next_action` indicates what step is required next. (verifying status)

4. **Handle required actions (3DS / redirects)**
   - 📄 From Stripe docs: `requires_action` indicates additional actions like 3DS. (lifecycle + verifying status)
   - 🧠 Engineering knowledge: The user can abandon the flow. Your backend must still converge using webhooks or polling (webhooks preferred).

5. **Wait for asynchronous completion if needed**
   - 📄 From Stripe docs: `processing` occurs for asynchronous methods; keep the order pending. (verifying status)

6. **Fulfill on webhooks**
   - 📄 From Stripe docs: Fulfill on `payment_intent.succeeded` webhook; don’t fulfill on client-side completion. (verifying status)

### Sequence diagram: PaymentIntent with 3DS and webhook fulfillment

```mermaid
sequenceDiagram
  participant C as Client
  participant S as Merchant server
  participant ST as Stripe
  participant WH as Webhook endpoint

  C->>S: Start checkout (cart_id)
  S->>ST: POST /payment_intents (Idempotency-Key = create_pi:cart_id)
  ST-->>S: PaymentIntent {id, client_secret, status=requires_payment_method}

  C->>ST: Confirm payment (Stripe.js) using client_secret
  ST-->>C: PaymentIntent status=requires_action (3DS needed)
  C->>ST: Complete 3DS challenge
  ST-->>C: PaymentIntent status=processing or succeeded

  ST-->>WH: event "payment_intent.succeeded" (at-least-once)
  WH->>WH: Verify signature, idempotently fulfill order
  WH-->>ST: 200 OK
```

## 5. Deep dive — internals

### 5.1 PaymentIntent as a lifecycle state machine

📄 From Stripe docs: Key PaymentIntent statuses include:

- `requires_payment_method`
- `requires_confirmation`
- `requires_action`
- `processing`
- `requires_capture`
- `succeeded`
- `canceled` (lifecycle + verifying status)

Interpretation (🧠):

- `requires_payment_method`: you don’t have enough info to attempt a charge
- `requires_action`: you can’t proceed without user interaction (3DS/redirect)
- `processing`: you’ve handed off to an async rails; don’t assume finality
- `succeeded`: you can fulfill (Stripe docs explicitly says so)

### 5.2 “Intent” vs “attempts” (why this design is robust)

📄 From Stripe docs: Reuse the same PaymentIntent to continue tracking the customer’s purchase and to track unsuccessful charges via `latest_charge` and charge listing filtered by `payment_intent`. (verifying status)

🧠 Engineering knowledge:

- An “intent” maps to your business object (cart/session/order).
- “Attempts” map to interactions with payment rails (charges).
- Separating them allows:
  - multiple retries without duplication,
  - consistent order tracking,
  - eventual convergence when async methods finalize.

### 5.3 Idempotency: what Stripe guarantees and what you still must do

📄 From Stripe docs:

- Stripe supports idempotency for create/update operations.
- For API v1, Stripe stores the first response status+body once endpoint execution begins.
- Retries return the saved response (including `500`s).
- Parameters must match; otherwise Stripe errors.
- Keys pruned after at least 24 hours; reuse after pruning creates a new request. (idempotent requests)

What you must still do (🧠):

- Use **your own idempotency for fulfillment** (webhook handler), since webhooks are at-least-once.
- Persist a “fulfilled” marker keyed by PaymentIntent ID (or event ID) to avoid double shipment.

### 5.4 Webhooks: why “client success” is not reliable

📄 From Stripe docs:

- Users can leave the page after payment completes but before fulfillment starts.
- Polling is less reliable and may trigger rate limits.
- Listen for `payment_intent.succeeded` and `payment_intent.payment_failed`. (verifying status)

🧠 Engineering knowledge:

- Treat webhooks as the authoritative completion signal.
- Your webhook endpoint must:
  - verify signatures,
  - be idempotent,
  - handle retries and reordering,
  - tolerate temporary downstream failures (queue work, return 2xx only when persisted).

### 5.5 Worked example: minimal idempotent integration (conceptual)

💭 Assumption / hypothetical pseudo-flow (language-agnostic):

- `orders` table: `order_id`, `cart_id`, `payment_intent_id`, `status`, `fulfilled_at`

On checkout:

1. Compute `idempotency_key = "create_pi:" + cart_id`.
2. Create PI with that idempotency key.
3. Save `payment_intent_id` on the order.
4. Client confirms.

On webhook `payment_intent.succeeded`:

1. Load order by `payment_intent_id`.
2. If `fulfilled_at` already set, no-op.
3. Else, atomically set `fulfilled_at` and enqueue shipping/email.

This is the standard at-least-once pattern.

## 6. Scaling & performance math

### 6.1 Why idempotency key pruning matters

📄 From Stripe docs: Keys can be removed automatically after they’re at least 24 hours old; reusing after pruning can create a new request. (idempotent requests)

🧠 Engineering knowledge:

- Your idempotency key scheme should align with your business semantics:
  - For “create PaymentIntent,” 24h might be enough for a cart checkout session.
  - For long-lived subscriptions or invoices, you should store the PaymentIntent ID and reuse it rather than relying on a key for days.

### 6.2 Webhook throughput (back-of-envelope)

💭 Assumption / hypothetical:

- Peak 2,000 successful payments/sec → 2,000 `payment_intent.succeeded` events/sec.
- If your handler does:
  - signature verify (fast),
  - one DB lookup + conditional update,
  - enqueue job,
  you can keep median processing <10ms but must provision for bursts and retries.

Key ops constraints (🧠):

- webhook endpoint must be horizontally scalable
- DB writes must be idempotent and contention-aware (unique constraints help)
- downstream systems should be decoupled via queue

## 7. Design decisions & alternatives

| Design element | Why | Alternative | Tradeoffs |
| --- | --- | --- | --- |
| PaymentIntent state machine | Payments are multi-step/async | “Create a charge” | Charge API is too atomic; harder retry/finality semantics |
| Idempotency keys | Safe retries under network failures | Client-side “disable button” only | UI measures don’t protect server retries and timeouts |
| Webhook-driven fulfillment | Client can abandon; async methods | Poll PI status | Polling risks rate limits and gaps; webhooks are push-based |
| Separate intent from attempts | Track multiple attempts per order | New Charge per attempt | Duplicate risk; no unified lifecycle |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Network timeout after create PI | Client/server retries | Duplicate PI if no idempotency | Retry with same idempotency key | Always set `Idempotency-Key` (📄) |
| Webhook delivered twice | Duplicate event IDs | Double fulfill if non-idempotent | Make handler idempotent | Persist fulfillment marker/unique constraint |
| Out-of-order webhook events | Event sequencing issues | Wrong order status transitions | Ignore invalid transitions | State machine in your DB; only allow monotonic progress |
| Payment stuck in `processing` | Aging metrics | Customer confusion; inventory hold | Notify customer; reconcile | Use webhook updates; show pending status (📄) |
| Client says “success” but webhook never processed | Missing fulfillment | Lost revenue/UX | Reprocess events; manual fix | Durable webhook ingestion + DLQ; don’t fulfill on client (📄) |
| Parameter mismatch on idempotency retry | Stripe returns error | Checkout fails | Diagnose; retry with identical params | Centralize request building; avoid nondeterminism (📄) |

## 9. Critical evaluation

- **Strengths**
  - 📄 + docs: PaymentIntent makes async/step-up flows explicit and debuggable.
  - 📄: Stripe’s idempotency semantics (parameter consistency, cached response) prevents a broad class of double-charge bugs.

- **Weaknesses / costs**
  - 🧠: Integrations become “workflow engines”: you must store state, handle webhooks, retries, and idempotency correctly.
  - 🧠: Webhook-driven systems require solid ops (retries, DLQs, backfills).

- **Improvements (hypothetical)**
  - 💭: Provide a first-class “exactly-once fulfillment helper” library that combines signature verification + idempotency store + replay tooling.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain this as an evolution from a synchronous RPC-style API to a **workflow/state-machine API**:

- Intent object represents business operation across time.
- Status captures asynchronous reality.
- Idempotency handles retries safely.
- Webhooks close the loop reliably.

### Follow-up questions with model answers

- **Why do we fulfill on webhooks, not client success?**
  - 📄: Stripe docs warn users can leave after payment completes; webhooks are the reliable completion path. (verifying status)

- **What does Stripe store for idempotency?**
  - 📄: For API v1, Stripe stores the status code and body after endpoint execution begins; retries return the saved response; parameters must match; keys pruned after at least 24h. (idempotent requests)

- **How do you make webhook fulfillment idempotent?**
  - 🧠: Store a “fulfilled” marker keyed by `payment_intent_id` (or event id) with an atomic update; ignore duplicates.

### Common mistakes

- Not using idempotency keys on create/update.
- Fulfilling on client-side “success” instead of webhooks.
- Not persisting PaymentIntent IDs per order/session.
- Webhook handlers that aren’t idempotent (double shipment).

## 11. Key insights & reusable patterns

- **Separate intent from attempts** for reliability under retries.
- **Make async explicit via state machines**.
- **Design for at-least-once delivery** (webhooks and retries).
- **Idempotency is an API contract**, not a UI trick.

## 12. Common misconceptions

- **“Payments are synchronous; I can just wait for the API response.”**
  - 📄: Stripe docs show `requires_action` and `processing` states; async methods can take days.
- **“Idempotency keys make my whole system exactly-once.”**
  - 🧠: They prevent duplicate *API operations*, but you must still make downstream handling idempotent.

## 13. Revision cheat sheet

- **PI statuses**: `requires_payment_method` → `requires_action`/`processing` → `succeeded` (with other branches like `requires_capture`, `canceled`). (📄)
- **Fulfillment**: on `payment_intent.succeeded` webhook (not client). (📄)
- **Idempotency**: cached response per key; params must match; keys pruned after ≥24h. (📄)

## 14. Self-test questions

<details><summary>Answer</summary>

**Q1.** What’s the core advantage of PaymentIntents over “create a Charge”?

PaymentIntents model the full lifecycle as a state machine, including step-up actions (3DS) and asynchronous completion, letting you safely retry and converge on a final outcome.

</details>

<details><summary>Answer</summary>

**Q2.** According to Stripe docs, when is it safe to fulfill an order?

On the `payment_intent.succeeded` webhook (and/or when the PaymentIntent status is `succeeded`), not just client-side confirmation. (📄)

</details>

<details><summary>Answer</summary>

**Q3.** What happens if you reuse an idempotency key with different parameters?

Stripe’s idempotency layer compares incoming parameters to the original and returns an error if they differ, to prevent accidental misuse. (📄 idempotent requests)

</details>

## References

- [Payment API design (Stripe blog)](https://stripe.dev/blog/payment-api-design)
- [PaymentIntent lifecycle (Stripe docs)](https://docs.stripe.com/payments/paymentintents/lifecycle)
- [Payment status updates + webhooks guidance (Stripe docs)](https://docs.stripe.com/payments/payment-intents/verifying-status)
- [Idempotent requests (Stripe docs)](https://docs.stripe.com/api/idempotent_requests)

