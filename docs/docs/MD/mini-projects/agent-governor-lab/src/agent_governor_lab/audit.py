"""Append-only, hash-chained audit log: editing or deleting any entry breaks verification."""

import hashlib
import json
import re
import time
from collections.abc import Callable

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
GENESIS = "0" * 64


def _fingerprint(value: object) -> str:
    return "sha256:" + hashlib.sha256(str(value).encode()).hexdigest()[:12]


def redact(args: dict, fields: frozenset[str]) -> dict:
    out = {}
    for k, v in args.items():
        if k in fields:
            out[k] = _fingerprint(v)
        elif isinstance(v, str):
            out[k] = EMAIL.sub(lambda m: _fingerprint(m.group(0)), v)
        else:
            out[k] = v
    return out


class AuditLog:
    def __init__(self, clock: Callable[[], float] = time.time):
        self.clock = clock
        self._entries: list[dict] = []

    @staticmethod
    def _hash(prev: str, body: dict) -> str:
        return hashlib.sha256((prev + json.dumps(body, sort_keys=True, default=str)).encode()).hexdigest()

    def append(self, event: str, **data) -> dict:
        prev = self._entries[-1]["hash"] if self._entries else GENESIS
        body = {"seq": len(self._entries), "ts": self.clock(), "event": event, **data}
        entry = {**body, "prev_hash": prev, "hash": self._hash(prev, body)}
        self._entries.append(entry)
        return entry

    def entries(self, event: str | None = None) -> list[dict]:
        return [dict(e) for e in self._entries if event is None or e["event"] == event]

    def verify(self) -> tuple[bool, int | None]:
        prev = GENESIS
        for i, e in enumerate(self._entries):
            body = {k: v for k, v in e.items() if k not in ("prev_hash", "hash")}
            if e["seq"] != i or e["prev_hash"] != prev or e["hash"] != self._hash(prev, body):
                return False, i
            prev = e["hash"]
        return True, None
