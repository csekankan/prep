"""Memory routing: decide which memories a turn needs instead of querying everything."""

import re
from enum import Enum


class MemoryKind(str, Enum):
    PROFILE = "profile"     # semantic facts about the user
    EPISODIC = "episodic"   # past interactions / outcomes
    RECENT = "recent"       # short-term window only


EPISODIC_CUES = r"\b(last time|before|previously|earlier|again|yesterday|remember when|we discussed)\b"
PROFILE_CUES = r"\b(my|i prefer|i like|i am|i'm|for me|recommend|suggest)\b"


def route(query: str) -> set[MemoryKind]:
    kinds = {MemoryKind.RECENT}
    low = query.lower()
    if re.search(EPISODIC_CUES, low):
        kinds.add(MemoryKind.EPISODIC)
    if re.search(PROFILE_CUES, low):
        kinds.add(MemoryKind.PROFILE)
    return kinds
