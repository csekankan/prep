# Markdoc (Stripe) — Explained

> **Source:** [Markdoc](https://stripe.dev/blog/markdoc) · Stripe Engineering · (date not shown on page)
> **Related sources used:** [Markdoc overview](https://markdoc.dev/docs/overview) · [Phases of rendering](https://markdoc.dev/docs/render) · [Validation](https://markdoc.dev/docs/validation)
> **Access notes:** All sources above were fully accessible via WebFetch.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Stripe describes a multi-year overhaul of their documentation platform, and the constraints that led them to build **Markdoc**: a Markdown-derived authoring format that supports interactivity and “simple page logic” without turning every doc page into an executable program.

**What Stripe’s product docs try to feel like.** Stripe wants product docs to behave more like an application than a static manual:
- code samples can incorporate a developer’s own test API key, so copy/paste “just works,”
- client-side UI elements like checklists and collapsible sections,
- conditional content (show different guidance by region/features),
- other interactive components that reduce friction for developers.

**The catch: authoring experience matters.** Those UX features only help if writers can use them without needing to write frontend code. Stripe frames the central tension as: deliver rich interactivity **and** keep authoring productive for many teams.

### Where they started (and why it became unmaintainable)

**Legacy platform.** Stripe replaced an older documentation platform that was a monolithic **Ruby** application using **ERB templates** and **Sinatra** routing. Content pages freely mixed **HTML, Markdown, Ruby, and ERB helper functions**.

**Why “code in content” was a problem.**
- As docs scaled to **hundreds of pages**, embedded code made content harder to read and edit safely.
- The behavior of embedded code can hide what the doc “really says,” making review and maintenance harder.
- “Writing docs” became “doing software development,” with all the overhead that implies (tooling, debugging, correctness concerns).

**They also wanted more interactivity.** Stripe wanted formats like their “integration builder” (initially a React app with content in JSON). They found the integration builder became much easier for technical writers when migrated to use Markdoc.

### Why plain Markdown didn’t work

Stripe explains Markdown’s strengths (simple, readable, ubiquitous) but highlights its limits for rich product docs:
- it’s a flat format with limited hierarchy/structure controls,
- it doesn’t natively express variables, conditionals, reusable blocks, or custom components,
- it has limited control over presentation and page logic.

### Designing Markdoc: “extend Markdown, keep the surface small”

**Core design choice.** Markdoc extends Markdown with a small set of composable primitives, primarily **custom tags** expressed with a templating-like syntax inside Markdown.

**Capabilities Stripe needed.** With tags, Markdoc can express:
- conditional blocks (e.g., `{% if $condition %} ... {% /if %}`),
- content inclusion/reuse,
- variable interpolation.

**Guardrails: what Markdoc deliberately leaves out.**
- No **loops** (to discourage procedural “content generation” inside a page; do it outside the doc format).
- No **variable assignment**, so documents remain **stateless**, eliminating a class of bugs and making pages easier to reason about.

Stripe positions this as “discipline at the boundaries”: code exists, but it should live in the right layer (components and renderers), not scattered through prose.

### React integration: custom tags become components

**Multiple render targets.** Markdoc can render to different outputs. Stripe focuses on **React**:
- Markdoc documents can be rendered to a React virtual DOM tree.
- Custom tags can be configured to output React components, passing attributes as props.
- You can also override how “normal” Markdown nodes (headings, paragraphs) render.

**Why this matters.** It enables writer-friendly authoring of interactive UI components (tabs, collapsible sections, diagrams) by using declarative tags.

**React Flow diagrams.** Stripe describes using **React Flow** to build interactive diagrams and defining Markdoc tags so writers can author diagrams from composable pieces. They call out benefits over static images: interactivity, links, easier localization, and universal restyling.

**Two React renderers.** Markdoc includes:
- a **dynamic** renderer that builds the React tree on the client,
- a **static** renderer that transpiles documents to JavaScript code (so a Markdoc doc can behave like a React component/module). Stripe notes you can build a Webpack loader in “only five lines of code” using the static renderer.

### “Docs as data”: AST, analysis, refactors, and validation

**AST-first.** Markdoc parses documents into an **AST (Abstract Syntax Tree)**. Stripe uses the AST to:
- do robust static analysis (find all fenced code blocks containing a string, detect structural patterns),
- build automated refactoring tools that can make complex edits across the whole doc corpus.

**Schema + validation.** Stripe describes a schema system:
- tag/node schemas define allowed attributes, types, and allowed child nodes,
- the validator checks documents against schema rules,
- schemas can include custom validation logic (like link validation).

They run validation in **CI** at build time and also have an internal **VS Code extension** that surfaces errors while typing.

### Under the hood (implementation details they share)

**Parser stack.** Markdoc is written in **JavaScript** and built on top of the open-source Markdown library **`markdown-it`** (used as a tokenizer). Markdoc’s custom tag syntax is parsed from a **peg.js** grammar integrated via a markdown-it plugin.

**Rendering phases.** Stripe describes the render pipeline in phases:
1. variable resolution,
2. transformation (AST → renderable node tree guided by schemas),
3. rendering (renderer emits React/HTML/JS output).

**Caching.** Markdoc ASTs can be serialized to JSON and cached. Stripe notes their doc platform keeps an in-memory AST cache at runtime, and they considered moving parsing to build time to eliminate runtime parsing entirely.

### Open sourcing

**Release.** After migrating their content and seeing the benefits in production, Stripe released Markdoc under an **MIT license** (published a package on **npm** and a draft specification describing the tag syntax).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Stripe** | Company describing how it rebuilt its docs platform and why it built Markdoc. |
| **Product docs** | Documentation that explains how to integrate/use a product; for Stripe this includes interactive, personalized content. |
| **Documentation platform** | The system that stores, validates, builds, and serves docs content + interactive UI components. |
| **Authoring experience** | How easy it is for writers to create/maintain content without writing application code. |
| **Markdoc** | Stripe’s Markdown-based, declarative authoring format with custom tags, variables, conditionals, and schema-based validation. |
| **Markdown** | Plain-text format for writing prose; Markdoc extends it while trying to preserve its readability. |
| **MDX** | Markdown + JSX; referenced as an alternative that allows arbitrary code in docs, with tradeoffs in safety/determinism. |
| **Declarative syntax** | Style where a doc describes *what* should appear, not *how* to compute it; easier to analyze/validate. |
| **Templating language** | System that mixes code + content to generate output; Stripe wanted to avoid fully general templating inside docs. |
| **Ruby** | Language used by Stripe’s legacy docs platform (monolithic Ruby app). |
| **ERB** | Embedded Ruby templates; legacy docs mixed ERB helpers and Ruby logic into content. |
| **Sinatra** | Ruby web framework used for routing in the legacy docs platform. |
| **Monolith / monolithic app** | A single large app that combines many concerns (content, rendering, routing) in one codebase. |
| **Interactivity** | Client-side UI behaviors in docs (tabs, collapsibles, checklists, interactive diagrams). |
| **Conditional content** | Showing/hiding content based on variables (region, enabled features, account state). |
| **Variable interpolation** | Substituting variables into rendered output (e.g., inserting a user’s API test key). |
| **Custom tag** | Markdoc extension primitive (`{% tag ... %}`) that can map to structured nodes/components. |
| **`{% if %}` block** | Markdoc conditional tag example used to show content only when a condition is true. |
| **Content inclusion** | Reusing content snippets/partials rather than duplicating text across many pages. |
| **Loop (omitted feature)** | Markdoc intentionally avoids loops to prevent procedural content generation inside docs. |
| **Variable assignment (omitted feature)** | Markdoc avoids assignment to keep documents stateless and easier to reason about. |
| **Stateless document** | Document that doesn’t mutate variables while rendering; improves predictability and reduces bugs. |
| **Renderer** | Component that turns Markdoc’s intermediate representation into a concrete output (HTML/React/JS). |
| **React** | UI library used in Stripe’s docs frontend; Markdoc can render to React trees. |
| **Virtual DOM** | React’s in-memory tree representation that Markdoc can generate via its React renderer. |
| **React component** | Reusable UI unit; Markdoc tags can be configured to output components with props. |
| **React Flow** | React library Stripe used for interactive diagrams; Markdoc tags can describe diagram structure. |
| **Dynamic renderer** | Markdoc React renderer that builds the React tree at runtime (client-side). |
| **Static renderer** | Markdoc React renderer that transpiles content to JavaScript code (treat docs like modules/components). |
| **Webpack loader** | Build-time plugin concept; Stripe notes Markdoc static rendering enables a minimal loader. |
| **Web Components** | Standards-based UI components; Markdoc’s HTML renderer can integrate with such environments. |
| **AST (Abstract Syntax Tree)** | Tree data structure representing parsed document structure; enables analysis, transforms, refactors. |
| **Static analysis** | Programmatic inspection of docs structure/content (find patterns, enforce rules) using the AST. |
| **Refactoring tool** | Script/tool that makes broad, structured edits across many docs using the AST, not text regex hacks. |
| **Schema** | Definitions of allowed attributes/children for tags/nodes; used for validation and tooling. |
| **Validator** | Tool that checks a Markdoc document against schema rules and custom constraints. |
| **Link validation** | Example of custom schema validation: ensure internal links point to valid routes. |
| **CI (continuous integration)** | Automated build/test pipeline where Markdoc validation can run to block invalid docs from shipping. |
| **VS Code extension** | Editor tooling Stripe mentions for showing Markdoc validation errors while authoring. |
| **JavaScript** | Language Markdoc is implemented in; allows running in Node.js and bundling for the browser. |
| **Node.js** | Server-side JS runtime Markdoc targets for rendering/building docs. |
| **`markdown-it`** | Open-source Markdown tokenizer library Markdoc builds on top of. |
| **Tokenizer** | Component that turns raw text into tokens; Markdoc uses markdown-it for this phase. |
| **peg.js** | Parser-generator used to define Markdoc’s custom tag grammar. |
| **In-memory cache** | Stripe’s described approach: cache parsed ASTs at runtime to avoid reparsing on every request. |
| **Build-time parsing** | Alternative they consider: parse/serialize AST during build so runtime servers don’t parse docs. |
| **MIT license** | Permissive open-source license Stripe used when releasing Markdoc. |
| **npm** | JavaScript package registry where Stripe published Markdoc. |
| **Draft specification** | Stripe-published spec describing Markdoc tag syntax so others can implement compatible tooling. |

## TL;DR (5 bullets max)

- **Markdoc is Markdown + a declarative tag system** designed so docs can be statically analyzed, validated, transformed, and rendered (including React components). (📄)
- **The pipeline is explicit: parse → (optional validate) → transform → render**, producing a renderable tree that can become HTML or React (dynamic) or JavaScript code (static). (📄)
- **Custom tags/nodes are schema-driven**: attributes, child constraints, and custom validation rules make “docs-as-code” enforceable in CI/editor tooling. (📄)
- **Markdoc deliberately avoids arbitrary code execution in documents**, unlike full templating languages; this keeps the format auditable and safer. (📄 + 🧠)
- **The key design idea is treating prose as data (AST) first, presentation second**, enabling migrations/refactors and powerful tooling. (📄 + 🧠)

## 1. Prerequisites — concepts you need first

- **Markdown tokenization vs rendering**
  - 📄 From Markdoc docs: Markdoc uses `markdown-it` as a tokenizer, then builds its own AST and rendering pipeline (not relying on markdown-it output). (overview)
  - 🧠 Engineering knowledge: Separating tokenization from rendering lets you introduce new semantics (custom tags) without forking the entire Markdown grammar.

- **AST (Abstract Syntax Tree)**
  - 📄 From Markdoc docs: `parse(string) => AstNode`, and AST nodes include location/line information and can be traversed via `walk`. (render)
  - 🧠 Engineering knowledge: An AST makes content machine-readable and enables transformations (TOC extraction, lint rules, refactors).

- **Declarative extensions vs templating**
  - 📄 From Markdoc docs: Markdoc is “not a full-blown templating language” and “does not allow mixing arbitrary code and content,” but remains fully declarative. (overview)
  - 🧠 Engineering knowledge: This reduces security risk and makes builds deterministic and cacheable.

## 2. The problem

### Context and requirements

📄 From the source (Stripe Markdoc post and docs):

- Stripe needed documentation that is **highly structured**, supports interactive components, conditional content, inclusion, and variable interpolation.
- Plain Markdown isn’t expressive enough for complex docs; typical solutions involve templates or MDX-like systems.
- They wanted a **machine-readable format** for static analysis and validation.

🧠 Engineering knowledge: Documentation platforms for large products often need:

- Reusable UI components (tabs, callouts, endpoint parameter tables)
- Cross-cutting style rules (e.g., every image must be HTTPS; certain headings required)
- Safe rendering (avoid arbitrary code execution from content)
- Tooling: CI validation, editor integrations, bulk migrations, link checking, linting

### Why “just use MDX / templates” isn’t enough

📄 From Markdoc docs: Markdoc avoids arbitrary code mixing.

🧠 Engineering knowledge:

- MDX (Markdown + JSX) is powerful, but it’s effectively “run code to render docs,” which complicates:
  - security review,
  - caching/build determinism,
  - static analysis (what does this doc do?),
  - incremental rendering pipelines.

## 3. The solution at a glance

```mermaid
flowchart LR
  S["Markdoc source (Markdown + tags)"] --> P["Parse (markdown-it tokens → Markdoc AST)"]
  P --> V["Validate (syntax + schema rules)"]
  P --> T["Transform (AST → renderable tree)"]
  V --> T
  T --> RH["Render HTML"]
  T --> RD["Render React (dynamic)"]
  T --> RS["Render React (static JS)"]
```

Markdoc treats docs as data. It parses a document into an AST, optionally validates that AST against a schema/config, transforms it into a renderable tree (an intermediate representation), and renders that tree into HTML or React outputs.

## 4. How it works — step by step

### Running example: a callout tag + variable

We’ll use one example through the note.

💭 Assumption / hypothetical: The syntax below is representative; exact tag names and variable sources depend on your config.

```markdoc
# Getting started

{% callout type="note" %}
Use `{{product_name}}` in test mode first.
{% /callout %}
```

### Step-by-step execution flow

1. **Parse**
   - 📄 From Markdoc docs: `parse(string) => AstNode`. (render)
   - 📄 From Markdoc docs: Parsing uses `markdown-it` tokens and a plugin for custom tag syntax generated from a peg.js grammar. (overview)
2. **Validate (optional, but recommended)**
   - 📄 From Markdoc docs: `validate(AstNode, ?Config) => ValidateError[]`. (validation)
   - 📄 From Markdoc docs: Validation is useful in CI, testing, and editor tools. (validation)
3. **Transform**
   - 📄 From Markdoc docs: `transform(AstNode, ?Config) => RenderableTreeNode`. (render)
   - 📄 From Markdoc docs: Transform resolves variables into static scalar values and produces a serializable intermediate tree. (render)
4. **Render**
   - 📄 From Markdoc docs: Markdoc has three renderers: HTML string, React dynamic, React static (transpiles to JS). (overview + Stripe post)

### Sequence diagram (library perspective)

```mermaid
sequenceDiagram
  participant App as Docs build / server
  participant MD as @markdoc/markdoc
  participant CFG as Config (tags/nodes/schema)

  App->>MD: parse(source)
  MD-->>App: AST (with locations)
  App->>MD: validate(AST, CFG)
  MD-->>App: errors[]
  App->>MD: transform(AST, CFG)
  MD-->>App: renderableTree
  App->>MD: renderers.react(renderableTree, React, components)
  MD-->>App: React element tree (or HTML / static JS)
```

## 5. Deep dive — internals

### 5.1 Parsing: Markdown-it tokens → Markdoc AST

📄 From Markdoc docs:

- Markdoc is built on `markdown-it` as a tokenizer.
- Custom tags are implemented as a `markdown-it` plugin.
- Tag parsing logic is generated from a peg.js grammar. (overview)

🧠 Engineering knowledge:

- Tokenizers are good at handling the “surface syntax” of Markdown.
- Markdoc’s key step is mapping tokens into its own AST nodes so it can represent:
  - standard Markdown nodes (headings, paragraphs, lists)
  - tag nodes (block/inline custom structures with attributes and children)
  - source locations for error reporting and tooling.

### 5.2 AST structure and traversal

📄 From Markdoc docs: AST nodes contain `type`, `attributes`, `children`, `lines`, and `location`, and expose a `walk` function. (render)

🧠 Engineering knowledge: This enables:

- building a TOC by walking heading nodes
- enforcing style rules (e.g., “first heading must be H1”)
- refactors and migrations (rename a tag, add an attribute, rewrite nodes)

### 5.3 Transform: AST → renderable tree (the “semantic compilation” step)

📄 From Markdoc docs:

- Transform produces a “serializable intermediate representation.”
- Transform resolves variables into static scalar values. (render)

Why this matters (🧠):

- A renderable tree decouples “document semantics” from “render target.”
- It’s small and predictable enough to:
  - ship over the wire,
  - cache,
  - diff in tests,
  - validate independently of rendering.

### 5.4 Renderers: HTML vs React dynamic vs React static

📄 From Markdoc docs:

- HTML renderer returns a string.
- React renderer returns React nodes (requires a `components` mapping).
- Static React renderer transpiles the document into JavaScript code. (overview + Stripe post)

Tradeoffs (🧠):

- **HTML**: simplest output, easy to serve, easy to sanitize, can embed Web Components.
- **React dynamic**: flexible; renderable tree interpreted at runtime; good for interactive docs.
- **React static**: compile to JS module; good for bundlers, potentially faster startup; but increases build complexity and requires trust in compilation output.

### 5.5 Schemas and validation: making docs enforceable

📄 From Markdoc validation docs:

- Syntax validation catches structural errors (e.g., missing closing tags).
- Schema validation is extensible:
  - tag/node definitions can include `validate(node)` to enforce child constraints.
  - attribute types can include `validate(value)` to enforce constraints (e.g., URL must start with `https://`). (validation)

#### Worked validation error: missing closing tag

📄 From Markdoc docs example:

If you write:

```markdoc
{% callout %}
Here!
```

`validate` can emit a `missing-closing` error indicating “Node 'callout' is missing closing.” (validation)

#### Custom rule example: “Providers must have one child”

📄 From Markdoc docs example: a tag definition can enforce `node.children.length === 1` and return a critical validation error otherwise. (validation)

🧠 Engineering knowledge: This is how you implement “docs-as-code” policies:

- Every code sample must include a language
- All external links must be HTTPS
- Certain tags can only appear under certain headings
- A page must contain a specific “API version” tag

### 5.6 Security posture: why declarative matters

📄 From Markdoc docs: Markdoc doesn’t allow arbitrary code mixed with content.

🧠 Engineering knowledge:

- If your docs format can execute code, your threat model expands:
  - supply chain attacks via content PRs
  - SSRF / data exfiltration via build steps
  - XSS injection if sanitization is bypassed
- Markdoc doesn’t eliminate these risks (you still render HTML/React), but the format being declarative helps:
  - restrict capabilities via schema
  - validate aggressively
  - reason about what documents can do

## 6. Scaling & performance math

### 6.1 Complexity: parsing and transforms

🧠 Engineering knowledge:

- Tokenization + parsing are typically \(O(n)\) in document size \(n\) (characters/tokens), with constants dominated by:
  - Markdown-it tokenization
  - tag grammar parsing
  - AST allocations

💭 Assumption / hypothetical:

- If a doc page is ~50KB and parsing+transform takes 5ms, then building 10,000 pages is:
  - \(10{,}000 \times 5\text{ms} = 50\text{s}\) of CPU time, before rendering and IO.

This is why deterministic build steps + caching are valuable.

### 6.2 Where builds usually bottleneck

🧠 Engineering knowledge:

- Not in parsing; in:
  - expensive transforms (link resolution, includes, graph lookups),
  - code sample rendering/highlighting,
  - search index generation,
  - bundling (if using static React output).

## 7. Design decisions & alternatives

| Approach | Pros | Cons |
| --- | --- | --- |
| Plain Markdown | Simple, portable | Hard to model structured docs; limited validation |
| Templating languages | Powerful | Mix code and content; harder static analysis; security/determinism issues |
| MDX | React-native flexibility | Executes code; complex tooling; harder to validate “semantic invariants” |
| Markdoc | Declarative tags + AST pipeline; validation; multiple render targets | Requires schema/config investment; custom ecosystem |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Syntax error (missing closing tag) | `validate()` returns critical error | Build fails or page breaks | Fix content | CI validation; editor linting |
| Schema mismatch (invalid attribute type) | Schema validation error | Incorrect rendering / runtime error | Fix attribute value | Attribute validators; typed configs |
| Component mapping missing | Runtime render error (React) | Broken page | Add component to mapping | Build-time checks; snapshot tests |
| Unsafe HTML / XSS | Security scans; CSP reports | Security incident | Patch renderer/sanitizer | Strict rendering; avoid raw HTML; CSP |
| Broken includes/links | Link checker | 404s, poor UX | Fix references | Stable IDs; link validation in CI |
| Config drift across repos | Inconsistent rendering | Hard-to-debug differences | Centralize config | Version configs; pin dependencies |

## 9. Critical evaluation

- **Strengths**
  - 📄: Explicit phases (`parse`, `transform`, `render`) and optional `validate` make tooling straightforward.
  - 📄: Declarative format supports static analysis and safe extensions.
  - 🧠: Renderable tree as IR is a powerful boundary for caching and multi-target rendering.

- **Weaknesses / costs**
  - 🧠: Custom schema/config becomes a “platform” you must maintain (versioning, migrations).
  - 🧠: Debugging becomes “compiler-like”: parse/transform/render errors must be explained well to authors.

- **Improvements (hypothetical)**
  - 💭: Add an official “migration” framework for bulk transforms across large doc corpora (codemods for tags/attributes).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Position Markdoc as a **content compiler**:

- Source format: human-friendly Markdown + declarative extensions
- Compiler pipeline: parse → validate → transform → render
- Outputs: HTML/React/static JS
- Platform concerns: safety, determinism, CI checks, and author experience

### Follow-up questions with model answers

- **Why build a custom renderer instead of using markdown-it rendering?**
  - 📄: Markdoc uses markdown-it only for tokenization and has dedicated rendering to support custom tags and multiple output formats. (overview)
  - 🧠: If you rely on markdown-it output, semantics are “baked into” one render target and are harder to validate/transform.

- **What’s the role of the renderable tree?**
  - 📄: It’s a serializable intermediate representation useful for TOC and client usage. (render)
  - 🧠: It’s a stable boundary for caching, testing, and multi-target rendering.

- **How do you enforce docs quality at scale?**
  - 📄: Use `validate()` plus schema rules and custom validators. (validation)
  - 🧠: Integrate into CI + editor tooling; treat violations like lint errors.

### Common mistakes

- Letting arbitrary code run during doc rendering (hard to secure and reason about).
- No stable schema/versioning strategy (breaking authors with config drift).
- Missing CI validation (broken docs ship silently).

## 11. Key insights & reusable patterns

- **Docs-as-code needs a compiler mindset**: AST + validation + IR.
- **Declarative extensions scale better than ad hoc macros**.
- **Intermediate representations unlock flexibility** (caching, different renderers, client/server split).

## 12. Common misconceptions

- **“It’s just Markdown with components.”**
  - 📄: Markdoc is a full framework with dedicated parsing/transform/render pipeline and validation.
- **“Validation is optional so it’s not important.”**
  - 🧠: Optional in API, mandatory in practice if you want reliability at scale.

## 13. Revision cheat sheet

- **Phases**: parse → (validate) → transform → render. (📄)
- **Under the hood**: markdown-it tokenizer + peg.js grammar for tags. (📄)
- **Outputs**: HTML string, React dynamic, React static JS. (📄)
- **Quality enforcement**: schema + custom validators in CI/editor. (📄)

## 14. Self-test questions

<details><summary>Answer</summary>

**Q1.** Why does Markdoc insist on being declarative?

Because fully declarative docs are machine-readable end-to-end, enabling static analysis, validation, deterministic builds, and a smaller security surface than arbitrary code execution.

</details>

<details><summary>Answer</summary>

**Q2.** What’s the difference between AST and renderable tree?

The AST is a syntactic representation tied to the parsed document (including locations and node types). The renderable tree is a serializable semantic representation after transform (including resolved variables), designed to be rendered into different targets.

</details>

<details><summary>Answer</summary>

**Q3.** Give one example of a schema validation rule.

A tag validator that requires exactly one child (e.g., “Providers must only have one child”) or an attribute type that requires `src` to start with `https://`. (📄 from Markdoc validation docs)

</details>

## References

- [Markdoc (Stripe post)](https://stripe.dev/blog/markdoc)
- [Markdoc docs: What is Markdoc?](https://markdoc.dev/docs/overview)
- [Markdoc docs: Phases of rendering](https://markdoc.dev/docs/render)
- [Markdoc docs: Validation](https://markdoc.dev/docs/validation)

