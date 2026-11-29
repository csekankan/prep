# Partitioning GitHub’s relational databases to handle scale — Explained

> **Concept:** 05-databases-storage-and-caching
> **Source:** [Partitioning GitHub’s relational databases to handle scale](https://github.blog/engineering/infrastructure/partitioning-githubs-relational-databases-scale/) · GitHub · September 27, 2021 (Updated March 2, 2022)
> **Related sources used:** [Vitess docs: Moving Tables (MoveTables)](https://vitess.io/docs/25.0/user-guides/migration/move-tables/)
> **Access notes:** Fully accessible via WebFetch. Related Vitess doc is for v25.0 and notes it is a development version.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: GitHub.com started with Ruby on Rails + a single MySQL database. Over time they split some features into separate MySQL databases (example: statuses), added read replicas, and adopted ProxySQL to reduce the number of connections opened against MySQL primaries.
📄 From the source: Even with that evolution, GitHub remained centered on one main MySQL cluster, `mysql1`, which stored much of the data for core GitHub experiences like users, repositories, issues, and pull requests. As GitHub grew, `mysql1` became a scaling and reliability bottleneck: scaling was largely “scale up”, and incidents on `mysql1` affected many features at once.
📄 From the source: In 2019 GitHub set a plan in motion to improve their ability to partition relational databases. Their core insight: **before you physically split tables across clusters, you need the application to behave as if those tables are already separated** so you don’t have queries/transactions spanning partitions.
📄 From the source: The work had two phases: (1) **virtual partitioning** via schema domains + SQL linters in the Rails app, then (2) **physical moves without downtime** once a schema domain was isolated.
📄 From the source: Results by 2021 included a **~50% load reduction** on the database hosts that used to house `mysql1`’s data, contributing to fewer database-related incidents and improved reliability.
📄 From the source: They report QPS. In 2019, `mysql1` averaged **950,000 queries/sec** total (replicas: **900,000 qps**, primary: **50,000 qps**). In 2021, with the same tables spread across multiple clusters, all hosts combined averaged **1,200,000 queries/sec** (replicas: **1,125,000 qps**, primaries: **75,000 qps**) while **average load per host halved**.
📄 From the source: Virtual partitioning begins with **schema domains**: tightly coupled tables frequently used together in joins/subqueries and transactions (example: a `gists` domain could contain `gists`, `gist_comments`, `starred_gists`). Schema domains are declared in YAML (`db/schema-domains.yml`) and linted so the config matches the schema and every table has an assigned domain.
📄 From the source: Two linters enforce domain boundaries. The **query linter** (dev/test/CI) rejects SQL that references tables from multiple domains; it supports an escape hatch comment `/* cross-schema-domain-query-exempted */` and GitHub upstreamed an ActiveRecord helper (`annotate`) to add it. The **transaction linter** runs in production with heavy sampling and reports transactions that span multiple domains.
📄 From the source: Exemptions become an explicit backlog. GitHub reduces them by changing query shapes: replace joins with multiple queries (for example use `preload` instead of `includes`), avoid join-heavy association patterns (they upstreamed `disable_joins` for `has_many`), and sometimes join datasets in Ruby. They use Scientist experiments to assess performance impact of reliability/performance changes.
📄 From the source: The transaction linter also surfaces data-model coupling. When transactional consistency is crucial, GitHub extracts data into new tables that belong to a single schema domain so those tables stay co-located (example they mention: dealing with polymorphic tables like `reactions`).
📄 From the source: Once a schema domain is virtually isolated, GitHub can move it physically without downtime using either (a) **Vitess** vertical sharding (VTGate in Kubernetes speaking MySQL protocol, routing via VTTablet; table moves powered by VReplication) or (b) a custom **write-cutover** using MySQL replication + ProxySQL routing. In the write-cutover flow, the destination starts by routing through ProxySQL to the source primary; the cutover script then temporarily blocks writes (HTTP 500s for writes), uses a GTID checkpoint to ensure the destination caught up, stops replication, flips ProxySQL routing, and re-enables writes. After preparation, the cutover took **a few tens of milliseconds** and caused only **a handful of user-facing errors** because it was done at low traffic. They used this process to split `mysql1` by moving **130 of their busiest tables at once** (repositories, issues, pull requests). They expect to use Vitess for most future migrations, but not every move fits due to deployment topology and read-your-writes considerations. They also use horizontal partitioning (sharding) and plan to write about it later.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Ruby on Rails | A web framework; here it’s the GitHub.com monolith and its database access layer (ActiveRecord). |
| ActiveRecord | Rails’ ORM; here it generates SQL and is extended with features like query annotations and `disable_joins`. |
| MySQL | The relational database used by GitHub.com; clustering, replication, primaries and replicas are central to the design. |
| Relational database | A DB that stores rows in tables and supports SQL, transactions, joins, etc. |
| `mysql1` | GitHub’s original “main” MySQL cluster housing many core tables (users, repos, issues, PRs). |
| Cluster | A group of MySQL hosts (primary + replicas) serving one logical database. |
| Primary | The MySQL host that accepts writes and replicates changes to replicas. |
| Replica / read replica | A MySQL host replicating from the primary; typically serves read queries to reduce primary load. |
| Replication | Mechanism to copy changes from a source MySQL to another host/cluster, used for HA and migrations. |
| GTID | Global Transaction ID; a MySQL replication concept used to identify a position in the replication stream for safe cutover. |
| ProxySQL | A MySQL proxy; here it multiplexes connections and enables fast routing changes between clusters/primaries. |
| Connection multiplexing | ProxySQL pooling many client connections into fewer server-side connections to reduce DB overhead. |
| Partitioning | Splitting data and load across multiple database clusters; includes vertical partitioning and sharding. |
| Vertical partitioning | Moving a set of related tables to a different cluster (functional split). |
| Horizontal partitioning / sharding | Splitting one table’s rows across multiple clusters based on a shard key (not detailed in this post). |
| Virtual partition | Application-level separation before physical split, enforced by tooling to avoid cross-partition queries/transactions. |
| Schema domain | GitHub’s unit of “tables that belong together”; boundaries are enforced so later moves are safe. |
| `db/schema-domains.yml` | Rails YAML config mapping schema domains to the tables inside them. |
| SQL linter | A tool that checks generated/issued SQL for policy violations (cross-domain queries/transactions). |
| Query linter | Linter enforcing that a single query references only one schema domain; used in dev/test/CI. |
| Transaction linter | Linter enforcing that a transaction touches only one schema domain; runs in production with sampling. |
| Sampling | Running checks for only a subset of requests to reduce overhead while still gathering representative data. |
| Query annotation | A comment added to SQL (for example `/* ... */`) to label or exempt queries for tooling. |
| Exemption | A recorded exception where a query is allowed to violate policy temporarily, tracked as backlog. |
| Join | SQL operation combining rows from multiple tables; here joins are dangerous when they cross schema domains. |
| Subquery | A query nested inside another; also can cross domains and must be controlled. |
| `preload` | ActiveRecord method that loads associations via separate queries, avoiding a join. |
| `includes` | ActiveRecord method that may choose a join or separate queries; join behavior can cause cross-domain queries. |
| `has_many :through` | Rails association pattern that often generates join queries across multiple tables. |
| `disable_joins` | A Rails/ActiveRecord option (upstreamed by GitHub) that prevents join queries for certain associations. |
| Scientist | A GitHub open-source library for safe experiments; here used to compare old vs new query implementations. |
| Polymorphic table | A table that stores rows for multiple “parent” types/features; can create cross-domain coupling (example: `reactions`). |
| Transaction | A group of queries executed atomically; MySQL guarantees apply only within one database instance. |
| Transactional consistency | Guarantee that related writes are all applied or none are, and reads see a consistent state. |
| “Read-your-writes” | A property where a user immediately sees their own recent writes; can be tricky during migrations/routing. |
| Vitess | A MySQL scaling system; here used to move tables online and potentially support sharding. |
| `VTGate` | Vitess gateway that apps connect to; routes queries to the correct MySQL backend using Vitess metadata. |
| `VTTablet` | Vitess component that sits near a MySQL instance and serves queries, participates in workflows. |
| VReplication | Vitess replication stream used to copy data and keep it in sync during migrations like MoveTables. |
| Kubernetes | GitHub runs some Vitess components (VTGate) in k8s; operational detail affecting deployment topology. |
| Write-cutover | GitHub’s custom fast cutover approach: replicate to a new cluster, then quickly switch routing. |
| Cutover window | The small period where writes may be blocked or errors occur while switching from source to destination. |

## TL;DR (5 bullets max)

- **GitHub’s `mysql1` cluster was a scaling and reliability blast radius**, so they built tooling to partition relational tables safely.
- **They first “virtually partitioned” in the Rails app** using schema domains + linters so queries/transactions don’t span future partitions.
- **They moved tables online** using either **Vitess MoveTables (VReplication)** or a **custom ProxySQL + replication write-cutover**.
- **They reported ~50% per-host load reduction** for the data that used to sit on `mysql1`, and fewer DB-related incidents.
- **Key lesson:** partitioning isn’t just moving data; it’s changing application query/transaction shapes to respect boundaries.

## 1. Prerequisites — concepts you need first

### SQL joins vs app-side joins
**What it is:** A SQL join combines rows from multiple tables in one query (for example repositories joined with users). An app-side join runs multiple queries and combines results in code (for example intersecting ID sets).
**Why it matters here:** GitHub’s query linter forbids cross-schema-domain joins. Many legacy Rails patterns “accidentally” join across domains.
**How it works (tiny example):**
- 💭 Assumption / hypothetical: `repositories(owner_id)` is in `repositories` domain and `users(id)` is in `users` domain.
- Cross-domain SQL join (forbidden after isolation):
  - `SELECT * FROM repositories JOIN users ON users.id = repositories.owner_id;`
- App-side join (allowed): query repos first, then query owners:
  - `repo_owner_ids = repos.pluck(:owner_id).uniq`
  - `owners = User.where(id: repo_owner_ids)`

### Transactions and “what you can guarantee”
**What it is:** A transaction is a unit of work where the database ensures atomicity and consistency for multiple statements.
**Why it matters here:** If tables move to different clusters, one MySQL transaction can’t cover them both (without extra distributed transaction machinery).
**How it works (tiny example):**
- Transaction on one DB:
  - `BEGIN; UPDATE issues SET ...; INSERT INTO issue_events ...; COMMIT;`
  - MySQL guarantees both happen together or neither.
- If `issues` and `issue_events` are on different clusters, you must choose:
  - change the data model (keep them together), or
  - accept weaker guarantees and build compensation/idempotency at the app layer.

### Replication and GTIDs
**What it is:** Replication copies writes from a primary to replicas (or from one cluster to another). GTIDs label the replication position using unique transaction IDs.
**Why it matters here:** GitHub’s write-cutover waits until the destination has applied up to a specific GTID so the destination is caught up before switching writes.
**How it works (tiny example):**
- Source primary reports last executed GTID: `gtid=abc:12345`.
- Destination polls until it has executed `abc:12345`.
- Then it can safely stop replicating and become the writer.

### Proxies and routing (ProxySQL)
**What it is:** A proxy sits between apps and databases, can pool connections, and route queries to different backends.
**Why it matters here:** GitHub uses ProxySQL to make cutover mostly a routing change, not an application redeploy.
**How it works (tiny example):**
- App connects to `proxysql.cluster_b`.
- Initially, ProxySQL routes to `cluster_a.primary`.
- Cutover updates ProxySQL so the same app connections now route to `cluster_b.primary`.

### “Virtual partitions” as an application contract
**What it is:** Treating parts of the schema as isolated “domains” inside the application, even before the physical database split exists.
**Why it matters here:** It prevents hidden cross-feature dependencies from turning a future split into a long tail of bugs.
**How it works (tiny example):**
- You declare:
  - domain `gists`: `gists`, `gist_comments`, `starred_gists`
  - domain `users`: `users`, `public_keys`, ...
- Tooling ensures:
  - every query and transaction stays within one domain,
  - so you can later move the domain to another cluster.

## 2. The problem

📄 From the source: GitHub’s original architecture centered on one main MySQL cluster (`mysql1`). As GitHub grew, this created two intertwined problems.

**Requirements (functional):**
- Keep GitHub.com features working while the database layout evolves.
- Allow teams to keep shipping features without constantly coordinating around “the partitioning project”.
- Move large, hot tables to new clusters without planned downtime.

**Requirements (non-functional):**
- Reduce blast radius: an incident in one database should not take down “most of GitHub”.
- Reduce load per host to lower incident frequency and give headroom for growth.
- Preserve correctness: avoid subtle cross-database transaction bugs when tables move.
- Keep developer ergonomics: catch violations early (dev/CI) rather than after production deploy.

**What the previous architecture did well:**
- Simple mental model: one main database.
- Strong transactional guarantees across many tables because they lived in one place.

**Why it broke at scale (in practice):**
- “Scale up” pressure: keep buying bigger machines for `mysql1`.
- Tight coupling: features implicitly depend on each other’s tables through joins and transactions.
- High blast radius: incidents affecting `mysql1` are user-visible across many product areas.

**Why “just split the DB” isn’t enough:**
- The Rails codebase may contain thousands of implicit cross-feature joins/transactions.
- If you move tables first, you will discover those dependencies at runtime (the worst time).
- You need a systematic way to find and remove cross-domain coupling before the physical split.

## 3. The solution at a glance

```mermaid
flowchart TD
  A["Rails app (ActiveRecord)"] --> B["Schema domains config<br/>(db/schema-domains.yml)"]
  A --> C["Query linter<br/>(dev/test/CI)"]
  A --> D["Transaction linter<br/>(prod, sampled)"]

  E["Domain is clean<br/>(no cross-domain queries or transactions)"] --> F["Ready to move physically"]

  F --> G["Move with Vitess<br/>(VTGate/VTTablet + VReplication)"]
  F --> H["Move with write-cutover<br/>(MySQL replication + ProxySQL routing)"]

  G --> I["Tables spread across clusters<br/>lower load, smaller blast radius"]
  H --> I
```

One-paragraph explanation:
GitHub made “partitionability” an explicit application constraint. They defined schema domains (table groupings) and enforced them with linters so that queries and transactions stay inside a domain. Once a domain is isolated, they can move the domain’s tables to another cluster using online migration tooling (Vitess MoveTables or a custom replication + ProxySQL write-cutover), reducing load and incident blast radius.

## 4. How it works — step by step

We’ll use one running example throughout: **moving the `repositories` domain out of `mysql1`**.

💭 Assumption / hypothetical: Suppose GitHub wants to move the following tables together because they are tightly coupled:
- `repositories`
- `issues`
- `pull_requests`

📄 From the source: In reality, GitHub moved 130 busy tables at once for repositories/issues/PRs during the `mysql1` split; we’ll treat our example as a simplified slice of that.

### Step-by-step flow (numbered)

1. **Define schema domains.**
   - Add `repositories`, `issues`, `pull_requests` to a schema domain named `repositories` in `db/schema-domains.yml`.
2. **Turn on query linter in dev/test and CI.**
   - Any query that touches, for example, `repositories` and `users` in the same SQL statement fails fast.
3. **Work through exemptions (backlog).**
   - Developers either rewrite queries to keep domain boundaries, or annotate them with the exemption comment temporarily.
4. **Turn on transaction linter in production (sampled).**
   - Observe which production transactions span domains, and fix the high-impact ones.
5. **Make “must-be-transactional” data co-resident.**
   - If `reactions` (polymorphic) is used transactionally with `issues`, extract issue-reaction data into a domain-local table so it can move together.
6. **Pick a physical move strategy.**
   - If Vitess is appropriate: use VTGate/VTTablet + VReplication for an online MoveTables workflow.
   - Otherwise: use MySQL replication to a destination cluster and run a write-cutover via ProxySQL.
7. **Cut over.**
   - Very short write blocking window (tens of ms per the source) causes a small number of write errors (handful, per the source).
8. **Operate post-move.**
   - Load is spread across more hosts and clusters; incidents in one cluster affect fewer features.

### Sequence diagram: developer experience with the query linter

```mermaid
sequenceDiagram
  participant Dev as Developer
  participant App as Rails app
  participant Lin as Query linter
  participant DB as MySQL

  Dev->>App: Write feature code using ActiveRecord
  App->>DB: Generate SQL for a request
  Lin->>Lin: Inspect SQL, extract table names
  Lin->>Lin: Check all tables belong to one schema domain
  alt Cross-domain query detected
    Lin->>App: Raise exception with message
    App->>Dev: Fail fast in dev/test or CI
  else Query is domain-safe
    App->>DB: Execute query
    DB->>App: Return rows
    App->>Dev: Feature works
  end
```

## 5. Deep dive — internals

### Schema domains (virtual partitions)

In simple terms: **schema domains are GitHub’s “move units”**—a named set of tables that should stay together because the app uses them together.

📄 From the source: Schema domains capture hidden dependencies and make boundaries explicit. They’re configured in YAML.

Example configuration (adapted from the source):

```yaml
gists:
  - gist_comments
  - gists
  - starred_gists
repositories:
  - issues
  - pull_requests
  - repositories
users:
  - avatars
  - gpg_keys
  - public_keys
  - users
```

How this helps physically later:
- If `repositories` domain is clean (no cross-domain queries/transactions), you can move all those tables together to a new cluster.
- If a feature wants data from another domain, it must do it with patterns that don’t require cross-domain joins/transactions.

### Query linter (preventing cross-domain SQL)

In simple terms: **the query linter prevents “oops, we joined across future partitions”** by failing in dev/test and CI.

📄 From the source: The linter verifies that only tables from the same schema domain appear in one SQL query. Violations throw an exception (in dev/test/CI). Developers can suppress with `/* cross-schema-domain-query-exempted */`.

Why this is powerful:
- It makes partitioning constraints visible at coding time.
- It creates a measurable backlog: every exemption is a “debt item” to remove.

Worked example: turning one join into two queries.

```ruby
# 💭 Assumption / hypothetical: repositories in 'repositories' domain,
# users in 'users' domain.

# BEFORE: cross-domain join (linter would reject)
Repository.joins(:owner).where(private: false)

# AFTER: two queries + Ruby join
repos = Repository.where(private: false)
owner_ids = repos.pluck(:owner_id).uniq
owners = User.where(id: owner_ids).index_by(&:id)
repos_with_owner = repos.map { |r| [r, owners[r.owner_id]] }
```

📄 From the source: They also upstreamed an ActiveRecord method (`annotate`) to add the exemption comment, so violations can be tracked while they’re being worked down.

Performance note:
🧠 Engineering knowledge: App-side joins can be slower if they increase round-trips or materialize huge ID lists, but they can also be faster when the database query planner picks poor join plans or when caching makes repeated lookups cheap. The blog explicitly notes they saw cases where the app-side join was surprisingly faster.

### Fixing Rails association patterns (`preload`, `disable_joins`)

In simple terms: **many Rails conveniences hide joins**, so GitHub needed safer association-loading patterns that don’t generate cross-domain joins.

📄 From the source: They frequently replace `includes` (which can create joins) with `preload` (which runs separate queries).

📄 From the source: For `has_many :through` relationships (which are join-heavy), they worked on a generic solution that was upstreamed: `has_many` gained a `disable_joins` option. This tells ActiveRecord to run multiple queries based on primary keys rather than doing SQL joins across tables.

Tiny worked example (conceptual):
- 💭 Assumption / hypothetical: `Repository` belongs to domain `repositories`, `User` to domain `users`.
- Goal: load owners for a set of repositories without cross-domain join.
- Plan: fetch repositories, collect owner IDs, fetch users by IDs.

Key tradeoff:
🧠 Engineering knowledge: This turns one potentially expensive join into two (or more) simpler queries. It reduces cross-domain coupling but can increase memory usage and request latency if not carefully bounded (for example, when `owner_ids` is huge).

### Transaction linter (preventing cross-domain transactions)

In simple terms: **the transaction linter finds “we rely on a single-DB transaction” assumptions** before you split tables across databases.

📄 From the source: It checks that all tables used in a transaction belong to one schema domain. Unlike the query linter, it runs in production but with heavy sampling to reduce overhead. Results are collected and analyzed to decide which code paths to update or which data models to adapt.

Why this is harder than queries:
🧠 Engineering knowledge: Cross-domain transactions often encode deep product invariants (for example “create issue” + “create notification” + “update counters” all atomically). If you split these, you must decide which invariants to relax, and how to handle partial failure.

📄 From the source: When transactional consistency is crucial, GitHub extracts data into new tables belonging to the same schema domain so those tables must move together.

Example: polymorphic coupling.
- 📄 From the source: `reactions` is polymorphic and can store reactions for issues, PRs, discussions.
- If you need issue reactions to be transactionally consistent with issue updates, you can’t keep `reactions` as one cross-feature table.
- Solution: extract domain-specific reaction data into a domain-local table (for example `issue_reactions`) so it can live with `issues`.

### Physical moves with Vitess (vertical sharding / MoveTables)

In simple terms: **Vitess can copy tables online and then flip routing so your app starts reading/writing the new copy with minimal disruption.**

📄 From the source: GitHub uses Vitess vertical sharding to move sets of tables without downtime.

📄 From the source: GitHub’s deployment model:
- Run `VTGate` in Kubernetes.
- App connects to `VTGate` using the MySQL protocol.
- `VTGate` routes to `VTTablet`, which talks to MySQL.
- Under the hood, `VReplication` replicates data between clusters during a move.

📄 From the related source: Vitess “MoveTables” is a VReplication workflow that moves all or a subset of tables between keyspaces without downtime; it copies rows online and does a small final cutover window.

Architecture sketch (simplified):

```mermaid
flowchart LR
  App["Rails app"] -->|"MySQL protocol"| GT["VTGate (k8s)"]
  GT --> TB1["VTTablet (source keyspace)"]
  GT --> TB2["VTTablet (target keyspace)"]
  TB1 --> My1["MySQL source cluster"]
  TB2 --> My2["MySQL target cluster"]
  My1 -->|"VReplication stream"| My2
```

How online table moving typically works (high level):
- Start copying existing rows to the target.
- Keep replicating ongoing changes from source to target.
- Validate consistency (Vitess has tools like VDiff; not mentioned in the GitHub blog, but common in Vitess workflows).
- Switch routing so reads/writes go to the target.

Tradeoffs:
- 🧠 Engineering knowledge: Vitess adds operational complexity (more components, more failure modes) but gives standardized migration workflows and a long-term path to sharding.

### Physical moves with write-cutover (MySQL replication + ProxySQL routing)

In simple terms: **GitHub’s write-cutover makes the move mostly a “routing flip” after ensuring the destination is fully caught up via GTID.**

📄 From the source: They built this in early 2020 as a risk mitigation while Vitess adoption was still early.

Before state (from the source, simplified):

```mermaid
flowchart TD
  App["Rails app"] --> PXb["ProxySQL on cluster_b"]
  PXb --> Pxa["Primary on cluster_a"]
  R1["Replica(s) cluster_a"] -->|"replicate from"| Pxa
  Pb["Primary on cluster_b"] -->|"replicate from"| Pxa
  R2["Replica(s) cluster_b"] -->|"replicate from"| Pxa
```

Key property of this setup:
- The app can connect to `cluster_b` early (to “move connections”), but ProxySQL still routes to `cluster_a` primary.
- That means you can change *where the app connects* without yet changing *where writes land*.

Cutover steps (from the source) and what they ensure:
1. **Enable read-only on source primary (`cluster_a`).**
   - Ensures no more writes can occur while you line up state.
   - User impact: write requests fail (HTTP 500 per the source).
2. **Read last executed GTID on `cluster_a` primary.**
   - Captures an exact replication position.
3. **Poll `cluster_b` primary until it has applied that GTID.**
   - Ensures destination is caught up.
4. **Stop replication on `cluster_b` primary.**
   - “Detaches” destination from source; it is now independent.
5. **Update ProxySQL routing on `cluster_b` to send traffic to `cluster_b` primary.**
   - This is the actual “flip”.
6. **Disable read-only on both primaries.**
   - Writes resume, now on the new primary.

Why they got “tens of milliseconds”:
🧠 Engineering knowledge: If replication lag is near-zero at cutover time, the only “work” is toggling flags, reading GTID, and changing proxy routing (all fast). The careful part is making sure you’ve eliminated long-running transactions and minimized lag before initiating.

📄 From the source: They cut over at the lowest traffic time to keep the number of failed writes to a handful.

### Why “virtual first, physical later” reduces incidents

In simple terms: **virtual partitioning reduces the chance that a physical split turns into a prolonged incident or a rollback.**

Mechanisms:
- Developers hit violations in dev/CI rather than in production.
- You can gradually pay down exemptions while still shipping features.
- The transaction linter surfaces the hardest problems (consistency boundaries) early.
- When it’s time to move, a domain is already isolated, so the cutover is mostly infrastructure work.

Visual: the “virtual-first” safety funnel.

```mermaid
flowchart TD
  A["All tables live on mysql1"] --> B["Define schema domains"]
  B --> C["Query linter catches cross-domain joins<br/>(dev/test/CI)"]
  C --> D["Pay down exemptions<br/>(rewrite queries, disable joins)"]
  D --> E["Transaction linter finds cross-domain transactions<br/>(prod, sampled)"]
  E --> F["Fix invariants<br/>(data model changes or co-location)"]
  F --> G["Domain is clean and movable"]
  G --> H["Physical move<br/>(Vitess or write-cutover)"]
  H --> I["Smaller blast radius<br/>and lower per-host load"]
```

Worked mini-example (illustrative):
- 💭 Assumption / hypothetical: you start with 1,000 cross-domain query exemptions in the codebase.
- The query linter makes exemptions explicit and prevents adding new ones silently.
- Paying that down to 0 for the `repositories` domain means you can move it without discovering “hidden joins” during cutover week.

## 6. Scaling & performance math

We’ll do only math grounded in the blog’s reported numbers, and label the rest as assumptions.

### Throughput growth and write pressure

📄 From the source: `mysql1` in 2019 averaged:
- Total: 950,000 queries/sec
- Replicas: 900,000 queries/sec
- Primary: 50,000 queries/sec

📄 From the source: By 2021, after spreading the same tables across several clusters:
- Total: 1,200,000 queries/sec
- Replicas: 1,125,000 queries/sec
- Primaries: 75,000 queries/sec

Observations:
- Total query throughput increased by \(1,200,000 / 950,000 \approx 1.26\times\) (about 26% higher).
- Primary (write) query rate increased by \(75,000 / 50,000 = 1.5\times\) (50% higher).
- Replica (read) query rate increased by \(1,125,000 / 900,000 = 1.25\times\).

### Why per-host load can halve even as QPS rises

📄 From the source: Average load per host halved.

🧠 Engineering knowledge: “Load” here is typically CPU utilization or system load average, but the blog doesn’t specify. Halving per-host load while QPS rises implies they increased **the number of hosts and/or clusters** so traffic is distributed.

💭 Assumption / hypothetical: If `mysql1` had \(N\) hosts serving those tables in 2019 and they later used roughly \(2N\) hosts across multiple clusters, per-host load could drop even with moderate QPS growth, especially if hotspots were spread out.

### Real bottleneck this design targets

The bottleneck is not “SQL” in the abstract; it is:
- One cluster being responsible for too many unrelated features.
- Too many connections and too much shared state (buffer pool pressure, lock contention, replication overhead) concentrated in one place.
- Operational blast radius: one incident impacts “everything”.

By partitioning:
- You reduce contention by isolating write-heavy features.
- You reduce cache churn by separating working sets.
- You reduce the scope of incidents and the time-to-mitigate (fewer teams/features impacted).

### What changes at 10x / 100x scale

🧠 Engineering knowledge:
- At 10x scale, vertical partitioning buys time by distributing load across more clusters, but you will eventually hit limits inside a domain (a single “repositories” cluster can still become too big).
- At 100x scale, you typically need **horizontal partitioning (sharding)** for at least the largest tables, plus careful read/write routing, consistent hashing, resharding workflows, and strict constraints on cross-shard transactions.

📄 From the source: GitHub explicitly notes they also use horizontal partitioning (sharding) and plan to share tooling details later.

## 7. Design decisions & alternatives

### Why schema domains + linters (instead of “move and fix”)

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| Schema domains + linters (GitHub’s approach) | Finds hidden coupling early, enables gradual cleanup, reduces migration risk | Requires building and maintaining tooling, may slow some development initially | Large monolith with many teams and high reliability requirements |
| “Move tables first, fix breakages” | Fast initial progress | High incident risk, long tail of production-only bugs, unpredictable scope | Small systems with low availability requirements or early-stage startups |

### Vitess MoveTables vs custom write-cutover

| Dimension | Vitess MoveTables (vertical sharding) | Custom write-cutover (ProxySQL + replication) |
|---|---|---|
| Standardization | High (repeatable workflow) | Medium (scripted, custom) |
| Operational complexity | Higher (VTGate/VTTablet, workflows) | Lower at runtime, but still needs careful operational discipline |
| Cutover behavior | Designed for online cutover; can buffer/route | Very fast routing flip; requires temporary write blocking |
| Flexibility | Strong path to later sharding | Great for “move a big set of tables now” without adopting full Vitess everywhere |
| Risk profile | Tool maturity and deployment topology matter | Script correctness and replication health matter |

📄 From the source: GitHub intentionally had multiple independent tools to reduce reliance on one solution, and sometimes avoided Vitess due to topology and read-your-writes considerations.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Cross-domain query introduced | Query linter failures in dev/CI | Feature cannot merge/deploy cleanly; blocks migration readiness | Rewrite query (preload, app-side join) or add temporary exemption | Keep schema domains accurate; treat exemptions as tracked debt |
| Cross-domain transaction discovered in prod | Transaction linter sampled reports | Migration blocked until fixed; correctness risk if ignored | Redesign code path or co-locate tables by extracting data | Periodically review top violating transactions; bake into planning |
| Exemptions never paid down | Growing exemption backlog | Domains can’t be moved; hidden coupling persists | Allocate migration sprints, prioritize high-frequency exemptions | Make exemption count a KPI; require justification on new exemptions |
| Replication lag during write-cutover | Monitoring shows destination GTID behind | Longer write-block window, more 500s | Abort cutover, let replication catch up, retry at low traffic | Pre-check lag, stop long transactions, reduce source load before cutover |
| Mistargeted ProxySQL routing update | Alerts + sudden error spikes | Writes go to wrong primary or fail | Roll back routing config quickly | Change management, dry-runs, automated checks, staged rollout |
| Vitess component outage (VTGate) | Service metrics, connection errors | App cannot reach DB even if MySQL healthy | Fail over VTGate, restart pods, reroute traffic | HA VTGate deployment, readiness checks, capacity planning |
| Inconsistent data after move | Application errors, data diff checks | Incorrect reads/writes, potential user-visible corruption | Pause traffic, revert routing to source, repair data | Validate pre-cutover; use consistency checks (e.g., diff tools) |

## 9. Critical evaluation

**Strengths:**
- 📄 From the source: Clear, enforceable boundaries (schema domains) enable safe physical moves later.
- Strong developer feedback loops (dev/CI query linter).
- Production reality check (sampled transaction linter) discovers the hardest coupling.
- Multiple migration tools reduce single-tool risk.
- Measurable success: per-host load halved and fewer DB incidents (as reported).

**Weaknesses / hidden costs:**
- 🧠 Engineering knowledge: App-side joins increase code complexity and can increase latency/memory if misused.
- SQL linting can create “tooling friction” and may encourage overuse of exemptions if incentives aren’t managed.
- The hardest problems are semantic (consistency and invariants), not mechanical “move table” steps.

**Potential improvements (general, not GitHub-specific):**
- Add explicit “data ownership” in code: domains become packages/modules with clear APIs, not just YAML.
- Make transaction boundaries visible via architecture docs and automated tracing.
- Use automated “exemption decay”: require exemptions to expire unless renewed with justification.

## 10. Interview angle (Staff / Principal)

### How to present this design

Explain it as a staged approach:
1. **Define partition boundaries** (schema domains).
2. **Enforce boundaries** (query + transaction linters).
3. **Eliminate cross-boundary dependencies** (rewrite queries, adjust data model).
4. **Move data online** (Vitess MoveTables or replication + fast cutover).
5. **Measure** (load, incidents) and iterate toward sharding where needed.

### Follow-up questions (with answers)

**Q1: Why isn’t “add more replicas” enough?**  
Answer: Replicas mostly help reads. Writes and shared resource contention (locks, buffer pool churn, replication stream, connection overhead) remain on the primary. Also, a single cluster remains a large blast radius.

**Q2: Why do you need a transaction linter if you already prevent cross-domain queries?**  
Answer: A transaction can contain multiple separate queries. Each query might be domain-safe by itself, but together they can span domains and rely on single-DB atomicity. That breaks once domains live in separate databases.

**Q3: How do you keep migrations from turning into an endless project?**  
Answer: Track exemptions as backlog; prioritize by frequency/impact using linter data; enforce that new tables must be assigned to domains; ship changes behind experiments (like Scientist) to control performance risk.

**Q4: What’s the core risk of app-side joins?**  
Answer: Latency and memory blowups from large ID lists or N+1 queries. You mitigate with batching, bounds, caching, and monitoring. Sometimes it improves performance by avoiding bad DB join plans, but you must measure.

**Q5: Why have two physical migration methods (Vitess and write-cutover)?**  
Answer: Risk diversification and fit-for-purpose. Vitess is powerful but adds components and constraints; a replication + proxy cutover can be simpler and extremely fast for certain moves, especially when Vitess adoption is early.

**Q6: When do you move from vertical partitioning to sharding?**  
Answer: When a single domain’s largest tables or write hotspots exceed what “one cluster per domain” can handle. That’s where horizontal partitioning (sharding) becomes necessary, plus stronger constraints on cross-shard transactions.

### Common mistakes candidates make
- Talking only about “moving tables” and ignoring the application coupling problem.
- Assuming joins and transactions are “just queries” without discussing correctness and invariants.
- Not describing how you validate and roll back migrations.
- Ignoring developer workflow (how you prevent regressions while teams ship features).

## 11. Key insights & reusable patterns

- **Make boundaries explicit first** (domains), then enforce them, then move data.
- **Tooling beats tribal knowledge**: linters and CI checks prevent regressions.
- **Sampling in prod is a pragmatic way** to learn about real transaction patterns without huge overhead.
- **Cutover is an operational workflow**: correctness depends on replication health, routing correctness, and disciplined execution.
- **Multiple tools reduce risk** in multi-year migration programs.

## 12. Common misconceptions

- “Partitioning is mainly an infrastructure problem.”  
  It’s equally an application correctness problem (query shapes, transaction boundaries, invariants).

- “If a join is slow, app-side join is always better.”  
  Not always; app-side joins can increase round trips and memory. You choose based on data size and access patterns.

- “Once you move tables, you’re done.”  
  Vertical splits help, but very large domains eventually need sharding and more fundamental architecture changes.

## 13. Revision cheat sheet

- **Goal:** reduce blast radius and per-host load of `mysql1` by partitioning tables across clusters.
- **Virtual partitioning:** schema domains + query/transaction linters to prevent cross-domain coupling.
- **Physical migration options:** Vitess MoveTables (VReplication) or replication + ProxySQL write-cutover.
- **Key data points (from the source):**
  - 2019: 950k qps total (900k replica, 50k primary) on `mysql1`
  - 2021: 1.2M qps total (1.125M replica, 75k primary) across clusters
  - Per-host load halved
  - 130 busiest tables moved (repos/issues/PRs)
  - Cutover window: a few tens of milliseconds, handful of write errors

## 14. Self-test questions
1) Why do schema domains need to be enforced before physically moving tables?
<details><summary>Answer</summary>
Because physical moves break hidden cross-domain joins and transactions. Enforcing domains first makes the app safe to split: queries and transactions are already partition-compatible, so the move becomes mostly infrastructure work.
</details>

2) Why is a cross-domain transaction more dangerous than a cross-domain query?
<details><summary>Answer</summary>
A transaction encodes atomicity assumptions. After splitting domains across databases, you can’t rely on a single MySQL transaction to keep multi-domain updates consistent, so you can get partial commits and correctness bugs.
</details>

3) What does GTID-based cutover protect against?
<details><summary>Answer</summary>
It ensures the destination has applied changes up to an exact replication position before making it the writer. Without it, you can lose writes or serve stale reads during the switch.
</details>

4) Name two techniques GitHub used to remove cross-domain query exemptions.
<details><summary>Answer</summary>
Replace join-based loading with separate queries (e.g., `preload` instead of `includes`), and use patterns like `disable_joins` for association loading so ActiveRecord doesn’t generate joins across domains.
</details>

5) Why would GitHub do app-side joins instead of SQL joins?
<details><summary>Answer</summary>
To avoid cross-domain SQL, to make partitioning possible, and sometimes for more predictable performance when the database query planner produces suboptimal join plans.
</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Background | Rails + single MySQL evolved into a core `mysql1` cluster with replicas and ProxySQL | Plain English; Keywords; §2 |
| Problem framing | `mysql1` became a scale-up and reliability bottleneck with large blast radius | Plain English; §2 |
| Plan (2019) | Virtual-first partitioning tooling before physical moves | Plain English; §3; §5 |
| Headline result | ~50% load reduction for hosts that used to house `mysql1` data | Plain English; §6 |
| Reported throughput | 2019: 950k qps total (900k replicas, 50k primary), 2021: 1.2M qps total (1.125M replicas, 75k primaries), load per host halved | Plain English; §6; Cheat sheet |
| Schema domains | Tables grouped by tight coupling, declared in `db/schema-domains.yml` and validated so every table is assigned | Plain English; §5 (Schema domains) |
| Query linter | Dev/test/CI enforcement that one query references only one domain; supports exemption comment + upstreamed ActiveRecord `annotate` helper | Plain English; §4; §5 |
| Paying down exemptions | Replace joins with multi-query patterns, use `preload` over `includes`, use `disable_joins`, sometimes join in Ruby; validate with Scientist | Plain English; §5; Keywords |
| Transaction linter | Production (sampled) detection of transactions spanning domains, used to prioritize decoupling work | Plain English; §5 |
| Data-model coupling | Polymorphic tables like `reactions` can force cross-domain coupling; extract domain-local tables when transactional consistency is required | Plain English; §5 |
| Migration readiness | A domain with no cross-domain queries/transactions is safe to move | Plain English; §4; §5 |
| Moving without downtime | Two approaches: Vitess vertical sharding and custom write-cutover | Plain English; §5 |
| Vitess details | VTGate in Kubernetes (MySQL protocol), routing via VTTablet, table moves powered by VReplication | Plain English; §5 (Vitess) |
| Write-cutover details | MySQL replication + ProxySQL routing, GTID catch-up, temporary read-only, stop replication, flip routing | Plain English; §5 (Write-cutover) |
| Cutover impact | A few tens of milliseconds for busy tables, handful of user-facing write errors at low-traffic time | Plain English; §5; Cheat sheet |
| `mysql1` split | Used write-cutover to move 130 busiest tables for repos/issues/PRs | Plain English; §4; Cheat sheet |
| Tool choice nuance | Vitess not always used due to topology and read-your-writes constraints, but expected for most future migrations | Plain English; §7; Interview Qs |
| Next step | Also uses horizontal partitioning (sharding) and plans to detail tooling later | Plain English; §6; §10 |
| Conclusion | Prefer proven tools and reliability-first engineering | Plain English; §9; §11 |
## References

- 📄 From the source: GitHub Engineering — [Partitioning GitHub’s relational databases to handle scale](https://github.blog/engineering/infrastructure/partitioning-githubs-relational-databases-scale/)
- 📄 From the related source: Vitess docs — [Moving Tables (MoveTables)](https://vitess.io/docs/25.0/user-guides/migration/move-tables/)
