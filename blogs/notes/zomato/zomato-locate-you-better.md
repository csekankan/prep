# Zomato “Locate You Better” (POIs + Footprints) — Explained

> **Source:** [To help us locate you better](https://www.zomato.com/blog/to-help-us-locate-you-better/) · Zomato Development Team · May 10, 2018  
> **Related sources used:**  
> - Token rarity / TF‑IDF intuition: [TF‑IDF (Wikipedia)](https://en.wikipedia.org/wiki/Tf%E2%80%93idf)  
> - Density clustering: [DBSCAN original paper (Ester et al., 1996)](https://cdn.aaai.org/KDD/1996/KDD96-037.pdf)  
> - Polygon/geometry interchange: [RFC 7946 — The GeoJSON Format](https://www.rfc-editor.org/info/rfc7946/)  
> - “Concave hull” style boundaries: [On the Shape of a Set of Points in the Plane (Edelsbrunner et al., 1983)](https://www.cs.jhu.edu/~misha/Fall13b/Papers/Edelsbrunner93.pdf)  
> **Access notes:** Fully accessible via the source URL above.  
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## TL;DR (5 bullets max)

- **📄 Zomato built a POI (Point of Interest) system from delivery addresses:** they mine *address text tokens* + *GPS points* to discover dense clusters that correspond to campuses/colonies/buildings.
- **📄 Key trick: “token rarity” + spatial clustering:** they compute a TF‑IDF‑like rarity for words in addresses, then run a density-based clustering algorithm over GPS points for addresses containing those rare tokens.
- **📄 They convert clusters into footprints (polygons) and store them as GeoJSON:** POIs are moderated by humans before going live.
- **📄 Product outcome:** better “pin accuracy,” building footprints in the app, dynamic address forms, and a feedback loop via customer edits.
- **🧠 Reusable pattern:** **weak signals → candidate discovery → human-in-the-loop moderation → serve + measure → feedback** is how you ship geo features safely.

## 1. Prerequisites — concepts you need first

- **GPS noise**
  - **📄 From the source:** the GPS accuracy radius is often **60–150m**, and sometimes users are **2–3 km away** from their real location.
  - **🧠 Engineering knowledge:** GPS error comes from multipath (urban canyons), poor sky view, device quality, and OS-level location fusion (Wi‑Fi/cell).

- **POI (Point of Interest)**
  - **📄 From the source:** “POIs… help a user specify a location within a large campus/colony or city.”
  - **🧠 Engineering knowledge:** A POI can be a named area (“Cyber Hub”), a building (“Tower B”), or even a floor/wing. In mapping systems, POIs often have:
    - a geometry (point/polygon),
    - a canonical name + aliases,
    - and a containment relationship (building ⊂ campus ⊂ locality).

- **Tokenization + rarity scoring**
  - **📄 From the source:** they “tokenize” delivery address text and compute token “rarity score” similar to TF‑IDF.
  - **🧠 Engineering knowledge:** TF‑IDF gives higher weight to terms that are frequent in one document but rare across the corpus.

- **Density-based clustering (DBSCAN)**
  - **📄 From DBSCAN paper:** DBSCAN defines clusters as dense regions separated by sparse regions, controlled by `Eps` (radius) and `MinPts` (minimum neighbors).
  - **🧠 Engineering knowledge:** DBSCAN is widely used for geo because it finds **arbitrary shapes** and labels sparse points as noise—useful for GPS scatter.

- **GeoJSON**
  - **📄 From RFC 7946:** GeoJSON encodes geometries (Point/Polygon/etc.) and features (geometry + properties) using WGS84 lon/lat coordinates.

## 2. The problem

- **📄 From the source: user experience**
  - Delivery depends on accurate location; but asking users to pin precisely is hard, and GPS is noisy.
  - Zomato wants to “simplify the job of finding your location as well as specifying it accurately.”

- **📄 From the source: why “just GPS” fails**
  - Large residential/commercial campuses can be bigger than GPS error radius.
  - Users may be far from their actual spot (2–3 km), so naïve reverse-geocoding or nearest-road logic fails.

- **🧠 Engineering knowledge: the hard part**
  - You need to map *messy human descriptions* (“near gate 2, tower B”) to *machine-usable geometry* (a polygon + entrypoints), at scale, with low false positives.

## 3. The solution at a glance

**📄 From the source:** Zomato uses delivery address text + collected geo points to discover POIs:
- identify important tokens (rarity),
- cluster geo points for those tokens,
- fit “smoothing models” around clusters to generate POI geometries,
- route candidates through moderation,
- serve POIs back to the product and refine via feedback.

```mermaid
flowchart TD
  A["Delivery addresses<br/>(free text + lat/lon)"] --> N["Normalize + tokenize"]
  N --> R["Token rarity scoring<br/>(TF‑IDF-like)"]
  R --> K["Pick top rare tokens"]
  K --> C["Geo clustering per token<br/>(density-based)"]
  C --> G["Generate geometry<br/>(#quot;smoothing models#quot;)"]
  G --> Q["Moderation queue<br/>(human review)"]
  Q -->|approve| P["POI store<br/>(GeoJSON + metadata)"]
  Q -->|reject| X["Discard / revisit"]
  P --> S["Serving layer<br/>(POI search + match)"]
  S --> UI["App UI<br/>(footprints + better forms)"]
  UI --> F["Feedback signals<br/>(pin edits, corrections)"]
  F --> A
```

## 4. How it works — step by step

### Running example: “Hiranandani Gardens” campus + a noisy pin

- **💭 Assumption / hypothetical:** A user is in a large campus called “Hiranandani Gardens,” inside “Tower B,” but their phone reports a pin 180m away near the campus edge.
- **📄 From the source:** Zomato’s UI can show “building footprints” and better address forms after POIs are discovered.

### Step-by-step: building a POI footprint from addresses

1. **Collect address + geo pairs**
   - **📄 From the source:** they learn from historical delivery addresses and the associated geolocations.
   - **🧠 Engineering knowledge:** Each record looks like:
     - free text: `"Tower B, Hiranandani Gardens, Powai"`
     - geo: `(lat, lon)` + accuracy radius

2. **Normalize + tokenize address text**
   - **📄 From the source:** tokenize address text.
   - **🧠 Engineering knowledge (typical):** normalize case, strip punctuation, map common abbreviations (`"Rd"→"Road"`), handle multilingual spellings, and remove stopwords.

3. **Compute token rarity (“TF‑IDF‑like”)**
   - **📄 From the source:** “calculate a rarity score… similar to TF‑IDF.”
   - **🧠 Engineering knowledge:** a common IDF-style rarity is:
     \[
     \text{idf}(t)=\log\left(\frac{N}{df(t)}\right)
     \]
     where \(N\) is number of addresses and \(df(t)\) is how many addresses contain token \(t\).

4. **Select candidate tokens**
   - **📄 From the source:** they select a subset of important terms to search for POIs.
   - **🧠 Engineering knowledge:** choose tokens that are:
     - rare enough to be discriminative (“hiranandani” vs “road”),
     - frequent enough to have enough points for clustering.

5. **Cluster geo points for addresses containing each token**
   - **📄 From the source:** “we use a spatial density clustering algorithm to group terms based on their location coordinates.”
   - **🧠 Engineering knowledge:** DBSCAN-style clustering is a natural match:
     - inputs: lat/lon points for all addresses containing token \(t\)
     - output: clusters (candidate POIs) + noise points (outliers)

6. **Generate POI geometry (“smoothing models”)**
   - **📄 From the source:** “we fit smoothing models around each cluster… to create POI geometries.”
   - **🧠 Engineering knowledge (one plausible approach, not claimed by Zomato):**
     - build a concave hull / α-shape from cluster points,
     - optionally buffer and simplify to get a stable footprint polygon,
     - compute centroid, bounding box, and confidence score.
   - **💭 Assumption / hypothetical:** Zomato might use α-shapes (Edelsbrunner et al.) or similar concave-hull methods, but the post doesn’t specify the algorithm.

7. **Moderation**
   - **📄 From the source:** candidate POIs go into a moderation queue; moderators tag them using satellite view before finalizing.
   - **🧠 Engineering knowledge:** this step is crucial because automated clustering can accidentally “discover” bogus POIs (e.g., common words + dense city center).

8. **Store as GeoJSON + serve**
   - **📄 From the source:** POIs are stored as GeoJSONs.
   - **📄 From RFC 7946:** a `Feature` has `geometry` + `properties`.

### Sequence diagram: how a POI helps at checkout time

```mermaid
sequenceDiagram
  autonumber
  participant App as Client app
  participant L as Location service
  participant POI as POI store (GeoJSON)
  participant Mod as Moderation/feedback

  App->>L: Get current GPS fix (lat/lon + accuracy)
  App->>L: User types address tokens
  L->>POI: Search/match POIs by token + geo proximity
  POI-->>L: Best-matching POI + footprint
  L-->>App: Render footprint + dynamic address form
  App->>App: User confirms / corrects pin
  App->>Mod: Send correction feedback
```

## 5. Deep dive — internals

### 5.1 Token rarity with a small worked example

**💭 Hypothetical corpus:** 1,000,000 delivery addresses in a city.

| Token | df(token) | IDF-ish rarity \( \log(N/df) \) | Interpretation |
|---|---:|---:|---|
| `road` | 600,000 | \(\log(1.67)\approx0.51\) | too common |
| `tower` | 120,000 | \(\log(8.33)\approx2.12\) | still common |
| `hiranandani` | 8,000 | \(\log(125)\approx4.83\) | good discriminator |
| `gardens` | 15,000 | \(\log(66.7)\approx4.20\) | useful |

**🧠 Why this works:** POI names are often *semi-unique strings* in a locality; rarity scoring lets you prioritize those over generic address words.

### 5.2 Density clustering for geo points (DBSCAN intuition)

**📄 From DBSCAN:** points are “core” if they have at least `MinPts` neighbors within radius `Eps`; clusters are connected sets of core points plus reachable border points.

**🧠 How to set parameters (practical)**

- `Eps` relates to expected GPS scatter + campus size.
  - **💭 Assumption / hypothetical:** 50–150m is common scatter, so `Eps` might be 80–150m for “building-scale,” larger for “campus-scale.”
- `MinPts` relates to sample size (addresses per POI).
  - Too low ⇒ too many bogus clusters.
  - Too high ⇒ you miss real but small POIs.

### 5.3 From clusters to polygons (“footprints”)

- **📄 From the source:** they fit “smoothing models” to generate geometries.
- **🧠 Engineering knowledge: common approaches**
  - **Convex hull:** simplest, but overestimates irregular campuses.
  - **α-shape / concave hull:** captures concavities; needs an α/radius parameter.
  - **Kernel density estimation (KDE) contour:** good with lots of points; heavier compute.
  - **Grid/tiles + morphological closing:** robust, production-friendly.

**💭 Hypothetical GeoJSON**

```json
{
  "type": "Feature",
  "geometry": {
    "type": "Polygon",
    "coordinates": [[[72.91, 19.12], [72.92, 19.12], [72.92, 19.13], [72.91, 19.13], [72.91, 19.12]]]
  },
  "properties": {
    "poi_id": "poi_123",
    "name": "Hiranandani Gardens",
    "aliases": ["Hiranandani", "H Gardens"],
    "confidence": 0.93
  }
}
```

### 5.4 Human-in-the-loop moderation (why it matters)

- **📄 From the source:** moderators validate POIs with satellite view and accept/reject.

**🧠 Engineering knowledge: what moderators actually protect you from**

- “Central business district” false POIs where many unrelated addresses coincide.
- Tokens that mean different things in different places (name collisions).
- Outlier points caused by wrong GPS, wrong saved address, or fraudulent/incorrect user input.

### 5.5 Feedback loop signals

- **📄 From the source:** “we track and incorporate location correction feedback given by the customers.”
  - Example signals (implied):
    - user drags pin away from suggested POI
    - delivery partner reports mismatch
    - delivery failures / increased ETA for POI

## 6. Scaling & performance math

**💭 Assumptions (hypothetical)**

- 50 million address records across India.
- Average 8 tokens per address ⇒ 400 million token occurrences.
- We only consider “candidate POI tokens” among the top 100k rare-but-frequent tokens per region.

### 6.1 Token stats computation

Compute \(df(t)\) for all tokens:
- One pass over the dataset with a hashmap / count-min sketch style aggregation.
- **🧠 Engineering knowledge:** This is a classic batch job (Spark/MapReduce) per city/region.

### 6.2 Clustering cost

For one token with \(n\) geo points:
- DBSCAN with a spatial index is roughly \(O(n \log n)\) in practice.

If you run clustering for many tokens, you must:
- cap \(n\) (sample points),
- or prioritize tokens by expected POI yield,
- and parallelize across tokens/cities.

### 6.3 Serving cost

At checkout time, matching needs to be fast:
- **🧠 Engineering knowledge:** typical approaches:
  - spatial index over POI polygons (R-tree / S2),
  - precomputed “POI tile → candidate POIs” map,
  - fast point-in-polygon checks for a small candidate set.

## 7. Design decisions & alternatives

| Approach | Pros | Cons |
|---|---|---|
| Pure GPS pinning | simple | noisy; high friction |
| Manual POI database | accurate where available | expensive; doesn’t scale |
| Token rarity + geo clustering + moderation (Zomato) | scalable + controlled quality | needs moderation ops + careful tuning |
| Use external maps POI providers | quick bootstrap | coverage/latency/cost/vendor lock-in |
| On-device localization using Wi‑Fi/BLE | very accurate indoors | infrastructure-heavy |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Wrong POI footprint | high correction rate; DSAT; delivery issues | misroutes delivery | rollback POI; re-moderate | stricter moderation + confidence gating |
| Token collision (same POI name in two cities) | geo mismatch alerts | wrong suggestions | city-scoped indexing | add locality constraints |
| GPS spoof/outliers | anomaly detection on jump distances | false clusters | filter outliers | robust clustering + noise handling |
| Overfitting to historic addresses | offline/online mismatch | misses new POIs | periodic refresh | streaming updates + active learning |
| Moderation backlog | queue depth | stale POIs | auto-throttle candidate gen | prioritize by traffic |

## 9. Critical evaluation

- **Strength:** The solution is pragmatic: use weak signals + clustering + human review to avoid shipping bad geometry.
- **Hidden complexity:** Address normalization (multilingual, abbreviations) and tokenization quality can dominate results, but is not discussed.
- **Open question:** How they choose clustering parameters and evaluate POI precision/recall isn’t specified; in production you need city-specific tuning and hard safety thresholds.

## 10. Interview angle (Staff / Principal)

### How to present this design

- Start from the constraint: “GPS is noisy and user pinning is high friction.”
- Explain the insight: “address text contains POI hints; aggregate across many deliveries.”
- Emphasize safety: “moderation gate + feedback loop.”

### Follow-up questions with model answers

- **Q: Why use DBSCAN-like clustering instead of k-means?**  
  **A:** Geo clusters can be non-spherical and have noise/outliers; DBSCAN handles arbitrary shapes and labels noise explicitly.

- **Q: How do you avoid garbage POIs from common tokens?**  
  **A:** Token rarity + minimum support + per-city constraints + human moderation + confidence-based serving.

- **Q: How do you serve polygon footprints quickly on mobile?**  
  **A:** Pre-index POIs by tiles, fetch only nearby footprints, and keep geometry simplified (few vertices).

### Common mistakes

- Skipping human review and shipping incorrect footprints (trust collapse).
- Ignoring multilingual normalization → token rarity becomes meaningless.
- Using one set of clustering parameters for all cities and POI scales.

## 11. Key insights & reusable patterns

- **Token rarity is a cheap but powerful filter** for discovering POI names.
- **Density clustering is robust** to GPS noise and arbitrary campus shapes.
- **Human-in-the-loop moderation is a feature, not a crutch** for safety-critical geo data.
- **Feedback loops (pin edits) are your ground truth stream** for continuous improvement.

## 12. Common misconceptions

- **“More POIs is always better.”**  
  Too many low-confidence POIs harm UX; precision usually matters more than recall initially.

- **“If the pin is wrong, the user should fix it.”**  
  Users will churn; the system must proactively reduce friction.

## 13. Revision cheat sheet

- **Signals:** address tokens + GPS points (noisy)
- **Discovery:** TF‑IDF-like rarity → pick discriminative tokens
- **Geo step:** density-based clustering per token
- **Geometry:** “smoothing models” → footprints stored as GeoJSON
- **Safety:** moderation queue + feedback incorporation

## 14. Self-test questions

<details><summary>Answer</summary>
Why does TF‑IDF-like rarity help discover POIs from addresses?

POI names are relatively rare tokens; rarity scoring deprioritizes generic address words (“road”, “near”) and highlights discriminative names (“hiranandani”).
</details>

<details><summary>Answer</summary>
Why are density-based clustering methods a good fit for GPS points?

They can discover clusters of arbitrary shape and explicitly treat sparse outliers as noise, which matches noisy geo measurements.
</details>

<details><summary>Answer</summary>
What’s the purpose of a moderation queue in this pipeline?

To prevent automatically-generated POIs/footprints from shipping incorrect geometry; humans can validate against satellite imagery and local knowledge.
</details>

## References

- Zomato Engineering Blog: [To help us locate you better](https://www.zomato.com/blog/to-help-us-locate-you-better/)  
- Ester et al. (1996): [DBSCAN original paper](https://cdn.aaai.org/KDD/1996/KDD96-037.pdf)  
- IETF (2016): [RFC 7946 — The GeoJSON Format](https://www.rfc-editor.org/info/rfc7946/)  
- Edelsbrunner et al. (1983): [On the Shape of a Set of Points in the Plane](https://www.cs.jhu.edu/~misha/Fall13b/Papers/Edelsbrunner93.pdf)  
- Wikipedia: [TF‑IDF](https://en.wikipedia.org/wiki/Tf%E2%80%93idf)

