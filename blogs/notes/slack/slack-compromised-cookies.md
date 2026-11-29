# Catching Compromised Cookies — Explained

> **Source:** [Catching Compromised Cookies](https://slack.engineering/catching-compromised-cookies/) · Slack Engineering · 2024-06-24  
> **Related sources used:** [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) · [OWASP Cookie Theft Mitigation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cookie_Theft_Mitigation_Cheat_Sheet.html)  
> **Access notes:** Source + related docs were accessible.  
> **Reading time:** ~40–55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Slack’s security team is trying to answer a simple question: **how do we notice when someone copied a user’s Slack session cookie and is replaying it from another device?** A “session cookie” is basically a *bearer credential* [whoever holds it can act as you], so if malware steals it, an attacker can log in “as you” without knowing your password.

### The problem Slack starts with

- **Attack model:** A user gets phished, malware lands on their device, and that malware silently **steals browser cookies** and sends them to an attacker. The attacker can then replay the cookie to impersonate the user.
- **Existing mitigation:** Slack already supports **session duration** [force re-auth after N hours/days]. That’s like “changing the locks regularly”: it reduces how long a stolen cookie stays useful.
- **Why session duration isn’t enough:** It still leaves a window where the stolen cookie works, it doesn’t tell you **when** an attacker is active, and making it too short harms user experience (people get annoyed at frequent logins).

Slack’s goal is pragmatic: **detect likely stolen-cookie replay and alert workspace admins**, without drowning them in noise and without adding “a DB read on every request” load in a real-time app.

### Slack’s core idea: detect “session forking”

Slack frames cookie replay as **session forking**: one logical session ends up existing in **two copies** (the real user’s cookie and the attacker’s cloned copy), so the same “session” is presented from more than one device.

The most important signal Slack uses is a **last access timestamp**:

1. When Slack sets a session cookie, it includes a timestamp (the “last access time”) in that cookie.
2. Slack also stores the same timestamp in its database for that session.
3. On later requests, Slack compares **cookie timestamp** vs **DB timestamp**.
4. If they don’t match, Slack concludes the request is presenting an **older copy** of the cookie (a likely fork).

Slack explicitly notes a limitation: based on timestamps alone, **they can’t tell which copy is legitimate**—only that multiple copies exist when there should be one.

### Early testing: it “worked” but wasn’t reliable enough

Once Slack built a basic detector, they piloted it and found it wasn’t ready:

- They had at least one **true positive** (a coworker using their cookie to automate actions in Slack).
- But they also saw **false positives** (benign behavior that looked like cookie theft) and **false negatives** (missed compromises).
- Pilot customers wanted to **automatically invalidate** suspicious sessions, so false positives would be disruptive—Slack needed to make the signals trustworthy first.

### Why false positives happened (and the first fix)

Slack discovered a common benign failure mode: the server would try to refresh the cookie to a newer timestamp, but the client **didn’t actually store it** (e.g., laptop sleeps before the response fully arrives). If Slack updated the DB immediately but the client kept sending the old cookie, Slack’s own detector would see a mismatch and raise an alert—even though nothing was stolen.

To cut down that noise, Slack added **IP address correlation**:

- If timestamps mismatch **but the request IP matches** the IP stored alongside the older timestamp, it’s more likely the same machine and less likely stolen.
- This eliminated a **large percentage** of false positives, but it still didn’t fix the fundamental reliability issue: the server needed proof that the client had actually stored the refreshed cookie.

### The key reliability improvement: a two-phase, idempotent cookie refresh

Slack’s main design refinement is a two-step protocol using a second cookie:

1. **Phase 1 (prepare):** Slack sets a separate **`session candidate`** cookie with the new timestamp, but **does not** update the DB yet.
2. **Phase 2 (commit):** On a later request, if the client presents the `session candidate` cookie back, Slack “promotes” it to the real session cookie and **then** updates the DB timestamp.

This is **idempotent** [safe to repeat] so it survives lossy networks and missed responses:

- If the client didn’t receive the response that set the candidate, Slack just sets it again next time.
- If the client didn’t receive the response that promoted candidate → session, Slack sends the promotion headers again next time.
- While both cookies exist, Slack treats either as acceptable for matching the DB to avoid transient mismatches during the transition.

Slack also hardens this against **race conditions**: Slack clients are “chatty” and can send bursts of requests in parallel, so some requests can be in flight with older cookies right when another request updates DB state. To avoid false alarms from those in-flight requests, Slack temporarily **ignores timestamp checks right after a DB update**. They argue this creates only a tiny blind spot that’s hard for an attacker to intentionally exploit.

### Risk scoring, operations, and rollout

Slack doesn’t treat “anomaly” as proof of malicious behavior. They combine timestamp mismatches with additional device/network context and compute a **risk level** (low/medium/high). For **high risk** detections, Slack emits an event to the **audit log** so customers can ingest it into their SIEM tools (e.g., Splunk or ELK) and correlate with other signals.

They rolled this out gradually:

- worked closely with pilot customers to understand the noise and expectations
- used rollout data to identify and fix noise sources (especially the two-phase cookie update)
- expanded the rollout after false positives were reduced to an acceptable level

Slack also notes that anomalies can happen for non-malicious reasons (e.g., **a computer restored from backup**), which is why they emphasize “investigate” rather than “panic.”

### Performance: why “DB on every request” is scary

Slack calls out the performance risk: in a real-time product, clients generate many API requests during normal use. If detection required a database read for every request, it would be a big load increase. Slack’s optimization is to **skip DB reads when the cookie timestamp is very recent** (because Slack itself just set it recently), and only consult the DB after the cookie “ages out” beyond a time window. This avoids DB interaction for a large majority of requests.

### Where they want to go next

Today Slack delivers detections as audit-log events. In the future, they may automatically **invalidate** sessions flagged as high-risk—which would sign out both the attacker and the legitimate user (forcing re-auth).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Cookie | Small client-side key/value state sent on every HTTP request to a site. |
| HTTP | The request/response protocol of the web; stateless by default (cookies add state). |
| Session cookie | A cookie Slack uses to identify an authenticated session; effectively a bearer credential. |
| Bearer credential / bearer token | Whoever possesses the token can use it; the server can’t tell who “should” have it. |
| Slack Desktop app | Slack’s desktop client, which also uses web-style sessions/cookies for auth state. |
| Session state | “Who is this user and what session are they in” information tracked across requests. |
| Cookie theft | Stealing cookies off a device (often via malware) to impersonate users. |
| Replay attack | Reusing a copied credential (cookie) from another device to gain access. |
| Malware | Malicious software on a user’s device that can exfiltrate cookies and other secrets. |
| Phishing | Tricking users into actions that lead to credential theft or malware installation. |
| Session duration | Admin-configured time before a session expires and the user must re-authenticate. |
| Workspace admin | Slack customer admin who configures security controls and investigates alerts. |
| Audit log | A stream of security-relevant events Slack provides so customers can monitor activity. |
| Anomaly detection | Flagging “unexpected” behavior (not necessarily confirmed malicious behavior). |
| Session forking | Slack’s term for one logical session being used from more than one device (copied cookie). |
| Last access timestamp | Timestamp Slack stores in both cookie and DB so mismatches reveal stale cookie copies. |
| Database (DB) / session store | Server-side authoritative storage for per-session metadata like the last timestamp. |
| Timestamp mismatch | `cookie_ts != db_ts`, which Slack treats as evidence of an old cookie being presented. |
| False positive | Benign user behavior that triggers detection as if it were malicious. |
| False negative | A real compromised-cookie event that the detector fails to flag. |
| Set-Cookie | HTTP response header used to tell the client to store/update cookies. |
| ACK / acknowledgment | Proof the client actually received and persisted an update (HTTP responses don’t guarantee this). |
| Two-phase update | A “prepare then commit” protocol: set candidate first, commit DB after client confirms. |
| Two-phase commit (analogy) | Distributed-systems pattern where you don’t finalize state until participants confirm. |
| Idempotent request | Safe to retry without causing inconsistent state (same effect even if repeated). |
| Session candidate cookie | Extra cookie Slack sets as a “pending” new timestamp until the client echoes it back. |
| Promote (candidate → session) | Converting the candidate cookie value into the real session cookie value. |
| IP address correlation | Using request IP as a weak signal to reduce noise (same IP suggests same client). |
| NAT | Network Address Translation; many devices can share one public IP, making IP non-identity. |
| VPN | Virtual Private Network; can change apparent IP frequently, weakening IP correlation. |
| Race condition | Timing bugs where concurrent requests see partial updates and produce transient mismatches. |
| In-flight request | A request already sent by the client before a previous response/cookie update is applied. |
| Risk scoring | Combining multiple weak signals into a probability-like assessment (low/medium/high). |
| Low/medium/high risk | Slack’s severity buckets for detections; only high risk is emitted to the audit log. |
| SIEM | Security Information and Event Management system customers use to ingest/correlate logs. |
| Splunk | A common SIEM/log analytics product Slack cites for consuming audit logs. |
| ELK | Elasticsearch/Logstash/Kibana stack for log ingestion/search/visualization (another SIEM option). |
| Cache | Faster storage layer that can reduce DB reads, but still adds complexity and misses. |
| “Chatty” client | Client behavior (many API calls per interaction) that amplifies performance concerns. |
| OWASP | Web security community that publishes best-practice cheat sheets (used as related sources). |
| `Secure` cookie attribute | Cookie only sent over HTTPS; reduces network interception risk. |
| `HttpOnly` cookie attribute | Cookie not readable by JavaScript; helps reduce XSS-based theft. |
| `SameSite` cookie attribute | Cookie restrictions that help mitigate CSRF; not sufficient vs on-device malware. |
| CSRF | Cross-Site Request Forgery; tricking a browser into sending authenticated requests to a site. |

## TL;DR (5 bullets max)

- **📄 Slack detects stolen session cookies by detecting “session forking”**: the same logical session being used from more than one device.
- **📄 The primary signal is a “last access timestamp” stored both in the cookie and in the database**; mismatches indicate an older cookie copy is being replayed.
- **📄 False positives were driven by real client/network behavior** (sleep/packet loss/in-flight requests); Slack reduced noise with **IP correlation** and a **two-phase, idempotent cookie update** using a “session candidate” cookie.
- **🧠 The design is a distributed-systems consistency problem disguised as web security**: you need an “ack” that the client persisted new state before you commit server-side state.
- **🧠 The tricky parts are performance (DB reads) and correctness (race conditions)**; Slack optimized by avoiding DB reads when the cookie is “fresh.”

## 1. Prerequisites — concepts you need first

- **HTTP cookies + session cookies**  
  **🧠** Cookies are client-side key/value state attached to a site; browsers send them on requests. A “session cookie” is typically a bearer credential: whoever has it can act as the user/session.

- **Cookie theft / replay**  
  **🧠** Malware can copy cookies from a device and attackers can replay them from elsewhere. Because cookies are bearer tokens, the server can’t inherently distinguish “real” from “stolen.”

- **Cookie hardening attributes (defense in depth)**  
  **🧠** `Secure` (HTTPS only), `HttpOnly` (not readable by JS), and `SameSite` (CSRF mitigation) reduce some theft vectors, but **do not stop malware on-device** from copying cookies. (OWASP covers these best practices.)

- **Distributed systems concept: two-phase commit / acknowledgements**  
  **🧠** If you update server state assuming the client applied an update, you can create inconsistency. A two-phase approach waits for an explicit “ack” (a later request presenting the new value) before committing.

## 2. The problem

### Context and requirements

- **📄 Slack uses cookies to track session state** for users on slack.com and the desktop app.
- **📄 Attack:** malware steals a user’s session cookie and replays it to impersonate the user.
- **📄 Existing mitigation:** session duration (forced re-auth after time).  
  **📄 Limitation:** reduces window but doesn’t detect active compromise; too-short durations hurt UX.

### What Slack wants

- **📄 Detect stolen cookie replay automatically** and alert workspace admins (via audit log), without spamming them with false positives and without adding unacceptable database load.

## 3. The solution at a glance

**📄 Core idea:** detect **session forking** — a session cookie being used from multiple devices “at the same time.”

```mermaid
flowchart LR
  UA1["Legit client (browser/desktop)"] --> API["Slack web/API edge"]
  UA2["Attacker client (replayed cookie)"] --> API
  API --> DB["Session store (DB)"]
  API --> Risk["Risk scoring (low/med/high)"]
  Risk --> Audit["Audit log event (high risk)"]
```

- **📄 Primary signal:** a **last access timestamp** stored in *both*:
  - the session cookie, and
  - the database record for that session.
- **📄 Key reliability fix:** a **two-phase cookie update** with a “session candidate” cookie so Slack only updates the DB after the client proves it stored the new timestamp.
- **📄 Key performance fix:** avoid DB reads on the hottest path when the cookie timestamp is “recent enough.”

## 4. How it works — step by step

### Running example (used throughout)

**💭 Hypothetical timeline:**

- 09:00 — Alice logs into Slack and gets session cookie `S` with last-access timestamp \(t=100\).
- 09:05 — Malware steals `S(t=100)` and sends it to an attacker.
- 09:20 — Alice continues using Slack; Slack refreshes her cookie to \(t=200\) and stores \(t=200\) in DB.
- 09:25 — Attacker replays `S(t=100)` from another machine.

### 4.1 Detecting forks with the last-access timestamp

1. **📄 On each request**, Slack receives the session cookie containing `last_access_ts_cookie`.
2. **📄 Slack reads `last_access_ts_db`** for that session from the database.
3. **📄 Compare:** if `cookie_ts != db_ts`, Slack infers the request is using an **old copy** of the cookie. That implies at least two copies exist (a fork).

**🧠 Why this works:** Only one “latest timestamp” should exist if there’s only one live cookie. A stolen copy is usually stale relative to the legitimate client’s refreshed cookie.

### 4.2 Why naive timestamp rotation produced false positives

**📄 Observed false positive mode:** Slack attempted to set a new cookie with a newer timestamp, but the client never stored it (e.g., laptop sleeps before response completes). Now:

- DB has been updated to new timestamp,
- client still sends old timestamp,
- comparison looks like “stolen cookie,” but it’s just “missed Set-Cookie.”

**🧠 This is a classic “lost ACK” problem:** the server assumed the client applied the update, but the update didn’t land.

### 4.3 Adding IP correlation to reduce noise

**📄 Slack added the IP address** as a disambiguating feature:

- If timestamps mismatch **but the IP matches** the IP stored alongside the old timestamp, it’s likely the same client and less likely stolen.

**🧠 Caveat:** IP isn’t identity (NATs, VPNs, mobile networks), so treat it as a probabilistic signal, not a proof.

### 4.4 Two-phase, idempotent cookie updates (“session candidate”)

**📄 Slack’s fix:** use a second cookie (“session candidate”) to confirm the client stored the new timestamp before the DB is updated.

**📄 Behavior (conceptual):**

1. Server wants to refresh `session_cookie.last_access_ts` from \(t\) to \(t'\).
2. Server sets **`session_candidate`** cookie with timestamp \(t'\), but **does not** update DB yet.
3. On a later request, if the client presents `session_candidate(t')`, the server “promotes” it:
   - set `session_cookie(t')`,
   - then update DB to `db_ts = t'`.

```mermaid
sequenceDiagram
  participant C as Client
  participant S as Slack server
  participant DB as Session DB

  Note over C,S: Initial state: session_cookie(t=100), DB=100

  C->>S: Request with session_cookie(100)
  S->>S: Decide to refresh timestamp
  S-->>C: Set-Cookie: session_candidate(200)
  Note over S,DB: DB is NOT updated yet

  C->>S: Next request with session_cookie(100) + session_candidate(200)
  S->>S: Promote candidate to session
  S->>DB: Write DB=200
  S-->>C: Set-Cookie: session_cookie(200) (and clear/rotate candidate)
```

**📄 Why it’s idempotent:** if any response is lost, the server can re-send the candidate or re-send the promotion headers; the next request “picks up where it left off.”

**🧠 The underlying invariant:**  
Only advance the server’s “truth” (DB timestamp) after the client has proven it persisted the new truth (by echoing it back).

### 4.5 Handling “chatty client” race conditions

**📄 Problem:** Slack clients can send many requests in quick succession. If request #1 updates DB to \(t'\) while request #2 is already in flight with \(t\), request #2 would look “stale” and trigger a false alarm.

**📄 Slack mitigation:** ignore timestamp mismatches for requests in the tiny window “immediately after” a DB update (i.e., tolerate in-flight requests).

**🧠 Tradeoff:** this creates a small detection blind spot, but:

- attackers can’t reliably time it, and
- attackers can’t “probe” repeatedly without eventually being detected when a request lands outside the window.

### 4.6 Risk-level measurement and alerting

- **📄 Slack combines multiple signals** (timestamp mismatch + device/network signals like IP) to estimate probability and assign **low/medium/high** risk.
- **📄 Only “high risk” detections are sent to the audit log**, so admins can ingest them into SIEM tools (Splunk/ELK) and correlate.

## 5. Deep dive — internals

### 5.1 Modeling “session forking” precisely

**🧠** A session cookie being replayed is fundamentally: *two principals present the same bearer credential at different places in time/space*. Your server can’t see “the cookie file,” only its **presentations**.

Slack’s timestamp technique turns “presentations” into a partial order:

- “latest” presentation updates the timestamp.
- any later presentation with an older timestamp proves a fork.

This is analogous to:

- a **monotonic counter** stored on the client, and
- a canonical “latest seen” counter stored on the server.

### 5.2 Why the two-phase cookie update matters

**🧠** Without two-phase promotion you can get:

- **false positives** (server advanced; client didn’t receive update),
- **hard-to-debug oscillations** (multiple devices alternately “win”).

Two-phase promotion is essentially a lightweight, HTTP-friendly form of:

- **prepare** (candidate cookie),
- **commit** (DB update after ack).

### 5.3 What this technique does *not* tell you

**📄 From the source:** Based on the last access time, Slack can’t tell which side is legitimate—only that multiple copies exist.

**🧠** That means any automatic remediation must be chosen carefully:

- invalidate the session → you kick off both legitimate user and attacker,
- keep session valid → attacker may continue.

Operationally, the audit log + admin investigation is a conservative first step.

## 6. Scaling & performance math

**📄 From the source:** Slack is real-time and “chatty,” so doing a DB read on every request would be significant.

**💭 Hypothetical math (explicitly not Slack numbers):**

- Active users at a moment: \(U = 500{,}000\)
- Requests per active user per minute: \(r = 30\) (websockets + polling + UI interactions can be noisy)
- Total request rate: \(U \cdot r / 60 \approx 250{,}000\) req/s

If the detection required a DB read per request, that’s ~250k reads/s (before cache misses, replication overhead, etc.). Even with caching, this is a big cost.

**📄 Slack’s optimization:** if the cookie timestamp is **recent**, they can skip the DB read because:

- the server itself set that timestamp recently, and
- a fork would likely already have been detected when the stale cookie was presented.

**🧠 General pattern:**  
Use *cheap local checks* on the hot path, and defer *expensive authoritative checks* until the credential ages past a threshold.

## 7. Design decisions & alternatives

### Why “rotate and compare timestamps” vs binding sessions to a device

- **Pros (timestamp approach):**
  - works without a strong “device identity” primitive,
  - detects replay even if attacker has the cookie bytes,
  - can be tuned (refresh cadence, risk thresholds).
- **Cons:**
  - can’t identify the legitimate device,
  - requires careful race handling,
  - still depends on reliable cookie setting.

**🧠 Alternatives you might consider (with tradeoffs):**

- **Device-bound credentials** (e.g., platform keys / secure enclave): strong security, but hard cross-device UX, hard browser portability, and requires client investment.
- **mTLS client certs**: strong, but operationally heavy for consumer endpoints; breaks many client environments.
- **Short-lived tokens + refresh tokens**: reduces replay window, but still needs detection, and can increase auth churn.
- **Behavioral anomaly detection** (geo velocity, UA changes): helps, but often noisy and can be gamed; also needs careful privacy posture.

## 8. Failure scenarios & operations

| Failure / edge case | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **Client misses Set-Cookie** | timestamp mismatch spikes without other signals | false positives | two-phase candidate+promotion | require client ack before DB update |
| **Burst of parallel requests** | mismatches right after refresh | false positives | ignore tiny post-write window | idempotent promotion + race window |
| **IP changes (VPN/mobile)** | IP correlation breaks | more uncertainty | rely on other signals | treat IP as probabilistic feature |
| **DB/cache outage** | detection can’t read authoritative ts | reduced detection coverage | fail open (no alert) or degrade mode | caching + circuit breakers + SLOs |
| **Attacker keeps session “fresh”** | fork detected when legit returns | still triggers eventually | admin action / future auto-invalidation | additional signals (UA/device, velocity) |

**🧠 Operational advice:** roll out detection in “alert-only” mode first, measure false positive rate, then consider automated invalidation only for high-confidence detections.

### 8.1 Rollout approach (from Slack)

- **📄 Slack worked closely with pilot customers** to calibrate expectations: anomalies are “unexpected” signals, not proof of malicious behavior.
- **📄 Slack used pilot rollout data** to identify noise sources and improve the system (notably the two-phase cookie update).
- **📄 Delivery mechanism:** high-risk events are emitted to the **audit log**, which customers can ingest into SIEM tools such as Splunk or ELK for correlation.
- **📄 Future direction:** automatically invalidating sessions for high-risk detections (signing out both legitimate user and attacker).

## 9. Critical evaluation

- **Strength:** Slack treated correctness issues (client not storing cookies, request races) as first-class; that’s what makes this usable in production.
- **Strength:** The two-phase cookie update is a clean way to turn HTTP’s lossy response delivery into an eventual ack protocol.
- **Risk:** IP-based correlation can be brittle in modern networks; it’s useful for noise reduction but should not become a hard gate.
- **Next step (📄 from the source):** automatic invalidation for high-risk detections is plausible, but must be tuned to avoid widespread user disruption.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Describe it as **turning session replay into a state machine** with explicit invariants:

- server and cookie share a monotonic “last access” counter,
- mismatch implies a fork,
- two-phase update prevents server/client divergence,
- risk scoring determines action (audit vs invalidate).

### Follow-up questions with model answers

- **Q: Why not just reduce session duration to near-zero?**  
  **A:** It’s a blunt tool. It hurts UX and doesn’t tell you *when* compromise happens; detection enables targeted response.

- **Q: Why do you need the candidate cookie?**  
  **A:** Because Set-Cookie isn’t an ack. The candidate cookie makes the next request serve as an acknowledgment that the client stored the new value.

- **Q: What if an attacker steals the newest cookie value repeatedly?**  
  **A:** The technique detects *forking*, not theft itself. If the attacker continuously steals the freshest cookie, you need additional device signals or endpoint hardening.

- **Q: What’s the biggest scaling risk?**  
  **A:** A DB read on every request. The design must short-circuit most requests and only hit storage when necessary.

### Common mistakes

- assuming Set-Cookie “must have worked”
- not handling in-flight requests (false positives at scale)
- treating IP as identity rather than a weak signal

## 11. Key insights & reusable patterns

- **Web security problems often become consistency problems at scale.**
- **Two-phase updates** (candidate → promotion) are a powerful primitive when clients may miss responses.
- **Hot-path performance** matters for “chatty” apps; design for “mostly local checks.”
- **Alerting first, automation later** is the safe rollout pattern for anomaly detection.

## 12. Common misconceptions

- **“HttpOnly/Secure/SameSite prevents cookie theft.”**  
  **🧠** They help against XSS/CSRF and network exposure, but malware on the device can still steal cookies.

- **“A mismatch means attacker.”**  
  **📄** Slack saw many legitimate causes; detection must be probabilistic and robust to noise.

## 13. Revision cheat sheet

- **Goal**: detect session forking (same cookie used in two places).  
- **Signal**: `cookie_ts` vs `db_ts`.  
- **Reliability**: two-phase update via `session_candidate` + promotion on ack.  
- **Race handling**: tolerate in-flight requests around DB updates.  
- **Performance**: skip DB reads for “fresh” cookies; read DB only when cookie ages out.  
- **Action**: risk-score and emit audit log events for high risk.

## 14. Self-test questions

1. Why does “timestamp in cookie + timestamp in DB” detect session forking?
2. Why is Set-Cookie not enough to safely update DB state?
3. How does the candidate-cookie promotion reduce false positives?
4. Why do “chatty clients” create race conditions here?
5. What would you add if you needed to identify which side of the fork is legitimate?

<details><summary>Answer</summary>

1. Because only one “latest” timestamp should exist; presenting an older timestamp after the DB moved forward proves multiple copies exist.  
2. Because the response can be lost or not persisted (sleep, crash), so you don’t have an acknowledgment that the client stored the update.  
3. It delays the DB update until the client echoes the candidate back, acting as an ack.  
4. Parallel requests can arrive with older cookies after a newer request updates DB, producing transient mismatches.  
5. Some notion of device binding or stronger device signals (platform keys, attestation, or robust device fingerprints) plus re-auth challenges.

</details>

## References

- Slack Engineering: [Catching Compromised Cookies](https://slack.engineering/catching-compromised-cookies/)
- OWASP: [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- OWASP: [Cookie Theft Mitigation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cookie_Theft_Mitigation_Cheat_Sheet.html)

