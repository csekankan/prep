# Advancing Our Chef Infrastructure — Explained

> **Source:** [Advancing Our Chef Infrastructure](https://slack.engineering/advancing-our-chef-infrastructure/) · Slack Engineering · 2024-09-17  
> **Related sources used:** [Chef `ruby_block` resource docs](https://docs.chef.io/client/19/resources/bundled/ruby_block/) · [Chef “Common resource functionality” (compile vs converge, `lazy`)](https://docs.chef.io/client/19/resources/common_functionality/) · [Amazon Route 53 weighted routing](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-policy-weighted.html) · [Consul service definition (tags)](https://developer.hashicorp.com/consul/docs/reference/service) · [Consul DNS service lookups](https://developer.hashicorp.com/consul/docs/discover/service/static) · [Nebula docs (overlay networking)](https://nebula.defined.net/docs/) · [SNS→SQS fanout pattern](https://docs.aws.amazon.com/sns/latest/dg/sns-sqs-as-subscriber.html) · [DynamoDB developer guide](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html)  
> **Access notes:** Source + related docs were accessible.  
> **Reading time:** ~45–60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Slack runs **tens of thousands of EC2 instances** (Vitess databases, Kubernetes workers, and other Slack services), mostly on Ubuntu and some on Amazon Linux. Provisioning and configuration management at that scale is “critical infrastructure,” and Slack’s solution uses **Chef** plus several internal services.

This post is a narrative of how Slack evolved its Chef setup to improve **reliability**, **scalability**, and especially **blast-radius control** (so one bad change or one control-plane failure doesn’t break the whole fleet).

### Phase 1: the original single Chef stack (and why it became risky)

Slack’s early Chef infrastructure was one stack made of:

- a set of Chef-related EC2 instances behind an AWS **Application Load Balancer**,
- an **RDS** cluster,
- an AWS **OpenSearch** cluster.

They had three Chef environments: **Sandbox**, **Dev**, and **Prod**. Nodes were mapped into one of these environments.

**How cookbook changes were deployed (“DishPig” pipeline).**

1. When changes to cookbooks/roles were merged, a CI job built an artifact.
2. The artifact was uploaded to **S3**, which notified an **SQS** queue.
3. On the **top of each hour**, a process called **DishPig** polled the queue, downloaded the artifact, and uploaded updated cookbooks to the Chef server.

They had two cookbook categories:

- **Chef Supermarket cookbooks** (third-party) uploaded with their upstream versions.
- **Internal cookbooks** uploaded with a **fixed version number**, meaning only one “current” version existed on the server.

Net effect: **every hour, all environments received updates at once**.

**The drawbacks they call out.**

- A bad change could break Chef runs and provisioning across **Sandbox/Dev/Prod simultaneously**.
- A single Chef stack was a **single point of failure**, so problems with that stack could impact the whole fleet.

They also had tooling to create temporary custom environments with specific cookbook versions for testing, then auto-clean them up.

### Phase 2: sharding the Chef control plane (multiple Chef stacks)

To remove the single point of failure and distribute load, Slack built a **sharded Chef infrastructure**: multiple Chef “stacks,” so new node provisions could be directed to different shards and the system could keep provisioning even if one shard is down.

They highlight four main challenges (and their fixes):

#### Challenge 1: assigning a shard to a node

When a new instance spins up, it must decide which Chef shard to use. Slack did this with an AWS **Route 53 weighted CNAME** record:

- the instance queries the CNAME,
- Route 53 probabilistically returns one of the shard endpoints based on weights,
- the chosen endpoint decides which Chef stack the instance joins.

They also separated **development** and **production** Chef into distinct stacks to strengthen the dev/prod boundary.

#### Challenge 2: “neighborhood discovery” without Chef Search

Historically, Slack used Chef as a de facto inventory system: teams ran **Chef search** to find nodes by criteria (role, region, etc.). With sharding, searching one Chef server returns only the nodes in that shard — no longer fleet-wide.

They chose **Consul** for service discovery:

- register certain node/service facts in Consul,
- use **tags** to support discovery queries.

But this created a circular dependency: Slack uses an encrypted overlay network called **Nebula** for connectivity, and **Nebula is configured by Chef**. To query Consul, the node must already have Nebula configured — but their old cookbooks were using search results early in the Chef run.

Their workaround uses Chef’s execution model:

- move discovery logic into **`ruby_block`** resources so it runs in the **converge** phase (after Nebula is installed/configured),
- use the **`lazy`** keyword when needed so values are evaluated at converge time rather than compile time,
- provide helper library functions for Consul lookups by tag/service name.

They note this worked but required larger Ruby blocks with more complex logic in some cookbooks.

#### Challenge 3: searching across shards (Shearch, Gaz, Gnife)

To restore fleet-wide query ability:

- **Gaz**: an interface developers used for Chef searches/reporting.
- **Shearch** (“Sharded Chef Search”): a service that accepts Chef queries, runs them across shards, and consolidates results so Gaz doesn’t need to talk to each shard directly.
- **Gnife** (“Go Knife”): a Go replacement for the Chef `knife` CLI, updated to operate across shards by calling Shearch.

They also had to update internal tooling and libraries to use Shearch instead of direct Chef stack calls.

#### Challenge 4: cookbook uploads across shards (and the “fanout consistency” problem)

To ship quickly, they kept DishPig but ran multiple DishPig instances (one per Chef stack). They changed S3 notifications to:

- S3 → **SNS** topic → fan out to multiple **SQS** queues (one per DishPig).

This allowed independent uploads per shard, but introduced consistency issues. A specific failure they mention: artifacts built near the “top of the hour” could yield SQS messages that reached some queues in time but not others, causing shards to end up with different cookbook versions. They added monitoring/alerts for consistency, but it wasn’t ideal.

### Phase 3: safer versioned rollouts (Chef Librarian)

Slack built a new service, **Chef Librarian**, to replace DishPig and enable safer, progressive rollouts.

**How Chef Librarian works (their described pipeline).**

1. All cookbooks and roles live in a single Git repo (`cookbooks/`, `site-cookbooks/`, `roles/`).
2. When changes merge, **GitHub Actions** builds a tarball artifact containing a full copy of the repo.
3. Internal cookbooks get version numbers updated using a standard Chef format: **`YYYYMMDD.TIMESTAMP.0`** (example: **`20240809.1723164435.0`**). Supermarket cookbook versions stay the same unless upgraded from upstream.
4. GitHub Actions uploads the tarball to **S3**.
5. S3 produces an event into **SQS**, which Chef Librarian consumes.
6. Chef Librarian uploads the new cookbook versions to **all Chef stacks** — but they are not used until explicitly selected by environment version.

**The key capability: update environments independently.** Chef Librarian exposes two API endpoints:

- **`/update_environment_to_version`**: set an environment to a specific artifact version.
- **`/update_environment_from_environment`**: make one environment match another environment’s versions.

That allows “promote progressively”: update sandbox first, then dev, monitor, then prod — instead of updating everything at once.

**State tracking.** Chef Librarian stores artifact versions, environment deployments, and rollout state in **DynamoDB**, improving auditability and visualization.

**Roles were still risky (not versioned).** Because Chef roles aren’t versioned, uploading them affects all environments. Slack mitigated by stripping most logic from roles (leaving mostly run list + basics) and only uploading roles to the relevant stacks when the corresponding environments are updated (e.g., prod roles uploaded only during prod promotions).

**Promotion automation with a manual “stop” switch.** They use a **Kubernetes CronJob** to call the Chef Librarian APIs on a schedule to promote versions. The job checks for a “block key” in a designated **S3 bucket**; if the key exists, promotions are blocked. Today a human drops that key when alerts indicate Chef-run failures or provisioning issues. Their goal is to make this blocking automatic based on metrics.

**Developer notifications.** They built a Chef Librarian UI and a Slack app that notifies users when changes are promoted; it maps Git commits to Slack handles via the Slack API so the committer can be tagged.

**What’s next (their future work).**

- Further segment production Chef environments, e.g. by **AWS availability zone**, so rollouts can be isolated per AZ.
- Investigate Chef **PolicyFiles** and **PolicyGroups** for even more flexible/safe targeted deployments, acknowledging that adoption would be a significant change at their scale.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Slack** | The company operating a very large EC2 fleet and evolving its Chef infrastructure for safety and scalability. |
| **EC2** | AWS virtual machines; Slack manages “tens of thousands” of them for databases, Kubernetes, and app services. |
| **Ubuntu / Amazon Linux** | The main OS distributions Slack mentions running on its EC2 fleet. |
| **Vitess** | Database clustering system Slack mentions as one of the workloads running on EC2. |
| **Kubernetes workers** | Nodes running Kubernetes workloads; mentioned as part of Slack’s fleet that Chef provisions/configures. |
| **Chef** | Configuration management system used to provision and converge nodes to desired state via cookbooks/recipes. |
| **Chef stack** | Slack’s term for a deployed “Chef control plane” bundle (Chef server + supporting infra) serving a subset of nodes. |
| **Sharding** | Running multiple Chef stacks (“shards”) so load and failure blast radius are distributed. |
| **Shard** | One Chef stack instance; nodes are assigned to exactly one shard for their Chef runs. |
| **Blast radius** | How big the impact of a failure/bad change is; Slack’s main safety goal is to reduce it. |
| **Application Load Balancer (ALB)** | AWS load balancer used in the early single-stack Chef setup. |
| **RDS** | AWS managed relational database used in the Chef stack. |
| **OpenSearch** | AWS search/analytics cluster used in the Chef stack (for indexing/querying Chef data). |
| **Chef environment (Sandbox/Dev/Prod)** | Chef concept for grouping nodes and controlling which cookbook versions/config apply to them. |
| **Node** | A machine/instance running the Chef client; Chef converges nodes using cookbooks and run lists. |
| **Cookbook** | Chef packaging unit containing recipes/resources for configuring a node. |
| **Recipe** | The executable configuration logic inside a cookbook (declares resources and how to converge). |
| **Role** | Chef object that can include a run list and attributes; Slack notes roles are not versioned (risky). |
| **Run list** | Ordered list of recipes/roles Chef applies to a node during a run. |
| **Chef Supermarket** | Public repository of third-party cookbooks; Slack downloads some cookbooks from it. |
| **Internal cookbooks** | Slack-authored cookbooks stored in `site-cookbooks/`; initially uploaded with a fixed version number. |
| **DishPig** | Slack’s original cookbook uploader that polled SQS hourly and uploaded changed cookbooks to the Chef server. |
| **CI job** | Build automation that detects cookbook/role changes and produces an artifact for deployment. |
| **Artifact (tarball)** | Built package (a repo snapshot) uploaded to S3 and consumed by DishPig/Chef Librarian. |
| **S3** | Object storage used to store build artifacts and to host a “block key” that can stop promotions. |
| **SQS** | Queue used to deliver artifact events to DishPig/Chef Librarian reliably. |
| **SNS** | Pub/sub service used to fan out one S3 event stream into multiple SQS queues (one per shard uploader). |
| **Fanout** | Pattern where one event produces multiple downstream notifications; introduced consistency issues across shards. |
| **Route 53 weighted CNAME** | DNS-based shard assignment mechanism where instance provisioning queries a weighted CNAME to pick a shard endpoint. |
| **Chef search** | Built-in Chef capability to query nodes/attributes; broke as a “fleet inventory” method once shards were introduced. |
| **Neighborhood discovery** | Finding “related nodes” (same role/region/etc.) during a Chef run to compute attributes/config. |
| **Consul** | Service discovery catalog used to replace Chef search for node discovery across shards. |
| **Consul tags** | Metadata labels used to query/filter services/nodes in Consul for discovery. |
| **Nebula** | Slack’s encrypted overlay network; required to reach Consul, but Nebula itself is configured by Chef (circular dependency). |
| **Overlay network** | A virtual encrypted network layer connecting nodes across environments/NATs with consistent addressing. |
| **Compile phase** | Chef run phase where resources are defined and many expressions are evaluated (before actions execute). |
| **Converge phase** | Chef run phase where resources execute in order and system changes happen (after compile). |
| **`ruby_block`** | Chef resource whose Ruby code runs during converge, used here to defer Consul lookups until Nebula is available. |
| **`lazy`** | Chef feature to defer evaluation of a resource property until converge, so it can use values computed during converge. |
| **Gaz** | Slack’s interface for developers to run Chef searches/reporting (now backed by Shearch). |
| **Shearch** | “Sharded Chef Search,” Slack service that runs Chef queries across shards and consolidates results. |
| **Knife / Gnife** | `knife` is the Chef CLI; Slack replaced it with **Gnife** (written in Go) to operate across shards via Shearch. |
| **Cookbook versioning** | Assigning unique version numbers to cookbook artifacts so environments can pin and promote versions safely. |
| **Chef Librarian** | Slack service that versions cookbooks, uploads versions to all shards, and allows environment-by-environment promotions. |
| **`YYYYMMDD.TIMESTAMP.0`** | The cookbook version format Slack uses for internal cookbooks (example given in the post). |
| **`/update_environment_to_version`** | Chef Librarian API endpoint to set an environment to a specific artifact version. |
| **`/update_environment_from_environment`** | Chef Librarian API endpoint to make one environment match another’s versions. |
| **Progressive promotion** | Rolling out versions sandbox → dev → prod with monitoring between steps, instead of “all at once.” |
| **DynamoDB** | AWS key-value/document store used to track artifact versions and rollout state for Chef Librarian. |
| **Kubernetes CronJob** | Scheduled job used to automate promotions by calling Chef Librarian APIs. |
| **Block key (promotion block)** | A key/object in an S3 bucket that, if present, stops the CronJob from promoting versions further. |
| **Slack app / Slack API** | Notification system that tags the committer when their changes are promoted, using Git commit metadata + Slack API lookup. |
| **AWS availability zone (AZ)** | Future segmentation idea: split prod environments by AZ to further reduce blast radius of bad changes. |
| **Chef PolicyFiles / PolicyGroups** | Chef features Slack is investigating to enable safer, more flexible targeted deployments (but a big change). |

## TL;DR (5 bullets max)

- **📄 Slack moved from a single Chef “stack” to multiple sharded Chef stacks** to reduce a major single point of failure when provisioning and converging tens of thousands of EC2 instances.
- **📄 Sharding broke “Chef-as-inventory” assumptions**, so Slack replaced node discovery via Chef Search with **Consul** and built **Shearch** to run Chef queries across shards.
- **📄 Cookbook deployments became safer by introducing artifact versioning** and environment-by-environment promotion via **Chef Librarian**, with rollout state tracked in **DynamoDB**.
- **🧠 The key lesson is controlling blast radius**: shard control-plane components, version artifacts, and promote progressively with explicit gating/rollbacks.
- **💭 At this scale, the operational “sharp edges” are mostly about distributed consistency**: DNS caching during shard assignment, eventual consistency in fanout pipelines, and “compile vs converge” ordering in config management.

## 1. Prerequisites — concepts you need first

- **Chef (Infra Client / Server / environments / roles / cookbooks)**  
  **🧠** Chef uses “recipes” grouped into “cookbooks” to converge a node to desired state. A Chef Server stores cookbooks, roles, environments, and node metadata.

- **Chef’s “two-phase” run: compile vs converge**  
  **🧠** During **compile**, Chef builds a resource collection (what it intends to do). During **converge**, it executes those resources in order. Code in a `ruby_block` runs during converge, while Ruby in the recipe runs during compile. See Chef docs on `ruby_block` and resource functionality (compile/converge, `lazy`).  
  **📄 From the source:** Slack hit this distinction when they needed to query Consul (over Nebula) for data that wasn’t available until Nebula was configured.

- **`ruby_block` and `lazy` in Chef**  
  **🧠** `ruby_block` defers execution to converge. `lazy { ... }` defers evaluation of a property/value until converge, allowing it to “see” values computed in converge.

- **Service discovery (Consul)**  
  **🧠** Consul maintains a catalog of services/nodes and allows discovery via HTTP API or DNS. You can tag services and query by tag to find “neighbors” without relying on Chef Search.

- **Overlay networking (Nebula)**  
  **🧠** Nebula creates encrypted L3 tunnels between hosts across networks/NATs, enabling uniform connectivity for service discovery and control-plane access.

- **AWS primitives**  
  **🧠** Route 53 weighted records can split traffic probabilistically. S3 event notifications + SNS topics can “fan out” events to multiple SQS queues. DynamoDB is a managed key-value/document store commonly used for state tracking.

## 2. The problem

### Context and requirements

- **📄 Fleet scale:** Slack manages **tens of thousands of EC2 instances** across services (Vitess databases, Kubernetes workers, app components), mostly Ubuntu and some Amazon Linux.
- **📄 Requirements:**
  - Provision new instances reliably.
  - Roll out configuration changes safely.
  - Keep control-plane failures from impacting the entire fleet.

### Previous architecture and why it broke

- **📄 Single Chef stack**: EC2 instances behind an ALB, plus RDS and OpenSearch. Three Chef environments: sandbox/dev/prod.
- **📄 Deployment mechanism (DishPig)**:
  - CI builds artifact when cookbooks/roles change.
  - Artifact uploaded to S3; S3 notifies SQS.
  - DishPig polls SQS hourly; downloads artifact; uploads changed cookbooks to Chef Server.
  - Internally-created cookbooks were uploaded with a **fixed version number**, so only one version existed on the server.
- **📄 Key drawbacks:**
  - **All environments updated together on the hour** → a bad change can break sandbox/dev/prod simultaneously.
  - **Single stack is a single point of failure** → provisioning and Chef runs can be impacted fleet-wide.

### Why the new solution is necessary

- **🧠** As infra grows, your configuration management system becomes “critical infrastructure.” If it flakes, you can’t safely patch hosts, roll out changes, or even bring up new capacity. The blast radius must be bounded by design.

## 3. The solution at a glance

```mermaid
flowchart LR
  Devs["Developers (cookbooks/roles repo)"] --> GA["GitHub Actions build"]
  GA --> S3["S3 (artifact tarballs)"]
  S3 --> SQS["SQS (artifact events)"]
  SQS --> CL["Chef Librarian"]
  CL --> CS1["Chef stack A (dev)"]
  CL --> CS2["Chef stack B (prod shard 1)"]
  CL --> CS3["Chef stack C (prod shard 2)"]
  CL --> DDB["DynamoDB (artifact + rollout state)"]

  Provision["New EC2 instance"] --> R53["Route 53 weighted CNAME"]
  R53 --> ShardPick["Pick Chef shard endpoint"]
  ShardPick --> CS2

  Node["EC2 node (Chef client)"] <--> CS2
  Node <--> Nebula["Nebula overlay network"]
  Node --> Consul["Consul (service discovery)"]
  Gaz["Gaz UI"] --> Shearch["Shearch API"]
  Shearch --> CS2
  Shearch --> CS3
```

- **📄 Shard the Chef control plane**: multiple Chef stacks; new provisions choose a shard via Route 53 weighted CNAME.
- **📄 Replace Chef Search across shards**:
  - **Consul** for “neighborhood discovery” (nodes/services).
  - **Shearch** to execute Chef queries across shards and aggregate results (used by Gaz and Gnife).
- **📄 Add safe rollout mechanics**:
  - Version cookbooks in build artifacts.
  - Upload artifacts to **all** stacks but promote versions per environment in a controlled way.
  - Track state in **DynamoDB** and add gates to block promotion.

## 4. How it works — step by step

### Running example (used throughout)

**💭 Hypothetical:** You change `site-cookbooks/nebula-client` to update a firewall rule and you want:

- sandbox updated first,
- then dev,
- then prod shard-by-shard,
- with the ability to stop promotion quickly if convergence errors spike.

### End-to-end flow (artifact build → upload → controlled promotion)

1. **📄 Commit merged** to the single Chef repo containing:
   - `cookbooks/` (Supermarket cookbooks)
   - `site-cookbooks/` (Slack-authored cookbooks)
   - `roles/`
2. **📄 GitHub Actions builds a tarball** containing the whole repo.
3. **📄 Chef Librarian versions internal cookbooks** by updating their version to `YYYYMMDD.TIMESTAMP.0` (e.g. `20240809.1723164435.0`) in `site-cookbooks/`.
4. **📄 Artifact uploaded to S3**, which sends a message to SQS.
5. **📄 Chef Librarian consumes SQS** and uploads cookbooks (even unchanged ones) to **all Chef stacks**.  
   **🧠** Uploading “everything” simplifies server-side state: every artifact version is a complete, self-contained snapshot.
6. **📄 Nothing uses the new versions yet** until an environment is updated to reference that artifact version.
7. **📄 Environments are promoted progressively** via Chef Librarian APIs:
   - `/update_environment_to_version`
   - `/update_environment_from_environment`
8. **📄 Rollout state is recorded in DynamoDB** (artifact versions, what environments they’re deployed to, etc.).
9. **📄 A Kubernetes CronJob drives promotions** on a schedule, but first checks for a “block key” in an S3 bucket; humans drop that key to pause promotions when alerts fire.

### Sequence diagram: promoting one artifact through environments

```mermaid
sequenceDiagram
  participant GA as GitHub Actions
  participant S3 as S3
  participant SQS as SQS
  participant CL as Chef Librarian
  participant CS as Chef stacks (N shards)
  participant DDB as DynamoDB
  participant Cron as K8s CronJob (promotion)

  GA->>S3: upload artifact tarball (version V)
  S3->>SQS: event: new artifact V
  SQS->>CL: deliver artifact notification
  CL->>CS: upload cookbooks@V to all shards
  CL->>DDB: record artifact V metadata
  Cron->>CL: POST /update_environment_to_version (sandbox, V)
  CL->>CS: update sandbox env pointers to V
  CL->>DDB: record sandbox->V
  Cron->>CL: promote dev then prod (if not blocked)
```

## 5. Deep dive — internals

### 5.1 Sharded Chef control plane

- **📄 Motivation:** a single Chef stack was a single point of failure; sharding adds resilience and capacity.
- **📄 Shard assignment at provision time:** Slack used an **AWS Route 53 weighted CNAME record**. When an instance spins up, it queries DNS; Route 53 returns a shard endpoint based on weights.
  - **🧠 Engineering knowledge:** Weighted DNS is probabilistic and influenced by resolver caching.
  - **🧠 Implication:** You must reason about **TTL**, resolver behavior, and the fact that “traffic shifting” isn’t instantaneous at the instance level.
  - **📄 From AWS docs:** weighted routing distributes answers proportional to record weights; weights are relative shares of total.

### 5.2 Neighborhood discovery: replacing Chef Search with Consul (and why it was tricky)

- **📄 Problem:** teams used Chef Server search as a quasi “EC2 inventory system.” With shards, searching one Chef stack returns only nodes registered to that shard.
- **📄 Slack’s approach:** register certain services in **Consul** and query by tags.
- **📄 The circular dependency (chicken-and-egg):**
  - Consul queries need **Nebula** connectivity.
  - Nebula is configured by **Chef**.
  - Some cookbooks needed discovery results at compile time, but Nebula wasn’t ready until converge.

#### Compile vs converge: why `ruby_block` and `lazy` unblock the cycle

- **🧠 Chef mechanics:** resource properties are usually evaluated during compile. If you set an attribute during converge, resources already compiled might still use the old value unless you use `lazy`.
- **📄 From the source:** Slack moved Consul lookups into `ruby_block` resources executed during converge, and used `lazy` when those values needed to feed other resources.
- **🧠 What this really means:** you are **programming a dependency graph** inside a two-phase evaluator. The safest mindset is: “I can only depend on what’s already configured at this point in converge.”

```ruby
# 📄 From the source (simplified and annotated)
ruby_block 'lets_set_some_attribute' do
  block do
    extend SomeHelper
    node.override['some_attribute'] = consul_service_lookup_helper_func()
  end
end

systemd_unit 'some_service' do
  action [:enable, :start]
  only_if { node.override['some_attribute'].empty? } # only_if is already lazy
end
```

#### Consul tags as an inventory primitive

- **🧠** With Consul, “inventory” becomes “service catalog + metadata.”
- **🧠** Tags allow flexible queries like “all `vitess` replicas in `us-west-2` with role `primary`.”
- **📄 From Consul docs:** DNS lookups can be filtered by one tag via `[<tag>.]<service>.service.consul`, and more complex multi-tag logic can be expressed via prepared queries.

### 5.3 “Searching Chef” across shards: Shearch, Gaz, Gnife

- **📄 Slack built:**
  - **Gaz**: an interface used by developers for Chef searches/reporting.
  - **Shearch (Sharded Chef Search)**: API that accepts Chef queries, executes across shards, aggregates results.
  - **Gnife**: a Go replacement for `knife` that uses Shearch to operate across shards.

**🧠 Pattern:** When you shard a control plane that previously served as a “global view,” you usually need to re-introduce **a read-aggregation layer**:

- fan out reads to shards
- enforce timeouts / partial results
- unify pagination and authz
- avoid turning your aggregator into the next single point of failure

### 5.4 Cookbook uploads: DishPig → Chef Librarian

#### DishPig and the SNS→SQS fanout “consistency gap”

- **📄 DishPig limitations:** it was built for a single stack; sharding required multiple DishPig deployments.
- **📄 Slack changed notifications:** S3 → **SNS** → multiple **SQS** queues (one per DishPig), so each shard uploader receives artifact events.
- **📄 Problem:** messages can arrive at different times; some DishPig instances pick up new artifacts while others miss the hour boundary → shards diverge on cookbook versions.
- **🧠** Fanout is good for throughput and decoupling, but it can create **eventual consistency** unless you add a “commit point” or idempotent reconciliation loop.

#### Chef Librarian: artifact versioning + controlled promotion

- **📄 Key changes:**
  - Internal cookbooks get unique versions per artifact (`YYYYMMDD.TIMESTAMP.0`).
  - Artifacts are uploaded to **all** shards, but environments opt in to a version via explicit API calls.
  - Rollout state stored in **DynamoDB**.
- **📄 Roles are not versioned**, so Slack stripped roles down to run lists and minimal info, and limited role uploads to relevant stacks during environment updates.

**🧠 Why environment pointers matter:** You separate:

- **Distribution** (ensure every shard has the bits), from
- **Activation** (decide where/when those bits take effect).

That separation is what gives you progressive delivery and blast-radius control.

### 5.5 Rollout UX: visibility and notifications

- **📄 From the source:** Slack built **an interface for Chef Librarian** so engineers can see:
  - which artifacts were uploaded (and which commits they contain),
  - when each environment was updated to a version,
  - and which Chef shard(s) were updated.
- **📄 From the source:** Slack also built **a Slack app** that posts notifications when changes are promoted. The app identifies the author by inspecting the Git commit and looking up their Slack handle via the Slack API.

**🧠 Why this matters:** progressive delivery requires more than mechanics; it needs fast, shared situational awareness (who shipped what, where, and when).

## 6. Scaling & performance math

**📄 From the source:** Slack runs Chef across “tens of thousands” of instances, so control-plane load matters.

**💭 Hypothetical sizing (explicitly not Slack numbers):**

- Fleet size: \(N = 50{,}000\) nodes
- Average Chef run interval: 30 minutes \(\rightarrow 2\) runs/hour/node
- Chef runs/hour: \(100{,}000\)

If you shard into \(S = 5\) Chef stacks and load balances evenly:

- Runs/hour/shard \(\approx 20{,}000\)
- Runs/sec/shard \(\approx 5.6\)

**🧠 What actually becomes the bottleneck?** Usually one of:

- **Chef Server DB** (node/cookbook metadata reads/writes)
- **Search/indexing** (hence the move away from Chef Search)
- **Network** (cookbook distribution, client check-ins)
- **Control-plane CPU** (request verification, cookbook compilation)

**🧠 Chef Librarian’s “upload all cookbooks per artifact” tradeoff:**  
It increases upload bandwidth/CPU, but simplifies correctness: every artifact is a full snapshot. You then optimize with:

- content-addressed storage / dedupe (if available),
- parallel uploads,
- pushing work to off-peak times,
- and keeping “activation” cheap (environment pointer flips).

## 7. Design decisions & alternatives

### Sharded Chef stacks vs “one big Chef”

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| **Sharded Chef stacks** | Better resilience; localizes incidents; horizontal scaling | Cross-shard discovery/search complexity; more ops overhead | Large fleets; high availability requirements |
| **Single Chef stack** | Simpler tooling; one source of truth for search | Massive blast radius; harder scaling limits | Small/medium fleets; low criticality |

### Consul vs Chef Search for discovery

| Approach | Strength | Weakness |
|---|---|---|
| **Consul service catalog** | Designed for discovery; tags/health; non-Chef consumers | Needs connectivity + auth; not a full inventory system |
| **Chef Search** | Already present; ties to config state | Becomes incorrect/incomplete when sharded |

### Chef Librarian vs Policyfiles/PolicyGroups

- **📄 From the source:** Slack is exploring **PolicyFiles/PolicyGroups** as a longer-term option.
- **🧠** Policyfiles are “versioned run lists + cookbook locks.” They can improve reproducibility and targeted rollout but require substantial migration and new operational patterns.

### Big-picture alternatives (non-Chef)

**🧠** At this scale, you’d also evaluate:

- **Nix/Guix-style declarative builds** (immutable artifacts)
- **Image-based provisioning** (golden AMIs + minimal config at boot)
- **Kubernetes-first workloads** (shift config management to container orchestration)
- **AWS SSM / Fleet Manager** (managed control plane, limited expressiveness)

Each shifts *where* the complexity lives (build vs runtime, host vs container, managed vs self-hosted).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **Single Chef shard down** | shard health checks; increased converge/provision errors | only nodes assigned to that shard affected | shift Route 53 weights; reprovision to healthy shard | shard redundancy; tested failover; low TTL |
| **Bad cookbook promoted** | Chef converge error rate; service SLO regressions | broken provisioning / drift / outages | halt promotions via S3 “block key”; roll back env pointer | progressive rollout; canaries; automated gating |
| **Cross-shard inconsistency (DishPig era)** | monitors comparing cookbook versions across shards | unpredictable behavior across fleet | re-upload or re-trigger events; reconcile | Chef Librarian snapshot versioning; idempotent processing |
| **Consul unreachable early in converge** | Chef run failures; missing attributes | partial configuration; cascading failures | retry after Nebula up; fallback defaults | order resources; isolate discovery logic; circuit breakers |
| **Nebula misconfig** | connectivity failures; Consul lookup failures | discovery broken; services can’t find peers | roll back Nebula config; re-issue certs | staged rollout; health checks; safe defaults |

**🧠 Observability essentials:**

- control-plane golden signals (latency, error rate, saturation) per shard
- Chef run success rate segmented by environment and cookbook version
- “promotion timeline” dashboards (artifact V → env → shard)
- fast “kill switch” for promotion (Slack used an S3 key as a coarse gate)

**📄 From the source:** today, the “block key” is a **manual** process triggered by a human responding to alerts. Slack’s stated goal is to replace the CronJob with a more intelligent system that automatically monitors metrics and imposes blocks without human intervention.

## 9. Critical evaluation

- **Strength:** Slack separated “uploading cookbooks everywhere” from “activating them,” which is the core ingredient for safe rollouts.
- **Strength:** They acknowledged and fixed “hidden coupling” (Chef Search used as inventory) that sharding exposed.
- **Tradeoff:** Using Chef as an EC2 inventory substitute created long-term coupling; moving to Consul helps, but you may still want a dedicated inventory/CMDB for non-service facts.
- **Open question (💭):** Shearch becomes a critical aggregation tier; at scale you must ensure it degrades gracefully (timeouts, partial results) and doesn’t become the next SPOF.

**📄 From the source (future work):**

- segment production promotions further (e.g., by AWS availability zone) to reduce blast radius even more
- explore adopting **Chef PolicyFiles/PolicyGroups** for stronger safety/flexibility, acknowledging it would be a significant migration

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as **progressive reduction of blast radius** for critical infrastructure:

- shard the control plane,
- remove implicit dependencies (Chef Search as inventory),
- introduce versioned artifacts and explicit promotions,
- add observability and gates.

### Follow-up questions with model answers

- **Q: Why is versioning internal cookbooks so important?**  
  **A:** Because it makes rollouts *referentially transparent*: “prod uses V” is an immutable statement you can audit and roll back. Fixed versions destroy that property.

- **Q: Why upload all cookbooks on every artifact?**  
  **A:** It trades bandwidth for correctness and simplicity. You can always add optimization later; correctness bugs at this layer are expensive.

- **Q: What’s the biggest risk of Route 53 weighted DNS for shard assignment?**  
  **A:** DNS caching and probabilistic distribution. You must control TTLs and have safe behavior when a shard is unhealthy.

- **Q: How do you avoid a compile/converge “gotcha” in Chef?**  
  **A:** Treat compile-time values as static. If you need runtime discovery, isolate it in converge (`ruby_block`) and use `lazy` for dependent resource properties.

### Common mistakes

- promoting to prod without a gating mechanism tied to health signals
- relying on “hourly polls” for critical deployment coordination
- sharding without building replacement “global views” for operators (search/reporting)

## 11. Key insights & reusable patterns

- **Decouple distribution from activation** (upload everywhere; flip pointers selectively).
- **Shard the control plane early** when it becomes a fleet dependency.
- **Replace “incidental global state”** (Chef Search as inventory) with systems designed for it (service discovery).
- **Treat configuration changes like software releases**: version, promote, gate, roll back.

## 12. Common misconceptions

- **“Chef Search is a good inventory system.”**  
  **🧠** It can work at small scale, but it’s not designed as a global, sharded inventory. Sharding exposes its incompleteness.

- **“DNS weighted routing gives perfect traffic splits.”**  
  **🧠** DNS caching and resolver behavior can skew distribution, especially with long TTLs.

## 13. Revision cheat sheet

- **Chef run phases**: compile builds resource graph; converge executes it.  
- **`ruby_block`**: execute Ruby in converge.  
- **`lazy {}`**: defer evaluation until converge.  
- **Shard assignment**: Route 53 weighted CNAME → shard endpoint.  
- **Discovery**: Consul tags/queries replace Chef Search.  
- **Search across shards**: aggregator (Shearch) fans out and merges.  
- **Safe rollout**: version artifacts; promote env pointers; gate promotions; track state in DynamoDB.

## 14. Self-test questions

1. Why did sharding Chef stacks break existing cookbooks?
2. How do `ruby_block` and `lazy` change when code runs in Chef?
3. What problem does Chef Librarian solve that DishPig couldn’t at shard scale?
4. What are the tradeoffs of weighted DNS for shard assignment?
5. Where would you put automated “promotion blocking” logic in this system?

<details><summary>Answer</summary>

1. Because cookbooks that used Chef Search assumed a global view of nodes; a single shard only sees its local nodes, so search results become incomplete/incorrect.  
2. `ruby_block` runs during converge (after prerequisites like Nebula can be configured). `lazy` defers property evaluation to converge so resources can use values computed during converge.  
3. DishPig’s fanout per shard can create inconsistent cookbook versions across shards; Chef Librarian introduces versioned artifacts + explicit environment promotion, tracking rollout state centrally.  
4. It’s simple and infrastructure-native, but DNS caching and probabilistic distribution can complicate fast failover and exact splits.  
5. In (or adjacent to) the promotion controller: continuously monitor Chef run failure metrics and automatically set a global “block” that prevents further promotions when thresholds are exceeded.

</details>

## References

- Slack Engineering: [Advancing Our Chef Infrastructure](https://slack.engineering/advancing-our-chef-infrastructure/)
- Chef docs: [`ruby_block` resource](https://docs.chef.io/client/19/resources/bundled/ruby_block/), [compile vs converge + `lazy`](https://docs.chef.io/client/19/resources/common_functionality/)
- AWS Route 53: [Weighted routing policy](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-policy-weighted.html)
- HashiCorp Consul: [Service definition (`tags`)](https://developer.hashicorp.com/consul/docs/reference/service), [DNS service lookups](https://developer.hashicorp.com/consul/docs/discover/service/static)
- Nebula: [Introduction](https://nebula.defined.net/docs/)
- AWS SNS: [SNS→SQS fanout](https://docs.aws.amazon.com/sns/latest/dg/sns-sqs-as-subscriber.html)
- AWS DynamoDB: [Developer guide introduction](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html)
