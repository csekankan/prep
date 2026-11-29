# Zomato Scalable Machine Learning Runtime — Explained

> **Source:** [The elements of scalable machine learning](https://www.zomato.com/blog/elements-of-scalable-machine-learning/) · Ram Singla, Zomato · August 18, 2021  
> **Related sources used:**  
> - MLflow: [MLflow Models (standard format, flavors)](https://mlflow.org/docs/latest/model), [MLflow Model Registry](https://mlflow.org/docs/latest/ml/model-registry/)  
> - Feature stores: [Feast production deployment topologies](https://docs.feast.dev/how-to-guides/production-deployment-topologies), [Redis feature store use case](https://redis.io/docs/latest/develop/use-cases/feature-store/), [Feature store primer (offline vs online, point-in-time)](https://kube-dojo.github.io/platform/toolkits/data-ai-platforms/ml-platforms/module-9.3-feature-stores/), [Managed geo-distributed feature store paper (data leakage / retrieval semantics)](https://arxiv.org/html/2305.20077)  
> - Streaming compute referenced by the post: [Apache Flink architecture (tasks, operator chains)](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/flink-architecture/)  
> **Access notes:** Fully accessible via the source URL above.  
> **Reading time:** ~60 min · **Level:** Beginner → Advanced

## TL;DR (5 bullets max)

- **📄 From the source:** Zomato frames “scalable ML” as an **ML runtime** made of four building blocks: **feature compute engine, feature store, model store, and model serving API gateway**.
- **📄 From the source:** Their feature platform distinguishes **real-time features** (Kafka → Flink → Redis) from **batch features** (Spark → “offline” store in DynamoDB, with hot features cached in Redis).
- **📄 From the source:** They standardize production models through **MLflow** to decouple tools from the underlying ML library, and they serve mostly **CPU-tuned** models on **Kubernetes**, using **spot instances** for cost.
- **🧠 Engineering knowledge:** The hard production problems are **point-in-time correctness**, **online/offline skew**, **feature freshness vs latency**, and **safe rollout** of model + feature changes without breaking clients.
- **🧠 Engineering knowledge:** The ML API Gateway acting as a **DAG workflow engine** is an explicit pattern for **decoupling clients from feature/model coupling**, at the cost of making the gateway a critical reliability and latency component.

## 1. Prerequisites — concepts you need first

- **Feature**
  - **🧠 Engineering knowledge:** A feature is an input signal (e.g., “restaurant’s average prep time at 7–8pm”) used by a model. Features are computed from raw data (events, tables, logs).

- **Online vs offline feature store**
  - **🧠 Engineering knowledge:** A **feature store** is a system for computing, storing, and serving features consistently for both **training** and **inference**.
  - **📄 From the source:** Zomato uses Redis for an “online feature store” and DynamoDB for an “offline feature store,” with hot features cached in Redis.
  - **🧠 Engineering knowledge:** Commonly, “offline store” means a lake/warehouse with **feature history** and point-in-time joins; “online store” means a low-latency KV store with **latest values**. The core correctness challenge is retrieving the feature value as-of the prediction time (avoid data leakage).

- **Streaming vs batch computation**
  - **🧠 Engineering knowledge:** Streaming computes feature updates continuously (low latency). Batch computes periodically (high throughput, higher latency).
  - **📄 From the source:** Zomato uses Kafka + Flink for real-time features and Spark for batch features.

- **Model registry**
  - **📄 From the source:** Zomato uses MLflow to convert models to a standard format and manage them in a registry.
  - **🧠 Engineering knowledge (MLflow):** MLflow packages a model as a directory with an `MLmodel` manifest describing “flavors,” including a generic `python_function` interface, enabling downstream tools to load models uniformly.

- **Kubernetes + spot instances**
  - **📄 From the source:** Zomato orchestrates deployment on Kubernetes and uses spot instances to reduce cost.
  - **🧠 Engineering knowledge:** Spot/preemptible nodes can be reclaimed; production serving must handle eviction via replication, disruption budgets, autoscaling, and graceful termination.

## 2. The problem

- **📄 From the source: context**
  - You have data pipelines producing events “24×7,” features engineered, and a trained model, but productionization is “distant, broken and hard.”
  - The “ML Runtime” becomes an “overweight beast” as you deploy more model servers.

- **📄 From the source: requirements**
  - **Fast**: predict in “a fraction of a second” to personalize product experiences.
  - **Scalable**: multiple models, many clients, high feature retrieval QPS.
  - **High cadence**: faster iteration and deployment so teams can experiment more.

- **🧠 Engineering knowledge: what actually makes ML “hard to scale”**
  - **Feature plumbing dominates**: a model often needs tens to hundreds of features; building and operating that retrieval path is the real system.
  - **Correctness is temporal**: training needs historical features as-of the training label time; inference needs the freshest feature values that existed at request time.
  - **Coupling is toxic**: clients shouldn’t break when you add/remove/rename features or roll a model version.
  - **Operations are unique**: drift, data quality, and silent failures can degrade business metrics without throwing errors.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Sources["Sources"]
    APP["App events"] --> EG["Events gateway"]
    OLTP["Operational DBs"] --> ETL["ETL / CDC"]
  end

  subgraph RT["Real-time feature path"]
    EG --> K["Kafka (event streams)"]
    K --> F["Flink (stream processing)"]
    F --> OFS["Online Feature Store (Redis Cluster)"]
  end

  subgraph BT["Batch feature path"]
    DL["Data lake"] --> S["Spark (batch compute)"]
    S --> OFFS["Offline Feature Store (DynamoDB)"]
    OFFS --> RC["Redis cache for hot features"]
  end

  subgraph Train["Training + registry"]
    DL --> FG["Feature generation, point-in-time joins"]
    FG --> TR["Model training"]
    TR --> MS["Model Store (MLflow registry)"]
  end

  subgraph Serve["Serving runtime"]
    Client["Product service client"] --> GW["ML API Gateway (DAG workflow engine)"]
    GW --> OFS
    GW --> RC
    GW --> MP["Model Server pods (Kubernetes)"]
    MP --> GW
    GW --> Client
    MS --> CD["CI/CD deploy models"]
    CD --> MP
  end
```

**📄 From the source:** Zomato’s ML runtime is built around (1) **feature computation** (Flink/Spark), (2) a **feature store** (Redis + DynamoDB), (3) a **model store** (MLflow), and (4) a **serving gateway** (Go) that fetches features and runs a **DAG** defined by a “model plan,” so clients can stay stable across model changes.

## 4. How it works — step by step

### Running example: predicting food preparation time (FPT) for an order

The post explicitly lists “Predicting food preparation time (FPT)” as a real-time model.

We’ll trace one order:

- Order `o_9012` at `2026-11-29T18:47:12Z`
- Restaurant `r_77`
- User `u_42`
- Cart has 3 items

**💭 Assumption / hypothetical:** The FPT model uses features like:
- Real-time: restaurant backlog, live kitchen load proxy, recent order throughput, delivery partner density.
- Batch: restaurant historical prep-time distribution, cuisine, time-of-day seasonality.

### 4.1 Feature compute and storage

1. **Events land in Kafka**
   - **📄 From the source:** App events are published on Kafka.

2. **Flink computes real-time features**
   - **📄 From the source:** Kafka streams are processed by Flink and stored in Redis Cluster (online store).
   - **🧠 Engineering knowledge:** Typical computations include counters, moving averages, last-N aggregates, and windowed rates keyed by entity (restaurant/user/zone).

3. **Spark computes batch features**
   - **📄 From the source:** Batch features are computed using Spark and stored in DynamoDB; hot features are cached in Redis.
   - **🧠 Engineering knowledge:** Batch jobs typically run on a cadence (hourly/daily), producing features that change slowly.

### 4.2 Training, registration, and deployment

4. **Training dataset creation (offline)**
   - **🧠 Engineering knowledge:** To train FPT, you construct rows like:
     - **observation time**: “when we would have predicted FPT”
     - **label**: actual prep time after the fact
     - **features as-of observation time** (point-in-time correctness)
   - **💭 Assumption / hypothetical:** Zomato uses their data lake as the truth source for historical features and labels, even if DynamoDB holds the latest batch feature values for serving.

5. **Register model in MLflow**
   - **📄 From the source:** Zomato converts models into a standard format via MLflow and uses its registry.
   - **🧠 Engineering knowledge (MLflow):** MLflow logs an `MLmodel` manifest and artifacts; the registry provides versioning and metadata for promotion.

6. **Deploy model on Kubernetes**
   - **📄 From the source:** Deployment is orchestrated with Kubernetes; most models run on CPU; spot instances are used for cost.
   - **🧠 Engineering knowledge:** You typically deploy a model as a stateless service (HTTP/gRPC) with autoscaling and safe rollout (canary/blue-green).

### 4.3 Online inference request path (client stays stable)

7. **Client calls the ML API Gateway**
   - **📄 From the source:** Gateway exists so predictions happen via remote APIs and clients remain agnostic to model-feature coupling.

**💭 Example request (illustrative JSON):**

```json
{
  "model_name": "fpt_predictor",
  "entity": {
    "order_id": "o_9012",
    "restaurant_id": "r_77",
    "user_id": "u_42"
  },
  "request_ts_ms": 1795968432000
}
```

8. **Gateway executes a “model plan” DAG**
   - **📄 From the source:** Gateway is a workflow engine executing a directed acyclic graph; it natively fetches features from the feature store “as specified in the model plan.”
   - **🧠 Engineering knowledge:** A typical DAG might include:
     - validate request
     - fetch real-time features from Redis
     - fetch batch/hot features from cache
     - feature transforms (bucketing, normalization)
     - model invocation
     - post-processing (clipping, confidence, fallback)

9. **Gateway calls the model server and returns the prediction**
   - **🧠 Engineering knowledge:** Latency budget is usually dominated by feature fetch + network hops, so batching and collocating features by entity key can matter.

### Sequence diagram (inference path)

```mermaid
sequenceDiagram
  autonumber
  participant S as Product service
  participant G as ML API Gateway
  participant R as Redis "online feature store"
  participant C as Redis "hot cache"
  participant M as Model Server

  S->>G: Predict(FPT, entity keys, request_ts)
  G->>G: Load model plan, build feature fetch DAG
  G->>R: HMGET features for restaurant_id, user_id
  R-->>G: Real-time feature vector
  G->>C: Get hot batch features for restaurant_id
  C-->>G: Batch feature vector (cached)
  G->>G: Transform, validate, fill defaults
  G->>M: Invoke model (features)
  M-->>G: Predicted FPT seconds
  G-->>S: Response (FPT, metadata)
```

## 5. Deep dive — internals

### 5.1 Feature compute engine: why “Flink vs Spark” is really “latency vs cost”

- **📄 From the source:** Real-time features: Kafka → Flink → Redis. Batch features: Spark → DynamoDB (+ Redis cache).

**🧠 Engineering knowledge: typical operator design for real-time features**
- Key by entity (e.g., `restaurant_id`), then maintain **keyed state** like:
  - last seen timestamp
  - rolling counts for last 5/15 minutes
  - exponential moving average of prep times
- Emit updates to Redis either:
  - on every event (higher write QPS, freshest), or
  - periodically (lower cost, slightly staler)

**🧠 Engineering knowledge: the key technical constraint**
- If your model needs features updated within seconds, batch won’t work.
- If your feature is stable (e.g., “restaurant cuisine”), streaming is wasteful.

### 5.2 Feature store: online/offline split and the “point-in-time” trap

**📄 From the source:** Zomato uses Redis Cluster for online features and DynamoDB for offline features (with hot caching in Redis).

**🧠 Engineering knowledge: online store data model**
- Online store serves “latest value per entity” with very low latency.
- Redis patterns:
  - Store all features for an entity in a Redis hash so the gateway can fetch them in one request-pipeline.
  - Use TTL to avoid unbounded growth and to represent staleness.

**🧠 Engineering knowledge: offline store requirements**
- For training, you must answer: “what were the feature values at time \(t\)?”
- That requires **history** (feature snapshots over time), and **point-in-time joins** to prevent leakage.

**💭 Assumption / hypothetical (and why it matters):**
- If DynamoDB contains only the latest value for a batch feature, it cannot by itself support point-in-time training without leakage.
- A robust design usually keeps feature history in a lake/warehouse and materializes fresh “latest values” into Redis/DynamoDB for serving.

### 5.3 Model store: why “standard format” enables platform velocity

- **📄 From the source:** Zomato converts models to a standard format via MLflow to decouple tools from model libraries.

**🧠 Engineering knowledge (MLflow models):**
- An MLflow Model is a directory with an `MLmodel` YAML describing flavors (e.g., `sklearn`, `pytorch`, `python_function`).
- Downstream tooling can uniformly load and serve via the `python_function` (pyfunc) interface even when training frameworks differ.

**🧠 Engineering knowledge (Model Registry):**
- Registry adds versioning and metadata so deployment can target:
  - a specific immutable version (`models:/name/7`)
  - or a mutable alias like `@champion` (pattern; supported by MLflow)

### 5.4 Serving architecture: model server vs gateway and why Zomato adds a DAG engine

**📄 From the source:** Zomato noticed “model features are tightly coupled with the production model” and built an ML API Gateway in Go to remove coupling at the client side.

**🧠 Engineering knowledge: why clients must not embed feature logic**
- If the client constructs feature vectors, any feature addition/rename is a breaking change.
- If features are fetched server-side by a model plan, you can:
  - change features without changing clients
  - add A/B experiments without mobile/app releases

**🧠 Engineering knowledge: the gateway becomes your “serving control plane”**
- It should own:
  - schema validation
  - feature retrieval + defaulting
  - routing (model version, canary)
  - fallbacks (stale features, partial failures)
  - observability (per-feature fetch latency, missing-rate)

**📄 From the source:** Zomato reports the system reduced “time to deploy a model to production to less than 24 hours.”

### 5.5 Cost mechanics: CPU inference + spot instances

- **📄 From the source:** Most models are tuned for CPU inference; spot instances reduce cost.

**🧠 Engineering knowledge: implications**
- You must size for preemption:
  - keep enough replicas across nodes
  - avoid single-zone dependence
  - use graceful shutdown so in-flight requests are drained
- Autoscaling must consider:
  - request QPS
  - p95 latency
  - CPU saturation

## 6. Scaling & performance math

### 6.1 Feature store load test: convert “18M requests/min” into serving realities

**📄 From the source:** Zomato load-tested their Feature Store to “around **18 million requests per minute**” and achieved a “3× improvement” vs the previous year.

Convert to requests/sec:
\[
\frac{18,000,000}{60} = 300,000\ \text{requests/sec}
\]

**🧠 Engineering knowledge: why this number is tricky**
- A “request” might be:
  - one entity fetch returning 50–200 features, or
  - a smaller partial fetch.
- The true bottleneck is often **bytes/sec** and **pipelining efficiency**, not QPS alone.

### 6.2 Back-of-envelope Redis sizing (explicitly hypothetical)

**💭 Assumption / hypothetical:** Each feature-store request is an HMGET-like operation returning 100 features, average 16 bytes/value + overhead, say **4 KB** response payload.

- Data egress at 300k RPS:
  \[
  300{,}000 \times 4\text{ KB} \approx 1.2\ \text{GB/s}
  \]

This suggests:
- you need many Redis shards/replicas and high network bandwidth,
- and you must optimize payload sizes and client pipelining.

### 6.3 What changes at 10× and 100×

- **10×**
  - Gateway becomes a hotspot: you need horizontal scaling and careful tail-latency controls (timeouts, hedging, circuit breakers).
  - Feature store needs better locality: collocate “entity features” to minimize multi-shard fanout.

- **100×**
  - You likely need tiering:
    - per-model feature caches
    - edge caching for extremely hot entities (with careful staleness controls)
  - You need stronger correctness automation: data quality checks, drift detectors, and feature lineage (otherwise failures are silent but huge).

## 7. Design decisions & alternatives

### 7.1 Gateway-centric serving vs client-centric serving

| Choice | Pros | Cons |
|---|---|---|
| **Gateway executes model plan DAG** (Zomato) | Decouples clients, centralizes feature logic, enables experimentation | Gateway is mission-critical for latency and reliability; requires strict SLOs and capacity planning |
| **Client builds feature vector** | Fewer backend hops; simpler backend | Tight coupling, slower iteration, hard to experiment safely |

### 7.2 Redis vs DynamoDB for online feature serving

| Store | Strengths | Weaknesses |
|---|---|---|
| Redis | Extremely low latency, flexible TTL, good for “latest feature vector” patterns | Memory cost, operational tuning, replication/failover complexity |
| DynamoDB | Fully managed, predictable scaling | Higher latency than Redis in many deployments, different access patterns, TTL semantics less “serving-centric” |

**📄 From the source:** Zomato uses Redis for online and DynamoDB for offline (plus Redis cache).

### 7.3 Build vs adopt a feature store product

**🧠 Engineering knowledge:** Alternatives include:
- Feast (open source)
- Managed feature stores (vendor products)

Tradeoff is speed-to-market vs customization vs operational burden.

## 8. Failure scenarios & operations

### 8.1 Failure table (serving + feature platform)

| Failure | Detection | Impact | Recovery | Prevention / mitigation |
|---|---|---|---|---|
| Redis shard failure | Redis cluster alerts, error rates | Feature fetch failures, latency spikes | Failover to replica, retry with jitter | Multi-AZ, client timeouts, circuit breakers, shard rebalancing |
| Kafka lag / Flink job slowdown | Consumer lag, Flink backpressure metrics | Real-time features become stale | Catch up, scale Flink, replay | SLOs on feature freshness, autoscaling, partitioning |
| Gateway partial dependency outage | Elevated p95 latency, error budget burn | Model timeouts, degraded UX | Fallback to cached/default features | Bulkheads, per-dependency timeouts, “serve stale” modes |
| Spot instance eviction | Node termination notice | Replica loss, potential brownout | Reschedule pods | PDBs, overprovisioning buffer, multi-zone, graceful drain |
| Online/offline skew | Training-serving metric drift | Bad predictions, business regression | Roll back model, retrain with corrected data | Point-in-time validation, feature parity tests, canary evaluation |
| Model artifact mismatch | Deployment errors, bad outputs | Incorrect predictions | Roll back to previous model | Immutable versioning, signature checks, automated integration tests |

### 8.2 Observability that makes this operable

**🧠 Engineering knowledge:**
- **Gateway**: p50/p95/p99 latency, dependency breakdown, missing-feature rate, fallback rate, per-model QPS.
- **Feature store**: hot-key rate, shard CPU/memory, cache hit rate, tail latency, replication lag.
- **Streaming compute**: Kafka consumer lag, Flink backpressure, checkpoint duration (if stateful).
- **Model quality**: online metrics (calibration, error proxies), drift, data quality checks.

## 9. Critical evaluation

### Strengths

- **📄 + 🧠:** The decomposition into feature compute/store + model store + gateway is the right “platform abstraction” for scaling beyond a few models.
- **📄:** Standardizing models via MLflow is a direct enabler of tooling reuse across frameworks.
- **📄:** Gateway-based serving reduces client coupling, enabling rapid iteration (Zomato reports <24h to prod).

### Weaknesses / hidden assumptions

- **“Offline store” naming risk**
  - **📄 From the source:** DynamoDB is described as the offline feature store.
  - **🧠 Engineering knowledge:** If it doesn’t store full history, you still need a true offline history store for point-in-time training; otherwise leakage is easy.

- **Gateway as a single blast radius**
  - Without strict SLOs and isolation, a gateway incident can degrade all model-powered experiences at once.

- **Spot instance reliability**
  - Cost savings are real, but the serving layer must be explicitly designed for churn.

### Improvements (general, not Zomato-specific)

- **🧠 Engineering knowledge:**
  - Add explicit “feature freshness contracts” (max staleness per feature).
  - Add offline/online parity checks and automated backtests in CI/CD.
  - Consider per-model caching and multi-region feature serving for resilience.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start from the real constraint: **low-latency predictions at scale** across many models.
- Define the platform interfaces:
  - feature definitions
  - training dataset builder (point-in-time)
  - model registry + promotion
  - serving gateway contract
- Call out the hardest boundary: **training-serving consistency** and “no breaking clients.”

### Follow-up questions with model answers

- **Q: Why do you need both an online and offline feature store?**  
  **A:** Inference needs millisecond reads of the latest values. Training needs historical values as-of time \(t\) (point-in-time joins). One store can’t optimize for both without causing either latency issues or data leakage.

- **Q: What does a gateway buy you vs calling model servers directly?**  
  **A:** The gateway centralizes feature retrieval, transformation, routing, and fallback logic. It decouples clients from feature/model changes and makes experimentation possible without client releases.

- **Q: What are the top failure modes in feature-driven systems?**  
  **A:** Stale features, missing features, online/offline skew, and silent data quality regressions. They often don’t look like “errors” but like degraded business metrics.

### Common mistakes

- Treating “feature store QPS” as the only scaling metric and ignoring bytes/sec, hot keys, and tail latency.
- Not defining point-in-time retrieval semantics, leading to leakage and inflated offline metrics.
- Rolling out model changes without canary evaluation and rollback strategy.

## 11. Key insights & reusable patterns

- **Split compute from serving**: streaming/batch compute produces features; a separate online store serves them fast.
- **Standardize model packaging** (MLflow-like) so tooling scales with number of models.
- **Use a gateway** when you need fast iteration without breaking clients.
- **Correctness is temporal**: point-in-time retrieval is the difference between a demo and a real system.

## 12. Common misconceptions

- “If I have a feature store, I automatically avoid leakage.”  
  **🧠 Engineering knowledge:** Leakage is avoided only if retrieval enforces “as-of time” semantics for training data.

- “Serving is just deploying a model.”  
  Serving is mostly feature retrieval, validation, routing, and fallback logic.

## 13. Revision cheat sheet

- **Runtime components (Zomato framing)**: feature compute engine, feature store, model store, model serving API gateway.
- **Online store**: low latency, latest values, TTLs, hot-key management.
- **Offline store**: feature history, point-in-time joins, replayability.
- **Registry**: versioning, metadata, promotions, reproducibility.
- **Gateway**: DAG execution, feature fetch, transforms, routing, observability.

## 14. Self-test questions

Q1: Why is “point-in-time correctness” required for training datasets?
<details><summary>Answer</summary>
Because training must use feature values that existed at the time the prediction would have been made. Using “future” feature values leaks information and inflates offline metrics, causing production regressions.
</details>

Q2: What is the primary reason to introduce an ML API Gateway that executes a DAG?
<details><summary>Answer</summary>
To decouple clients from feature/model coupling by centralizing feature retrieval and transformation logic server-side, so model iterations don’t require client changes.
</details>

Q3: Why can spot instances be dangerous for model serving, and how do you mitigate it?
<details><summary>Answer</summary>
Spot instances can be reclaimed, reducing capacity suddenly. Mitigate with replication, disruption budgets, graceful draining, autoscaling buffers, and multi-zone placement.
</details>

## References

- Zomato: [The elements of scalable machine learning](https://www.zomato.com/blog/elements-of-scalable-machine-learning/)
- MLflow:
  - [MLflow Models](https://mlflow.org/docs/latest/model)
  - [MLflow Model Registry](https://mlflow.org/docs/latest/ml/model-registry/)
- Feature stores:
  - [Feature store primer (offline vs online, point-in-time)](https://kube-dojo.github.io/platform/toolkits/data-ai-platforms/ml-platforms/module-9.3-feature-stores/)
  - [Feast production deployment topologies](https://docs.feast.dev/how-to-guides/production-deployment-topologies)
  - [Redis feature store use case](https://redis.io/docs/latest/develop/use-cases/feature-store/)
  - [Managed geo-distributed feature store paper](https://arxiv.org/html/2305.20077)
- Flink (referenced by the source for real-time features):
  - [Flink architecture (tasks and operator chains)](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/flink-architecture/)
