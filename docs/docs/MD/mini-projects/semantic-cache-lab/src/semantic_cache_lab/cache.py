import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass

from semantic_cache_lab.clock import system_clock
from semantic_cache_lab.embed import cosine, embed


def exact_key(*, model: str, messages: list[dict], temperature: float, prompt_version: str,
              tenant: str, tools: list[str] | None = None) -> str:
    """Everything that can change the output must be in the key, including the tenant."""
    blob = json.dumps({"m": model, "msgs": messages, "t": temperature, "pv": prompt_version,
                       "tenant": tenant, "tools": sorted(tools or [])}, sort_keys=True)
    return "llm:exact:" + hashlib.sha256(blob.encode()).hexdigest()


@dataclass
class _Entry:
    value: str
    expires_at: float


class ExactCache:
    def __init__(self, ttl: float = 3600, clock: Callable[[], float] = system_clock):
        self.ttl, self.clock = ttl, clock
        self._data: dict[str, _Entry] = {}

    def get(self, key: str) -> str | None:
        e = self._data.get(key)
        if e is None:
            return None
        if e.expires_at <= self.clock():
            del self._data[key]
            return None
        return e.value

    def set(self, key: str, value: str) -> None:
        self._data[key] = _Entry(value, self.clock() + self.ttl)


@dataclass
class SemanticEntry:
    prompt: str
    response: str
    vector: list[float]
    tenant: str
    index_version: str
    expires_at: float


@dataclass
class SemanticHit:
    prompt: str
    response: str
    similarity: float


class SemanticCache:
    """Linear-scan vector cache (a Redis/RedisVL index does the same with HNSW)."""

    def __init__(self, threshold: float = 0.85, ttl: float = 86400,
                 clock: Callable[[], float] = system_clock, embedder: Callable[[str], list[float]] = embed):
        self.threshold, self.ttl, self.clock, self.embedder = threshold, ttl, clock, embedder
        self._entries: list[SemanticEntry] = []

    def __len__(self) -> int:
        return len(self._entries)

    def check(self, prompt: str, *, tenant: str, index_version: str = "v1") -> SemanticHit | None:
        now = self.clock()
        self._entries = [e for e in self._entries if e.expires_at > now]
        q = self.embedder(prompt)
        best: SemanticHit | None = None
        for e in self._entries:
            if e.tenant != tenant or e.index_version != index_version:
                continue
            sim = cosine(q, e.vector)
            if sim >= self.threshold and (best is None or sim > best.similarity):
                best = SemanticHit(e.prompt, e.response, sim)
        return best

    def store(self, prompt: str, response: str, *, tenant: str, index_version: str = "v1") -> None:
        self._entries.append(SemanticEntry(prompt, response, self.embedder(prompt), tenant,
                                           index_version, self.clock() + self.ttl))

    def invalidate_tenant(self, tenant: str) -> int:
        before = len(self._entries)
        self._entries = [e for e in self._entries if e.tenant != tenant]
        return before - len(self._entries)
