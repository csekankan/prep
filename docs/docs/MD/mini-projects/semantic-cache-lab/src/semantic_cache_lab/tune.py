from collections.abc import Callable, Iterable
from dataclasses import dataclass

from semantic_cache_lab.embed import cosine, embed


@dataclass
class ThresholdPoint:
    threshold: float
    precision: float  # of cache hits, how many were truly the same question
    recall: float     # of true paraphrases, how many would hit
    false_hits: int   # wrong answers served: the dangerous number


def sweep_thresholds(pairs: Iterable[tuple[str, str, bool]],
                     thresholds: Iterable[float] = (0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95),
                     embedder: Callable[[str], list[float]] = embed) -> list[ThresholdPoint]:
    """pairs: (question_a, question_b, same_intent). Returns one point per threshold."""
    scored = [(cosine(embedder(a), embedder(b)), same) for a, b, same in pairs]
    positives = sum(1 for _, same in scored if same)
    out = []
    for t in thresholds:
        tp = sum(1 for s, same in scored if s >= t and same)
        fp = sum(1 for s, same in scored if s >= t and not same)
        out.append(ThresholdPoint(t, tp / (tp + fp) if tp + fp else 1.0,
                                  tp / positives if positives else 0.0, fp))
    return out


def pick_threshold(points: list[ThresholdPoint], min_precision: float = 0.99) -> ThresholdPoint:
    """Lowest threshold (most hits) whose precision meets the bar."""
    ok = [p for p in points if p.precision >= min_precision]
    return min(ok, key=lambda p: p.threshold) if ok else max(points, key=lambda p: p.threshold)
