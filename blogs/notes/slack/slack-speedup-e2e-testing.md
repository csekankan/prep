# Optimizing Our E2E Pipeline — Explained

> **Source:** [Optimizing Our E2E Pipeline](https://slack.engineering/speedup-e2e-testing/) · Slack Engineering · April 14, 2025 (updated September 15, 2026) · Dan Carton
> **Concept:** 11-developer-productivity
> **Related sources used:** none
> **Access notes:** fetched directly; images not captured, diagrams recreated from text
> **Reading time:** ~35 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Slack’s DevXP (Developer Experience) team looked at one of Slack’s largest repos (a monorepo) and found their end-to-end (E2E) test pipeline had a avoidable bottleneck: **frontend builds were being done even when a pull request (PR) didn’t touch the frontend**.

📄 From the source: Before a PR could merge to `main`, Slack’s CI/CD pipeline would:
- Build the frontend code (about **~5 minutes**)
- Deploy that build to a QA environment
- Run **over 200** E2E tests (about **5 minutes**)

📄 From the source: End-to-end, this took about **10 minutes per run**, and about **5 minutes** of that was just building the frontend.

📄 From the source: The problem wasn’t just “it’s slow”, it was also wasteful at Slack’s scale:
- They merge **hundreds of pull requests (PRs) daily**.
- They were doing **thousands of frontend builds per week**.
- Each frontend build stored **nearly a gigabyte of data per build** in AWS S3.
- About **half** of these builds didn’t have frontend changes compared to the last merge into `main`, so they were generating **terabytes of duplicate data**.
- The builds cost time too: **5 minutes per build**, leading to **thousands of hours a week** of pipeline delay.

📄 From the source: The team’s idea was simple: **don’t rebuild the frontend if the frontend didn’t change**. But they needed to do this in a way that still keeps the E2E tests meaningful.

📄 From the source: They implemented a “smarter build strategy” by reusing cached frontend assets:

- **Step 1: Conditional frontend builds**
  - They used `git diff` with **3-dot notation** to check whether the current PR branch differs from `main` in the frontend-relevant parts of the repo.
  - If changes are detected, they run the frontend build job.
  - If no changes are detected, they skip building and reuse a prebuilt version.

- **Step 2: Prebuilt assets and an internal CDN**
  - When a build isn’t needed, they locate an existing build in AWS S3.
  - They choose a **recent frontend build that is still in Production** (so it’s “current enough” and known-good).
  - They serve these assets to E2E tests through an **internal CDN**, rather than producing a new build artifact for every PR.

📄 From the source: This approach had to work under some real constraints:
- The monorepo has **over 100,000 tracked files**. Change detection needs to be fast.
- With **hundreds of PRs merged daily**, there are many candidate build artifacts; the chosen one must be recent enough and easy to find.
- It must be fast end-to-end: they were able to determine “no frontend build needed” and find a recent artifact in **just under 3 seconds on average**.

📄 From the source: Results:
- **60% reduction in build frequency** (frontend builds) by reusing prebuilt frontend assets.
- **Hundreds of hours saved monthly** (both cloud compute and developer wait time).
- **Several terabytes of storage savings** per month in S3; the duplicate assets would have been stored for **one year**.
- **50% build time improvement** from this project.
- Context from the source: the team previously improved Webpack and reduced average build from **~10 minutes** to **~5 minutes**. This project reduced average build from **~5 minutes** to **just ~2 minutes**.
- Net outcome from the source: across both projects, Slack reduced average build time for E2E pipelines from **~10 minutes** to **~2 minutes**.

📄 From the source: Two unexpected outcomes:
- E2E test flakiness (tests failing intermittently without code changes) dropped significantly. Slack observed their **lowest percentage of test flakiness** (based on monthly measurements). The blog attributes this to a simpler pipeline with fewer complex frontend builds and more consistent asset delivery.
- While implementing the optimization, they had to dig into legacy code spread across multiple systems that hadn’t been touched in a long time. This generated insights, questions, and a backlog for future work.

📄 From the source: The project touched a lot of moving parts (pipelines, cloud infra, internal CDN, frontend build systems, and custom setups). It involved code in **Python, JavaScript, Bash, PHP/Hack, Rust, YAML, and Ruby**.

📄 From the source: They shipped the change without downtime—almost. There was **ten minutes** of internal downtime for their deployment pipeline, and it was fixed quickly.

📄 From the source: The lesson they share for other teams is to question whether every step is truly necessary, especially in systems that “work” but have hidden inefficiencies.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| DevOps | Practices and tooling for reliably building, testing, deploying, and operating software. Here it frames why CI speed matters. |
| Developer Experience (DevXP) | Internal engineering efforts focused on making engineers faster and happier (tooling, CI, build systems). |
| CI/CD pipeline | Automated workflow that builds, tests, and gates merges/deployments. Here it runs E2E before merging to `main`. |
| E2E test (end-to-end test) | A test that exercises the whole product path (frontend → backend → database/services). Here it gates merges. |
| Monorepo | A single repository containing many components (frontend, backend, services). Slack’s repo is described as monolithic/monorepo. |
| `main` branch | The primary integration branch. Here it represents “what’s merged” and is used for comparisons and gating. |
| Pull request (PR) | A proposed change that must pass CI before merge. Here the unit of work that triggers the E2E pipeline. |
| QA environment | A test deployment environment used to run E2E tests against a realistic stack. |
| Frontend build | Producing deployable frontend assets (bundles, static files). It’s the bottleneck Slack targeted. |
| Build artifact | The output of a build stored for reuse (e.g., a packaged frontend bundle). |
| Cached assets | Reusing previously-built frontend output rather than rebuilding on every PR. |
| `git diff` | Git operation to compare revisions. Here it’s used to decide whether a frontend build is necessary. |
| 3-dot notation (`...`) | A Git diff mode that compares a branch to `main` starting from their latest common ancestor (merge-base). |
| Merge-base | The last common commit shared by two branches; used to find “what this branch changed relative to `main`”. |
| Change detection | Determining whether a PR touched certain files/paths. Here it’s used to detect “frontend changes”. |
| Path filter | A mapping from file paths to “area changed” (frontend vs not). Often used in CI to skip jobs. |
| Conditional job | A CI job that runs only if a predicate is true (e.g., frontend changed). |
| AWS S3 | Object storage used here to store frontend build artifacts (“nearly a gigabyte per build”). |
| Object key naming | How artifacts are named in S3 so a pipeline can find “the right artifact quickly”. |
| Internal CDN | A company-internal content delivery network used to serve frontend assets quickly and consistently to E2E tests. |
| Production (Prod) | The live environment. Slack reuses a recent frontend build “still in Production” to keep assets current. |
| Artifact recency | How “fresh” an artifact is relative to `main`/Prod; important to keep tests meaningful. |
| Duplicate data | Data that is functionally identical across builds; Slack had terabytes of duplicates from unnecessary builds. |
| Storage retention | How long artifacts are kept. Slack notes duplicates would have been stored for one year. |
| Test flakiness | Intermittent failures without code changes. Slack saw the lowest percentage of flakiness after optimization. |
| Legacy code | Old code paths with little recent modification. The project forced deeper understanding and uncovered backlog work. |
| Webpack | A frontend build tool/bundler. Slack previously upgraded it, cutting build time from ~10 minutes to ~5 minutes. |
| Deployment pipeline | Automation that promotes builds to environments. Slack mentioned ten minutes of internal downtime in this pipeline. |
| Build frequency | How often frontend builds happen; Slack reduced it by 60% by reusing prebuilt assets. |
| Build time | Total pipeline duration; Slack reduced average E2E pipeline from ~10 minutes to ~2 minutes across two projects. |

## TL;DR (5 bullets max)

- **Slack cut their E2E pipeline time from ~10 minutes to ~2 minutes** by first improving Webpack (~10 → ~5) and then skipping redundant frontend builds (~5 → ~2). 📄
- **They avoided unnecessary frontend builds** by using `git diff` (3-dot) to detect frontend changes and conditionally run the build job. 📄
- **When the frontend didn’t change, they reused a recent Production frontend build** stored in S3 and served it via an internal CDN. 📄
- **At Slack’s scale, redundant builds were expensive**: thousands of builds/week, nearly a gigabyte per build, and terabytes of duplicates. 📄
- **The optimized pipeline also reduced flakiness** and forced a productive “rediscovery” of legacy systems. 📄

## 1. Prerequisites — concepts you need first

### CI job gating (conditional execution)

**What it is:** CI job gating means running expensive steps only when they’re needed (based on code changes, metadata, or tests).  
**Why it matters here:** Slack’s main win was “don’t always build the frontend”; gating turns “always” into “only if needed”.  
**How it works (worked example):** 💭 Suppose a pipeline has jobs `build_frontend` and `run_e2e`. If a PR only edits `backend/`, a path filter marks `frontend_changed=false`, so `build_frontend` is skipped and `run_e2e` uses a cached artifact.

### E2E tests vs unit/integration tests

**What it is:** E2E tests validate a full user flow across multiple components (frontend + backend + database/services).  
**Why it matters here:** Because E2E is meant to test the whole stack, Slack still needs a real frontend to run against—even if that PR didn’t modify frontend code.  
**How it works (worked example):** 💭 A PR changes an API response shape. An E2E test catches whether the UI still renders correctly, because it runs a browser flow against a deployed stack, not just a mocked API.

### Build artifacts and artifact reuse

**What it is:** A build artifact is the output of a build that can be stored and reused (rather than rebuilt).  
**Why it matters here:** Slack stores frontend builds in S3 and reuses them when a PR doesn’t touch the frontend.  
**How it works (worked example):** 💭 A pipeline can publish `frontend.tar.gz` to S3 keyed by a commit SHA; later jobs can fetch that exact artifact to deploy to QA.

### Git merge-base and 3-dot diffs

**What it is:** For two branches, the merge-base is their latest common ancestor; a 3-dot diff compares “what changed on this branch since that common point”.  
**Why it matters here:** Slack used `git diff` with 3-dot notation to detect changes relative to `main` in a PR’s branch.  
**How it works (worked example):** 💭 If `main` has commits A—B—C, and your branch diverged at B then added commits D—E, the merge-base is B; a 3-dot comparison focuses on changes introduced by D and E relative to `main`.

### Content Delivery Networks (CDNs) for internal asset serving

**What it is:** A CDN serves static assets from caches close to the consumer; an internal CDN does the same inside a company network.  
**Why it matters here:** Slack served prebuilt frontend assets via an internal CDN to make E2E runs consistent and fast.  
**How it works (worked example):** 💭 QA browsers request `/assets/app.js`; instead of hitting S3 directly every time, the internal CDN caches it so repeated runs are faster and less variable.

### Test flakiness (and why simpler pipelines help)

**What it is:** Flakiness is intermittent failure without code changes—often caused by timing, environmental variance, or nondeterministic dependencies.  
**Why it matters here:** Slack observed their lowest percentage of flakiness after simplifying the pipeline and delivering frontend assets more consistently.  
**How it works (worked example):** 💭 If building frontend sometimes yields slightly different chunking or timing (or introduces occasional build-related issues), removing those builds from most PRs can reduce the “random failure surface area”.

## 2. The problem

📄 From the source: Slack runs E2E tests before merging to `main` in a large monorepo, validating frontend, backend, database, and services.

📄 From the source: The pipeline’s previous flow:
- Developer pushes changes to a branch.
- CI builds the frontend (**~5 minutes**).
- CI deploys to QA.
- CI runs **over 200** E2E tests (**5 minutes**).

📄 From the source: This is ~**10 minutes per run**, with ~**5 minutes** spent on frontend builds, even when there were no frontend changes.

📄 From the source: Why it “broke” (in the productivity + cost sense):
- Scale: **hundreds of PRs merged daily**.
- Waste: **thousands of frontend builds per week**.
- Storage: **nearly a gigabyte** stored per build in S3, and **terabytes** of duplicates because about **half** the builds had no frontend changes.
- Time: the frontend build cost **5 minutes per build**, adding up to **thousands of hours a week**.

🧠 Engineering knowledge: In big monorepos, “always rebuild everything” is easy to implement but tends to get expensive quickly. It also increases the chance of pipeline instability: more jobs running means more opportunities for transient failures.

## 3. The solution at a glance

```mermaid
flowchart TD
  PR["Pull request branch"] --> CI["CI runner"]
  CI --> DIFF["Change detection, git diff (3-dot) vs main"]

  DIFF -->|"frontend changed"| BUILD["Build frontend (~5 minutes)"]
  DIFF -->|"no frontend change"| LOOKUP["Find recent Production frontend build in S3"]

  BUILD --> PUBLISH["Publish artifact to S3"]
  LOOKUP --> CDN["Internal CDN serves prebuilt assets"]
  PUBLISH --> CDN

  CDN --> QA["Deploy / configure QA env to use those assets"]
  QA --> E2E["Run over 200 E2E tests (~5 minutes)"]
  E2E --> MERGE["Allow merge to main"]
```

📄 From the source: Slack’s key change is inserting a fast decision step before the expensive frontend build. If the PR doesn’t change frontend code, the pipeline reuses a recent Production build from S3 and serves it through an internal CDN, then continues with the same E2E tests.

## 4. How it works — step by step

### Running example: a backend-only PR, before vs after

💭 Assumption / hypothetical: A PR modifies `backend/payments/` to fix a bug. It does not touch `frontend/`.

#### Before (old pipeline): always build frontend

1. Developer pushes the PR branch.
2. CI builds frontend (**~5 minutes**). 📄
3. CI deploys that build to QA. 📄
4. CI runs **over 200** E2E tests (**5 minutes**). 📄
5. Total is about **~10 minutes** before the PR can merge. 📄

#### After (optimized pipeline): build frontend only if needed

1. Developer pushes the PR branch.
2. CI runs change detection using `git diff` (3-dot) against `main`. 📄
3. Because the PR did not touch frontend code, CI skips the frontend build. 📄
4. CI locates a recent frontend build already in Production in S3. 📄
5. CI configures QA to serve those exact assets via an internal CDN. 📄
6. CI runs the same **over 200** E2E tests. 📄
7. The time Slack reports for the “decide + find artifact” step is **just under 3 seconds on average**. 📄

### Sequence diagram: the PR gate after the optimization

```mermaid
sequenceDiagram
  participant Dev as Developer
  participant CI as CI runner
  participant Git as Git
  participant S3 as S3 artifact store
  participant CDN as Internal CDN
  participant QA as QA environment
  participant T as E2E test runner

  Dev->>CI: Push PR branch
  CI->>Git: Compute git diff (3-dot) vs main
  Git-->>CI: Frontend changed? (yes/no)
  CI->>S3: If no, lookup recent Prod frontend artifact
  S3-->>CI: Artifact location (object keys)
  CI->>CDN: Configure CDN origin for artifact
  CI->>QA: Deploy or point QA to CDN assets
  CI->>T: Run over 200 E2E tests
  T-->>CI: Pass/fail
  CI-->>Dev: Merge allowed if pass
```

🧠 Engineering knowledge: Notice what changed: the “frontend build” step is now conditional. The rest of the pipeline (QA deploy + E2E run) remains, which preserves the core correctness goal of E2E gating.

## 5. Deep dive — internals

### 5.1 Conditional frontend builds (change detection)

In simple terms: **Slack asks “did the PR change the frontend?” using Git, and only runs the expensive frontend build if the answer is yes.**

📄 From the source: Slack used `git diff` with 3-dot notation to compare the PR branch and `main` from their latest common commit (merge-base).

🧠 Engineering knowledge: In monorepos, change detection is typically implemented as:
- Define which paths count as “frontend changes” (e.g., `frontend/**`, shared UI packages, build config files).
- Run a Git diff against the right base to find the set of modified paths.
- Decide whether to run a build based on whether any modified path matches those frontend globs.

Worked example (paths → decision):

| Changed files in PR | Frontend build needed? | Why |
|---|---|---|
| `backend/payments/handler.rs` | No | No frontend paths changed. |
| `frontend/app/components/Modal.tsx` | Yes | Frontend code changed. |
| `shared/ui/theme/tokens.json` | Yes | Shared UI inputs can affect frontend output. |

📄 From the source: Even with **over 100,000 tracked files**, Git was able to determine whether frontend changes exist in “just a couple of seconds”.

### 5.2 Finding a reusable frontend build artifact in S3

In simple terms: **If the frontend didn’t change, Slack finds a recent already-built frontend bundle in S3 and reuses it.**

📄 From the source: The pipeline locates an existing build from AWS S3 and prefers a **recent frontend build still in Production**.

🧠 Engineering knowledge: The hard part in practice isn’t “S3 can store files”. It’s choosing and locating “the right artifact” quickly:
- You need a coherent naming scheme so a pipeline can query “latest prod artifact” without listing huge prefixes.
- You need a “recency” definition (e.g., latest deployed build, or latest green build).
- You need to avoid mismatches where the artifact is too old or incompatible with the backend change (more on this in failure scenarios).

Worked example (artifact selection contract):

| Input | Where it comes from | Why you need it |
|---|---|---|
| “Latest Production frontend build” pointer | A small S3 object, a metadata store, or deployment system | Lets CI avoid scanning large S3 prefixes. |
| Artifact identifier (commit SHA or build ID) | Read from the pointer | Makes the chosen artifact immutable and auditable. |
| Artifact root prefix | Derived from the identifier | Lets CI/CDN construct stable URLs to all asset objects. |
| Optional: metadata (build status, environment) | Stored alongside the artifact | Helps enforce “still in Production” and avoid known-bad artifacts. |

💭 Assumption / hypothetical: One common approach is to store artifacts under keys like:
- `frontend/prod/<commit-sha>/...`
- plus a pointer object like `frontend/prod/LATEST` that contains the chosen commit SHA.

📄 From the source: Slack reports they could decide “skip build” and find a recent artifact in **just under 3 seconds on average** (decision + lookup combined).

### 5.3 Serving artifacts through an internal CDN (for fast + consistent E2E)

In simple terms: **Slack uses an internal CDN so E2E runs fetch frontend assets quickly and predictably, without rebuilding them.**

📄 From the source: Slack delegated serving prebuilt frontend assets for E2E tests to an internal CDN.

🧠 Engineering knowledge: This matters for both speed and reliability:
- **Speed:** CDNs cache static assets so repeated E2E runs don’t re-download from the origin every time.
- **Reliability:** A CDN can reduce variance (fewer timeouts, fewer slow-object reads) compared to pulling directly from object storage each run.
- **Consistency:** If the CDN serves a pinned artifact version, every test run uses the same exact assets (reducing one source of nondeterminism).

ASCII sketch (what the browser under E2E sees):

```
E2E browser (in QA) ----HTTP----> internal CDN ----> S3 artifact objects
                      (cached)              (origin)
```

### 5.4 Why this helps flakiness (even though it’s “just performance work”)

In simple terms: **A faster pipeline runs fewer complex steps, and fewer complex steps usually means fewer weird failures.**

📄 From the source: Slack’s test flakiness significantly reduced, and they observed their lowest percentage of test flakiness (monthly measurements).

🧠 Engineering knowledge: Several plausible mechanisms:
- If frontend builds sometimes fail or produce small nondeterminisms (different build timing, chunking, or incidental dependency issues), removing them from many PRs removes a failure mode.
- If asset delivery becomes more consistent through a CDN, E2E tests see fewer “network variance” failures (timeouts, partial downloads).
- If the pipeline overall is shorter (**~10 minutes → ~2 minutes** across two projects), developers rerun fewer times to “get a green”, which can improve perceived flakiness too (less exposure).

Visual model (where flake risk comes from):

```mermaid
flowchart LR
  A["More steps in pipeline"] --> B["More moving parts"]
  B --> C["More variance (timing, I/O, dependencies)"]
  C --> D["Higher chance of intermittent E2E failure"]

  A2["Skip redundant frontend builds"] --> B2["Fewer moving parts"]
  B2 --> C2["Lower variance in asset creation + delivery"]
  C2 --> D2["Lower flakiness observed"]
```

💭 Assumption / hypothetical: Even if a flaky test has a small chance of failing per run, multiplying the number of runs (because the pipeline is slow) increases the number of failures you observe across the org.

### 5.5 What “no downtime” probably means operationally

In simple terms: **They changed the build/test plumbing while keeping engineers working, with only a small internal bump.**

📄 From the source: Slack achieved this “without any downtime—okay, almost”, with **ten minutes** of internal downtime for the deployment pipeline, fixed quickly.

🧠 Engineering knowledge: Changes like this are often rolled out with:
- Feature flags for the conditional behavior (fall back to “always build” if something breaks).
- Canary rollout (enable for a subset of repos/branches first).
- Extra validation (e.g., compare results between old and new pipelines for a while).

Worked example (rollout checklist that matches the mechanisms above):

| Rollout control | What you implement | What it protects you from |
|---|---|---|
| Flagged decision point | A switch that forces “always build frontend” | A broken diff predicate blocking merges org-wide. |
| Canary enablement | Turn on conditional builds for a small slice first | Unknown unknowns (edge cases) turning into a big outage. |
| Observability guardrail | Track build frequency, pipeline time, and failure reasons | Silent regressions where the pipeline gets slower or less trustworthy. |
| Fast rollback | One config change to revert behavior | Long incident duration if the new path misbehaves. |

## 6. Scaling & performance math

🧠 Engineering knowledge: Slack’s bottleneck was “wasted frontend builds”. The optimization attacks two key cost centers: compute time and storage.

📄 From the source: Facts we can use directly:
- Frontend build time was **~5 minutes**.
- The pipeline was **~10 minutes per run** before optimization.
- They ran **thousands of frontend builds per week**.
- Each build stored **nearly a gigabyte of data per build** in S3.
- About **half** those builds had no frontend changes, causing **terabytes of duplicate data**.
- After optimization, frontend build frequency dropped by **60%** and average pipeline time improved by **50%** for this project (and **~10 minutes → ~2 minutes** across two projects).

### Compute time savings (conceptual, using source quantities)

Let:
- \(B\) = frontend builds per week (📄 “thousands”)
- \(T\) = minutes per frontend build (📄 **~5 minutes**)
- \(R\) = reduction fraction (📄 **60%**)

Then weekly saved frontend build time is approximately:
\[
\text{saved\_minutes/week} \approx B \cdot R \cdot T
\]

Interpretation: because \(B\) is “thousands” and \(T\) is **~5 minutes**, even a **60%** reduction is huge in aggregate.

### Storage savings (conceptual)

Let:
- \(S\) = storage per build (📄 “nearly a gigabyte of data per build”)
- \(B\) = builds per week
- \(R\) = reduction fraction (📄 **60%**)

Then:
\[
\text{saved\_storage/week} \approx B \cdot R \cdot S
\]

📄 From the source: Slack reports this shows up as **several terabytes** of storage savings each month, and that duplicates would have been stored for **one year**.

### What changes at 10x / 100x scale

🧠 Engineering knowledge:
- At 10x PR volume, “always build frontend” becomes proportionally more expensive; conditional builds scale better because cost only grows with actual frontend-changing PRs.
- At 100x, the system needs stronger guardrails:
  - Avoid hot prefixes in S3 (artifact lookup patterns).
  - Cache the “latest prod artifact” pointer.
  - Ensure the internal CDN is provisioned for peak E2E load.
  - Watch for failure amplification (a bad `LATEST` pointer could break many PRs at once).

## 7. Design decisions & alternatives

📄 From the source: Slack chose to reuse a recent Production frontend build artifact and serve it through an internal CDN, using Git to decide whether a build is required.

### Why reuse a Production artifact?

🧠 Engineering knowledge:
- A Production build is usually “known good” (it already runs for real users).
- It’s recent enough to reflect current UI assets without rebuilding on every PR.
- It’s centrally available and cacheable, making it a good baseline for backend-only PRs.

### Alternatives (and when you’d choose them)

| Approach | What it is | Pros | Cons | When to choose |
|---|---|---|---|---|
| Conditional builds + artifact reuse (Slack’s approach) | Skip build on no-frontend-change PRs; reuse stored artifacts | Big wins fast, low complexity, leverages existing infra | Risk of stale/mismatched assets if selection is wrong | When you have many backend-only PRs and expensive frontend builds |
| Always rebuild frontend | Current baseline in many repos | Simple mental model, always tests exact PR frontend | Expensive compute/storage, slower feedback | Small repos, low PR volume, or when correctness demands building everything |
| Remote build cache | Cache compilation/bundling outputs across builds | Avoids duplicates even when building often | More complex build system; cache invalidation complexity | When builds are frequent and deterministic and you can key cache correctly |
| Split pipelines (frontend vs backend) | Run E2E subsets based on touched components | Smaller blast radius, faster average | Harder test strategy; risk missing integration issues | When the system is modular and failures can be isolated |
| Pre-merge “UI snapshot” testing | Validate UI changes without full E2E | Fast signal for frontend | Doesn’t fully replace E2E correctness | When frontend changes dominate and E2E is too slow |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Frontend change is missed by change detection | A PR merges and E2E didn’t run with updated assets; or a later regression | False confidence; potential UI bug slips | Rerun pipeline with forced rebuild; fix path filters | Keep path lists up to date; include shared config/build files in frontend change set |
| Artifact lookup picks an incompatible build | E2E failures that look like UI/backend mismatch | Flaky-looking failures or real integration failures | Retry with a different “recent” artifact; fall back to rebuilding | Define “recency” tied closely to `main`/Prod; use metadata to ensure compatibility |
| Internal CDN serves stale cached assets | E2E runs don’t reflect intended artifact | Confusing failures; inconsistent runs | Purge CDN cache; bump cache keys | Versioned asset paths; immutable artifact keys; strong cache-control rules |
| S3 permissions / outage | Asset fetch fails | Many PRs blocked at once | Fall back to building frontend; use alternate region if available | Least-privilege IAM with reliable roles; multi-region strategy if needed |
| Increased load on “latest prod artifact” pointer | Slow lookup under high PR volume | Pipeline slowdown; reduced perceived win | Cache pointer results; reduce listing operations | Use a single small pointer object; avoid prefix scans |
| Rollout breaks pipelines | Spike in CI failures during deploy | Org-wide productivity hit | Roll back flag; revert config | Feature flags + gradual rollout + comparison testing |
| Reduced flakiness masks real bugs | Lower failure rate but fewer “random” signals | Risk of complacency | Monitor failure types and coverage | Keep E2E meaningful by ensuring assets are current enough |

📄 From the source: Slack explicitly mentions the system spans many languages and components (Python, JavaScript, Bash, PHP/Hack, Rust, YAML, Ruby), so operational safety depends on good ownership boundaries and observability across those systems.

## 9. Critical evaluation

### Strengths

- **High leverage:** The approach targets the biggest time sink (**~5 minutes** frontend build out of **~10 minutes**). 📄  
- **Reuses existing tools:** Git diffs + S3 + CDN are already common building blocks. 📄  
- **Scales with “real” change:** Costs grow with actual frontend changes, not with total PR volume. 🧠  
- **Improves reliability:** Slack saw their lowest flakiness percentage. 📄  

### Weaknesses / hidden assumptions

- **Assumption: backend-only PRs can safely test against a “recent Prod” frontend.** This can fail if backend changes require coordinated frontend changes (API contract changes, feature flags, schema changes). 🧠  
- **Artifact selection policy is crucial but underspecified publicly.** “Recent” needs a precise definition or you can get mismatches. 🧠  
- **Cache coherency can become an operational burden.** A CDN adds another layer where staleness can creep in. 🧠  

### Improvements you might consider

🧠 Engineering knowledge:
- Add an escape hatch like “force rebuild frontend” for suspicious PRs or for debugging.
- Encode compatibility constraints in metadata (e.g., build was produced from a commit at/after some `main` commit).
- Keep an automated “shadow run” for some percentage of PRs: run both paths and compare results until confidence is high.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as a productivity + reliability + cost project:
- Identify the bottleneck with measurements (**~10 minutes** total, **~5 minutes** frontend build). 📄
- Quantify scale (**hundreds of PRs daily**, **thousands of builds per week**, **nearly a gigabyte per build**, **terabytes** duplicated). 📄
- Propose a gated pipeline with safe reuse of artifacts (Git-based change detection + S3 artifact reuse + CDN serving). 📄
- Discuss correctness: how to ensure E2E still validates integration, and how to handle mismatches.
- Discuss rollout and safety: feature flags, canaries, fallback to “always build”.

### Follow-up questions (with model answers)

**Q1: Why use a 3-dot diff instead of another comparison mode?**  
**Answer:** A 3-dot diff compares the PR branch to `main` starting from their merge-base, focusing on “what this branch introduced” rather than unrelated history differences. That makes change detection more accurate for PR gating. 🧠

**Q2: How do you define “frontend changed” in a monorepo?**  
**Answer:** Use path-based rules that include direct frontend directories plus any shared packages or build configuration that affects frontend output; keep the rule set versioned and reviewed as the repo evolves. 🧠

**Q3: What’s the biggest risk of reusing a Production frontend build for backend-only PRs?**  
**Answer:** Contract mismatch: backend-only changes can still affect UI behavior (API schema, feature flags). You mitigate by conservative change detection (include API schema changes as “frontend-impacting”), and by allowing “force rebuild” or fallback builds when needed. 🧠

**Q4: Why introduce an internal CDN—couldn’t you just fetch from S3 directly?**  
**Answer:** A CDN improves performance and reduces variance by caching. That can speed up E2E and reduce flaky failures caused by inconsistent asset delivery. Slack explicitly reports reduced flakiness and faster asset selection and delivery. 📄🧠

**Q5: How would you roll this out safely?**  
**Answer:** Feature flag the behavior, start with a small subset of PRs, monitor E2E pass rates and failure signatures, and keep an immediate fallback to the old path (always build) until confidence is high. 🧠

**Q6: How do you prevent this from drifting over time as the codebase changes?**  
**Answer:** Treat “what counts as frontend-impacting change” as code: version it, add tests for the classifier, and periodically audit false positives/negatives using CI logs and merged PRs. 🧠

### Common mistakes

- Over-optimizing for speed and accidentally reducing correctness (missing frontend-impacting changes).
- Using a stale artifact selection policy and turning failures into “mystery mismatches”.
- Rolling out without a fallback path, causing widespread CI disruption if the new logic breaks.

## 11. Key insights & reusable patterns

- **Gate expensive jobs with cheap, correct predicates** (Git diff → skip frontend build). 📄🧠  
- **Prefer artifact reuse over rebuilding** when the artifact’s correctness envelope is understood. 📄🧠  
- **Make assets immutable and versioned** so caching layers (CDN) stay coherent. 🧠  
- **Performance work can improve reliability** by removing complex, failure-prone steps (Slack saw lower flakiness). 📄🧠  

## 12. Common misconceptions

- “If you don’t rebuild the frontend, E2E tests are meaningless.”  
  - Not necessarily. If the PR didn’t change frontend code, testing with a recent known-good frontend can still validate backend integration paths—provided you manage compatibility carefully. 🧠

- “Git diffs are too slow for huge repos.”  
  - Slack reports Git handled change detection in a monorepo with **over 100,000 tracked files** in “just a couple of seconds”. 📄

- “CDNs are only for user traffic.”  
  - Internal CDNs are also valuable for build/test systems: they reduce repeated downloads and variance across test runs. 🧠

## 13. Revision cheat sheet

- **Old pipeline:** build frontend (**~5 minutes**) → deploy QA → run **over 200** E2E tests (**5 minutes**) → total **~10 minutes**. 📄  
- **Optimization:** detect frontend changes with `git diff` (3-dot). If none, reuse a recent Production build from S3, served via an internal CDN. 📄  
- **Performance outcomes:** build frequency **-60%**, per-project average build time **-50%**, overall E2E pipeline **~10 minutes → ~2 minutes** across two projects. 📄  
- **Scale outcomes:** **thousands** builds/week, **nearly a gigabyte** per build, **terabytes** of duplicates avoided; **hundreds of hours saved monthly**. 📄  
- **Operational note:** almost no downtime, except **ten minutes** internal downtime in deployment pipeline. 📄  

## 14. Self-test questions

<details><summary>Why was building the frontend the main bottleneck in Slack’s E2E pipeline?</summary>
Answer: The pipeline took ~10 minutes per run, and about ~5 minutes of that was frontend build time, even when the PR didn’t change the frontend. That made it both a latency and cost hotspot at scale. 📄</details>

<details><summary>What is the key idea behind using a 3-dot Git diff for CI gating?</summary>
Answer: A 3-dot diff compares the PR branch to `main` starting from their latest common ancestor (merge-base), so it captures the changes introduced by the PR relative to `main`. That’s the right basis for deciding whether a frontend build is needed. 📄🧠</details>

<details><summary>How can reusing a Production frontend build still provide meaningful E2E coverage?</summary>
Answer: If the PR doesn’t modify frontend code, the E2E tests can still validate end-to-end behavior using a recent known-good frontend artifact, catching integration issues in backend/service changes while avoiding redundant rebuilds. You must ensure compatibility rules are conservative. 📄🧠</details>

<details><summary>Why might an internal CDN reduce E2E test flakiness?</summary>
Answer: A CDN can make asset delivery faster and more consistent (less variance, fewer timeouts), and skipping many frontend builds removes a class of build-related intermittent failures. Slack reported significantly reduced flakiness and their lowest percentage measured monthly. 📄🧠</details>

<details><summary>What are two operational safeguards you would add when rolling out this optimization?</summary>
Answer: Use a feature flag or kill switch to fall back to “always build”, and roll out gradually (canary) while monitoring E2E failure signatures. Both reduce the risk of CI disruption. 🧠</details>

<details><summary>What’s the most likely correctness risk in Slack’s approach?</summary>
Answer: A backend-only PR can still require coordinated frontend changes (API/contract changes). If change detection doesn’t classify those as “frontend-impacting”, you may reuse an incompatible frontend artifact and get failures or missed issues. 🧠</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + subtitle | “Optimizing Our E2E Pipeline”, “How We Cut Our Build Times in Half” | Title; TL;DR |
| Author | Dan Carton, Software Engineer | Source header |
| Context | DevOps/DevXP speed matters | 📰 plain English |
| Repo type | Large monorepo, CI/CD runs E2E before merge to `main` | 📰; §2 |
| Old flow step 1 | Developer pushes to a branch | 📰; §2; §4 |
| Old flow step 2 | Build frontend takes **~5 minutes** | 📰; §2; §4; cheat sheet |
| Old flow step 3 | Deploy to QA | 📰; §2; §4 |
| Old flow step 4 | Run **over 200** E2E tests, **5 minutes** | 📰; §2; §4; diagrams |
| Old total | About **10 minutes per run** | 📰; §2; TL;DR; §6 |
| Waste at scale | **Hundreds of PRs daily** | 📰; §2; TL;DR |
| Waste at scale | **Thousands of frontend builds per week** | 📰; §2; §6 |
| Storage | **Nearly a gigabyte** per build in S3 | 📰; §2; §6 |
| Duplication | About **half** builds had no frontend changes, causing **terabytes** of duplicates | 📰; §2; §6 |
| Time cost | **5 minutes per build**, **thousands of hours a week** | 📰; §2; §6 |
| Solution step 1 | Conditional builds using `git diff` 3-dot | 📰; §3; §5.1 |
| Git detail | 3-dot compares latest common commit with `main` | 📰; §5.1; prerequisites |
| Solution step 2 | Find existing build in S3 | 📰; §3; §5.2 |
| Artifact selection | Use a recent build still in Production | 📰; §5.2; §7 |
| Internal CDN | Serve prebuilt frontend assets via internal CDN | 📰; §3; §5.3 |
| Challenge | Repo has **over 100,000 tracked files** | 📰; §5.1; misconceptions |
| Challenge | Git handled it in “just a couple of seconds” | §5.1 |
| Challenge | Need robust asset management with **hundreds of PRs merged daily** | 📰; §5.2 |
| Speed result | Decide + find artifact in **just under 3 seconds on average** | 📰; §4; §5.2 |
| Results | **60% reduction** in build frequency | 📰; TL;DR; §6 |
| Results | **Hundreds of hours saved monthly** | 📰; TL;DR |
| Results | **Several terabytes** storage savings; stored for **one year** otherwise | 📰; §6 |
| Results | **50% build time improvement** for this project | 📰; TL;DR; §6 |
| Prior project | Webpack upgrade: **~10 minutes → ~5 minutes** | 📰; TL;DR |
| This project | **~5 minutes → ~2 minutes** | 📰; TL;DR |
| Overall | E2E pipeline **~10 minutes → ~2 minutes** | 📰; TL;DR; §6; cheat sheet |
| Unexpected outcome 1 | Flakiness reduced, lowest percentage monthly | 📰; §5.4 |
| Unexpected outcome 2 | Rediscovered legacy code, backlog created | 📰; §9 |
| Conclusion lesson | Question what’s necessary, optimize obvious-in-hindsight inefficiencies | 📰; §11 |
| Acknowledgments details | Many moving parts and languages | 📰; §8 |
| Downtime note | No downtime, except **ten minutes** internal downtime, fixed quickly | 📰; §5.5; cheat sheet |

## References

- [Optimizing Our E2E Pipeline](https://slack.engineering/speedup-e2e-testing/) (Slack Engineering, Dan Carton, April 14, 2025; updated September 15, 2026)

