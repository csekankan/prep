# From the Economic Graph to Economic Insights: Building the Infrastructure for Delivering Labor Market Insights from LinkedIn Data — Explained

> **Source:** [From the Economic Graph to Economic Insights: Building the Infrastructure for Delivering Labor Market Insights from LinkedIn Data](https://www.linkedin.com/blog/engineering/economic-graph/from-the-economic-graph-to-economic-insights-building-the-infra) · LinkedIn · June 2, 2023
> **Concept:** 06-data-platforms-and-batch-compute
> **Related sources used:** none
> **Access notes:** fetched directly; images not captured, diagrams recreated from text
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: LinkedIn says its long-term vision is “to create economic opportunity for every member of the global workforce.” Since 2015, a team called **Economic Graph Research and Insights (EGRI)** has used LinkedIn data to produce labor market insights in three main ways:

- 📄 From the source: **Real-time economic and workforce insights**: e.g., the monthly **LinkedIn Workforce Report**, newsletters on LinkedIn.com, working papers, and “flagship reports” (the post mentions timely topics like the “green transition”).
- 📄 From the source: **Sharing data with government and multilateral partners** via the **Data for Impact (DFI)** program (partners listed include the World Bank, IDB, IMF, OECD, Destatis, UNDP).
- 📄 From the source: **Sharing data and commentary with media** (examples listed: CNBC, WSJ, NBC News, Financial Times) about timely issues (remote work, gender gap, climate change).

📄 From the source: Interest in these insights grew a lot. Over eight years, EGRI says it **quadrupled the number of partner teams** it works with, from **two major stakeholders (2015)** to **eight (2023)**. More consumers means more ways the same data must be delivered (dashboards, reports, analyses, APIs), and more chances for a “small” data issue to spread widely.

📄 From the source: The post highlights several “pain points” that come with growth:

- 📄 From the source: **Timeliness and correctness** matter. If data is stale or wrong, EGRI can lose trust. The post gives a concrete risk: a media outlet could publish incorrect Economic Graph data, which could reduce trust with their readership.
- 📄 From the source: **High request volume and varying deadlines**: EGRI handles **50+ requests per month** for data and insights, often requiring several datasets. Timelines range from “a few days” to “a couple of weeks.”
- 📄 From the source: EGRI also does **proactive research** to create new metrics (an example metric name given is **Labor Market Tightness**).
- 📄 From the source: **Privacy must be protected**. LinkedIn members rely on LinkedIn to keep their data secure; EGRI must manage what data it collects and uses, and use secure infrastructure for storage and processing.

📄 From the source: To address these needs, EGRI assembled a “Data Foundations Team” (nicknamed **Team Asimov**) with a charter to develop and manage a broader data ecosystem. The team’s guiding principles are:

1. 📄 From the source: **Availability**: data should be available to the broader team, near real-time, so it reflects current trends.
2. 📄 From the source: **Reliability**: consumers must trust the data’s quality.
3. 📄 From the source: **Discoverability**: consumers must be able to find the right data sources and access them, even when data is scattered across the organization.
4. 📄 From the source: **Governance**: enforce appropriate use and identify privacy risks.
5. 📄 From the source: **Accordance**: tools alone aren’t enough—success requires buy-in, pilot programs, quarterly reviews, and ongoing support.

📄 From the source: The post then grounds the “ecosystem” in a case study: the **LinkedIn Hiring Rate (LHR)**, described as their “most well-known and oft-cited flagship metric.”

📄 From the source: LHR needs input data from across LinkedIn (the post lists member profile attributes like **work positions**, **geographic locations**, and **companies** members work for). It also relies on LinkedIn’s **Knowledge Graph** (built from entity taxonomies like titles/companies/geographies and relationships), which powers LinkedIn products “using state-of-the-art AI systems.”

📄 From the source: Once upstream data sources are processed and prepared, Team Asimov publishes them to LinkedIn’s **Unified Metrics Platform (UMP)**, where LHR is computed using **Apache Spark** (the post calls out Spark’s performance and fault tolerance). Publishing on UMP makes LHR usable broadly across the company: for internal analyses, for external partner work, and potentially as future ML features.

📄 From the source: The post also names **Darwin**, described as a unified “one-stop” data science platform used by data scientists to interact with the metric using different query and storage engines for exploration, analysis, and visualization.

📄 From the source: To ensure quality, Team Asimov uses **Data Sentinel** to deploy “data assertions” (tests) for input/output validity and to identify and alert on anomalies. As part of UMP configuration, Team Asimov makes LHR available on an internal **Retina 2 Pinot cluster** for charting and dashboarding. (The post later footnotes **Retina** as an internal reporting platform tailored to LinkedIn’s visualization needs, and indicates it supports use cases like LHR.)

📄 From the source: After publishing, LHR and associated datasets become discoverable in **DataHub**, a metadata platform. Consumers can find datasets, understand schema/fields, request access, and see owners/contacts. The post also says DataHub provides a UI to monitor metadata and dataset health over time, which is useful for the Asimov team.

📄 From the source: For **external usage**, the post describes a future where DFI partners (e.g. Destatis) can query LHR via an **API**. In this architecture: UMP ingests LHR into **Pinot**, Pinot serves “real-time analytics infrastructure,” and a partner-facing API (being developed with the **K2 engineering team**) would let trusted external partners query LHR.

📄 From the source: The post explicitly ties this to the Accordance principle: Team Asimov has limited resources, so alignment on prioritization matters. The team publishes prioritization principles, curates DataHub lists, and reviews them quarterly to keep them fresh. They also run retrospectives and socialize learnings in quarterly reviews to keep the full EGRI team aware of progress.

📄 From the source: Next steps include onboarding more metrics into the ecosystem, integrating LinkedIn’s “cutting-edge differential privacy tools” into the stack, and developing “high-performance data flows” to collaborate more strongly with governments and multilateral orgs through DFI.

📄 From the source: The post ends with acknowledgments and provides a definition of LHR:

- 📄 From the source: **LinkedIn Hiring Rate (LHR)** is the percentage of members who added a new employer to their profile in the same month the new job began, divided by the total number of members in the United States (or a given country).
- 📄 From the source: The number is **indexed to the average month in 2016**: e.g. an index of **1.05** means 5% higher than the average month in 2016.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Economic Graph | LinkedIn’s internal framing for its large-scale dataset about the workforce and economy, derived from member profiles and platform activity, used to produce labor market insights. |
| Economic Graph Research and Insights (EGRI) | The team/org at LinkedIn producing labor market insights since 2015 using LinkedIn data, for internal and external stakeholders. |
| Data Foundations team | The platform/infra-focused sub-team inside EGRI chartered to build and operate the ecosystem that makes metrics available, reliable, discoverable, and governed. |
| Team Asimov | EGRI’s Data Foundations team nickname in the post. Treat it as the group responsible for foundational data infrastructure and operating processes. |
| Labor market insights | Aggregate indicators derived from LinkedIn data (not individual member data), meant to describe workforce and hiring trends for reports, partners, and media. |
| LinkedIn Workforce Report | A monthly report called out as one of the main “real-time insights” channels for EGRI metrics like LHR. |
| Data for Impact (DFI) | A program described as sharing economic data with government/multilateral partners so they can do research, program design, and investment strategy. |
| Destatis | Germany’s statistical authority, cited as an example DFI partner that uses the hiring rate in a dashboard, and a motivating API use case. |
| Knowledge Graph | LinkedIn’s graph of entities (titles, companies, geographies, etc.) and relationships used to structure messy real-world data and power products and metrics. |
| Entity taxonomy | Controlled vocabularies for types of entities (e.g., job titles, companies, geographies) that help map messy strings to canonical IDs. |
| LinkedIn Hiring Rate (LHR) | The flagship metric in the post: percentage of members adding a new employer in the same month the new job began, divided by total members in a country, then indexed to average month in 2016. |
| Indexed metric | A normalization technique where raw rates are divided by a baseline (here: the average month in 2016) so trends are easier to compare. |
| Unified Metrics Platform (UMP) | LinkedIn internal platform mentioned as the place where metrics are computed, published, and integrated with downstream serving systems and quality checks. |
| Apache Spark | Distributed compute engine used (via UMP) for computing LHR; provides parallelism and fault tolerance for large batch computations. |
| Darwin | LinkedIn internal “one-stop” data science platform that provides data scientists access to query/storage engines for exploration and visualization. |
| Data Sentinel | LinkedIn internal data quality tool used to define “data assertions” and detect anomalies on inputs/outputs with alerting. |
| Data assertion | A programmatic check (like a test) over data, e.g. “no nulls in column X,” “monthly counts within expected bounds,” “schema matches expected.” |
| Anomaly detection (data) | Automated detection of unexpected changes in distribution/volume/relationships; here used to catch bad or stale LHR data before it spreads. |
| Apache Pinot (Pinot) | Distributed OLAP store for low-latency analytics queries over large datasets; here used to serve LHR for dashboards and future APIs. |
| Retina / Retina 2 | LinkedIn internal reporting/visualization platform; “Retina 2 Pinot cluster” refers to a Pinot cluster backing dashboards and charting. |
| Dashboarding / charting | Self-serve visualization and reporting use cases the post cites as important for sharing monthly updates and comparisons. |
| DataHub | LinkedIn’s metadata management platform used for dataset discovery, schema/field documentation, access workflows, ownership, and dataset health views. |
| Discoverability | Ability for a consumer to find the right dataset/metric, understand it, and get access without tribal knowledge. |
| Governance (data) | Policies/processes controlling what data can be used by whom, for what purpose, and with what privacy/security protections. |
| Accordance | The post’s term for socio-technical alignment: buy-in, pilots, quarterly reviews, and support processes so tools are actually adopted. |
| K2 engineering team | LinkedIn internal engineering team partnering with Asimov to build an API so trusted external partners can query LHR. |
| Differential privacy | A privacy technique (mentioned as “cutting-edge tools”) that adds carefully calibrated noise to outputs so aggregates are useful while individual contributions remain protected. |
| Near real-time | The post’s requirement that data be available quickly enough to reflect current trends; typically implies frequent refreshes and low-latency serving. |
| Reliability (data platform) | Here: having correct, consistent, and monitored metrics so consumers can trust their analyses and publications. |
| Availability (data platform) | Here: pipelines and serving systems are “up” and fresh often enough that analysis requests can be turned around quickly. |
| Dataset health | Metadata and signals indicating whether a dataset is fresh, complete, within expected ranges, and safe to use. |

## TL;DR (5 bullets max)

- **Team Asimov** built a data “ecosystem” so EGRI metrics like **LinkedIn Hiring Rate** are **available, reliable, discoverable, and governed**, not just computed once.
- **UMP + Spark** compute and publish the metric, while **Data Sentinel** adds automated quality assertions and anomaly alerting.
- **Pinot (Retina 2)** serves low-latency analytics for dashboards today and a partner-facing **API** (with **K2**) in the future.
- **DataHub** turns the metric into a product: schema, owners, access, and health are visible so others can safely self-serve.
- The hard part isn’t only tech: **Accordance** (buy-in, prioritization, quarterly reviews) is treated as first-class “infrastructure.”

## 1. Prerequisites — concepts you need first

### 1.1 Indexed metrics (baselines) and why teams use them

**What it is:** An indexed metric divides a raw metric by a baseline so you can compare changes over time without staring at tiny percentages.

**Why it matters here:** LHR is explicitly “indexed to the average month in 2016.” Understanding the index is required to interpret numbers like 1.05.

**How it works (tiny example):** Suppose raw hiring rate in the US is \(0.40\%\) in March 2016 on average, and \(0.44\%\) in some later month. The index is \(0.44 / 0.40 = 1.10\). You’d report “10% above the 2016 average,” even if the absolute difference is \(0.04\%\).

### 1.2 Batch analytics with Spark (why it’s used for “metrics computation”)

**What it is:** Apache Spark is a distributed compute engine that runs transformations and aggregations in parallel across many machines.

**Why it matters here:** The post says UMP leverages Spark for LHR to get performance and fault tolerance. LHR is an aggregate over many members and time periods, which is a classic Spark workload.

**How it works (tiny example):** If you have rows like `(member_id, new_employer_month, country)`, Spark can `groupBy(country, month).count()` across a cluster. If one executor crashes mid-job, Spark re-runs the lost tasks using lineage (recomputing partitions) so the job completes.

### 1.3 OLAP stores (like Pinot) vs row stores

**What it is:** An OLAP store is optimized for analytical queries (group-bys, filters, time series) with low latency over large datasets.

**Why it matters here:** The post uses Pinot for “real-time analytics infrastructure” and dashboards, plus an eventual API. You need low-latency queries like “monthly hiring rate by geo and industry.”

**How it works (tiny example):** Data is stored in columnar segments with indexes (e.g., on time and dimensions). A query like “month=2023-05 AND country=US” can prune segments and scan only a few columns, returning quickly.

### 1.4 Data assertions and anomaly detection (treat data like code)

**What it is:** Data assertions are tests over data. Anomaly detection flags unexpected changes in volume/distribution.

**Why it matters here:** The post’s main risk is publishing wrong/stale numbers and losing trust; assertions + anomalies are the guardrails.

**How it works (tiny example):** If the denominator “total members in US” drops 20% overnight, a rule like “denominator within ±2% of trailing 8-week median” can alert before a dashboard or report updates.

### 1.5 Metadata catalogs (DataHub) and “discoverability”

**What it is:** A metadata catalog stores dataset/metric definitions, schema, owners, lineage, and access instructions in one searchable place.

**Why it matters here:** EGRI has many consumers and datasets; discoverability avoids tribal knowledge and reduces repeated “what table should I use?” requests.

**How it works (tiny example):** A consumer searches for “hiring rate,” sees the canonical dataset, reads the definition and fields, requests access, and learns who owns it—without asking around in Slack.

### 1.6 Governance and privacy (including differential privacy)

**What it is:** Governance is policy + enforcement about appropriate access and use. Differential privacy (DP) is a technique to provide aggregate insights while protecting individuals by adding controlled noise.

**Why it matters here:** The post emphasizes protecting member privacy while serving more partners and channels, and explicitly says DP tools will be integrated into the data stack.

**How it works (tiny example):** Instead of reporting an exact count of hires in a small region (which might leak identity), a DP mechanism can add noise and apply thresholds so outputs remain statistically useful but resist re-identification.

## 2. The problem

📄 From the source: EGRI’s output and audience expanded fast: partner teams grew from **2 → 8** (2015 to 2023), and EGRI handles **50+ requests per month** with deadlines from days to weeks. As more partners depend on the data, the cost of a mistake rises.

### What “broken” looks like in a data insights org

🧠 Engineering knowledge: In this kind of org, the failure modes aren’t just pipeline crashes. The worst problems are:

- **Silent correctness bugs** (a join key change, a taxonomy update, a backfill that double-counts).
- **Stale data** (pipeline runs but doesn’t incorporate late updates; “near real-time” expectations are missed).
- **Undocumented datasets** (consumers pick the wrong table or misinterpret fields).
- **Privacy or compliance drift** (data is repurposed without appropriate controls).

📄 From the source: The post’s concrete risk example is loss of trust if media publishes incorrect data. That’s not an abstract “data quality” issue—it’s reputational and potentially policy-impacting.

### Requirements (implied by the post)

📄 From the source:

- **Availability**: data should be accessible broadly, in near real-time.
- **Reliability**: data must be trustworthy.
- **Discoverability**: consumers must be able to find and understand the correct sources.
- **Governance**: member privacy must be protected with robust controls.
- **Accordance**: adoption requires buy-in and operational processes.

🧠 Engineering knowledge: Translating that into engineering constraints typically means:

- Versioned metric definitions and reproducible computations.
- Automated validation gates before publication.
- A serving layer that supports self-serve exploration + stable APIs.
- Strong access control and privacy-aware aggregation.
- Documentation/ownership as part of publishing, not an afterthought.

## 3. The solution at a glance

📄 From the source: Team Asimov builds a layered ecosystem: compute metrics with UMP+Spark, validate with Data Sentinel, serve with Pinot (Retina 2), enable discovery/governance with DataHub, and support data scientists via Darwin—then extend to external partners through an API with the K2 team.

```mermaid
flowchart LR
  subgraph S["LinkedIn source data (member + entity data)"]
    P["Member profile positions\n(new job + start date)"]
    G["Member geographies"]
    C["Company entities"]
    T["Taxonomies + entity mappings\n(titles, companies, geos)"]
  end

  KG["Knowledge Graph\n(canonical entities + relationships)"]
  UMP["Unified Metrics Platform (UMP)\n(metric compute + publishing)"]
  SP["Apache Spark jobs\n(aggregations + indexing)"]
  DS["Data Sentinel\n(assertions + anomaly alerts)"]
  DH["DataHub\n(metadata + schema + ownership + access + health)"]
  PN["Apache Pinot\n(analytics serving)"]
  RT["Retina 2\n(dashboards + charting)"]
  DW["Darwin\n(data science workspace)"]
  API["Partner API\n(in progress with K2)"]
  EX["Trusted external partners\n(DFI, media, governments)"]

  P --> KG
  G --> KG
  C --> KG
  T --> KG
  KG --> UMP
  UMP --> SP
  SP --> DS
  DS --> UMP
  UMP --> DH
  UMP --> PN
  PN --> RT
  PN --> API
  UMP --> DW
  DH -. "discover + request access" .-> DW
  API --> EX
```

In one sentence: **UMP** is the “metric factory,” **Data Sentinel** is the “quality gate,” **Pinot** is the “serving engine,” **DataHub** is the “catalog + governance wrapper,” and **Darwin/Retina/API** are the “ways humans and partners consume the metric.” 📄 From the source: This stack is meant to scale both internal usage and future external API access.

## 4. How it works — step by step

We’ll trace one concrete running example end-to-end: computing and serving the LinkedIn Hiring Rate for the US for a month, then indexing it to the 2016 baseline.

### Running example: compute LHR for May 2023 (toy numbers)

📄 From the source: LHR counts members who “added a new employer to their profile in the same month the new job began,” divided by total members in the country, and indexed to average month in 2016.

💭 Assumption / hypothetical: To keep the math followable, pretend we’re only looking at 10 US members (real LHR uses far more). For May 2023:

| member_id | country | new employer added? | job began month | employer_added_month |
|---:|---|---|---|---|
| 1 | US | yes | 2023-05 | 2023-05 |
| 2 | US | yes | 2023-05 | 2023-05 |
| 3 | US | yes | 2023-04 | 2023-05 |
| 4 | US | no | - | - |
| 5 | US | yes | 2023-05 | 2023-05 |
| 6 | US | no | - | - |
| 7 | US | no | - | - |
| 8 | US | yes | 2023-05 | 2023-05 |
| 9 | US | yes | 2023-05 | 2023-05 |
| 10 | US | no | - | - |

Members counted in numerator are those with `job began month == employer_added_month == 2023-05`. That’s members {1,2,5,8,9} → **5 hires**.

- Raw hiring rate \(= 5 / 10 = 0.50\) (50% in this toy dataset).
- 💭 Assumption / hypothetical: Say the average month in 2016 in this toy world had raw rate \(0.40\).
- Indexed LHR \(= 0.50 / 0.40 = 1.25\), meaning “25% above the 2016 baseline.”

### End-to-end flow (from data → metric → dashboards → external API)

1. 📄 From the source: **Source data arrives**: member profiles provide positions/employers and job start dates; other sources provide member geographies and company entities.
2. 📄 From the source: **Structure the messy world**: taxonomies and relationships feed LinkedIn’s **Knowledge Graph**, turning raw strings into canonical entities (e.g., company IDs, geo IDs).
3. 🧠 Engineering knowledge: **Build “events” suitable for counting**: derive a record like `(member_id, country, job_start_month, employer_added_month, employer_id, geo_id, title_id, …)`.
4. 📄 From the source: **Compute LHR in UMP using Spark**: Spark aggregates the numerator and denominator at the required grain (by month + country, possibly with additional dimensions).
5. 📄 From the source: **Quality gates with Data Sentinel**: assertions validate inputs/outputs and anomalies alert the team if something is off.
6. 📄 From the source: **Publish for internal consumption**:
   - LHR is made available to data scientists through **Darwin** for analysis/visualization.
   - LHR is ingested into **Pinot (Retina 2 cluster)** for charting and dashboarding, enabling comparisons (month-over-month, year-over-year).
7. 📄 From the source: **Document and govern in DataHub**: consumers discover the dataset/metric, read schema/definition, request access, and see contacts/ownership; Asimov monitors dataset health.
8. 📄 From the source: **Serve externally (planned)**: UMP → Pinot provides analytics serving; an API under development with **K2** will let trusted partners query LHR.

### Sequence diagram: “publish and consume LHR”

```mermaid
sequenceDiagram
  participant Src as LinkedIn data sources
  participant KG as Knowledge Graph
  participant U as UMP
  participant Sp as Spark compute
  participant Sen as Data Sentinel
  participant Pin as Pinot (Retina 2)
  participant Hub as DataHub
  participant Dar as Darwin
  participant Ret as Retina dashboards
  participant Api as Partner API (K2)
  participant Ext as Trusted partners

  Src->>KG: Provide member + entity data
  KG->>U: Provide curated inputs for metric
  U->>Sp: Run LHR aggregation + indexing
  Sp->>Sen: Emit input and output datasets
  Sen->>U: Pass or alert on assertions
  U->>Pin: Publish LHR time series for serving
  U->>Hub: Publish metadata, schema, ownership
  Pin->>Ret: Power charts and dashboards
  U->>Dar: Enable exploration and analysis
  Ext->>Api: Query LHR slices
  Api->>Pin: Run analytics query
  Api->>Ext: Return aggregated results
```

## 5. Deep dive — internals

### 5.1 Inputs: turning profile updates into “countable” facts

In simple terms: LHR requires a precise definition of “a hire” using profile updates and job start dates, and those definitions must be stable across time so trends are meaningful.

📄 From the source: LHR uses member profile data (positions, geographies, companies) and relies on taxonomies + Knowledge Graph relationships.

🧠 Engineering knowledge: A typical data model for the numerator needs at least:

- `member_id`
- `country` (or geo ID mapped to country)
- `employer_id` (canonical company ID from Knowledge Graph)
- `job_start_date` (normalized to month)
- `employer_added_timestamp` (when the member added the new employer to profile)

💭 Assumption / hypothetical: A “hire event candidate” table might look like:

| member_id | employer_id | job_start_month | employer_added_month | country |
|---:|---:|---|---|---|
| 1 | 42 | 2023-05 | 2023-05 | US |
| 3 | 77 | 2023-04 | 2023-05 | US |

Then “counts as a hire” is simply `job_start_month == employer_added_month`.

Why this is tricky in production (and why Knowledge Graph matters):

- 🧠 Engineering knowledge: Company names are messy (“Meta”, “Facebook”, “Meta Platforms”), so you need canonical IDs and merges.
- 🧠 Engineering knowledge: Geographies can be entered inconsistently (“SF Bay Area”, “San Francisco”, “CA”), so you need a taxonomy mapping to stable geo IDs.
- 🧠 Engineering knowledge: Profile updates can be late or edited (someone adds a job start date later), so the pipeline must decide how to handle late changes and backfills.

### 5.2 Metric computation in UMP with Spark

In simple terms: UMP is the “metric factory,” and Spark is the engine that runs the large aggregations and produces an officially published LHR table.

📄 From the source: Team Asimov passes prepared data into UMP for metrics computation, leveraging Spark for performance and fault tolerance.

🧠 Engineering knowledge: One way to compute LHR at `(month, country)` grain is:

- Numerator: count distinct members with `job_start_month == employer_added_month == month`.
- Denominator: count total members in that country (or an “eligible population” definition, if required).

💭 Assumption / hypothetical: Spark-ish pseudocode:

```text
hires = events
  .filter(job_start_month == month && employer_added_month == month)
  .groupBy(month, country)
  .agg(countDistinct(member_id) as hires)

population = members_by_month
  .groupBy(month, country)
  .agg(countDistinct(member_id) as total_members)

lhr_raw = hires.join(population, ["month", "country"])
  .withColumn("raw_rate", hires / total_members)

baseline_2016 = lhr_raw.filter(year(month) == 2016)
  .groupBy(country)
  .agg(avg(raw_rate) as baseline_rate_2016_avg_month)

lhr_indexed = lhr_raw.join(baseline_2016, ["country"])
  .withColumn("lhr_index", raw_rate / baseline_rate_2016_avg_month)
```

🧠 Engineering knowledge: What Spark “fault tolerance” means here is mostly:

- Data partitions are processed independently; failed tasks are retried.
- If an executor dies, Spark can recompute lost partitions from lineage.
- Checkpointing/materializing intermediate results reduces expensive recomputation.

### 5.3 Data Sentinel: quality assertions and anomaly alerting

In simple terms: Data Sentinel is the safety net that prevents bad LHR from being published silently by continuously testing and monitoring the metric’s inputs and outputs.

📄 From the source: Data Sentinel allows quick deployment of data assertions and automatic anomaly identification + alerting.

🧠 Engineering knowledge: Assertions typically fall into four buckets:

| Assertion type | Example | Why it helps |
|---|---|---|
| Schema | “column `country` exists and is non-null” | Catches breaking upstream changes quickly. |
| Volume | “row count within expected bounds” | Detects missing partitions or duplication. |
| Distribution | “top countries share not wildly different” | Detects skew from bad joins/mappings. |
| Business invariants | “index baseline exists for each country” | Prevents divide-by-zero / missing baseline. |

💭 Assumption / hypothetical: A minimal set for LHR could include:

- Output freshness check: the latest month partition is present by an expected deadline.
- Null checks on `country`, `month`, `lhr_index`.
- Rate sanity: raw rate in \([0,1]\).
- Sudden change detection: e.g., alert if month-over-month change > X standard deviations.

### 5.4 Serving and self-serve analytics: Pinot + Retina 2

In simple terms: Pinot is used so analysts and dashboards can slice and trend LHR quickly, without running Spark for every question.

📄 From the source: LHR is made available on an internal “Retina 2 Pinot cluster” for charting/dashboarding, enabling month-over-month and year-over-year comparisons.

🧠 Engineering knowledge: The data model served to Pinot is usually a denormalized fact table designed for filtering and grouping:

💭 Assumption / hypothetical:

| month | country | lhr_index | raw_rate | hires | total_members |
|---|---|---:|---:|---:|---:|
| 2023-05 | US | 1.05 | 0.0044 | 220000 | 50000000 |

The “dashboard query” pattern is then simple:

- Filter by `country = 'US'` and a time range.
- Plot `lhr_index` over time.
- Compute comparisons: MoM, YoY (which can be derived in the client or via Pinot query).

🧠 Engineering knowledge: Why a dedicated analytics store matters:

- Dashboards need sub-second to few-second latencies.
- Many consumers will ask similar questions repeatedly.
- You don’t want ad hoc queries to load the batch compute cluster.

### 5.5 DataHub: making a metric a “data product” (discoverability + governance)

In simple terms: DataHub is the control plane for humans—it tells people what LHR is, where it lives, who owns it, and how to get access safely.

📄 From the source: DataHub provides dataset discovery, schema and relevant fields, permission workflows, contacts, and health monitoring.

🧠 Engineering knowledge: For a metric like LHR, the “definition” is as important as the table itself. A high-quality DataHub entry usually includes:

- Metric definition (including edge cases like timing and eligibility).
- Source datasets and lineage.
- Schema with field meanings and units (raw rate vs index).
- Owners, on-call/contact, and SLA expectations (freshness).
- Access restrictions and approved use cases (privacy governance).

💭 Assumption / hypothetical: A “consumer self-serve” workflow looks like:

1. Search “hiring rate” in DataHub.
2. Open “LinkedIn Hiring Rate (LHR)” dataset entry.
3. Read definition and confirm it matches intended use.
4. Request access; approvals route to owners/governance group.
5. Use the provided Pinot/Darwin links to query.

### 5.6 Darwin: enabling analysis without bespoke data plumbing

In simple terms: Darwin is where data scientists do the work, and the goal of the foundations stack is to make Darwin access “boring” and reliable.

📄 From the source: Darwin is a unified “one-stop” data science platform providing multiple query/storage engines for exploratory analysis and visualization.

🧠 Engineering knowledge: The key platform goal is to avoid each analysis request turning into bespoke data wrangling:

- The metric is already computed, validated, and published.
- Data scientists can focus on interpretation, not pipeline spelunking.
- The “surface area” (Pinot table + definitions + dashboards) is stable.

💭 Assumption / hypothetical: What “one-stop” means in practice is that a data scientist can do common tasks without changing tools or reinventing connectors. A simple mapping might look like:

| Data scientist task | Typical best-fit engine (example) | What the foundations stack supplies |
|---|---|---|
| Explore recent trends | Pinot (fast time series slices) | Fresh LHR table in Pinot + known dimensions |
| Validate a surprising spike | Spark/UMP outputs (recompute + debug) | Reproducible metric job + quality signals |
| Join LHR with another dataset | A query engine over curated tables | Governed access + documented schema in DataHub |
| Share results broadly | Retina dashboards | A stable served dataset + standardized definitions |

### 5.7 External delivery: an API on top of Pinot (with K2)

In simple terms: the post’s future direction is to offer LHR as a queryable product to trusted external partners, with Pinot as the analytics backend and an API layer enforcing security and governance.

📄 From the source: Team Asimov and the K2 engineering team are developing an API so trusted partners can query LHR; UMP ingests into Pinot which provides real-time analytics.

🧠 Engineering knowledge: An “API over analytics” has extra requirements beyond internal dashboards:

- Stable request/response contract and versioning.
- Authentication and authorization per partner.
- Query guardrails (limit dimensions, time ranges, min-aggregation thresholds).
- Privacy checks (especially if partners can slice data narrowly).

💭 Assumption / hypothetical: A partner API request might be:

```json
{
  "metric": "lhr_index",
  "country": "US",
  "from_month": "2022-01",
  "to_month": "2023-05",
  "group_by": ["month"]
}
```

And a response could be a time series:

```json
{
  "metric": "lhr_index",
  "unit": "index_vs_2016_avg",
  "series": [
    {"month": "2023-04", "value": 1.03},
    {"month": "2023-05", "value": 1.05}
  ]
}
```

📄 From the source: The post calls out differential privacy as future work, which fits naturally here: apply privacy mechanisms at the API layer (or precompute DP-safe aggregates) before returning results.

### 5.8 Accordance in practice: prioritization + reviews as “platform work”

In simple terms: adoption is an operational system—if you don’t prioritize, review, and support consumers, even the best stack won’t be used correctly.

📄 From the source: With limited resources, Asimov uses prioritization principles, curated DataHub lists, quarterly reviews for freshness, retrospectives, and quarterly learnings reviews.

🧠 Engineering knowledge: This is “platform product management” applied to data:

- Establish a roadmap of which metrics/datasets are most critical.
- Make the high-quality path the easiest path (well-documented, accessible, monitored).
- Regularly prune/refresh catalogs so consumers don’t find stale datasets.

📄 From the source: A concrete operating cadence is “curate lists on DataHub” and “review these lists quarterly.”

💭 Assumption / hypothetical: One lightweight quarterly review checklist could be:

| Review step | Question answered | Output artifact |
|---|---|---|
| Re-rank priorities | Which metrics unblock the most important partners and reports? | Updated prioritization list |
| Check dataset health | Are freshness, volume, and anomaly alerts stable? | Health summary, open issues |
| Verify definitions | Did any upstream changes require a metric definition update? | Change log entry, version bump if needed |
| Validate access paths | Can new consumers still self-serve via DataHub/Darwin/Retina? | Fixed links, updated docs, deprecated entries |
| Share learnings | What broke, what worked, what’s next? | Quarterly review + retrospective notes |

## 6. Scaling & performance math

The post doesn’t provide detailed throughput/latency numbers, so we’ll do back-of-envelope sizing with explicit assumptions and focus on where the real bottlenecks typically are.

### 6.1 Batch compute cost drivers (Spark)

💭 Assumption / hypothetical: Let:

- \(M\) = members in a country (e.g., US).
- \(E\) = number of “position change / new employer” events processed per month.
- \(D\) = number of dimensions you want to slice by (geo, industry, title, company size, etc.).

Computing LHR at country-month grain is \(O(E)\) for the numerator plus whatever it costs to compute/populate the denominator. But computing many slices (e.g., by geo × industry × title) can multiply work:

- If you compute all slices naively, work can resemble \(O(E \times D)\).
- Practical systems push this into “group-bys over many dimensions,” which increases shuffle volume and memory pressure.

🧠 Engineering knowledge: The “real” bottleneck in Spark metric pipelines is often:

- Shuffle-heavy aggregations (network + disk spill).
- Skew (hot keys like “US” or huge geos).
- Late-arriving updates causing backfills.

### 6.2 Serving cost drivers (Pinot)

💭 Assumption / hypothetical: Suppose the external API attracts 100 trusted partners, each running dashboards that hit the API at 1 request per minute at peak. That’s:

- Peak QPS \(\approx 100 / 60 \approx 1.7\) QPS (small),
- but each request might expand into multiple Pinot queries (e.g., “group by month + dimension”), and internal traffic (Retina dashboards) can be much higher.

🧠 Engineering knowledge: Pinot tends to bottleneck on:

- High-cardinality group-bys (many unique values).
- Poor segment pruning (time ranges too wide, no filters).
- Query concurrency spikes (dashboards refreshing at the same time).

Mitigations are usually:

- Pre-aggregations/materialized views for common slices.
- Tight API query constraints (max range, max group-by cardinality).
- Caching at the API layer for common queries.

### 6.3 Freshness (near real-time) vs correctness (late data)

📄 From the source: Availability is framed as “near real-time” and reliable.

🧠 Engineering knowledge: There’s a fundamental tradeoff:

- If you publish too early, you risk missing late profile updates and producing unstable numbers.
- If you wait too long, you miss “near real-time” expectations.

This is where Data Sentinel-style monitoring helps: you can publish frequently but block/alert when late data or anomalies exceed thresholds.

### 6.4 What changes at 10x and 100x scale

📄 From the source: partner demand has been growing; scaling output is a core motivation.

🧠 Engineering knowledge:

- **10x more consumers** mostly stresses **discoverability + governance + support** first (more “how do I use this safely?”), then serving concurrency.
- **100x more consumers** forces stronger productization: stricter contracts, caching, precomputed aggregates, and more automation in access workflows and monitoring.
- **10x more dimensions/slices** tends to dominate compute/storage costs; it pushes you toward a curated set of supported slices and careful preaggregation design.

## 7. Design decisions & alternatives

The post names LinkedIn’s chosen components. Here’s why those choices make sense, and what alternatives usually look like.

### 7.1 Why “metrics platform + catalog + serving” instead of ad hoc tables

📄 From the source: The goals are availability, reliability, discoverability, governance, and accordance.

🧠 Engineering knowledge: Ad hoc pipelines fail those goals because:

- Each metric becomes a bespoke artifact with inconsistent definitions.
- Quality checks are inconsistent or missing.
- Ownership and documentation decay.

### 7.2 Component tradeoff table (typical alternatives)

| Need | LinkedIn tool in post | Typical alternatives | When the alternative might be better |
|---|---|---|---|
| Metric compute + publishing | UMP + Spark | Custom Spark jobs, dbt + warehouse, Flink/Beam | If your org is warehouse-first, or you need true streaming semantics for the metric. |
| Data quality checks | Data Sentinel | Great Expectations, Deequ, custom checks | If you want open-source portability or custom statistical methods. |
| Low-latency analytics serving | Pinot (Retina 2) | Druid, ClickHouse, BigQuery BI Engine | If your workload is more ad hoc SQL or you prefer a single warehouse for serving. |
| Metadata + discovery | DataHub | Amundsen, Collibra, Alation | If you need broader enterprise governance workflows or already standardized on a tool. |
| External delivery | API over Pinot (with K2) | Static exports, partner-specific dashboards, data sharing platforms | If partners don’t need interactive querying or the privacy model requires strict precomputed outputs. |

🧠 Engineering knowledge: The key design pattern is separation of concerns:

- Compute (Spark) is optimized for throughput and correctness.
- Serving (Pinot) is optimized for latency and concurrency.
- Catalog/governance (DataHub) is optimized for human workflows and safety.

## 8. Failure scenarios & operations

The post doesn’t list incidents, but it does emphasize preventing stale/incorrect publication and protecting privacy. Here are realistic failure modes and operational controls consistent with the described stack.

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Upstream schema change breaks metric | Data Sentinel schema assertion fails | LHR missing or wrong | Roll back schema change or update pipeline, re-run compute | Contract tests on upstream datasets; schema versioning |
| Late profile updates distort recent months | Sentinel anomaly alerts on MoM volatility | Trust loss, unstable reports | Recompute recent partitions, publish corrected numbers with notes | Define watermark/backfill policy; monitor lateness |
| Double-counting due to join bug | Sentinel distribution check flags spikes | Inflated hiring rate | Fix join logic, backfill, invalidate dashboards | Canary validation, code review on metric logic |
| Pinot ingest lag / missing segments | Freshness checks fail; dashboard gaps | Dashboards/API stale | Re-ingest partitions; scale ingestion | Monitoring on segment completeness; autoscaling ingestion |
| Wrong dataset used by consumers | Support tickets; inconsistent analyses | Conflicting numbers across teams | Point consumers to canonical DataHub entry; deprecate old datasets | Strong discoverability, curated lists, deprecation workflows |
| Unauthorized access to sensitive slices | Audit logs; governance alerts | Privacy/compliance incident | Revoke access; incident response; rotate credentials | Principle of least privilege; row/column-level security; partner-level auth |
| External API abuse or heavy queries | API rate metrics; query latency spikes | Serving instability | Rate limit, cache, tighten query constraints | API contracts with guardrails; caching; preaggregations |
| Metric definition drift over time | Reviews catch inconsistencies | Trend breaks, misinterpretation | Version definition; backfill consistently | Definition-as-code; governance review; change logs |

## 9. Critical evaluation

📄 From the source: The post is explicitly about building “infrastructure for delivering insights robustly, securely, and at scale.”

Strengths:

- 🧠 Engineering knowledge: Treats the metric as a **product** (compute + quality + serving + catalog), not a one-off analysis.
- 📄 From the source: Explicitly elevates **discoverability** and **governance** alongside availability/reliability.
- 🧠 Engineering knowledge: Pinot-backed dashboards plus a planned API is a practical “one serving layer, many consumers” design.

Risks / hidden hard parts:

- 🧠 Engineering knowledge: LHR definition depends on profile behavior (when people update profiles), which can change with UI/product changes; you need continuous validation that behavioral shifts aren’t mistaken for economic shifts.
- 🧠 Engineering knowledge: External APIs increase privacy risk because partners can try many slices; DP integration will be essential, but DP introduces utility-vs-privacy tradeoffs and requires careful budgeting.
- 🧠 Engineering knowledge: Accordance processes must scale; quarterly reviews can become bureaucratic unless supported by automation and clear SLAs.

Improvements (consistent with the post’s direction):

- 🧠 Engineering knowledge: Add explicit **metric versioning** and public change logs so internal/external consumers know when definitions or baselines change.
- 🧠 Engineering knowledge: Provide “safe default aggregates” for partners (preapproved dimensions) to reduce privacy and performance risk.
- 🧠 Engineering knowledge: Add reproducibility hooks: “given month X and version Y, reproduce the published value.”

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as a “data product platform” problem, not a “Spark job” problem:

- Requirements: correctness + freshness + privacy + self-serve scaling.
- Approach: separate compute, quality gates, serving, and catalog/governance.
- Execution: define metric as code, test it (assertions), publish to serving store, document and govern via catalog, then operationalize adoption via reviews and prioritization.

### Follow-up questions (with model answers)

1) **Q: How would you prevent publishing a wrong hiring rate?**  
<details><summary>Answer</summary>
Use layered controls: schema and invariants (nulls, bounds), freshness checks (latest partition present), distribution and volatility anomaly detection, and a “quality gate” so downstream publishing is blocked or flagged when checks fail. Add canary comparisons to prior runs and baselines before promoting to dashboards/API.
</details>

2) **Q: Why not serve directly from Spark output tables instead of Pinot?**  
<details><summary>Answer</summary>
Spark outputs are great for batch and exploration, but dashboards and APIs need low-latency, high-concurrency queries. An OLAP store like Pinot is optimized for this (segment pruning, columnar storage, indexes). It also reduces load on compute clusters and provides stable performance for self-serve use.
</details>

3) **Q: What’s the hardest part of turning a metric into an external API?**  
<details><summary>Answer</summary>
Governance and safety: stable contracts, partner auth, guardrails on query shape, caching, monitoring, and privacy enforcement (including preventing narrow slicing and handling low-count groups). Technical serving is necessary but not sufficient.
</details>

4) **Q: How would you handle late profile updates while staying “near real-time”?**  
<details><summary>Answer</summary>
Adopt a watermark/backfill policy: publish an initial estimate quickly, then “settle” values after a lateness window with controlled backfills. Monitor lateness and volatility so consumers understand stability. Clearly label “preliminary vs finalized” partitions if needed.
</details>

5) **Q: What does “discoverability” mean in practical engineering terms?**  
<details><summary>Answer</summary>
A searchable catalog entry that includes the canonical dataset, definition, schema, owners, lineage, freshness SLAs, and access path. Discoverability is successful when new consumers can answer “what is this metric, how do I use it correctly, and how do I get access?” without asking humans.
</details>

6) **Q: Where would you integrate differential privacy in this stack?**  
<details><summary>Answer</summary>
Prefer enforcing DP at the external-facing boundary (API layer) or by precomputing DP-safe aggregates for approved dimensions, because that’s where privacy risk is highest. Keep internal raw aggregates behind strict governance, and make DP configuration/versioning part of the metric contract.
</details>

Common mistakes candidates make:

- Focusing only on Spark performance and ignoring governance/discoverability.
- Treating dashboards as “nice to have” instead of core distribution infrastructure.
- Ignoring privacy risks of slicing and repeated querying in an API.
- Not discussing operational processes (on-call, SLAs, deprecation, audits).

## 11. Key insights & reusable patterns

- **Metrics are products**: compute + quality + serving + metadata + support.
- **Separate compute from serving**: batch engines for correctness/throughput, OLAP stores for interactive querying.
- **Make the “right dataset” the easiest dataset**: catalog entries, curated lists, ownership, access workflows.
- **Quality gates before publication**: assertions + anomaly detection prevent silent trust erosion.
- **Socio-technical adoption matters**: prioritization and regular reviews are part of platform reliability.

## 12. Common misconceptions

- **“If the pipeline runs, the metric is correct.”** A pipeline can run and still silently double-count or drift; you need semantic checks and anomaly detection.
- **“A catalog is documentation only.”** A good catalog is also governance (access control, owners, SLAs, health).
- **“An API is just a thin wrapper over SQL.”** External APIs require contracts, guardrails, caching, security, and privacy.
- **“Indexing makes the metric less precise.”** Indexing can make trends easier to interpret; the key is communicating the baseline and ensuring baseline stability.

## 13. Revision cheat sheet

- **LHR definition (source)**: \(\text{LHR} = \frac{\% \text{members who added new employer in same month job began}}{\text{total members in country}}\), then **index to avg month in 2016**.
- **EGRI pain points (source)**: growth **2 → 8** partner teams, **50+ requests/month**, trust risks from stale/incorrect data, privacy constraints.
- **Asimov principles (source)**: Availability, Reliability, Discoverability, Governance, Accordance.
- **Stack (source)**: Knowledge Graph inputs → **UMP + Spark** compute → **Data Sentinel** checks → **Pinot (Retina 2)** serving → **DataHub** catalog → **Darwin** analysis → API with **K2** for partners.

## 14. Self-test questions

1) Why does indexing LHR to an average month in 2016 help interpretation?  
<details><summary>Answer</summary>
It normalizes the raw rate to a stable baseline so you can compare relative changes over time easily (e.g., 1.05 means 5% above baseline), even if the raw percentage is small.
</details>

2) What’s the difference between “availability” and “reliability” for a metric platform?  
<details><summary>Answer</summary>
Availability is “can consumers access fresh data when they need it.” Reliability is “is the data correct and consistent so consumers trust it.” A system can be available but unreliable (fast wrong numbers).
</details>

3) Give two examples of Data Sentinel assertions you would add for LHR.  
<details><summary>Answer</summary>
Example: (1) raw rate must be in [0,1] and index must be positive; (2) output partition for the latest month must exist by the expected publish deadline; (3) alert if month-over-month change exceeds historical volatility.
</details>

4) Why use an OLAP store like Pinot for dashboards and an API?  
<details><summary>Answer</summary>
It provides low-latency, high-concurrency analytics queries using segment pruning and columnar storage, which is better suited than batch outputs for interactive workloads.
</details>

5) What does DataHub add beyond “a README in a repo”?  
<details><summary>Answer</summary>
A searchable system of record for datasets/metrics including schema, owners, lineage, access workflows, and health signals, which scales discovery and governance as the org grows.
</details>

6) Why does an external API increase privacy risk compared to internal dashboards?  
<details><summary>Answer</summary>
Partners can repeatedly query many slices, potentially narrowing down to small groups. You need strict auth, query guardrails, thresholds, and possibly differential privacy to prevent leakage.
</details>

7) What does the post mean by “Accordance,” and why is it important?  
<details><summary>Answer</summary>
It means buy-in and operational alignment: pilots, quarterly reviews, ongoing support. Without it, tools won’t be adopted correctly, and consumers will keep using inconsistent or unsafe datasets.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Building infrastructure to deliver labor market insights from LinkedIn data | Title; §§3–5 |
| Date | June 2, 2023 | Header |
| Authors | Dr. Patrick Driscoll and Akash Kaura | Header |
| Vision | Create economic opportunity for every member of the global workforce | 📰 intro |
| EGRI since 2015 | EGRI has worked since 2015 | 📰 intro |
| Insight type 1 | Monthly Workforce Report, newsletters, working papers, flagship reports | 📰 intro bullets |
| Insight type 2 | DFI program shares data with World Bank, IDB, IMF, OECD, Destatis, UNDP | 📰 intro bullets; Keywords (`DFI`, `Destatis`) |
| Insight type 3 | Media sharing with CNBC, WSJ, NBC News, Financial Times; topics remote work, gender gap, climate | 📰 intro bullets |
| Post promise | Describe how Asimov uses UMP, Pinot, DataHub; case study LHR | 📰 overview; §§3–5 |
| Growth | Partner teams quadrupled: 2 stakeholders (2015) to 8 (2023) | 📰 growth; §2; cheat sheet |
| Pain point: trust | Incorrect or stale data can cause loss of trust; media example | 📰 pain points; §2 |
| Request volume | 50+ requests per month; timelines days to weeks | 📰 pain points; §2 |
| Proactive research | Develop new metrics like Labor Market Tightness | 📰 pain points |
| Privacy requirement | Must protect member privacy; manage data and use secure infra | 📰 pain points; §1.6; §8 |
| Asimov charter | Data Foundations team created to build/manage data ecosystem | 📰 principles intro; Keywords |
| Principle 1 | Availability; near real-time access | 📰 principles; §2; §6.3 |
| Principle 2 | Reliability; consumers trust data | 📰 principles; §2; §5.3 |
| Principle 3 | Discoverability; find/access correct sources | 📰 principles; §1.5; §5.5 |
| Principle 4 | Governance; appropriate use and privacy risk identification | 📰 principles; §1.6; §5.5; §8 |
| Principle 5 | Accordance; buy-in via pilots, reviews, support | 📰 principles; §5.8 |
| Case study intro | Hiring Rate pipeline as example of ecosystem | 📰 case study; §§3–5 |
| LHR inputs | Member profile positions, geos, companies | 📰 case study; §5.1 |
| Taxonomies + Knowledge Graph | Knowledge Graph team builds taxonomies and relationships powering products with AI | 📰 case study; Keywords; §5.1 |
| UMP publish + Spark compute | Pass prepared data into UMP; Spark for performance/fault tolerance | 📰 case study; §§3–5.2 |
| Company-wide usage | LHR across org, media/policy work, possible ML feature | 📰 UMP paragraph; §5.2 |
| Darwin | Darwin is one-stop DS platform for query/storage engines, exploration/visualization | 📰 Darwin paragraph; Keywords; §5.6 |
| Data Sentinel | Deploy data assertions; validate input/output; anomaly identification + alerting | 📰 quality paragraph; Keywords; §5.3 |
| Pinot + Retina 2 | LHR available on Retina 2 Pinot cluster for dashboards; comparisons MoM/YoY | 📰 Retina/Pinot paragraph; Keywords; §5.4 |
| Workforce reports | LHR is featured in monthly Workforce Reports | 📰 (implicit in distribution) and Keywords; §5.4 usage |
| DataHub discoverability | Discover datasets, schema/fields, permissions, contacts | 📰 DataHub paragraph; Keywords; §5.5 |
| DataHub health monitoring | UI to monitor metadata and dataset health over time | 📰 DataHub paragraph; §5.5 |
| External usage: Destatis | Destatis dashboard cited; API expected for DFI partners | 📰 external usage; Keywords; §5.7 |
| UMP → Pinot | UMP ingests LHR to Pinot for real-time analytics | 📰 external usage; §§3–5.7 |
| Insight value examples | Hiring rate reveals growth/decline, skills demand, location strength | 📰 external usage; §4 |
| API with K2 | Developing API with K2 engineering team for trusted partner queries | 📰 external usage; Keywords; §5.7 |
| Resource constraint | Asimov limited resources; accordance drives prioritization | 📰 accordance section; §5.8 |
| Prioritization ops | Publish prioritization principles, curate DataHub lists, quarterly reviews | 📰 accordance section; §5.8 |
| Retrospectives | Keep EGRI abreast via retrospectives and quarterly reviews | 📰 accordance section; §5.8 |
| Next steps 1 | Onboard more metrics onto ecosystem | 📰 next steps |
| Next steps 2 | Integrate differential privacy tools into data stack | 📰 next steps; §1.6; §5.7 |
| Next steps 3 | High-performance data flows for stronger collaboration with governments/orgs via DFI | 📰 next steps; §5.7 |
| Acknowledgments | Thanks named people and teams (support, DFI partnership, K2, EGRI, policy/comms/editorial) | 📰 next steps and acknowledgments paragraph |
| Footnote 1 | LHR definition: percent adding new employer same month job began / total members; index to avg month in 2016; 1.05 means 5% higher | 📰 LHR definition; §1.1; §4 example; cheat sheet |
| Footnote 2 | Retina is internal reporting platform tailored to LinkedIn visualization needs | 📰 Retina explanation; Keywords; §5.4 |

## References

- [From the Economic Graph to Economic Insights: Building the Infrastructure for Delivering Labor Market Insights from LinkedIn Data](https://www.linkedin.com/blog/engineering/economic-graph/from-the-economic-graph-to-economic-insights-building-the-infra) (LinkedIn Engineering Blog, June 2, 2023)
