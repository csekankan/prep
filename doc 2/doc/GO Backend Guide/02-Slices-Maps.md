# Chapter 02 — Slices and Maps: Storing Collections of Data

## What you'll learn
- **Arrays** and **slices**: ordered lists
- **Maps**: lookup tables (key → value)
- Sets, queues, stacks, priority queues and LRU caches
- How slices work inside memory (a favorite interview topic)
- Which structure to choose for a given problem

Backends constantly deal with collections: a list of orders, users by ID, a queue of jobs, the top 10 scores.

---

## 1. Arrays (fixed size, rarely used directly)

```go
var scores [3]int        // exactly 3 ints: [0 0 0]
scores[0] = 90
days := [7]string{"Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"}
fmt.Println(len(days))   // 7
```

The size is part of the type (`[3]int` and `[4]int` are different types) and can't change.
That's why you'll almost always use **slices** instead.

---

## 2. Slices: growable lists

```go
package main

import "fmt"

func main() {
	var names []string            // empty slice (nil)
	names = append(names, "Asha") // add to the end
	names = append(names, "Ravi", "Meera")

	fmt.Println(names, len(names)) // [Asha Ravi Meera] 3
	fmt.Println(names[0])          // Asha  (index starts at 0)
	fmt.Println(names[1:3])        // [Ravi Meera]  (from index 1 up to, not including, 3)

	for i, n := range names { // loop with index and value
		fmt.Println(i, n)
	}
	for _, n := range names { // ignore the index with _
		_ = n
	}

	nums := []int{5, 2, 8}     // slice literal
	buf := make([]int, 0, 100) // empty, but room for 100 without reallocating
	_ = nums
	_ = buf
}
```

Accessing an index that doesn't exist (`names[10]`) crashes with `panic: index out of range`.

### How a slice works inside ⭐

A slice is a small "window" (3 fields) onto a hidden **backing array**:

```
slice header:  { pointer ──┐, len = 3, cap = 5 }
                           ▼
backing array: [ 10 | 20 | 30 | __ | __ ]
```

- `len` = how many elements you can see.
- `cap` = how much room exists before Go must allocate a bigger array.

When `append` runs out of room, Go allocates a **new, bigger array** (about double), copies the elements, and
returns a slice pointing to the new array. That's why you must always write `s = append(s, x)`.

**Slices can share memory**, which surprises everyone once:

```go
a := []int{1, 2, 3, 4, 5}
b := a[1:3]    // [2 3] — a window onto the SAME array
b[0] = 99
fmt.Println(a) // [1 99 3 4 5]  ← a changed too!
```

To get an independent copy: `c := slices.Clone(b)`.

**Tip:** if you know roughly how many items you'll add, preallocate: `make([]T, 0, n)`. It avoids repeated
copying.

### The `slices` package (helpers)

```go
import "slices"

nums := []int{5, 2, 8, 2}
slices.Sort(nums)                       // [2 2 5 8]
fmt.Println(slices.Contains(nums, 8))   // true
fmt.Println(slices.Index(nums, 5))      // 2
fmt.Println(slices.Max(nums))           // 8
nums = slices.Compact(nums)             // remove adjacent duplicates → [2 5 8]
nums = slices.DeleteFunc(nums, func(n int) bool { return n < 3 }) // [5 8]
i, found := slices.BinarySearch(nums, 8) // fast search in a SORTED slice
fmt.Println(i, found)                    // 1 true
```

Sorting a list of structs by a field (you'll learn structs in Chapter 04):

```go
type User struct {
	Name string
	Age  int
}
users := []User{{"Ravi", 30}, {"Asha", 25}}
slices.SortFunc(users, func(a, b User) int { return a.Age - b.Age }) // youngest first
```

---

## 3. Maps: lookup tables

A **map** stores **key → value** pairs and finds a value by its key very quickly (on average in constant time,
no matter how big the map is).

```go
package main

import "fmt"

func main() {
	stock := map[string]int{ // key type string, value type int
		"apple":  10,
		"banana": 0,
	}
	stock["mango"] = 25         // add or update
	fmt.Println(stock["apple"]) // 10

	// Missing key → zero value (0), so check with "comma ok":
	qty, ok := stock["grape"]
	fmt.Println(qty, ok) // 0 false

	delete(stock, "banana")
	fmt.Println(len(stock)) // 2

	for fruit, n := range stock { // ORDER IS RANDOM on purpose
		fmt.Println(fruit, n)
	}
}
```

### Counting things (very common)

```go
words := strings.Fields("go is fun and go is fast")
count := map[string]int{}
for _, w := range words {
	count[w]++ // missing keys start at 0, so this just works
}
fmt.Println(count["go"]) // 2
```

### Map facts that cause bugs

| Fact | What it means |
|---|---|
| Iteration order is random | If you need sorted output, sort the keys first: `slices.Sorted(maps.Keys(m))` |
| A `nil` map can be read but **writing panics** | Create maps with `make(map[K]V)` or `map[K]V{}` |
| Maps are **not safe** for use by several goroutines at once | Protect with a lock (Chapter 08) |
| Keys must be comparable with `==` | strings, numbers, structs of those are fine; slices are not |

---

## 4. Building other structures

### Set (unique items)

Go has no built-in set; use a map whose value is the empty struct `struct{}` (takes zero bytes):

```go
seen := map[string]struct{}{}
for _, email := range []string{"a@x.com", "b@x.com", "a@x.com"} {
	if _, dup := seen[email]; dup {
		fmt.Println("duplicate:", email)
		continue
	}
	seen[email] = struct{}{}
}
```

### Stack (last in, first out)

```go
stack := []int{}
stack = append(stack, 1, 2, 3)     // push
top := stack[len(stack)-1]          // peek → 3
stack = stack[:len(stack)-1]        // pop
fmt.Println(top, stack)             // 3 [1 2]
```

### Queue (first in, first out)

```go
queue := []string{}
queue = append(queue, "job1", "job2") // enqueue
next := queue[0]                       // dequeue
queue = queue[1:]
fmt.Println(next, queue)               // job1 [job2]
```

For queues shared between concurrent tasks you'll use **channels** (Chapter 08).

### Priority queue (always take the most important item first)

Use the standard `container/heap` package. You describe how to compare items; it keeps the best one on top.

```go
package main

import (
	"container/heap"
	"fmt"
)

type Task struct {
	Name     string
	Priority int
}

type TaskHeap []Task

func (h TaskHeap) Len() int           { return len(h) }
func (h TaskHeap) Less(i, j int) bool { return h[i].Priority > h[j].Priority } // bigger = more urgent
func (h TaskHeap) Swap(i, j int)      { h[i], h[j] = h[j], h[i] }
func (h *TaskHeap) Push(x any)        { *h = append(*h, x.(Task)) }
func (h *TaskHeap) Pop() any {
	old := *h
	n := len(old)
	item := old[n-1]
	*h = old[:n-1]
	return item
}

func main() {
	h := &TaskHeap{}
	heap.Push(h, Task{"send email", 1})
	heap.Push(h, Task{"process payment", 10})
	heap.Push(h, Task{"generate report", 5})
	for h.Len() > 0 {
		fmt.Println(heap.Pop(h).(Task).Name)
	}
}
```

Output:

```
process payment
generate report
send email
```

(The `func (h TaskHeap) Len()` syntax defines a *method*; Chapter 04 explains it. For now: it teaches the heap how to work with your data.)

### LRU cache (keep the most recently used items, evict the oldest)

A classic interview question. Combine a map (fast lookup) with a doubly linked list (fast reordering):

```go
package main

import (
	"container/list"
	"fmt"
)

type entry struct {
	key   string
	value int
}

type LRU struct {
	capacity int
	order    *list.List               // front = most recently used
	items    map[string]*list.Element // key → position in the list
}

func NewLRU(capacity int) *LRU {
	return &LRU{capacity: capacity, order: list.New(), items: map[string]*list.Element{}}
}

func (c *LRU) Get(key string) (int, bool) {
	el, ok := c.items[key]
	if !ok {
		return 0, false
	}
	c.order.MoveToFront(el) // mark as recently used
	return el.Value.(*entry).value, true
}

func (c *LRU) Put(key string, value int) {
	if el, ok := c.items[key]; ok {
		el.Value.(*entry).value = value
		c.order.MoveToFront(el)
		return
	}
	c.items[key] = c.order.PushFront(&entry{key, value})
	if c.order.Len() > c.capacity { // too big: drop the least recently used
		oldest := c.order.Back()
		c.order.Remove(oldest)
		delete(c.items, oldest.Value.(*entry).key)
	}
}

func main() {
	c := NewLRU(2)
	c.Put("a", 1)
	c.Put("b", 2)
	c.Get("a")    // a is now most recent
	c.Put("c", 3) // evicts b
	_, ok := c.Get("b")
	fmt.Println("b still cached?", ok) // false
}
```

---

## 5. Choosing the right structure

| Problem | Use |
|---|---|
| List of items in order, duplicates OK | slice |
| Find an item by ID quickly | map |
| Unique items | map with `struct{}` values (set) |
| Unique items, sorted output | set + sort the keys |
| Keep insertion order AND fast lookup | map + slice of keys |
| Always process the most urgent job first | `container/heap` |
| Top 10 scores out of millions | min-heap of size 10 |
| Recently used cache with a size limit | LRU (map + list) |
| Count occurrences | `map[string]int` |
| Last N readings (e.g. last 100 prices) | ring buffer (fixed slice + moving index) |
| Range queries on sorted data (prices between 100–500) | sorted slice + `slices.BinarySearch` |

**Big-O in one sentence:** it describes how the work grows as data grows. Map lookup is O(1) (constant),
searching an unsorted slice is O(n) (proportional to size), binary search is O(log n) (very slow growth),
sorting is O(n log n).

---

## Common mistakes

| Mistake | Fix |
|---|---|
| `append(s, x)` without `s =` | Always `s = append(s, x)` |
| Writing to a nil map → panic | `m := make(map[string]int)` |
| Expecting map iteration in insertion order | Sort keys, or keep a separate slice |
| Sub-slice changes the original unexpectedly | `slices.Clone` when you need independence |
| Keeping a tiny sub-slice of a huge slice (memory stays allocated) | Clone the small part |

---

## Practice

1. Given `[]int{4, 1, 4, 2, 1, 4}`, print how many times each number appears, sorted by number.
2. Remove duplicates from a slice of strings while keeping the original order.
3. Write `topN(scores []int, n int) []int` returning the n highest scores.
4. Group words by their first letter: `map[byte][]string`.

<details>
<summary>Solutions</summary>

```go
package main

import (
	"fmt"
	"maps"
	"slices"
)

func dedupe(xs []string) []string {
	seen := map[string]struct{}{}
	out := make([]string, 0, len(xs))
	for _, x := range xs {
		if _, ok := seen[x]; ok {
			continue
		}
		seen[x] = struct{}{}
		out = append(out, x)
	}
	return out
}

func topN(scores []int, n int) []int {
	s := slices.Clone(scores)
	slices.Sort(s)
	slices.Reverse(s)
	return s[:min(n, len(s))]
}

func main() {
	count := map[int]int{}
	for _, n := range []int{4, 1, 4, 2, 1, 4} {
		count[n]++
	}
	for _, k := range slices.Sorted(maps.Keys(count)) {
		fmt.Println(k, count[k])
	}

	fmt.Println(dedupe([]string{"b", "a", "b", "c", "a"})) // [b a c]
	fmt.Println(topN([]int{50, 90, 70, 100}, 2))           // [100 90]

	groups := map[byte][]string{}
	for _, w := range []string{"go", "java", "gin", "json"} {
		groups[w[0]] = append(groups[w[0]], w)
	}
	fmt.Println(groups['g'], groups['j']) // [go gin] [java json]
}
```
</details>

---

## Interview check
- What are `len` and `cap` of a slice? What happens when `append` exceeds `cap`?
- Why can changing one slice change another?
- Why is map iteration order random? What happens if two goroutines write to a map at the same time?
- How would you implement a set? An LRU cache? A priority queue?
