# How Uber Uses Ray to Optimize the Rides Business — Explained

> **Source:** [How Uber Uses Ray® to Optimize the Rides Business](https://www.uber.com/us/en/blog/how-uber-uses-ray-to-optimize-the-rides-business/) · Uber Engineering · 2025-01-09  
> **Related sources used:** [Ray Core — Key Concepts](https://docs.ray.io/en/latest/ray-core/key-concepts.html) · [Ray internals — Task lifecycle](https://docs.ray.io/en/master/core/internals/task-lifecycle.html) · [Ray internals — Object spilling](https://docs.ray.io/en/latest/ray-core/internals/object-spilling.html) · [KubeRay — RayCluster Configuration](https://docs.ray.io/en/master/kuberay/user-guides/config.html) · [KubeRay CRD API reference](https://docs.ray.io/en/latest/cluster/kubernetes/references/api.html) · [Stanford EE364b ADMM slides](https://web.stanford.edu/class/ee364b/lectures/admm_slides.pdf)  
> **Access notes:** Uber blog and Ray / KubeRay docs were fully accessible.  
> **Reading time:** ~65 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Uber’s rides marketplace is tuned by running large numbers of ML models and optimization algorithms. A concrete example in the blog is Uber’s weekly **budget allocation tuning** system: for each city (and “city-lever”), Uber chooses incentive and promotion budgets subject to constraints that keep the marketplace healthy.

**The bottleneck they hit: lots of tiny Python work that Spark can’t parallelize well.** Uber’s original workflow was “pure Spark”: Spark handled data processing, ML training/serving, and the optimization step. Spark was great for the large-scale data processing parts, but they had a painful gap:

- They had **thousands of lightweight Python optimization functions** (one per city/week), each finishing in **~1–2 seconds**.
- Spark couldn’t parallelize this “natural Python” (Pandas-heavy + arbitrary Python functions) unless they rewrote the logic into Spark APIs/UDF patterns.
- Running these city optimizations serially on the Spark driver made the optimizer too slow.

They tried common workarounds:

- **Pandas UDFs**: speedup wasn’t ideal and it still can’t parallelize arbitrary Python logic cleanly.
- **One container per city**: too much launch overhead and compute waste.
- **Full migration to Ray**: too expensive because they had a large legacy PySpark codebase; Ray doesn’t “just run” PySpark.

**Their solution: a Spark + Ray hybrid mode.** They decided to keep each system where it’s strongest:

1. **Spark stays the data-processing engine** (preprocessing and postprocessing).
2. **Ray becomes an external “parallel Python server”** that the Spark driver calls when it needs high-concurrency, lightweight Python execution.

In their workflow, the **Spark driver acts like the application master**: it uses Spark executors for data work, then submits many Python functions to the Ray cluster, receives results back, and continues.

**Why Ray helped.** Ray has built-in scheduling/controller logic for tasks, so Uber didn’t need to build a separate orchestrator or message queue to coordinate “thousands of small jobs.” Ray could accept high-concurrency requests from Spark and execute them in parallel efficiently.

**Productionizing the hybrid: three speed/productivity improvements they highlight.**

1. **Iteration speed: stop rebuilding Docker images for tiny code changes.** They observed remote testing was slow because building a new Docker image for each small edit took **~15–20 minutes**. Their fix was to ship code separately: keep a base Docker image with libraries, and upload changed application code to an object store like **Amazon S3** at job launch. That let them keep job deployment/launch time within **~2 minutes**.
2. **Large data transfer: don’t “collect Spark → Pandas on the driver.”** Ray doesn’t consume Spark DataFrames directly, so shipping big datasets Spark→Ray naively requires collecting to the driver and converting to Pandas (slow, and can cause driver OOM). Their solution was to use **HDFS as an intermediate layer**: Spark writes large intermediates to HDFS as **Parquet**, and Ray loads the Parquet via Ray’s data APIs. This both increases bandwidth and avoids driver memory pressure.
3. **Make dev notebooks match prod.** They built a notebook environment aligned with production so data scientists could prototype Pandas-heavy logic in notebooks, then move the same code to production. Ray removed a previous pain point where backend engineers had to manually convert Pandas code into PySpark to get performance.

**One concrete use case: ADMM optimizer for budget allocation.** They describe an optimizer that allocates a total budget into a vector of per-city-lever budgets. The blog argues **ADMM (Alternating Direction Method of Multipliers)** fits because:

- it can handle their formulation (they mention conic constraints and smoothness assumptions), and
- it parallelizes well: the “local city/week subproblems” can be solved independently, then a global update enforces cross-city constraints.

In their ADMM loop:

- **Step 1 (parallel city/week solve)** runs on Ray using a **primal-dual interior point** method implemented in **cvxopt** (they note tuning \(\rho\) so the Hessian is positive semi-definite).
- Later steps (summarize results, update cross-city constraints, update slack variables, check convergence) run on Spark.

Because each city/week solve is only **~1–2 seconds**, but there are many of them, the overall optimizer was bottlenecked by concurrency. After moving the city-parallel step to Ray, they report **~40×** speed improvement for the budget allocation optimizer.

**Platform support: Michelangelo + Kubernetes.** The second half of the blog describes how Uber’s **Michelangelo** (Uber’s AI platform) team provides a “Ray back end” for internal teams:

- Ray clusters are provisioned dynamically at job submission based on requested **nodes, CPU, GPU, and memory**.
- The **head node** comes up first and discovers workers, then the application connects using automatically-discovered IP/port details.
- After completion, resources are released back to the pool for reuse.

They also expanded beyond Ray Core, integrating tools like **Horovod**, **Ray XGBoost**, **Ray Data**, **Ray Tune**, and support for heterogeneous training clusters. They note that in **2023** they modernized resource scheduling from **Peloton** to a **Kubernetes-based Michelangelo Job Controller**, and by early **2024** migrated existing XGBoost and deep learning training jobs to it, enabling additional use cases like LLM fine-tuning and optimization applications.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Uber** | The company using Ray to speed up high-concurrency Python computation inside business-critical rides marketplace tuning workflows. |
| **Rides marketplace** | The two-sided system (riders/drivers) whose “health” is tuned via incentives/promotions and optimization. |
| **Marketplace levers** | Tunable knobs like driver incentives or rider promotions that affect supply/demand and system health. |
| **City-lever** | Uber’s granularity for tuning: per city, per lever (decision variables vary by city). |
| **Budget allocation** | The optimization problem of splitting a total budget into per-city-lever budgets to maximize an objective under constraints. |
| **Objective function \(f\)** | The quantity Uber wants to maximize (business value) when choosing budgets \(b\), subject to constraints. |
| **Constraints** | Rules the solution must satisfy (e.g., marketplace “health” requirements); used to keep allocations realistic/safe. |
| **Machine learning (ML) model** | Predictive model used in the workflow (training/serving) to estimate outcomes of different budgets. |
| **Feature store** | System that computes and serves input features for ML models consistently across training and inference. |
| **Optimization algorithm** | The math/compute routine that searches for the best budgets (ADMM in the example). |
| **Apache Spark** | Distributed compute engine Uber already used heavily; kept for large-scale data processing in the hybrid design. |
| **Spark driver** | The coordinating Spark process; in the hybrid mode it acts like the “application master” orchestrating Spark + Ray. |
| **Spark executors** | Worker processes that run Spark tasks for preprocessing/postprocessing. |
| **PySpark** | Python bindings for Spark; Uber had a large legacy PySpark codebase they didn’t want to rewrite. |
| **Pandas** | Python dataframe library; “natural Python” operations in Pandas were hard to parallelize efficiently in Spark. |
| **Pandas UDF** | Spark mechanism to run Pandas code on partitions; helped some cases but didn’t give enough speedup or flexibility for arbitrary Python. |
| **Distributed framework** | A system that schedules and runs work across many machines (Spark and Ray are compared as framework choices). |
| **Ray** | Python-first distributed compute engine used here to parallelize lightweight Python functions with low overhead. |
| **Ray task** | A stateless remote function execution unit in Ray, used to run many city/week optimizations concurrently. |
| **Ray actor** | A stateful worker process in Ray (used generally to keep state across calls; included for completeness in Ray concepts). |
| **Object store (Ray Plasma)** | Ray’s per-node shared-memory store for task inputs/outputs, enabling zero-copy sharing and efficient passing by reference. |
| **ObjectRef** | Ray’s reference handle to an object stored in the object store; tasks depend on ObjectRefs as inputs. |
| **Raylet** | Ray node-level scheduler component that grants worker leases and places tasks on workers. |
| **Worker lease** | The scheduling mechanism described in Ray internals: raylet assigns a worker to execute a task. |
| **Hybrid Spark + Ray mode** | Uber’s architecture that keeps Spark for data processing and uses Ray as an external parallel compute service. |
| **External computation server** | How the blog frames Ray in this design: Spark calls Ray remotely for parallel Python execution. |
| **High concurrency** | The core workload shape: thousands of small \(~1–2s\) functions that must run simultaneously to finish quickly. |
| **Docker image** | Container image packaging code+dependencies; rebuilding frequently was a major iteration-time cost. |
| **Object store** | Storage system used to ship changed code separately from the base image (S3 in the example). |
| **Amazon S3** | The object store example used to hold changed application code so users avoid rebuilding Docker images for each change. |
| **Thin image + code overlay** | Pattern of using a base image with libraries and overlaying the latest app code at launch time to speed iteration. |
| **Data transmission overhead** | Time/cost to move large datasets between the Spark cluster and Ray cluster (serialization, bandwidth, driver conversion). |
| **Out-of-memory (OOM)** | Failure mode when collecting big dataframes onto the Spark driver and converting to Pandas exceeds memory. |
| **HDFS** | Hadoop Distributed File System; used here as an intermediate high-bandwidth storage layer for Spark↔Ray transfers. |
| **Parquet** | Columnar file format; Spark writes intermediates as Parquet, and Ray loads them efficiently. |
| **Ray Data** | Ray’s data API/module used to load Parquet from HDFS into Ray without going through the Spark driver. |
| **Notebook (dev environment)** | Interactive environment for data scientists; Uber aligned it with production so the same Pandas/Ray code could run in prod. |
| **ADMM** | Alternating Direction Method of Multipliers; optimization method that splits work into parallel local solves plus global consensus updates. |
| **Local subproblem** | The per-city/week optimization problem ADMM solves independently (parallelizable on Ray). |
| **Cross-city constraints** | Constraints that couple cities together; enforced in the global update steps (handled on Spark here). |
| **Slack variables** | Extra variables introduced in constrained optimization; updated in the Spark-managed part of the ADMM loop. |
| **Convergence criteria** | The “stop condition” checks in iterative optimization (when updates become small enough or objectives stabilize). |
| **Primal-dual interior point method** | Numerical optimization method used to solve the ADMM local step; implemented in cvxopt in the blog. |
| **cvxopt** | Python convex optimization library providing the primal-dual interior point algorithm used in the city/week solve. |
| **\(\rho\) (rho)** | ADMM penalty parameter; the blog notes tuning rho to make the Hessian positive semi-definite. |
| **Hessian (positive semi-definite)** | Second-derivative matrix of the objective; PSD ensures certain optimization steps are well-behaved/stable. |
| **Michelangelo** | Uber’s internal AI/ML platform that provides shared infrastructure, including a managed Ray backend. |
| **Kubernetes** | Container orchestration platform used by Uber to provision/manage Ray clusters and modernize scheduling. |
| **KubeRay** | Kubernetes operator/CRDs for Ray; referenced for how Ray clusters are defined and managed on Kubernetes. |
| **CRD** | Kubernetes Custom Resource Definition; used to define resource pools and scheduling abstractions in their Job Controller story. |
| **Ray head node** | The coordinating node in a Ray cluster (control plane) that workers connect to and applications submit tasks through. |
| **Ray worker node** | Nodes that execute Ray tasks/actors and host object store shards. |
| **CPU / GPU / memory specifications** | Resource requirements used to size/provision Ray clusters dynamically per job. |
| **Resource pool** | A grouping of available compute capacity; used to assign jobs to appropriate pools automatically. |
| **Federated scheduler** | Scheduler that chooses which cluster to run a job on based on snapshots/availability/affinity/priority. |
| **Peloton** | Uber’s older internal resource scheduler; Michelangelo moved away from it toward Kubernetes-based scheduling. |
| **Michelangelo Job Controller** | Uber’s Kubernetes-based service (introduced in 2023) that provisions/schedules ML jobs and Ray clusters with improved resource management. |
| **Horovod** | Distributed training framework integrated with Ray in Michelangelo for scalable ML training. |
| **XGBoost / XGB** | Gradient-boosted trees library; Uber mentions Ray XGBoost and migrating XGB training jobs to the Job Controller. |
| **Deep learning (DL)** | Neural-network training workloads; mentioned as migrated to the Job Controller in early 2024. |
| **LLM** | Large language model; mentioned as an example of new workloads enabled (fine-tuning) on the modernized platform. |
| **Ray Tune** | Ray module for hyperparameter tuning/experimentation; adopted as part of making Ray a common layer. |
| **Heterogeneous training cluster** | Cluster with mixed hardware types (CPU/GPU variations) supported for diverse training workloads. |

## TL;DR (5 bullets max)

- **Why Ray (at Uber)**: They had thousands of 1–2s “city optimization” Python functions that Spark could not parallelize without re-writing everything into Spark APIs; Ray parallelizes natural Python (tasks/actors) with low per-task overhead. (📄 + 📄 from Ray docs)
- **Winning architecture**: keep Spark for big data prep; use a Ray cluster as an external “Python parallelism server” called from the Spark driver for high-concurrency lightweight work. (📄)
- **Key engineering trick**: for large data transfer, don’t “collect to Pandas on the Spark driver”; write Parquet to HDFS and let Ray load it (Ray Data) to avoid driver OOM and speed transfers. (📄)
- **Optimization example**: ADMM is a good fit because its “local subproblems” can be solved independently per city/week in parallel, then a cheap global update enforces cross-city constraints. (📄 + 🧠)
- **Productionization**: Uber’s Michelangelo platform provisions Ray on Kubernetes (KubeRay-style head + worker pods), integrates resource selection/scheduling, and reuses Ray across training, tuning, and optimization workloads. (📄 + 📄 from KubeRay docs)

## 1. Prerequisites — concepts you need first

- **Spark driver vs executors**
  - 🧠 The driver plans the job and coordinates execution. Executors run distributed tasks on worker nodes.
- **Ray tasks / actors / objects**
  - 📄 A **task** is an asynchronous remote function; an **actor** is a stateful worker; tasks/actors create **objects** stored in a distributed object store with object references. (📄 from Ray “Key Concepts”)
- **Object store (Plasma)**
  - 📄 Ray stores task outputs and `ray.put()` values in a shared-memory object store per node (“Plasma”). (📄 from Ray object spilling docs)
- **Scheduling and worker leases**
  - 📄 A submitted Ray task waits for its `ObjectRef` arguments; then the submitter requests a **worker lease** from a raylet (locality-aware) and pushes the task spec to a leased worker. (📄 from Ray task lifecycle docs)
- **HDFS and Parquet**
  - 🧠 A distributed filesystem + columnar file format; common “intermediate storage layer” for moving large datasets between systems.
- **ADMM (Alternating Direction Method of Multipliers)**
  - 🧠 A method for solving optimization problems with separable structure by alternating “local solves” and “global consensus” updates. Often used when you can solve subproblems in parallel.

## 2. The problem

### Context and requirements (functional + non-functional)

- 📄 Uber tunes marketplace levers (e.g., incentives, promotions) weekly, per city-lever, subject to constraints that keep the marketplace healthy. (📄)
- 📄 The workflow includes:
  - feature processing,
  - ML training/serving to predict outcomes,
  - budget allocation optimization and evaluation. (📄)

Non-functional needs (🧠):

- **High concurrency**: thousands of small optimization jobs per city/week.
- **Fast iteration**: analysts need quick turnaround to test model/optimization changes.
- **Low migration cost**: existing Spark/Pandas codebase is large; rewriting everything is expensive.

### Previous architecture and why it broke

- 📄 The original pipeline was “pure Spark”.
- 📄 Spark is excellent for big data processing with its APIs, but not ideal for parallelizing “natural Python” (Pandas operations + arbitrary Python functions) without converting work into Spark-native expressions/UDF patterns. (📄)
- 📄 In their system, city optimization functions ran serially on the Spark driver because they weren’t expressed as Spark-parallel work. (📄)

### Why the new solution is necessary

- 📄 Alternatives they considered:
  - Pandas UDFs (limited + insufficient speedup),
  - launching one container per city (too much overhead / waste),
  - full migration to Ray (too expensive because of existing PySpark code). (📄)
- 📄 They needed a hybrid: keep Spark where it’s strong; add Ray where Spark is weak. (📄)

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Spark["Spark application (existing)"]
    SD["Spark driver\n(app master)"]
    SE["Spark executors\n(data preprocessing/postprocessing)"]
  end

  subgraph Ray["Ray cluster (external compute)"]
    RH["Ray head node\n(GCS + dashboard + driver RPC)"]
    RW1["Ray worker node\n(raylet + plasma)"]
    RW2["Ray worker node\n(raylet + plasma)"]
  end

  HDFS["HDFS (intermediate storage)\n(Parquet)"]

  SD <--> SE
  SD -->|"submit Python tasks\n(city/week optimization)"| RH
  RH --> RW1
  RH --> RW2

  SD -->|"write large datasets\nas Parquet"| HDFS
  RW1 -->|"read Parquet\nvia Ray Data"| HDFS
  RW2 -->|"read Parquet\nvia Ray Data"| HDFS
```

- 📄 Spark remains the “data plane” for big distributed preprocessing and postprocessing.
- 📄 Ray becomes an “external parallelism plane” for high-concurrency lightweight Python functions.
- 📄 HDFS becomes the bridge when data is too large to ship through the Spark driver. (📄)

## 4. How it works — step by step

### Running example (miniature “city-lever” budget allocation)

💭 Hypothetical simplification of the blog’s problem:

- 3 cities: `SF`, `NYC`, `LA`
- One weekly budget total \(B = 300\)
- Per city decision variable \(b_i\) (budget)
- Objective: maximize \(\sum_i f_i(b_i)\) subject to \(\sum_i b_i = B\) and \(b_i \ge 0\)

This is “separable objective + coupled constraint” — perfect for consensus-style ADMM.

### 4.1 Spark + Ray hybrid execution (blog architecture)

1. 📄 Spark driver runs most of the application orchestration and code.
2. 📄 Data preprocessing/postprocessing stays in Spark:
   - load from HDFS,
   - transform with Spark executors,
   - write outputs to HDFS.
3. 📄 When the driver hits a piece of logic that Spark can’t parallelize well (Pandas-heavy or arbitrary Python), it submits a batch of Ray tasks to an external Ray cluster.
4. 📄 Ray executes tasks in parallel and returns results to the Spark driver.
5. 📄 Driver summarizes Ray results and continues the Spark part of the pipeline.

### 4.2 Fast iteration: avoid rebuilding Docker images

- 📄 Uber observed building a new Docker image for each small code change took ~15–20 minutes.
- 📄 Their solution: keep a “base image with libraries” and ship changed application code via an object store at job launch, keeping launch time within ~2 minutes. (📄)

🧠 Pattern name:

- “thin image + remote code overlay” (common in ML platforms). It trades slightly more runtime indirection for huge iteration speed gains.

### 4.3 Large data transfer: HDFS as an intermediate layer

Problem (📄):

- Ray doesn’t consume Spark DataFrames directly.
- Sending large data directly Spark→Ray requires collecting to the driver and converting to Pandas, risking driver OOM and slow serialization. (📄)

Solution (📄):

1. Spark writes a large intermediate dataset to HDFS as Parquet.
2. Ray loads the data from HDFS (Ray Data) at higher bandwidth and without stressing the driver’s memory.

### 4.4 ADMM optimizer: what runs on Ray vs Spark

Uber’s division of labor (📄):

- **Ray**: solve the independent “city problems” in parallel (1–2 seconds each).
- **Spark**: aggregate results and update the global/cross-city variables and convergence checks.

```mermaid
sequenceDiagram
  participant SD as Spark driver
  participant SE as Spark executors
  participant RH as Ray head
  participant RW as Ray workers
  participant HDFS as HDFS

  SD->>SE: Preprocess data (Spark)
  SE-->>SD: Aggregated features

  alt large dataset
    SD->>HDFS: Write Parquet
    RW->>HDFS: Read Parquet (Ray Data)
  end

  loop ADMM iterations
    SD->>RH: Submit city/week tasks
    RH->>RW: Lease workers + run tasks
    RW-->>SD: City solutions x_i
    SD->>SE: Summarize + update global vars
    SE-->>SD: z, residuals, convergence stats
  end

  SD->>SE: Postprocess + write outputs
```

## 5. Deep dive — internals

### 5.1 Why Spark struggled with “high-concurrency lightweight Python”

- 📄 In Uber’s pipeline, each city optimization is a short (1–2s) Python function. Spark ran them serially on the driver because they weren’t expressed as Spark-distributed operations. (📄)
- 🧠 Spark’s sweet spot is data-parallel transformations over partitions with JVM/SQL optimizations. Arbitrary Python logic tends to become:
  - driver-side serial loops, or
  - UDF execution with significant overhead and constrained expressiveness.

Ray’s model fits better:

- 📄 Ray tasks run arbitrary Python functions asynchronously across a cluster. (📄)

### 5.2 Ray execution internals that matter for performance

#### Tasks, actors, and objects (Ray “Key Concepts”)

- 📄 Tasks: remote functions with resource requirements (CPU/GPU/custom). (📄)
- 📄 Actors: stateful workers; methods execute on the same worker process. (📄)
- 📄 Objects: task outputs and `ray.put()` values stored in a per-node shared-memory object store; referenced via `ObjectRef`. (📄)

#### Task lifecycle and worker leases

Ray’s internal scheduling steps (📄 from task lifecycle doc):

1. The submitter waits for `ObjectRef` arguments to become available.
2. It requests a **worker lease** from a selected raylet (locality-aware).
3. It `PushTask` RPCs the task spec to the leased worker for execution.
4. Dependencies may be pulled into the local object store before execution.

Why this matters for Uber’s workload (🧠):

- If tasks are only 1–2 seconds, overhead must be low.
- Ray’s lease-based scheduling avoids “container-per-city” overhead and supports rapid task dispatch.

#### Object store pressure and spilling

- 📄 When the Plasma object store is full, new object creation blocks. Ray extends capacity using **object spilling**: pinned objects spill to local disk or S3 and are restored on demand. (📄)

Operational implication for a “Spark driver ⇄ Ray cluster” architecture (🧠):

- You must monitor object store utilization and spill rates, because:
  - heavy spilling turns memory-speed object reads into disk/network reads,
  - which can erase the performance gains.

### 5.3 ADMM: intuition + a small worked iteration

📄 Uber chose ADMM because it “parallelizes well” and fits their constrained allocation structure. (📄)

🧠 Consensus ADMM in plain language:

- Each city solves “what budget would I like if I ignore global coupling?”
- A global step averages / projects those local budgets to satisfy cross-city constraints.
- Dual variables accumulate “who is violating consensus,” pulling local solutions toward feasibility over iterations. (📄 intuition matches Stanford ADMM slides)

Worked toy iteration (💭, consistent with consensus ADMM form):

Let each city have a simple quadratic preference \(f_i(b_i) = -\frac{1}{2}(b_i - a_i)^2\) (maximize), where \(a_i\) is its unconstrained desired budget.

- Preferences: \(a_{SF}=180\), \(a_{NYC}=140\), \(a_{LA}=60\) ⇒ sum is 380 but budget total is 300.

ADMM idea:

1. **Local solves (parallel on Ray)**: each city proposes \(b_i\) balancing “I want \(a_i\)” vs “I should match the global \(z\)”.
2. **Global update (on Spark)**: enforce \(\sum_i b_i = 300\) by projecting onto the simplex (or a closed-form if using consensus form).
3. **Dual update**: increase penalties for disagreement.

The key is not the exact algebra here; it’s the shape:

- the expensive local solve is embarrassingly parallel,
- the global step is cheap aggregation.

That matches Uber’s “city/week solves on Ray, aggregation on Spark” division. (📄)

### 5.4 Provisioning Ray on Kubernetes (KubeRay concepts)

- 📄 KubeRay uses a `RayCluster` CRD; the operator reconciles it into one **head pod** and one or more **worker pods** (“worker groups”). (📄 from KubeRay docs)
- 📄 `RayCluster.spec.headGroupSpec` and `workerGroupSpecs` define pod templates and replica counts; autoscaling can be configured via `minReplicas/maxReplicas`. (📄)

🧠 How this maps to Uber’s Michelangelo description:

- Uber describes dynamic provisioning based on job requirements, head node establishment, worker discovery/connection, automatic endpoint discovery for clients, and resource release after job completion. (📄)
- Those are the standard responsibilities of an “operator + CRD” pattern; KubeRay is the canonical open-source approach for Ray on Kubernetes.

## 6. Scaling & performance math

### 6.1 Why high-concurrency lightweight functions create a wall

📄 Uber’s city optimization functions take ~1–2 seconds each, but there are “thousands of cities” to run. (📄)

💭 If there are 3,000 city/week tasks and each takes 1.5s:

- Serial time \(\approx 3{,}000 \times 1.5s = 4{,}500s \approx 75\) minutes.
- With 300 concurrent Ray workers, ideal time \(\approx 4{,}500/300 = 15s\) (plus overhead).

Realistic time will be larger due to:

- scheduling overhead,
- stragglers,
- data movement.

But this explains why a ~40× win is plausible when moving from “serial on driver” to “parallel on Ray.” (📄 reports “about a 40-time improvement”.)

### 6.2 Data transfer cost model (driver OOM risk)

📄 Collecting Spark DataFrames to the driver and converting to Pandas can OOM when data is GB/TB. (📄)

💭 If you attempt to ship 200 GB through the driver:

- You need 200+ GB free memory (plus overhead for Python objects/serialization), which is unrealistic.

Writing Parquet to HDFS avoids this by:

- distributing the write,
- letting Ray workers read partitions in parallel.

## 7. Design decisions & alternatives

| Choice | Why it was chosen | Main tradeoff |
|---|---|---|
| Spark for data | 📄 Mature APIs + existing code | Python flexibility limited |
| Ray for Python parallelism | 📄 Natural Python tasks/actors; high concurrency | Need Ray ops + observability |
| Hybrid “Ray as external server” | 📄 Minimal migration cost | Spark driver becomes orchestration bottleneck if misused |
| HDFS as large-transfer bridge | 📄 Avoid driver OOM; faster bandwidth | Extra I/O step; consistency/versioning needed |

Alternatives (📄):

- Pandas UDF: limited improvement, doesn’t parallelize general Python code well.
- Container-per-city: too much launch overhead.
- Full rewrite to Ray: too expensive. (📄)

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention / mitigation |
|---|---|---|---|---|
| **Ray object store full** | Plasma usage metrics; spill rate spikes (📄) | Tasks block on object creation; latency balloons | Enable/scale spilling; increase object store memory; reduce object sizes | Design tasks to return compact results; avoid huge intermediate objects (🧠) |
| **Ray task failures / worker death** | Task failure counts; raylet heartbeat loss | Partial results; ADMM iteration fails | Retry tasks; re-submit iteration | Idempotent task design; checkpoint intermediate state if needed (🧠) |
| **Spark driver overload** | Driver CPU/memory; RPC queue | Bottleneck despite Ray scale | Move more aggregation to Spark executors; batch submissions | Keep driver logic light; avoid per-task sync waits (🧠) |
| **Data transfer regression (Spark→Ray)** | Transfer time metrics; HDFS read/write throughput | End-to-end pipeline slowdown | Use HDFS bridge (📄) | Partition Parquet well; co-locate compute/storage when possible (🧠) |
| **Cluster provisioning delays** | K8s events; operator reconcile lag | Increased TTJ (time-to-job) | Warm pools; reuse RayCluster | Use RayCluster vs RayJob for lower startup latency (📄 from KubeRay docs) |

## 9. Critical evaluation

- **Strengths**
  - 📄 The hybrid model is a pragmatic migration strategy: minimal code churn, maximum gain.
  - 🧠 Separating “data plane” (Spark) and “control/parallelism plane” (Ray) matches the actual strengths of each system.
- **Weaknesses / risks**
  - 🧠 Spark driver becomes a central orchestrator; if it blocks or OOMs, the system collapses.
  - 🧠 Two distributed systems means two sets of failure modes and observability stacks.
  - 🧠 Using HDFS as a bridge adds a “commit protocol” surface (versioning, cleanup, atomicity) that must be engineered carefully (not detailed in the blog).
- **Improvements / questions to ask**
  - 🧠 How do they manage Ray task backpressure from the Spark driver (rate limiting)?
  - 🧠 What is the SLA for provisioning Ray clusters vs using long-lived clusters?
  - 🧠 What are the cost controls (e.g., spilling to S3 vs local disk)?

## 10. Interview angle (Staff / Principal)

### How to present this in an interview

- Start with the shape of the workload: “many tiny Python functions + some big data processing.”
- Explain why Spark alone was a mismatch for the tiny functions (serial driver execution).
- Present the hybrid architecture and its key “production” add-ons:
  - fast iteration via code overlay,
  - HDFS bridge to avoid driver OOM,
  - KubeRay-style provisioning.
- Close with tradeoffs and operational plan (metrics, backpressure, failure semantics).

### Follow-up questions with model answers

- **Q: Why not just use Ray for everything?**  
  **A:** 📄 Their codebase already has significant PySpark logic; migrating all of it is costly. Spark remains strong for large-scale data processing, so hybridizing gives most of the benefit with low migration cost.

- **Q: Where do Ray’s performance gains come from here?**  
  **A:** 📄 Tasks run in parallel across many workers; Spark driver no longer runs city optimizations serially. 🧠 The per-task overhead is low enough to handle 1–2s tasks at scale.

- **Q: What’s the biggest risk of Spark→Ray data transfer?**  
  **A:** 📄 Collecting large DataFrames to the driver and converting to Pandas risks OOM and is slow. Their solution is writing Parquet to HDFS and letting Ray load it.

### Common mistakes

- Moving large data through the driver “because it’s simplest.”
- Treating Ray as a black box and not monitoring object store pressure/spilling.
- Forgetting to design idempotent tasks and clear retry semantics for iterative algorithms.

## 11. Key insights & reusable patterns

- **Hybrid distributed systems can be the lowest-risk path**: keep the incumbent system for what it’s good at; add a specialized system for the missing capability.
- **Parallelize the right loop**: ADMM and other decomposable algorithms are “framework-friendly” because they have natural parallel subproblems.
- **Use an intermediate storage layer** when direct transfer creates a driver bottleneck.

## 12. Common misconceptions

- **“Ray is only for ML training.”**  
  📄 Ray is a general Python compute engine; Uber uses it for optimization as well.

- **“If tasks are small, overhead dominates and distributed execution won’t help.”**  
  📄 Uber’s result (≈40×) suggests overhead was not the limiting factor; serial execution was.

## 13. Revision cheat sheet

- Spark: great for data processing with Spark APIs; poor for arbitrary Python parallelism without rewriting.
- Ray: tasks/actors/objects; scheduling via worker leases; object store + spilling.
- Uber hybrid: Spark driver orchestrates; Spark executors do data; Ray handles thousands of tiny city/week tasks.
- Data bridge: write Parquet to HDFS; Ray reads from HDFS to avoid driver OOM.
- ADMM: parallel local solves + cheap global update.

## 14. Self-test questions

1) Why did Spark end up running city optimizations serially on the driver?  
<details><summary>Answer</summary>
Because those optimizations were “natural Python” functions / Pandas-heavy code that weren’t expressed as Spark-distributed operations. Spark can’t parallelize arbitrary Python without using its APIs/UDF patterns, so the driver looped over cities in series.
</details>

2) What is the Ray “worker lease” and why does it matter for 1–2 second tasks?  
<details><summary>Answer</summary>
Ray obtains an idle worker from a raylet via a “worker lease” request, then pushes the task spec to that worker. This scheduling path is designed for rapid task dispatch; low overhead is crucial when task durations are only seconds.
</details>

3) Why is “write Parquet to HDFS, then Ray reads it” better than “send DataFrame to Ray”?  
<details><summary>Answer</summary>
Sending large data directly would require collecting partitions to the Spark driver and converting to Pandas, which is slow and can OOM. Writing Parquet distributes the write and lets Ray read in parallel without stressing driver memory.
</details>

## References

- 📄 Uber Engineering: [How Uber Uses Ray® to Optimize the Rides Business](https://www.uber.com/us/en/blog/how-uber-uses-ray-to-optimize-the-rides-business/)
- 📄 Ray docs: [Key Concepts](https://docs.ray.io/en/latest/ray-core/key-concepts.html)
- 📄 Ray docs: [Task lifecycle (internals)](https://docs.ray.io/en/master/core/internals/task-lifecycle.html)
- 📄 Ray docs: [Object spilling](https://docs.ray.io/en/latest/ray-core/internals/object-spilling.html)
- 📄 Ray docs: [KubeRay RayCluster configuration](https://docs.ray.io/en/master/kuberay/user-guides/config.html)
- 📄 Ray docs: [KubeRay CRD API reference](https://docs.ray.io/en/latest/cluster/kubernetes/references/api.html)
- 📄 Stanford EE364b: [ADMM slides](https://web.stanford.edu/class/ee364b/lectures/admm_slides.pdf)

