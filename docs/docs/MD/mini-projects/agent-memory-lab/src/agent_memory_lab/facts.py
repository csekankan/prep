"""Mem0-style semantic memory: reconcile new facts against existing ones (ADD/UPDATE/DELETE/NOOP)."""

import time
from dataclasses import dataclass, field
from enum import Enum


class Op(str, Enum):
    ADD = "ADD"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    NOOP = "NOOP"


@dataclass(frozen=True)
class Fact:
    subject: str     # usually the user
    predicate: str   # e.g. "diet", "city"
    value: str | None  # None means "no longer true"
    source: str = "user"


@dataclass
class HistoryEvent:
    op: Op
    key: tuple[str, str]
    old: str | None
    new: str | None
    ts: float = field(default_factory=time.time)


class FactMemory:
    def __init__(self) -> None:
        self._facts: dict[tuple[str, str, str], str] = {}  # (user, subject, predicate) -> value
        self.history: dict[str, list[HistoryEvent]] = {}

    def decide(self, user: str, fact: Fact) -> Op:
        current = self._facts.get((user, fact.subject, fact.predicate))
        if fact.value is None:
            return Op.DELETE if current is not None else Op.NOOP
        if current is None:
            return Op.ADD
        return Op.NOOP if current.strip().lower() == fact.value.strip().lower() else Op.UPDATE

    def apply(self, user: str, facts: list[Fact]) -> list[Op]:
        ops = []
        for f in facts:
            op = self.decide(user, f)
            key = (user, f.subject, f.predicate)
            old = self._facts.get(key)
            if op in (Op.ADD, Op.UPDATE):
                self._facts[key] = f.value
            elif op == Op.DELETE:
                del self._facts[key]
            if op != Op.NOOP:
                self.history.setdefault(user, []).append(HistoryEvent(op, (f.subject, f.predicate), old, f.value))
            ops.append(op)
        return ops

    def profile(self, user: str) -> dict[str, str]:
        return {f"{s}.{p}": v for (u, s, p), v in self._facts.items() if u == user}

    def forget_user(self, user: str) -> int:
        doomed = [k for k in self._facts if k[0] == user]
        for k in doomed:
            del self._facts[k]
        self.history.pop(user, None)
        return len(doomed)
