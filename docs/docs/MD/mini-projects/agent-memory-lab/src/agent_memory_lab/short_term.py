"""Short-term (working) memory strategies. Messages are dicts: {"role", "content", ...}."""

from collections.abc import Callable
from dataclasses import dataclass, field

from agent_memory_lab.tokens import message_tokens


def _drop_orphan_tools(messages: list[dict]) -> list[dict]:
    """A window must not start with tool results whose assistant tool-call was trimmed away."""
    i = 0
    while i < len(messages) and messages[i]["role"] == "tool":
        i += 1
    return messages[i:]


@dataclass
class BufferMemory:
    messages: list[dict] = field(default_factory=list)

    def add(self, role: str, content: str, **extra) -> None:
        self.messages.append({"role": role, "content": content, **extra})

    def context(self) -> list[dict]:
        return list(self.messages)


@dataclass
class WindowMemory(BufferMemory):
    k: int = 10

    def context(self) -> list[dict]:
        return _drop_orphan_tools(self.messages[-self.k:])


@dataclass
class TokenBufferMemory(BufferMemory):
    max_tokens: int = 1000

    def context(self) -> list[dict]:
        out, total = [], 0
        for msg in reversed(self.messages):
            t = message_tokens(msg)
            if total + t > self.max_tokens:
                break
            out.append(msg)
            total += t
        return _drop_orphan_tools(list(reversed(out)))


@dataclass
class SummaryMemory(BufferMemory):
    """When history exceeds `trigger` messages, fold older ones into a running summary, keep last `keep`."""

    summarizer: Callable[[str, list[dict]], str] = lambda summary, msgs: summary
    trigger: int = 8
    keep: int = 4
    summary: str = ""
    summarize_calls: int = 0

    def add(self, role: str, content: str, **extra) -> None:
        super().add(role, content, **extra)
        if len(self.messages) > self.trigger:
            cut = len(self.messages) - self.keep
            while cut > 0 and self.messages[cut]["role"] == "tool":
                cut -= 1  # keep the assistant tool-call together with its results
            if cut == 0:
                return
            old, self.messages = self.messages[:cut], self.messages[cut:]
            self.summary = self.summarizer(self.summary, old)
            self.summarize_calls += 1

    def context(self) -> list[dict]:
        head = [{"role": "system", "content": f"Conversation summary: {self.summary}"}] if self.summary else []
        return head + list(self.messages)
