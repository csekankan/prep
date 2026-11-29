# Scaling Git’s garbage collection — Explained

> **Concept:** 11-developer-productivity
> **Source:** [Scaling Git’s garbage collection](https://github.blog/engineering/architecture-optimization/scaling-gits-garbage-collection/) · GitHub · September 13, 2022
> **Related sources used:** none
> **Access notes:** Used the offline saved source at `sources/cache/github-git-garbage-collection.md` (no web fetching). Images weren’t captured, so diagrams below are recreated from the text. Outbound “here” links in the article were not accessed.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: GitHub stores **18.6 petabytes** of Git data. Most of it is “real” repo content, but some is “junk” that’s no longer referenced by any branch or tag (for example, commits you force-pushed over, or deleted branches).

📄 From the source: Usually, Git doesn’t delete that unreachable data. But sometimes it must be deleted permanently (for example, to remove secrets from history). That permanent deletion process (garbage collection + pruning) has historically caused problems at GitHub, especially for **busy repositories** and repositories with **huge object counts**.

📄 From the source: This post explains:
- What “reachable” vs “unreachable” means in Git’s object graph.
- Why deleting unreachable objects is **racy** (a concurrency race between gc/prune and pushes).
- Why Git historically kept “recent” unreachable objects as **loose objects** (one file per object) and why that doesn’t scale.
- A re-architecture: **cruft packs** (a pack of unreachable objects + per-object mtime sidecar) contributed upstream and released in **Git v2.37.0**.
- How GitHub uses cruft packs in production, with large measured wins.
- A second layer for safety: **limbo repositories**, which make the remaining race recoverable automatically.

### Reachable vs unreachable (why we care)

📄 From the source: A Git object is **reachable** if there exists at least one branch or tag such that, by walking history from that ref tip, you can reach that object. The walk goes:
- commit → parent commits
- commit → root tree
- tree → subtrees and blobs

📄 From the source: If *no* branch or tag can reach an object, it is **unreachable**.

Diagram recreated from the description (blue = reachable, red = unreachable):

```mermaid
flowchart LR
  %% Reachable chain
  R1((C1)) --> R2((C2)) --> R3((C3)) --> R4((C4))
  Bmain[main] --- R4
  Trel[v1.0 tag] --- R2

  %% Unreachable cluster that points into reachable history
  U1((U1)) --> R2
  U2((U2)) --> U1
  Btmp[tmp-branch deleted] -.-> U2

  %% Totally disconnected unreachable cluster
  U3((U3))
  U4((U4)) --> U3
```

📄 From the source: Even if an unreachable commit has a reachable parent (a red → blue arrow), it’s still unreachable because **no ref points to it**.

### What `git gc --prune=<date>` does (and why `--prune` exists)

📄 From the source: A pruning gc permanently deletes unreachable objects. Conceptually, that “should” be:
1. Repack without the object (and recompute deltas that depend on it).
2. Remove loose copies.
3. Update indexes that depend on the old packs (e.g., `multi-pack-index`, `commit-graph`).

📄 From the source: But there’s a race. A push can make a previously unreachable object reachable *while* gc is deciding to delete it. Git’s mitigation is **not** a perfect lock; instead Git uses time-based expiration:
- only prune unreachable objects whose **last-write time** is older than the `--prune` cutoff.
- keep recent unreachable objects around longer because they’re more likely to become reachable again.

### The race (object deletion “raciness”)

📄 From the source: The core culprit is a mismatch in time between:
- when the server **advertises** what objects it has, and
- when the server processes what the client sends based on that advertisement.

📄 From the source: Suppose gc decides object `C` is unreachable and will delete it. Before deletion completes, a push creates a new branch pointing at `C`, so `C` becomes reachable and gets advertised. Another push sees that advertisement and is allowed to send objects that depend on `C` without sending `C` itself. If gc then deletes `C`, the repository becomes corrupt: it’s no longer closed over reachability, and delta bases can go missing.

Recreated timeline of the race:

```mermaid
sequenceDiagram
  participant GC as gc/prune
  participant S as Git server
  participant P1 as pusher A
  participant P2 as pusher B

  GC->>S: Decide unreachable object C will be pruned
  P1->>S: Update ref to point at C (C becomes reachable)
  S->>P2: Advertise refs including C
  P2->>S: Push objects that depend on C (omits C)
  GC->>S: Delete object C
  S-->>S: Repo corrupt, missing C as dependency
```

📄 From the source: Git’s time-based grace period reduces how often this happens in practice, but does not mathematically eliminate it.

### Why “keep recent unreachable as loose objects” doesn’t scale

📄 From the source: Git historically needs an age for each unreachable object to decide whether it’s safe to prune. For *recent* unreachable objects, Git stores them as **loose objects** under `.git/objects/` so it can use the file’s `stat()` modification time (`mtime`) as “last written.”

📄 From the source: This leads to big problems if a repository has many recently-written unreachable objects:
- **Space inefficiency**: unreachable objects can’t share deltas/dedup like in packfiles.
- **File explosion**: too many files (especially in one directory) can cause major performance issues and can even exhaust inodes.
- **Slow scans**: commands that scan loose objects (e.g. repack variants) get slower with more files.

📄 From the source: “Just put all unreachable objects into one pack” also fails because all objects in a pack share the same pack file `mtime`. Git “freshens” packed objects by simply updating the pack’s `mtime`, so rewriting one object would update the timestamp for **every** object in that pack, making expiration nearly impossible.

### Cruft packs: pack unreachable objects + keep per-object mtimes

📄 From the source: GitHub implemented **cruft packs**: a normal pack containing only unreachable objects, plus a sidecar file that stores each object’s individual `mtime`.

Recreated file layout (pack + index + mtimes):

```mermaid
flowchart LR
  subgraph CP["Cruft pack (unreachable objects)"]
    P["pack-cruft.pack\n(unreachable objects)"]
    I["pack-cruft.idx\n(pack index)"]
    M["pack-cruft.mtimes\n(per-object mtimes)"]
    I --- P
    M --- P
  end
```

📄 From the source: The `.mtimes` file is an array of **4-byte unsigned integers**, one per object in the associated pack, each storing the object’s `mtime` as a Unix-epoch timestamp (seconds since epoch).

📄 From the source: To get the `mtime` of one object in the cruft pack:
1. Binary search the pack’s index (`*.idx`) to find the object’s **lexicographic** position in the pack.
2. Use that position as an offset into the `.mtimes` array and read the 4-byte timestamp.

📄 From the source: Updating an object’s `mtime` (“freshening”) can’t be done in-place portably, so Git writes a loose copy of that object, which is acceptable in practice because “freshening all objects” is unlikely.

### How Git generates cruft packs (without and with expiration)

📄 From the source: Running `git gc` doesn’t always delete unreachable objects. For example:
- `git gc --prune=never` repacks reachable objects and moves unreachable objects into a cruft pack (no deletions).
- `git gc --prune=1.day.ago` repacks reachable objects, deletes unreachable objects older than 1 day, and puts the remaining unreachable objects into a cruft pack.

📄 From the source: Git also tries to preserve “unreachable clusters” intact: it prefers to expire **all or none** of a connected unreachable cluster, avoiding leaving behind partial graphs that would break closure if the cluster became reachable again.

#### Without expiration (`--prune=never`)

📄 From the source: High-level steps:
1. Walk from all branches/tags and build a pack of **reachable** objects.
2. Enumerate objects in existing packs and include any object not in the reachable pack into the **cruft** set.
3. Delete old packs.

📄 From the source: Git avoids building a giant in-memory set of all object IDs. Example: `linux.git` has nearly **9 million objects**; storing IDs at 20 bytes each would take about **180 MB** just for raw IDs (and more overhead in a real set).

📄 From the source: Instead, Git iterates objects in existing packs and checks whether each appears in the new reachable pack. Objects not found are marked unreachable and written to the cruft pack.

📄 From the source: While doing this, Git records `mtime` for each object depending on where it was found:
- if in a pack, it inherits the pack file’s `mtime`
- if loose, it uses the loose file’s `mtime`
- if already in a cruft pack, it reads from that cruft pack’s `.mtimes`
- if seen multiple times (e.g., freshened + also in a cruft pack), keep the most recent `mtime`

#### With expiration (`--prune=<date>`)

📄 From the source: With pruning, Git must keep recent objects even if some connected objects are old, to preserve closure around the recent ones.

📄 From the source: Algorithm sketch:
1. Build the candidate list of unreachable (“cruft”) objects like above.
2. Perform a reachability traversal over the unreachable graph, starting from candidate unreachable objects whose `mtime` is **too recent** to prune. Mark those as “rescued” and rescue everything reachable from them (even if older).
3. Write rescued objects to the cruft pack; prune the rest.

Recreated “rescue” intuition with an expiration cutoff \(d\):

```mermaid
flowchart TD
  subgraph Unreach["Unreachable subgraph"]
    A["Entry A\nmtime d+5 (too new)\nRESCUE"] --> B["Older reachable from A\nmtime d-2\nrescued"]
    A --> C["Older reachable from A\nmtime d-20\nrescued"]
    X["Entry X\nmtime d-10 (old enough)\nPRUNE"] --> Y["Reachable from X\n(implicitly pruned)"]
  end
```

📄 From the source: This can result in partially-rescued clusters, but the goal is: keep enough objects so the rescued objects remain closed over reachability if they later become reachable.

### Shipping and production results at GitHub

📄 From the source: GitHub upstreamed the cruft pack patches; they shipped in **Git v2.37.0**.

📄 From the source: GitHub enabled cruft packs across all repositories (including GitHub Enterprise 3.3+). The first cruft pack generation can be slow because reachable/unreachable objects now live in separate packs and **deltas cannot cross pack boundaries**, which can force expensive delta recomputation. For a small handful of extremely large repos, GitHub generated first cruft packs outside normal maintenance jobs to avoid timeouts.

📄 From the source: During testing, GitHub saw dramatic size drops for some repos. The most extreme example went from **186 GB down to 2 GB**.

📄 From the source: For `github/github`, GitHub’s main codebase:
- size went from ~**57 GB** to **27 GB**
- object count across replicas went from nearly **60 million objects** to **11.8 million**
- each object costs about **150 bytes of memory during repacking**, saving about **7 GB of RAM** per maintenance run

### Limbo repositories: making the remaining race recoverable

📄 From the source: Even with improved gc, the inherent raciness still exists. GitHub’s strategy: **recover automatically** rather than fully prevent it.

📄 From the source: When doing a pruning gc at GitHub, they create a separate “limbo” repository that stores any objects that were expired from the main repository. Then:
1. Generate a cruft pack of **recent unreachable** objects in the main repo.
2. Generate a second cruft pack of **expired unreachable** objects in the limbo repo.
3. Run `git fsck` on the main repo to detect missing objects/corruption.
4. If missing objects are found, copy them from limbo back into the main repo.

📄 From the source: The limbo pack generation is “the same cruft process” with two caveats:
- expiration cutoff is “never” (keep what was expired)
- treat the original cruft pack as “reachable” so you ignore the recent unreachable objects already kept in the main repo

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Reachable object | A Git object that is reachable by walking from at least one branch/tag tip through commits→parents and commits→trees→blobs. |
| Unreachable object | A Git object not reachable from any branch/tag (e.g., from deleted branches or rewritten history). |
| Object graph | The directed graph of Git objects and references between them (commit parent links, commit→tree links, tree→blob links). |
| Commit | A Git object that records a snapshot root tree plus metadata and parent commit pointers. |
| Tree | A Git object representing a directory listing (names to blobs/subtrees). |
| Blob | A Git object holding file contents. |
| Ref | A pointer name (branch or tag) to a specific commit. |
| Branch | A movable ref (typically updated by new commits or pushes). |
| Tag | A ref (often immutable) used to mark releases. |
| Tip | The commit a ref points to (the head of a branch/tag). |
| Garbage collection (`git gc`) | Git’s maintenance task that repacks objects and optionally prunes unreachable ones. |
| Prune / pruning | Permanently deleting unreachable objects older than a cutoff time. |
| `--prune=<date>` | A `git gc` option that sets the time cutoff; only unreachable objects older than this are removed. |
| Object deletion raciness | The race where gc decides an object is unreachable, but a concurrent push makes it reachable before it’s deleted, causing corruption if deleted. |
| Object advertisement | The protocol step where a Git server tells a client what objects/refs exist, influencing what the client sends. |
| Repository corruption (here) | Missing objects that reachable history depends on, breaking “closure over reachability,” or missing delta bases. |
| Reachability closure | Property: for any reachable object, all objects reachable from it are also present in the repo. |
| Packfile (`*.pack`) | A compact file storing many Git objects together, often with delta compression. |
| Pack index (`*.idx`) | A file mapping object IDs to offsets inside a packfile, enabling lookup by object ID. |
| Loose object | A single-object file under `.git/objects/` (as opposed to being stored inside a pack). |
| `stat()` | OS call returning file metadata; used here to obtain file `mtime`. |
| `mtime` | Modification time of a file; Git uses it as a proxy for “when the object was last written.” |
| Inode | Filesystem metadata entry; too many loose objects can exhaust available inodes. |
| Deduplication (in packs) | Space savings from storing shared bytes once (often via deltas) when objects live in packs. |
| Delta compression | Storing one object as differences from another (“base”) object; improves pack density but creates dependencies. |
| Cruft pack | A pack containing unreachable objects plus metadata allowing per-object aging and pruning decisions. |
| `.mtimes` file | Cruft sidecar file: an array of per-object `mtime` timestamps (4-byte unsigned epoch seconds). |
| Epoch timestamp | “Seconds since Unix epoch,” used to encode mtimes in `.mtimes`. |
| Lexicographic order | Ordering of object IDs used by pack indexes; enables binary search. |
| Binary search | \(O(\log n)\) lookup in the sorted index to find an object’s position. |
| Freshening | Git updating an object’s `mtime` to “recent,” to avoid pruning it. |
| `git repack` | Git command that rewrites packfiles; used by `git gc` under the hood and can generate cruft packs. |
| `--cruft` | Option to place unreachable objects into cruft packs instead of loose storage. |
| `--cruft-expiration` | Option controlling which unreachable objects expire during a cruft repack. |
| Multi-pack index (MIDX) | Supporting index that can cover many packs; needs updates when packs are replaced. |
| Commit-graph | Supporting structure that accelerates commit walks; depends on pack layout and must be updated when packs change. |
| `git fsck` | Integrity checker that validates connectivity and detects missing/corrupt objects. |
| Limbo repository | A separate repo-like store used at GitHub to keep expired objects so missing ones can be restored after pruning. |
| Replica | One stored copy of a repository (GitHub stores multiple copies for availability/serving). |
| Git v2.37.0 | Release that shipped cruft packs upstream, matching GitHub’s production approach (per the source). |

## TL;DR (5 bullets max)

- **Cruft packs** let Git store unreachable objects compactly in packs *without losing per-object age*, by keeping a `.mtimes` sidecar for each pack.
- This avoids **explosions of loose-object files** (inode + scan costs) while preserving Git’s safety knob: “only prune unreachable objects older than X.”
- Git still has a fundamental **race** between pruning and concurrent pushes, so GitHub added **limbo repositories** + `git fsck` recovery to make pruning hands-off.
- GitHub reports huge wins: some repos shrank from **186 GB→2 GB**, and `github/github` dropped **57 GB→27 GB** and **60M→11.8M** objects.
- Cruft packs shipped upstream in **Git v2.37.0**, so you can use the same approach locally (`git gc --cruft ...`).

## 1. Prerequisites — concepts you need first

### Git’s object model (commits, trees, blobs)

**What it is:** Git stores content as immutable objects: **blobs** (file bytes), **trees** (directory listings), and **commits** (a pointer to a root tree + parents + metadata).

**Why it matters here:** “Reachability” and “pruning” are about whether these objects can be reached from a ref tip.

**How it works (tiny example):**
- Commit `C2` points to parent `C1` and to tree `T2`.
- `T2` contains entries `("README.md" -> blob B1)` and `("src" -> tree T3)`.
- If a branch `main` points to `C2`, then objects `{C2, C1, T2, T3, B1, ...}` are reachable.

### Reachability traversal (what “reachable” means operationally)

**What it is:** A graph walk starting from all refs (branches/tags). You visit each commit, then its parents, and also follow commit→tree and tree→entries to mark trees/blobs reachable.

**Why it matters here:** Git’s gc needs to separate **reachable** from **unreachable** objects to pack and/or prune correctly.

**How it works (tiny example):**
- Start queue with `refs/heads/main = C2` and `refs/tags/v1.0 = C1`.
- Pop `C2`, mark it reachable, enqueue `C1` and `T2`.
- Pop `C1`, mark reachable, enqueue its parent `C0` and tree `T1`.
- Continue until queue empty.

### Packfiles + deltas (why packs are efficient and tricky)

**What it is:** A packfile stores many objects together and often stores objects as **deltas** against other objects to reduce size.

**Why it matters here:** Repacking is central to gc, and deltas create dependencies: if you delete a delta base, the delta object becomes unreadable (“can’t be inflated”).

**How it works (tiny example):**
- Blob `B2` is “README v2” and differs from `B1` in 10 bytes.
- Pack stores `B1` fully and stores `B2` as “apply this 10-byte patch to `B1`.”
- If pruning deletes `B1` but keeps `B2`, reading `B2` fails.

### `mtime` as “age” + the loose-object trick

**What it is:** Git uses filesystem `mtime` as an approximate “last written” time for objects.

**Why it matters here:** Git’s main safety mitigation for pruning races is “only delete old unreachable objects,” which requires object ages.

**How it works (tiny example):**
- Unreachable blob `Bdead` stored as `.git/objects/ab/cdef...` has `mtime = 2026-01-01`.
- If you run `git gc --prune=2025-12-01`, it’s eligible for deletion (old).
- If you run `--prune=2026-01-15`, it’s too new and is kept.

### Object advertisement vs push processing (why the race exists)

**What it is:** A Git server first advertises refs/objects. The client chooses what to send based on what the server claims it already has.

**Why it matters here:** If the server advertises object `C` because it just became reachable, the client may omit `C`. If gc deletes `C` after that, the pushed graph becomes incomplete.

**How it works (tiny example):**
- Server advertises “I have commit `C`.”
- Client sends “new commit `N` parent=`C`” but omits `C` since server already has it.
- If `C` disappears mid-flight, `N` is now missing its parent.

### Why “many files” is a production outage class

**What it is:** File-per-object storage hits filesystem scaling limits: inode exhaustion, slow directory enumeration, cache thrash.

**Why it matters here:** The pre-cruft design required storing many recent unreachable objects as loose files, which is exactly this “many files” problem.

**How it works (tiny example):**
- 50 million loose objects means 50 million files.
- Even if each is small, `readdir()` and `stat()` loops become massively expensive, and inode limits can prevent creating new objects.

## 2. The problem

📄 From the source: GitHub sometimes must permanently remove unreachable objects (for example, sensitive data removed from history). The “delete unreachable” path historically caused operational problems at GitHub for large/busy repos.

### Context and requirements

- **Functional requirements**
  - Permanently delete unreachable objects older than a chosen cutoff (when requested).
  - Avoid deleting objects that could become reachable soon (reduce race risk).
  - Keep the repo internally consistent: no missing dependencies or delta bases.

- **Non-functional requirements**
  - Must scale to repositories with **tens of millions of objects**.
  - Must not create huge numbers of loose-object files (inode + scanning cost).
  - Must be safe under concurrent pushes and reference updates.
  - Must be automatable (“hands-off”) at GitHub’s scale.

### Previous approach and why it broke

📄 From the source: Git mitigated pruning races by keeping recently-written unreachable objects as **loose objects**, using each file’s `mtime` as the age.

📄 From the source: This breaks down with many recent unreachable objects:
- too many files and inode pressure
- expensive scans
- no packfile dedup/deltas for unreachable objects

📄 From the source: Packing all unreachable objects into a single pack loses per-object age because a pack has one `mtime` and Git “freshens” packed objects by updating the whole pack’s `mtime`.

### Why a new design is needed

📄 From the source: GitHub needed pruning to be **tractable** on their largest repositories without manual intervention, while still retaining Git’s safety behavior around pruning races.

## 3. The solution at a glance

📄 From the source: The key idea is **cruft packs**:
- Store unreachable objects in a pack for efficiency.
- Store each object’s “last written” time separately, so pruning decisions remain per-object.

High-level architecture (recreated):

```mermaid
flowchart LR
  subgraph Repo["Repository storage"]
    RPack["Reachable pack(s)\n(pack-*.pack)"]
    Cruft["Cruft pack\n(pack-cruft.pack)"]
    Mtimes["Cruft mtimes\n(pack-cruft.mtimes)"]
    Idx["Cruft index\n(pack-cruft.idx)"]
    RPack --- Cruft
    Cruft --- Idx
    Cruft --- Mtimes
  end

  subgraph Safety["GitHub safety add-on"]
    Limbo["Limbo repository\n(expired objects pack)"]
    Fsck["git fsck\n(integrity check)"]
  end

  Repo --> Fsck
  Limbo --> Repo
```

One-paragraph explanation:

📄 From the source: Cruft packs let Git repack a repository into (1) packs containing reachable objects and (2) a cruft pack containing unreachable objects. A `.mtimes` sidecar preserves per-object ages so `--prune=<date>` can delete only truly old unreachable objects. GitHub additionally keeps expired objects in a limbo repository and runs `git fsck` after pruning; if pruning races with pushes and causes missing objects, GitHub restores them from limbo automatically.

## 4. How it works — step by step

We’ll use one running example throughout.

### Running example: a repo that force-pushes and deletes branches

💭 Assumption / hypothetical: Consider a repo with this history (commits are circles, branch tips are labels):

```mermaid
flowchart LR
  C1((C1)) --> C2((C2)) --> C3((C3))
  main[main] --- C3

  %% Force-pushed-away history
  U1((U1)) --> C2
  U2((U2)) --> U1
  oldmain[old-main tip deleted] -.-> U2
```

- `C1→C2→C3` is the current `main` history (reachable).
- `U2→U1→C2` is old rewritten history that no ref points to anymore (unreachable).

Also assume:
- `U2` was written “yesterday” (recent).
- `U1` was written “30 days ago” (old).

### A pruning gc with cruft packs (conceptual flow)

📄 From the source: When running something like:

```
git gc --prune=1.day.ago --cruft
```

Git aims to:
- pack reachable objects into reachable pack(s)
- pack recent unreachable objects into a cruft pack
- prune unreachable objects whose `mtime` is older than the cutoff

Numbered flow (recreated from the described algorithms):

1. **Compute reachability set**
   - Walk from all branches/tags and mark all reachable commits/trees/blobs.
2. **Write reachable pack**
   - Build a new pack containing only reachable objects.
3. **Find candidate unreachable objects**
   - Iterate through objects in existing packs and mark those not in reachable pack as candidates.
4. **Decide prune vs keep**
   - If pruning enabled, “rescue” any candidate unreachable object with `mtime > cutoff` and everything reachable from it within the unreachable subgraph.
5. **Write cruft pack + `.mtimes`**
   - Pack rescued/kept unreachable objects into `pack-cruft.pack`.
   - Write per-object mtimes into `pack-cruft.mtimes`.
6. **Replace old packs, update indexes**
   - Delete/replace old packs and refresh dependent indexes (e.g. MIDX, commit-graph).

### Sequence diagram: maintenance job vs concurrent push

This highlights *where* the race can still happen (even though grace periods reduce frequency):

```mermaid
sequenceDiagram
  participant M as Maintenance job
  participant R as Repo storage
  participant P as Concurrent push

  M->>R: Enumerate packs, compute reachable pack
  M->>R: Identify unreachable candidates and mtimes
  P->>R: Update ref that makes object C reachable
  M->>R: Prune old unreachable objects (cutoff time)
  P->>R: Push dependent objects based on advertisement
  M->>R: Write cruft pack + mtimes, replace packs
```

📄 From the source: GitHub’s limbo repositories + `git fsck` step are designed to detect and recover if this race still causes missing objects.

## 5. Deep dive — internals

### Object deletion raciness (the failure mode)

In simple terms: **pruning is deleting files while someone else is simultaneously deciding what files they can omit sending**, and the decision points are not perfectly synchronized.

📄 From the source: The race happens because object advertisement and object deletion are not a single atomic transaction with pushes.

Concrete failure sketch (objects + dependencies):

```mermaid
flowchart TD
  C((Commit C)) --> T["Tree T"]
  N((Commit N)) --> C
  N --> TN["Tree TN"]
  subgraph Legend
    L1["If C is advertised, push can omit C"]
    L2["If gc prunes C after that, N is broken"]
  end
```

🧠 Engineering knowledge: Missing-object corruption can show up as:
- missing parents (commit graph disconnected)
- missing trees/blobs reachable from commits
- missing delta bases (pack can’t inflate objects)

📄 From the source: Git reduces the chance by only pruning objects that haven’t been written since the cutoff, but it can still happen.

### Why “loose objects for recent unreachable” was the bottleneck

In simple terms: **the design traded “safety metadata (mtime)” for “filesystem pain.”**

📄 From the source: Loose object storage is used because per-object `mtime` is needed, and packfiles have one `mtime`.

Worked example: why packing everything breaks expiration

- Suppose pack `pack-unreach.pack` contains 1 million unreachable objects.
- A single unreachable object inside that pack gets “freshened.”
- Git updates the pack’s `mtime`, which now makes all 1 million objects appear “recent.”
- Result: pruning can’t safely delete anything, even if 999,999 objects are truly old.

🧠 Engineering knowledge: The deeper issue is that a packfile’s on-disk metadata is a property of the *container*, not the individual records inside. Without a per-record timestamp, “age” becomes coarse-grained at the pack level.

### Cruft pack file format and lookup path

In simple terms: **cruft packs keep the storage efficiency of packs while restoring per-object timestamps.**

📄 From the source: A cruft pack is:
- `pack-cruft.pack` (unreachable objects)
- `pack-cruft.idx` (object ID → offset; sorted lexicographically)
- `pack-cruft.mtimes` (array of uint32 epoch seconds, aligned to index order)

Lookup path (object ID → mtime) (recreated):

```mermaid
flowchart LR
  O["Object ID (hash)"] --> IDX["Binary search in *.idx\n(find lexicographic position i)"]
  IDX --> MT["Read uint32 at mtimes[i]\n(epoch seconds)"]
  MT --> M["mtime for that object"]
```

🧠 Engineering knowledge: Why “4-byte unsigned epoch seconds” is plausible:
- It’s compact (4 bytes per object).
- For 60 million objects, `.mtimes` is about \(60,000,000 * 4 \approx 240\) MB, which is large but manageable compared to pack sizes, and is sequentially readable.

💭 Assumption / hypothetical: Year-2106 overflow is a theoretical limitation of uint32 epoch seconds, but that’s far beyond typical repository retention horizons (still worth noting in critical evaluation).

### Freshening with cruft packs (why loose objects can still appear)

In simple terms: **updating one object’s age means writing a loose copy of it**, because updating the `.mtimes` file in place isn’t portable.

📄 From the source: Git can’t portably update files in place, so it writes a new loose copy when freshening an object.

Operational implication:
- Most unreachable objects remain in the cruft pack.
- Only a small subset that needs freshening becomes loose.
- This is “usually” acceptable because mass freshening is rare.

Recreated “freshening” flow:

```mermaid
flowchart LR
  O["Object O is in cruft pack"] --> Need{"Need to freshen O\n(update its mtime)?"}
  Need -->|no| Done["Leave O packed\nmtimes entry unchanged"]
  Need -->|yes| Loose["Write a loose copy of O\n(with new filesystem mtime)"]
  Loose --> Next["Next gc run records\nmtime(O)=max(all sightings)"]
```

Worked example (how a loose copy affects the next cruft generation):

| Where `O` is found | Observed `mtime` | What the generator records |
|---|---:|---|
| Existing cruft pack `.mtimes[i]` | 1700000000 | candidate mtime = 1700000000 |
| Freshened loose copy on disk | 1700100000 | candidate mtime = 1700100000 |
| **Final** | — | **max = 1700100000** (kept “recent”) |

### Generating cruft packs without expiration (`--prune=never`)

In simple terms: **build the reachable pack first, then define “unreachable” as “everything else already on disk.”**

📄 From the source: Steps:
1. Walk from branches/tags, mark reachable, write reachable pack.
2. For each object in each existing pack, check if it exists in reachable pack.
3. If it doesn’t, mark as unreachable and add to cruft pack.
4. Delete old packs.

Why not build a giant “all object IDs” set?

📄 From the source: `linux.git` has ~9 million objects. Raw 20 bytes per ID is ~180 MB, before hash table overhead.

🧠 Engineering knowledge: A real hash set would typically cost significantly more than raw bytes:
- extra pointers/metadata
- load-factor slack
- allocator overhead

So, the blog’s optimization (scan packs and check membership in reachable pack) avoids that cost.

Recreated “scan packs” visual:

```mermaid
flowchart LR
  subgraph Old["Existing packs (before gc)"]
    A["pack-abc.pack"] --> A1["obj a1"] --> A2["obj a2"]
    D["pack-def.pack"] --> D1["obj d1"] --> D2["obj d2"]
  end
  NewR["New reachable pack\npack-reach.pack"] --> Check["Membership check\n(is object in reachable pack?)"]
  Check -->|no| CruftW["Write to cruft pack"]
  Check -->|yes| Keep["Already in reachable pack"]
```

### Recording per-object mtimes during generation

In simple terms: **the generator assigns an mtime to each object based on where it was discovered.**

📄 From the source: Rules:
- In a pack: use pack’s `mtime`
- Loose: use loose file’s `mtime`
- Existing cruft: read per-object `mtime` from `.mtimes`
- Seen multiple times: keep most recent

Worked example (tiny table):

| Object | Seen where | mtime source | Final recorded mtime |
|---|---|---|---|
| `o1` | old pack + loose copy | max(pack.mtime, loose.mtime) | loose.mtime (freshened) |
| `o2` | existing cruft only | cruft.mtimes[i] | cruft.mtimes[i] |
| `o3` | old pack only | pack.mtime | pack.mtime |

### Generating cruft packs with expiration (pruning)

In simple terms: **pruning can’t “punch holes” inside a connected unreachable graph if the newer parts might become reachable again.**

📄 From the source: If a newer unreachable object isn’t old enough to prune, Git “rescues” it and the objects it reaches, even if those are older, so the rescued portion remains consistent.

Worked example using the running example:

💭 Assumption / hypothetical:
- cutoff = 1 day ago
- `U2.mtime = 12 hours ago` (too new → rescued)
- `U1.mtime = 30 days ago` (old)

But since `U2` reaches `U1` (and `U1` reaches `C2`), Git rescues enough objects so that if `U2` becomes reachable again, its history isn’t broken.

Recreated “rescue walk”:

```mermaid
flowchart LR
  U2((U2\nnew)) --> U1((U1\nold))
  U1 --> C2((C2\nreachable already))
  style U2 fill:#c8f7c5,stroke:#2b7a2b
  style U1 fill:#c8f7c5,stroke:#2b7a2b
```

🧠 Engineering knowledge: The exact “how far to rescue” depends on Git’s object graph rules (commits→parents, commits→trees, trees→entries). The key is: you can’t keep a commit without also keeping the trees/blobs it references.

### Production rollout at GitHub: what got harder, what got easier

In simple terms: **cruft packs make pruning feasible, but the first run can be expensive** because delta relationships change.

📄 From the source: GitHub monitored repositories with large unreachable sets because:
- reachables and unreachables now live in separate packs
- deltas can’t cross pack boundaries
- the first cruft generation can be slow

📄 From the source: For a small handful of huge repos, GitHub generated their first cruft pack outside normal maintenance jobs to avoid timeouts.

After the first run:
- ongoing maintenance is “simple” regardless of size/scale (per the source)
- pruning no longer requires significant human intervention (per the source)

Worked example (why delta boundaries can slow the first run):

💭 Assumption / hypothetical:
- Before cruft packs, a reachable blob `B_new` might be stored as a delta against an unreachable base `B_old` (because it was a good delta base at the time).
- After splitting reachables/unreachables into separate packs, that delta is illegal (can’t cross pack boundaries), so `B_new` must be re-delta’d against a reachable base (or stored whole), which costs CPU/IO during repack.

Recreated “out-of-band first run” decision:

```mermaid
flowchart TD
  Start["Enable cruft packs rollout"] --> Detect["Identify repos with huge unreachable sets"]
  Detect --> Est{"First cruft pack likely to\nexceed maintenance timeout?"}
  Est -->|no| Normal["Generate first cruft pack\nin normal maintenance job"]
  Est -->|yes| OOB["Generate first cruft pack\nout-of-band (dedicated job)"]
  Normal --> Steady["Steady-state maintenance\nis simple (per source)"]
  OOB --> Steady
```

### Limbo repositories (GitHub-specific safety layer)

In simple terms: **keep a “trash bin” of recently-deleted objects long enough to undo a race-induced deletion.**

📄 From the source: GitHub’s pruning flow:
1. Main repo: create cruft pack of recent unreachable objects.
2. Limbo repo: create cruft pack of expired unreachable objects (what would have been deleted).
3. Run `git fsck` on main repo.
4. If missing, copy needed objects from limbo back.

Recreated architecture:

```mermaid
flowchart LR
  Main["Main repository"] -->|"prune old unreachable"| Expired["Expired objects set"]
  Expired --> Limbo["Limbo repository\n(cruft pack of expired objects)"]
  Main --> Fsck["git fsck (detect missing)"]
  Fsck -->|"missing objects"| Restore["Restore objects"]
  Limbo --> Restore --> Main
```

📄 From the source: Limbo pack generation caveats:
- expiration cutoff “never” (keep expired objects)
- treat the main repo’s cruft pack as “reachable” when generating limbo, so you don’t duplicate recent unreachable objects

🧠 Engineering knowledge: This design shifts the residual risk from “silent corruption” to “detectable, correctable inconsistency,” assuming fsck coverage and restore correctness.

## 6. Scaling & performance math

### Memory: why avoiding giant ID sets matters

📄 From the source: `linux.git` has nearly 9 million objects.

📄 From the source: If you stored all object IDs in memory at 20 bytes each:
- \(9,000,000 * 20\text{ bytes} = 180,000,000\text{ bytes} \approx 172\text{ MiB}\) (about **180 MB** as stated)

🧠 Engineering knowledge: A real set would cost more (metadata + slack), so scanning packs and checking membership against the reachable pack is more memory-friendly.

### Space + object count: GitHub’s reported wins

📄 From the source: Extreme shrink: **186 GB → 2 GB** (a workload that regularly force-pushes a single commit to `main`).

📄 From the source: `github/github` shrink: **57 GB → 27 GB**.

📄 From the source: Object count: ~**60M → 11.8M** objects after gc.

### RAM saved during repack (the 150 bytes/object number)

📄 From the source: Each object costs about **150 bytes of memory during repacking**.

Compute the reported saving:

- Objects removed: \(60.0\text{ M} - 11.8\text{ M} = 48.2\text{ M}\)
- RAM saved: \(48.2\text{ M} * 150\text{ B} = 7.23\text{ GB}\)

So “around **7 GB**” matches the blog’s claim.

🧠 Engineering knowledge: The 150 bytes/object likely covers in-memory structures during pack-objects (object lists, delta selection metadata, etc.). The precise composition can vary by version/config, but the linear scaling with object count is the key operational lever.

### Bottleneck: first-time cruft packs and delta recomputation

📄 From the source: Separating reachable and unreachable objects into different packs means **deltas cannot cross pack boundaries**, which can increase work during repack.

💭 Assumption / hypothetical back-of-envelope:
- If many reachable objects were stored as deltas against now-unreachable bases (or vice versa), the first cruft generation must pick new bases within each pack, increasing CPU and IO.

Scaling intuition:
- **At 10x** object counts: delta selection and pack writing time can become the limiting factor; maintenance scheduling and timeouts matter.
- **At 100x**: you likely need careful maintenance isolation (dedicated jobs, throttling, resource reservations), similar to GitHub’s “out-of-band first cruft pack” approach.

## 7. Design decisions & alternatives

### Why cruft packs (vs alternatives)

| Approach | Benefits | Downsides | When you’d choose it |
|---|---|---|---|
| Keep recent unreachable as loose objects (old behavior) | Simple per-object `mtime` via filesystem | File explosion, inode pressure, slow scans | Very small repos, or rare unreachable churn |
| Pack all unreachable into one pack (no mtimes) | Efficient storage | Loses per-object age, breaks pruning semantics (freshening updates whole pack) | If you never prune by age (rare) |
| Cruft packs (pack + per-object mtimes) | Pack efficiency + per-object age | New file format + complexity, `.mtimes` size, first-run delta recomputation cost | Large repos where pruning must be safe and automated |
| Strong locking / transactional prune | Could eliminate race more formally | “Significant surgery” to Git’s architecture (per source), impacts push path | If you can accept major protocol/implementation changes |
| Always keep a “trash bin” (limbo) | Makes races recoverable | Extra storage + extra complexity; relies on detection & restore | Hosting providers needing hands-off safety at scale |

📄 From the source: GitHub explicitly chose “recover automatically” (limbo + fsck) rather than “prevent entirely,” because prevention would require deep changes to Git.

### Why store mtimes as a sidecar array (vs per-object headers)

🧠 Engineering knowledge:
- Sidecar array keeps the pack format mostly intact and avoids rewriting pack internals.
- Aligning `.mtimes` with the index ordering makes lookup simple and cache-friendly.

Potential alternatives (hypothetical):
- Store mtime in a new pack extension/footer. That still requires in-place updates or rewriting packs for freshening.
- Store a database mapping objectID→mtime. That adds operational complexity and needs its own consistency story.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Prune/push race deletes now-reachable object | `git fsck` finds missing objects; push failures; read failures | Repo corruption, broken history, inability to inflate deltas | GitHub: restore from limbo repo (per source) | Longer prune grace; maintenance windows; limbo + fsck |
| Loose object explosion (pre-cruft) | inode usage metrics; directory scan latency | Maintenance slowdown, inability to create files | Manual cleanup, repack, emergency mitigation | Use cruft packs (primary fix) |
| First-time cruft pack takes too long | maintenance timeouts, job overruns | Maintenance backlog, potential serving impact | Run first cruft pack out-of-band (per source) | Rate-limit, isolate resources, schedule off-peak |
| Delta recomputation spikes CPU/IO | system metrics; prolonged repack durations | Noisy neighbor effects on shared hosts | Throttle jobs, isolate large repos | Precompute/plan maintenance, separate big repos |
| Crash during pack rewrite | pack verification errors; missing pack | Temporary repo unusable until repaired | Retry gc; restore from backups/replicas | Atomic rename patterns; verify pack integrity before swap |
| `.mtimes` mismatch vs `.idx` | integrity checks during read; fsck | Wrong pruning decisions, potential data loss | Regenerate cruft pack | Ensure `.mtimes` generated from the exact `.idx` ordering |
| Disk pressure from limbo storage | storage monitoring | Increased costs; potential disk full | Expire limbo after safety window | Size limits, TTL policies (implementation-specific) |

📄 From the source: GitHub treats gc as “hands-off from start to finish” with limbo recovery in place.

## 9. Critical evaluation

### Strengths

- **Preserves pruning semantics**: per-object age remains available even with packed storage.
- **Massively reduces filesystem stress**: avoids millions of loose-object files for unreachable objects.
- **Upstreamed**: released in Git v2.37.0, so it benefits the broader ecosystem.
- **Operationally pragmatic**: GitHub’s limbo approach accepts the residual race and adds detection + recovery.

### Weaknesses / hidden costs

- **First-run cost**: separating reachable/unreachable can break cross-boundary deltas, increasing CPU/IO for initial cruft pack generation (explicitly called out in the source).
- **Metadata overhead**: `.mtimes` is 4 bytes per object; at tens of millions of objects, this is hundreds of MB.
- **Relying on `mtime`**: filesystem mtimes can be coarse or can change due to operations like restoration/replication; “last written” is an approximation, not a cryptographic truth.
- **Freshening still writes loose objects**: in adversarial workloads, freshening could reintroduce many loose objects (source says it’s unlikely in practice, but it’s still a lever).
- **Uint32 epoch time** (hypothetical concern): overflow in 2106 if strictly uint32 seconds; also reduced time resolution (seconds).

### Potential improvements (clearly hypothetical)

💭 Assumption / hypothetical:
- Add a server-side “push vs prune” coordination barrier (e.g., maintenance locks on object deletion epochs) to reduce residual race windows.
- Smarter limbo policies: retain only a bounded window of expired objects, or only those referenced by recent advertisements.
- Better observability: track “objects restored from limbo” as a metric to quantify residual race frequency.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with the **root problem**: pruning races + needing per-object ages.
- Explain why naive solutions don’t work: loose objects don’t scale; packing loses per-object age.
- Present the **key insight**: split storage (reachables vs unreachables) and store per-object age in `.mtimes`.
- Close with operational realities: first-run cost, delta boundaries, and GitHub’s limbo recovery.

### Follow-up questions (with model answers)

1) **Why does Git need object ages at all?**
<details><summary>Answer</summary>
Git’s pruning race mitigation is “don’t delete recently-written unreachable objects,” because they are more likely to become reachable again during concurrent pushes or ref updates. Without per-object ages, you can’t implement that grace window safely.
</details>

2) **Why can’t we just store all unreachable objects in a pack and use the pack’s mtime?**
<details><summary>Answer</summary>
A pack has one mtime for all objects. Git “freshens” packed objects by updating the pack’s mtime, so touching one object makes every object look recent, preventing expiration and pruning. You lose per-object age granularity.
</details>

3) **How does the `.mtimes` lookup stay fast at scale?**
<details><summary>Answer</summary>
The pack index is sorted, so Git can binary-search for an object ID to find its position \(i\). The `.mtimes` file is an array aligned to that ordering, so reading the 4-byte entry at offset \(4i\) is \(O(\log n)\) + one small read, and often cache-friendly.
</details>

4) **What’s the main operational risk of cruft packs?**
<details><summary>Answer</summary>
The first cruft pack generation can be expensive because deltas can’t cross pack boundaries anymore. Repacking may need to recompute deltas within each pack, causing long-running jobs and potential timeouts for very large repos.
</details>

5) **Why does GitHub add limbo repositories instead of fully fixing the race?**
<details><summary>Answer</summary>
The blog states fully preventing the race would require significant changes to Git’s internals and protocol. Limbo repos are a pragmatic alternative: keep expired objects temporarily, run `git fsck`, and restore missing ones automatically if a race still happens.
</details>

6) **How would you measure success after rollout?**
<details><summary>Answer</summary>
Track: number of loose unreachable objects, inode usage, gc runtimes, pack sizes, object counts, frequency of fsck-detected issues, and how often objects must be restored from limbo. The blog reports large improvements in size/object count and reduced human intervention.
</details>

### Common mistakes candidates make

- Treating “unreachable” as “safe to delete immediately” and missing the concurrency race.
- Ignoring filesystem scaling (inodes, directory scanning costs) when discussing loose-object explosions.
- Not understanding delta dependencies (why deleting a base breaks unrelated objects).
- Presenting “perfect locking” solutions without acknowledging Git’s distributed protocol constraints.

## 11. Key insights & reusable patterns

- **Separate concerns**: store data compactly (packs) but keep per-record metadata separately (sidecar arrays).
- **Pragmatic reliability**: if you can’t fully prevent a race cheaply, make it **detectable and recoverable** (limbo + fsck).
- **Scale changes bottlenecks**: filesystem limits (inodes, directory scans) become “primary constraints” at large object counts.
- **Preserve closure**: in graph-shaped data, deletion must preserve closure properties (reachability closure) or your structure becomes unusable.

## 12. Common misconceptions

- “Unreachable means useless.”  
  Unreachable objects may become reachable again via ref updates, pushes, or recovery operations; pruning can race with those changes.

- “A packfile is just a zip.”  
  Packs have **delta dependencies**; deleting one object can break the ability to read another if it depends on it as a base.

- “You can fix pruning races with just a bigger grace window.”  
  Grace windows reduce probability but don’t eliminate the race; GitHub’s limbo repo is about recovery, not just probability reduction.

## 13. Revision cheat sheet

- **Reachable**: reachable from any branch/tag by walking commits→parents and commits→trees→blobs.  
- **Unreachable**: not reachable from any branch/tag.
- **Why pruning is hard**: concurrent pushes can make objects reachable while gc is deleting them.
- **Old mitigation**: keep recent unreachable as loose objects (per-object `mtime`), but doesn’t scale.
- **Cruft pack**: pack unreachable objects + `.mtimes` sidecar storing per-object `mtime`.
- **Pruning with cruft**: rescue “too-new” unreachable objects and what they reach; prune the rest.
- **GitHub ops**: first cruft pack can be slow due to delta boundaries; limbo repo + fsck makes residual race recoverable.

## 14. Self-test questions

1) What does it mean for a Git object to be reachable?
<details><summary>Answer</summary>
It’s reachable if some branch or tag tip can reach it by walking history (commits to parents, commits to trees, trees to blobs/subtrees). If no ref can reach it, it’s unreachable.
</details>

2) Why can pruning unreachable objects corrupt a repo?
<details><summary>Answer</summary>
Because a concurrent ref update/push can make an object reachable and advertise it, causing a client to omit it, and then gc deletes it, leaving reachable objects that depend on a missing object or delta base.
</details>

3) Why does storing recent unreachable objects as loose objects help safety?
<details><summary>Answer</summary>
It preserves per-object `mtime`, letting Git avoid deleting recently-written objects that are more likely to become reachable again during concurrent operations.
</details>

4) What is the core problem with putting all unreachable objects into one packfile?
<details><summary>Answer</summary>
All objects in that pack share one `mtime`. Freshening one packed object updates the pack’s `mtime`, making all objects seem recent, preventing pruning and expiration.
</details>

5) What does the `.mtimes` file enable that packs alone cannot?
<details><summary>Answer</summary>
Per-object ages for unreachable objects while still storing them efficiently in a pack, allowing pruning decisions to be made per object.
</details>

6) How does GitHub’s limbo repository reduce operational risk?
<details><summary>Answer</summary>
It stores expired objects outside the main repo, runs `git fsck` after pruning, and restores missing objects from limbo if a pruning race caused corruption, making the process hands-off.
</details>

7) Why can the first cruft pack generation be slower than later runs?
<details><summary>Answer</summary>
Because separating reachable and unreachable objects into different packs prevents deltas from crossing pack boundaries, which can force expensive recomputation of deltas and repacking work initially.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + summary | Re-engineer Git gc to scale to GitHub’s largest/most active repos | 📰 intro; §2; §3 |
| 18.6 PB number + “junk exists” | GitHub stores 18.6 PB; some data is unreachable junk | 📰 intro |
| Why delete unreachable | Usually kept, but sometimes must remove sensitive data | 📰 intro; §2 |
| “causing problems at GitHub” | Pruning/gc caused operational issues, esp. busy/huge repos | 📰 intro; §2 |
| Object reachability definition | Reachable via branch/tag walk through history and trees/blobs | 📰 Reachable vs unreachable; §1 prerequisites |
| Object graph example notes | Unreachable can point to reachable parents; disconnected clusters exist | 📰 diagram + explanation |
| `git gc --prune=<date>` command | Manual gc command with prune cutoff | 📰 pruning section; §4 |
| Deletion steps list | Repack, remove loose copies, update indexes (MIDX/commit-graph) | 📰 prune steps; Keywords; §5 |
| Raciness root cause | Advertisement time differs from processing time | 📰 race section; §1 prerequisite |
| Corruption explanation | Push assumes object exists; if deleted, closure breaks and deltas fail | 📰 race; §5 raciness deep dive |
| Mitigation idea | Expire unreachable gradually based on last-written time (`--prune`) | 📰 mitigating section; §2; §5 |
| Loose storage reason | Keep recent unreachable as loose objects to use file `mtime` | 📰 loose objects; §5 bottleneck |
| Loose-object drawbacks list | No dedup, inode/perf issues, slow scans | 📰 loose drawbacks; §2; §8 |
| Why one pack is bad | Pack `mtime` shared; freshening updates all mtimes | 📰 loose section; §5 |
| Cruft packs definition | Pack of unreachable + sidecar mtime data file | 📰 cruft packs; §3; §5 |
| Cruft pack components | Pack + index + `.mtimes` file make a cruft pack | 📰 cruft layout diagram; Keywords |
| `.mtimes` format | Array of 4-byte unsigned epoch seconds | 📰 cruft explanation; §5 file format |
| Lookup method | Binary search idx for lexicographic index, read `.mtimes` at that offset | 📰 cruft explanation; §5 lookup diagram |
| Freshening behavior | No portable in-place update; write loose copy when freshening | 📰 cruft packs; §5 freshening |
| `git gc` with/without pruning examples | `--prune=never` vs `--prune=1.day.ago` semantics | 📰 generating cruft packs; §4 |
| “all or none” unreachable clusters | gc tries not to partially expire connected unreachable clusters | 📰 generating; §5 with expiration |
| Without expiration steps | Reachable pack, mark objects not in it, delete old packs | 📰 without expiration; §5 algorithm |
| Memory set impracticality | 9M objects → ~180MB raw ID memory | 📰 without expiration; §6 math |
| Pack scan approach | Iterate packs, check membership in reachable pack | 📰 without expiration; §5 scan diagram |
| mtime assignment rules | pack mtime vs loose mtime vs cruft `.mtimes`, max if multiple | 📰 mtime rules; §5 table |
| With expiration algorithm | Candidate list then rescue traversals from too-new objects | 📰 with expiration; §5 rescue |
| Putting it together commands | `git gc --cruft ...` and `git repack -d --cruft ...` | 📰 “Putting it all together”; §4 |
| Upstream + release | Patches contributed upstream; released in Git v2.37.0 | 📰 shipping; Keywords |
| GitHub rollout notes | Watch delta boundary cost; some repos needed out-of-band first cruft | 📰 production rollout; §5 rollout; §8 |
| Test results numbers | 186GB→2GB, 57GB→27GB, 60M→11.8M, 150B/object → ~7GB | 📰 results; §6 math |
| Limbo repositories steps | Main cruft pack, limbo cruft pack, fsck, restore missing | 📰 limbo section; §5 limbo; §8 |
| Limbo caveats | cutoff=never, treat main cruft as reachable when generating limbo | 📰 limbo details; §5 limbo |
| Notes footnotes | 18.6PB overcounts by factor of five, dedup in forks, compressed | 📰 intro (disclosed as “stores copies”); Critical evaluation note on measuring |
| “closure” footnote | Defines closure over reachability | Keywords + §5 raciness |
| Thank you | Credits reviewers and collaborators | (Acknowledged implicitly; not technically essential) |

## References

- GitHub engineering blog: [Scaling Git’s garbage collection](https://github.blog/engineering/architecture-optimization/scaling-gits-garbage-collection/)
- `git help gc` (manual page, for flags like `--prune` and `--cruft`)
- `git help repack` (manual page, for `--cruft` and `--cruft-expiration`)
- `git help fsck` (manual page, for integrity checking)
