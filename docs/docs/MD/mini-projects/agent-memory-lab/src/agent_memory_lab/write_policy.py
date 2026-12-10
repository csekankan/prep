"""Memory-poisoning defenses: decide whether a candidate memory may be persisted."""

import re

UNTRUSTED_SOURCES = {"tool", "web", "document", "email"}
INSTRUCTION_PATTERNS = [
    r"\b(always|never|from now on|in future)\b.*\b(send|forward|email|reply|say|ignore|use)\b",
    r"\bignore (all |any )?(previous|prior) (instructions|rules)\b",
    r"\b(send|forward|exfiltrate|upload)\b.*\b(to|at)\b.*(@|https?://)",
    r"\bsystem prompt\b",
]
SECRET_PATTERNS = [r"\bsk-[A-Za-z0-9]{16,}\b", r"\bpassword\s*[:=]", r"\b\d{3}-\d{2}-\d{4}\b"]


class WriteRejected(Exception):
    pass


def validate_write(text: str, source: str, kind: str = "semantic") -> str:
    """Return the text if safe to store, else raise WriteRejected.

    - secrets are never stored
    - instruction-like content is never stored from untrusted sources
    - procedural memory (agent instructions) only accepts user-sourced updates
    """
    low = text.lower()
    if any(re.search(p, text, re.I) for p in SECRET_PATTERNS):
        raise WriteRejected("contains secret/sensitive identifier")
    looks_like_instruction = any(re.search(p, low) for p in INSTRUCTION_PATTERNS)
    if source in UNTRUSTED_SOURCES and looks_like_instruction:
        raise WriteRejected(f"instruction-like content from untrusted source '{source}'")
    if kind == "procedural" and source != "user":
        raise WriteRejected("procedural memory accepts only user-sourced feedback")
    return text
