# Evolution of Catwalk: Model serving platform at Grab — Explained

> **Source:** [Evolution of Catwalk: Model serving platform at Grab](https://engineering.grab.com/catwalk-evolution) · Grab Engineering · Oct 1, 2024  
> **Related sources used:**  
> - Kubernetes controller pattern: [Controllers](https://kubernetes.io/docs/concepts/architecture/controller/)  
> - Kubebuilder operator reconciliation + watches: [Good practices](https://kubebuilder.io/reference/good-practices), [Watching resources](https://kubebuilder.io/reference/watching-resources.html)  
> - KServe (serving platform CRDs, autoscaling, canaries): [Control plane](https://kserve.github.io/website/docs/concepts/architecture/control-plane), [HPA autoscaler](https://kserve.github.io/website/docs/next/model-serving/predictive-inference/autoscaling/hpa-autoscaler), [Canary rollout example](https://kserve.github.io/website/docs/model-serving/predictive-inference/rollout-strategies/canary-example)  
> - Triton Inference Server internals (as an alternative model server): [Architecture](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/user_guide/architecture.html), [Dynamic batcher](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/user_guide/batcher.html)  
> **Access notes:** Source page was fully accessible.  
> **Reading time:** ~65 min · **Level:** Beginner → Advanced

## TL;DR (5 bullets max)

- **📄 From the source:** Grab evolved Catwalk from ad-hoc deployments → a managed TensorFlow Serving platform → self-served “model serving applications” → **CRD/operator-driven deployments** (replacing Helm) → a high-code **Catwalk Orchestrator** with bundled deployments.  
- **📄 From the source:** The big unlock was moving from “platform admin deploys models” to “data scientists self-serve via CI/CD,” growing from **8 models to ~300**, and later to **~1,400 models** behind ~200 orchestrators.  
- **📄 From the source:** Replacing Helm with Kubernetes **CRDs** enabled **smart defaults, blue/green, capacity management, advanced scaling, and grouped application sets** via a controller state machine.  
- **🧠 Engineering knowledge:** This is a classic platform story: shift left on ownership, but add guardrails (validation, defaults, load testing) to prevent self-serve from turning into self-inflicted outages.  
- **🧠 Engineering knowledge:** CRDs/operators work because reconciliation is **level-based and idempotent**; once you have that control plane, traffic shifting and safe rollouts become programmable.

## 1. Prerequisites — concepts you need first

- **Model serving**
  - **🧠 Engineering knowledge:** Turning a trained model artifact into an online service with an inference API (HTTP/gRPC), scaling, observability, and safe rollouts.

- **Kubernetes basics**
  - **🧠 Engineering knowledge:** Deployments, Services, Ingress/Gateway, ConfigMaps/Secrets, autoscaling (HPA), and how controllers reconcile desired state.

- **Helm vs operator (CRD + controller)**
  - **🧠 Engineering knowledge:** Helm renders templates into Kubernetes objects (a “push” deploy). An operator extends Kubernetes with a CRD and runs a controller that continuously reconciles a desired spec into resources (a “control loop”).

- **Reconciliation loop**
  - **📄 From the source (K8s/Kubebuilder docs):** Controllers watch resources and reconcile `spec` (desired state) toward `status` (actual state); reconciliation should be idempotent and level-based.

- **Blue/green and canary deployments**
  - **🧠 Engineering knowledge:** Run two versions side-by-side and shift traffic gradually (canary) or switch all at once after readiness gates (blue/green).

## 2. The problem

### Phase 0: ad-hoc model serving breaks at scale

**📄 From the source:** Before Catwalk, teams served models by:
- custom online solutions,
- relying on backend teams to deploy models,
- embedding ML logic in Go services.

**📄 From the source:** This caused:
- operational overhead and outages (DS teams lacked ops expertise),
- resource wastage (example: ~1% utilization),
- friction between DS and backend teams (release cycles, ownership),
- duplicated effort (reinventing the wheel).

**🧠 Engineering knowledge:** This is the typical “platformization trigger”:
- ML models are *products* (SLOs, on-call, scaling),
- but model authors often aren’t staffed for ops,
- and backend teams don’t want to own model runtime complexity.

## 3. The solution at a glance

```mermaid
flowchart TD
  DS["Data scientist / ML engineer"] --> CI["CI/CD pipeline"]
  CI --> API["Catwalk control plane"]

  API -->|Phase 1| TFS["Managed TensorFlow Serving"]
  API -->|Phase 2| APP["Model serving application (proxy + transformer + model)"]
  API -->|Phase 3| CRD["Kubernetes CRD: ModelServing"]
  CRD --> CTRL["Controller (reconcile loop)"]
  CTRL --> K8S["Kubernetes resources (Deployments/Services/HPA)"]

  APP --> FEAT["Amphawa (feature fetching)"]
  APP --> MS["Model server (TF/ONNX/PyTorch, etc.)"]
```

**📄 From the source:** Catwalk’s evolution is explicitly broken into phases, with Phase 3 introducing a **deployment state machine** driven by a CRD controller.

## 4. How it works — step by step

### Running example: fraud score model with online feature fetch

We’ll trace one example:

- A service needs `POST /score` returning a fraud probability.
- The model expects features not present in the request (user risk signals), fetched online.
- Requirements:
  - low latency (online decision),
  - safe rollout,
  - easy updates by DS without platform admin bottlenecks.

### 4.1 Phase 1: managed TensorFlow Serving (no-code, admin-operated)

**📄 From the source:** DS submits a model to an engineering admin, who deploys a TFS endpoint on EKS via Helm.

**📄 From the source:** It didn’t scale due to:
- hard codebase maintenance for many TFS versions,
- admin bottleneck,
- only TensorFlow supported.

**🧠 Engineering knowledge:** “No-code” is attractive early, but:
- every special case becomes a platform ticket,
- and TF-only excludes many practical models (tree models, PyTorch).

### 4.2 Phase 2: “model serving applications” (low-code self-serve)

**📄 From the source:** They moved from deploying models to deploying self-contained serving applications:
- multiple frameworks (ONNX, PyTorch, TF),
- DS self-serve via CI/CD,
- new components:
  - **Catwalk proxy** (managed reverse proxy to serving types),
  - **Catwalk transformer** (low-code IO transform),
  - **Amphawa** (feature fetching component).

#### Request flow (inference path)

```mermaid
sequenceDiagram
  autonumber
  participant C as Client service
  participant P as Catwalk proxy
  participant T as Transformer
  participant A as Amphawa (feature fetch)
  participant M as Model server

  C->>P: "POST /score" (raw request)
  P->>T: transform input (schema mapping)
  T->>A: fetch online features
  A-->>T: feature vector
  T->>M: inference request (tensor payload)
  M-->>T: prediction
  T-->>P: transform output
  P-->>C: response
```

**📄 From the source:** This drove adoption from **8 → 300 models** within a year, but introduced new deployment complexity (Helm chart sprawl) and “process-level mistakes” (bad model pushes, too few replicas, insufficient resources).

### 4.3 Phase 3: replace Helm with CRDs (operator-driven control plane)

**📄 From the source:** Catwalk replaced Helm charts with Kubernetes **CRDs** and a controller, enabling:
- smart defaults,
- blue-green deployments,
- capacity management,
- advanced scaling,
- application set groupings.

**📄 From the source:** They provide an example `ModelServing` CRD manifest with `spec.hpa`, `modelMeta`, `proxyLayer`, `servingLayer`.

#### Why CRDs help (internals)

**📄 From the source (Kubebuilder/K8s docs):** Controllers reconcile desired state; reconciliation should be idempotent and level-based.

**🧠 Engineering knowledge:** This maps perfectly to model serving, because a “deployment” is a desired state:
- “serve model X with config Y, min/max replicas Z, route traffic safely.”

The controller can:
- validate invariants,
- create/update Deployments/Services/HPAs,
- manage rollouts (blue/green, canaries),
- and set `status` conditions for “Ready”.

#### Catwalk’s deployment state machine (from the source)

**📄 From the source:** The controller cycles through:

1. Validate new CRD specs and enforce platform constraints.
2. Clean up previous non-ready deployment resources.
3. Create resources for new deployment and ensure readiness.
4. Switch traffic old → new.
5. Clean up old resources.

**🧠 Engineering knowledge:** This is basically “GitOps + progressive delivery,” but embedded into a custom operator.

### 4.4 Phase 4: high-code orchestrations + bundled deployments

**📄 From the source:** Clients wanted custom orchestrations (between models, shadowing, archiving), so they introduced:
- **Catwalk Orchestrator** (replacing proxy), letting users write business/orchestration logic, providing HTTP/gRPC servers, model clients, feature bank client, logging/metrics, data lake ingestion utilities.
- **Bundled deployments**: multiple K8s Deployments bundled as one application; each component can scale independently.
- Mandatory load testing and improved transparency (Slack + Datadog).

**🧠 Engineering knowledge:** This is the “platform maturity move”:
- stop trying to hide complexity behind low-code,
- provide a safe framework + paved road,
- and enforce process gates (load tests, resource defaults).

## 5. Deep dive — internals

### 5.1 Helm sprawl vs CRD/controller: the real tradeoff

- **Helm (Phase 2 pain)**
  - **🧠 Engineering knowledge:** Templating grows unreadable as you add conditionals for every model type, autoscaling mode, traffic policy, and sidecar.
  - Errors show up late (during deploy), and “diff” is hard to reason about.

- **Operator (Phase 3)**
  - **🧠 Engineering knowledge:** You move complexity into Go code:
    - strong validation (admission webhooks),
    - deterministic reconciliation,
    - and explicit state transitions.
  - The spec is stable and typed; UX improves for self-serve.

### 5.2 What “smart defaults” typically mean (and why they matter)

**📄 From the source:** CRDs enabled smart defaults (example: “AutoML”).

**🧠 Engineering knowledge:** Smart defaults prevent common self-serve footguns:
- sane CPU/memory/GPU requests/limits,
- conservative `minReplicas`,
- readiness/liveness probes,
- max concurrency,
- and safe timeouts.

### 5.3 Traffic switching: what can go wrong

**📄 From the source:** Traffic switch is a dedicated step in the state machine.

**🧠 Engineering knowledge:** Traffic switching requires:
- stable service names / endpoints,
- readiness gates (new must be healthy before cutover),
- and rollback on error.

Common failure: “new deployment ready” but “serving wrong model artifact.” Load tests and canary routing help catch this.

### 5.4 Advanced scaling: why inference autoscaling is tricky

**📄 From the source:** CRDs enabled advanced scaling.

**🧠 Engineering knowledge:** Inference autoscaling differs from web autoscaling because:
- CPU is often not the bottleneck (GPU or model-thread pool is),
- queueing can hide saturation until latency explodes,
- and model warm-up is expensive.

Kubernetes HPA (CPU/memory) is a baseline; more mature stacks scale on:
- in-flight requests,
- queue depth,
- or custom Prometheus metrics.

### 5.5 How this compares to KServe (alternative)

**📄 From related docs:** KServe also uses CRDs (e.g., `InferenceService`) reconciled by a controller to create deployments/services/autoscalers; it supports canaries via fields like `canaryTrafficPercent` and autoscaling via HPA/KPA depending on mode.

**🧠 Engineering knowledge:** Catwalk Phase 3 is conceptually similar to KServe’s control plane:
- both are CRD-driven serving platforms,
- the differentiator is org-specific integration (feature fetch, internal observability, CI/CD workflows, governance).

## 6. Scaling & performance math

### 6.1 Replica math for an online model

**💭 Assumption / hypothetical:**
- p95 inference latency = 50 ms per request per replica (including feature fetch)
- target utilization = 60% (leave headroom)
- peak QPS = 2,000

Capacity per replica \( \approx \frac{1}{0.05} = 20 \) QPS (if single-threaded).  
If the server can do 8 concurrent requests effectively, capacity ≈ \(160\) QPS/replica.  

Required replicas \( \approx \frac{2000}{160 \times 0.6} \approx 21 \) replicas.

**🧠 Engineering knowledge:** The takeaway isn’t the exact number; it’s that:
- concurrency and batching dominate throughput,
- feature fetching adds latency and tail risk,
- and defaults that under-provision replicas cause immediate incidents.

### 6.2 Why utilization used to be ~1% (root cause patterns)

**📄 From the source:** They observed very low resource utilization for DS services.

**🧠 Engineering knowledge:** Common causes:
- one model per service with large fixed reservations,
- low/variable traffic with no autoscaling,
- no batching, no concurrency tuning,
- and “safety padding” in resource requests.

Platform-level autoscaling and consolidation raise utilization by sharing infrastructure.

## 7. Design decisions & alternatives

| Option | Pros | Cons | Where it fits |
|---|---|---|---|
| Catwalk-style internal platform | Deep integration + paved road | Engineering/on-call cost | Large org with many models |
| KServe | Strong CRD/operator model; canaries/autoscaling | Integration work; opinionated | K8s-native model serving |
| Seldon/BentoML/Ray Serve | Useful abstractions | Different tradeoffs (ops, features) | Depending on org needs |
| Triton as model server | Great batching/scheduling; multi-backend | Still needs control plane | High-throughput inference workloads |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Bad/empty model pushed | Load tests fail; error spikes | 5xx or wrong predictions | Roll back traffic; revert artifact | CI checks; validation gates |
| Too few replicas | Latency SLO burn; queue depth | Timeouts | Scale out; raise defaults | Smart defaults; HPA/custom metrics |
| Feature fetch outage | Amphawa timeouts | High latency; degraded accuracy | Fallback to default features; circuit breaker | Caching; timeouts; dependency SLOs |
| Controller bug | Stuck deployments | Rollout failure | Manual intervention; hotfix controller | Idempotent reconcile; extensive tests |
| Traffic switch misfire | Wrong backend gets traffic | Incorrect predictions | Immediate rollback | Blue/green + readiness + canaries |

**📄 From the source:** Grab enforced mandatory load testing and improved deployment transparency via Slack and Datadog to reduce on-call dependency.

## 9. Critical evaluation

- **Strengths (📄):**
  - Clear phased evolution with measured adoption gains (8 → 300 → 1,400 models).
  - Operator/CRD move addresses Helm complexity and enables safer, more programmable rollouts.

- **Risks (🧠):**
  - High-code orchestrator increases freedom but also increases the surface for mistakes; needs strong guardrails, libraries, and reviews.
  - Feature fetching dependencies can dominate tail latency; must be treated as first-class.

## 10. Interview angle (Staff / Principal)

### How to tell the story

“We built an internal model serving platform by progressively shifting from centralized admin deploys to self-serve via CI/CD, then introduced a CRD/operator control plane to encode safe rollouts, scaling, and defaults.”

### Follow-up questions with model answers

1. **Why replace Helm with CRDs?**  
   **Answer:** Helm templates became unmaintainable; operators let us enforce invariants, run an idempotent reconciliation loop, and implement reliable rollout state machines (blue/green, cleanup, retries).

2. **How do you prevent self-serve from causing outages?**  
   **Answer:** Admission validation, smart defaults, mandatory load tests, resource constraints, and progressive delivery (canaries/blue-green) with easy rollback.

3. **How do you choose scaling metrics?**  
   **Answer:** CPU/memory HPA is baseline; for inference, prefer request concurrency/queue depth/custom metrics because latency is sensitive to saturation and warm-up time.

## 11. Key insights & reusable patterns

- **Platformization is an ownership shift**: self-serve only works if the platform encodes guardrails.
- **CRD + controller is a product**: it’s your ML serving control plane.
- **Progressive delivery is mandatory for models**: “wrong answers” can be as bad as 500s.

## 12. Common misconceptions

- **“Serving a model is like serving a microservice.”**  
  Models have warm-up, batch/concurrency tuning, and dependency (feature store) tail risks.

- **“Helm is enough forever.”**  
  As workflows become stateful (traffic shifting, retries, cleanup), a controller/state machine becomes easier to reason about than templates.

## 13. Revision cheat sheet

- **Phases**: ad-hoc → managed TFS → self-served apps → CRD/operator → orchestrator framework  
- **Core components**: proxy, transformer, feature fetch, model server, controller  
- **Operator loop**: validate → create → wait ready → switch traffic → cleanup  
- **Guardrails**: defaults, validation, load tests, observability, rollback

## 14. Self-test questions

1. What organizational problems does a model serving platform solve (beyond “deploy model”)?
2. Why does an operator/CRD approach help with blue/green deployments?
3. What are typical self-serve “process mistakes,” and what guardrails prevent them?
4. Why does online feature fetching complicate SLOs?

<details><summary>Answer</summary>

1. Ownership clarity, consistent ops/SLOs, higher utilization, faster iteration, and safe rollouts across many teams and frameworks.  
2. The controller can manage multiple deployments, enforce readiness gates, and orchestrate traffic switching and cleanup deterministically.  
3. Empty/incompatible model artifacts, under-provisioning, missing probes/timeouts; prevented by validation, defaults, CI checks, and mandatory load tests.  
4. It adds a dependency with its own latency/outages and tail behavior; your inference p99 becomes “model + feature store.”

</details>

## References

- Grab Engineering: [Evolution of Catwalk](https://engineering.grab.com/catwalk-evolution)  
- Kubernetes: [Controllers](https://kubernetes.io/docs/concepts/architecture/controller/)  
- Kubebuilder: [Good practices](https://kubebuilder.io/reference/good-practices), [Watching resources](https://kubebuilder.io/reference/watching-resources.html)  
- KServe: [Control plane](https://kserve.github.io/website/docs/concepts/architecture/control-plane), [HPA autoscaler](https://kserve.github.io/website/docs/next/model-serving/predictive-inference/autoscaling/hpa-autoscaler), [Canary rollout](https://kserve.github.io/website/docs/model-serving/predictive-inference/rollout-strategies/canary-example)  
- NVIDIA Triton: [Architecture](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/user_guide/architecture.html), [Dynamic batching](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/user_guide/batcher.html)
