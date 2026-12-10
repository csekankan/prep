import threading
import time
from collections import defaultdict
from collections.abc import Callable

from semantic_cache_lab.clock import system_clock


class TokenBudget:
    """Per-user daily token budget (Redis equivalent: INCRBY tok:{user}:{yyyymmdd} + EXPIRE)."""

    def __init__(self, daily_limit: int, clock: Callable[[], float] = system_clock):
        self.daily_limit, self.clock = daily_limit, clock
        self._used: dict[tuple[str, str], int] = defaultdict(int)
        self._lock = threading.Lock()

    def _day(self) -> str:
        return time.strftime("%Y%m%d", time.gmtime(self.clock()))

    def remaining(self, user: str) -> int:
        return max(self.daily_limit - self._used[(user, self._day())], 0)

    def allow(self, user: str, estimated_tokens: int) -> bool:
        return self.remaining(user) >= estimated_tokens

    def charge(self, user: str, tokens: int) -> int:
        with self._lock:
            key = (user, self._day())
            self._used[key] += tokens
            return self._used[key]
