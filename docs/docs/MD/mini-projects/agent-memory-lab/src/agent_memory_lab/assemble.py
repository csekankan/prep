"""Assemble a prompt from memory slots, each with its own token budget."""

from dataclasses import dataclass

from agent_memory_lab.tokens import count_tokens, message_tokens


@dataclass
class ContextBudget:
    system: int = 300
    profile: int = 150
    episodic: int = 300
    recent: int = 1200


def _fit_lines(lines: list[str], budget: int) -> list[str]:
    out, used = [], 0
    for line in lines:
        t = count_tokens(line)
        if used + t > budget:
            break
        out.append(line)
        used += t
    return out


def build_context(*, system: str, profile: dict[str, str], episodes: list[str], recent: list[dict],
                  budget: ContextBudget = ContextBudget()) -> list[dict]:
    if count_tokens(system) > budget.system:
        raise ValueError("system prompt exceeds its budget")
    parts = [system]
    if prof := _fit_lines([f"- {k}: {v}" for k, v in profile.items()], budget.profile):
        parts.append("Known about the user:\n" + "\n".join(prof))
    if eps := _fit_lines(episodes, budget.episodic):
        parts.append("Relevant past episodes:\n" + "\n".join(eps))

    kept, used = [], 0
    for m in reversed(recent):
        t = message_tokens(m)
        if used + t > budget.recent:
            break
        kept.append(m)
        used += t
    return [{"role": "system", "content": "\n\n".join(parts)}] + list(reversed(kept))
