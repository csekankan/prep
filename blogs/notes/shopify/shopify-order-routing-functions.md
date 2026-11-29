# Shopify Smart Order Routing with Shopify Functions — Explained

> **Source:** [Creating a Flexible Order Routing System with Shopify Functions](https://shopify.engineering/creating-a-flexible-order-routing-system-with-shopify-functions) · Shopify Engineering · Apr 13, 2023  
> **Related sources used:**  
> - Shopify Functions (concepts + anatomy): [Function APIs (2026-10)](https://shopify.dev/docs/api/functions/2026-10)  
> - Shopify Functions (resource limits): [Function APIs (2026-01) — “Limitations”](https://shopify.dev/docs/api/functions/2026-01)  
> - Shopify Functions (instruction metering): [Optimize instruction counts](https://shopify.dev/docs/apps/build/functions/optimize-instruction-counts)  
> - Shopify Functions (errors + monitoring): [Monitoring and handling errors in production](https://shopify.dev/docs/apps/build/functions/monitoring-and-errors)  
> - (Optional deeper context) Metro bundler startup tradeoffs referenced in this note: [Optimizing JavaScript loading](https://reactnative.dev/docs/optimizing-javascript-loading)  
> **Access notes:** Fully accessible via the source URL above. Images are referenced but not required for understanding.  
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Shopify’s Fulfillment team explains how they rebuilt “order routing” (choosing *which* inventory location should fulfill an order) to be far more flexible, and how they used (and “dogfooded”) **Shopify Functions** to let merchants eventually add their own routing logic.

**What “order routing” means in Shopify.** When a buyer places an order, Shopify must pick a fulfillment location (warehouse, store, basement stockroom). If a merchant has only one location, this is trivial. If they have many, the decision needs to reflect real business constraints, not just “closest distance.”

**Why routing is inherently multi-factor.** The blog lists example questions merchants care about:
- Which locations have sufficient inventory?
- Can I ship all items together from one location (avoid split shipments)?
- Can I ship from a warehouse in the buyer’s country?
- Can I prioritize some locations over others (e.g., warehouses before stores)?

**What existed before (and why it wasn’t enough).** Before “smart order routing,” merchants could only configure a **prioritized list of locations**. Shopify’s routing algorithm tried to ship all items from one location when possible; if multiple locations satisfied that, Shopify used the priority list to break ties.

This was “one-size-fits-all.” It couldn’t express very different merchant strategies (small business vs multi-warehouse enterprise) without turning routing into a complex, hardcoded mess.

**Shopify’s goal.** Provide flexibility *and* keep it easy to configure in the Admin UI, so merchants can customize routing without having to build an external system.

**The new ingredient: routing rules.** Shopify introduced **routing rules**:
- A routing rule is a function that takes the order + candidate locations and outputs a **ranking** of locations for one criterion.
- Shopify “formalized the earlier questions” into default routing rules (e.g., “stay within the destination market” = prefer same-country locations).
- Merchants can select rules and order them in the Admin UI to define priority (rule order matters).

**How a single rule behaves (their concrete model).** If a merchant adds a “proximity to buyer” rule:
- all eligible locations are ranked,
- the best location gets rank **0**,
- the next best gets **1**, etc.

**Composing rules (the core idea).** Each selected rule runs **independently** and produces its ranking. The merchant chooses the **order** of rules in the UI (most important first).

**What happens when rules tie: the reducer.** Shopify added a tie-breaker step called the **reducer**:
1. Look at Rule 1’s ranking. If exactly one location is ranked 0, that’s the answer.
2. If multiple locations tie at rank 0, keep only those tied locations and consult Rule 2’s ranking to break the tie (choose the location with the lower rank number).
3. Repeat with Rule 3, etc., until the tie is broken (or you run out of rules).

**Why this is better than the old approach.** The old system was a tightly coupled nested-loop algorithm. Debugging required deep domain context. The new approach separates the problem into explicit stages and makes intermediate outputs inspectable (“which rule caused this location to win?”).

**How Shopify used Shopify Functions (and why).** Shopify wanted eventual extensibility: merchants should be able to bring their own special “homemade almond milk” rules, not just Shopify’s built-ins. They used **Shopify Functions** as the extension mechanism:
- A Shopify Function is compiled to a **WebAssembly (Wasm) module** and “plugs into” Shopify servers.
- A function has **input** (shaped by a GraphQL query), **logic** (merchant/dev code), and **output** (a standardized schema).

**Dogfooding.** Shopify built its own default routing rules as **Shopify Functions** and installed them on merchants’ stores—using the same mechanism they intended to expose to external developers.

**Default rules they shipped (powered by functions).** Shopify built **three** default routing rules using functions written in **Rust**:
1. **Ship from closest location**: prefer proximity to destination address.
2. **Stay within the destination market**: prefer same-country as the destination address.
3. **Ranked locations**: allow merchants to prioritize locations or groups of locations (e.g., warehouses first). (One function can power multiple UI rules.)

**A key engineering decision: the pipeline pattern.** When rebuilding routing, Shopify adopted the **pipeline pattern**:
- break the overall algorithm into discrete steps,
- each step does one overarching thing (prepare input → run rules → reduce results → produce output),
- each step’s output is available to later steps.

They describe this as improving readability, separation of concerns, and debugging compared to the old nested-loop approach.

**What’s next (as stated).** Shopify calls this “stage one” of smart order routing: routing rules + Functions + pipeline. Next they plan to push further on extensibility by letting developers build additional, potentially more complex rules for merchants.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Shopify** | Commerce platform; in this note it’s the system deciding which merchant location fulfills an order. |
| **Order routing** | The decision process that chooses which inventory location should fulfill/ship an order. |
| **Fulfillment** | The process of shipping items to the buyer from a chosen location (warehouse/store). |
| **Inventory location / location** | A place that holds stock and can fulfill orders (warehouse, store, etc.). |
| **Eligible locations / candidate set** | The subset of locations that *can* fulfill (e.g., have inventory, can ship to destination). |
| **Split shipment** | Fulfilling different items in the same order from different locations; often avoided due to cost/UX. |
| **Destination market** | Typically the buyer’s country/market; used as a routing preference (stay in-country if possible). |
| **Smart order routing** | Shopify’s more flexible routing system based on composable routing rules rather than one fixed algorithm. |
| **Routing rule** | A function that ranks (or filters) locations by one criterion (distance, market, merchant preference). |
| **Ranking** | Ordering candidates from “best” to “worst” for a rule; Shopify uses numeric ranks (0 = best). |
| **Rank 0** | Shopify’s convention for “best” location under a rule; ties happen when multiple locations get rank 0. |
| **Tie / tie-breaking** | Case where multiple locations are equally best under a rule; requires an additional rule to decide. |
| **Reducer** | Shopify’s tie-breaker that processes rule rankings in priority order to select a single best location. |
| **Ordered rules** | Merchant-selected rule ordering where earlier rules have higher priority during reduction. |
| **Admin UI** | Shopify admin settings surface where merchants configure routing rules and their order. |
| **Extensibility** | Ability for merchants/developers to add custom routing logic beyond Shopify’s built-in rules. |
| **Dogfooding** | Shopify building/using its own product (Shopify Functions) internally to validate it before/while shipping externally. |
| **Shopify Functions** | Shopify’s plugin system where custom logic runs on Shopify servers, compiled to Wasm with defined inputs/outputs. |
| **WebAssembly (Wasm)** | Sandboxable bytecode format used to run untrusted extension logic safely and portably on Shopify’s servers. |
| **Wasm module** | The compiled artifact containing the function code that Shopify executes. |
| **Rust** | Systems programming language Shopify used for these routing-rule functions; compiles well to Wasm with good performance. |
| **Function input** | The data passed into a Shopify Function, shaped by a GraphQL query (order, locations, inventory). |
| **GraphQL query** | Declarative query used to define what data Shopify will fetch and pass into the function as input. |
| **Function output schema** | The standardized shape a function must return so Shopify can consume results predictably. |
| **Pipeline pattern** | Design pattern where an algorithm is decomposed into sequential steps with clear inputs/outputs per step. |
| **Separation of concerns** | Keeping steps isolated (prepare input vs run rules vs reduce) so code is easier to read and debug. |
| **Core path / latency-sensitive path** | Critical request path where extra variability/slow code would directly hurt checkout/fulfillment performance. |
| **Sandbox** | Isolation boundary that limits what extension code can do (resources, APIs), improving safety and predictability. |
| **Instruction metering** | Mechanism that counts executed Wasm instructions and stops execution if a limit is exceeded. |
| **Instruction count limit (11M)** | Related-doc constraint cited in the note: for carts ≤200 lines, Shopify allows up to ~11 million Wasm instructions. |
| **Linear memory (10 MiB)** | Wasm memory model + related-doc constraint cited in the note: fixed-size memory available to the function. |
| **Module size (256 KiB)** | Related-doc constraint cited in the note: maximum compiled Wasm module size. |
| **`InstructionCountLimitExceededError`** | Error thrown when a Shopify Function exceeds its Wasm instruction budget. |
| **\(O(L)\), \(O(L \log L)\)** | Complexity targets referenced in the note, where \(L\) is number of cart lines/locations; needed to stay within caps. |

## TL;DR (5 bullets max)

- **📄 From the source:** Shopify replaced a “one-size-fits-all” location selection algorithm with **ordered “routing rules”** that each rank eligible locations; a **reducer** breaks ties rule-by-rule.  
- **📄 From the source:** Shopify **dogfooded Shopify Functions** by implementing Shopify’s default routing rules as **Wasm functions (written in Rust)** that run on Shopify servers.  
- **🧠 Engineering knowledge:** Using **Wasm** as the extension format gives a practical plugin contract: strong sandboxing, portability, and **resource limits** that make untrusted code safer to run in a latency-sensitive core path.  
- **📄 From related docs:** Shopify Functions runs with **hard caps** (for example up to **11M Wasm instructions** for carts ≤200 lines; fixed **256 KiB module** and **10 MiB linear memory**), so rule design must be \(O(L)\) or \(O(L \log L)\) with tight constants.  
- **🧠 Engineering knowledge:** The architecture is a reusable pattern: **(1) gather candidate set → (2) run independent scorers → (3) stable tie-breaking reducer**, which scales better than nested loops and makes new rules easy to add.

## 1. Prerequisites — concepts you need first

- **Order routing**
  - **🧠 Engineering knowledge:** Given an order and a set of inventory locations, “order routing” chooses where to fulfill from. The hard part isn’t just distance; it’s inventory availability, split shipments, customs/country rules, and merchant preferences.

- **Ranking vs filtering**
  - **🧠 Engineering knowledge:** A “routing rule” can either:
    - filter out ineligible locations, or
    - **rank** eligible ones (score/sort), which enables composability across multiple rules.

- **WebAssembly (Wasm) module**
  - **🧠 Engineering knowledge:** Wasm is a low-level bytecode designed to run in a sandboxed VM. It has **linear memory**, explicit imports/exports, and a well-defined instruction set.

- **Shopify Functions (execution model)**
  - **📄 From the source (Shopify Functions docs):** You define an **input GraphQL query**; Shopify runs that query and passes the resulting JSON to your function; the function returns a standardized output object defined by the Function API schema.  
  - **📄 From the source (Shopify Functions docs):** You can implement functions in languages that compile to Wasm; **Rust is recommended** for performance and to stay within limits.

- **Instruction metering**
  - **📄 From related docs:** Shopify counts **every Wasm instruction** executed by a function module; for carts up to 200 lines the limit is **11 million instructions**, and for larger carts the limit scales with line count. Exceeding the limit triggers `InstructionCountLimitExceededError`.

## 2. The problem

- **📄 From the source: what existed before**
  - Merchants could configure only a **prioritized list of locations**.
  - Shopify’s algorithm tried to ship all items from a single location when possible, and used the priority list to break ties.

- **📄 From the source: why it broke down**
  - Merchants’ fulfillment setups vary widely (single-location, multi-store, multi-warehouse, cross-border).
  - Merchants need to encode business-specific constraints (examples from the blog):
    - ship from a location with sufficient inventory,
    - ship all items together if possible,
    - stay within the destination market (country),
    - prioritize particular locations.

- **🧠 Engineering knowledge: the hidden requirement**
  - Order routing is a **core path**. Any extensibility mechanism must be:
    - safe to run at scale (sandbox),
    - predictable in latency (resource caps),
    - debuggable (separable rule outputs),
    - evolvable (new rules without rewriting the whole algorithm).

## 3. The solution at a glance

```mermaid
flowchart TD
  A["Order routing request"] --> B["Build candidate locations (eligible set)"]
  B --> C["Run Rule 1 (Function): rank locations"]
  B --> D["Run Rule 2 (Function): rank locations"]
  B --> E["Run Rule 3 (Function): rank locations"]
  C --> R["Reducer: break ties in rule order"]
  D --> R
  E --> R
  R --> O["Chosen location (or ordered shortlist)"]
```

**📄 From the source:** Shopify models routing as a set of **routing rules** (each produces a ranking) plus a **reducer** (tie-breaker) and implements the default rules as **Shopify Functions**. The whole routing algorithm is implemented with the **pipeline pattern** for readability and debuggability.

## 4. How it works — step by step

### Running example (consistent through the note)

**💭 Assumption / hypothetical:** A merchant has 3 locations:
- `L1`: Toronto (CA), has all items, 25 km from buyer
- `L2`: Vancouver (CA), has all items, 3,300 km from buyer
- `L3`: Buffalo (US), has all items, 160 km from buyer

Buyer destination is **Toronto, Canada**.

Merchant configures routing rules (in this order):
1) **Stay within destination market** (country match)  
2) **Ship from closest location** (distance)  
3) **Ranked locations** (merchant preference list)

### Step-by-step flow

1. **Build the eligible candidate set**
   - **📄 From the source:** Routing considers “all possible locations” as candidates, then rules rank them.
   - **🧠 Engineering knowledge:** “Eligible” typically means the location can fulfill the order (inventory, shipping constraints, etc.). This is the right place for filtering; ranking should assume the set is already feasible.

2. **Run each routing rule independently**
   - **📄 From the source:** Each rule runs independently and returns a ranking of the eligible locations.
   - **📄 From the source:** Shopify built three default rules backed by three Rust functions:
     - ship from closest location
     - stay within destination market
     - ranked locations (one function powers two variants)

3. **Interpret each rule’s ranking**
   - **📄 From the source:** Each rule returns ranks \(0, 1, 2, …\) where **rank 0 is best**.
   - In our example:
     - Rule 1 (stay in country): `L1=0, L2=0, L3=1`
     - Rule 2 (closest): `L1=0, L3=1, L2=2`
     - Rule 3 (merchant preference): assume `L2` preferred: `L2=0, L1=1, L3=2`

4. **Reduce (tie-break) using rule order**
   - **📄 From the source:** The reducer selects the best location by breaking ties using the next rule’s ranks.
   - Reducer execution:
     - After rule 1: best set is `{L1, L2}` (both rank 0).
     - Use rule 2 to break tie between `{L1, L2}` → rule 2 ranks `L1` better than `L2`.
     - Output is `L1`.

### Sequence diagram (rule execution + reducer)

```mermaid
sequenceDiagram
  autonumber
  participant OR as Order routing service
  participant P as Pipeline step: Build candidates
  participant F1 as Function: rule 1
  participant F2 as Function: rule 2
  participant F3 as Function: rule 3
  participant RD as Reducer

  OR->>P: Produce eligible locations + order context
  P-->>OR: Candidates = [L1, L2, L3]
  OR->>F1: Run (candidates, destination, ...)
  OR->>F2: Run (candidates, destination, ...)
  OR->>F3: Run (candidates, merchant prefs, ...)
  F1-->>OR: Ranks (0 best)
  F2-->>OR: Ranks (0 best)
  F3-->>OR: Ranks (0 best)
  OR->>RD: Reduce ranks in rule order
  RD-->>OR: Best location = L1
```

## 5. Deep dive — internals

### 5.1 Pipeline pattern: why it matters in routing

**📄 From the source:** Shopify rebuilt order routing using the **pipeline pattern**, splitting the work into discrete steps such as preparing input, running rules, reducing results, and producing an output.

**🧠 Engineering knowledge: the real benefit**
- Routing logic tends to devolve into nested loops (“try location A… else B… else C…”) with special cases.
- A pipeline gives you:
  - clearer stage boundaries (candidate building vs scoring vs tie-breaking),
  - isolated unit tests per step,
  - observability per stage (latency, errors, rule outputs).

### 5.2 “Routing rules” as a composable scoring model

**📄 From the source:** A routing rule “determines how we rank all possible locations” given some parameter.

**🧠 Engineering knowledge: designing rules that compose well**
- Rules should be **monotonic preferences** where possible (lower rank = better).
- Avoid rules that depend on the outcomes of other rules (keep them independent), because interdependent rules are hard to reason about and can introduce cycles.
- Prefer returning:
  - either a total order (unique ranks), or
  - a partial order with ties (same rank for multiple locations).

### 5.3 Reducer: a deterministic tie-breaker over independent rankings

**📄 From the source:** Reducer logic:
- If rule 1 yields a single rank-0 location → return it.
- If multiple locations tie at rank 0 → restrict to those, then consult the next rule; pick the one with the lower rank number; repeat until resolved.

**🧠 Engineering knowledge: why this is stable**
- This implements a **lexicographic** ordering over rule ranks:
  - compare by rule 1 rank; if equal compare by rule 2; etc.
- It matches merchant mental models because rule ordering in UI becomes ordering in computation.

**💭 Assumption / hypothetical: reducer pseudocode**

```python
def reduce_locations(candidates, rule_rankings_in_order):
    tied = set(candidates)
    for ranking in rule_rankings_in_order:
        best_rank = min(ranking[l] for l in tied)
        tied = {l for l in tied if ranking[l] == best_rank}
        if len(tied) == 1:
            return next(iter(tied))
    # If still tied after all rules, pick a deterministic fallback:
    return deterministic_fallback(tied)
```

**🧠 Engineering knowledge: you need a final deterministic fallback**
- If all rules tie (common when rules are coarse), you must still choose:
  - “lowest location id,” “first in sorted list,” or “merchant priority list” as the last rule.
- Determinism matters for:
  - reproducible debugging,
  - avoiding “flapping” between locations for identical orders.

### 5.4 Shopify Functions as the extension mechanism (Wasm + GraphQL input)

**📄 From the source:** Shopify used Shopify Functions so developers could provide custom routing rules compiled into Wasm and “plug it into our servers.”

**📄 From related docs (Function APIs):**
- Functions have a **GraphQL input query**; Shopify executes it and passes JSON input to the function.
- The function returns output matching the Function API schema.
- Rust is recommended and “strongly preferred” for performance under limits.

#### What the Shopify Functions model buys you (staff-level reasoning)

- **🧠 Engineering knowledge: sandboxing**
  - Wasm runs inside a constrained VM with no ambient OS access (by default). This is a safer primitive than “let arbitrary JS run on our servers.”

- **📄 From related docs: resource limits**
  - **Fixed limits** (all functions):
    - compiled binary size: **256 KiB**
    - runtime linear memory: **10 MiB**
    - logs written: **1 kB (truncated)**
  - **Dynamic limits** (scale with cart lines; for ≤200 lines):
    - instruction count: **11M**
    - input: **128 kB**
    - output: **40 kB**

- **🧠 Engineering knowledge: predictable latency**
  - Instruction metering is a CPU proxy.
  - Tight memory caps reduce GC/allocator blowups.
  - Together, they prevent one tenant’s rule from blowing up p95/p99 in a shared multi-tenant service.

#### Instruction limits change how you implement “simple logic”

**📄 From related docs:** Instruction counts increase with:
- larger input query / more fields,
- more cart lines,
- loops, string manipulation, memory allocation, logging,
- language/runtime choice (Rust vs JavaScript-in-Wasm runtime).

**🧠 Engineering knowledge: implications for routing rules**
- Avoid \(O(L^2)\) patterns like nested “for each location, scan all line items again” if input includes many items/locations.
- Prefer:
  - precomputed maps (hash map of location → stock status),
  - one-pass scoring,
  - stable partial sorts when only top-k is needed.

### 5.5 Important nuance: Shopify Functions vs “Shopify-built functions used internally”

**📄 From the source:** Shopify’s routing rule functions return a ranking payload “that we defined” for this product feature.

**🧠 Engineering knowledge:** That means:
- This isn’t necessarily one of the public Function APIs you can install today (like discounts or checkout validations).
- But it uses the same *platform primitives* Shopify Functions provides: Wasm execution + typed input/output + limits.

When explaining this in interviews, separate:
- “Shopify Functions as a platform capability” (documented), from
- “Order routing rule extension points” (product-specific; may evolve).

## 6. Scaling & performance math

### 6.1 Complexity of ranking + reducing

Let:
- \(L\) = number of eligible locations
- \(R\) = number of rules

If each rule sorts locations by a score, naive cost is:
\[
O(R \cdot L \log L)
\]

**🧠 Engineering knowledge:** Often you can make rules \(O(L)\) by returning a score and letting a single final sort happen once, but Shopify’s design (independent ranks per rule + reducer) intentionally keeps rule semantics separate. You can still optimize:
- keep ranks as small integers,
- avoid heavy string work,
- avoid copying large structures in Wasm memory.

### 6.2 Instruction budget as a performance envelope

**📄 From related docs:** For carts ≤200 lines: max **11M instructions**.

**💭 Assumption / hypothetical:** Suppose an order routing function processes:
- \(L = 50\) locations,
- reads minimal input,
- does a simple \(O(L)\) score with a few numeric ops and comparisons.

This is likely safe. But a poorly designed rule might:
- parse long strings,
- allocate heavily,
- do nested scans \(O(L \cdot \text{lines})\),
and can hit instruction or memory limits.

### 6.3 10× / 100× scaling considerations

- **10× more locations per merchant**
  - Reducer stays cheap (\(O(R \cdot L)\)).
  - Rule execution dominates; keep each rule strictly linear or near-linear.

- **100× more configuration complexity**
  - **📄 From related docs:** input size is capped (128 kB for ≤200 lines). Complex config must be compact (avoid large JSON blobs).
  - Use structured config (small enums, ids) over verbose text.

- **Multi-tenant fairness**
  - **🧠 Engineering knowledge:** instruction metering acts as a fairness mechanism across tenants. But you still need:
    - timeouts,
    - per-merchant isolation (at least logically),
    - rate limits around function invocations.

## 7. Design decisions & alternatives

### 7.1 Why Wasm Functions (vs scripting languages)

| Option | Pros | Cons |
|---|---|---|
| **Wasm sandbox (Shopify Functions)** | Strong isolation + portability; metered compute; typed I/O; supports Rust performance | Needs tooling (build, schema, replay); debugging is different vs server code |
| **Server-side plugins in Ruby/JS** | Easy dev; easy introspection | Harder sandboxing; harder multi-tenant safety; unpredictable perf |
| **Rule DSL (declarative)** | Easy to validate; safe execution | Hard to express “custom” logic; DSL creep |
| **Feature flags + built-in rules only** | Operationally simplest | Doesn’t meet extensibility needs |

### 7.2 Reducer strategy alternatives

| Strategy | Description | When it’s better |
|---|---|---|
| **Lexicographic reducer (Shopify)** | rule order is tie-break order | Best when merchants set explicit priorities |
| **Weighted sum** | score = \(w_1 s_1 + …\) | Best when rules are commensurable, can be normalized |
| **Pareto / dominance** | choose non-dominated | Best for “tradeoff exploration,” not single choice |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Rule exceeds instruction limit | `InstructionCountLimitExceededError` | Rule result missing; routing might fall back or fail | Fall back to simpler rule set | Keep input small; avoid nested loops; measure instructions locally |
| Rule exceeds memory | `LinearMemoryLimitExceededError` | Same as above | Same | Avoid big allocations; prefer numeric scoring |
| Rule output invalid | `InvalidOutputError` | Incorrect routing or failure | Reject + fallback | Strict schema + tests |
| Rule crashes | `RuntimeError` | Routing degraded | Retry? likely not (deterministic crash) | Integration tests; replay inputs; canary rollouts |
| All rules tie | Reducer can’t pick | Flapping or non-determinism | Deterministic fallback | Always include a final stable rule |
| Config too large | input/output limits | Merchant can’t save config or function fails | Trim config | Validate config size; compress config representation |

**📄 From related docs:** Shopify provides production monitoring and an explicit error taxonomy for function execution, and recommends measuring instruction counts in CI/tests.

## 9. Critical evaluation

- **Strengths**
  - **📄 + 🧠:** Clear, composable architecture: independent rule evaluators + deterministic reducer.
  - **🧠:** Pipeline steps isolate complexity and make the system easier to debug for non-domain experts.
  - **📄 (via docs):** Wasm + strict limits is a credible way to safely run extensible logic in a core commerce path.

- **Weaknesses / hidden assumptions**
  - **🧠:** Ranking-only rules assume the candidate set is already feasible; if feasibility itself is complex, filtering must be carefully handled upstream.
  - **🧠:** The reducer is sensitive to rule ordering UX; changing UI semantics can silently change outcomes.
  - **🧠:** Resource limits force “simple” rules; merchants wanting complex optimization (multi-objective routing, cost curves) might hit ceilings.

- **Improvements (generic)**
  - **🧠:** Add per-rule observability: top-k rankings + instruction count + elapsed time to debug regressions.
  - **🧠:** Offer a “simulation mode” where merchants replay historical orders against rule sets to see routing diffs before enabling.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Frame it as **plugin sandbox design in a latency-sensitive core path**.
- State the key insight: **turn routing into independent ranking functions + a deterministic reducer**.
- Call out the safety envelope: **Wasm + resource limits + typed input/output**.

### Follow-up questions with model answers

- **Q: Why independent rankings instead of a single monolithic scoring function?**  
  **A:** Independence makes rules reusable and testable; merchants can reorder them; debugging is easier because each rule output is explainable.

- **Q: Why use Wasm instead of letting merchants run JavaScript?**  
  **A:** Wasm offers a stronger sandbox and predictable performance. Instruction and memory caps bound worst-case latency and prevent noisy-neighbor issues.

- **Q: What’s the main scaling bottleneck?**  
  **A:** Total rule execution cost across all candidates. Complexity should be near-linear in number of eligible locations and cart lines, or you risk hitting instruction limits and pushing up p95 latency.

### Common mistakes

- Mixing filtering and ranking inside each rule, leading to inconsistent candidate sets per rule.
- Implementing rules with nested scans or heavy string processing and then being surprised by instruction limits.
- Not having a deterministic final tie-breaker, causing flapping.

## 11. Key insights & reusable patterns

- **Candidate-set → scorers → reducer** is a general-purpose extensibility pattern for decisions (routing, ranking, scheduling, policy).
- **Resource-bounded plugins** (Wasm + metering) let you safely expose extensibility in shared infrastructure.
- **Lexicographic reduction** maps cleanly to “ordered preferences” UIs.

## 12. Common misconceptions

- “Wasm makes plugins automatically fast.”  
  **🧠:** Wasm provides the sandbox format; performance still depends on algorithmic complexity, allocations, and input size.

- “If it compiles, it’s safe to run.”  
  **📄 (via docs):** Shopify still enforces strict runtime caps (instruction/memory/output) and can terminate the function.

## 13. Revision cheat sheet

- **Core architecture:** build eligible candidates → run ordered routing rules → reducer breaks ties rule-by-rule.
- **Reducer behavior:** pick rank-0; if tie, consult next rule; must end with deterministic fallback.
- **Shopify Functions envelope (≤200 cart lines):** **11M instructions**, **128 kB input**, **40 kB output**; fixed **256 KiB module**, **10 MiB memory**.
- **Implementation hint:** keep rules \(O(L)\) / \(O(L \log L)\), avoid heavy parsing, and measure instruction counts early.

## 14. Self-test questions

Q1: Why does Shopify’s reducer make rule ordering in the UI especially important?
<details><summary>Answer</summary>
Because the reducer breaks ties using the next rule in the configured order. Reordering rules changes outcomes even when each rule implementation is unchanged.
</details>

Q2: What practical production problem do instruction limits solve in a multi-tenant plugin system?
<details><summary>Answer</summary>
They bound worst-case CPU work per invocation so a single tenant’s “bad” or expensive rule can’t monopolize shared compute and blow up p95/p99 latency for everyone.
</details>

Q3: If every rule returns a ranking, where should eligibility filtering (inventory feasibility, shipping constraints) ideally happen?
<details><summary>Answer</summary>
Upstream, when constructing the candidate set. Then rules can focus on preference ranking rather than mixing feasibility with preference logic.
</details>

Q4: What is a simple deterministic fallback if all rules tie?
<details><summary>Answer</summary>
Choose the smallest stable identifier (for example location id), or ensure the last rule is a stable merchant priority list so ties are resolved deterministically.
</details>

## References

- Shopify Engineering: [Creating a Flexible Order Routing System with Shopify Functions](https://shopify.engineering/creating-a-flexible-order-routing-system-with-shopify-functions)  
- Shopify.dev:
  - [Function APIs (2026-10)](https://shopify.dev/docs/api/functions/2026-10)
  - [Function APIs (2026-01) — Limitations](https://shopify.dev/docs/api/functions/2026-01)
  - [Optimize instruction counts](https://shopify.dev/docs/apps/build/functions/optimize-instruction-counts)
  - [Monitoring and handling errors in production](https://shopify.dev/docs/apps/build/functions/monitoring-and-errors)
