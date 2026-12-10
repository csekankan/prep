"""Policy-as-code: a reviewable dict/YAML structure plus a tiny safe condition language (no eval)."""

import operator
import re
from dataclasses import dataclass, field


class PolicyError(ValueError):
    pass


OPS = {
    ">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le,
    "==": operator.eq, "!=": operator.ne,
    "contains": lambda a, b: b in a,
    "endswith": lambda a, b: str(a).endswith(b),
    "not_endswith": lambda a, b: not str(a).endswith(b),
}
COND = re.compile(r"^args\.(\w+)\s+(>=|<=|==|!=|>|<|contains|not_endswith|endswith)\s+(.+)$")


def _literal(raw: str):
    raw = raw.strip()
    if raw[:1] in "'\"" and raw[-1:] == raw[:1]:
        return raw[1:-1]
    try:
        return float(raw) if "." in raw else int(raw)
    except ValueError:
        return raw


@dataclass(frozen=True)
class Condition:
    """e.g. 'args.amount > 100' or 'args.to not_endswith @acme.com'."""

    field: str
    op: str
    value: object

    @classmethod
    def parse(cls, expr: str) -> "Condition":
        m = COND.match(expr.strip())
        if not m:
            raise PolicyError(f"bad condition: {expr!r}")
        return cls(m.group(1), m.group(2), _literal(m.group(3)))

    def matches(self, args: dict) -> bool:
        if self.field not in args:
            return True  # missing data is treated as risky
        try:
            return bool(OPS[self.op](args[self.field], self.value))
        except TypeError:
            return True


@dataclass(frozen=True)
class ToolRule:
    roles: frozenset[str] = frozenset()
    deny: bool = False
    approval_if: Condition | None = None
    approver_roles: frozenset[str] = frozenset()
    cost_usd: float = 0.0


@dataclass
class Policy:
    version: str
    tools: dict[str, ToolRule]
    max_tool_calls_per_run: int = 20
    max_cost_usd_per_run: float = 1.0
    redact_fields: frozenset[str] = frozenset()
    killed_tools: set[str] = field(default_factory=set)
    global_kill: bool = False

    @classmethod
    def from_dict(cls, d: dict) -> "Policy":
        tools = {}
        for name, rule in d.get("tools", {}).items():
            unknown = set(rule) - {"roles", "deny", "require_approval_if", "approver_roles", "cost_usd"}
            if unknown:
                raise PolicyError(f"{name}: unknown keys {unknown}")
            cond = Condition.parse(rule["require_approval_if"]) if "require_approval_if" in rule else None
            if cond and not rule.get("approver_roles"):
                raise PolicyError(f"{name}: approval rule needs approver_roles")
            tools[name] = ToolRule(frozenset(rule.get("roles", [])), bool(rule.get("deny", False)), cond,
                                   frozenset(rule.get("approver_roles", [])), float(rule.get("cost_usd", 0.0)))
        b = d.get("budgets", {})
        return cls(version=str(d.get("version", "unversioned")), tools=tools,
                   max_tool_calls_per_run=int(b.get("max_tool_calls_per_run", 20)),
                   max_cost_usd_per_run=float(b.get("max_cost_usd_per_run", 1.0)),
                   redact_fields=frozenset(d.get("redact_fields", [])))
