# LLD 05 — Splitwise (Expense Sharing)

*Matches HLD guide: `Part 3/35. Splitwise.pdf`*

## Requirements
- Users and **groups** of users.
- Add an **expense**: who paid, total amount, participants, and **split type**:
  - **Equal**: divide equally (handle rounding so totals match exactly).
  - **Exact**: explicit amounts per person (must sum to total).
  - **Percent**: percentages per person (must sum to 100).
  - **Shares**: weights (e.g. 2:1:1).
- Show **balances**: who owes whom and how much.
- **Settle up**: record a payment between two users.
- **Simplify debts**: minimize the number of transactions needed to settle a group.

## Entities
| Entity | Responsibility |
|---|---|
| `User`, `Group` | identity, membership |
| `Split` strategies | compute each participant's share from the expense input |
| `Expense` | payer, amount, shares |
| `BalanceSheet` | net balance per user per group (positive = is owed) |
| `ExpenseService` | facade: add expense, settle, balances, simplify |

Patterns: **Strategy** (split types), **Factory** (pick split strategy by type).

Money is stored in **paise (integers)** to avoid floating-point errors.

## Code

```python
from __future__ import annotations

import heapq
import itertools
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


class SplitError(Exception): ...


@dataclass(frozen=True)
class User:
    id: str
    name: str


@dataclass
class Group:
    id: str
    name: str
    members: set[str] = field(default_factory=set)


class SplitType(Enum):
    EQUAL = "equal"
    EXACT = "exact"
    PERCENT = "percent"
    SHARES = "shares"


class SplitStrategy(Protocol):
    def shares(self, total: int, participants: list[str], values: list[float] | None) -> dict[str, int]: ...


def _distribute(total: int, weights: list[float], participants: list[str]) -> dict[str, int]:
    """Split `total` paise proportionally to weights; leftover paise go to the first participants
    so the parts always add up exactly to `total` (largest-remainder method)."""
    wsum = sum(weights)
    raw = [total * w / wsum for w in weights]
    parts = [int(r) for r in raw]
    leftover = total - sum(parts)
    order = sorted(range(len(raw)), key=lambda i: raw[i] - parts[i], reverse=True)
    for i in order[:leftover]:
        parts[i] += 1
    return dict(zip(participants, parts))


class EqualSplit:
    def shares(self, total, participants, values):
        return _distribute(total, [1] * len(participants), participants)


class ExactSplit:
    def shares(self, total, participants, values):
        if values is None or len(values) != len(participants):
            raise SplitError("exact split needs one amount per participant")
        amounts = [int(round(v)) for v in values]
        if sum(amounts) != total:
            raise SplitError(f"exact amounts sum to {sum(amounts)}, expected {total}")
        return dict(zip(participants, amounts))


class PercentSplit:
    def shares(self, total, participants, values):
        if values is None or len(values) != len(participants) or abs(sum(values) - 100) > 1e-9:
            raise SplitError("percentages must sum to 100")
        return _distribute(total, values, participants)


class SharesSplit:
    def shares(self, total, participants, values):
        if values is None or len(values) != len(participants) or any(v <= 0 for v in values):
            raise SplitError("shares must be positive, one per participant")
        return _distribute(total, values, participants)


SPLITS: dict[SplitType, SplitStrategy] = {
    SplitType.EQUAL: EqualSplit(), SplitType.EXACT: ExactSplit(),
    SplitType.PERCENT: PercentSplit(), SplitType.SHARES: SharesSplit(),
}


@dataclass
class Expense:
    id: int
    group_id: str
    description: str
    paid_by: str
    amount: int
    shares: dict[str, int]


class ExpenseService:
    def __init__(self):
        self.users: dict[str, User] = {}
        self.groups: dict[str, Group] = {}
        self.expenses: list[Expense] = []
        # balances[group][user] > 0: the group owes this user; < 0: this user owes
        self.balances: dict[str, defaultdict[str, int]] = defaultdict(lambda: defaultdict(int))
        self._ids = itertools.count(1)

    def add_user(self, uid: str, name: str) -> None:
        self.users[uid] = User(uid, name)

    def create_group(self, gid: str, name: str, members: list[str]) -> None:
        self.groups[gid] = Group(gid, name, set(members))

    def add_expense(self, group_id: str, description: str, paid_by: str, amount: int,
                    participants: list[str], split: SplitType = SplitType.EQUAL,
                    values: list[float] | None = None) -> Expense:
        group = self.groups[group_id]
        if amount <= 0:
            raise SplitError("amount must be positive")
        if paid_by not in group.members or not set(participants) <= group.members:
            raise SplitError("payer and participants must be group members")
        shares = SPLITS[split].shares(amount, participants, values)
        exp = Expense(next(self._ids), group_id, description, paid_by, amount, shares)
        self.expenses.append(exp)
        bal = self.balances[group_id]
        bal[paid_by] += amount
        for uid, share in shares.items():
            bal[uid] -= share
        return exp

    def settle(self, group_id: str, payer: str, payee: str, amount: int) -> None:
        bal = self.balances[group_id]
        bal[payer] += amount
        bal[payee] -= amount

    def net_balances(self, group_id: str) -> dict[str, int]:
        return {u: v for u, v in self.balances[group_id].items() if v != 0}

    def simplify(self, group_id: str) -> list[tuple[str, str, int]]:
        """Greedy: repeatedly match the biggest debtor with the biggest creditor.
        Produces at most n-1 payments. (Finding the true minimum is NP-hard.)"""
        creditors = [(-v, u) for u, v in self.balances[group_id].items() if v > 0]
        debtors = [(v, u) for u, v in self.balances[group_id].items() if v < 0]
        heapq.heapify(creditors)
        heapq.heapify(debtors)
        payments = []
        while creditors and debtors:
            credit, c = heapq.heappop(creditors)      # most owed (stored negative)
            debt, d = heapq.heappop(debtors)          # most owing (negative)
            amount = min(-credit, -debt)
            payments.append((d, c, amount))
            if -credit > amount:
                heapq.heappush(creditors, (credit + amount, c))
            if -debt > amount:
                heapq.heappush(debtors, (debt + amount, d))
        return payments


def rupees(paise: int) -> str:
    return f"₹{paise / 100:,.2f}"


def main() -> None:
    s = ExpenseService()
    for uid, name in [("a", "Asha"), ("r", "Ravi"), ("l", "Li"), ("m", "Meera")]:
        s.add_user(uid, name)
    s.create_group("goa", "Goa trip", ["a", "r", "l", "m"])

    s.add_expense("goa", "hotel", "a", 1_000_00, ["a", "r", "l", "m"])                       # equal
    s.add_expense("goa", "dinner", "r", 100_00, ["a", "r", "l"])                             # ₹100/3
    s.add_expense("goa", "cab", "l", 600_00, ["r", "l", "m"], SplitType.EXACT, [200_00, 100_00, 300_00])
    s.add_expense("goa", "drinks", "m", 400_00, ["a", "m"], SplitType.PERCENT, [25, 75])
    s.add_expense("goa", "gear", "a", 900_00, ["a", "r", "l"], SplitType.SHARES, [1, 1, 1])

    dinner = s.expenses[1]
    print("dinner shares (sum exact):", dinner.shares, sum(dinner.shares.values()))

    print("net balances:")
    for uid, v in sorted(s.net_balances("goa").items()):
        print(f"  {s.users[uid].name:<6} {'gets' if v > 0 else 'owes'} {rupees(abs(v))}")

    print("simplified payments:")
    for d, c, amt in s.simplify("goa"):
        print(f"  {s.users[d].name} pays {s.users[c].name} {rupees(amt)}")

    for d, c, amt in s.simplify("goa"):
        s.settle("goa", d, c, amt)
    print("after settling:", s.net_balances("goa"))

    try:
        s.add_expense("goa", "bad", "a", 100_00, ["a", "r"], SplitType.PERCENT, [50, 40])
    except SplitError as e:
        print("error:", e)


if __name__ == "__main__":
    main()
```

Output:

```
dinner shares (sum exact): {'a': 3334, 'r': 3333, 'l': 3333} 10000
net balances:
  Asha   gets ₹1,216.66
  Li     owes ₹83.33
  Meera  owes ₹450.00
  Ravi   owes ₹683.33
simplified payments:
  Ravi pays Asha ₹683.33
  Meera pays Asha ₹450.00
  Li pays Asha ₹83.33
after settling: {}
error: percentages must sum to 100
```

## Design decisions
- **Integers (paise)** and the **largest-remainder** method guarantee shares add up exactly to the total; ₹100 / 3 = 33.34 + 33.33 + 33.33.
- **Net balance per user per group** instead of a pairwise owes-matrix: O(users) memory, and simplification works from net balances.
- **Strategy + factory dict** for split types: a new "by consumption units" split is one class.
- **Greedy debt simplification** with two heaps gives at most n−1 payments; the exact minimum is NP-hard (it reduces to subset-sum partitioning), which is a good point to mention.

## Follow-up questions
- **Pairwise view** ("how much does Ravi owe Asha specifically")? Keep a `defaultdict` of (debtor, creditor) amounts updated per expense, alongside net balances.
- **Multiple currencies?** Store currency per expense; convert at expense time with a recorded rate.
- **Edit/delete an expense?** Reverse its effects (negate the shares) and apply the new version; keep an audit log (event sourcing fits well).
- **Concurrency?** Two members adding expenses simultaneously: lock per group, or DB transactions with row locks on the group's balance rows.
- **Persistence?** Tables: `users`, `groups`, `group_members`, `expenses`, `expense_shares`, `settlements`; balances derived by SQL `SUM` or cached.
