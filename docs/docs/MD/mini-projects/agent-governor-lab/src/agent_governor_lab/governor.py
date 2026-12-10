"""Policy enforcement point (PEP): every tool call goes through decide -> audit -> execute/hold/deny."""

import uuid
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

from agent_governor_lab.audit import AuditLog, redact
from agent_governor_lab.engine import Decision, PolicyEngine


@dataclass(frozen=True)
class User:
    id: str
    roles: frozenset[str]


@dataclass
class RunState:
    user: User
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    tool_calls: int = 0
    cost_usd: float = 0.0


@dataclass
class ToolOutcome:
    status: str  # ok | denied | pending | error
    content: str
    approval_id: str | None = None


@dataclass
class _Pending:
    run: RunState
    tool: str
    args: dict
    resolved: bool = False


class ApprovalError(Exception):
    pass


class GovernedExecutor:
    def __init__(self, tools: dict[str, Callable[..., str]], engine: PolicyEngine, audit: AuditLog):
        self.tools, self.engine, self.audit = tools, engine, audit
        self._pending: dict[str, _Pending] = {}
        self.decisions: Counter = Counter()

    @property
    def policy(self):
        return self.engine.policy

    def _log(self, event: str, run: RunState, tool: str, args: dict, **extra) -> None:
        self.audit.append(event, run_id=run.run_id, user=run.user.id, tool=tool,
                          args=redact(args, self.policy.redact_fields), policy_version=self.policy.version, **extra)

    def _decide(self, run: RunState, tool: str, args: dict):
        d = self.engine.decide(roles=set(run.user.roles), tool=tool, args=args,
                               tool_calls=run.tool_calls, cost_usd=run.cost_usd)
        self.decisions[d.decision.value] += 1
        return d

    def _run_tool(self, run: RunState, tool: str, args: dict) -> ToolOutcome:
        run.tool_calls += 1
        run.cost_usd += self.policy.tools[tool].cost_usd
        try:
            result = self.tools[tool](**args)
        except Exception as e:  # tool errors go back to the model, not up the stack
            self._log("tool_error", run, tool, args, error=type(e).__name__)
            return ToolOutcome("error", f"Tool {tool} failed: {type(e).__name__}")
        self._log("tool_executed", run, tool, args)
        return ToolOutcome("ok", str(result))

    def execute(self, run: RunState, tool: str, args: dict) -> ToolOutcome:
        d = self._decide(run, tool, args)
        self._log("decision", run, tool, args, decision=d.decision.value, reason=d.reason)
        if d.decision == Decision.DENY:
            return ToolOutcome("denied", f"Action '{tool}' denied by policy: {d.reason}")
        if d.decision == Decision.REQUIRE_APPROVAL:
            approval_id = uuid.uuid4().hex[:10]
            self._pending[approval_id] = _Pending(run, tool, dict(args))
            return ToolOutcome("pending", f"Action '{tool}' awaiting human approval ({d.reason})", approval_id)
        return self._run_tool(run, tool, args)

    def _take(self, approval_id: str, approver: User) -> _Pending:
        p = self._pending.get(approval_id)
        if p is None or p.resolved:
            raise ApprovalError("unknown or already resolved approval")
        if approver.id == p.run.user.id:
            raise ApprovalError("separation of duties: requester cannot approve own action")
        if not (approver.roles & self.policy.tools[p.tool].approver_roles):
            raise ApprovalError(f"{approver.id} lacks an approver role for {p.tool}")
        p.resolved = True
        return p

    def approve(self, approval_id: str, approver: User) -> ToolOutcome:
        p = self._take(approval_id, approver)
        self._log("approved", p.run, p.tool, p.args, approver=approver.id)
        recheck = self._decide(p.run, p.tool, p.args)  # state may have changed while waiting
        if recheck.decision == Decision.DENY:
            self._log("decision", p.run, p.tool, p.args, decision="deny", reason=recheck.reason)
            return ToolOutcome("denied", f"Approved, but now denied: {recheck.reason}")
        return self._run_tool(p.run, p.tool, p.args)

    def reject(self, approval_id: str, approver: User, reason: str) -> ToolOutcome:
        p = self._take(approval_id, approver)
        self._log("rejected", p.run, p.tool, p.args, approver=approver.id, reason=reason)
        return ToolOutcome("denied", f"Rejected by reviewer: {reason}")

    def kill(self, tool: str | None = None) -> None:
        if tool is None:
            self.policy.global_kill = True
        else:
            self.policy.killed_tools.add(tool)
        self.audit.append("kill_switch", tool=tool or "*")
