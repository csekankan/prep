# Amazon ECS + ECR and choosing an AWS container service — Explained

> **Source:** [Choosing an AWS container service](https://docs.aws.amazon.com/decision-guides/latest/decision-guides/choosing-aws-container-service.html) · AWS · Nov 11, 2026
> **Concept:** 08-cloud-kubernetes-and-cost
> **Related sources used:** [What is Amazon Elastic Container Service?](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/Welcome.html) · [What is Amazon Elastic Container Registry?](https://docs.aws.amazon.com/AmazonECR/latest/userguide/what-is-ecr.html)
> **Access notes:** The ECS “concepts” URL redirected and the normal docs page was hard to fetch without JS/cookies; I used a text-fetch mirror to access the `Welcome.html` content. I did not fetch additional ECS pages (for example, the detailed networking-mode docs) due to the “at most 2 developer-guide pages” constraint; those details are explained as 🧠 Engineering knowledge.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
📄 From the source: This AWS Decision Guide answers “Which AWS container service should I use?” by telling you to choose the **right layer** first (orchestration), then choose how much you want AWS to manage at the **compute capacity** layer.

📄 From the source: It motivates containers with portability, scalability, consistency, efficiency, isolation, and agility.

📄 From the source: It frames AWS containers as **three layers**: **orchestration** (ECS, EKS, ROSA), **compute capacity** (self-managed EC2 → managed instances tiers → Fargate), and **vertical solutions** (ECS Express Mode, Lightsail container services, AWS Batch). A registry (ECR) is cross-cutting.

📄 From the source: The decision criteria include managed overhead, workload characteristics (including accelerated/GPU needs), portability goals, team skills, deployment experience, cost/pricing, and Well-Architected tradeoffs.

📄 From the source: The “Choose” flow is **three steps**:
- **Step 1 (orchestrator):** ECS (AWS-native, lower ops), EKS (Kubernetes API/ecosystem + portability), or ROSA (OpenShift standardization).
- **Step 2 (compute model):** for ECS, compare **Fargate vs ECS Managed Instances vs EC2**. The guide calls out (among other items) Fargate task sizing up to **32 vCPU / 244 GiB (Linux)**, **per-task ENIs** in your VPC, **task-level IAM roles**, and **no GPU support on Fargate**. For EKS, it compares **EKS Auto Mode vs managed node groups vs self-managed nodes** and notes Auto Mode uses **Karpenter** under the hood.
- **Step 3 (where to run):** Region vs on-prem/hybrid via **ECS Anywhere**, **EKS Anywhere**, **EKS Hybrid Nodes**, and **Outposts**.

📄 From the source: It closes with “pathways” links (getting started, deployment strategies, Service Connect, ECR docs).

📄 From the related ECS doc: ECS is a **fully managed container orchestration service** integrated with AWS tools (like ECR). It describes ECS as three layers (capacity/controller/provisioning) and defines **task definition**, **cluster**, **task**, and **service**, plus autoscaling features and capacity options (Managed Instances, EC2, Fargate, ECS Anywhere).

📄 From the related ECR doc: ECR is a managed registry with IAM-based access control and features like **lifecycle policies**, **scan on push**, **cross-Region/cross-account replication**, **pull-through cache rules**, **repository creation templates**, and **managed signing**, with pricing driven by storage, data transfer, and optional image actions.

## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| Container | A process packaged with its filesystem and dependencies, started from an immutable “image,” typically isolated with Linux namespaces/cgroups. |
| Container image | A content-addressed bundle (layers + config) used to start a container; the thing you “push” and “pull.” |
| Registry | A server/service that stores and serves images by name and digest (example: Amazon ECR). |
| Repository (ECR) | A named collection of images (tags/digests) inside a registry. |
| Tag | A mutable human-friendly pointer like `orders-api:1.2.3` that resolves to an image digest. |
| Digest | An immutable content hash (for example `sha256:...`) that uniquely identifies an image. |
| Orchestrator | The control plane that decides where containers run and keeps desired state (ECS or Kubernetes/EKS). |
| Scheduler | The part of the orchestrator that picks a placement target for a task/pod based on constraints and capacity. |
| Desired state | The target configuration, e.g. “3 copies running,” that the orchestrator continuously reconciles. |
| Reconciliation loop | The control loop that compares “desired” vs “actual,” then starts/stops/replaces tasks to converge. |
| Amazon ECS | AWS-managed container orchestrator; you define task definitions and services and ECS runs them. |
| Cluster (ECS) | A logical grouping boundary for ECS capacity and services; “where” tasks get placed. |
| Task definition | ECS’s “blueprint” for running one or more containers: image, ports, CPU/mem, env, IAM role, etc. |
| Task | A single running instance of a task definition (one “attempt” at executing that blueprint). |
| Service (ECS) | A controller for long-running tasks: keeps N tasks alive, integrates with load balancers, rolling updates. |
| Launch type | How ECS runs tasks: on Fargate (serverless) or on EC2 capacity (self-managed or managed instances). |
| AWS Fargate | Serverless compute for containers: no node provisioning; you pay per task resources. |
| Amazon ECS Managed Instances | ECS compute model where tasks run on EC2, but AWS manages provisioning/patching/scaling of nodes. |
| Container instance | An EC2 instance registered into an ECS cluster to run tasks (EC2 launch type). |
| Capacity | The “places” tasks can run: Fargate capacity or EC2 instances attached to the cluster. |
| ENI | Elastic Network Interface: a VPC network interface; for Fargate, tasks get their own ENI. |
| VPC | Virtual Private Cloud: the network boundary for subnets, routing, and security groups. |
| Subnet | A slice of a VPC’s IP space in an Availability Zone; where ENIs get IPs. |
| Security group | Stateful virtual firewall attached to ENIs; controls inbound/outbound traffic. |
| Network mode (ECS) | How containers connect to networking: commonly `awsvpc`, `bridge`, or `host` (details in §5). |
| `awsvpc` mode | Each task gets its own IP/ENI in the VPC; simplest isolation and IAM/network policy mapping. |
| `bridge` mode | Containers share a Docker bridge on the instance; ports are mapped from host to container. |
| `host` mode | Containers share the host network namespace; no port mapping, but port conflicts are easy. |
| Amazon ECR | AWS-managed container registry for storing/pulling images used by ECS/EKS and other services. |
| Private registry (ECR) | The account/Region scoped registry where your private repos live. |
| IAM | Identity and Access Management: users/roles/policies controlling who can push/pull/run tasks. |
| Task role | IAM role assumed by the running task to call AWS APIs (e.g. S3 read). |
| Execution role | IAM role used by ECS agent/platform to pull images, write logs, fetch secrets at startup. |
| Image scanning | ECR feature that scans pushed images for known vulnerabilities and returns results. |
| Scan on push | Per-repository setting to automatically scan each new image when pushed. |
| Lifecycle policy | ECR rules (e.g. keep last N tags) that automatically expire/delete old images to manage cost. |
| Cross-Region replication | ECR setting to copy images to other Regions for latency/DR/regional deploys. |
| Managed signing | ECR feature that generates cryptographic signatures when images are pushed. |
| Amazon EKS | AWS-managed Kubernetes control plane; you deploy Kubernetes objects (pods, deployments, services). |
| Kubernetes | The open-source orchestrator API/ecosystem that EKS provides as a managed service. |
| ROSA | Red Hat OpenShift Service on AWS: managed OpenShift (enterprise Kubernetes distribution). |
| AWS Lambda | Serverless functions; often an alternative for event-driven workloads when “container orchestration” is overkill. |
| Load balancer | A component (e.g. ALB/NLB) that routes traffic to tasks/pods and does health checks. |
| Blue/green deployment | A deployment strategy with two environments (blue/green) enabling fast rollback. |
| Canary deployment | A rollout strategy that shifts a small fraction of traffic to the new version first. |
| Karpenter | Kubernetes node autoscaler; decision guide notes EKS Auto Mode uses it under the hood. |
| AWS Outposts | AWS-managed hardware in your data center; lets ECS/EKS run “on AWS” infrastructure on-prem. |

## TL;DR (5 bullets max)
- **ECS is the AWS-native way to run containers**: define **task definitions** and **services**, pick compute (Fargate vs EC2 / managed instances), and ECS reconciles desired state.
- **ECR is the default AWS image registry**: push/pull OCI images with IAM access control, plus **scan-on-push**, **lifecycle policies**, replication, and signing.
- **Fargate minimizes ops** (no nodes) but has limits (for example, decision guide notes **no GPU** and task sizing bounds); **EC2/Managed Instances maximize flexibility** (GPUs, instance types) with more responsibility.
- **ECS vs EKS** is mostly “AWS-native simplicity” vs “Kubernetes API/ecosystem + portability,” with cost/ops differences (EKS cluster fee + upgrades).
- **Lambda beats both** for many event-driven workloads when you don’t need long-lived container scheduling (but it’s a different runtime model).
## 1. Prerequisites — concepts you need first

### Containers, images, and registries
**What it is:** A container image is an immutable template; a container is a running instance of that template. A registry stores images by name and digest.
**Why it matters here:** ECS tasks run images; ECR hosts them. Most production “container problems” are actually image, tagging, or registry/auth issues.
**How it works (tiny example):** You build `orders-api:1.2.3`, push it to ECR, then ECS pulls it by digest when starting a task.

### Desired state and reconciliation loops
**What it is:** Orchestrators are control systems. You declare desired state (e.g. 3 tasks), and the controller loop makes reality match.
**Why it matters here:** It explains why tasks get restarted “unexpectedly” (they failed health checks), and why scaling is “set desired count” not “start three containers.”
**How it works (tiny example):** If desired count is 3 and one task exits, the service controller starts a replacement to get back to 3.

### VPC basics: subnets, routing, security groups
**What it is:** A VPC is your network boundary; subnets allocate IPs; route tables decide where traffic goes; security groups filter traffic.
**Why it matters here:** Decision guide notes Fargate tasks get a per-task ENI. That ENI sits in a subnet and is filtered by security groups.
**How it works (tiny example):** Put tasks in private subnets with a NAT gateway for outbound, allow inbound only from an ALB security group.

### IAM roles: who pulls images vs who calls AWS APIs
**What it is:** IAM roles provide temporary credentials attached to a workload identity (task, instance, pod).
**Why it matters here:** Pulling from ECR and writing logs is a platform action (execution role). Calling DynamoDB is an app action (task role).
**How it works (tiny example):** Execution role needs `ecr:GetAuthorizationToken` and `ecr:BatchGetImage`; task role needs `dynamodb:GetItem`.

### Load balancers and health checks
**What it is:** A load balancer (commonly an Application Load Balancer, ALB) sits in front of your service and routes each request to a healthy target. A health check is a repeated probe (HTTP path + thresholds) that decides whether a target is eligible to receive traffic.

**Why it matters here:** An ECS **service** is “long-running” because a controller keeps tasks alive, but the controller needs a *signal* to know whether a task is safe to keep. In most web services, the load balancer health check is that signal. It drives:
- whether a new task is considered “ready” during a deployment,
- whether an unhealthy task should be replaced,
- whether traffic should drain before stopping tasks (to avoid 502s).

**How it works (tiny example):**
- Target group health check: `GET /healthz` on port `8080`, every 15s, unhealthy after 2 fails.
- ECS deploys `orders-api:1.2.3` by starting new tasks, registering them in the target group, and waiting until the health check passes.
- When you roll again, ECS (and/or the load balancer) deregisters old targets and waits for a **deregistration delay** so in-flight requests finish before the task is stopped.

### Deployment strategies (blue/green, canary, rolling)
**What it is:** Controlled ways to move from version A to version B while keeping availability and enabling rollback.
**Why it matters here:** The decision guide notes ECS “natively supports blue/green, linear, and canary” style deployments.
**How it works (tiny example):** Run v2 alongside v1; shift 10% traffic; watch error rate; then proceed or roll back.

## 2. The problem
📄 From the source: AWS offers many container-adjacent products. If you start from “I have a Docker image,” it’s easy to pick a service that either over-abstracts (limits you later) or under-abstracts (too much ops).

The practical requirements teams tend to have look like:
- **Functional:** run stateless web services and/or short-lived batch jobs; handle zero-downtime rollouts; integrate with AWS networking and IAM.
- **Non-functional:** predictable deployments, autoscaling, clear security boundaries, good observability, and manageable cost.

The “previous architecture” for many teams is either:
- **DIY on EC2:** you run Docker on instances and write glue for deploys and health checks (high toil).
- **Kubernetes everywhere:** you adopt EKS for everything, even if you don’t need Kubernetes’ ecosystem (high operational surface area).

📄 From the source: The guide’s “why it breaks” is implied by the criteria: as you scale workloads, the undifferentiated work (patching nodes, managing upgrades, capacity planning) steals focus unless you pick the right managed layer.

## 3. The solution at a glance

In simple terms: pick your orchestration layer first (ECS vs EKS), then choose how much compute you want to manage (Fargate vs managed instances vs self-managed EC2), and use ECR as your image supply chain.
```mermaid
flowchart TD
  Dev["Developer / CI"] -->|"build image"| Img["OCI image"]
  Img -->|"push"| ECR["Amazon ECR (registry)"]

  subgraph Orchestration["Orchestration layer"]
    ECS["Amazon ECS<br/>(tasks + services)"]
    EKS["Amazon EKS<br/>(Kubernetes API)"]
  end

  ECR -->|"pull image"| ECS
  ECR -->|"pull image"| EKS

  subgraph Compute["Compute capacity layer"]
    Fargate["AWS Fargate<br/>(serverless tasks/pods)"]
    Managed["Managed instances tier<br/>(ECS Managed Instances / EKS Auto Mode)"]
    EC2["Self-managed EC2 nodes"]
  end

  ECS -->|"runs on"| Fargate
  ECS -->|"runs on"| Managed
  ECS -->|"runs on"| EC2

  EKS -->|"runs on"| Fargate
  EKS -->|"runs on"| Managed
  EKS -->|"runs on"| EC2
```

📄 From the source: This mirrors the decision guide’s “three layers” model: orchestration, compute, and vertical solutions (not pictured), with ECR cutting across.

## 4. How it works — step by step
We’ll use one running example end-to-end.

**Running example:** You own `orders-api`, a stateless HTTP service.
- It listens on port `8080`.
- It needs to read from DynamoDB and write logs.
- You want `desiredCount = 3` in production.
- You deploy from image `123456789012.dkr.ecr.us-east-1.amazonaws.com/orders-api:1.2.3`.

### Step-by-step flow (from commit to steady state)
1. **Build**: CI builds an OCI image and tags it as `orders-api:1.2.3`.
2. **Push to ECR**: CI authenticates to ECR and pushes image layers and a manifest.
3. **Scan**: 📄 From the source: ECR can be configured to scan on push; vulnerabilities are recorded per image.
4. **Register/update task definition**: You create a new ECS task definition revision referencing the new image tag (or digest).
5. **Update service**: You update the ECS service to the new task definition revision.
6. **Placement**: ECS scheduler places new tasks onto compute:
   - 📄 From the source: on **Fargate**, tasks get per-task ENIs.
   - 📄 From the source: on **EC2/Managed Instances**, tasks share node capacity, and you (or AWS) manage nodes.
7. **Pull image**: The ECS runtime pulls the image from ECR (using an execution role).
8. **Start containers**: Docker/containerd starts containers from the image, sets up networking mode, mounts volumes, etc.
9. **Register with load balancer**: For a service behind an ALB/NLB, targets register and health checks begin.
10. **Reach steady state**: Desired count is met and tasks are healthy; the old tasks are drained/terminated.
```mermaid
sequenceDiagram
  participant Dev as Developer
  participant CI as CI pipeline
  participant ECR as Amazon ECR
  participant ECS as Amazon ECS control plane
  participant Cap as Compute capacity
  participant ALB as Load Balancer

  Dev->>CI: Push commit (orders-api v1.2.3)
  CI->>CI: Build image, tag orders-api:1.2.3
  CI->>ECR: Push layers + manifest
  ECR->>ECR: Optional scan on push
  CI->>ECS: Register task definition revision
  CI->>ECS: Update service to new revision
  ECS->>Cap: Place new tasks (desiredCount=3)
  Cap->>ECR: Pull image (execution role)
  Cap->>Cap: Start containers, set up networking
  Cap->>ALB: Register targets
  ALB->>Cap: Health checks
  ECS->>ECS: Replace unhealthy tasks until steady state
```

## 5. Deep dive — internals
### Amazon ECS mental model: “task definitions + controllers”
In simple terms: ECS is a managed orchestrator where you declare “how to run” (task definition) and “how many” (service / one-off run), and ECS continuously tries to keep that true.

📄 From the source: ECS defines the core objects as task definition (blueprint), cluster (where it runs), task (one run), and service (long-running stateless app).

**A helpful decomposition (🧠 Engineering knowledge):**
- **Control plane:** stores definitions, decides placements, tracks desired vs actual.
- **Data plane:** the runtime that actually starts containers and wires networking on Fargate or EC2.
- **Controllers:** service controller (keep N tasks), deployment controller (rollout strategy), autoscaling integrations.

**Worked example (mapping the mental model to `orders-api`):**
| Piece | Concrete thing | Responsibility |
|---|---|---|
| Control plane | ECS service `orders-api` in cluster `prod-orders` | Tracks desiredCount=3 and rollout state |
| Control plane | Task definition `orders-api:42` | Stores “how to run” (image, ports, roles, resources) |
| Data plane | Fargate or an EC2 container instance | Pulls from ECR, starts containers, attaches networking |
| Controller | Service controller | Replaces crashed tasks until 3 are healthy |

### Clusters: the scheduling and quota boundary
In simple terms: an ECS cluster is the bucket of capacity and the namespace where services and tasks are scheduled.

📄 From the source: ECS defines **Cluster** as “the infrastructure your application runs on.”

🧠 Engineering knowledge: Clusters matter because:
- **Capacity is attached to a cluster** (EC2 container instances register into a specific cluster; Fargate tasks target a cluster as a logical boundary).
- **Placement constraints/strategies** are evaluated within a cluster (spread across AZs, binpack CPU, distinct instance constraints).
- **Limits and blast radius** are easier to manage (one team per cluster vs shared).

**Example (running example):**
- Cluster: `prod-orders`
- Service: `orders-api`
- Desired count: 3

### Task definitions: the executable “blueprint”
In simple terms: a task definition is a versioned spec that says “run these containers with these resources, network settings, and permissions.”

📄 From the source: ECS calls task definition “the blueprint for the application.”

🧠 Engineering knowledge: Think of a task definition as ECS’s equivalent of a Kubernetes PodSpec, plus some AWS-specific bindings (IAM roles, logging drivers, secrets, etc.).
**Worked example (simplified task definition shape):**
```json
{
  "family": "orders-api",
  "networkMode": "awsvpc",
  "cpu": "512",
  "memory": "1024",
  "executionRoleArn": "arn:aws:iam::123456789012:role/ecsTaskExecutionRole",
  "taskRoleArn": "arn:aws:iam::123456789012:role/ordersApiTaskRole",
  "containerDefinitions": [
    {
      "name": "app",
      "image": "123456789012.dkr.ecr.us-east-1.amazonaws.com/orders-api:1.2.3",
      "portMappings": [{"containerPort": 8080}],
      "essential": true
    }
  ]
}
```

🧠 Engineering knowledge: Two subtle but important choices are:
- **Tag vs digest**: tags are mutable; digests are immutable. For strict provenance, pin by digest.
- **Execution role vs task role**: keep the execution role minimal (pull image + logs), and grant app permissions to the task role.

### Tasks: the unit of placement and lifecycle
In simple terms: a task is one attempt to run a task definition. For a service, tasks are continuously replaced to match desired count.

📄 From the source: ECS defines a task as “an application such as a batch job that performs work, and then stops.”

🧠 Engineering knowledge: Even “services” are implemented as a set of tasks that happen to be long-lived. The service controller simply ensures there are always N tasks running.

**Worked example (what “replace tasks” looks like):**
| Metric | Before crash | After crash | Controller action |
|---|---:|---:|---|
| desiredCount | 3 | 3 | Unchanged |
| runningCount | 3 | 2 | Start 1 new task |
| stoppedCount | 0 | 1 | Record stop reason and exit code |

#### Task lifecycle (conceptual)
In simple terms: tasks move through “pending → running → stopped,” with additional sub-states for image pulls, provisioning, and draining.

🧠 Engineering knowledge: A useful operational model is:
- **PENDING:** scheduler decided to run, but container isn’t running yet (waiting for capacity, ENI attach, image pull, secrets).
- **RUNNING:** containers started; health checks may still be failing.
- **DRAINING/STOPPING:** task is being terminated, ideally after load balancer deregistration delay.
- **STOPPED:** final state; examine exit codes and stop reasons.

🧠 Engineering knowledge: Most “stuck PENDING” incidents are one of:
- no available IPs in the selected subnets (awsvpc),
- security group or routing preventing image pulls/logs/secrets,
- insufficient capacity (EC2) or throttling/quota limits,
- image pull failures (auth, tag not found, registry reachability).

### Services: the long-running controller
In simple terms: an ECS service is the thing that keeps your app alive by continuously running the desired number of tasks and rolling them during deployments.

📄 From the source: ECS defines **Service** as “a long running stateless application.”

🧠 Engineering knowledge: A service typically owns:
- desired count (or autoscaling policies),
- deployment configuration (min healthy %, max %),
- load balancer target group attachment and health checks,
- placement constraints/strategies.

**Worked example (service semantics):**
- Desired count = 3
- Deployment starts new tasks with task definition rev 42
- Once healthy, old tasks (rev 41) are drained and stopped
- If too many tasks fail health checks, deployment can stall or roll back (depending on configuration)

### Fargate vs EC2 launch types (and “managed instances”)
In simple terms: the big choice is whether you manage servers (EC2) or AWS runs the servers for you (Fargate). “Managed instances” is a middle ground: you still run on EC2, but AWS manages node provisioning/patching.

📄 From the source: The decision guide compares ECS compute options: Fargate, ECS Managed Instances, and EC2.

📄 From the source: It explicitly calls out:
- Fargate tasks support up to **32 vCPU and 244 GiB memory (Linux)**.
- Fargate networking uses a **per-task ENI in your VPC**.
- IAM is **task-level IAM roles** on Fargate.
- **GPU support: none on Fargate**; GPU supported via Managed Instances / EC2 instance types.

📄 From the related ECS doc: ECS capacity options include ECS Managed Instances, EC2, Fargate, and ECS Anywhere.

**Tradeoff table (🧠 Engineering knowledge):**

| Dimension | Fargate | EC2 (self-managed) | ECS Managed Instances |
|---|---|---|---|
| Ops toil | Lowest (no nodes) | Highest (you patch/scale nodes) | Medium-low (AWS manages nodes) |
| Flexibility | Constrained by Fargate feature set | Highest (any supported instance) | High (broad EC2 types, AWS-managed) |
| Cost shape | Pay-per-task requested vCPU/mem | Pay-per-node + utilization matters | Node-based + management fee |
| Performance tuning | Limited (no daemonset-like agents) | Full control (agents, kernel, storage) | Some control, but less than DIY |
| GPUs | 📄 Not supported | Supported | Supported |

### Networking modes (ECS) and what they imply
In simple terms: networking mode decides where the task gets an IP and how ports are exposed. This choice affects isolation, routing, and “what can talk to what.”

📄 From the source: The decision guide states Fargate networking is “per-task ENI in your VPC.” That is effectively the `awsvpc` model.

🧠 Engineering knowledge: Common ECS network modes:

| Mode | How IPs work | Port behavior | Typical use |
|---|---|---|---|
| `awsvpc` | Each task gets its own ENI + private IP in the VPC | Container ports are reachable directly via the task IP (still controlled by SGs) | Default for Fargate, also used on EC2 for strong isolation |
| `bridge` | Containers share a Docker bridge on the instance | Ports are mapped from host → container | Legacy ECS on EC2, simpler when you already rely on Docker defaults |
| `host` | Containers share host network namespace | Container port == host port (no mapping) | High-performance networking, but higher risk of port conflicts |

**Concrete example (running example on `awsvpc`):**
- Task ENI IP: `10.0.12.34`
- App listens on `10.0.12.34:8080`
- Security group allows `ALB_SG -> task_SG` on `8080`

### Task lifecycle details: what actually happens on the data plane
In simple terms: “start a task” is a pipeline of discrete steps, and failures at any step produce different symptoms.

🧠 Engineering knowledge (typical pipeline): When you deploy `orders-api:1.2.3`:
1. **Admission:** ECS validates the task definition (resources, network mode compatibility).
2. **Placement:** scheduler picks AZ and capacity (Fargate capacity or a container instance).
3. **Provisioning:** create/attach network (ENI), allocate IPs, set security groups.
4. **Image pull:** authenticate and pull from ECR (execution role).
5. **Create runtime:** set up namespaces/cgroups, mount volumes, inject env/secrets.
6. **Start:** launch containers; configure logging driver.
7. **Health:** load balancer and/or container health checks determine readiness.
8. **Steady state:** service controller maintains desired count.
9. **Termination:** deregister/drain, send SIGTERM, respect timeouts, then stop.

### Amazon ECR: registry, push/pull, scanning, lifecycle
In simple terms: ECR is where your container images live, and it adds security and lifecycle features so images don’t become an unmanaged blob store.

📄 From the source: ECR is described as a fully managed registry used with ECS/EKS, and the decision guide highlights an Archive storage class and using lifecycle policies for retention/cost.

📄 From the related ECR doc: ECR supports private repositories with IAM-based permissions and supports pushing/pulling Docker/OCI images and artifacts.

#### Registries and repositories
In simple terms: your AWS account (per Region) has an ECR private registry, and inside it you create repositories.

🧠 Engineering knowledge: The canonical repo URI shape is:
- `ACCOUNT_ID.dkr.ecr.REGION.amazonaws.com/REPO_NAME`

For the running example:
- registry: `123456789012.dkr.ecr.us-east-1.amazonaws.com`
- repository: `orders-api`
- tag: `1.2.3`

#### Push and pull flow (auth and data path)
In simple terms: clients authenticate to ECR, then upload/download layers; the “tag” is just metadata pointing to a manifest and digests.
🧠 Engineering knowledge (minimal mental model):
- **Push:** CI assumes a role → authenticates to ECR → uploads layers + manifest for `orders-api:1.2.3`.
- **Pull:** ECS runtime authenticates (execution role) → downloads layers/manifests → starts containers.

🧠 Engineering knowledge: Two best practices:
- **Prefer immutable references in production** (digest pinning or tag immutability) to prevent “tag rewrite” incidents.
- **Separate build and runtime identities**: CI role pushes; ECS execution role pulls; application task role should not have ECR push rights.

#### Image scanning (vulnerabilities)
In simple terms: ECR can scan images for known vulnerabilities, and “scan on push” makes it automatic.

📄 From the related ECR doc: “Each repository can be configured to scan on push,” and scan results can be retrieved.

🧠 Engineering knowledge: A practical pipeline pattern:
- build → push → scan → gate deployment if severity threshold exceeded
- keep the scan results attached to the immutable image digest used in prod

#### Lifecycle policies (cleanup and cost control)
In simple terms: lifecycle policies delete or archive old images so you don’t pay to store every CI build forever.

📄 From the related ECR doc: Lifecycle policies let you define rules to clean up unused images and you can test rules before applying them.

🧠 Engineering knowledge: A common rule set:
- keep last 30 images for `prod-*` tags
- keep last 10 images for `main-*`
- expire untagged images older than 7 days (careful with “latest” workflows)

#### Replication, pull-through cache, and signing
In simple terms: ECR can replicate images across Regions/accounts, cache upstream registries, and attach cryptographic signatures to pushes.

📄 From the related ECR doc: ECR supports cross-Region/cross-account replication (per-Region registry setting), pull-through cache rules, and managed signing.

🧠 Engineering knowledge: When these matter:
- replication: multi-Region active/active or DR, reduce cross-Region pulls
- pull-through cache: reduce Docker Hub dependency and rate limiting
- signing: supply-chain integrity (prove “this image came from our pipeline”)

## 6. Scaling & performance math
We’ll do back-of-envelope math for the running example and show what changes at 10x/100x.

💭 Assumption / hypothetical: `orders-api` uses 0.25 vCPU average, 512 MiB RSS, and handles 200 RPS per task at p95 latency target.

### Compute sizing (tasks)

- Desired steady state: 3 tasks.
- Peak load: 💭 2,000 RPS.
- Tasks needed at peak: \(2000 / 200 = 10\) tasks.

So your autoscaling range might be **3 → 12 tasks** (to include headroom).

### Network and load balancer scaling implications

🧠 Engineering knowledge: With `awsvpc` mode:
- each task consumes **one IP** from your subnets
- each task typically has its own security group attachments/ENI rules

💭 Assumption / hypothetical:
- max tasks at peak = 120 (100x scenario)
- each task uses 1 IP

Then you need **≥ 120 free IPs** across the subnets you place tasks into (plus headroom for deployments, since rolling updates temporarily run extra tasks).

### Image pull time and cold starts

💭 Assumption / hypothetical: If your image is ~800 MiB and effective pull throughput is ~80 MiB/s, pull time is ~10s before the container can start.  
🧠 Engineering knowledge: Reduce pull storms by shrinking images and limiting deployment surge; multi-Region replication/caching can also help (📄 ECR supports replication).

### Fargate vs EC2 cost shape (qualitative)

📄 From the source: Fargate bills requested vCPU and memory per task; EC2 bills per instance; ECS Managed Instances add a management charge; EKS adds a per-cluster fee.

🧠 Engineering knowledge: The “real bottleneck” at scale is usually one of:
- **utilization efficiency** (binpacking on EC2 can reduce waste vs per-task billing),
- **operational overhead** (node management and incident load),
- **special hardware needs** (GPU: decision guide notes Fargate doesn’t support it).

## 7. Design decisions & alternatives
### ECS vs EKS vs Lambda (when to choose what)

In simple terms: ECS is “AWS-native containers with lower overhead,” EKS is “Kubernetes API and ecosystem,” and Lambda is “functions, not an orchestrator.”

📄 From the source: The guide frames ECS vs EKS as an operational model decision: ECS for lower overhead, EKS for Kubernetes portability/ecosystem.

| Choice | Pick it when | Avoid it when |
|---|---|---|
| **ECS** | You want simpler ops, AWS-native integrations, and don’t need Kubernetes API portability | You already standardized on Kubernetes tooling/operators and portability is a hard requirement |
| **EKS** | You need Kubernetes API/ecosystem, cross-provider portability, or existing Kubernetes investment | You don’t want to run/upgrade Kubernetes or pay the cluster complexity tax for simple apps |
| **Lambda** | Event-driven workloads, spiky traffic, “run code for each event” fits the model | You need long-running connections, heavy local state, or fine-grained container scheduling controls |

### Fargate vs EC2 (inside ECS)

📄 From the source: For ECS, compute choice is a spectrum: serverless (Fargate) → managed nodes (Managed Instances) → self-managed EC2.

Rule of thumb (🧠 Engineering knowledge):
- Choose **Fargate** for most stateless services until you hit a hard limit (GPU, special kernel/daemon needs, cost at very high scale).
- Choose **Managed Instances** or **EC2** when you need GPUs, special instances, daemon-level agents, or tighter cost control via binpacking.

## 8. Failure scenarios & operations
In simple terms: container platforms fail in a small number of predictable places: capacity, networking, image pulls, health checks, and permissions.

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Subnets out of free IPs (`awsvpc`) | Tasks stuck in PENDING; ECS events mention ENI/IP issues | Can’t scale or deploy | Add/expand subnets, free IPs, reduce surge | Capacity plan IPs; spread across subnets; monitor IP utilization |
| Image pull fails (auth/tag missing) | ECS task stopped reason; ECR 403/404; CI logs | New deploy can’t start | Fix IAM or tag, roll back service to old task def | Pin by digest; CI validates image exists before deploy |
| Health check misconfigured | ALB target unhealthy; tasks churn | Outage or constant redeploy | Fix health endpoint/thresholds; redeploy | Define `/healthz`; use startup grace period |
| OOM / CPU starvation | Container exit code; metrics show memory max | Latency spikes, crashes | Increase task size; fix leaks | Load test; right-size tasks; autoscale on CPU/mem |
| EC2 node patch/reboot | Host drains; tasks rescheduled | Transient capacity loss | ECS replaces tasks | Multi-AZ; capacity headroom; drain nodes properly |
| ECR scan finds critical vuln | Scan results; security alerts | Blocked deployments | Patch base image; rebuild | Scan-on-push; CVE budgets; SBOM/signing policies |
| Control-plane throttling | API errors; CloudWatch metrics | Deploy/scale slows | Retry with backoff; reduce chatty automation | Batch changes; respect quotas; exponential backoff |

## 9. Critical evaluation
Strengths (📄 + 🧠):
- 📄 Clear layering model (orchestrator vs compute) prevents early wrong turns.
- 📄 ECS + ECR integration is first-class and reduces glue code.
- 🧠 Fargate can remove whole categories of incidents (node disk full, kernel mismatch, patch windows).

Weaknesses / hidden assumptions:
- 🧠 “Lower overhead” depends on your platform needs; if you need Kubernetes operators, ECS can become “custom platform work” elsewhere.
- 🧠 Network mode choices are a sharp edge; `awsvpc` is simplest but can hit subnet IP limits.
- 🧠 Cost comparisons are workload-specific; per-task billing vs node billing depends on utilization and variance.

Improvements you can propose in a design review:
- standardize on digest-pinned deployments + signing (📄 ECR managed signing exists),
- build a deployment pipeline that gates on ECR scan severity,
- capacity plan subnets and rollout surges for awsvpc tasks.

## 10. Interview angle (Staff / Principal)
How to present this in an interview:
- Start with the decision guide framing: orchestration first, then compute model, and registry cross-cutting.
- Show one concrete workload (our `orders-api`) and walk commit → build → push → deploy → steady state.
- Call out tradeoffs explicitly (ops overhead, portability, cost shape, GPU needs).

Follow-up questions (with answers):

1) **Why might you choose ECS over EKS for a new team?**  
📄 From the source: ECS is an AWS-native orchestrator with lower operational overhead when you don’t want to manage Kubernetes control plane complexity.  
🧠 Engineering knowledge: The team avoids Kubernetes upgrades and reduces platform surface area, at the cost of Kubernetes ecosystem portability.

2) **When does EKS become the right choice?**  
📄 From the source: When you need the Kubernetes API/ecosystem and portability across clouds/on-prem via standard Kubernetes APIs.  
🧠 Engineering knowledge: Also when your org already has cluster tooling (policy, admission, operators) you don’t want to reimplement.

3) **Why can `awsvpc` mode cause “mysterious scaling failures”?**  
🧠 Engineering knowledge: Because each task consumes an IP from selected subnets; deployments can temporarily double tasks (surge), exhausting IPs.

4) **How do you reduce “image pull storms” during deploys?**  
🧠 Engineering knowledge: Keep images small, limit deployment surge, pre-warm caches where possible, replicate images per Region, and roll out gradually.

5) **How do you separate responsibilities between execution role and task role?**  
🧠 Engineering knowledge: Execution role is for platform startup actions (pull image, write logs, fetch secrets); task role is for the app’s AWS API calls.

Common mistakes:
- Treating tags as immutable in production (they aren’t by default).
- Forgetting subnet IP capacity planning for `awsvpc`.
- Picking EKS “because it’s standard” without a portability requirement or Kubernetes expertise.

## 11. Key insights & reusable patterns
- **Layering pattern:** choose orchestrator → choose compute management level → choose registry/supply chain.
- **Control-loop thinking:** “desired vs actual” explains most orchestration behavior.
- **Supply-chain pattern:** build → push → scan → sign → deploy by digest.
- **Network isolation pattern:** per-task ENI (awsvpc) maps cleanly to security groups and reduces noisy neighbor risk.

## 12. Common misconceptions
- “ECS tasks are always long-running.”  
  Wrong: 📄 ECS defines a task as something that can “perform work, and then stops.” Services make tasks long-running by continuously replacing them.

- “Fargate is just EC2 but cheaper.”  
  Wrong: 📄 It’s a different operational model (no nodes) and has different limits (for example, decision guide notes no GPU and per-task sizing constraints).

- “If we use EKS, we get portability for free.”  
  Wrong: 📄 Kubernetes APIs help, but you still depend on cloud-specific integrations (load balancers, IAM, storage classes) unless you design carefully.

## 13. Revision cheat sheet
- **Pick orchestrator:** ECS (AWS-native, lower overhead) vs EKS (Kubernetes portability/ecosystem) vs ROSA (OpenShift).
- **Pick compute:** Fargate (no nodes) vs managed instances tier vs self-managed EC2.
- **Core ECS objects:** cluster, task definition, task, service.
- **ECR features:** lifecycle policies, scan on push, replication, pull-through cache, repository templates, managed signing.
- **Operational sharp edges:** subnet IP exhaustion (`awsvpc`), image pull/auth failures, health check misconfig.

## 14. Self-test questions
1) When you update an ECS service to a new task definition revision, what is the control loop trying to do?  
<details><summary>Answer</summary>
It is reconciling desired state (desiredCount tasks at the new revision, meeting health checks) with actual state, starting replacement tasks and draining old ones until steady state.
</details>

2) Why does the decision guide say “choose the orchestration layer first”?  
<details><summary>Answer</summary>
Because the orchestrator (ECS vs EKS vs ROSA) determines the operational model and constrains your compute options and tooling that follow.
</details>

3) What’s the difference between an ECR repository and a registry?  
<details><summary>Answer</summary>
A registry is the service endpoint for an account/Region; a repository is a named collection of images inside that registry.
</details>

4) What is “scan on push” and why is it useful?  
<details><summary>Answer</summary>
📄 ECR can scan images and can be configured to scan on push. It makes vulnerability scanning automatic so you can gate deployments based on results.
</details>

7) What does the decision guide call out as a hard limitation for Fargate relative to EC2 for certain workloads?  
<details><summary>Answer</summary>
📄 It notes Fargate has no GPU support and that tasks have sizing limits (up to 32 vCPU and 244 GiB for Linux tasks).
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Decision guide — Purpose | Helps determine which AWS container service fits | 📰, §2 |
| Decision guide — Last updated | Nov 11, 2026 | Header |
| Decision guide — Containers advantages list | Portability, scalability, consistency, efficiency, isolation, agility | 📰 |
| Decision guide — Three layers | Orchestration, compute capacity, vertical solutions; registry spans layers | 📰, §3 diagram |
| Decision guide — Orchestration layer: ECS | ECS runs tasks/services, lifecycle, deployments, Service Connect | 📰, §5 |
| Decision guide — Orchestration layer: EKS | Managed Kubernetes control plane; ecosystem | 📰, §7 |
| Decision guide — Compute layer spectrum | Self-managed EC2 → managed instances tiers → Fargate | 📰, §5 (Fargate vs EC2) |
| Decision guide — ECS Managed Instances description | AWS manages EC2 nodes for ECS path | 📰, §5 |
| Decision guide — EKS Auto Mode description | AWS manages compute/storage/networking; provisions nodes on demand | 📰, §7 |
| Decision guide — Vertical solutions | ECS Express Mode, Lightsail, AWS Batch | 📰, §3 (mentioned), §7 (context) |
| Decision guide — ECR description | Managed registry used across services; archive storage class; lifecycle helps retention | 📰, §5 (ECR) |
| Decision guide — Consider: managed overhead | Choose managed to reduce ops | 📰, §2, §7 |
| Decision guide — Consider: workload characteristics | Workload patterns; GPU/accelerated affects choice | 📰, §2, §5 (GPU) |
| Decision guide — Consider: portability types | Across AWS compute, on-prem, cross-provider via Kubernetes APIs | 📰, §7 |
| Decision guide — Consider: org size/skills | Kubernetes requires SRE investment, upgrades | 📰, §2, §7 |
| Decision guide — Consider: ease of deployment | Express Mode simple; ECS control; EKS flexibility | 📰, §2 |
| Decision guide — Consider: cost notes | Fargate per vCPU/mem; EKS per-cluster fee; managed tiers add fees | 📰, §2, §6 |
| Decision guide — Choose Step 1 orchestrator | ECS vs EKS vs ROSA guidance | 📰, §7 |
| Decision guide — Choose Step 2 ECS matrix | Fargate vs Managed Instances vs EC2 | 📰, §5 |
| Decision guide — ECS matrix: task size limits | Up to 32 vCPU/244 GiB (Linux) | 📰, §5, §14 Q7 |
| Decision guide — ECS matrix: per-task ENI | Fargate networking uses per-task ENI | 📰, §4, §5 networking |
| Decision guide — ECS matrix: GPU support | No GPU on Fargate; GPU on EC2/Managed Instances | 📰, §5, §14 Q7 |
| Decision guide — Choose Step 3 run location | ECS Anywhere, EKS Anywhere, EKS Hybrid Nodes, Outposts | 📰, §2 |
| ECS doc — Definition of ECS | Fully managed orchestrator; integrated with ECR and Docker; no control plane mgmt | 📰, §5 (mental model) |
| ECS doc — Three layers diagram | Capacity / controller / provisioning layers diagram exists | 📰, §5 (ECS mental model) |
| ECS doc — Capacity options list | Managed Instances, EC2, Fargate, ECS Anywhere | 📰, §5 (launch types) |
| ECS doc — Feature definitions | Task definition/Cluster/Task/Service short definitions | 📰, §5 (clusters/tasks/services) |
| ECR doc — What is ECR | Managed registry, IAM-based private repos, OCI artifacts | 📰, §5 (ECR) |
| ECR doc — Lifecycle policies | Rules to clean up images; can test rules | 📰, §5 (lifecycle) |
| ECR doc — Image scanning | Scan images; configure scan on push; retrieve results | 📰, §5 (scanning) |
| ECR doc — Replication | Cross-Region/cross-account replication | 📰, §5 (replication) |
| ECR doc — Pull-through cache | Cache upstream registries | 📰, §5 (cache) |
| ECR doc — Repository templates | Preconfigure settings for auto-created repos | 📰, §5 (templates) |
| ECR doc — Managed signing | Auto-generate signatures on push | 📰, §5 (signing) |
| ECR doc — Pricing note | Pay for storage, transfer, and optional actions | 📰, §6 (qualitative cost) |

## References
- AWS Decision Guides: [Choosing an AWS container service](https://docs.aws.amazon.com/decision-guides/latest/decision-guides/choosing-aws-container-service.html)
- Amazon ECS Developer Guide: [What is Amazon Elastic Container Service?](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/Welcome.html)
- Amazon ECR User Guide: [What is Amazon Elastic Container Registry?](https://docs.aws.amazon.com/AmazonECR/latest/userguide/what-is-ecr.html)
