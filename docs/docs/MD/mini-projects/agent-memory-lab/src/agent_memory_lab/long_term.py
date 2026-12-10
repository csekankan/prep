"""Namespaced long-term memory store (LangGraph Store / Mem0 vector store, in miniature)."""

import hashlib
import math
import re
import time
import uuid
from dataclasses import dataclass, field

STOP = set("a an the is are was were i my me you your of to in on for and or with what do does it this that".split())


def embed(text: str, dims: int = 2048) -> list[float]:
    vec = [0.0] * dims
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        w = w[:-1] if len(w) > 4 and w.endswith("s") else w
        h = int(hashlib.md5(w.encode()).hexdigest(), 16)
        vec[h % dims] += 1.0
    n = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / n for v in vec]


@dataclass
class Item:
    id: str
    namespace: tuple[str, ...]
    text: str
    metadata: dict
    vector: list[float]
    created_at: float = field(default_factory=time.time)


@dataclass
class Hit:
    item: Item
    score: float


class MemoryStore:
    def __init__(self) -> None:
        self._items: dict[str, Item] = {}

    def put(self, namespace: tuple[str, ...], text: str, **metadata) -> str:
        if not namespace or not all(namespace):
            raise ValueError("namespace must be non-empty (e.g. ('memories', user_id))")
        item_id = str(uuid.uuid4())
        self._items[item_id] = Item(item_id, namespace, text, metadata, embed(text))
        return item_id

    def search(self, namespace: tuple[str, ...], query: str, k: int = 3, min_score: float = 0.1) -> list[Hit]:
        q = embed(query)
        hits = [Hit(it, sum(a * b for a, b in zip(q, it.vector)))
                for it in self._items.values() if it.namespace[: len(namespace)] == namespace]
        return sorted([h for h in hits if h.score >= min_score], key=lambda h: -h.score)[:k]

    def delete_namespace(self, prefix: tuple[str, ...]) -> int:
        doomed = [i for i, it in self._items.items() if it.namespace[: len(prefix)] == prefix]
        for i in doomed:
            del self._items[i]
        return len(doomed)

    def __len__(self) -> int:
        return len(self._items)
