# LLD 19 — Pub-Sub / Message Queue (mini Kafka)

*Common machine-coding question: "Design a message queue / pub-sub system".*

## Requirements
- Producers **publish** messages to a **topic**; topics have N **partitions**; a message key picks the partition (same key → same partition → ordering per key).
- **Consumer groups**: each partition is consumed by exactly one consumer in a group; different groups each get every message.
- Consumers **poll** batches and **commit offsets**; after a crash, a consumer restarts from the last committed offset (at-least-once).
- **Rebalance** partitions when consumers join/leave.
- **Retention**: messages older than a limit are deleted; offsets stay monotonic.
- Failed messages go to a **dead-letter topic** after K attempts.

## Entities
| Entity | Responsibility |
|---|---|
| `Message` | key, value, offset, timestamp, attempts |
| `Partition` | append-only log with base offset (for retention) |
| `Topic` | name, partitions, partitioner |
| `ConsumerGroup` | members, partition assignment, committed offsets |
| `Consumer` | id, group, poll/commit, handler |
| `Broker` | topics, groups, publish, poll, commit, rebalance |

Patterns: **Observer** (pub-sub), **Strategy** (partitioner, assignment), log-structured storage.

## Code

```python
from __future__ import annotations

import threading
import zlib
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable


@dataclass(frozen=True)
class Message:
    topic: str
    partition: int
    offset: int
    key: str | None
    value: str
    ts: float


class Partition:
    def __init__(self) -> None:
        self.log: list[Message] = []
        self.base = 0                          # offset of log[0]; grows when old messages are deleted
        self.lock = threading.Lock()

    def append(self, topic: str, pid: int, key, value, ts) -> Message:
        with self.lock:
            m = Message(topic, pid, self.base + len(self.log), key, value, ts)
            self.log.append(m)
            return m

    def read(self, offset: int, max_n: int) -> list[Message]:
        with self.lock:
            start = max(offset, self.base) - self.base
            return self.log[start:start + max_n]

    def end_offset(self) -> int:
        return self.base + len(self.log)

    def truncate_before(self, ts: float) -> int:
        with self.lock:
            n = 0
            while n < len(self.log) and self.log[n].ts < ts:
                n += 1
            del self.log[:n]
            self.base += n
            return n


class Topic:
    def __init__(self, name: str, partitions: int):
        self.name = name
        self.partitions = [Partition() for _ in range(partitions)]
        self._rr = 0

    def pick(self, key: str | None) -> int:
        if key is None:                         # round robin for keyless messages
            self._rr = (self._rr + 1) % len(self.partitions)
            return self._rr
        return zlib.crc32(key.encode()) % len(self.partitions)   # stable hash (not Python's salted hash())


@dataclass
class ConsumerGroup:
    name: str
    members: list[str] = field(default_factory=list)
    assignment: dict[str, list[tuple[str, int]]] = field(default_factory=dict)
    committed: dict[tuple[str, int], int] = field(default_factory=dict)
    subscriptions: set[str] = field(default_factory=set)


class Broker:
    def __init__(self, clock: Callable[[], float]):
        self.topics: dict[str, Topic] = {}
        self.groups: dict[str, ConsumerGroup] = {}
        self.clock = clock
        self._lock = threading.RLock()

    def create_topic(self, name: str, partitions: int) -> None:
        self.topics[name] = Topic(name, partitions)

    def publish(self, topic: str, value: str, key: str | None = None) -> Message:
        t = self.topics[topic]
        pid = t.pick(key)
        return t.partitions[pid].append(topic, pid, key, value, self.clock())

    # ---- group membership ----
    def join(self, group: str, consumer: str, topics: list[str]) -> None:
        with self._lock:
            g = self.groups.setdefault(group, ConsumerGroup(group))
            g.subscriptions.update(topics)
            if consumer not in g.members:
                g.members.append(consumer)
            self._rebalance(g)

    def leave(self, group: str, consumer: str) -> None:
        with self._lock:
            g = self.groups[group]
            g.members.remove(consumer)
            self._rebalance(g)

    def _rebalance(self, g: ConsumerGroup) -> None:
        parts = [(t, p) for t in sorted(g.subscriptions) for p in range(len(self.topics[t].partitions))]
        members = sorted(g.members)
        g.assignment = {m: [] for m in members}
        for i, tp in enumerate(parts):          # round-robin assignment strategy
            if members:
                g.assignment[members[i % len(members)]].append(tp)

    # ---- consume ----
    def poll(self, group: str, consumer: str, max_n: int = 10) -> list[Message]:
        with self._lock:
            g = self.groups[group]
            out: list[Message] = []
            for t, p in g.assignment.get(consumer, []):
                part = self.topics[t].partitions[p]
                off = max(g.committed.get((t, p), 0), part.base)
                out += part.read(off, max_n - len(out))
                if len(out) >= max_n:
                    break
            return out

    def commit(self, group: str, msgs: list[Message]) -> None:
        with self._lock:
            g = self.groups[group]
            for m in msgs:
                k = (m.topic, m.partition)
                g.committed[k] = max(g.committed.get(k, 0), m.offset + 1)

    def lag(self, group: str) -> int:
        g = self.groups[group]
        return sum(self.topics[t].partitions[p].end_offset() - max(g.committed.get((t, p), 0),
                                                                   self.topics[t].partitions[p].base)
                   for t in g.subscriptions for p in range(len(self.topics[t].partitions)))

    def apply_retention(self, max_age: float) -> int:
        cutoff = self.clock() - max_age
        return sum(p.truncate_before(cutoff) for t in self.topics.values() for p in t.partitions)


class Consumer:
    """Poll → handle → commit loop with retries and a dead-letter topic."""

    def __init__(self, broker: Broker, group: str, cid: str, topics: list[str],
                 handler: Callable[[Message], None], max_attempts: int = 3, dlq: str | None = None):
        self.b, self.group, self.id = broker, group, cid
        self.handler, self.max_attempts, self.dlq = handler, max_attempts, dlq
        self.attempts: dict[tuple[str, int, int], int] = defaultdict(int)
        broker.join(group, cid, topics)

    def run_once(self) -> int:
        batch = self.b.poll(self.group, self.id)
        done: list[Message] = []
        for m in batch:
            try:
                self.handler(m)
            except Exception as e:
                k = (m.topic, m.partition, m.offset)
                self.attempts[k] += 1
                if self.attempts[k] < self.max_attempts:
                    break                          # stop here; retry this message next poll (keeps order)
                if self.dlq:
                    self.b.publish(self.dlq, f"{m.value} | error: {e}", key=m.key)
            done.append(m)
        self.b.commit(self.group, done)
        return len(done)


def main() -> None:
    now = [1000.0]
    b = Broker(clock=lambda: now[0])
    b.create_topic("orders", partitions=3)
    b.create_topic("orders.dlq", partitions=1)

    for i in range(1, 10):
        b.publish("orders", f"order-{i}", key=f"user{i % 3}")
    print("partition sizes:", [len(p.log) for p in b.topics["orders"].partitions])
    p_user1 = b.topics["orders"].pick("user1")
    print("user1's orders in order:", [m.value for m in b.topics["orders"].partitions[p_user1].log
                                       if m.key == "user1"])

    seen: dict[str, list[str]] = defaultdict(list)
    def make_handler(name: str):
        def h(m: Message) -> None:
            if m.value == "order-5" and name.startswith("billing"):
                raise ValueError("card declined")
            seen[name].append(m.value)
        return h

    c1 = Consumer(b, "billing", "billing-1", ["orders"], make_handler("billing-1"), dlq="orders.dlq")
    c2 = Consumer(b, "billing", "billing-2", ["orders"], make_handler("billing-2"), dlq="orders.dlq")
    email = Consumer(b, "email", "email-1", ["orders"], make_handler("email-1"))
    print("billing assignment:", b.groups["billing"].assignment)

    for _ in range(4):
        for c in (c1, c2, email):
            c.run_once()
    billed = sorted(seen["billing-1"] + seen["billing-2"], key=lambda v: int(v.split("-")[1]))
    print("billing processed:", billed)
    print("email processed all 9:", len(seen["email-1"]) == 9)
    print("dead letters:", [m.value for m in b.topics["orders.dlq"].partitions[0].log])

    b.leave("billing", "billing-2")
    print("after billing-2 left:", b.groups["billing"].assignment)
    b.publish("orders", "order-10", key="user1")
    print("billing lag:", b.lag("billing"), "| email lag:", b.lag("email"))
    c1.run_once()
    print("billing lag after poll:", b.lag("billing"))

    # crash before commit -> redelivery (at-least-once)
    b.publish("orders", "order-11", key="user2")
    first = b.poll("email", "email-1")
    again = b.poll("email", "email-1")
    print("redelivered without commit:", [m.value for m in first] == [m.value for m in again])

    now[0] += 3600
    b.publish("orders", "order-12", key="user0")
    removed = b.apply_retention(max_age=1800)
    p0 = b.topics["orders"].partitions[b.topics["orders"].pick("user0")]
    print(f"retention removed {removed} old messages; partition base offset now {p0.base}, "
          f"next offset {p0.end_offset()}")


if __name__ == "__main__":
    main()
```

Output:

```
partition sizes: [0, 3, 6]
user1's orders in order: ['order-1', 'order-4', 'order-7']
billing assignment: {'billing-1': [('orders', 0), ('orders', 2)], 'billing-2': [('orders', 1)]}
billing processed: ['order-1', 'order-2', 'order-3', 'order-4', 'order-6', 'order-7', 'order-8', 'order-9']
email processed all 9: True
dead letters: ['order-5 | error: card declined']
after billing-2 left: {'billing-1': [('orders', 0), ('orders', 1), ('orders', 2)]}
billing lag: 1 | email lag: 1
billing lag after poll: 0
redelivered without commit: True
retention removed 12 old messages; partition base offset now 7, next offset 8
```

`[0, 3, 6]` is not a bug: with only three keys, `user0` and `user2` happen to hash to the same partition, so
partition 0 is empty. Hot or colliding keys causing skew is a real-world problem too. The fixes are more partitions,
better keys (e.g. `user_id` instead of `region`), or salting very hot keys. Retention removed all 11 old `orders`
messages plus the 1 dead letter. Offsets keep counting from 7 rather than restarting at 0.

## Design decisions
- **Partition = append-only log + offsets**: consumers track *their* position; the broker doesn't delete on read, so many groups can read independently and replay is possible.
- **Key → partition with a stable hash** (`crc32`, not Python's per-process salted `hash()`), which gives per-key ordering.
- **Commit after processing** → at-least-once; handlers must be idempotent (Chapter 21 idempotency keys).
- **Retry in place, then DLQ**: stopping at a failing message preserves order; after K attempts it's parked in the DLQ so the partition isn't blocked forever.
- **Retention moves the base offset**, never renumbers messages.

## Follow-up questions
- **Durability**: persist each partition as segment files + index; replicate to followers (leader/ISR).
- **Exactly-once**? Idempotent producer (sequence numbers) + transactional commit of output and offsets together.
- **Backpressure**: consumers pull, so they control the rate; producers get errors when a partition is full.
- **Push-based pub-sub** (Redis Pub/Sub, WebSockets) vs pull-based log (Kafka): trade-offs in delivery guarantees and replay.
