import math


def count_tokens(text: str) -> int:
    """Rough estimate (~4 chars per token). Swap for tiktoken in real code."""
    return max(1, math.ceil(len(text) / 4)) if text else 0


def message_tokens(msg: dict) -> int:
    return count_tokens(msg.get("content", "")) + 4  # per-message overhead
