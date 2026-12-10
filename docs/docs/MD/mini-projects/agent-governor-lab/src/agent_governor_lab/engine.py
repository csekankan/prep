"""Policy decision point (PDP): pure function of policy + request + run state."""

from dataclasses import dataclass
from enum import Enum

from agent_governor_lab.policy import Policy


class Decision(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "require_approval"


@dataclass(frozen=True)
class PolicyDecision:
    decision: Decision
    reason: str
    policy_version: str


class PolicyEngine:
    def __init__(self, policy: Policy):
        self.policy = policy

    def _d(self, decision: Decision, reason: str) -> PolicyDecision:
        return PolicyDecision(decision, reason, self.policy.version)

    def decide(self, *, roles: set[str], tool: str, args: dict, tool_calls: int, cost_usd: float) -> PolicyDecision:
        p = self.policy
        if p.global_kill:
            return self._d(Decision.DENY, "global kill switch active")
        if tool in p.killed_tools:
            return self._d(Decision.DENY, f"kill switch active for {tool}")
        rule = p.tools.get(tool)
        if rule is None:
            return self._d(Decision.DENY, f"tool {tool} not in policy (default deny)")
        if rule.deny:
            return self._d(Decision.DENY, f"tool {tool} is denied by policy")
        if rule.roles and not (roles & rule.roles):
            return self._d(Decision.DENY, f"roles {sorted(roles)} not permitted for {tool}")
        if tool_calls >= p.max_tool_calls_per_run:
            return self._d(Decision.DENY, "tool call budget exhausted")
        if cost_usd + rule.cost_usd > p.max_cost_usd_per_run:
            return self._d(Decision.DENY, "cost budget exhausted")
        if rule.approval_if and rule.approval_if.matches(args):
            c = rule.approval_if
            return self._d(Decision.REQUIRE_APPROVAL, f"args.{c.field} {c.op} {c.value}")
        return self._d(Decision.ALLOW, "allowed")
