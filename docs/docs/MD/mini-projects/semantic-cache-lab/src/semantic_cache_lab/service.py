import threading
from collections.abc import Callable
from dataclasses import dataclass, field

from semantic_cache_lab.budget import TokenBudget
from semantic_cache_lab.cache import ExactCache, SemanticCache, exact_key


@dataclass
class LLMResponse:
    text: str
    tokens: int


@dataclass
class ServiceStats:
    exact_hits: int = 0
    semantic_hits: int = 0
    misses: int = 0
    llm_calls: int = 0
    tokens_spent: int = 0
    tokens_saved: int = 0
    rejected_writes: int = 0
    budget_denials: int = 0

    @property
    def hit_rate(self) -> float:
        total = self.exact_hits + self.semantic_hits + self.misses
        return (self.exact_hits + self.semantic_hits) / total if total else 0.0


class BudgetExceeded(Exception):
    pass


@dataclass
class CachedLLMService:
    """exact cache -> semantic cache -> single-flight LLM call -> safe write-back."""

    llm: Callable[[str], LLMResponse]
    exact: ExactCache
    semantic: SemanticCache
    budget: TokenBudget | None = None
    is_safe: Callable[[str], bool] = lambda text: True
    model: str = "gpt-4o-mini"
    prompt_version: str = "v1"
    index_version: str = "v1"
    estimated_tokens: int = 500
    stats: ServiceStats = field(default_factory=ServiceStats)
    _token_cost: dict[str, int] = field(default_factory=dict)
    _locks: dict[str, threading.Lock] = field(default_factory=dict)
    _locks_guard: threading.Lock = field(default_factory=threading.Lock)

    def _lock_for(self, key: str) -> threading.Lock:
        with self._locks_guard:
            return self._locks.setdefault(key, threading.Lock())

    def ask(self, prompt: str, *, tenant: str, user: str, personal: bool = False) -> str:
        key = exact_key(model=self.model, messages=[{"role": "user", "content": prompt}], temperature=0,
                        prompt_version=f"{self.prompt_version}:{self.index_version}",
                        tenant=f"{tenant}:{user}" if personal else tenant)
        if (hit := self.exact.get(key)) is not None:
            self.stats.exact_hits += 1
            self.stats.tokens_saved += self._token_cost.get(key, 0)
            return hit
        if not personal and (sh := self.semantic.check(prompt, tenant=tenant, index_version=self.index_version)):
            self.stats.semantic_hits += 1
            self.stats.tokens_saved += self.estimated_tokens
            return sh.response

        # Single-flight: concurrent identical misses wait for one LLM call (stampede protection).
        with self._lock_for(key):
            if (hit := self.exact.get(key)) is not None:
                self.stats.exact_hits += 1
                return hit
            if self.budget and not self.budget.allow(user, self.estimated_tokens):
                self.stats.budget_denials += 1
                raise BudgetExceeded(f"daily token budget exhausted for {user}")
            self.stats.misses += 1
            resp = self.llm(prompt)
            self.stats.llm_calls += 1
            self.stats.tokens_spent += resp.tokens
            if self.budget:
                self.budget.charge(user, resp.tokens)
            if not self.is_safe(resp.text):
                self.stats.rejected_writes += 1
                return resp.text
            self.exact.set(key, resp.text)
            self._token_cost[key] = resp.tokens
            if not personal:
                self.semantic.store(prompt, resp.text, tenant=tenant, index_version=self.index_version)
            return resp.text
