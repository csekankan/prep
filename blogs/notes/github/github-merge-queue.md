# How GitHub Uses Merge Queue to Ship Hundreds of Changes Every Day — Explained

> **Source:** [How GitHub uses merge queue to ship hundreds of changes every day](https://github.blog/engineering/engineering-principles/how-github-uses-merge-queue-to-ship-hundreds-of-changes-every-day/) · GitHub Engineering · 2024-03-06  
> **Related sources used:** [GitHub Docs: Managing a merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue) · [GitHub Docs: Merging a pull request with a merge queue](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/merging-a-pull-request-with-a-merge-queue) · [GitHub Docs: Troubleshooting required status checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)  
> **Access notes:** Fully accessible via `WebFetch`.  
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** GitHub’s engineering team tells the story of why they built **merge queue**, how they rolled it out internally (especially in their largest monorepo), and what changed once “merge” became a first-class, automated pipeline step rather than a human-driven coordination exercise.

**The scale pressure (with their numbers).**
- By **2016**, GitHub’s large monorepo was seeing **nearly 1,000 pull requests per month** merging.
- GitHub deploys changes **before merging** them, so they needed a way to test and deploy “bundles” of changes safely and efficiently.

### What they did before: “trains” (and why it became painful)

**Trains.** A “train” was a special pull request that grouped multiple PRs (the “passengers”) so they could be tested, deployed, and eventually merged together.

**Human role: conductor.** A human “conductor” ran the train: starting deployments, dealing with conflicts, and removing passengers when necessary.

**Pipelines.** They added “pipelines” to manage rollout paths, but trains + pipelines were still a bespoke system that mostly existed for the monorepo and lived in their internal deployment tooling, not in normal GitHub PR workflows.

**Why it degraded over time.**
- Trains could grow to about **15 PRs**.
- Big trains frequently “derailed” due to deployment issues, conflicts, or needing to remove an engineer’s change.
- In worst cases, developers could wait **8+ hours** after joining a train, only to be removed due to a conflict with another PR in the train.

**DX evidence.** GitHub’s internal Developer Experience team ran regular surveys, and “deployment” consistently rated as the most painful part of daily work. They also had quantitative metrics showing time from PR to shipped code steadily increasing.

**Inconsistency across repos.** Trains weren’t used everywhere, so the shipping experience varied by repository. This was confusing in GitHub’s **inner source** model, where engineers frequently contribute outside their “home” service.

### 2020: deciding they needed a new system

**The 2020 goal.** Engineers across GitHub started an initiative to simplify and improve the process of deploying + merging PRs across GitHub’s service, removing GitHub-only special cases and letting developers ship in a way that looked like what customers do on GitHub.

**Three explicit requirements (from the blog).**
1. Make “shipping” simple: developers want to say “ship this change” and then go do other work.
2. Don’t let one problematic PR block everyone: favor overall throughput over strict fairness.
3. Make it consistent and automated across services and repos: remove manual toil.

### Building and rolling out merge queue (and the real constraints)

**Early testing.** By mid-**2021**, a few small internal repos started testing merge queue.

**Why the monorepo couldn’t switch quickly.** GitHub couldn’t pause shipping to swap systems.
- At any stage they needed a working way to ship code.
- They could block deployments for at most **about an hour** to run a test/transition.
- GitHub is remote-first with engineers worldwide, so there is no long “quiet window.”

**Organizational change was part of the job.** They had to communicate and train at scale (they mention training **~1,000 engineers**). They rolled out in phases, sometimes testing + rolling back early in the morning, and gradually moved the monorepo and then all production-service repos onto merge queue by **2023**.

### How GitHub uses merge queue today (what it actually does)

**Single entry point.** Merge queue became the single entry point for shipping code changes at GitHub.

**What merge queue automates.**
- It dynamically forms temporary **groups of PRs** that are candidates to deploy together.
- It kicks off builds/tests via **GitHub Actions**.
- It enforces **branch protection rules** so the main branch never updates to a failing commit.
- It automatically detects PRs that conflict with others in the queue and removes them, then re-forms groups so other PRs keep flowing.

**Better developer experience.** Because merge queue is integrated into the normal PR UI, developers don’t need special ChatOps commands, labels, or comment syntax. They can add to / leave the queue with a click.

**Throughput improvements (their numbers).**
- Before GA, merge queue shipped **30,000+ PRs** with **4.5 million CI runs** for `GitHub.com`.
- Trains previously limited deployments to ~**15 changes**; merge queue can safely deploy **30+** changes if needed.
- Every month, **500+ engineers** merge about **2,500 PRs** into the large monorepo using merge queue (more than double “a few years ago”).
- Average wait time to ship dropped by **33%**.

**Where it’s available.** Merge queue is available for org-owned public repos on GitHub.com and for repositories on GitHub Enterprise (Cloud or Server), and the blog notes it is generally available.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **GitHub** | The company/product; also the internal engineering org that built merge queue for its own repos. |
| **Pull request (PR)** | A proposed change set that must be reviewed and tested before merging into the base branch. |
| **Monorepo** | A single large repository that hosts many services/components; GitHub’s largest monorepo is the main scaling focus. |
| **`GitHub.com`** | GitHub’s hosted service; the blog reports pre-GA merge-queue scale numbers for this environment. |
| **Inner source** | Org practice where teams contribute across repos like open source, increasing the need for consistent workflows. |
| **Deploy before merge** | GitHub’s workflow where code is deployed first and merged later, requiring safe batching/testing of combined changes. |
| **Train** | GitHub’s older batching mechanism: a special PR that groups multiple PRs to test/deploy/merge together. |
| **Passenger** | A PR included in a train group. |
| **Conductor** | Human operator responsible for starting deployments, handling conflicts, and removing PRs from a train. |
| **Pipeline (old system)** | In GitHub’s pre-merge-queue system, “pipelines” helped manage rollout paths for trains. |
| **Derailed** | GitHub’s term for a train failing (conflict, deployment issue, or removal), blocking everyone in that batch. |
| **Developer Experience (DX)** | How frictionless shipping feels for engineers; GitHub used surveys + metrics to motivate change. |
| **Throughput vs fairness** | Design choice: keep the whole queue moving even if one PR is removed, rather than strictly FIFO fairness. |
| **Merge queue** | GitHub feature that batches queued PRs into temporary merge groups, runs CI, and merges only when checks pass. |
| **Queue** | Ordered waiting area for PRs that are ready to ship, where the system decides grouping and testing order. |
| **Merge group** | A temporary bundle of PRs tested together as a single “candidate” integration state. |
| **Speculative merge** | Testing a hypothetical merge (base + PRs) before updating the real protected branch. |
| **Temporary branch** | Branch created by merge queue representing “base + queued PR(s)” that CI runs against. |
| **Base branch** | The branch you merge into (often `main`); merge queue gates updates to this branch. |
| **Protected branch** | Branch with enforced rules (required checks, review requirements, etc.) to keep it healthy. |
| **Branch protection rules** | GitHub settings that define what must be true (status checks, approvals) before merge is allowed. |
| **Required status checks** | CI checks that must pass before merge; merge queue uses them to gate integration. |
| **GitHub Actions** | GitHub’s CI/CD system used by merge queue to run builds and tests on merge groups. |
| **Conflict** | Git merge incompatibility between PRs or between a PR and updated base branch; merge queue removes conflicting PRs. |
| **Re-form groups** | Merge queue behavior where it rebuilds merge groups after removing failing/conflicting PRs so others can proceed. |
| **GA (general availability)** | Full public release status; the blog notes merge queue is generally available. |
| **GitHub Enterprise** | Paid/self-managed GitHub offerings (Cloud or Server) where merge queue is also available. |
| **Migration (rollout)** | Gradual transition from trains to merge queue across repos, constrained by shipping needs and org training. |
| **Remote-first** | GitHub’s distributed team setup; cited as a reason there’s no long “offline window” to do big transitions. |
| **CI run** | One execution of the test/build pipeline; the blog reports 4.5M CI runs pre-GA as an adoption/scale metric. |
| **Wait time to ship** | Latency from “PR ready” to “change shipped/merged”; reported as 33% lower after merge queue adoption. |

## TL;DR (5 bullets max)

- **📄 GitHub replaced “trains”** (manual grouped PR deployments) with **merge queue**, improving developer experience and throughput in their largest monorepo.
- **📄 Merge queue forms temporary merge groups**, runs CI, and only merges to the protected branch when checks pass; conflicting PRs are detected and removed.
- **📄 At GitHub scale**: 30,000+ PRs shipped and 4.5M CI runs before GA; today ~2,500 PRs/month merged by 500+ engineers into the monorepo; average wait time down 33%.
- **📄 For users**: merge queue relies on **branch protections + required checks**, and it creates temporary branches (e.g., `gh-readonly-queue/{base_branch}`) that CI must test.
- **🧠 Operationally, merge queue is “speculative merging + gated integration testing”**: it optimizes global throughput over strict fairness, and it turns “merge” into a pipeline.

## 1. Prerequisites — concepts you need first

- **Protected branch / branch protection rules**: enforce policies like “required status checks must pass”, “require up-to-date branches”, etc.
- **Required status checks**: CI results that GitHub must see as successful before allowing merge.
- **Integration vs unit tests**:
  - Unit tests validate isolated components.
  - Integration tests validate combinations of changes—critical when many PRs merge quickly.
- **Speculative merge (merge simulation)**: create a temporary merge commit/branch to test “what would happen if we merged PR(s) now”.
- **Flaky tests**: tests that fail nondeterministically; they interact badly with any gating system (merge queue or not).

## 2. The problem

### Context and requirements (functional + non-functional)

GitHub’s challenge: keep the main branch healthy while merging many PRs quickly in a large monorepo with frequent deploys.

- **📄 By 2016, nearly 1,000 PRs/month** were merging into GitHub’s large monorepo.
- **📄 GitHub deploys changes prior to merging them**, and needed a way to group + deploy multiple PRs efficiently.
- **Functional**
  - Merge many PRs/day while keeping `main` green.
  - Test PRs in the context of “latest main + other queued PRs”.
  - Detect conflicts early and avoid blocking everyone behind a bad PR.
- **Non-functional**
  - Reduce human toil (conductors, manual conflict handling).
  - Keep developer experience consistent across repos (not “special monorepo tools”).
  - Minimize downtime during migration (📄 max ~1 hour deployment block).

### Previous architecture and why it broke: trains

- **📄 Trains**: a special PR that grouped multiple “passenger” PRs; a “conductor” started deployment, handled conflicts, and managed removals.
- **📄 Pain points**
  - Trains could include ~15 PRs and frequently “derailed” (deploy issue, conflicts, or removals).
  - Developers could wait **8+ hours** and still be removed due to a conflict.
  - Required GitHub-only tooling and knowledge, diverging from customer workflows.

### Why the new solution is necessary

- **📄 GitHub’s goals (2020)**:
  1. Developers express “ship this” and move on; system does the rest.
  2. A problematic PR shouldn’t block everyone; throughput > fairness.
  3. Consistent automation across services and repos.

## 3. The solution at a glance

```mermaid
flowchart TD
  PR1["PR #101"] --> Q["Merge queue"]
  PR2["PR #102"] --> Q
  PR3["PR #103"] --> Q

  Q --> MG1["Temp merge group branch A\n(#quot;gh-readonly-queue/{base_branch}#quot;-style)"]
  Q --> MG2["Temp merge group branch B\n(next group including more PRs)"]

  MG1 --> CI1["CI required checks"]
  MG2 --> CI2["CI required checks"]

  CI2 -->|All required checks pass| MAIN["Protected base branch (main)"]
  CI2 -->|Conflicts / failures| REQ["Remove PR(s), rebuild groups"]
```

One paragraph: **Merge queue is a gate in front of a protected branch.** Instead of trusting that “PR branch is up-to-date”, it **creates temporary merge-group branches** that represent “base branch + queued PRs”, runs required checks on those branches, and only merges when checks pass (📄). Conflicts/failing PRs get removed so other PRs can continue (📄).

## 4. How it works — step by step

### Running example

You maintain a monorepo with a protected `main` and 200+ merges/day. Three PRs are ready:

- PR #101: updates database migration tool
- PR #102: changes API contract
- PR #103: refactors logging

Individually, all pass CI. But #101 + #102 together might conflict (schema expectations), so you want to test the combined state before merging.

### Merge queue flow (GitHub Docs + GitHub blog)

1. Developer merges normally via PR UI, but because branch protection requires merge queue, the action becomes **“add to queue”** (📄 [GitHub Docs](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/merging-a-pull-request-with-a-merge-queue)).
2. **📄 Once the PR has passed required branch protection checks**, it can be added to the queue ([Docs](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)).
3. **📄 Merge queue creates a temporary branch** containing base branch + this PR and (often) PRs ahead of it in the queue, forming a `merge_group` ([Docs](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)).
4. CI runs on that temporary branch:
  - **📄 GitHub Actions must listen to the `merge_group` event** for required checks, otherwise checks won’t report and the merge will fail ([Docs](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)).
  - **📄 Third-party CI** must trigger on branches with prefix `gh-readonly-queue/{base_branch}` (Docs).
5. If checks pass, the merge queue merges the merge group into the protected base branch (📄 Docs).
6. If checks fail or conflicts appear:
  - **📄 The failing/conflicting PR can be removed**; the queue then rebuilds groups without it and continues (📄 Docs + GitHub blog).

### Sequence diagram (what CI “really tests”)

```mermaid
sequenceDiagram
  participant Dev as Developer
  participant GH as GitHub merge queue
  participant CI as CI (Actions or external)
  participant Main as Protected "main"

  Dev->>GH: Click "Merge when ready" (enqueue)
  GH->>GH: Create merge group branch (base + queued PRs)
  GH->>CI: Trigger checks for merge group (merge_group event)
  CI-->>GH: Report required checks (success/failure)
  alt All checks pass
    GH->>Main: Merge merge group into main
  else Checks fail or conflicts
    GH->>GH: Remove offending PR(s), rebuild group(s)
  end
```

## 5. Deep dive — internals

### 5.1 Temporary merge group branches and the `merge_group` event (📄)

- **📄 GitHub creates temporary branches** to validate queued changes and dispatches a `merge_group` webhook/event (Docs).
- **📄 If you require a GitHub Actions check, you must trigger it with `merge_group`**; otherwise, required checks will never be reported for the merge group (Docs).

Minimal workflow trigger (📄 from Docs):

```yaml
on:
  pull_request:
  merge_group:
```

**🧠 Why this exists**: the commit SHA being validated for merge is not the PR head SHA; it’s a “synthetic” merge-group SHA. If your workflows don’t run on that SHA, branch protection can’t trust the result.

### 5.2 How merge queues increase throughput (📄 + 🧠)

- **📄 Trains were batchy and manual**: one train could block others, and conductors handled conflicts and removals.
- **📄 Merge queue dynamically forms groups**, runs CI, and removes conflicts/failures so others can proceed.
- **🧠 Throughput vs fairness**
  - A strict FIFO queue is fair but fragile: one failing item blocks everything.
  - Merge queue favors overall throughput (📄): remove/skip failing PRs and keep the system moving.

### 5.3 “Require branches to be up to date” vs merge queue (Docs)

- **📄 Docs**: merge queue provides similar safety benefits to “Require branches to be up to date before merging”, but without requiring the author to constantly rebase/merge and wait for checks (Docs).
- **🧠 Intuition**: merge queue centralizes the rebase+retest loop into one system.

### 5.4 Queue knobs that matter in production (📄)

From GitHub Docs on configuring merge queues:

- **Build concurrency**: cap concurrent merge-group builds (1–100). This is a lever for CI load vs merge latency.
- **Merge limits**: min/max number of PRs merged together; useful if each merge triggers deployment.
- **Status check timeout**: how long to wait for CI before assuming failure.
- **Jump to top of the queue**: allowed but causes rebuilds of in-progress PRs due to commit graph break (📄 Docs).

## 6. Scaling & performance math

### 6.1 CI amplification and why grouping helps (📄 + 💭)

- **📄 GitHub shipped 30,000+ PRs with 4.5M CI runs** before merge queue GA.
  - That’s \(\approx 150\) CI runs per PR on average, across multiple workflows and attempts (retries, rebuilds, multiple environments).
- 💭 In a busy repo:
  - If every PR re-runs full CI whenever `main` moves, you can get quadratic behavior under contention.
  - Merge queue tries to reduce wasted work by testing combined states that are actually candidates to merge.

### 6.2 Why a single “bad PR” must not block the system

- **📄 GitHub explicitly optimized for throughput over fairness**.
- 💭 Suppose you merge 200 PRs/day and 2% are conflicting/flaky:
  - If conflicts block the whole line for 30 minutes each, you lose hours/day.
  - If you eject the bad PR and continue, the queue degrades gracefully.

## 7. Design decisions & alternatives

| Approach | Pros | Cons | When to use |
| --- | --- | --- | --- |
| **Merge queue (speculative merge + gated CI)** | High throughput; main stays green; integrates with PR flow (📄) | Requires CI integration (`merge_group`); flaky tests still hurt | Busy protected branches with many contributors |
| **Require up-to-date branches** | Simple concept | Authors constantly rebase and rerun CI | Lower-volume repos; small teams |
| **Trains / release trains** | Batch deploy semantics | Manual toil, derailments, fairness issues (📄) | When you need explicit batch releases and can staff conductors |
| **Bors / batch merge bots** | Similar to merge queue; open-source | Integration effort; varies by ecosystem | OSS repos that want merge-queue behavior |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **Workflows don’t run on merge group** | Required checks “Expected” / missing | Queue stuck; merges never happen | Add `merge_group` trigger (📄 Docs) | CI template + policy checks |
| **Flaky tests** | Intermittent failures | Queue churn; PRs ejected | Retry policy; quarantine flakes | Flake detection, test hermeticity |
| **Conflicting PRs** | Merge group creation fails | PR removed (📄) | Fix/rebase PR, requeue | Better CI for conflicts, smaller PRs |
| **CI capacity saturation** | Long build times | Wait times increase | Increase build concurrency cautiously | Scale runners; split workflows; caching |
| **“Jump to top” abused** | Rebuild storms | Lower throughput | Restrict permission/usage | Process discipline |

Operational advice (🧠):

- Track: queue length, time-in-queue, rebuild rate, ejection reasons, CI duration p95, flaky-test rate.
- Keep a “fast lane” only if justified (otherwise it undermines fairness and causes rebuild storms).

## 9. Critical evaluation

- **Strengths**
  - **📄 Big DX win**: no special ChatOps/labels; integrated into PR UI.
  - **📄 Safer main**: only merge commits that passed required checks in the exact merged state.
  - **📄 Better system-level throughput**: conflicts and failing PRs don’t block everyone.
- **Weaknesses / hidden assumptions**
  - A merge queue is only as good as your required checks: if checks are slow or flaky, the queue will amplify pain.
  - Grouping can hide which PR caused a failure unless you invest in failure attribution tooling.
- **Improvements (💭)**
  - Add automated bisect for failing merge groups to quickly isolate culprit PR (if not already present).
  - Use “partial required checks” + risk-based policies: fast checks first, expensive checks only when likely to merge.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Pitch it as: **a concurrency-control system for merges** that preserves invariants (“main is green”) while maximizing throughput. Then show:

- invariants (required checks, protected branch)
- mechanism (temporary merge groups + CI on synthetic SHA)
- policy (throughput > fairness; eject failures)
- operational knobs (build concurrency, merge limits, timeouts)

### Follow-up questions with model answers

- **Q: Why is `merge_group` required for Actions? (📄)**  
  **A:** The tested commit is a merge-group SHA, not the PR head SHA. Without `merge_group`, the workflow never runs on that SHA, so required checks never report and the queue can’t merge.

- **Q: How do you handle conflicts without blocking the queue? (📄)**  
  **A:** Detect conflicts when forming merge groups; remove the conflicting PR and rebuild groups without it.

- **Q: What is the biggest practical threat to merge-queue velocity?**  
  **A:** Flaky or slow CI. Merge queue centralizes merging through CI gates, so any CI instability becomes system-wide friction.

### Common mistakes

- Turning on merge queue without updating CI triggers.
- Requiring checks that can be skipped by path filters (leading to “waiting for status”).
- Allowing unlimited concurrency, saturating CI and increasing queue time.

## 11. Key insights & reusable patterns

- **Speculative merge + gated CI** is a general pattern: validate the exact state you plan to commit.
- **Eject-on-fail** keeps throughput high when contention is high.
- **A queue is a product**: fairness, latency, and throughput are policy choices, not only technical constraints.

## 12. Common misconceptions

- **“Merge queue eliminates conflicts.”** It detects them earlier and reduces blast radius, but conflicts still exist.
- **“Merge queue means fewer CI runs.”** Not necessarily; it often reduces *wasted* runs by focusing on merge-candidate states, but CI volume can still be large.
- **“It’s only for monorepos.”** Any busy protected branch benefits; monorepos just feel the pain sooner.

## 13. Revision cheat sheet

- **Enable**: protect branch → require merge queue (Docs).
- **CI requirement**: Actions workflows must trigger on `merge_group` (📄).
- **Mechanism**: temp merge-group branches + required checks → merge only if green.
- **Policy**: throughput > fairness; conflicts/failures removed so others proceed (📄).

## 14. Self-test questions

<details><summary>What exact code state should CI validate to keep main green?</summary>
The synthetic merge-group state: base branch plus the queued PR(s) that would be merged next. Testing only the PR head SHA can miss integration failures that occur only after combining changes.</details>

<details><summary>Why is merge queue often better than “require up-to-date branches” for busy repos?</summary>
Because it centralizes the rebase+retest loop. Developers don’t repeatedly update branches and rerun CI; the queue tests merge candidates against the latest base + other queued PRs.</details>

<details><summary>What’s the first place you look if merge queue is stuck on “waiting for status checks”?</summary>
Confirm required workflows run for the `merge_group` event (Actions) or for `gh-readonly-queue/{base_branch}` branches (external CI). If they don’t trigger, checks will never report.</details>

## References

- [How GitHub uses merge queue to ship hundreds of changes every day](https://github.blog/engineering/engineering-principles/how-github-uses-merge-queue-to-ship-hundreds-of-changes-every-day/)
- [GitHub Docs: Managing a merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)
- [GitHub Docs: Merging a pull request with a merge queue](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/merging-a-pull-request-with-a-merge-queue)
- [GitHub Docs: Troubleshooting required status checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)
