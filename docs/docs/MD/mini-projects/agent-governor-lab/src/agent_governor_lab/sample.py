"""Sample support-agent policy and tools used by tests and the demo."""

POLICY = {
    "version": "2026-10-29.1",
    "tools": {
        "search_kb": {"cost_usd": 0.001},
        "get_order": {"roles": ["support", "support_lead"], "cost_usd": 0.001},
        "issue_refund": {"roles": ["support", "support_lead"], "require_approval_if": "args.amount > 100",
                         "approver_roles": ["support_lead"], "cost_usd": 0.01},
        "send_email": {"roles": ["support", "support_lead"], "require_approval_if": "args.to not_endswith @acme.com",
                       "approver_roles": ["support_lead"]},
        "delete_account": {"deny": True},
    },
    "budgets": {"max_tool_calls_per_run": 5, "max_cost_usd_per_run": 0.05},
    "redact_fields": ["card_number"],
}


def make_tools() -> dict:
    return {
        "search_kb": lambda query: f"KB results for {query!r}",
        "get_order": lambda order_id: f"Order {order_id}: delivered",
        "issue_refund": lambda order_id, amount: f"Refunded ${amount} for {order_id}",
        "send_email": lambda to, body: f"Email sent to {to}",
        "delete_account": lambda user_id: "deleted",
    }
