# Resume Source Brief — Kankan Jana, Nike (Jun 2025 – Present)

> **Instructions for the AI model reading this file**
> 1. This is the complete, verified record of the candidate's work at Nike. Use it to write resume bullets and interview talking points for **FAANG-level senior or lead roles**.
> 2. Every number has an **evidence type**: PROD (production), LOAD (load test), CODE (in code), COMMIT (from a commit message), DECISION (design decision), TARGET (design goal), PROJECTED (gain calculated from production data for a designed-but-not-built change; see Section 5), POC (prototype). Wording rules:
>    - **LOAD:** say "in load testing".
>    - **COMMIT:** say "about" or "up to".
>    - **TARGET:** never present it as a result.
>    - **PROJECTED:** say "designed to…, projected to…". Never say "reduced" or "achieved".
>    - **POC:** say "prototyped".
>    - **DECISION:** can be claimed as design work ("designed", "chose X over Y") even if not built.
> 3. Items marked **TEAM** were built mainly by teammates. Do not claim them as the candidate's.
> 4. Write in plain language a non-Nike reader understands. Avoid internal names unless explained (see the glossary).
> 5. Don't use the numbers listed under "Do not use" in Section 7.
> 6. The candidate asked to **omit unimpressive scale numbers** (e.g., ~500 material events/day, 31 materials/s). Use rates, ratios, and before/after instead.
> 7. Keep **API-first** and **event-driven** as **separate** bullets. Interviewers ask about them separately.
> 8. **[CONFIRM]** marks a fact the candidate hasn't confirmed yet. Leave it out of the resume, or ask the candidate (Section 8). Never fill it with a made-up number.
> 9. Items marked **"only claim if raised/built"** or **IN PROGRESS** (1.10 alerting extensions, 1.11 cutover review, 2.10 shared-library fix) are the candidate's analysis. Use them only after the candidate confirms they were shared or adopted. Otherwise use them as interview talking points ("what I'd do").
> 10. **Never claim other people's work.** The cutover plan in 1.11 is the **principal engineer's**; only the review of it is the candidate's.

> **What to produce from this file**
> - **Resume:** 5–7 Nike bullets, each ≤ 2 lines, in the form "action + what + measurable result". Suggested mix:
>   - 1 root-cause/data (1.1).
>   - 1 API-first system of record (1.2).
>   - 1 event-driven pipeline (1.3).
>   - 1 migration (1.4).
>   - 1 access control and cross-team delivery (1.5 + 1.8).
>   - 1 reliability, alerting or cutover readiness (2.2 / 1.10 / 1.11).
>   - 1 product or business (2.6 supplier, costing, or 1.7 COO prototype).
> - **Summary line:** 1–2 sentences naming the strongest themes: system of record, event-driven, migration off a legacy system, cross-team.
> - **Interview prep:** one STAR story per row in Section 6, using the "How to tell it" text in each item.
> - **Level signal:** the strongest lead-level evidence is in 1.1, 1.2–1.4, 1.8, 1.10 and 1.11. Senior-level depth is in Section 2.

> **Section map**
> - **0:** context and glossary.
> - **1:** lead-level items:
>   - 1.1–1.7 design and direction.
>   - 1.8 cross-team access control and unblocking juniors.
>   - 1.9 documentation.
>   - 1.10 alerting and runbooks.
>   - 1.11 cutover plan review.
> - **2:** senior-level items.
> - **3–4:** mid-level and junior-level items (don't headline).
> - **5:** projected gains for designed-but-not-built work (5.15 is alerting).
> - **6:** best interview stories.
> - **7:** number rules (use / do not use).
> - **8:** open items to confirm.

---

## 0. Candidate and context

- **Name:** Kankan Jana.
- **Role:** Senior Software Engineer, Nike, Bengaluru, Jun 2025 – Present. 9+ years total experience.
- **Team:** 10 engineers. The candidate acted as design lead (wrote the architecture, technical design, data model and access-control designs). Resume wording: "as design lead on a 10-engineer team".
- **Education:** M.Tech CS, IIT Madras. GATE 99.64 percentile.
- **Team domain:** product creation, specifically materials (fabrics, leathers, foams, and so on, used in Nike shoes, apparel, and equipment) and their suppliers, prices, and colors.
- **Business problem:**
  - Nike's material data lived in a legacy product-lifecycle system, **PCX** (FlexPLM on Oracle).
  - The team's platform was only a **read-only copy**, fed by change events through a slow multi-step pipeline.
  - The business needed users and external suppliers to **create and edit materials directly**, and to **move ownership of the data off PCX**.
- **What the candidate did overall:**
  - Analysed the legacy system with production data.
  - Designed the replacement system (**Material Management**) and its event-driven pipeline.
  - Planned and built the staged migration off PCX.
  - Built access control, supplier management, publishers, data contracts, reliability fixes, and frontend features.
- **Tech stack:**
  - AWS Lambda, API Gateway, DynamoDB (single-table), SQS, SNS, OpenSearch Serverless, Step Functions, EventBridge, CloudWatch, Secrets Manager.
  - Kafka (Nike's streaming platform), AWS CDK, Serverless Framework.
  - TypeScript and Node.js, React (frontend), JMeter, Splunk.
- **Commit footprint (non-merge commits):**
  - API: 352 (top author).
  - Publishing: 235 (~49.7K lines added).
  - Frontend: 295.
  - Material Management: 129 (#4 contributor).
  - Integration: 84. Search-index templates: 64. Event ingest: 28. Smaller repos: ~70.

### Glossary (translate these in resume text)
| Internal term | Plain meaning |
|---|---|
| PCX / FlexPLM | Legacy product-lifecycle system (Oracle), the old source of truth |
| Material Management (MM) | The new system of record the candidate designed |
| Gold table | Legacy DynamoDB table that existing systems read from |
| AOSS / OpenSearch | The search cluster (AWS OpenSearch Serverless) |
| `allmaterials` index | The main search index users query (one combined document per material) |
| NSP | Nike's Kafka streaming platform for downstream consumers |
| NES / CPI entitlements | Nike's entitlement (permission) service |
| PDH | Product data hub (a downstream system) |
| Supplied material | A material as offered by a specific supplier/factory, with its own prices and colors |
| BOM | Bill of materials (the parts a material is made of) |
| Palette / Creation Zone | Curated collections of materials that product teams use for a season or sport |
| Taxonomy | Shared schema service defining which fields each material type has |

---

## 1. LEAD-LEVEL WORK (design, direction, cross-team)

### 1.1 Production root-cause analysis that set the redesign direction
- **Level:** Lead · **Complexity:** Very high · **Interview worth:** 5/5 · **Status:** Done.

**Problem:** Users complained that a newly created material took minutes to appear in search, and the search cluster threw errors. The team's instinct was to add search capacity.

**What was done**
- Collected 31 days of production data (Mar 6 – Apr 5, 2026):
  - Splunk: end-to-end latency per event.
  - CloudWatch: Step Function durations, SQS queue age, search-cluster write/read rates, errors, latency, and compute units at 5-minute granularity.
- Broke the delay down stage by stage and compared error days with capacity usage.
- Wrote the findings into the design docs as the "Production Evidence" section.

**Findings and achievements (all PROD)**
- **Latency:**
  - A new material took **135 s on average, 312 s at p95**, to reach the search index.
  - Measured compute (Step Functions 1–3 s, search write 125–400 ms) explained only ~5 s. **~130 of the 135 s was waiting between pipeline steps.**
  - Quiet weekends (46–85 events/day) were just as slow (125–141 s), proving the delay was **structural, not load-related**.
- **Search-cluster errors:**
  - **Write errors on 28 of 31 days**, with error rate ≥ 1% on 11 days. Worst day 865 errors (**8.1%**).
  - Read errors on 25 of 31 days.
  - Write latency spikes above 10 s on 20 of 31 days.
- **The cluster used only 10–12% of its capacity limit.** On the worst error day its indexing capacity **never scaled up at all**.
  - Conclusion: errors came from **sudden write bursts (up to 265–273 writes/s) arriving faster than auto-scaling reacts**, not from lack of capacity. **This stopped an expensive wrong fix** (buying capacity) and led to rate control instead.
- **The worst 90-minute update delays were retries, not backlog.** Each was exactly 1×, 2× or 3× the 30-minute queue visibility timeout, with a maximum of 3 attempts. This drove a new retry design (see 1.3).
- **Wasted work:**
  - ~25% of events were duplicates (one material fired 36 times in 10 minutes).
  - Each rebuild of the search document read the search cluster 4–8 times.

**Why lead-level:** Turned a vague complaint into measured root causes, prevented a wrong investment, and set the direction for the whole redesign.

**Interview talking points**
- "Before proposing anything, I measured where the 135 seconds went. Compute was 5 seconds; the rest was waiting."
- "Errors happened at 10% capacity, and on the worst day the cluster never scaled. So the fix was controlling the input rate, not adding capacity."
- "The 90-minute outliers were exact multiples of the 30-minute retry timeout. They were failed retries, not a backlog."

---

### 1.2 Architecture of Material Management (API-first system of record)
- **Level:** Lead · **Complexity:** Very high · **Interview worth:** 5/5 · **Status:** Shipped (core).

**Problem (legacy design)**
- PCX was the only writer. The platform was a read-only consumer: PCX change events, then 7 Step Function workflows, then an append-only DynamoDB table, then 15 SNS topics, then SQS, then Kafka and search.
- **Reads:** reading a material's current state took **3 database calls**.
- **No concurrency control:** two concurrent updates silently lost one.
- **Every update** rewrote a 50–200 KB JSON blob.
- **Field mapping** lived in a 6,400-line config duplicated across 3 services.
- **Fan-out:** reference-data changes fanned out to thousands of messages with no limit, and publish failures were silent.

**What was done**
- Designed **Material Management**, the new system of record with full create, read, update, delete for materials, supplied materials, prices, and colors.
- Wrote the full design set:
  - architecture (two versions), technical design document, data model, supplied-material BOM data model;
  - operational resilience;
  - migration strategy;
  - legacy architecture analysis.
- Documented **42 design decisions and risks**, each with alternatives, trade-offs, and residual risk. Key ones:
  - **DynamoDB over Aurora/PostgreSQL.** Eight trade-offs written down: unknown future queries, no ad-hoc SQL, no schema enforcement, no foreign keys, hot partitions, 100-item transaction limit, reporting, and the cost of migrating later. Also named the **signal that DynamoDB would be the wrong choice** (frequent cross-material joins at write time) and the **escape hatch** (add Aurora as a targeted read model, not a replacement).
  - **The database is the only hard dependency.** If search or messaging is down, creates and updates still succeed. A degradation hierarchy and an outage blast-radius table document what keeps working.
  - **Search-then-fetch.** Search returns only IDs and facets; the database returns the actual records, so users never see stale data.
  - **Routing by parameter.** ID lookups go straight to the database and supplier lookups to an index. Only keyword/filter searches touch the search cluster, so most reads never use it.
  - **SLOs with error budget:**
    - write availability 99.9% (~43 min/month budget);
    - database-path reads 99.95%;
    - search-path reads 99.5% (no public AWS SLA);
    - create-to-searchable under 10 s at p95.
  - **Performance targets:** create/update under 500 ms p95, database search under 50 ms, search-plus-fetch under 200 ms.
  - **Service-to-service authentication:** never forward the user's token to other services, because it expires mid-flow and async jobs don't have one. Instead use OAuth2 client credentials, cache tokens until shortly before expiry, rotate secrets automatically, use least-privilege scopes, and carry user identity as data.
  - **Organizational risk:** other teams were starting to use the platform as their primary material source. Proposed a consumer onboarding process and per-client rate limits.
  - Tracked **7 resolved and 7 open decisions** explicitly.
- **Technology:**
  - API Gateway + Lambda (81 Lambda functions in the service), DynamoDB, CDK.
  - Taxonomy-driven validation replaced the 6,400-line config (the taxonomy service itself is TEAM).

**Achievements**
- Users got **direct create and edit for the first time** (the old system was read-only).
- The API grew from **59 to 90+ REST endpoints** (CODE).
- A documented architecture that other teams build against.

**Why lead-level:** Set the architecture for a multi-team platform, and every decision is tied to a measured problem and a rejected alternative.

---

### 1.3 Event-driven indexing pipeline and reliability design
- **Level:** Lead · **Complexity:** Very high · **Interview worth:** 5/5.
- **Status:** Core flow shipped. Two-queue split and the new retry strategy are designed, not yet in production config.

**What was done**
- **New flow:**
  1. The API saves to the database first.
  2. It publishes one event to a single shared topic (replacing 15 topics).
  3. Subscribers update the search index and other systems asynchronously, reading from the database rather than from search.
  - This removed the old loop where the search document was rebuilt by reading the search cluster.
- **Fewer hops:** the path from creation to searchable went from **~10 to 4**.
- **Queue design (DECISION):**
  - SQS has no priority, and a 200K-message bulk re-index could starve real-time creates for hours.
  - Compared **9 AWS patterns**: ECS/Fargate consumers, ECS with scale-to-zero, SQS FIFO, Amazon MQ, a Step Functions router, EventBridge Pipes, DynamoDB as a queue, and Kinesis.
  - Chose **two standard queues with separate concurrency limits** (real-time gets twice the slots).
  - Documented when ECS would be better: jobs over 15 minutes, stateful processing, or more than 3 priority tiers.
- **Retry design (DECISION):**
  - When the search cluster throttles, the Lambda pushes the message back with short, growing delays (30 s → 60 s → 120 s → 240 s) and exits, instead of sleeping.
  - This frees capacity and removes the 90-minute retry tail found in 1.1. After 5 failures the message goes to a dead-letter queue.
- **Recovery and observability (DECISION):**
  - Compared scheduled automatic redrive (gated on search health), an admin-triggered redrive, and a hybrid. Chose the hybrid, which escalates after 3 failed cycles.
  - Correlation ID end to end, and 6 alarms (dead-letter depth, queue age, search error rate, Lambda errors, reprocess backlog, redrive failures).
- **Instant feedback (DECISION):** the creating user sees the new material immediately; it's saved locally and merged into search results until indexed.

**Achievements**
- **Create-to-searchable: 135 s (PROD) → ~3 s (LOAD).**
  - The new figure is measured all the way to a hit in the main `allmaterials` search index.
  - The old figure stopped at an earlier index, so the real old delay was longer.
- **Load test** (LOAD, test environment, Apr 21, 2026):
  - 22,673 requests at **99.99% success** with **370 concurrent users**.
  - 100 full create → update → delete cycles with zero errors.
  - Every material was found in search within 60 s.
  - Indexing got *faster* under heavier load because Lambdas stayed warm.
- **Existing consumers kept working without changes,** because the new pipeline writes the same legacy table and search index they already read.

---

### 1.4 Staged migration of data ownership off PCX
- **Level:** Lead · **Complexity:** Very high · **Interview worth:** 5/5.
- **Status:** Shipped. *Candidate to confirm whether the final PCX cutover is complete in production. If not, use "am removing".*

**What was done**
- **Strategy (DECISION):**
  - Compared three options:
    - **A, clean cutover:** needs PCX to stop writing, and loses in-flight changes.
    - **B, brief coexistence with reconciliation:** chosen.
    - **C, long coexistence with a bridge:** two sources of truth, and PCX could overwrite user edits.
  - **Constraint surfaced:** PCX would not support two-way sync, so the cutover had to be agreed as a business-process change.
- **ID decision (DECISION):**
  - Kept all existing material IDs and started new IDs at 500,000. The legacy max was ~267K, leaving a ~233K gap.
  - Rejected an `MM-` prefix because every consumer would need permanent string/number branching and index sort behaviour would change ("branching is forever").
  - Wrote counter-seeding rules per entity type.
- **Build (CODE):**
  - **Phase 1:** a **one-way live sync** that kept Material Management current with PCX while both ran side by side. Implemented as a migration consumer with a 67-field mapping, plus **reconciliation** to catch missed updates.
  - **Phase 2:** made **Material Management the source of truth** and removed the PCX dependency, with a data-source switch per environment (production reads from the search index).
- **Verification (CODE):**
  - A tool compares each material **field by field across 3 stores**: the search index, the legacy table, and the new table.
  - It has dry-run, guarded (skip if the new row is newer) and replace modes, and is **blocked from running against production**.
  - It found real field gaps before cutover.
  - Also: a 7-point validation checklist (counts, sampled fields, child records, ID counters, search rebuild, reads by both ID types, field counts).
- **Rollback:** the legacy table is never modified, so the migration can be truncated, fixed and re-run.

**Achievements**
- **~200K materials** migrated with **no downtime**.
- **No downstream system had to change IDs.**
- Verified field by field.

---

### 1.5 Access control: entitlements built, attribute-based model designed
- **Level:** Lead · **Complexity:** Very high · **Interview worth:** 4/5.
- **Status:** Division-level role-based access **shipped**. Hierarchy and field-level ABAC **designed, not built**.

**Problem found:**
- Anyone with Footwear access could see and edit **every** Footwear material type.
- Pricing, color, and palette fields had no separate permissions.
- An existing policy hook was unused.

**What was done**
- **Design (DECISION):**
  - **Option A, resource per hierarchy:** ~34 new resources and policies, already using 40 of the 50-resource batch limit.
  - **Option B, ABAC:** **1 generic resource**, with prefix matching on the material's hierarchy path so new sub-types inherit access automatically. Custom actions for sensitive fields (`READ_PRICING`, `WRITE_PRICING`, `READ_COLOR` …).
  - **Final design:** a two-call check. The first call is a batch division gate; the second is a per-material hierarchy check after loading the record. It covers **185 material hierarchies across 6 divisions**, taken from production data (~95K Footwear, ~140K Apparel, ~4.6K Bags & Equipment materials).
  - Planned 6 custom actions, ~36 new AD groups and ~16 policy statements, plus a full test plan.
  - Documented downsides: the second call is sequential, batch results are matched by array index, the frontend can't pre-resolve hierarchy permissions, and debugging is harder.
- **Build (CODE):**
  - Role-based entitlements per AD group, scoped by division, enforced through Nike's entitlement service on **52 of 81 Lambda handlers**, with a service-to-service bypass for internal callers.
  - **Sole author** of the permissions module (7 files, ~660 lines) and main author of the access-control middleware.
  - Frontend: replaced AD-group checks with entitlement checks for **all 12 resources in one batch call**.
  - **Second service:** you're the top author (12 of 23 commits) of the same permission layer in the Materials API (`withAccessControl`), used in **74 API handler files**.
  - **Tests:** 93 unit tests on the permissions client, 42 integration scenarios across 16 permission profiles (including the service-to-service bypass and 401/403 cases), and recorded test evidence for backend and frontend.

**Achievements:** Division-scoped security across the whole service and frontend, plus a reviewed design for hierarchy- and field-level control.

---

### 1.6 Cross-team data contract for hierarchical palettes
- **Level:** Lead · **Complexity:** High · **Interview worth:** 4/5 · **Status:** Shipped.

**What was done**
- **Requirements and contract:** wrote the requirements and data contract (Confluence: "Creation Zones & Sports Palettes — MHL requirements and Data Contract") that let product teams nest palettes into sections and subsections. Apparel users said this gap was blocking palette adoption.
- **One shape everywhere:** the same tree is what the **frontend API returns** (implemented by a teammate after the contract) and what **Kafka publishes** to downstream reporting.
- **Publishing design (DECISION):** compared sending only changes (deltas) with sending the whole tree, and chose the whole tree.
- **Build (CODE):** edits are collected for 5 minutes and the full palette is published once, deduplicated per palette.

**Achievements:** One contract served the frontend, the API, and downstream reporting. Consumers get a complete, consistent copy instead of stitching many small events together.

---

### 1.7 "Fewer, Better Materials" prototype presented to the COO
- **Level:** Lead (business influence) · **Complexity:** High · **Interview worth:** 3/5.
- **Status:** **Prototype only (POC branches, not merged).**

**What was done**
- **Similarity search:** vector embeddings plus kNN search that suggests existing materials instead of creating new ones (top 150 candidates, supplier-country filter, cached results).
- **Budget optimizer:** framed as a multiple-choice knapsack problem; it picks the cheapest combination of parts within a cost target.
- **Cost-breakdown API:** breaks down a material's bill of materials.

**Achievement:** Presented to the COO as a way to cut duplicate materials and cost. Wording: "prototyped and presented".

---

### 1.8 Cross-team delivery and unblocking engineers (flagship example: access control)
- **Level:** Lead · **Complexity:** Very high · **Interview worth:** 5/5 (this is the "influence without authority" story FAANG lead loops look for).
- **Status:** Documentation, tests and the role-based layer are shipped. ABAC rollout is planned.

**Why this matters:** Access control can't be built by one team.
- **IAM** creates AD groups.
- **The entitlements team** registers resources and writes policies.
- **Business role owners** decide who can touch which materials and fields.
- **Backend and frontend** enforce it.

Without a shared plan, each handoff becomes meetings and waiting. The candidate turned it into self-serve documents, so every team, and junior engineers, could act without waiting on him.

**What was done (all artifacts exist)**
- **Translated business rules into policy.** Turned the product team's spreadsheet into exact policy definitions for each role:
  - The spreadsheet holds the role → hierarchy access matrix (create/read/update per path) and the "Definition" sheet of field groups.
  - The output is 18 role definitions (9 existing roles to update, 9 new), covering 185 material hierarchies. For example, Material Developer gets 43 paths, Palette Admin 26, MSO 19, Engineering 15, Packaging 13.
  - Field ownership: Pricing owns pricing and effectivity, Palette teams own palette assignment, Color Dev owns color, and UOM is locked to the sourcing process.
- **Intake forms for other teams:**
  - An **AD Group Intake Form** for IAM: up to 54 groups (9 roles × divisions × 2 environments).
  - A **Policy Intake Form** for the entitlements team: 1 resource, 6 custom actions, ~14–16 policy statements.
  - They could execute without design meetings.
- **Delivery plan by team:**
  - IAM: 2–3 days.
  - Entitlements: 1 day to register, 3–5 days for policies.
  - Backend: 5–7 days.
  - Frontend: 3–5 days.
  - About 2–3 weeks in total, with the first three teams able to work **in parallel**.
- **Onboarding documents for engineers (~4,000 lines across 10 docs):**
  - **How it works today:** an 8-step request flow, from API Gateway through middleware to the entitlement call, the permission map and the handler-level division guard, plus a file reference map. A new engineer can trace any request.
  - **Options:** the options comparison (A vs B) with pros, cons, risks and effort; the existing-vs-new tables; and an NES service deep dive (API, policy structure, operators).
  - **Code changes summary:** which files change and how big each change is, so work can be split into small tickets.
- **A test approach that doesn't need real AD groups:**
  - **Frontend:** 14 mock permission profiles (full admin, division admin, read-only, palette-only, mixed cross-division, no access, and so on) switched with one setting.
  - **Backend:** 16 profiles and 42 scripted integration scenarios that run without a server, plus a live-API test script that reports pass/fail.
  - Anyone, including QA and junior engineers, can verify all roles locally.
- **Evidence:** recorded test results (curl commands, responses, pass/fail) for backend and frontend.

**Achievements (verified)**
- One permission design used by **2 services** (52 of 81 Material Management handlers and 74 Materials API handler files) and the frontend.
- **4 engineering teams plus business role owners** working from the same documents.
- **93 unit tests plus 42 integration scenarios** guard the permission logic.

**Projected / estimated gains** (state as estimates; the candidate must confirm the bracketed items)

| Gain | How it's derived | Confidence |
|---|---|---|
| Calendar time ~2–3 weeks instead of ~4 weeks one team after another | Sequential sum of the per-team estimates is ~15–21 working days. With IAM, entitlements and backend in parallel, the longest chain is ~8–12 days plus frontend. | Medium (from the plan) |
| Role testing in seconds instead of days | Real testing needs AD-group membership changes through IAM (typically days per change). A mock profile switch is a one-line change and a refresh, across 14 profiles. | Medium |
| Fewer clarification meetings with the entitlements team | Intake forms carry exact resource names, actions and attribute arrays | Low (qualitative; confirm) |
| New engineers productive on access-control tickets faster | The 8-step flow doc, file map and code-change table | **[CONFIRM: how many engineers used the docs or picked up tickets? e.g. "2–3 engineers"]** |

**How to tell it (STAR):**
- **Situation:** Access was division-wide, and pricing and color had no protection. Four teams were involved.
- **Task:** Get to least-privilege access without four teams blocking each other.
- **Action:**
  - Mapped the business spreadsheet to 18 role policies and compared two access models.
  - Wrote intake forms and a per-team plan.
  - Shipped the role-based layer in 2 services with 135 tests.
  - Gave every engineer a mock-profile test setup and step-by-step docs.
- **Result:** Division-scoped security in 2 services and the frontend, a 2–3 week cross-team plan for ABAC, and engineers able to test and extend access control without needing special AD groups.

**Resume lines (pick one)**
- "Led access-control design across 4 teams (IAM, entitlements, backend, frontend). Translated the business role matrix into 18 role policies over 185 material hierarchies, and shipped division-scoped entitlements in 2 services, guarded by 135 tests."
- "Wrote the access-control playbook (intake forms, request-flow guide, 14-profile mock test setup) that let IAM, the entitlements team and junior engineers deliver in parallel without special AD access."

---

### 1.9 Documentation that unblocks other engineers (broader pattern)
- **Level:** Lead (enablement) · **Complexity:** Medium · **Interview worth:** 4/5 when combined with 1.8.

**Artifacts the candidate produced**
- **Design docs:** architecture v1/v2, technical design, data model, BOM data model, operational resilience, migration strategy, legacy analysis.
  - Each decision has alternatives and reasoning, so engineers can extend the system without re-litigating choices.
  - Includes a "when ECS would be the better choice" section for future teams.
- **Production evidence packs:** raw CloudWatch and Splunk data with metric definitions **and the exact CLI and Splunk queries**, so anyone can re-run the analysis.
- **Operational scripts:** migration-progress and retry/throttling CloudWatch scripts, and the 3-store migration verification tool with a safe dry-run default and production blocked. Engineers can investigate safely.
- **The palette data contract** in Confluence, which product, frontend and reporting teams all built against.
- **[CONFIRM authorship]** `ddd-and-folder-structure-guide.md`: a junior-friendly guide to domain-driven design with plain examples (pizza order = aggregate) and a "Developer Day" test. It walks through where code goes for 3 typical tasks (new endpoint, bug fix, switching SNS to EventBridge). If the candidate wrote it, it's a strong mentoring artifact.

**What to say in interviews:** "I write the doc that lets someone else do the next step without me: intake forms for partner teams, step-by-step flows and mock test setups for engineers, and queries anyone can re-run." Then give one concrete example from 1.8.

**[CONFIRM]** Add real people outcomes if true. Examples: "onboarded N engineers using these docs", "a junior engineer implemented X from the code-change table", "the entitlements team created the policies from the intake form without design meetings". These are what interviewers probe; don't invent them.

---

### 1.10 Alerting and runbooks a junior on-call engineer can act on
- **Level:** Lead (operational excellence plus enabling others) · **Complexity:** High · **Interview worth:** 4/5. It answers "how do you know your system is healthy?" and "how do you make on-call sustainable?"
- **Status:** The alarms, SLOs and redrive are **designed** in the TDD and the operational resilience doc, but **not yet in infrastructure code**. The review and the extensions below came out of this analysis; only claim them once you've added them to the TDD or built them.

**Today (verified in code)**
- **39 dead-letter queues** with **0 CloudWatch alarms** defined in any repo's infrastructure code:
  - 35 in the publishing service's queue template.
  - 3 in Material Management: sustainability, material testing, price upload.
  - 1 in the Materials API: audit stream.
- The only Slack notifications in the pipelines are Jenkins "deploy started/finished".
- A shared `pdp-observability-<stage>-slack-notify` SNS topic exists, but the support API's Slack publish calls are commented out.
- The legacy analysis already lists this as a flaw: "DLQs exist but no alerting dashboard → failed messages accumulate unnoticed."
- **[CONFIRM]** Whether alarms exist outside these repos (for example a central observability team's stack).

**Designed (TDD sections 12–13 and the operational resilience doc)**
- **6 alarms:**
  - DLQ depth > 0.
  - Creation queue age > 30 s.
  - Search error rate > 1% over 5 min.
  - Indexing Lambda errors > 0.
  - Reprocess backlog age > 5 min.
  - Auto-redrive failed 3 cycles in a row.
- **6 health metrics** (queue depth and age, DLQ count, Lambda errors and duration, search latency, 4xx vs 5xx).
- **A correlation ID** from API Gateway through to the search write, so one CloudWatch query traces a material end to end.
- **5 SLOs:**
  - Writes 99.9%, which gives about 43 min/month of error budget.
  - Database reads 99.95%.
  - Search reads 99.5%.
  - Created → searchable < 10 s at p95.
  - Creator sees the material instantly.
- **Hybrid DLQ redrive:** automatic every 15 min, gated on search health, plus an admin API.

**Strict review: replaying the designed alarms on last March's production data** (computed from the daily CloudWatch tables)

| Designed alarm | Would have fired on legacy traffic | Verdict | Recommended change |
|---|---|---|---|
| Search write error rate > 1% over 5 min | **At least 9 of 31 days** (days with a daily average above 1%). Those days held **76% of write errors** (2,003 of 2,632). | Good signal | Keep. Page only if it fires 2 of 3 periods in a row. |
| Indexing Lambda errors > 0 | Search write errors on **28 of 31 days**, so a page almost every day | **Alert fatigue** | Make it a Slack/ticket alert, or switch to a rate (> 1% of invocations) |
| Reprocess backlog age > 5 min | Max age above 5 min on **10 of 11** sampled days (average above 5 min on 6 of 11) | Would also fire during every **planned** re-index (200K at ~50/s ≈ 1 h) | Mute during planned re-index; alert on "age rising while throughput is 0" |
| Creation queue age > 30 s | Legacy queue max age was 37–134 s on every sampled day | Right for the new design (avg ~3 s; 30 s = 3× the 10 s p95 target) | Require 2 of 3 one-minute datapoints so one spike doesn't page |
| DLQ depth > 0 → page | Would page even though auto-redrive fixes transient failures within 15 min | Duplicates the automatic path | DLQ > 0 → Slack. **Page only on the escalation alarm** (3 failed cycles ≈ 45 min). |
| Redrive failed 3 cycles | — | Good: this is the real "needs a human" signal | Keep as the main page |

**Gaps found (alarms the design is missing)**
1. **A DLQ message about to expire.** DLQ retention is 14 days in the design, but only **4 days on 33 of the 35 publishing DLQs today** (see 1.11). With no alarm on the age of the oldest message, a stuck message is **deleted forever**. Alarm when the oldest message is older than 7 days, leaving half the retention to react. This is the only alarm that prevents real data loss.
2. **SNS publish failures.** Publishing is fire-and-forget by design (RD6), so a failure means downstream systems (Kafka, PDH, sustainability) silently miss a change. Needed: an app metric `PublishFailed` and the SNS `NumberOfNotificationsFailed` metric.
3. **SLO burn-rate alerts** for the 3 availability SLOs, using the standard SRE multi-window rules:
   - Page at 14.4× burn over 1 h, which uses 2% of the monthly budget.
   - Page at 6× over 6 h (5% of the budget).
   - Ticket at 1× over 3 days (10%).
   - For writes, the 1-hour page triggers when the 5xx rate is above about 1.44%.
4. **Latency against the performance targets** (create/update < 500 ms p95, database search < 50 ms, search-cluster search < 200 ms): alarm on p95 for 3 of 5 minutes.
5. **DynamoDB throttles,** especially on the single ID-counter item, and **Lambda throttles** or "concurrency stuck at `maxConcurrency`".
6. **A spike in 409 version conflicts.** Not an outage, but it means users are overwriting each other, or the UI isn't re-reading after edits.
7. **Downstream DLQs** (Kafka/NSP, PDH, sustainability, material testing, price upload): 39 queues not covered by any alarm today.
8. **Migration drift during coexistence:** the reconciler's and `check.js`'s mismatch count > 0.

**Making it junior-friendly**
- **Each alarm gets 5 fields:**
  - **Severity:** page or Slack.
  - **Owner.**
  - **What it means for users:** for example, "material saved but not searchable by other users".
  - **First query:** a CloudWatch Logs Insights query by `correlationId`.
  - **Safe action plus when to escalate.**
- **Safe actions need no deploy and no senior engineer:**
  - Lower the reprocess `maxConcurrency` (a config change).
  - Call `POST /admin/v1/dlq/redrive` after checking search health.
  - Check the search-cluster capacity graph.
  - Rule: if a DLQ message is older than 7 days, or redrive failed 3 times, escalate.
- **One CDK helper,** for example `withQueueAlarms(queue, dlq, { maxAgeSeconds })`. Each new queue gets its standard alarms with **one line**, so 39 queues are covered without copy-paste.
- **"Good first issue" tickets:** each alarm plus its runbook is about 0.5–1 day of work. That makes 12–14 small tickets a junior can pick up to learn the pipeline end to end (6 designed alarms, 8 gaps).

**Projected gains** (strict estimates; see 5.15)
- **Time to detect** a failed indexing message: no bound today (no alarm; found when a user complains) → **≤ 5 min**.
- **Messages lost to DLQ expiry:** possible today on 39 queues → **~0**, because there are 7 days to react.
- **Pages per month at legacy error levels:** ~28 (a naive "errors > 0" alarm) → **≤ ~9** with the tuned rules (**−68%**). After the designed write cap, **~2–4** (**−86% to −93%**).
- **Coverage:** 0 of 39 DLQs alarmed → **39 of 39**, using one shared helper.

**How to tell it:** "We had 39 dead-letter queues and no alarms, so failures piled up unnoticed. I designed alarms tied to our SLOs, then replayed them against a month of production data. One designed alarm would have paged on 28 of 31 days, so I changed it to a rate-based alert. I also found the one alarm that prevents real data loss: a dead-letter message about to hit the 14-day retention limit. Every alarm got a runbook with a safe action that needs no deploy and no senior engineer, so a junior could take on-call."

**Resume lines (only after adding this to the TDD or building it)**
- "Designed SLO-based alerting (5 SLOs, burn-rate paging) with runbooks for a 39-queue event pipeline, cutting projected pages from ~28 to ≤ 9 a month by replaying alarm rules against production data."
- "Defined runbooks with no-deploy mitigations (concurrency config, health-gated redrive) so junior engineers could own on-call."

---

### 1.11 Cutover readiness: evidence-based review of the principal engineer's tech cutover plan
- **Level:** Lead / Staff behaviour (finding gaps in a senior leader's plan, with evidence) · **Complexity:** High · **Interview worth:** 5/5, **but only if you raised these findings** (**[CONFIRM]**).
- **Authorship:** the plan (`FW_MatMgt_TechCutoverPlan.xlsx`: 19 readiness gates, 10 rollback triggers, 7 dashboards, 8 alarm classes, daily checklist) is the **principal engineer's**. Never claim it. Your claim is the **review and the fixes**.

**Context:** The cutover has two events.
- **Dec 7, tech go-live:** a 4-repo deploy (DynamoDB tables, then publishing, then the Materials API, then the Material Management stack).
- **Dec 20, data migration:** PCX write-lock, a 6-hour bulk load, 3-phase reconciliation, and a point of no return at 16:40.
- **Then:** 28 days of hypercare through Jan 19.

**Findings checked against the code** (ordered by risk)

| # | Gap | Evidence | Risk | Fix |
|---|---|---|---|---|
| 1 | **Monitoring wildcards miss the new system of record** | The DLQ alarm matches `pdp-md-publish-*`, which is 30 DLQs. It misses the **5 `pdp-mm-*` DLQs** (search index, gold table, Kafka/NSP, PDH, PDH-BOM) and the **3 `mm-<env>-*` DLQs** (sustainability, material testing, price upload). MM Lambdas are named `pdp-material-management-<env>-*`, so they're also outside the `pdp-mm-*` filters used for the Lambda baseline, the daily checklist and Splunk. | After Dec 20, the write path users depend on has **no DLQ or error alarms** | Add explicit alarms for the 8 DLQs and alarm on the MM Lambda prefix, or select alarms by a resource tag (`service=material-management`) instead of a name wildcard |
| 2 | **33 of 35 publishing DLQs keep messages only 4 days** (the SQS default) | Only the 2 PDH DLQs set `MessageRetentionPeriod: 1209600` (14 days). The MM stack's DLQs are already 14 days. | Hypercare runs over the holidays. A message dead-lettered Dec 24 is **deleted Dec 28** if nobody triages it, and that includes the `pdp-mm-aoss`, `goldTable` and `nsp` DLQs. | Set 14 days on all DLQs before code freeze (one config line each) and alarm when the oldest DLQ message is older than 2 days |
| 3 | **R4 "DynamoDB > 80% of provisioned" can't be measured** | All 15 tables in `pdp-dynamodb` are `PAY_PER_REQUEST`, and so is the MM table: there is no provisioned capacity | The rollback trigger never fires, and the real risk is missed. **On-demand tables only absorb up to ~2× their previous peak instantly**, and the Dec 20 bulk load into the MM table will be far above anything it has seen. | Pre-warm the MM table (warm throughput, or provisioned mode for the load window), or ramp the load. Change R4 to "ThrottledRequests sustained > 0 for 10 min" |
| 4 | **MM rollback "cdk destroy for new resources" is unsafe** | The MM table has `deletionProtection: true` and `RemovalPolicy.RETAIN` | Destroy fails or orphans the table, and a redeploy then fails with "table already exists". The rollback path breaks. | Rollback is `cdk deploy` of the previous tag only; never destroy a stack that holds the system of record |
| 5 | **Reconciliation phase 2 hashes can't match as written** | A SHA-256 of the "serialized record" PCX vs Nike Flow: the stores use different field names (`x-nike-databaseField` mapping), system-generated and derived fields, and different timestamps | 100% "mismatch", or someone loosens the check during the bridge under time pressure | Hash a **canonical projection**: mapped names, sorted keys, normalized types, system fields excluded. The existing 3-store diff tool (`check.js`, with its ignore list) is the starting point. |
| 6 | **Acceptance thresholds leave gaps** | Phase 1 allows a ≤ 0.01% count delta, about **9 missing materials** out of ~95K Footwear materials. Phase 2 accepts ≤ 0.01% but rolls back only above 0.1%, so the band in between is undefined. | Silent loss is accepted, or a decision gets argued live on the bridge | 0 missing, with a signed list of named exceptions. Define the 0.01–0.1% band explicitly as "Hold: fix and re-run the subset". |
| 7 | **Sample sizes prove less than they appear to** | 100/100 records pass → 95% confidence the defect rate is < 3% (rule of three). 20/20 documents (G11) → < 15%. | False confidence if the 100% checksum is weakened | Keep the samples as sanity checks; the 100% canonical checksum is the real gate |
| 8 | **Alarm thresholds vs real baselines** | Legacy search write errors were 4.7–8.1% on 4 normal days, so R1 "error rate > 5% for 10 min = rollback" can fire on ordinary burst traffic. If the queue-age > 600 s alarm also covers the reprocess queue (30-minute visibility timeout), it fires on 10 of 11 sampled days. | False rollback triggers and daily P2 pages, so the team learns to ignore alarms | Compare against the same hour's baseline and scope alarms to named queues. Mute planned bulk-load noise (DynamoDB throttles, backlog age) on Dec 20. |
| 9 | **The DLQ alarms can't see failures in 4 legacy publishers** | On `main`, the material, supplied-material, price and asset search publishers catch errors and return `{statusCode: 500}`. Under SQS partial-batch reporting that counts as success, so the message is deleted, not retried or dead-lettered. | During the Dec 7–19 soak, failed search writes from PCX changes vanish. R2 ("DLQ > 50") and the DLQ alarms stay green. | Merge the existing fix (`c2269bf`: return `batchItemFailures`) before code freeze, or add a log-based alarm on "Unexpected error processing the event" for those 4 functions |

**Missing from the plan**
- **Runtime alarms for the user path:** MM API 5xx and p95 latency (the SLOs in the TDD), plus a **401/403 spike by role**. AD groups (G8) and entitlements (G9) have tight buffers, and R8 relies on a one-off test.
- **Plan housekeeping:**
  - The "Critical Attributes" tab (25 attributes, used in reconciliation phase 3) isn't in the workbook.
  - Gate G3 is missing (the plan says "all 20 gates" but lists 19).
  - `scripts/local-smoke-test.js` (T+80) isn't in the 4 repos checked. MM has `scripts/smoke-test.ts`. **[CONFIRM]** which one is meant.
- **Schedule risk:**
  - As of Dec 2, G5 (Nov 18), G4 and G6 (Nov 25) and G8 (Nov 27) are past their end dates and not marked done.
  - G13 needs a ≥ 30-day baseline before Dec 7 but is "Not Started", so at most ~5 days of baseline. **Use the existing 31-day CloudWatch evidence pack** (search write/read rates, errors, queue ages) as the baseline for the ±20% checks.

**Why this matters (projected)**
- Monitoring coverage of the new write path: **0 of 8 DLQs and 0 MM Lambdas → all**. High confidence: from the names in code.
- Messages lost to DLQ expiry during holiday hypercare: **possible on 33 queues → ~0**. High confidence.
- Bulk-load throttling risk on Dec 20: **unmitigated → pre-warmed**. Medium confidence: depends on load rate.
- False rollback/page triggers from R1 and queue age: **likely on burst days → baseline-relative**. Medium confidence: from legacy data.

**How to tell it (only if true):** "Before our Footwear cutover, I reviewed the principal engineer's plan against the code. The alarm wildcards didn't match our new service's queue and Lambda names, so the system of record would have gone live unmonitored. 33 dead-letter queues kept messages only 4 days, during a holiday hypercare. And one rollback trigger measured provisioned capacity on on-demand tables. Each finding came with a config-level fix before code freeze."

**Resume line (only if raised and adopted):** "Reviewed the Footwear cutover plan against infrastructure code and closed monitoring gaps on the new write path (8 DLQs, all MM Lambdas), DLQ retention (4 → 14 days on 33 queues), and an unmeasurable rollback trigger, ahead of a ~95K-material migration."

---

## 2. SENIOR-LEVEL WORK (owning hard problems end to end)

### 2.1 Data model: single-table DynamoDB with concurrency safety
- **Level:** Senior · **Complexity:** High · **Interview worth:** 5/5 · **Status:** Shipped.

**What was done**
- **One partition per material:** each material and all its children (supplied materials, prices, colors) share one partition, with a "current state" row, so one query loads everything.
- **Version checks:** every update must match the expected version, otherwise it returns 409 Conflict.
- **Atomic ID counters:** human-readable IDs from atomic counters with a separate number range per entity type (materials 500K+, supplied 100K+, prices 200K+, colors 400K+), plus batch reservation for multi-color creates.
- **Indexes and access patterns:** 30 documented access patterns, 3–6 secondary indexes, and a choice between fixed fields and a flexible attributes map.
- **Counter scaling analysis:** a ~1,000 writes/s ceiling versus current peak (~3%). The scaling path is sharding the counter.

**Achievements**
- **1 read instead of 3** for current state (CODE).
- **Writes ~40× smaller**: ~1–5 KB rows instead of a 50–200 KB blob (structural).
- **Concurrent edits can't be silently lost** (CODE).
- **0 duplicate IDs** across 565 counter operations at 370 concurrent threads (LOAD).

### 2.2 Search-cluster (OpenSearch) overload and 429 fixes
- **Level:** Senior · **Complexity:** High · **Interview worth:** 5/5.
- **Status:** Mixed. Check each line below; only **MERGED** items count as shipped.
- **Authorship:** Base 429 handling is **TEAM** (Aditya, Mar–Apr 2026: `postAoss` retry on 429, `searchWithRetry` honouring `Retry-After`, the move to serverless search). The candidate's work is a **later layer** that found *why* 429s kept happening even with retries.

*Verification (Dec 3): ancestry checked with `git merge-base --is-ancestor` on fresh `origin/main` (release branch, last merge Sep 10) and `origin/test` (integration branch, 87 commits ahead), plus a code search on every remote branch. The unmerged code exists only on the two `batched-material-aggregation` branches.*

**Merged to `main` and `test` (claim as shipped)**
- **Root cause in the shared search library** (`8613d47`, May 2026).
  - The library's bulk-index call ran `GET /_cat/indices` for **every document** to resolve the index alias, so a batch of N documents fired **N parallel extra requests**. Open requests spiked and the cluster returned 429 at *any* batch size.
  - The fix overrides the call so it resolves each alias **once per batch**: **N requests → 1–2**.
  - This is the strongest "found the real cause" story: retries were treating the symptom while the library itself generated the load.
  - **Is the package issue still there? Yes (checked Dec 3).**
    - **The bug is still in the package:** in `@pdf/platform-aoss` 1.0.9 (installed) and 1.0.11 (latest copy on disk; `aoss-actions.js` is identical), `domainMindex` still calls `getBulkAossRequest`, and so `GET /_cat/indices`, once **per document**.
    - **How the fix applies:** it's a runtime override in `publishUtil.js`, not a change to the package. It only works in Lambdas that load `publishUtil`.
    - **One path still bypasses it:** `boardsAossPublisher` (palettes; written by Sujeet and Aditya) imports the package directly and never loads `publishUtil`. Every palette publish (a clean-slate delete plus re-insert of all entries) still sends one index lookup per document.
    - **Other repos:** the Materials API and integration repos use the package only for search, get and delete, not `domainMindex`, so they aren't affected. Material Management uses its own bulk client.
    - **Possible next steps (not done):**
      1. Fix it upstream in the shared package: one lookup per alias, plus a ~5-minute in-memory cache, because `cat.indices` lists *every* index and is re-fetched on every invocation.
      2. Until then, route the boards publisher through `publishUtil`.
    - Doing step 1 would make this a cross-team platform contribution ("fixed in the shared library used by 3 services"). Claim it only once it's done.
- **Failed writes were being acknowledged as successful** (`1c9ce75`, Jun 2026).
  - The bulk API reports **physical index names** (e.g. `pdp_material_v5`), not the alias the code wrote to (`material`), so failures never matched their SQS message.
  - Failed secondary-index writes were silently deleted from the queue instead of retried. The fix maps failures back by document ID, with a test.
- **Index-mapping rejections** (`6e24f9d`): fields mapped as objects in the index but null in the database caused `mapper_parsing_exception` and dropped documents. The fix strips null object fields before indexing.
  - The principal engineer's cutover plan has a dedicated alarm for this exact error class (`pdp-mm-aoss-skip-rate`).
- **Selective re-index** (`41eb62b`): use the changed entity type from the event to update only that index plus the combined index, giving **up to 71% fewer search writes** (COMMIT).
- **Lower reprocess concurrency** (`69e4522`, CONCURRENCY_LIMIT 50) and logs that show which materials were skipped, so throttled IDs are visible.

**Written, not merged (PRs [#242](https://github.com/nike-gemini/pdp-materialsdevelopment-publishing/pull/242) and [#243](https://github.com/nike-gemini/pdp-materialsdevelopment-publishing/pull/243) closed; branches `perf/` and `hotfix/batched-material-aggregation`)**
- Batched lookups (5 batched reads per 100 materials instead of 500+ single queries): concurrent reads **~250 → ~25** in the commit message.
- Stop at the first 429 to respect back-pressure. Re-enqueue only the throttled IDs with jittered delay (30 s floor) instead of waiting out the 30-minute visibility timeout. Sequential reads so reads don't starve writes.
- **Use as an interview "alternatives I tried" point, not a resume result.** **[CONFIRM]** Why it was closed (superseded by the alias fix? reviewer decision?).

**Achievements (merged only)**
- Per-batch index-lookup requests **N → 1–2** (CODE).
- **Up to 71% fewer search writes** (COMMIT).
- Failed index writes now retried instead of silently acknowledged (CODE + test).
- Context: this was the cluster with write errors on 28 of 31 days.

**How to tell it:** "We had 429s on 28 of 31 days even with retries in place. Instead of adding more retries, I traced where the requests came from. The shared library was resolving the index alias once per document, so every batch multiplied its own load. One override took it from N calls to 1–2. While testing, I found failures weren't being retried at all, because the bulk response uses physical index names, not aliases."

### 2.3 Silent data-loss bugs found and fixed
- **Level:** Senior · **Complexity:** High · **Interview worth:** 4/5 · **Status:** Mostly shipped (see each line).

**What was done**
- **Material Management publishers (MERGED):** the new publishers report failures per message (`batchItemFailures`), and the physical-index-name fix (2.2) means failed writes are actually retried.
- **Legacy retry bug, found but NOT merged:**
  - On `main`, the 4 legacy search publishers (material, supplied material, price, asset) still catch errors and return an HTTP-style `{statusCode: 500}` object.
  - With SQS partial-batch reporting turned on, Lambda treats that as success and **deletes the messages**, so failures never reach a DLQ.
  - The fix (`c2269bf`) is on the unmerged branch. Say "identified", not "fixed", unless it gets merged. This is also a cutover risk: see 1.11, row 9.
- **Reprocess error-swallowing (`7b12c67`):** also on the unmerged branch. Don't claim it. The merged live-sync path (`0248112`) does throw on failure so SQS retries or dead-letters it.
- **Supplier portal bug 1:** it loaded the wrong schema (material instead of supplied material), so supplier-entered fields were discarded.
- **Supplier portal bug 2:** a mismatch between the form's field-role metadata and the schema's "filled by" marker turned **every supplier save into an empty update**.
- **Related:** status casing fixed before validation, and search-field mismatches repaired with reverse mapping.

**Achievement:** Updates and supplier submissions that were disappearing with no error now arrive reliably.

### 2.4 Material Management event publishers
- **Level:** Senior · **Complexity:** High · **Interview worth:** 4/5 · **Status:** Shipped.

**What was done**
- The Material Management event topic has **4 subscribers**: the search index, the legacy table, Kafka, and the product data hub. The candidate built **2 of them**: the main search-index publisher and the legacy-table publisher.
- Built the greenfield indexing pipeline (~70 tests).
- Built a core sync Lambda (~1,760 lines).
- Built the main search-index template (~1,971 lines).

**Achievement:** New writes reach search and the legacy table that existing systems read, so downstream systems didn't change.

*Note: the legacy-table → Kafka republish step is still a TODO. Don't claim it.*

### 2.5 Atomic multi-record operations, type changes, and edit locks
- **Level:** Senior · **Complexity:** High · **Interview worth:** 4/5 · **Status:** Shipped (type change is behind a feature flag, off in production).

**What was done**
- **Bulk colors:** create 1–99 colors plus a parent version check in a **single DynamoDB transaction** (all or nothing). Wrote the color domain model and validators (~580 lines) and moved enrichment logic into the domain model during review.
- **Material type change:** one versioned transaction with a restore snapshot and re-validation against the new type's schema (~1,180 lines).
- **Edit locks:** idempotent, with a 15-minute expiry and a 10-minute heartbeat from the frontend, so two people can't overwrite each other.

**Achievement:** No partial writes and no lost concurrent edits on multi-record operations.

### 2.6 Supplier management, end to end
- **Level:** Senior · **Complexity:** High · **Interview worth:** 4/5 · **Status:** Shipped.

**What was done (backend and UI)**
- A portal where **external suppliers** find, edit, and submit their supplied materials for Nike review.
- **Search:** keyword and supplier-number search, filters and facets, and counts-only queries.
- **Multi-location:** support for suppliers with multiple factory locations, including document uploads and ownership checks.
- **Enrichment:** supplier details pulled automatically from Nike's vendor master.
- **Review flow:** edit locks, a versioned review/approval workflow, and notifications.
- **Forms:** taxonomy-driven, so fields come from the schema.

**Achievement:** Suppliers maintain their own data directly instead of through Nike staff. With fix 2.3, their submissions now actually save.

### 2.7 Color platform, end to end
- **Level:** Senior · **Complexity:** High · **Interview worth:** 3/5 · **Status:** Shipped.

**What was done**
- **Ingest:** PCX color ingestion (Step Functions) and the event ingest service.
- **Search:** the color search index (6 versions) and the color search API.
- **Material APIs:** color APIs on materials, with existence verification, sub-color attributes, and multi-color validation.
- **Caching:** a color cache (commit states ~90% fewer calls when warm, 5 ms vs 800 ms; COMMIT).

**Achievement:** One searchable source of colors across apps.

### 2.8 CloudFormation resource-limit fix
- **Level:** Senior · **Complexity:** Medium · **Interview worth:** 3/5 · **Status:** Shipped.

**What was done:**
- Restructured the CDK stack from **504 to ~408 resources**; AWS caps a stack at 500.
- Cut Lambda permissions from ~168 to ~72.

**Achievement:** Unblocked deployments as the service grew.

### 2.9 Domain-driven design practice
- **Level:** Senior · **Complexity:** Medium · **Interview worth:** 3/5 · **Status:** Shipped.

**Context:** TEAM. Teammates introduced and enforced domain-driven design (DDD) in Material Management. Business rules live in domain classes, there's an orchestration layer, and an automated boundary checker in git hooks is now at 0 violations. The domain layer has ~1,000 tests with no AWS mocks.

**Candidate's part**
- Built features inside it, such as the color domain model with its business rules.
- Moved logic *into* the domain model during review.
- Kept access control out of the domain as cross-cutting middleware, which is the correct placement.

**Wording:** "built features in a DDD codebase". Don't say "introduced DDD".

### 2.10 Fixing the alias-lookup bug in the shared OpenSearch library (upstream contribution)
- **Level:** Senior → Lead (a platform fix that benefits other teams) · **Complexity:** Medium code, **high rollout risk** (shared library, live cutover window) · **Interview worth:** 5/5 when combined with 2.2.
- **Status:** **IN PROGRESS, committed to by the candidate.**
  - **Verified (Dec 3):** the problem, the service-level workaround (`8613d47`, merged), and the gap in the palette publisher.
  - **Not done yet:** the upstream fix and the rollout below.
  - **Resume rule:** keep 2.2's wording ("fixed in our service") until the package PR is merged and released. Then use the resume lines at the end of this item.
- **Package:** `@pdf/platform-aoss`. Source: `nike-gemini/platform-lib` (Nike's internal GitHub). Author: Lauren Shareshian. **[CONFIRM]** the owning team and its review process.

**Problem (verified)**
- `domainMindex` → `getBulkAossRequest` → `getActiveIndices` runs **once per document**.
- Each call is `GET /_cat/indices`, which lists *every* index in the collection, and nothing is cached.
- A batch of N documents therefore sends **N parallel lookups** before the actual bulk write. That is what drove open requests up and caused 429s at any batch size.
- **Still present** in 1.0.9 (installed in all 3 services) and 1.0.11 (identical `aoss-actions.js`).
- **Who is affected:**
  - Publishing: 2 call sites. `publishUtil` is patched by the local override. **`boardsAossPublisher` (palettes) is not**, and it re-inserts every palette entry on each publish.
  - Materials API and integration: use the package only for search, get and delete, so they aren't affected by this bug but should stay on the same version.

**Fix design (in the shared package)**
1. **One lookup per alias per call:** group documents by `_index`, resolve each unique alias once, and build the bulk body from that map. Same algorithm as the local override.
2. **A short in-memory cache** keyed by `domain + alias`:
   - Lives at module scope, so it survives warm Lambda invocations.
   - TTL of **60 s** by default, configurable through an option or env var. `0` disables it.
   - Exported `clearActiveIndicesCache()` for tests and reindex tooling.
   - **Errors are never cached.** If `cat.indices` fails, fall back to the existing behaviour (`getWriteAlias`).
3. **Same contract:** same signature, same skipped-document shape (`doc.error`), same bulk-body order. The old behaviour is reachable with the TTL set to 0.
4. **Versioning:** release as a **minor** version (1.1.0), because caching changes timing. Add a CHANGELOG entry documenting the TTL and the reindex caveat.

**The trade-off to be ready to explain: cache vs index rollover**
- `getActiveIndices` returns the **2 newest versions** (e.g. `allmaterials_v33` + `_v32`), which is how writes reach both indices during a reindex.
- If a new index (`_v34`) is created, a cached entry keeps writing to v33 + v32 for up to one TTL, so **v34 misses up to 60 s of writes**.
- **Mitigations:**
  - Keep the TTL short.
  - Add a reindex-runbook step: "wait one TTL after creating the new index, then start the backfill". The backfill reads from the database, so anything missed in that window is rewritten.
  - Offer `clearActiveIndicesCache()` for the reindex tool.
- **Why a 60 s TTL and not 5 minutes:** the cost of a lookup is small. The risk of missed writes during a rollover grows with the TTL.

**Rollout plan (best practices)**
1. **Timing:** the Dec 4–5 code freeze (cutover gate G1) comes first.
   - **Do not** ship a shared-library upgrade in the Dec 7 release or during hypercare (to Jan 19). Shared-library changes during a migration are avoidable risk.
   - The **palette-publisher one-line fix** (import `publishUtil` so the override applies) is small, and can go in before the freeze if the reviewer agrees.
2. **The upstream PR:**
   - Open an issue first in the owner team's repo, with the evidence (call graph, request counts, the 429 history).
   - Then a PR with tests:
     - N documents with the same alias → 1 `cat.indices` call.
     - Mixed aliases → 1 per alias.
     - Cache hit across calls, TTL expiry, errors not cached, the `getWriteAlias` fallback.
     - **Parity tests:** the same bulk body as the old implementation for the same input.
3. **Adoption, one service at a time:**
   - **Publishing first, in dev/test.** Bump the version, **delete the local override** (so there's one source of truth and no drift), and route the palette publisher normally.
   - **Measure before and after** on the same replayed batch: lookups per invocation (a debug log or metric), search 429s (`IngestionRequestErrors`), and publisher p95 duration.
   - **Then production,** after hypercare.
   - **Then the API and integration repos,** a version bump only, to keep versions aligned.
4. **Rollback:** pin the previous package version. Because the publishing override was deleted only in the same PR that adopted 1.1.0, reverting that PR restores the old, known-good state.

**Projected gains** (strict estimates)

| Metric | Today | After | Confidence |
|---|---|---|---|
| Index lookups per bulk call (patched paths) | 1–2 (local override) | 1–2 on the first call, **~0 within the TTL** | High |
| Index lookups per palette publish | **1 per document** (every entry deleted plus re-inserted) | 1–2 | High |
| Services with the fix | 1, through a local override | All 3, through the library. Override deleted. | High |
| 429s caused by the client's own lookup traffic | Still possible on the palette path | Removed on all paths | Medium |

**Deep-dive questions and the answers to have ready**
- *"Why not just retry more?"* Retries already existed (a teammate's `Retry-After` handling). The load was self-generated: every batch multiplied its own lookups. More retries would only add more requests.
- *"Why fix it upstream instead of keeping your override?"*
  - A runtime override silently stops working if the library renames internals.
  - It only applies where a module happens to load it; the palette publisher proved that.
  - Other teams can't benefit from it.
- *"What could the cache break?"* Index rollover; see the trade-off section above. A short TTL, a reindex-runbook step, and an explicit cache-clear function.
- *"How did you prove it worked?"* Parity tests on the bulk body, plus before/after measurements (lookups per invocation, 429 counts, p95 duration) on the same replayed batch in test.
- *"Why didn't you ship it before the cutover?"* Shared-library changes during a migration and hypercare window add risk for little gain. The local override already covered the hot paths, so the upstream fix could wait for a safe window.

**Resume lines (use only after the package PR is merged and released)**
- "Found and fixed the root cause of search-cluster throttling in a shared OpenSearch client library used by 3 services. Bulk writes made one index lookup per document; the fix uses one per alias plus a short cache, cutting lookups from N per batch to ~0 in steady state."
- **Interim version (true today):** "Traced search throttling to the shared OpenSearch client library (one index lookup per document) and cut lookups to 1–2 per batch in our service; proposed the upstream fix."

### 2.11 Recurring critical bugs: fixing the class, not the instance
- **Level:** Senior (strong) · **Complexity:** High · **Interview worth:** 5/5. It answers "a bug that kept coming back", "a time you found a systemic issue", and security deep-dives.
- **Verification (Dec 3):**
  - Ancestry and code search on fresh branches.
  - **Materials API:** `main` (last merge Nov 17) is the release branch.
  - **Publishing:** `main` (Sep 10) is the release branch; `test` is the integration branch.
  - **Material Management:** `main` is unused since Jun 19. All 72 of the candidate's commits are on `test`, so "merged" there means `test`.
  - Two fixes landed under different commit IDs after a rebase (`48dbafd`, `a725b651`), so they were confirmed by searching the code.

#### A. Authorization bypasses that kept reappearing ("fail-open" guards)
**Root cause, the same in every case:** when a permission guard couldn't resolve something, it **allowed** the request instead of denying it. As new endpoints and entity types were added, the same mistake kept coming back in new places.

| When | Bypass found | Impact | Fix | Status |
|---|---|---|---|---|
| Jul 23–27 | Handlers with no entitlement check; division guard off by default (MM) | Users could act outside their division | Entitlement check on every handler; division guard **deny by default** (escape-hatch env var for legacy only); **503 + Retry-After** when the entitlement service is down, instead of a misleading 403 | Merged (`test`, by content) |
| Jul 28 | Unknown `entityType` or `engine` silently allowed; missing parent zone or section **skipped** the check (API, `c5c1b7c5`) | A user-controlled create body could write records outside their scope ("poisoned records") | Deny unknown types (403), require engine and division on create (400), return 404 instead of skipping auth when the parent is missing, case-insensitive matching | **Merged (`main`)** |
| Sep 16 | Factory-only callers passed the material read gate (API, `135e378c`, `50e7a043`) | **External factory users could browse the full Footwear/Apparel/Accessories catalog** through the list-all endpoint | Only Nike-side read grants pass the material gate; stricter opt-in `requireNikeMaterialAccess` on the list-all endpoint | **Merged (`main`)** |
| Oct 12 | `Boolean(options.includeFactoryMaterialRead)`: any truthy value, including the string `"false"`, turned on factory read (API, `a0dfd766`) | A config or caller mistake could silently widen access | Require `=== true` | **Merged (`main`)** |
| Sep 9–25 (branch) | A later change on a feature branch **reintroduced** skip-on-unknown-type (`d24958cd`, the candidate's own commit) | Caught before merge | Replaced with an explicit `SKIP_DIVISION_CHECK` allowlist, so a skip can only happen on purpose, never by omission (`0f836a4c`) | Feature branch only. **Interview anecdote, not a resume claim.** |

**What makes it lead-quality:**
- The fix became a **rule** rather than a patch: every guard denies by default, intentional exceptions sit in a named allowlist, and flags must be exactly `true`.
- Backed by 93 permission unit tests and 42 integration scenarios over 16 profiles (see 1.5 / 1.8).
- The honest detail interviewers like: "the same mistake nearly came back through my own change, so I made it impossible to repeat by omission."

**How to tell it:** "We kept finding authorization holes in new endpoints. Every one had the same shape: a guard that allowed the request when a lookup came back empty. The worst let external factory users list the full material catalog. I fixed each case, then changed the rule: every guard denies by default, intentional skips go in an explicit allowlist, and flags must be exactly true. Then I added tests for every permission profile so a new endpoint can't quietly reintroduce it."

#### B. Silent data loss in the PCX → Material Management sync
**Root cause class:** a record that was wrong or incomplete was **dropped or saved half-done, while the queue message was still acknowledged**. Nothing errored, so the problem only surfaced when users noticed missing or wrong data.

| When | Bug | Impact | Fix | Status |
|---|---|---|---|---|
| Jul 28 | Schema-invalid records were logged and dropped, but the material was marked done | Partially migrated materials with nothing in the DLQ | Collect all invalid records and fail the whole material, so SQS retries or dead-letters it | **Merged (`main`)** |
| Jul 28 | Unresolved price references were skipped | Materials migrated without prices | Treated as a build failure | **Merged (`main`)** |
| Jul 28 | The sync wrote `'Active'`, the search rebuild checked `'ACTIVE'` | **Every migrated active supplied material showed as inactive** in search | One casing convention across all 4 entity transforms | **Merged (`main`)** |
| Aug 17 | The factory location name overwrote the real supplier name | Wrong supplier shown | Prefer the real supplier name, with a defensive fallback | **Merged (`main`)** |
| Nov 24 | Gold-table rows don't always carry UUIDs, so overlaying them wrote rows under `MAT#undefined` and lost color UUIDs | Orphaned records; broken links to colors | Resolve UUIDs from the event, then the gold row, then the search doc | Merged (`test`); goes to `main` in the release |
| Nov 25 | MM-published docs had no `title`/`eventTime`, so republish and reprocess dropped them | MM materials silently missing after a republish | Set both fields | **Not merged yet** (also see 1.11) |

**The systemic fix:**
- Changed the rule to **"fail the message, never ack a partial write"**, so failures land in the DLQ where they can be seen.
- Built the **3-store field-by-field verification tool** (`check.js`):
  - Compares the legacy table, search, and Material Management for any material IDs.
  - Dry-run by default, with guarded-upsert and replace modes.
  - Production blocked.
  - The next field-drop bug gets caught by a diff rather than by a user.
- **[CONFIRM]** How many bugs the tool caught in test.

**How to tell it:** "Migration bugs kept showing up one field at a time: wrong supplier names, statuses, missing prices, lost UUIDs. None threw an error, because the code dropped bad records and still acknowledged the message. I changed the contract so a material either migrates completely or fails visibly into the dead-letter queue. Then I built a tool that diffs the three stores field by field, so we find drift before users do."

#### C. Smaller recurring issues (use only if asked)
- **Asset flag (`hasAsset`) wrong 7 times over 2 months:**
  - Root cause: the flag was computed in 3 places (fallback, bulk pre-fetch, palettes) with different rules.
  - Fix: one derivation from the individual 2D/3D/video flags (merged). The follow-up requiring renderable content (empty image records showed as broken placeholders, `1b00128`) is **not merged**.
- **AWS hard limits hit repeatedly as the services grew:**
  - The Lambda 4 KB environment-variable limit, 3 times (Jun, Jul, Aug; moved to per-function variables).
  - The IAM policy-size limit (integration, Jan).
  - The CloudFormation 500-resource limit (Sep; see 2.8).
  - Each was fixed when it happened. A **synth-time guard** (fail the build at about 3.5 KB of env vars or about 450 resources) would stop the next one. That's **not built**; mention it only as "what I'd add".

**Resume lines (merged work only)**
- "Closed a recurring class of authorization bypasses: guards that allowed requests when a lookup failed, one of which let external factory users browse the full material catalog. Made every guard deny by default, with an explicit allowlist and tests for every permission profile."
- "Stopped a recurring class of silent data loss in the PCX migration sync (for example, every migrated active supplied material showing as inactive) by making partial writes fail visibly into the dead-letter queue, and built a 3-store field-level diff tool to catch drift."

---

## 3. MID-LEVEL WORK (well-scoped, shows breadth)

| Work | Detail | Worth |
|---|---|---|
| Feature APIs | BOM where-used, BOM products, color search, mapping recommendations (15 parallel queries), from/to recommendations, per-material price and lead-time ranges from each active supplier's latest price | 2/5 |
| Batching and caching | 150 one-by-one color lookups → 2 batch reads; asset-service calls ~8× fewer (COMMIT); color cache | 3/5 |
| Frontend performance and UI | "Where Used" view with infinite scroll and lazy images, fixing 100+ parallel requests on first load; palette pagination; AI "Similar Materials"; taxonomy-driven change-type and supply-request forms | 2/5 |
| Ops tooling | CloudWatch scripts tracking migration progress and retry/throttling events across all publishing services; the 3-store verification tool (1.4) | 3/5 |
| Search query fix | Fixed a query returning 10K+ unrelated documents and 502 errors | 2/5 |

## 4. JUNIOR-LEVEL WORK (don't headline)

Index field additions and mapping updates, API docs (Swagger), dependency bumps, build-pipeline edits, config changes, small search parameters, UAT fixes, and test fixes. Mention only as "and ongoing maintenance".

---

## 5. Projected gains from designed-but-not-built work

Several designs in the technical design and architecture docs aren't implemented yet. A strict engineer would estimate the gain each one adds from the system's own production data and configuration, rather than from optimistic targets.
- **Each row shows:** the formula, the inputs, and a confidence level.
- **Confidence levels:**
  - **High:** pure arithmetic from config.
  - **Medium:** based on production correlation.
  - **Low:** depends on an assumption.
- **Wording:** "designed X, projected to Y".

### 5.1 Retry with short, growing delays instead of a fixed 30-minute timeout
- **Design:** on throttling, the Lambda returns the message to the queue with delays of 30 s, 60 s, 120 s, then 240 s, and exits. Today each failed attempt waits the full 1,800 s visibility timeout.
- **Inputs (PROD/config):**
  - Visibility timeout 1,800 s; maximum 3 receives.
  - Observed worst-case delays were exact multiples of it: 1,800 s, 3,600 s and 5,400 s.

| Metric | Today | Designed | Projected gain | Confidence |
|---|---|---|---|---|
| Recovery when the 2nd attempt succeeds | 1,800 s | 30 s | **60× faster** (−98%) | High |
| Worst-case wait before the dead-letter queue | 5,400 s (90 min, 3 attempts) | 450 s (30+60+120+240, 5 attempts) | **12× shorter** (−92%), with 2 extra attempts | High |
| Lambda time spent waiting during retries | Not used (slot freed) or slept (if backoff in code) | 0; slot freed immediately | Concurrency slot returned on every throttle | High |

### 5.2 Write-burst cap (~80 writes/s) on search indexing
- **Design:** cap concurrent indexing so writes never exceed ~80/s. The old pipeline had no cap and burst to 265–273/s.
- **Inputs (PROD):**
  - 2,632 write errors in 31 days.
  - **The 14 days with bursts above 80/s held 2,080 of them (79%).**
  - The 17 days at or below 80/s held 552 (21%).

| Metric | Today | Designed | Projected gain | Confidence |
|---|---|---|---|---|
| Peak write burst | 265–273/s | ~80/s | **−70%** | High (config) |
| Write errors | 2,632 / 31 days (1.6%) | Errors from burst days largely removed | **~60–80% fewer write errors** | Medium (day-level correlation, not per-minute) |
| Writes lost to errors | Failed docs depend on caller retry | Partial-success retry resends only failed docs | **~0 lost writes**; errors become delays of seconds | Medium |
| Days with write errors | 28 / 31 | Mostly days with residual small errors | Fewer error days; can't be estimated precisely | Low |

### 5.3 Read-side caps on the search cluster
- **Design:**
  - API Gateway throttling and per-client usage plans.
  - Reserved concurrency of 50–100 on the search Lambda, bounding reads at ~2,000/s.
  - Index building reads the database, never search.
- **Inputs (PROD):**
  - Peak read burst 16,726/s.
  - 1,324 read errors in 31 days.
  - **98% of them occurred on days with bursts above 2,000/s.**

| Metric | Today | Designed | Projected gain | Confidence |
|---|---|---|---|---|
| Peak read burst | 16,726/s | ≤ ~2,000/s | **−88%** | High (config) |
| Read errors | 1,324 / 31 days | Burst-day errors removed | **up to ~90% fewer read errors** | Medium |
| Search reads used to build index documents | 4–8 per material update; 4,000–50,000/day (Splunk) | 0 (reads the database) | **−100% of those reads** | High |

### 5.4 Two separate queues (real-time vs bulk re-index)
- **Design:** a creation queue (concurrency 10) and a reprocess queue (concurrency 5). Today one shared queue runs at concurrency 10.
- **Inputs:** a full re-index is ~200K materials, and the shared queue drains at roughly the write cap (~80/s).

| Metric | Today (shared queue) | Designed | Projected gain | Confidence |
|---|---|---|---|---|
| Delay for a new material created during a full re-index | Behind up to ~200K messages: 200,000 ÷ 80/s ≈ **~40 min** | Own queue and own slots: **~3 s** (load-tested path) | **~800× lower** worst-case delay during re-index | Medium (standard SQS isn't strict FIFO, so the real delay varies) |
| Full re-index time | ~40 min, but competes with users | 200,000 ÷ ~50/s ≈ **~67 min**, isolated | Slower bulk job, **zero user impact**, and tunable without deploying | High |

### 5.5 Duplicate-event window (skip if indexed in the last 5 minutes)
- **Inputs (PROD):**
  - ~25% of material events are duplicates within 5 minutes.
  - 1,500–5,000 wasted search reads/day.
  - One ID fired 36 times in 10 minutes.
- **Today:** duplicates are dropped only within the same batch.

| Metric | Today | Designed | Projected gain | Confidence |
|---|---|---|---|---|
| Indexing writes from duplicate material events | Duplicates across batches still indexed | 1 cheap database check per event | **~25% fewer material indexing writes** | Medium |
| Worst burst (one ID, 36 events in 10 min) | 36 writes | 2 writes (one per 5-min window) | **−94%** for hot items | High |
| Wasted search reads | 1,500–5,000/day | 0 | −100% | Medium |

*The doc's "81% fewer wasted cycles" isn't derivable from the data. Use ~25%.*

### 5.6 Write both search indexes in parallel from one database read (no reprocess hop)
- **Inputs (PROD):** the main `allmaterials` index waits for the reprocess queue. Its oldest message averaged 5.6 minutes across sampled days, 20 minutes on the worst day, with a 90-minute retry tail.

| Metric | Today | Designed | Projected gain | Confidence |
|---|---|---|---|---|
| Delay before `allmaterials` reflects a change | +5–20 min oldest-message age, up to 90 min | Same invocation as the first index (~seconds) | **Minutes → seconds** | Medium |
| Pipeline hops | ~10 | 4 | −60% | High (counted) |

### 5.7 Skip search writes for intermediate asset states
- **Design:** an upload goes PENDING → UPLOADING → CONFIRMED, and only CONFIRMED (with changed searchable fields) triggers indexing.

| Metric | Today | Designed | Projected gain | Confidence |
|---|---|---|---|---|
| Search writes per asset upload | ~3 (one per state) | 1 | **−67%** asset-triggered writes | High (doc: "2–3 avoided per upload") |

### 5.8 Bounded reference-data fan-out
- **Design:** a reference change (for example, renaming a division) routes affected materials through the reprocess queue at fixed concurrency, instead of one SNS message per material with no limit.
- **Example input:** Footwear has ~95K materials.

| Metric | Today | Designed | Projected gain | Confidence |
|---|---|---|---|---|
| Load from renaming a Footwear value | ~95K messages released at once, no cap, causing throttling cascades | ~95K ÷ ~50/s ≈ **~32 min**, smooth | **No throttling spike**; predictable completion time | Medium |

### 5.9 Automatic dead-letter redrive (hybrid)
- **Design:** every 15 minutes, check search health. If healthy, move dead-lettered messages back automatically, and escalate after 3 failed cycles. An admin API covers investigate-first cases.

| Metric | Today | Designed | Projected gain | Confidence |
|---|---|---|---|---|
| Time to recover from a transient outage | Manual redrive (hours, or the next working day) | **≤ 15 min** after health returns | Hours → ≤ 15 min | Medium |
| Manual steps for transient failures | Every time | 0 | −100% | High |

### 5.10 Transactional outbox for events
- **Today:** the event is published to SNS after the database write. If SNS fails, the event is lost.
- **Design:** write the record and an outbox row in one transaction, and a worker publishes from the outbox.

| Metric | Today | Designed | Projected gain | Confidence |
|---|---|---|---|---|
| Events lost when publishing fails | Bounded by SNS failure rate (≤ 0.1% at SLA level) | ~0 (retried from the outbox) | **Lost events → ~0** | Medium |
| Cost | — | +1 item per write transaction, plus a small worker | Small | High |

### 5.11 Attribute-based access control (hierarchy and field level)

| Metric | Today (division-level roles) | Designed (ABAC) | Projected gain | Confidence |
|---|---|---|---|---|
| Scope of a Footwear user's access | All 75 Footwear hierarchies (~95K materials) | Only their assigned branches (e.g. Textiles) | **Least-privilege access**, typically a fraction of 75 hierarchies | High |
| Permission resources to manage | Option A would need ~34 new ones | 1 (`MaterialHierarchy`) | **−97%** policy objects vs Option A | High |
| Batch-limit usage (50 max) | Option A: 40 of 50 | Call 1 stays at 12 of 50 | 38 slots of headroom | High |
| New material sub-type | New resource + policy + AD group | 0 changes (prefix inheritance) | **Zero-touch** for new sub-types | High |
| Pricing and color edits | Anyone with division update rights | Only roles with `WRITE_PRICING` / `WRITE_COLOR` | Field-level protection of sensitive data | High |
| Cost | — | +1 sequential check per mutating request | **~+50 ms** per write | Medium (doc estimate) |

### 5.12 Service-to-service credentials with token caching

| Metric | Today / alternative | Designed | Projected gain | Confidence |
|---|---|---|---|---|
| Failures from user-token expiry in async jobs | Async jobs have no user token; sync calls can fail if the token expires mid-flow | Service token, refreshed before expiry | **Failure class removed** | High |
| Token fetches | Per request (if not cached) | ~1 per warm Lambda per ~55 min | Close to 100% fewer token calls | High |
| Cold-start cost | — | +100–200 ms once per container | Small | Medium |

### 5.13 Counter sharding (future scaling path)

| Metric | Today | Designed | Projected gain | Confidence |
|---|---|---|---|---|
| ID-generation ceiling | ~1,000/s per counter (peak use ~3%) | 10 shards → ~10,000/s | **10× headroom**, no schema change | High |

### 5.14 Gold table → SNS → Kafka republish (currently a TODO)
- **Gain:** closes the only gap where changes made in Material Management don't reach consumers of the legacy Kafka topics. With it, the legacy table, search, Kafka and PDH all receive every change.
- **Confidence:** High (qualitative; no reliable consumer count).

### 5.15 Alerting, SLO burn rates and runbooks (see 1.10)

| Metric | Today | Designed / tuned | Projected gain | How it's derived | Confidence |
|---|---|---|---|---|---|
| Time to detect a failed indexing message | No alarm; found when a user complains (**[CONFIRM]** typical delay) | 1-minute DLQ metric + SNS → **≤ 5 min** | Hours or days → minutes | CloudWatch SQS metrics are 1-minute resolution, plus alarm evaluation and delivery | High |
| Human time on transient failures | Manual redrive every time | Auto-redrive ≤ 15 min; human only after 3 failed cycles (~45 min) | **~0 human steps** for transient cases | Redrive design | Medium |
| Messages lost when the 14-day DLQ retention expires | Possible on 39 unalarmed queues | Alarm at 7 days | **~0 lost** | Half the retention left to react | High |
| Pages per month at legacy error levels | ~28 with "errors > 0" | ≤ ~9 with "> 1% over 5 min" and paging only on escalation | **−68%** | Days with errors (28) vs days with daily error rate above 1% (9), from the CloudWatch table | Medium |
| Pages per month after the write cap (5.2) | — | ~2–4 | **−86% to −93%** vs naive | 9 × (1 − 0.6 to 0.8) | Low |
| Share of write errors covered by the tuned alarm | — | 76% of errors fall on days it fires | Catches the bad days, ignores the noise | 2,003 of 2,632 errors | Medium |
| Write availability budget | Not tracked | 99.9% → ~43 min/month; page at 14.4× burn (5xx above ~1.44% over 1 h) | Budget burns are caught within ~1 h | Standard SRE multi-window rule | High (math) |
| DLQ alarm coverage | 0 of 39 | 39 of 39 through one CDK helper | **+100% coverage**, 1 line per new queue | Queue count from IaC | High |
| Junior mitigation time | Wait for a senior engineer (**[CONFIRM]**) | Runbook with a no-deploy action (concurrency config, health-gated redrive) | **~15–30 min** to mitigate without escalation | Estimate | Low — state as a goal |

### How to use these in a resume or interview
- **Resume, only for designs you wrote:** "Designed a retry strategy projected to cut worst-case recovery from 90 to 7.5 minutes", or "Designed write-rate caps targeting the burst days that held 79% of search write errors."
- **Interview:** walk through the formula. "Errors clustered on the 14 days with bursts above 80 writes per second, which held 79% of all errors. So I capped writes at 80 per second and projected 60–80% fewer errors."
- **Never** present a projection as an achieved result.

---

## 6. Best stories for a FAANG interview

| Story | Answers the question | Core message |
|---|---|---|
| 1.1 Root-cause analysis | "A hard problem you diagnosed" | Measured before acting; capacity wasn't the problem; the 90-minute delays were retry timeouts |
| 1.2 + 1.3 Architecture and event-driven pipeline | System design, "most impactful project" | 135 s → ~3 s; the database is the only hard dependency; 9 queue patterns compared |
| 1.4 Staged migration | Ambiguity, risk, cross-team | Brief coexistence, preserved IDs, 3-store verification, rollback plan |
| 1.5 Access control | "A trade-off you made", security | Resource-based vs attribute-based; shipped division-level checks, designed field-level |
| 1.8 Cross-team access-control delivery | "Influence without authority", "unblocking others", "mentoring" | 4 teams and business owners; intake forms; 18 role policies; mock-profile testing so juniors and QA aren't blocked on AD groups |
| 1.10 Alerting and runbooks | "How do you know it's healthy?", "on-call", "operational excellence" | 39 DLQs, 0 alarms; alarm rules replayed on production data (one would have paged 28 of 31 days); a 14-day expiry alarm prevents data loss; runbooks so juniors can act |
| 1.11 Cutover plan review | "Disagreeing with a senior", "risk you caught", "launch readiness" | Checked a principal engineer's plan against the code: unmonitored new write path, 4-day DLQ retention over holidays, unmeasurable on-demand trigger, unsafe `cdk destroy` rollback |
| 2.11 Recurring bugs | "A bug that kept coming back", "systemic fix", security | Authorization holes with the same shape (allow on failed lookup), one exposing the catalog to external factory users → deny by default. Silent sync data loss → fail visibly, plus a 3-store diff tool. |
| 2.1 + 2.5 Data model and atomic operations | Consistency deep dive | Version checks, transactions, atomic counters, 0 duplicate IDs |
| 2.2 Shared-library 429 root cause | "Hard bug", "debugging under pressure" | Retries treated the symptom; the library sent N alias lookups per batch (now 1–2); bulk responses use physical index names, so failures weren't retried |
| 2.3 Silent data loss | Ownership, "bug you're proud of" | Supplier portal discarded every supplier field (fixed). Failed index writes acknowledged as success (fixed). 4 legacy publishers still delete failed messages (found; fix unmerged) |

---

## 7. Number rules

**Use (with the evidence type):**

| Number | Evidence |
|---|---|
| 135 s avg / 312 s p95 create-to-searchable (old) | PROD |
| ~130 of 135 s spent waiting between steps | PROD |
| Write errors on 28 of 31 days; 10–12% of capacity used | PROD |
| ~25% duplicate events | PROD |
| ~3 s create-to-searchable (new); 99.99% success; 370 concurrent users; 0 duplicate IDs | LOAD |
| 1 read instead of 3; ~40× smaller writes | CODE / structural |
| 59 → 90+ REST endpoints; 52 of 81 handlers with access control; 185 hierarchies designed | CODE / DECISION |
| ~200K materials migrated, no downtime, no ID changes | CODE / DOC |
| Up to 71% fewer search writes | COMMIT (merged) |
| Shared search library: index lookups per batch N → 1–2 | CODE (merged, `8613d47`) |
| Failed index writes were silently acknowledged (physical index names vs aliases); now retried | CODE (merged, `1c9ce75`) |
| ~10× fewer concurrent search requests (~250 → ~25) | **COMMIT on an unmerged branch: interview only** |
| 4 merged authorization-bypass fixes with one root cause; factory users could browse the full catalog (fixed) | CODE (merged) |
| Every migrated active supplied material showed as inactive (casing), fixed; partial writes now fail into the DLQ | CODE (merged) |
| Regression caught before merge (`d24958cd` → `0f836a4c` allowlist) | Feature branch: interview anecdote only |
| Shared library fix used by 3 services; lookups N → ~0 with cache | **IN PROGRESS (2.10): claim only after the package PR is merged and released** |
| 504 → ~408 CloudFormation resources | CODE |
| 42 documented design decisions; 9 queue patterns compared | DECISION |
| Retry redesign: worst-case recovery 90 min → 7.5 min (12×) | PROJECTED (High) |
| Write cap targets the burst days holding 79% of write errors → ~60–80% fewer errors | PROJECTED (Medium) |
| Read cap: peak reads 16,726/s → ≤ ~2,000/s (−88%) | PROJECTED (High) |
| Separate queues: new-material delay during a full re-index ~40 min → seconds | PROJECTED (Medium) |
| ABAC: 1 permission resource instead of ~34; zero changes for new sub-types | PROJECTED (High) |
| Access control in 2 services: 52 of 81 MM handlers + 74 API handler files; 93 unit tests + 42 integration scenarios | CODE |
| 18 role policies (9 existing + 9 new) from the business role matrix; up to 54 AD groups; 4 engineering teams + business owners | DECISION / DOC |
| Cross-team plan ~2–3 weeks with teams in parallel (vs ~4 weeks sequential) | PROJECTED (Medium) |
| 14 frontend + 16 backend mock permission profiles; ~4,000 lines across 10 access-control docs | CODE / DOC |
| Number of engineers onboarded or unblocked | **CONFIRM — don't invent** |
| 39 DLQs (35 + 3 + 1) and 0 CloudWatch alarms in infrastructure code | CODE (confirm no external alarm stack) |
| Designed: 6 alarms, 5 SLOs, ~43 min/month write error budget, auto-redrive every 15 min | DESIGN (TDD) |
| "Errors > 0" alarm would page 28 of 31 days; tuned rule ≥ 9 days covering 76% of errors | PROD data replay (analysis) |
| Pages ~28 → ≤ 9/month (−68%); ~2–4 after the write cap | PROJECTED (Medium / Low) |
| Detect failures in ≤ 5 min; 0 messages lost to DLQ expiry | PROJECTED (High) |
| Junior mitigation in ~15–30 min | PROJECTED (Low) — say "goal" |
| Cutover review: 8 new-path DLQs + MM Lambdas outside alarm wildcards; 33 of 35 publishing DLQs at 4-day retention; 15 of 15 tables on-demand (R4 unmeasurable); MM table RETAIN + deletion protection | CODE — claim only if you raised it (**CONFIRM**) |
| The cutover plan itself (gates, triggers, timeline) | **Principal engineer's — never claim** |

**Do not use:**
- **Not merged (closed PRs #242/#243):** "10× fewer concurrent search requests" as a result; "fixed a retry bug in 4 publishing services"; "up to 100 materials per batch lost"; "duplicate events are now dropped" for the search pipeline (only the live-sync path merges duplicates).
- **Not backed by data or code:** "14+ downstream consumers", "29 of 31 days", "97% faster", "598 s max", "8.5 min average reprocess wait".
- **Design targets, not results:** "81% dedup", "~80 writes/s", "30–50% fewer writes", "~0% errors".
- **Prototype or flag-off:** "shipped" for the COO prototype; "launched" for material type change.
- **Teammates' work:** "built the taxonomy service", "introduced DDD", the collections API, the bulk export, the PDH publishers.
- **Unimpressive scale:** daily event counts, 31 materials/s.

## 8. Open items the candidate should confirm

1. Is the PCX cutover complete in production? This decides "removed" vs "am removing".
2. Are there production numbers for the new pipeline? They would replace the load-test figures.
3. A people or influence example: design reviews led, teams aligned (PCX, entitlements, palette consumers), people mentored. This is what separates "strong senior" from "lead".
4. Cutover plan (1.11): which findings did you actually raise, and which were adopted? Do alarms exist outside these repos? Which smoke-test script is meant at T+80?
5. Did the candidate write the DDD guide and platform design doc? If yes, DDD can be described as "documented the domain model and bounded-context design".
