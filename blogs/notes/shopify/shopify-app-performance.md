# Improving Shopify App’s Performance (React Native) — Explained

> **Source:** [Improving Shopify App’s Performance](https://shopify.engineering/improving-shopify-app-s-performance) · Shopify Engineering · Mar 5, 2024  
> **Related sources used:**  
> - React Native startup/loading: [Optimizing JavaScript loading](https://reactnative.dev/docs/optimizing-javascript-loading)  
> - Metro transformer options (`inlineRequires` semantics): [Configuring Metro](https://metrobundler.dev/docs/configuration/)  
> - React Navigation inactive screen behavior (`freezeOnBlur` → `inactiveBehavior`): [Upgrading from 7.x (React Navigation 8)](https://reactnavigation.org/docs/8.x/upgrading-from-7.x/)  
> - React Native New Architecture performance context (JSI + automatic batching): [New Architecture is here](https://reactnative.dev/blog/2024/10/23/the-new-architecture-is-here)  
> - Shopify’s list virtualization internals (background for FlashList): [FlashList v2](https://shopify.engineering/flashlist-v2)  
> - Restyle performance discussion (background): [`Shopify/restyle` PR #220](https://github.com/Shopify/restyle/pull/220)  
> **Access notes:** Fully accessible via the source URL above. Some implementation details (internal dashboards, internal components) are described at a high level and aren’t publicly reproducible.  
> **Reading time:** ~60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Shopify’s mobile engineers describe a year-long “performance program” for the Shopify merchant app after a React Native migration regressed speed. Their approach is deliberately practical: set concrete percentile targets, build dashboards, bucket the root causes, then apply a series of high-leverage fixes that mostly boil down to **do less work on the critical path** and **reuse work via caching**.

### Where they started and what they targeted (all reported numbers)
- At the beginning of 2023, they noticed the app’s performance had decreased during migration to **React Native**. (📄)
- They set user-facing goals that ignore “tech stack excuses”:  
  - **critical screens** should load **under 500 ms (P75)**  
  - **app launch** should be **under 2 s (P75)** (📄)
- Baseline at the time:  
  - screen loads **P75 ≈ 1400 ms**  
  - app launch **P75 ≈ 4 s** (📄)

They built internal real-time dashboards (filterable by device model, OS version, etc.) to validate each change and to stop regressions from sneaking back in. (📄)

### Their diagnosis: most issues fall into three buckets
1. **Doing necessary work at the wrong time** (especially rendering offscreen content before the first paint). (📄)
2. **Doing unnecessary work** (wasteful repeated work, excessive allocations, background churn). (📄)
3. **Not leveraging cache enough** (showing network-limited loading states when local cached data could have been shown immediately). (📄)

### What they changed (step by step, with the concrete tactics and deltas)

1. **Cut the first paint cost by not rendering offscreen UI**
   - They point out a simple mobile fact: the UI paints **60 times per second**, so anything you render outside the viewport delays “first visible content.” (📄)
   - They built `LazyScrollView`, powered by **FlashList**, so the first render only draws what’s visible; the rest is computed later. (📄)
   - **Reported result:** this conversion reduced load times by **as much as 50%** on some screens. (📄)

2. **Stop blocking the Home screen on data the user can’t see yet**
   - Their Home screen waited for multiple queries; they changed it so they don’t wait for queries that only affect below-the-fold content. (📄)

3. **Virtualize lists everywhere (including horizontally)**
   - They found horizontal lists with **10–20 items** rendered via `ScrollView` or `FlatList` were doing a lot of useless work because only ~3 items were visible. They switched to FlashList. (📄)
   - They made a bigger structural decision: **rewrite every screen as a list**, even small ones, so “only render what’s visible” becomes the default instead of an optimization you remember to apply occasionally. (📄)
   - They built tools on top of FlashList called `ListSource` to render only what’s visible and to update only necessary components via memoization. (📄)

4. **Reduce cold start work with Metro `inlineRequires`**
   - They enabled `inlineRequires: true` in `metro.config.js` and saw a **17%** launch-time improvement. (📄)
   - They explicitly call out that this was surprising because inline requires can be overlooked since Hermes became common—so they encourage others to check their config. (📄)

5. **Fix slow native-module initialization**
   - They found a native module that took a long time to initialize; fixing it significantly reduced launch time. (📄)

6. **Stop doing unnecessary background work**
   - They saw backstack screens being updated for no reason (hybrid navigation: React Navigation + native navigation). They introduced an automatic “freeze anything in the background” behavior. (📄)
   - **Reported result:** navigation time improved by **up to 70%** for some screens. (📄)

7. **Reduce repeated overhead in styling and state updates**
   - They sped up the **Restyle** library by **5–10%** by reducing object creation; they got Restyle’s overhead relative to vanilla components to **under ~2%**. (📄)
   - They enabled batched state updates via custom code. **Reported result:** **~15% average** screen load improvement, **up to ~30%** for some screens, especially those doing many tiny bridge requests. (📄)

8. **Make cache-first behavior pay off for most users**
   - They load from cache first and fetch from network in parallel, arguing cache is often “relevant enough” for frequent users. (📄)
   - They started tracking cache misses/hits and found only **~50%** of users loaded from cache first. (📄)
   - Fixing a **GraphQL cache** issue increased cache hits by **20%**. (📄)
   - They added cache **pre-warming** at common trigger points. **Reported result:** for key screens, **as much as 90% of merchants** now see cached data first. (📄)

### Final outcome (all reported numbers)
- App launch (P75) is **44% faster**. (📄)
- Screen load times (P75) reduced by **59%**. (📄)

Their conclusion: performance improvement is not a one-time task; it’s a continuous discipline requiring measurement, iteration, and ongoing monitoring. (📄)

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Shopify | The company and engineering team building the merchant mobile app discussed in the blog. |
| Shopify merchant app | The mobile app used by merchants to run their store, view analytics, manage orders, etc. |
| React Native (RN) | A framework that renders mobile UI using a JS runtime + native components; Shopify migrated parts of the app to RN. |
| Migration | Moving the app from an older/native stack toward React Native, which initially regressed performance. |
| Performance program | A long-running initiative with explicit targets, dashboards, and repeated iterations (not a one-off optimization). |
| Launch time | Time from tapping the app icon to first usable UI; measured as P75 in the blog. |
| Critical screens | The most important screens users hit frequently; Shopify set a P75 target for these specifically. |
| P75 (75th percentile) | The latency value under which 75% of sessions fall; used as the primary success metric in the blog. |
| ms / s | Milliseconds and seconds; the units used for launch/screen latency targets and baselines. |
| Real-time dashboards | Internal monitoring dashboards used to track performance metrics live and slice by device/OS. |
| Device model / OS version slicing | Segmenting measurements by phone model and operating system to find device-specific regressions. |
| Viewport | The visible area of the screen; rendering outside it delays first paint without benefiting the user immediately. |
| 60 FPS paint budget | The blog’s reminder that typical devices repaint at 60 Hz, so long JS/UI work causes jank and delays. |
| First paint / initial render | The moment visible UI is first drawn; Shopify optimized by delaying non-visible work. |
| Offscreen rendering | Rendering UI elements that aren’t visible yet (below the fold), which wastes time on the critical path. |
| Carousel buffering | The idea that you can render one visible item first and buffer additional items later for smooth scrolling. |
| LazyScrollView | Shopify’s component that delays rendering offscreen content, built on top of FlashList. |
| FlashList | Shopify’s high-performance list virtualization library used to render only visible items efficiently. |
| Virtualization | Only rendering the visible subset of a list and reusing cells, reducing JS work and native layout/image cost. |
| ScrollView | A React Native component that renders all children, which can be expensive for large lists. |
| FlatList | RN’s standard virtualized list; without careful config it can still render more than necessary. |
| Horizontal list | A horizontally scrolling list; the blog cites cases where 10–20 items were rendered even though ~3 were visible. |
| “Every screen is a list” | Shopify’s structural decision to build screens as lists by default so “render only what’s visible” is automatic. |
| ListSource | Shopify’s tooling on top of FlashList to make list-first screen construction easier and more memoized. |
| Memoization | Avoiding repeated recomputation/rerender by caching derived values or components when inputs haven’t changed. |
| Metro | React Native’s JS bundler; Shopify changed Metro config to improve startup behavior. |
| `inlineRequires` | A Metro option that defers module evaluation until first use, reducing work done during cold start. |
| `metro.config.js` | The configuration file where Shopify enabled `inlineRequires: true`. |
| Hermes | A JS engine often used with RN; the blog notes inlineRequires can still matter even with Hermes. |
| Native module | A platform-native component/library bridged into RN; slow init can significantly hurt cold start. |
| Back stack | The navigation stack of previously visited screens; background updates in the stack can waste JS time. |
| React Navigation | A popular RN navigation library; Shopify used it alongside native navigation (“hybrid app”). |
| Hybrid navigation | Using both React Navigation and native navigation, which can complicate background screen lifecycle. |
| Freeze background components | Shopify’s solution to pause/freeze background screens so they don’t update unnecessarily. |
| Navigation time | Time to transition between screens; improved up to 70% for some screens after freezing background work. |
| Unnecessary work / allocations | Wasteful repeated work and object creation that increases CPU and GC overhead. |
| Restyle | Shopify’s theming/styling library; they optimized it by reducing object creation overhead. |
| Theme / type safety | Restyle’s features: a typed theme and compile-time safety; performance optimizations preserved these goals. |
| “Overhead under 2%” | Shopify’s reported post-optimization Restyle overhead relative to vanilla components. |
| State batching | Grouping multiple state updates into one render pass; Shopify enabled batching via custom code. |
| Bridge requests | RN calls crossing between JS and native (or into native APIs); many tiny calls can amplify overhead. |
| Cache-first | Showing cached data immediately and fetching fresh data in parallel to improve perceived latency. |
| Cache hit / miss | Whether requested data was found in cache or required a network fetch; Shopify measured and improved hit rate. |
| GraphQL cache | The caching layer for GraphQL query results; fixing an issue increased cache hits by 20% in the blog. |
| Cache pre-warming | Proactively populating cache at common trigger points so more users see cached data on critical screens. |
| “90% see cache first” | Shopify’s reported post-prewarm outcome for key screens (as much as 90% of merchants seeing cache first). |
| Regression | Performance getting worse again after improvements; dashboards + targets are used as guardrails. |
| FlashList v2 | A related Shopify post referenced in the note, describing list-virtualization internals and improvements. |
| `Shopify/restyle` PR #220 | A referenced PR discussing Restyle performance changes (object creation reduction/memoization). |
| React Native New Architecture | RN platform changes (e.g., JSI, batching improvements) referenced as context for performance behavior. |
| JSI | JavaScript Interface for faster JS↔native communication in RN’s New Architecture (contextual background). |
| Automatic batching | React 18-style batching that reduces intermediate renders; referenced as performance context. |

## TL;DR (5 bullets max)

- **📄 From the source:** Shopify set concrete user-facing targets: **critical screens \(<500ms\) P75** and **app launch \(<2s\) P75**, starting from **~1400ms screen loads** and **~4s launch**.  
- **📄 From the source:** Most regressions fit three buckets: **work at the wrong time** (rendering offscreen), **unnecessary work** (re-renders, allocations), and **underused caching**.  
- **📄 From the source:** Key wins came from list virtualization everywhere (**FlashList**, `LazyScrollView`, and “every screen is a list”), startup deferral (**`inlineRequires: true`**), and “freeze background” to stop backstack updates.  
- **🧠 Engineering knowledge:** These are all instances of the same principle: **optimize the “first paint / first interaction” critical path**, then lazily hydrate the rest.  
- **🧠 Engineering knowledge:** The hard part isn’t any single trick; it’s building **measurement + guardrails** so performance doesn’t regress during feature work.

## 1. Prerequisites — concepts you need first

- **P75 (75th percentile) latency**
  - **🧠 Engineering knowledge:** P75 is the time under which 75% of sessions fall. It’s a good “typical-worst” metric for mobile performance because it tracks real users and ignores extreme outliers.

- **Render budget and frame budget**
  - **🧠 Engineering knowledge:** At 60 Hz you have ~16.7 ms/frame. If JS blocks the main thread, you get dropped frames and visible jank.

- **Virtualized lists**
  - **🧠 Engineering knowledge:** A virtualized list only renders what’s on screen (+buffer), instead of rendering every item. Rendering fewer components is often the biggest “free win” in RN apps.

- **Metro `inlineRequires`**
  - **📄 From related docs:** Metro can “inline” `require()` calls: instead of evaluating modules at startup, the require happens at first use. This reduces startup work but changes evaluation order and can break side-effect modules if not handled carefully.

- **Freezing / pausing inactive screens**
  - **📄 From related docs:** React Navigation historically had `freezeOnBlur` and `detachInactiveScreens`; in newer versions these shift to `inactiveBehavior` (e.g., `"pause"`, `"unmount"`) to reduce background work.

## 2. The problem

### Context and requirements

- **📄 From the source:** Shopify’s mobile app is “high engagement” and used by millions of merchants daily. Perceived speed matters because users return frequently.
- **📄 From the source:** Performance regressed during a React Native migration, so the team set a goal to improve performance by end of year.

### What was “broken” (symptoms)

- **📄 From the source:** At the start:
  - critical screen loads: **P75 ~1400 ms**
  - app launch: **P75 ~4 s**
- **📄 From the source:** Targets:
  - critical screens: **P75 <500 ms**
  - launch: **P75 <2 s**

### Why these regressions happen in RN apps (root causes)

- **📄 From the source:** Three themes:
  1) necessary work at the wrong time  
  2) unnecessary work  
  3) not leveraging cache enough

- **🧠 Engineering knowledge:** RN performance regressions often come from:
  - too much JS work before first paint,
  - expensive component trees (especially offscreen),
  - repeated allocations and style object churn,
  - background screens continuing to run timers/subscriptions,
  - waiting on network for data that isn’t needed for first paint.

## 3. The solution at a glance

```mermaid
flowchart TD
  A["User launches app"] --> B["Startup: JS bundle execution + native init"]
  B --> C["First paint (critical UI)"]
  C --> D["Lazy hydrate: offscreen UI + background data"]

  subgraph R["Primary levers"]
    R1["Render less: virtualization everywhere"]
    R2["Defer work: inlineRequires + don't await non-critical queries"]
    R3["Do less: freeze inactive screens + reduce allocations"]
    R4["Cache better: higher hit-rate + prewarm"]
  end

  R1 --> C
  R2 --> B
  R2 --> C
  R3 --> C
  R4 --> C
  R4 --> D
```

**📄 From the source:** Shopify combined measurement (dashboards), targeted UI rendering reductions, startup deferral, reducing background work, and improved caching to hit significant improvements: **launch P75 44% faster** and **screen loads P75 59% lower**.

## 4. How it works — step by step

### Running example (consistent through the note)

**💭 Assumption / hypothetical:** The “Home” screen shows:
- a header + key metrics (visible immediately),
- a horizontal carousel (top),
- a long scroll with many cards below the fold.

Goal: show the header + top metric card **as fast as possible**, without waiting for:
- below-the-fold cards,
- expensive charts,
- non-critical network requests.

### Step-by-step execution flow (what to do first)

1. **Instrument and choose success metrics**
   - **📄 From the source:** Shopify built real-time dashboards with filtering (device model, OS version).
   - **🧠 Engineering knowledge:** Filterability is critical: “fast on iPhone 15, slow on Android mid-tier” is common and changes what you fix.

2. **Make first paint cheap**
   - **📄 From the source:** Excessive rendering during initial render was a common issue, especially content outside the viewport.
   - **📄 From the source:** Shopify introduced `LazyScrollView` (FlashList-backed) to render only visible content first.

3. **Don’t block first paint on data you won’t show yet**
   - **📄 From the source:** The home screen initially waited for multiple queries; they rendered earlier by not waiting for queries that affect offscreen UI.
   - **🧠 Engineering knowledge:** This is a “critical path” rewrite: stage data dependencies so only above-the-fold data gates the first paint.

4. **Reduce unnecessary re-renders and background churn**
   - **📄 From the source:** Shopify froze background components so screens in the backstack stop updating.
   - **📄 From the source:** They sped up their Restyle usage and added state batching to reduce repeated renders.

5. **Exploit caching**
   - **📄 From the source:** They tracked cache hit/miss, fixed a GraphQL cache issue (+20% cache hits), and pre-warmed caches so up to ~90% of merchants see cached data first on key screens.

### Sequence diagram (launch → first screen)

```mermaid
sequenceDiagram
  autonumber
  participant OS as OS
  participant N as Native init
  participant JS as JS runtime
  participant UI as UI thread
  participant Cache as Local cache
  participant Net as Network

  OS->>N: Launch app
  N->>JS: Start JS runtime
  JS->>JS: Execute startup modules (minimize via inlineRequires)
  JS->>Cache: Read cached data (fast)
  JS->>Net: Fetch fresh data (async)
  JS->>UI: Render above-the-fold UI only (virtualized)
  Net-->>JS: Fresh data arrives
  JS->>UI: Update visible components, lazy render below-the-fold
```

## 5. Deep dive — internals

## 5.1 Measurement: why “dashboards first” is non-negotiable

**📄 From the source:** Shopify built real-time performance dashboards, filterable by device and OS.

**🧠 Engineering knowledge: what to measure**
- **Launch**: cold start vs warm start; time-to-first-render; JS bundle eval time.
- **Screens**: time to first paint; time to “interactive” (no spinners); frame drops during interactions.
- **Correlates**: cache hit-rate; network latency; payload sizes; render counts per component.

## 5.2 Excessive rendering during initial render (offscreen work)

**📄 From the source:** Rendering outside the viewport was “necessary work at the wrong time.”

**🧠 Engineering knowledge: what’s happening internally**
- React renders your component tree in JS.
- RN turns that into native view updates.
- If you mount 50 offscreen cards, you pay:
  - JS time to build the React elements,
  - layout measurement (Yoga / native layout),
  - image decoding / text measurement,
  - bridge/JSI overhead (depending on architecture),
  - memory allocations for view trees.

### `LazyScrollView` (FlashList-backed)

**📄 From the source:** `LazyScrollView` uses FlashList to render only visible content initially and reduced load times by up to 50% in some conversions.

**🧠 Engineering knowledge: the key rule**
- The biggest win is often: “render the first 1–2 items now, then buffer the rest.”

## 5.3 “Every screen is a list”: making the default cheap

**📄 From the source:** Shopify rewrote screens as lists and built `ListSource` on top of FlashList to render only what’s visible and memoize necessary updates.

**🧠 Engineering knowledge: why this is powerful**
- It turns “do the right thing” into the default UI construction pattern.
- It reduces the need for ad-hoc `memo`, `useCallback`, and manual “don’t render this yet” logic scattered across the app.

## 5.4 Horizontal list optimization (ScrollView → FlashList)

**📄 From the source:** Horizontal lists rendered too many items (ScrollView renders all; FlatList can still render many without config); FlashList solved it.

**🧠 Engineering knowledge**
- Horizontal lists are deceptive because you only see ~3 cards, but rendering 20 cards still costs real time and memory.
- With image-heavy cards, the true cost is often **image decode + layout**, not “React itself.”

## 5.5 Startup: `inlineRequires: true`

**📄 From the source:** Enabling `inlineRequires` improved launch time by **17%**.

**📄 From related docs (React Native + Metro):**
- React Native supports inlining `require()` calls to defer module evaluation until first use.
- Pitfalls: it changes module evaluation order; side-effect modules might break; you can blocklist modules.

**🧠 Engineering knowledge: why it helps**
- Cold start is often dominated by **parsing + executing** JS modules you don’t need to show the first screen.
- Inlining shifts that cost from “startup” to “first time user actually uses feature X.”

**💭 Assumption / hypothetical: what changes**
- Before: evaluate analytics, settings, deep-link handlers, optional features at startup.
- After: evaluate only minimal “home screen path”; defer the rest.

## 5.6 “Freeze background components”: stop backstack updates

**📄 From the source:** Shopify froze background screens to reduce navigation time by up to **70%** on some screens.

**📄 From related docs:** React Navigation has offered “freeze/pause inactive screens” behaviors (historically `freezeOnBlur`, more recently `inactiveBehavior`).

**🧠 Engineering knowledge: what was likely happening**
- Background screens kept responding to:
  - subscriptions (store updates),
  - timers,
  - context changes,
  - state propagation.
- Even if not visible, they can still:
  - re-render,
  - do layout work,
  - allocate objects (styles, derived arrays),
which competes with the active screen for JS time.

## 5.7 “Doing unnecessary work”: Restyle + state batching

### Restyle: small overhead × thousands of components = big cost

**📄 From the source:** Restyle’s cost was minimal per component but compounded across thousands; Shopify made it 5–10% faster and got Restyle overhead to under ~2% vs vanilla components.

**📄 From related sources:** In `Shopify/restyle` PR #220, major wins came from reducing object creation and memoizing computed styles.

**🧠 Engineering knowledge: the pattern**
- Object churn (new style objects every render) hurts:
  - GC pressure,
  - referential equality checks (memoization misses),
  - CPU time on JS thread.

### Batched state updates

**📄 From the source:** Shopify enabled state batching via custom code; improved screen load time by ~15% on average (up to ~30%).

**📄 From related docs:** React 18 automatic batching reduces intermediate renders; RN’s New Architecture integrates these improvements.

**🧠 Engineering knowledge: what batching saves**
- If a screen does:
  - fetch tiny bits of data repeatedly,
  - update state multiple times in one “user action,”
then without batching you render intermediate states multiple times.

## 5.8 Caching: perceived latency improvements at scale

**📄 From the source:** Shopify loads from cache first and fetches from network in parallel; after fixes, cache hit-rate improved and for key screens up to ~90% of merchants see cached data first.

**🧠 Engineering knowledge: “cache-first” is a UX lever**
- Even if cached data is slightly stale, the app feels instant.
- You need correctness guardrails:
  - TTLs,
  - invalidation on writes,
  - partial refresh,
  - “stale while revalidate” semantics.

## 6. Scaling & performance math

### 6.1 Turning targets into budgets

**📄 From the source:** Target is **screen load P75 < 500 ms**, starting around **1400 ms**.

**🧠 Engineering knowledge: what fits in 500 ms**
- JS execution + layout + images + data binding must all fit.
- If offscreen rendering alone costs 700 ms, you cannot meet 500 ms without changing what renders.

### 6.2 Why virtualization is such a big multiplier

**💭 Assumption / hypothetical:** Suppose a screen has 30 cards, but only 6 are in viewport.
- Render-all approach: render 30 cards → work \(=30C\)
- Virtualized approach: render 6 now → work \(=6C\), defer \(24C\)

This is a **5× reduction** in the initial render cost, which often directly maps to screen load time.

### 6.3 10× / 100× scale considerations

- **10× more merchants / sessions**
  - **🧠:** You need dashboards + regression alerts, not hero debugging.
  - Focus on low-risk, high-impact changes (virtualization, caching, startup deferral).

- **100× more feature code**
  - **🧠:** Startup becomes more fragile; `inlineRequires` (and code splitting / lazy imports) becomes a necessity.
  - You need “performance budgets” per feature area to avoid startup death-by-a-thousand-cuts.

## 7. Design decisions & alternatives

| Decision | Why it’s good | Tradeoffs |
|---|---|---|
| Virtualize everything (FlashList + list-first screens) | Biggest lever on render cost | Needs list-friendly UX design; complex layouts can be tricky |
| Don’t await non-critical queries | Improves perceived load time | Must handle partial data states carefully |
| `inlineRequires: true` | Cuts cold-start JS execution | Can break side-effect modules; more runtime “first-use” hitches |
| Freeze/pause inactive screens | Reduces background churn | Can surprise developers; must ensure important effects aren’t unintentionally stopped |
| Cache-first + prewarm | Huge perceived latency win | Staleness/invalidation complexity |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| `inlineRequires` breaks side-effect module order | crashes or missing initialization | launch regression | blocklist module(s) | audit side effects; write startup tests |
| Over-virtualization causes “pop-in” | UX complaints, scroll jank | perceived quality drop | tune buffers, skeletons | measure “blank area” + scroll FPS |
| Frozen background screen misses updates | stale UI when returning | correctness bugs | refresh on focus | use lifecycle hooks; test navigation flows |
| Cache shows stale data too long | data correctness issues | trust loss | invalidate + refresh | TTLs, invalidation on mutations, “updated at” UI |
| Native module init slow | launch time spikes | slow cold start | lazy-init or move off critical path | profile native init; gate on startup metrics |

**📄 From the source:** Shopify’s core operational practice was to set targets and use real-time dashboards to validate changes and keep performance from regressing.

## 9. Critical evaluation

- **Strengths**
  - **📄:** Clear goals, real measurement, and a year-long focused program.
  - **📄 + 🧠:** They attacked all layers: render pipeline, navigation churn, startup module evaluation, and caching.

- **Weaknesses / hidden assumptions**
  - **🧠:** Virtualization and deferral can “move” latency to later interactions; you must ensure those later moments are still smooth.
  - **🧠:** Cache-first can mask real backend latency; you still need to monitor network performance to avoid long-term debt.

- **Potential improvements (generic)**
  - **🧠:** Add per-screen “performance budgets” (max initial renders, max bytes decoded, max synchronous JS time).
  - **🧠:** Add automatic regression tests: “cold start on mid-tier Android must be <X ms” in CI on real devices.

## 10. Interview angle (Staff / Principal)

### How to present this work in an interview

- Start with **targets + dashboards**.
- Explain the three buckets: “wrong time / unnecessary / cache.”
- Show one concrete “first paint” story: “We rendered only above the fold, deferred queries, virtualized the list, and measured the delta.”

### Follow-up questions with model answers

- **Q: Why does virtualization help more than micro-optimizing a component?**  
  **A:** It reduces the number of components you mount and layout in the critical path. That’s multiplicative; micro-optimizations are additive.

- **Q: Why can `inlineRequires` be risky?**  
  **A:** It changes module evaluation order. If a module relied on side effects during startup, deferring it can break initialization or crash.

- **Q: What’s the biggest risk of “cache-first”?**  
  **A:** Staleness and invalidation. You need a correctness story: TTLs, invalidation on writes, and UX for “data is updating.”

### Common mistakes

- Profiling only in dev builds (performance characteristics can be very different).
- Measuring averages only (hides “slow device” pain).
- Rendering offscreen “because it’s simpler,” then trying to fix it with memoization later.

## 11. Key insights & reusable patterns

- **Performance programs succeed when they’re measurable** (dashboards + targets + ongoing monitoring).
- **Optimize first paint first**, then lazy-load and cache the rest.
- **Stop background churn** (inactive screens, unnecessary subscriptions).
- **Reduce object churn** (styles, arrays) when you have thousands of components.

## 12. Common misconceptions

- “React Native is slow by default.”  
  **🧠:** Many regressions are self-inflicted: over-rendering, waiting on non-critical data, and background churn.

- “Caching means showing wrong data.”  
  **🧠:** With TTLs + invalidation + refresh, cache-first can be both fast and correct enough for high-frequency users.

## 13. Revision cheat sheet

- **Targets (Shopify):** critical screens \(<500ms\) P75; launch \(<2s\) P75.
- **Three buckets:** wrong-time work; unnecessary work; cache underuse.
- **Big wins:** virtualization (FlashList, list-first screens), `inlineRequires`, freeze/pause inactive screens, reduce allocations, fix + prewarm cache.
- **Operational rule:** measure on real devices; track percentiles; guard against regressions.

## 14. Self-test questions

Q1: Why does rendering offscreen content hurt “screen load time” even if the user can’t see it?
<details><summary>Answer</summary>
Because JS/layout/image work still consumes CPU and blocks the UI thread/JS thread, delaying the first visible paint and causing jank.
</details>

Q2: What is the key risk of enabling `inlineRequires`?
<details><summary>Answer</summary>
It changes module evaluation order; side-effect modules may not run at startup, leading to missing initialization or crashes unless excluded.
</details>

Q3: Why can freezing background screens speed up navigation?
<details><summary>Answer</summary>
It reduces background re-renders and effects that compete for JS time with the active screen, so transitions and active rendering complete faster.
</details>

Q4: Why can “cache-first” improve perceived performance even if network latency is unchanged?
<details><summary>Answer</summary>
Because the UI draws immediately from local data, making the screen feel instant; the network refresh happens asynchronously.
</details>

## References

- Shopify Engineering: [Improving Shopify App’s Performance](https://shopify.engineering/improving-shopify-app-s-performance)  
- React Native: [Optimizing JavaScript loading](https://reactnative.dev/docs/optimizing-javascript-loading)  
- Metro: [Configuring Metro](https://metrobundler.dev/docs/configuration/)  
- React Navigation: [Upgrading from 7.x (React Navigation 8)](https://reactnavigation.org/docs/8.x/upgrading-from-7.x/)  
- React Native blog: [New Architecture is here](https://reactnative.dev/blog/2024/10/23/the-new-architecture-is-here)  
- Shopify Engineering: [FlashList v2](https://shopify.engineering/flashlist-v2)  
- GitHub: [`Shopify/restyle` PR #220](https://github.com/Shopify/restyle/pull/220)
