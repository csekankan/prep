# Rebuilding Netflix Video Processing Pipeline with Microservices — Explained
> **Source:** [Rebuilding Netflix Video Processing Pipeline with Microservices](https://netflixtechblog.com/rebuilding-netflix-video-processing-pipeline-with-microservices-4e5e6310e359) · Netflix · Jan 10, 2024 · and [The Making of VES: the Cosmos Microservice for Netflix Video Encoding](https://netflixtechblog.com/the-making-of-ves-the-cosmos-microservice-for-netflix-video-encoding-946b9b3cd300) · Netflix · Apr 9, 2024
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** The full source text for **Parts 1–2** was provided from local caches. This is explicitly a multi-part series; **only Parts 1–2 were available locally** for this update. The original posts reference images, but they were not captured, so diagrams below are recreated from the text.
> **Reading time:** ~85 min · **Level:** Beginner → Advanced
## 📰 The blog in plain English (read this instead of the original)
### 📰 Part 1 (Jan 2024): Overview of the rebuild
📄 From the source: Netflix’s **video processing pipeline** went live with the streaming launch in **2007**. Since then, Netflix expanded and upgraded it repeatedly to keep up with product and studio needs.
📄 From the source: Over ~15+ years, the pipeline evolved in several big ways:
- 📄 From the source: It expanded from **SDR** [standard dynamic range] at **standard definition** to **4K** and **HDR** [high dynamic range] to support the premium tier.
- 📄 From the source: It moved from **centralized linear encoding** to **distributed chunk-based encoding** (split video into chunks, encode them in parallel), reducing latency and increasing resiliency.
- 📄 From the source: It moved away from **dedicated instances** (limited capacity) and instead used Netflix’s internal **compute “trough”** created by autoscaling microservices, improving elasticity and utilization.
- 📄 From the source: It rolled out innovations like **per-title** and **per-shot** optimizations, improving member **QoE** [quality of experience].
- 📄 From the source: It integrated with studio systems to use rich metadata and enable experiences like **interactive storytelling**.
- 📄 From the source: It expanded beyond member streaming into **studio/content-development** use cases, which can have *different* latency and resiliency requirements.
📄 From the source: Netflix believes an efficient, flexible video processing pipeline is critical both for member streaming *and* for studios. So the Video and Image Encoding team (Encoding Technologies, “ET”) spent the last few years rebuilding the pipeline on Netflix’s next-generation microservice computing platform called **Cosmos**.
### 📄 From the source: “From Reloaded to Cosmos”
📄 From the source: Starting in **2014**, Netflix operated the pipeline on a third-generation platform called **Reloaded**.
📄 From the source: Reloaded was “well-architected” with good stability, scalability, and some flexibility, and it enabled many encoding innovations.
📄 From the source: However, Reloaded was designed around one main use case: take high-quality studio media files (**mezzanines**) and convert them into compressed assets for Netflix streaming.
📄 From the source: Reloaded was built as a **single monolithic system**. Developers across multiple media teams in ET and the platform partner team **Content Infrastructure and Solutions (CIS)** worked in the same codebase to build one system that handled all media assets.
📄 From the source: Over time, Reloaded expanded to many new use cases, and its limitations started to slow Netflix down:
- 📄 From the source: **Coupled functionality.** Reloaded had “worker modules” plus an “orchestration module”, and adding a new module + integrating it into orchestration took non-trivial effort. This encouraged “augment what exists” instead of “create new”. Example: **video quality calculation** was implemented *inside* the video encoder module, making it extremely difficult to recompute quality without re-encoding.
- 📄 From the source: **Monolithic structure.** Modules were often co-located in the same repository, so isolation rules were easy to violate. Unintended code reuse across boundaries created tight coupling and reduced velocity. Tight coupling also forced **joint deployment** (deploy everything together).
- 📄 From the source: **Long release cycles.** Joint deployments made debugging and rollback scary, so Netflix used a “release train”: every two weeks, they took a snapshot of all modules and promoted it to a release candidate, then ran exhaustive testing for about **two weeks**. Depending on merge timing, a change took **2–4 weeks** to reach production.
📄 From the source: As the system grew, feature contribution slowed. Promising ideas were abandoned because overcoming architectural limits was too costly. Reloaded became a drag on development.
📄 From the source: In **2018**, CIS and ET started building **Cosmos**, a next-generation platform. They wanted Reloaded’s stability and scalability *plus* much higher flexibility and development velocity.
📄 From the source: Cosmos is a computing platform for **workflow-driven, media-centric microservices**:
- 📄 From the source: Microservices provide strong decoupling between services.
- 📄 From the source: Per-microservice workflow support reduces the burden of complex media workflow logic.
- 📄 From the source: Abstractions let algorithm developers focus on manipulating audio/video signals, not infrastructure.
### 📄 From the source: “Building the Video Processing Pipeline in Cosmos”
📄 From the source: A key step in microservices is defining good **service boundaries**.
📄 From the source: Netflix analyzed the processing steps that media assets go through (analysis + transforms), identified boundaries, grouped steps into domains, and turned those domains into microservices.
📄 From the source: Example: Reloaded’s video encoding module bundled 5 steps:
1. divide the input video into small chunks
2. encode each chunk independently
3. calculate quality (VMAF) of each chunk
4. assemble encoded chunks into a single encoded video
5. aggregate quality scores from all chunks
📄 From the source: Netflix observed that chunking + assembling are internal implementation details to satisfy latency/resiliency, while **quality calculation** is a separate concern. So in Cosmos, they created two independent microservices:
- 📄 From the source: **Video Encoding Service (VES)**: handles encoding, with chunking + assembling abstracted inside the service.
- 📄 From the source: **Video Quality Service (VQS)**: computes video quality scores (VMAF) separately.
📄 From the source: Applying this approach to the pipeline produced (at least) the following services (the post says there are more, with some Netflix-specific ones omitted):
📄 From the source: **Video Inspection Service (VIS)**: inspects a mezzanine, extracts metadata for downstream services, flags invalid/unexpected metadata and provides actionable feedback upstream.
📄 From the source: **Complexity Analysis Service (CAS)**: analyzes a mezzanine to understand content complexity. It calls VES for pre-encoding and VQS for quality evaluation, and stores results in a database so they can be reused.
📄 From the source: **Ladder Generation Service (LGS)**: creates a full **bitrate ladder** for an encoding family (H.264, AV1, etc.). It fetches complexity data from CAS and runs optimization algorithms to create encoding recipes. Netflix notes CAS + LGS cover many innovations they have previously blogged about (per-title, mobile encodes, per-shot, optimized 4K encoding, etc.). By splitting LGS from CAS, they decouple ladder optimization from complexity-data management to enable faster experimentation and innovation.
📄 From the source: **Video Encoding Service (VES)**: takes a mezzanine + an encoding recipe and outputs an encoded video. The recipe specifies format and output properties (resolution, bitrate, etc.). The service also offers options to tune latency/throughput depending on use case.
📄 From the source: **Video Validation Service (VVS)**: takes an encoded video + a list of expectations (encoding recipe attributes + codec conformance requirements). It analyzes the encoded video, compares against expectations, and flags discrepancies.
📄 From the source: **Video Quality Service (VQS)**: takes mezzanine + encoded video and computes the encoded video’s quality score (**VMAF**).
### 📄 From the source: Service orchestration (two orchestrators)
📄 From the source: The services work together to generate needed assets. Netflix has two main pipeline use cases: **member streaming** and **studio operations**. Netflix built a dedicated workflow orchestrator for each use case so orchestration can be customized for business needs.
📄 From the source: **Streaming Workflow Orchestrator** (for member streaming):
- 📄 From the source: Uses almost all video services to produce streaming assets.
- 📄 From the source: Uses VIS to detect/reject non-conformant or low-quality mezzanines.
- 📄 From the source: Uses LGS for recipe optimization.
- 📄 From the source: Uses VES for encoding.
- 📄 From the source: Uses VQS for quality measurement; quality data is fed into Netflix’s data pipeline for analytics/monitoring.
- 📄 From the source: Also uses audio and timed-text services, plus packaging services to containerize assets for streaming.
- 📄 From the source: Encoded assets are deployed to Netflix’s **CDN** to be watched potentially millions of times.
📄 From the source: **Studio Workflow Orchestrator** (for studio operations):
- 📄 From the source: Produces assets like marketing clips and daily production editorial proxies.
- 📄 From the source: Studio requests are generally **latency-sensitive** (someone may be waiting to review a video to decide the next day’s shoot plan).
- 📄 From the source: Optimizes for fast turnaround and focuses on core media processing.
- 📄 From the source: Calls VIS to extract metadata, then calls VES using predefined recipes.
- 📄 From the source: Has unique requirements and is the exclusive user of some encoding features like **forensic watermarking** and **timecode/text burn-in**.
### 📄 From the source: Where Netflix is now
📄 From the source: Netflix ran the new Cosmos-based pipeline alongside Reloaded in production for a few years, migrated needed functionality, shifted traffic gradually “one use case at a time”, and completed the switchover in **September 2023**.
📄 From the source: Netflix already sees benefits, especially ease of feature delivery. Example: Netflix launched an **advertising-supported plan** in **November 2022**. Processing ad creatives had new challenges (formats differed from movie/TV mezzanines, plus new business-driven processing requirements). With Cosmos modularity and productivity benefits, Netflix could iterate quickly and support the launch.
📄 From the source: This blog is an overview and intro. The next blog will deep dive into **VES**, including step-by-step service creation and lessons learned. Netflix also plans to cover other video services in future tech blogs.
### 📰 Part 2 (Apr 2024): The Making of VES (the Cosmos microservice for Netflix video encoding)
📄 From the source: This is the second post in Netflix’s multi-part series. It dives into how Netflix built the **Video Encoding Service (VES)** and shares lessons learned.
📄 From the source: Cosmos is Netflix’s next-generation media computing platform. It combines **microservices**, **asynchronous workflows**, and **serverless functions** to modernize media pipelines with better flexibility, efficiency, and developer productivity. Netflix’s video team in Encoding Technologies (ET) has been rebuilding the video pipeline on Cosmos.
📄 From the source: VES is one microservice in that pipeline. At a high level, it takes an ingested **mezzanine** and an encoding recipe and produces an encoded video stream for member streaming or studio/production use cases.
📄 From the source: Netflix lists key requirements VES must meet:
- 📄 From the source: **Many outputs**: because Netflix serves devices from phones to browsers to Smart TVs, VES must support multiple codec formats, resolutions, and quality levels.
- 📄 From the source: **Chunked encoding** is mandatory to meet latency needs, and VES must support use cases with different latency sensitivity.
- 📄 From the source: **Continuous release** is crucial to enable fast product innovation in both streaming and studio.
- 📄 From the source: **Cost efficiency**: huge daily job volume means VES must use resources efficiently.
📄 From the source: Netflix notes they omit certain Netflix-specific details that aren’t integral to the main message.
📄 From the source: A Cosmos microservice is built from **three layers**:
- 📄 From the source: **Optimus** (API layer): receives requests.
- 📄 From the source: **Plato** (workflow layer): orchestrates media processing steps.
- 📄 From the source: **Stratum** (serverless computing layer): runs the actual media processing.
📄 From the source: These layers communicate asynchronously via a home-grown, **priority-based messaging** system called **Timestone**. Netflix chose **Protobuf** for message payloads due to efficiency and cross-platform support.
📄 From the source: Cosmos provides a **service generator** to bootstrap services. With a few clicks in a UI, it creates code repositories for all three layers, enables platform capabilities (discovery, logging, tracing, etc.), sets up release pipelines, and provides dashboards. This lets developers quickly start adding encoding logic and deploy to the cloud for experimentation.
#### 📄 From the source: Optimus (API layer)
📄 From the source: Optimus is the gateway into VES—users interact only through Optimus. The API is a strong contract: as long as the API is stable, users are shielded from internal changes. This decoupling enables faster internal iteration.
📄 From the source: VES exposes a clean API endpoint `encodeVideo` that accepts an `EncodeRequest` and returns an `EncodeResponse` **asynchronously** via Timestone messages. The request includes the source video and a `Recipe` containing codec, resolution, and latency controls (chunking directives).
📄 From the source: Cosmos auto-generates an RPC client from the API data model. When a request arrives, Optimus validates it and (when applicable) converts it into an internal data model before handing off to Plato.
#### 📄 From the source: Plato (workflow layer)
📄 From the source: Plato governs the processing steps. Cosmos supports two paradigms for Plato: a forward-chaining rule engine and a **DAG** (directed acyclic graph). VES has a linear workflow, so Netflix chose the DAG model for simplicity.
📄 From the source: In Plato DAGs, nodes are stages and edges are dependencies. VES needs parallel chunk encoding for latency and resilience. Plato’s DAG supports workflow-level parallelism via a **MapReduce** mode: Map nodes can run in parallel, and a Reduce node triggers when all associated Map nodes are complete.
📄 From the source: Netflix defined **five nodes** for the VES workflow:
- 📄 From the source: **Splitter**: divides the video into chunks based on recipe chunking directives.
- 📄 From the source: **Encoder**: encodes a chunk (a Map node).
- 📄 From the source: **Assembler**: stitches chunks (a Reduce node).
- 📄 From the source: **Validator**: validates the assembled encode.
- 📄 From the source: **Notifier**: notifies the API layer when workflow completes.
📄 From the source: Lightweight nodes (e.g., Notifier) can run in Plato runtime. Resource-intensive work is delegated to Stratum functions (encoding, assembling) via message queues. The Validator node calls another Cosmos service, **Video Validation Service (VVS)**.
#### 📄 From the source: Stratum (serverless computing layer)
📄 From the source: Stratum is where media samples can be accessed. Developers implement **Stratum Functions** and package their media tools into **Docker images**. Images are published to Netflix’s internal registry (part of **Titus**). In production, Titus auto-scales instances based on job queue depth.
📄 From the source: VES supports multiple codec formats (examples: **AVC**, **AV1**, **VP9**) and uses different encoder binaries per codec. Netflix notes **AVC is ~20 years old** and stable, while **AV1** is newer and under active improvements/experiments with frequent upgrades.
📄 From the source: To manage variability, Netflix created **multiple Stratum Functions**, one per codec format, so each codec’s encoder can be released independently without impacting others.
📄 From the source: Stratum provides abstractions for media access patterns: inputs are presented as locally mounted frames, and persisting outputs is like writing a local file; streaming bytes and retries are abstracted. Netflix shows an example where the essential code can be as simple as an `ffmpeg` command.
📄 From the source: Encoding is resource-intensive and depends on codec + recipe. Netflix benchmarked CPU/RAM patterns and used Cosmos’s **container shaping** feature. They define multiple **container shapes** (CPU/RAM/etc). Routing rules assign jobs to shapes based on codec + resolution, enabling better **bin packing** and higher utilization.
📄 From the source: The post gives an example bin packing visualization: a **16-core EC2** instance packed with **5 encoding containers** of **3 different shapes**.
#### 📄 From the source: Continuous Release
📄 From the source: After VES launched, Netflix emphasized iteration (new needs, performance, resilience). They wanted Cosmos services to continuously release changes safely.
📄 From the source: Because VES is single-functionality, feature changes are typically small/cohesive and easier to review. The explicit API contract limits the test surface, and Cosmos provides a **pyramid-based testing framework** to guide tests at different levels.
📄 From the source: Netflix’s release pipeline is fully automated: after merge it checks out code, compiles/builds, runs unit/integration/end-to-end tests, and deploys if healthy. Typical time from merge to feature landing is **~30 minutes**, compared to **2–4 weeks** in Reloaded.
📄 From the source: In production, services emit metrics/logs collected by the platform for dashboards and alerting. Deviations can trigger alerts and (with “canary” enabled) automatic rollback.
#### 📄 From the source: Learnings
📄 From the source: VES was Netflix’s video team’s **first microservice**, and they learned several lessons:
- 📄 From the source: **Define a proper service scope.** Netflix initially tried one encoding service per codec format. They were overwhelmed by overhead and repetitive work. Example: adding watermarking would require similar changes across multiple services. Their second iteration consolidated codecs into one service sharing API + workflow, while keeping codec-specific Stratum Functions to evolve independently. They note this choice is reversible, and if one codec later needs a totally different workflow, it can be split out again.
- 📄 From the source: **Be pragmatic about data modeling.** Netflix started with strict separation: each service and even each layer had its own data model with converters. This led to multiple models for the same concepts (bit-depth, resolution). While per-codec bit-depth types can encode constraints (e.g., 8-bit AVC vs 10-bit AV1), the cost of translations can outweigh benefits. They created a shared library for common/stable video-domain concepts (frame rate, scan type, color space, etc.) reused across the video team’s services, and keep service-specific models local.
- 📄 From the source: **Embrace service API changes.** APIs are strong contracts, but it’s inevitable early versions become inadequate. Treating APIs as “unchangeable” forces sub-optimal workarounds. Netflix notes an advantage: VES is internal to ET, and its two users (Streaming Workflow Orchestrator and Studio Workflow Orchestrator) are owned within ET, so teams can align and collaborate for smooth API evolution.
## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| Netflix video processing pipeline | The end-to-end system that turns high-quality studio inputs into streaming/studio-ready assets (video, audio, text, packaging). |
| Mezzanine | A high-quality “source” media file received from studios (less compressed, large, used as the input for generating many output encodes). |
| Encode / encoding | Compressing video into a target codec/bitrate/resolution to balance quality vs bandwidth/device constraints. |
| SDR | Standard Dynamic Range, “normal” contrast/brightness range compared to HDR. |
| HDR | High Dynamic Range, higher brightness/contrast capabilities requiring careful encoding and metadata. |
| 4K | High-resolution video (roughly 3840×2160) that is more compute/bitrate intensive than HD. |
| QoE | Quality of Experience, member-perceived playback quality (start time, rebuffering, visual quality, etc.). |
| Centralized linear encoding | A design where one job encodes a full asset in sequence, with less parallelism and weaker failure isolation. |
| Chunk-based encoding | Splitting input into chunks/segments so encoding can run in parallel and failures can be retried per-chunk. |
| Resiliency | Ability to keep making progress despite failures (worker crashes, bad inputs, capacity fluctuations). |
| Elasticity | Ability to scale compute up/down with demand; “use more machines when needed, fewer otherwise.” |
| Autoscaling microservices | Services that automatically adjust the number of instances based on load, creating spare capacity “troughs” at times. |
| Compute trough (Netflix-internal term) | Spare compute capacity created by autoscaling behavior that can be reclaimed for batch jobs like encoding. |
| Reloaded | Netflix’s third-generation (2014+) monolithic video processing platform that later became a velocity bottleneck. |
| Monolith | A single system/codebase where many modules are developed/deployed together, increasing coupling and release risk. |
| Module coupling | When one part depends on internal behavior of another, making change and independent deployment hard. |
| Release train | A fixed-schedule release process where changes are batched, heavily tested, and deployed together (2–4 weeks in Reloaded). |
| Cosmos | Netflix’s next-generation platform for workflow-driven, media-centric microservices. |
| Cosmos service generator | A Cosmos UI tool that scaffolds a complete 3-layer service (repos, discovery/logging/tracing, release pipelines, dashboards) so teams can start experimenting quickly. |
| Optimus | Cosmos API layer and the gateway into a service like VES; defines the external contract and validates requests. |
| encodeVideo | The VES API endpoint defined in Optimus that accepts an EncodeRequest and returns an EncodeResponse asynchronously. |
| Protobuf | Protocol Buffers, the schema-based binary serialization format Netflix uses for Timestone message payloads (efficient + cross-platform). |
| RPC client | Client code auto-generated from the Protobuf API model so callers can build requests and invoke VES consistently. |
| EncodeRequest / EncodeResponse | The Protobuf request/response messages for `encodeVideo` (source video + recipe in, output video or error out). |
| ChunkingDirectives | Recipe fields that control how VES splits video into chunks (latency/parallelism controls). |
| Plato | Cosmos workflow layer that orchestrates a service’s processing steps as a state machine. |
| DAG (directed acyclic graph) | A workflow representation (nodes + dependency edges) used by Plato for VES because its flow is linear. |
| Forward-chaining rule engine | An alternative Plato programming paradigm in Cosmos (mentioned by the post, not chosen for VES). |
| MapReduce (workflow mode) | Plato DAG feature where Map nodes run in parallel (per chunk) and a Reduce node runs after all Maps complete (assembly). |
| Splitter / Encoder / Assembler / Validator / Notifier | The five Plato nodes Netflix uses for VES: split into chunks, encode chunks (Map), assemble (Reduce), validate, and notify completion. |
| Timestone | Netflix’s home-grown, priority-based asynchronous messaging system connecting Optimus, Plato, and Stratum. |
| Priority-based messaging | A messaging system that can prioritize certain jobs/messages (e.g., urgent studio encodes) over others to meet latency goals. |
| Stratum | Cosmos serverless computing layer where media is accessed and processed via containerized functions. |
| Serverless function (Cosmos context) | A function-like compute unit (Stratum Function) that runs on-demand on managed container infrastructure, scaling with queue depth. |
| Stratum Function | A serverless “function” implemented by service developers, packaged as a Docker image, that runs heavy media processing work (encode/assemble). |
| Docker image | The container artifact used to package Stratum Functions and codec tooling so they can run reproducibly on the compute platform. |
| Titus | Netflix’s internal container platform; Stratum Function images are published to an internal registry “part of Titus”, and production scales based on queue depth. |
| Encoder binary | The codec-specific executable/library used inside a Stratum Function to perform actual encoding work. |
| AVC | H.264/AVC codec family; described as ~20 years old and stable in the VES post. |
| VP9 | A video codec format supported by VES (example in the post). |
| Container shaping | Cosmos feature for selecting right-sized resource allocations (CPU/RAM/etc.) for an encoding job based on codec/recipe. |
| Container shape | A named resource bundle (CPU, RAM, network, disk) used for scheduling/packing encoding containers efficiently. |
| Routing rules (shapes) | Rules that map codec + resolution (and similar recipe properties) to a container shape. |
| Bin packing | Packing differently sized encoding containers onto hosts to maximize utilization while meeting CPU/RAM constraints. |
| EC2 instance | A cloud VM host (AWS EC2) used as an example in the post’s bin-packing illustration (16-core instance packed with 5 containers). |
| Continuous release | Shipping code changes to production frequently and safely (enabled by API contracts + automated pipeline + canaries). |
| Testing pyramid | A framework guiding which tests to write at which levels (unit → integration → end-to-end) to balance speed and confidence. |
| Canary (deploy) | A mechanism to automatically detect metric deviations after deploy and roll back if needed. |
| Microservice | A small, independently deployable service with a focused responsibility and a well-defined API/contract. |
| Workflow | A defined sequence/DAG of steps with retries, branching, and state; used to orchestrate microservices. |
| Service boundary | The “line” that decides what belongs inside a service vs outside; aims to minimize coupling. |
| Encoding recipe | Parameters for producing an encode (codec, resolution, bitrate, and other settings). |
| Bitrate ladder | A set of encodes at different bitrates/resolutions enabling adaptive streaming on varying network/device conditions. |
| Encoding family | A codec family like H.264 or AV1 with specific conformance rules and tradeoffs. |
| H.264 | A widely used video codec; relatively mature and broadly supported. |
| AV1 | A newer, more efficient codec that can reduce bitrate for similar quality but may be more compute intensive. |
| VMAF | Video Multi-Method Assessment Fusion, an objective metric Netflix uses to estimate perceived video quality. |
| VIS | Video Inspection Service, extracts metadata and validates/flags issues in mezzanines. |
| CAS | Complexity Analysis Service, analyzes content complexity and stores reusable analysis results. |
| LGS | Ladder Generation Service, generates bitrate ladders/recipes from complexity data using optimization algorithms. |
| VES | Video Encoding Service, produces encoded video from mezzanine + recipe, abstracting chunking/assembly inside. |
| VVS | Video Validation Service, checks encoded video against expectations and codec conformance requirements. |
| VQS | Video Quality Service, computes VMAF quality scores for an encoded video. |
| Streaming Workflow Orchestrator | Orchestrator tuned for member streaming: quality gates, recipe optimization, quality analytics, packaging, and CDN deployment. |
| Studio Workflow Orchestrator | Orchestrator tuned for studio ops: fast turnaround, predefined recipes, special studio-only features. |
| CDN | Content Delivery Network; distributes final packaged content near users for efficient streaming. |
| Packaging (containerization) | Putting video/audio/text streams into delivery containers (e.g., MP4, CMAF) suitable for streaming clients. |
| Timed text | Subtitles/captions and related text tracks synchronized with video time. |
| Forensic watermarking | Embedding identifying signals into video for leakage tracing, especially important for studio workflows. |
| Timecode/text burn-in | Rendering timecode or text overlays directly into video pixels, often used in editorial/proxy workflows. |
| Codec conformance | Rules required by the codec spec; violating them can break playback on devices/players. |
| ET / CIS | Netflix teams: Encoding Technologies (ET) and Content Infrastructure and Solutions (CIS), partners on Cosmos + pipeline. |
| MCE | Media Cloud Engineering, CIS’s former name (per the source footnote). |
| Interactive storytelling | Experiences requiring extra metadata and assets beyond “just a video file”, supported by studio integration. |
| Advertising-supported plan | Netflix product launched Nov 2022; ad creative processing required pipeline iteration, cited as a Cosmos benefit. |
## TL;DR (5 bullets max)
- 📄 From the source: Netflix rebuilt its video processing pipeline from the monolithic **Reloaded** platform into microservices on **Cosmos**, and completed switchover in **Sep 2023**.
- 📄 From the source: Reloaded’s tight coupling forced “release trains” and **2–4 week** lead times; microservices aim to restore fast iteration.
- 📄 From the source: The new pipeline is split into focused services like **VIS/CAS/LGS/VES/VVS/VQS** plus separate workflow orchestrators for streaming vs studio.
- 🧠 Engineering knowledge: The main technical win is **decoupling** (independent deployability) while keeping end-to-end correctness via **workflows, contracts, and validation gates**.
- 🧠 Engineering knowledge: Chunk-based encoding + elastic compute makes latency/resiliency tunable per use case, and reduces blast radius of failures.
## 1. Prerequisites — concepts you need first
### Mezzanines vs delivery encodes
**What it is:** A mezzanine is a high-quality “master” file. Delivery encodes are smaller, compressed versions optimized for streaming or studio workflows.
**Why it matters here:** Netflix’s pipeline takes one mezzanine and produces many output assets (multiple codecs, resolutions, bitrates).
**How it works (tiny example):** 💭 A studio delivers `Movie_4K_HDR_ProRes.mov` (very large). The pipeline outputs a ladder like `AV1_2160p_15Mbps`, `AV1_1080p_6Mbps`, `H264_720p_3Mbps`, each with consistent audio/subtitles and packaging.
### Bitrate ladders and adaptive streaming
**What it is:** A bitrate ladder is a set of encodes that let the player switch quality up/down based on bandwidth/CPU.
**Why it matters here:** LGS exists largely to generate these ladders and recipes per content/codec family.
**How it works (tiny example):** 💭 If the user’s bandwidth drops, the player may switch from `1080p@6Mbps` to `720p@3Mbps` at the next segment boundary to avoid rebuffering.
### Chunk-based encoding (parallelism + retry)
**What it is:** Split the input video into chunks/segments and encode chunks independently in parallel.
**Why it matters here:** Netflix explicitly moved from linear encoding to chunk-based encoding to reduce latency and improve resiliency.
**How it works (tiny example):** 💭 A 60-minute video split into 4-second chunks yields \(60 \times 60 / 4 = 900\) chunks. You can encode many chunks concurrently, and retry only the failed chunk.
### Microservices and service boundaries
**What it is:** A microservice is independently deployable and owns a focused responsibility and data contract.
**Why it matters here:** Netflix’s rebuild is fundamentally about splitting a monolith into services with clean boundaries (e.g., VES vs VQS).
**How it works (tiny example):** VES takes `(mezzanine_ref, recipe)` and returns `(encoded_asset_ref, encode_metadata)`. VQS takes `(mezzanine_ref, encoded_asset_ref)` and returns `(vmaf_score, per-shot scores...)`. Separating them lets you recompute quality without re-encoding.
### Workflow orchestration (DAGs, retries, idempotency)
**What it is:** A workflow is a state machine that runs steps, tracks progress, retries failures, and can branch based on conditions.
**Why it matters here:** Netflix uses orchestrators to “compose” independent services into one end-to-end pipeline for streaming or studio needs.
**How it works (tiny example):** A workflow can express: `Inspect -> (if ok) Analyze -> Generate ladder -> Encode -> Validate -> Score quality -> Package -> Publish`, with timeouts and retries per step.
### Objective quality metrics (VMAF)
**What it is:** VMAF is an algorithm/metric that estimates perceived video quality by comparing a reference (mezzanine) and a distorted version (encoded output).
**Why it matters here:** Netflix split quality computation into VQS and uses it for quality gating and analytics.
**How it works (tiny example):** 💭 If a candidate encode scores VMAF 92 and another scores 89 at the same bitrate, the system might prefer the 92 encode or adjust recipe knobs.
## 2. The problem
📄 From the source: Reloaded started as a good fit for a single use case (mezzanine → streaming assets) but expanded to many workflows and requirements.
📄 From the source: The main problems were not “encoding is hard” (it is), but “the platform architecture made change expensive”:
- 📄 From the source: Coupled modules made it hard to add new capabilities cleanly (quality calculation embedded inside encoder).
- 📄 From the source: Loose boundary enforcement in one repo led to tight coupling and forced joint deployments.
- 📄 From the source: Joint deployments led to risk, fear, and slow release trains (2–4 weeks to production).
🧠 Engineering knowledge: Video pipelines face constant change:
- New codecs and device capabilities (AV1, HDR formats, constraints).
- New product features and business workflows (ads, interactive experiences).
- New studio requirements (fast proxies, watermarking, review loops).
So the pipeline needs both **reliability** (assets must be correct) and **high iteration velocity** (ship new workflows safely).
## 3. The solution at a glance
```mermaid
flowchart LR
  subgraph Inputs["Inputs"]
    M["Mezzanine (studio master)"]
    META["Studio metadata systems"]
  end
  subgraph Cosmos["Cosmos (workflow-driven microservice platform)"]
    O1["Streaming Workflow Orchestrator"]
    O2["Studio Workflow Orchestrator"]
    VIS["VIS: Video Inspection Service"]
    CAS["CAS: Complexity Analysis Service"]
    LGS["LGS: Ladder Generation Service"]
    VES["VES: Video Encoding Service"]
    VVS["VVS: Video Validation Service"]
    VQS["VQS: Video Quality Service (VMAF)"]
    DB["Complexity/analysis DB"]
  end
  subgraph Other["Other pipeline services (mentioned)"]
    AUD["Audio services"]
    TXT["Timed-text services"]
    PKG["Packaging services"]
    DATA["Data pipeline (quality analytics/monitoring)"]
  end
  subgraph Outputs["Outputs"]
    CDN["CDN (member streaming)"]
    STU["Studio outputs (clips, proxies)"]
  end
  M --> VIS
  META --> VIS
  O1 --> VIS
  O1 --> CAS
  CAS -->|"pre-encode request"| VES
  CAS -->|"quality eval"| VQS
  CAS --> DB
  O1 --> LGS
  LGS --> DB
  O1 -->|"final encodes"| VES
  O1 --> VVS
  O1 -->|"quality scores"| VQS
  O1 --> AUD
  O1 --> TXT
  O1 --> PKG
  VQS --> DATA
  PKG --> CDN
  O2 --> VIS
  O2 -->|"predefined recipes"| VES
  VES --> STU
```
📄 From the source: Netflix moved from a monolithic platform (Reloaded) to a microservice pipeline on Cosmos. Each microservice owns one responsibility (inspection, analysis, ladder generation, encoding, validation, quality). Two orchestrators compose these services differently for streaming vs studio use cases.
## 4. How it works — step by step
### Running example (we’ll trace this end-to-end)
💭 Assumption / hypothetical: A studio delivers a 60-minute 4K HDR mezzanine:
- `asset_id`: `MOV1234`
- `mezzanine_uri`: `s3://studio-ingest/MOV1234_4K_HDR_ProRes.mov`
- Target for members: **AV1** ladder + **H.264** ladder
- Studio wants: a fast **1080p proxy** with **burn-in timecode**
### Streaming workflow (member assets)
1. **VIS inspects the mezzanine.**
   - 📄 From the source: Extracts metadata from different layers and flags invalid/unexpected metadata.
   - Output (example): codec, frame rate, HDR signaling, audio track layout, timecode, etc.
2. **CAS analyzes content complexity.**
   - 📄 From the source: Calls VES for pre-encoding and VQS for quality evaluation.
   - Stores complexity results in a DB so later runs can reuse them.
3. **LGS generates encoding recipes (the ladder).**
   - 📄 From the source: Fetches complexity data from CAS and runs optimization to produce recipes for a codec family (AV1, H.264).
4. **VES performs final encoding using the recipes.**
   - 📄 From the source: Takes mezzanine + recipe, produces encoded video, and exposes knobs to trade latency vs throughput.
5. **VVS validates encodes.**
   - 📄 From the source: Checks encoded video against recipe attributes and codec conformance expectations; flags discrepancies.
6. **VQS computes quality scores for monitoring/analytics.**
   - 📄 From the source: Computes VMAF using mezzanine + encoded video; feeds quality data to Netflix’s data pipeline.
7. **Packaging + audio + timed-text services run.**
   - 📄 From the source: Orchestrator uses these services to containerize and prepare streaming-ready assets.
8. **Final assets are deployed to the CDN.**
   - 📄 From the source: These assets may be watched millions of times.
### Studio workflow (fast-turnaround assets)
1. **VIS extracts metadata** (same inspection service).
2. **VES encodes using predefined recipes** tuned for studio needs (fast turnaround).
3. **Studio-only features** may apply (forensic watermarking, timecode/text burn-in).
4. **Outputs are produced** for internal/studio consumption (clips, proxies).
```mermaid
sequenceDiagram
  participant SWO as StreamingOrchestrator
  participant VIS as VIS
  participant CAS as CAS
  participant DB as AnalysisDB
  participant LGS as LGS
  participant VES as VES
  participant VVS as VVS
  participant VQS as VQS
  participant PKG as Packaging
  participant CDN as CDN
  participant DATA as DataPipeline
  SWO->>VIS: Inspect mezzanine, extract metadata
  VIS-->>SWO: Metadata + issues if any
  SWO->>CAS: Analyze complexity
  CAS->>VES: Pre-encode samples
  VES-->>CAS: Sample encodes
  CAS->>VQS: Compute VMAF on samples
  VQS-->>CAS: Quality signals
  CAS->>DB: Store complexity results
  SWO->>LGS: Generate bitrate ladders for codec families
  LGS->>DB: Read complexity data
  LGS-->>SWO: Encoding recipes
  SWO->>VES: Encode full asset per recipe
  VES-->>SWO: Encoded video outputs
  SWO->>VVS: Validate encodes vs expectations
  VVS-->>SWO: Pass or discrepancies
  SWO->>VQS: Compute final quality scores
  VQS-->>SWO: VMAF scores
  VQS->>DATA: Publish quality analytics
  SWO->>PKG: Containerize and package
  PKG-->>SWO: Packaged assets
  SWO->>CDN: Deploy assets for streaming
```
## 5. Deep dive — internals
### Reloaded → Cosmos: why “decoupling” matters operationally
In simple terms: Reloaded made changes risky because many modules shipped together, so Netflix rebuilt the pipeline as separately deployable services orchestrated by workflows.
📄 From the source: Reloaded’s joint deployment forced slow release trains and made rollback/debugging harder.
🧠 Engineering knowledge: The key internal mechanism is **reducing the blast radius**:
- In a monolith, a change to “quality calculation” can unintentionally affect encoding throughput and force the entire system to redeploy.
- With microservices, you can roll out a VQS change without touching VES, provided the API/contract is stable.
**Worked example (the “quality without re-encode” boundary):**
| Goal | Monolith (coupled) | Microservices (decoupled) |
|---|---|---|
| Recompute quality for an existing encode | Might require running encoder code path again (expensive) | Call VQS with `(mezzanine_ref, encoded_ref)` and recompute VMAF without re-encoding |
### Service boundaries: splitting “encoding” from “quality”
In simple terms: Netflix turned one big “encoding module” into multiple services so each piece can evolve independently.
📄 From the source: Reloaded’s encoding module did chunking, encoding, VMAF, assembling, and aggregation.
📄 From the source: Cosmos splits at least VES (encoding) and VQS (quality). Chunking and assembling are internal to VES.
```mermaid
flowchart TD
  A["Reloaded: Encoder module (one boundary)"] --> B["chunk input"]
  A --> C["encode chunks"]
  A --> D["compute VMAF per chunk"]
  A --> E["assemble output"]
  A --> F["aggregate VMAF"]
  subgraph CosmosSplit["Cosmos: clearer boundaries"]
    VES2["VES: encoding (chunking+assembly internal)"]
    VQS2["VQS: quality (VMAF)"]
  end
  VES2 -->|"produces"| OUT["Encoded video"]
  VQS2 -->|"consumes mezzanine + encoded"| Q["Quality score(s)"]
```
🧠 Engineering knowledge: Good boundaries usually require:
- **A stable contract** (inputs/outputs, schema versions).
- **Explicit ownership** of concerns (VES owns encoding correctness/performance; VQS owns quality computation logic).
- **Observability hooks** so orchestrators can treat services as black boxes but still debug.
### VIS (Video Inspection Service)
In simple terms: VIS is the “front door” quality gate—it reads the mezzanine, extracts metadata, and blocks obviously bad inputs early.
📄 From the source: VIS extracts metadata from different layers and flags invalid/unexpected metadata with actionable feedback upstream.
**What “metadata” usually includes (engineering knowledge):**
- Container metadata: duration, track list, time base.
- Video stream: resolution, frame rate, bit depth, color primaries/transfer, HDR signaling.
- Audio streams: channel layout, sample rate, language tags.
- Subtitles/other tracks: formats, languages, timings.
**Example inspection result (illustrative):**
```json
{
  "asset_id": "MOV1234",
  "video": {"width": 3840, "height": 2160, "fps": "24000/1001", "hdr": true},
  "audio_tracks": [{"lang": "en", "channels": "5.1"}, {"lang": "es", "channels": "stereo"}],
  "issues": []
}
```
🧠 Engineering knowledge: Early rejection is a reliability and cost win—encoding is expensive, so you want to fail fast when inputs are malformed.
### CAS (Complexity Analysis Service)
In simple terms: CAS runs “measurements” on a mezzanine that predict how hard it is to encode well, then saves results so you don’t repeat work.
📄 From the source: CAS performs analysis to understand content complexity, calls VES for pre-encoding and VQS for quality evaluation, and stores results in a DB for reuse.
**Why complexity analysis exists (engineering knowledge):**
Different content behaves differently at the same bitrate:
- Fast motion + film grain tends to need more bits.
- Animation/comics may compress “easier”.
- Dark scenes and fine textures can be tricky.
**A simple mental model:**
1. CAS picks representative segments/shots.
2. CAS asks VES to encode them with trial settings (“pre-encode”).
3. CAS asks VQS to compute quality metrics for those trials.
4. CAS stores a compact “complexity profile” keyed by asset + parameters.
```mermaid
flowchart LR
  M["Mezzanine"] --> CAS2["CAS"]
  CAS2 -->|"trial encodes"| VES3["VES"]
  VES3 -->|"samples"| CAS2
  CAS2 -->|"quality eval"| VQS3["VQS"]
  VQS3 -->|"scores"| CAS2
  CAS2 -->|"store profile"| DB2["Complexity DB"]
```
### LGS (Ladder Generation Service)
In simple terms: LGS turns complexity data into a full set of encoding recipes (the ladder) using optimization algorithms.
📄 From the source: LGS fetches complexity data from CAS and runs optimization to create encoding recipes for encoding families (H.264, AV1, etc.).
📄 From the source: Netflix explicitly split LGS from CAS to decouple “ladder optimization algorithms” from “complexity analysis data management”, enabling more experimentation and faster innovation.
**Worked mini-example (ladder as a table):**
💭 Assumption / hypothetical: For `MOV1234` in AV1, LGS produces:
| Rung | Resolution | Bitrate | Codec | Notes |
|---|---:|---:|---|---|
| 1 | 3840×2160 | 15 Mbps | AV1 | high-end devices |
| 2 | 1920×1080 | 6 Mbps | AV1 | mainstream |
| 3 | 1280×720 | 3 Mbps | AV1 | low bandwidth |
🧠 Engineering knowledge: Under the hood, “optimization” often means “search over a constrained space”:
- Objective: maximize quality at given bitrate(s), or minimize bitrate for target quality.
- Constraints: device decode limits, codec profile/level, per-rung spacing, encoding time budgets.
### VES (Video Encoding Service)
In simple terms: VES is the factory—given a mezzanine and a recipe, it produces an encoded video, hiding chunking/assembly details.
📄 From the source: VES takes mezzanine + recipe and creates an encoded video; recipe includes codec + output properties (resolution, bitrate, etc.). VES exposes options to fine-tune latency/throughput depending on the use case.
🧠 Engineering knowledge: A chunk-based encoder usually looks like this internally:
1. Split into chunks (time-based segments).
2. Distribute chunk encoding across workers.
3. Retry failed chunks without restarting everything.
4. Assemble chunks into a coherent output (and ensure correctness at boundaries).
```mermaid
flowchart TD
  IN["Mezzanine"] --> SPLIT["Split into chunks"]
  SPLIT --> W1["Encode chunk worker #1"]
  SPLIT --> W2["Encode chunk worker #2"]
  SPLIT --> W3["Encode chunk worker #3"]
  W1 --> ASM["Assemble encoded chunks"]
  W2 --> ASM
  W3 --> ASM
  ASM --> OUT2["Encoded video output"]
```
🧠 Engineering knowledge: The “tune latency vs throughput” knob might mean:
- Use more parallelism for low-latency studio proxies.
- Batch more work / optimize for efficiency for large streaming ladders.
💭 Assumption / hypothetical (API-like contract):
```json
{
  "mezzanine_uri": "s3://studio-ingest/MOV1234_4K_HDR_ProRes.mov",
  "recipe": {"codec": "AV1", "width": 1920, "height": 1080, "bitrate_kbps": 6000},
  "options": {"latency_mode": "balanced"}
}
```
### Optimus (VES API layer)
In simple terms: **Optimus is the only front door** to VES—callers send one request type in, and they get one response type out, while everything inside VES can change safely behind that contract.
📄 From the source: Optimus is the gateway into VES. Users only interact with VES through Optimus, and a stable API shields them from internal changes.
📄 From the source: Netflix defined an `encodeVideo` endpoint that accepts an `EncodeRequest` and returns an `EncodeResponse` asynchronously via Timestone messages.
**Worked example (API contract as Protobuf, from the source):**
```
message EncodeRequest {
  VideoSource video_source = 1; // source to be encoded
  Recipe recipe = 2;            // codec, resolution, chunking directives, etc.
}
message EncodeResponse {
  OutputVideo output_video = 1; // encoded video
  Error error = 2;              // error (optional)
}
message Recipe {
  Codec codec = 1;
  Resolution resolution = 2;
  ChunkingDirectives chunking_directives = 3;
  ...
}
```
📄 From the source: Cosmos auto-generates an RPC client from the data model; Optimus validates requests and may convert them to an internal model before handing off to Plato.
### Plato (workflow layer, DAG)
In simple terms: **Plato is VES’s state machine**—it turns “encode this asset” into a sequence of steps, with parallel chunk encoding, assembly, validation, and final notification.
📄 From the source: Cosmos supports a forward-chaining rule engine and a DAG paradigm; VES chose DAG because the workflow is linear.
📄 From the source: Plato enables workflow-level parallelism for chunk encoding via a MapReduce mode: Map nodes run per chunk, and a Reduce node runs once all map tasks are done.
```mermaid
flowchart LR
  S["Splitter (Plato node)\ncreates chunk list"] --> E["Encoder (Map)\nencodes each chunk in parallel"]
  E --> A["Assembler (Reduce)\nstitches encoded chunks"]
  A --> V["Validator (Plato node)\ncalls VVS service"]
  V --> N["Notifier (Plato node)\nsignals Optimus completion"]
```
📄 From the source: Netflix’s five nodes are Splitter, Encoder (Map), Assembler (Reduce), Validator, Notifier.
📄 From the source: Lightweight nodes can run in Plato runtime; heavy nodes delegate work to Stratum by posting messages to queues.
### Stratum (serverless functions for media processing)
In simple terms: **Stratum is where the CPU/RAM-heavy work runs**—encoding chunks and assembling outputs using codec-specific tooling packaged as containerized functions.
📄 From the source: Service developers implement Stratum Functions and package media processing tools into Docker images published to Netflix’s internal registry (part of Titus). Titus auto-scales instances based on job queue depth.
```mermaid
flowchart TD
  subgraph PlatoRuntime["Plato runtime"]
    P["Plato nodes\n(Splitter, Validator, Notifier)"]
  end
  subgraph TimestoneQueues["Timestone queues (priority-based)"]
    Qe["EncodeChunk queue"]
    Qa["Assemble queue"]
  end
  subgraph Titus["Titus (container compute)"]
    F1["Stratum Function: AVC encoder"]
    F2["Stratum Function: AV1 encoder"]
    F3["Stratum Function: VP9 encoder"]
    FA["Stratum Function: Assembler"]
  end
  P --> Qe --> F1
  P --> Qe --> F2
  P --> Qe --> F3
  P --> Qa --> FA
```
📄 From the source: Stratum abstracts media access: inputs are presented as locally mounted frames; persisting outputs looks like writing local files; streaming/retry complexity is handled by the platform. Netflix shows an example where the essential code can be as simple as:
```
ffmpeg -i input/source%08d.j2k -vf ... -c:v libx264 ... output/encoding.264
```
### Timestone (priority-based async messaging)
In simple terms: **Timestone is the glue**—it lets Optimus, Plato, and Stratum communicate asynchronously with priority, so the system can scale without tightly coupled synchronous calls.
📄 From the source: The three Cosmos layers communicate asynchronously through Timestone; payloads are Protobuf for efficiency and cross-platform support.
**Diagram (request lifecycle across layers):**
```mermaid
sequenceDiagram
  participant Client as ServiceClient
  participant O as Optimus
  participant Pl as Plato
  participant Tm as Timestone
  participant St as StratumFunction
  Client->>O: encodeVideo(EncodeRequest)
  O->>Pl: validate + translate + start workflow
  Pl->>Tm: enqueue EncodeChunk jobs (priority)
  Tm-->>St: dispatch chunk job
  St-->>Tm: chunk result message
  Pl->>Tm: enqueue Assemble job (priority)
  Tm-->>St: dispatch assemble job
  St-->>Tm: assembled output message
  Pl->>O: Notifier signals completion
  O-->>Client: EncodeResponse (async via messages)
```
### Container shaping (container shapes + routing + bin packing)
In simple terms: **container shaping prevents waste**—it assigns each encoding job a right-sized CPU/RAM “shape” so many jobs can share hosts efficiently.
📄 From the source: Netflix benchmarked CPU and RAM for different encoding recipes and used Cosmos “container shaping”. They define multiple “container shapes” (CPU, RAM, network, disk) and create routing rules based on codec + resolution.
**Worked example (container shape definition, from the source):**
```
group: containerShapeExample1
resources:
  numCpus: 2
  memoryInMB: 4000
  networkInMbp: 750
  diskSizeInMB: 12000
```
📄 From the source: Routing rules map codec+resolution combos to shapes to improve bin packing.
**Worked example (bin packing, from the source’s figure):**
- 📄 From the source: Example host: **16-core EC2** instance.
- 📄 From the source: Packed with **5 encoding containers** of **3 different shapes**.
🧠 Engineering knowledge (what “bin packing” means here): treat each host as a bin with CPU cores and memory capacity; pack differently sized rectangular “containers” so there’s minimal unused space while meeting resource requirements.
### Codecs and codec-specific Stratum Functions
In simple terms: **VES is one service**, but it runs different codec implementations independently so fast-changing codecs don’t destabilize stable ones.
📄 From the source: VES supports multiple codecs (examples: AVC, AV1, VP9) and uses different encoder binaries per codec.
📄 From the source: Netflix notes **AVC is ~20 years old** and stable, while **AV1** evolves rapidly and requires more frequent upgrades.
📄 From the source: Netflix created separate Stratum Functions per codec so each codec path can be released independently without impacting others.
**Table (codec → Stratum function isolation):**
| Codec family | Stratum Function strategy | Why it helps |
|---|---|---|
| AVC (H.264) | Dedicated function + stable encoder binary | Keep stable path stable |
| AV1 | Dedicated function + frequent upgrades/experiments | Ship upgrades without touching other codecs |
| VP9 | Dedicated function | Independent evolution and rollback |
### Continuous release (VES release process)
In simple terms: **small changes ship fast**—with a tight API contract and automated testing/deploy, VES can deploy a feature in minutes instead of weeks.
📄 From the source: VES changes are typically small/cohesive because the service is single-purpose; callers only touch the API, so internals are “implementation details”.
📄 From the source: Cosmos provides a pyramid-based testing framework; the automated release pipeline builds and runs unit/integration/end-to-end tests, then deploys if healthy.
📄 From the source: Typical time from merge to feature landing is **~30 minutes**, compared to **2–4 weeks** on the prior platform.
📄 From the source: In production, metrics/logs drive dashboards and alerting; with “canary” enabled, deviations can trigger automatic rollback.
```mermaid
flowchart LR
  MR["Merge to main"] --> Build["Build + compile"]
  Build --> Tests["Unit + integration + end-to-end tests"]
  Tests --> Deploy["Deploy to production"]
  Deploy --> Obs["Dashboards + alerts\n(metrics, logs, tracing)"]
  Obs --> Canary["Canary checks"]
  Canary -->|healthy| Done["Feature landed (~30 min)"]
  Canary -->|deviation| Rollback["Automatic rollback"]
```
### VVS (Video Validation Service)
In simple terms: VVS is the safety inspector—it verifies the output encode matches what was requested and is codec-conformant.
📄 From the source: VVS takes an encoded video and expectations (recipe attributes + codec spec conformance requirements), analyzes the video, compares, and flags discrepancies.
**Why this matters (engineering knowledge):**
- A non-conformant encode might fail playback on some devices.
- A mismatch (wrong resolution/bitrate/profile) breaks downstream packaging or player assumptions.
- Validation is a reliable way to keep services decoupled: VES can focus on producing, VVS catches violations.
**Example expectations (illustrative):**
| Expectation type | Example |
|---|---|
| Recipe attribute | width = 1920, height = 1080, bitrate ≈ 6000 kbps |
| Codec conformance | correct profile/level, valid headers, no illegal bitstream features |
### VQS (Video Quality Service)
In simple terms: VQS quantifies “how good does this encode look” by comparing encoded output to the mezzanine using VMAF.
📄 From the source: VQS takes mezzanine + encoded video and computes VMAF quality score.
🧠 Engineering knowledge: VMAF is typically used in two modes:
- **Optimization loop** (CAS/LGS): compare trial encodes to pick recipes.
- **Monitoring/analytics** (streaming orchestrator): track quality over time and catch regressions.
**Worked mini-example (quality vs bitrate tradeoff):**
💭 Assumption / hypothetical:
| Candidate | Bitrate | VMAF |
|---|---:|---:|
| A | 6 Mbps | 92 |
| B | 5 Mbps | 90 |
| C | 4 Mbps | 86 |
If the product goal is “VMAF ≥ 90”, LGS might pick B to save bandwidth at similar quality.
### Orchestrators: why Netflix uses two
In simple terms: streaming workflows optimize for scale + long-term quality monitoring, while studio workflows optimize for turnaround time and special studio features.
📄 From the source: Netflix built dedicated orchestrators for streaming and studio so orchestration is customized to each business.
**Comparison (from the source + engineering framing):**
| Dimension | Streaming Workflow Orchestrator | Studio Workflow Orchestrator |
|---|---|---|
| Primary goal | High-quality durable assets at massive watch scale | Fast turnaround for humans waiting on output |
| Services used | VIS, CAS, LGS, VES, VVS, VQS + audio/text + packaging | VIS + VES (core), plus studio-specific features |
| Recipes | Optimized (per title/shot, multiple codec families) | Predefined recipes (speed + consistency) |
| Outputs | CDN-deployed streaming assets | Marketing clips, editorial proxies |
| Extra needs | Analytics/monitoring via data pipeline | Watermarking, timecode/text burn-in |
### Migration: running two pipelines safely
In simple terms: Netflix reduced risk by running the new system alongside the old, migrating functionality, and moving traffic gradually.
📄 From the source: The new pipeline ran alongside Reloaded for a few years, migrated functionality, and shifted traffic “one use case at a time”, with full switchover in Sep 2023.
🧠 Engineering knowledge: A safe migration usually uses:
- **Shadowing** (run both, compare outputs/metrics).
- **Canaries** (small percentage traffic).
- **Use-case-by-use-case** cutovers (smaller blast radius).
- **Operational parity** (alerts, dashboards, rollback plan).
```mermaid
flowchart LR
  subgraph Old["Old pipeline (Reloaded)"]
    R["Reloaded jobs"]
  end
  subgraph New["New pipeline (Cosmos microservices)"]
    C["Cosmos workflows"]
  end
  subgraph Compare["Safety checks"]
    CMP["Compare artifacts + metrics\n(bitstream checks, VMAF trends, latency, failures)"]
  end
  subgraph Cutover["Incremental cutover"]
    U1["Move one use case"]
    U2["Increase traffic share"]
    U3["Full switchover"]
  end
  R --> CMP
  C --> CMP
  CMP --> U1 --> U2 --> U3
```
**Worked migration checklist (illustrative):**
| Phase | What you do | What you watch |
|---|---|---|
| Shadow | Run Cosmos pipeline in parallel (no serving) | Output diffs, VVS failures, VQS quality deltas |
| Canary | Serve a small slice via Cosmos | Error rates, tail latency, rollback safety |
| Use-case shift | Move one workflow type at a time | Business-specific SLAs (streaming vs studio) |
| Cutover | Turn off Reloaded serving | Residual traffic, operational runbooks |
## 6. Scaling & performance math
💭 Assumption / hypothetical: Suppose we have a 60-minute mezzanine and VES uses 4-second chunks.
- Number of chunks: \(60 \times 60 / 4 = 900\)
- If each chunk encode takes ~8 seconds on average (varies heavily by content/codec), then:
  - Serial time: \(900 \times 8 = 7200\) seconds ≈ 2 hours
  - With \(P\) parallel workers, ideal time ≈ \(7200 / P\) seconds (ignoring overheads)
💭 If \(P = 200\) workers, ideal encode time ≈ \(7200 / 200 = 36\) seconds.
🧠 Engineering knowledge: Real systems are limited by:
- **Stragglers** (some chunks are harder).
- **I/O bandwidth** (reading mezzanine, writing outputs).
- **Assembly + validation** overhead.
- **Queueing delays** when capacity is constrained.
- **Codec choices** (AV1 can be much slower than H.264).
🧠 Engineering knowledge: The architectural point is that chunking plus elastic compute makes throughput mostly a “capacity allocation” problem. Cosmos + microservices makes it easier to:
- Scale VES workers up/down without redeploying everything.
- Tune per workflow: studio might allocate more workers for latency; streaming might batch for efficiency.
**Release velocity math (from the source numbers):**
📄 From the source: In Reloaded, it took **2–4 weeks** for changes to reach production due to the release train and testing.
🧠 Engineering knowledge: With microservices, you can often reduce lead time by:
- Deploying one service independently (smaller change surface).
- Testing per-service contracts and workflows rather than the entire monolith.
- Rolling back a single service quickly.
**At 10× / 100× scale (engineering reasoning):**
- 10× more titles or variants stresses VES compute and storage; scaling means adding workers and ensuring DB/queues don’t become bottlenecks.
- 100× spikes (e.g., large catalog backfills) require strong backpressure, admission control, and cost-aware scheduling so interactive/studio workloads aren’t starved.
## 7. Design decisions & alternatives
### Why microservices + orchestrators vs a monolith
📄 From the source: Netflix chose microservices on Cosmos to increase flexibility and feature velocity while keeping stability/scalability.
🧠 Engineering knowledge: Tradeoffs look like this:
| Choice | Pros | Cons | When to choose |
|---|---|---|---|
| Monolith (Reloaded-style) | Simpler deployment surface, fewer network hops | Tight coupling, joint deploys, slower releases, bigger blast radius | Small teams, stable requirements, low scale |
| Microservices + workflows (Cosmos-style) | Independent deployability, clear boundaries, targeted scaling, faster iteration | More ops complexity, distributed tracing needed, contracts must be managed | Many teams, frequent change, many workflows/use cases |
### Why split VES and VQS
📄 From the source: In Reloaded, quality calculation inside the encoder made recomputation difficult without re-encoding. Cosmos splits VES and VQS.
🧠 Engineering knowledge: This is a classic boundary: “produce output” vs “measure output”.
### Alternative: keep one “video pipeline service” but modularize internally
🧠 Engineering knowledge: Another approach is a modular monolith with strict internal APIs and independent deployable components via feature flags.
- Pros: fewer network boundaries, simpler debugging.
- Cons: still tends to accumulate coupling; independent deployability is harder in practice.
Netflix’s source argues they needed stronger decoupling than Reloaded could support.
## 8. Failure scenarios & operations
| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Bad mezzanine metadata | VIS flags issues | Workflow blocked early | Notify upstream, reject or request redelivery | Strong metadata validation + clear feedback |
| VIS regression (false rejects) | Metrics: reject rate spike | Titles delayed | Roll back VIS only | Contract tests, staged rollout |
| CAS DB unavailable | CAS write/read failures | LGS can’t fetch complexity, rework | Retry with backoff, degrade to defaults | HA DB, caching, circuit breakers |
| VES worker crash mid-encode | Missing chunk outputs | Partial encode, delays | Retry failed chunks | Idempotent chunk tasks, checkpointing |
| VES produces wrong parameters | VVS flags discrepancies | Playback risk if unchecked | Block publish, re-encode | Validation gate before packaging |
| VQS quality regression | Monitoring detects VMAF shifts | Silent quality loss | Roll back VQS, compare versions | Canary VQS outputs, golden-set tests |
| Orchestrator overload | Queueing latency increases | End-to-end SLA misses | Scale orchestrator, shed load | Admission control, priority scheduling |
| Studio urgent jobs starved by batch | Studio latency increases | Humans blocked | Priority queues, reservations | Separate pools, deadlines/priors |
| Packaging failure | Packaging service errors | Assets not deliverable | Retry packaging step | Clear artifact contracts, idempotent packaging |
🧠 Engineering knowledge: In workflow systems, **idempotency** is non-negotiable. Retries should not duplicate outputs or corrupt state. This often means using deterministic output paths and “claim/check” semantics for work.
## 9. Critical evaluation
**Strengths (from the source + engineering reasoning):**
- 📄 From the source: Clearer service boundaries reduce coupling and unlock faster feature delivery.
- 📄 From the source: Separate orchestrators let Netflix tune for very different business needs (streaming vs studio).
- 🧠 Engineering knowledge: Validation (VVS) and quality computation (VQS) as separate services reduce risk and enable safer iteration.
**Weaknesses / hidden costs (engineering reasoning):**
- Microservices add operational complexity: distributed debugging, contract/version management, and latency between services.
- If contracts are not carefully versioned, “decoupling” can regress into “distributed coupling”.
- Workflow engines can become bottlenecks if not horizontally scalable (not discussed in this post).
**Potential improvements (hypothetical):**
- 💭 Add explicit “SLO classes” (studio urgent vs streaming batch) with priority scheduling and cost controls.
- 💭 Invest in golden datasets for VES/VQS/VVS regression testing and contract compatibility testing across versions.
## 10. Interview angle (Staff / Principal)
### How to present this design in an interview
Tell it as a migration story:
1. **Problem:** monolith coupling + slow release trains (2–4 weeks) blocked innovation.
2. **Design:** microservices with clear boundaries; workflows orchestrate services for end-to-end correctness.
3. **Correctness:** VIS quality gate, VVS conformance validation, VQS monitoring metrics, plus workflow retries.
4. **Scale:** chunk-based encoding + elastic compute; tune per workflow.
5. **Migration:** parallel run, use-case-by-use-case traffic shift, full cutover.
### Follow-up questions (with model answers)
1) **Where do you draw service boundaries?**
<details><summary>Answer</summary>
Start from responsibilities and rate-of-change. Separate “produce output” (VES) from “measure output” (VQS). Keep chunking/assembly internal to VES as an implementation detail. Use contracts that are stable and versioned.
</details>
2) **How do you ensure retries don’t duplicate work?**
<details><summary>Answer</summary>
Make every step idempotent. Use deterministic artifact keys (asset_id + recipe_id + version). Ensure workers can safely retry by checking existing outputs and using atomic “commit” semantics.
</details>
3) **What are the top bottlenecks at scale?**
<details><summary>Answer</summary>
Compute for encoding (VES), I/O bandwidth for mezzanine reads and encoded writes, and orchestrator/queue capacity. Stragglers and codec complexity also cause tail latency.
</details>
4) **How do you validate correctness end-to-end?**
<details><summary>Answer</summary>
Use layered gates: VIS for input sanity, VVS for output conformance, and VQS for quality monitoring. Add workflow-level invariants (all rungs produced, packaging succeeds). Track artifact lineage.
</details>
5) **Why two orchestrators instead of one?**
<details><summary>Answer</summary>
Because requirements differ: streaming optimizes for long-term quality and analytics across many assets, while studio optimizes for quick turnaround and uses special features like burn-ins/watermarking. Separate orchestration reduces accidental coupling and allows different priority and scaling policies.
</details>
**Common mistakes:**
- Treating microservices as “just split the code” without clear contracts.
- Forgetting validation gates, then shipping non-conformant encodes.
- Underestimating the need for observability (trace IDs across workflow steps).
## 11. Key insights & reusable patterns
- **Split by responsibility, not by implementation detail.** (VES vs VQS is a strong example.)
- **Use workflows to regain “monolith-like” end-to-end behavior** while keeping independent deployability.
- **Validate at boundaries** (input inspection, output conformance, quality monitoring).
- **Migrate safely by parallel run + incremental traffic shift** instead of “big bang”.
## 12. Common misconceptions
- “Microservices automatically make things faster.” They can improve iteration velocity and scaling flexibility, but they add network/ops overhead.
- “Quality metrics belong inside the encoder.” Separating measurement from production can dramatically improve reuse and experimentation.
- “Studio and streaming are the same pipeline.” They share building blocks but have fundamentally different latency/feature needs.
## 13. Revision cheat sheet
- **Reloaded problems:** coupling, monolithic repo boundaries, joint deployment, 2–4 week release trains.
- **Cosmos goal:** workflow-driven microservices for media.
- **Core services:** VIS (inspect), CAS (complexity), LGS (recipes), VES (encode), VVS (validate), VQS (quality).
- **Two orchestrators:** streaming (full pipeline + analytics + packaging + CDN), studio (fast + predefined recipes + watermark/burn-in).
- **Migration:** parallel run for years, cutover Sep 2023.
## 14. Self-test questions
1) Why did Netflix split VES and VQS?
<details><summary>Answer</summary>
Because quality computation (VMAF) is a separate responsibility from encoding; in Reloaded it was embedded, making it hard to recompute quality without re-encoding. Decoupling improves reuse and iteration velocity.
</details>
2) What does CAS do, and why does it store results?
<details><summary>Answer</summary>
CAS analyzes content complexity using trial encodes (VES) and quality evaluation (VQS), then stores results so future ladder generation and experiments can reuse analysis without repeating expensive work.
</details>
3) What problem does VVS solve?
<details><summary>Answer</summary>
It ensures encodes match expectations (recipe attributes) and are codec-conformant, preventing playback failures and contract violations downstream.
</details>
4) Why does the streaming orchestrator call VQS after encoding?
<details><summary>Answer</summary>
To compute quality scores for analytics and monitoring, catching regressions and feeding quality data into Netflix’s data pipeline.
</details>
5) How does chunk-based encoding improve resiliency?
<details><summary>Answer</summary>
Failures can be isolated and retried per chunk instead of restarting the entire encode. Work can be distributed across many workers, reducing latency and improving fault tolerance.
</details>
6) What’s the key operational risk of microservices here?
<details><summary>Answer</summary>
Contract/version drift and distributed debugging complexity. Without strong versioning and observability, services can become tightly coupled in distributed form.
</details>
## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Titles + dates + authors | Part 1 (Jan 10 2024) and Part 2 (Apr 9 2024), both with multiple authors | Header + 📰 Part 1/Part 2 |
| Series statement | Multi-part series about rebuilding video pipeline; Part 2 deep dives VES | Access notes + 📰 Part 1 ending + 📰 Part 2 intro |
| Pipeline since 2007 | Pipeline live since 2007 streaming launch | 📰 plain English (opening) |
| SDR→4K/HDR | Expanded from SDR/SD to 4K/HDR | 📰 plain English bullets + Keywords |
| Linear→chunk-based | Moved to distributed chunk-based encoding for latency/resiliency | 📰 bullets + Prereq “Chunk-based encoding” + Deep dive VES |
| Dedicated instances→compute trough | Used autoscaling microservice trough for elasticity/utilization | 📰 bullets + Keywords |
| Per-title/per-shot | Encoding innovations improved QoE | 📰 bullets + LGS/CAS sections |
| Studio metadata integration | Enabled interactive storytelling and richer experiences | 📰 bullets + Keywords |
| Studio use cases | Expanded to studio/content-development with different requirements | 📰 bullets + Orchestrators section |
| Reloaded intro | Third-generation platform starting 2014; stable/scalable/flexible | 📰 “Reloaded” |
| Reloaded original focus | Single use case: mezzanine→streaming assets | 📰 “Reloaded” |
| Reloaded monolith | One codebase across ET + CIS | 📰 “Reloaded” + Keywords |
| Limitation: coupled functionality | New module + orchestration integration hard; bias to augment | 📰 “Reloaded limitations” |
| Example: VMAF inside encoder | Hard to recalc quality without re-encoding | 📰 limitations + Deep dive boundary split |
| Limitation: unintended reuse | Repo co-location led to tight coupling; joint deploy | 📰 limitations + Deep dive “why decoupling” |
| Limitation: release train | Snapshot every 2 weeks; ~2 week testing; 2–4 weeks lead time | 📰 limitations + Scaling “release velocity math” |
| Reloaded slowed innovation | Feature contributions dropped; ideas abandoned | 📰 limitations |
| Cosmos start | Built in 2018 by CIS + ET | 📰 “Cosmos” |
| Cosmos goal | Keep stability/scalability, increase flexibility/velocity | 📰 “Cosmos” + Problem/Solution sections |
| Cosmos description | Workflow-driven, media-centric microservices; abstractions | 📰 “Cosmos” + Prereq “Workflow orchestration” |
| Service boundaries approach | Identify processing-step boundaries into domains/services | 📰 “Service Boundaries” + Deep dive boundaries |
| Reloaded encoding 5 steps | chunk, encode, VMAF, assemble, aggregate | 📰 “Service Boundaries” list + Deep dive split diagram |
| Split into VES + VQS | Two independent microservices; chunking/assembly abstracted in VES | 📰 “Service Boundaries” + Deep dive |
| VIS definition | Inspects mezzanine, extracts metadata, flags issues | 📰 services list + Deep dive VIS |
| CAS definition | Analyzes complexity; calls VES/VQS; stores results in DB | 📰 services list + Deep dive CAS |
| LGS definition | Generates bitrate ladder; uses CAS DB; decouples optimization from data mgmt | 📰 services list + Deep dive LGS |
| VES definition | Encodes mezzanine using recipe; latency/throughput knobs | 📰 services list + Deep dive VES |
| VVS definition | Validates encodes vs expectations + codec conformance | 📰 services list + Deep dive VVS |
| VQS definition | Computes VMAF from mezzanine + encoded | 📰 services list + Deep dive VQS |
| Two use cases | Streaming vs studio; dedicated orchestrator per use case | 📰 orchestration + Deep dive Orchestrators |
| Streaming orchestration | Uses VIS/LGS/VES/VQS; feeds data pipeline; uses audio/text/packaging; deploy to CDN | 📰 orchestration + Step-by-step + diagrams |
| Studio orchestration | Latency-sensitive; VIS + VES predefined recipes; watermarking, burn-in | 📰 orchestration + Step-by-step + Keywords |
| Production status | Ran alongside Reloaded; shifted traffic; switchover Sep 2023 | 📰 “Where we are now” + Deep dive Migration |
| Ads plan example | Nov 2022 ads plan; new formats/requirements; Cosmos helped iterate quickly | 📰 “Where we are now” |
| Summary/future posts | Next blog deep dive into VES; more services later | 📰 “Where we are now” + Access notes |
| Acknowledgments + footnotes | Thanks CIS/users; CIS formerly MCE; more services exist but omitted | 📰 plain English (mentions) + Keywords |
| Part 2 title/date/authors | “The Making of VES…”, Apr 9 2024, author list | Header + 📰 Part 2 heading |
| Part 2 requirements list | Must support many devices/codecs, chunked encoding for latency, continuous release, cost efficiency | 📰 Part 2 (requirements) |
| Cosmos microservice 3 layers | Optimus (API), Plato (workflow), Stratum (compute) | 📰 Part 2 (3 layers) + Deep dive Optimus/Plato/Stratum |
| Async messaging (Timestone) | Layers communicate via priority-based Timestone; Protobuf payloads | 📰 Part 2 (Timestone/Protobuf) + Deep dive Timestone |
| Service generator | UI scaffolds repos for 3 layers, enables discovery/logging/tracing, sets up release pipelines + dashboards | 📰 Part 2 (service generator) + Keywords |
| Optimus contract | Optimus is gateway, API shields users from internals | 📰 Part 2 (Optimus) + Deep dive Optimus |
| encodeVideo API | encodeVideo endpoint, EncodeRequest/EncodeResponse, async via Timestone | 📰 Part 2 (Optimus) + Deep dive Optimus + Keywords |
| Protobuf schema snippet | EncodeRequest/EncodeResponse/Recipe fields including chunking directives | Deep dive Optimus (Protobuf worked example) |
| Plato paradigms | Plato supports rule engine + DAG; VES chose DAG for linear workflow | 📰 Part 2 (Plato) + Deep dive Plato |
| DAG basics | Nodes are stages, edges are dependencies | 📰 Part 2 (Plato) + Deep dive Plato diagram |
| MapReduce in DAG | Map nodes parallel per chunk, Reduce triggers after all maps | 📰 Part 2 (MapReduce) + Deep dive Plato diagram |
| VES workflow nodes (5) | Splitter, Encoder (Map), Assembler (Reduce), Validator, Notifier | 📰 Part 2 (five nodes) + Deep dive Plato diagram + Keywords |
| Workflow figure | Post shows the five-node graph | Deep dive Plato (recreated DAG diagram) |
| Delegation to Stratum | Heavy work delegated to Stratum via message queues | 📰 Part 2 (Plato/Stratum boundary) + Deep dive Stratum |
| Validator calls VVS | Validator node calls Video Validation Service | 📰 Part 2 (Plato) + Deep dive Plato diagram |
| Stratum functions + Docker | Developers write Stratum Functions, package in Docker images, publish to internal registry (Titus) | 📰 Part 2 (Stratum) + Deep dive Stratum |
| Autoscaling by queue depth | Titus scales instances based on depths of job queues | 📰 Part 2 (Stratum) + Deep dive Stratum diagram |
| Codec support | VES supports AVC/AV1/VP9, different encoder binaries per codec | 📰 Part 2 (Stratum, codecs) + Deep dive Codecs table |
| AVC vs AV1 cadence | AVC ~20 years old and stable; AV1 actively improved with frequent upgrades | 📰 Part 2 (AVC/AV1) + Deep dive Codecs |
| Per-codec Stratum Functions | Separate functions per codec to release independently | 📰 Part 2 (codec functions) + Deep dive Codecs |
| Media access abstractions | Inputs mounted as local frames, outputs written as local files; retries/streaming abstracted | 📰 Part 2 (Stratum abstractions) + Deep dive Stratum |
| ffmpeg example | Post shows simple `ffmpeg` command as essence of encoding function | Deep dive Stratum (ffmpeg worked example) |
| Benchmarking CPU/RAM | Benchmarked resource patterns for recipes to size containers | 📰 Part 2 (benchmarking) + Deep dive Container shaping |
| Container shaping | Defined container shapes and routed jobs by codec+resolution | 📰 Part 2 (container shaping) + Deep dive Container shaping |
| Container shape definition snippet | Post shows CPU/RAM/network/disk shape config | Deep dive Container shaping (worked example) |
| Bin packing figure | 16-core EC2 packed with 5 containers of 3 shapes | 📰 Part 2 (bin packing) + Deep dive Container shaping (worked example) |
| Continuous release motivation | Value comes from iteration (new needs, performance, resilience) | 📰 Part 2 (Continuous Release intro) |
| Small cohesive changes | Single-function service makes changes easier to review; API limits test surface | 📰 Part 2 (Continuous Release) + Deep dive Continuous release |
| Testing pyramid | Cosmos provides pyramid-based testing guidance | 📰 Part 2 (Continuous Release) + Keywords |
| Automated pipeline | Build + run tests + deploy automatically after merge | 📰 Part 2 (Continuous Release) + Deep dive Continuous release diagram |
| ~30 minute deploy time | Typical merge→landing around 30 minutes vs 2–4 weeks before | 📰 Part 2 (Continuous Release) + Deep dive Continuous release |
| Monitoring + rollback | Metrics/logs collected, deviations alert; canary can auto-rollback | 📰 Part 2 (Continuous Release) + Deep dive Continuous release |
| Release pipeline screenshot | Post shows a release pipeline run screenshot | Deep dive Continuous release (recreated pipeline diagram) |
| Learning: service scope | Iteration 1 per codec too much overhead, watermarking repetition example; iteration 2 consolidated service + per-codec functions; option to split later | 📰 Part 2 (Learnings: scope) |
| Learning: data modeling | Over-separation caused many models + converters; bit-depth example; created shared common video-domain model library (frame rate, scan type, color space, etc.) | 📰 Part 2 (Learnings: data modeling) |
| Learning: API evolution | APIs should evolve when inadequate; easier internally because VES users are ET teams who can coordinate | 📰 Part 2 (Learnings: API changes) |
## References
- [Rebuilding Netflix Video Processing Pipeline with Microservices](https://netflixtechblog.com/rebuilding-netflix-video-processing-pipeline-with-microservices-4e5e6310e359)
- [The Making of VES: the Cosmos Microservice for Netflix Video Encoding](https://netflixtechblog.com/the-making-of-ves-the-cosmos-microservice-for-netflix-video-encoding-946b9b3cd300)
- 🧠 Engineering knowledge (background): VMAF project home: `https://github.com/Netflix/vmaf`
