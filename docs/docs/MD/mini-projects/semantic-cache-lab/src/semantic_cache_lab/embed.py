"""Deterministic hashed bag-of-words embeddings: a stand-in for a real embedding model."""

import hashlib
import math
import re

STOP = set(
    "a an the is are was were be do does did of to in on for and or with what whats how can i you your "
    "my me we our it this that please tell about there".split()
)
SYNONYMS = {"refunds": "refund", "refunded": "refund", "money": "refund", "back": "",
            "cancellation": "cancel", "cancelling": "cancel", "work": "policy", "works": "policy",
            "rules": "policy", "subscriptions": "subscription", "orders": "order"}


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower().replace("'", "")):
        w = SYNONYMS.get(w, w)
        if w and w not in STOP:
            out.append(w[:-1] if len(w) > 4 and w.endswith("s") else w)
    return out


def embed(text: str, dims: int = 256) -> list[float]:
    vec = [0.0] * dims
    for t in tokens(text):
        h = int(hashlib.md5(t.encode()).hexdigest(), 16)
        vec[h % dims] += 1.0 if (h >> 8) & 1 else -1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))
