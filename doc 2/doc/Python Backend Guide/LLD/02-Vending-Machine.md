# LLD 02 — Vending Machine

## Requirements
- The machine holds **products** in slots (code like `A1`) with price and quantity.
- User flow: **insert money** (coins/notes) → **select product** → machine **dispenses** product and **change**.
- User can **cancel** and get a full refund before dispensing.
- Reject selection if the product is sold out or money is insufficient.
- Return change using the available coins/notes; if exact change can't be made, refuse the sale and refund.
- Admin can restock products and refill change.

## Entities
| Entity | Responsibility |
|---|---|
| `Coin` (enum) | accepted denominations |
| `Product`, `Slot` | what is sold, where, how many |
| `Inventory` | slots by code |
| `CashBox` | coin counts, change-making |
| `State` subclasses | `Idle`, `HasMoney`, `Dispensing`, `OutOfService` |
| `VendingMachine` | context: holds current state, delegates actions |

Pattern: **State** — every action (`insert`, `select`, `cancel`) behaves differently depending on state, and
state classes keep those rules out of a giant `if state == ...` block.

```
          insert                select (ok)
  Idle ───────────> HasMoney ──────────────> Dispensing ──(done)──> Idle
   ▲                  │  ▲ insert                │
   └──── cancel ──────┘  └──────┘                └─ (no change / sold out) → refund → Idle
```

## Code

```python
from __future__ import annotations

from abc import ABC, abstractmethod
from collections import Counter
from dataclasses import dataclass
from enum import IntEnum


class Coin(IntEnum):            # values in rupees
    ONE = 1
    TWO = 2
    FIVE = 5
    TEN = 10
    TWENTY = 20
    FIFTY = 50


class VendingError(Exception): ...


@dataclass
class Product:
    name: str
    price: int


@dataclass
class Slot:
    code: str
    product: Product
    quantity: int


class CashBox:
    def __init__(self, coins: Counter[Coin] | None = None):
        self.coins: Counter[Coin] = Counter(coins or {})

    def add(self, coins: Counter[Coin]) -> None:
        self.coins.update(coins)

    def make_change(self, amount: int) -> Counter[Coin] | None:
        """Bounded DP over available coins: works even where greedy fails (e.g. coins 1,5,20,50 for 60)."""
        if amount == 0:
            return Counter()
        best: dict[int, Counter[Coin]] = {0: Counter()}
        for coin in sorted(self.coins, reverse=True):
            for _ in range(self.coins[coin]):
                for total, combo in list(best.items()):
                    new_total = total + coin
                    if new_total <= amount and new_total not in best:
                        best[new_total] = combo + Counter({coin: 1})
                if amount in best:
                    return best[amount]
        return best.get(amount)

    def remove(self, coins: Counter[Coin]) -> None:
        self.coins.subtract(coins)
        self.coins += Counter()          # drop zero entries


# ---------- states ----------

class State(ABC):
    def __init__(self, machine: "VendingMachine"):
        self.m = machine

    def insert(self, coin: Coin) -> None:
        raise VendingError(f"cannot insert money in {type(self).__name__}")

    def select(self, code: str) -> tuple[Product, Counter[Coin]]:
        raise VendingError(f"cannot select in {type(self).__name__}")

    def cancel(self) -> Counter[Coin]:
        raise VendingError(f"nothing to cancel in {type(self).__name__}")


class Idle(State):
    def insert(self, coin):
        self.m.inserted[coin] += 1
        self.m.state = HasMoney(self.m)


class HasMoney(State):
    def insert(self, coin):
        self.m.inserted[coin] += 1

    def cancel(self):
        return self.m.refund()

    def select(self, code):
        slot = self.m.inventory.get(code)
        if slot is None:
            raise VendingError(f"no slot {code}")
        if slot.quantity == 0:
            raise VendingError(f"{slot.product.name} is sold out")
        paid = self.m.balance
        if paid < slot.product.price:
            raise VendingError(f"insert ₹{slot.product.price - paid} more")

        self.m.state = Dispensing(self.m)
        # coins inserted become available for change
        self.m.cash.add(self.m.inserted)
        change = self.m.cash.make_change(paid - slot.product.price)
        if change is None:
            self.m.cash.remove(self.m.inserted)
            refund = self.m.refund()
            raise VendingError(f"cannot make change; refunded {dict(refund)}")
        self.m.cash.remove(change)
        slot.quantity -= 1
        self.m.inserted = Counter()
        self.m.state = Idle(self.m)
        return slot.product, change


class Dispensing(State):
    pass                        # every action rejected while the motor runs


class OutOfService(State):
    pass


# ---------- context ----------

class VendingMachine:
    def __init__(self, slots: list[Slot], cash: CashBox):
        self.inventory = {s.code: s for s in slots}
        self.cash = cash
        self.inserted: Counter[Coin] = Counter()
        self.state: State = Idle(self)

    @property
    def balance(self) -> int:
        return sum(c * n for c, n in self.inserted.items())

    def refund(self) -> Counter[Coin]:
        coins, self.inserted = self.inserted, Counter()
        self.state = Idle(self)
        return coins

    # public API delegates to the current state
    def insert(self, coin: Coin) -> None:
        self.state.insert(coin)

    def select(self, code: str) -> tuple[Product, Counter[Coin]]:
        return self.state.select(code)

    def cancel(self) -> Counter[Coin]:
        return self.state.cancel()

    # admin
    def restock(self, code: str, qty: int) -> None:
        self.inventory[code].quantity += qty

    def set_out_of_service(self, flag: bool) -> None:
        if flag:
            self.refund()
            self.state = OutOfService(self)
        else:
            self.state = Idle(self)


def fmt(c: Counter[Coin]) -> str:
    return ", ".join(f"{n}×₹{int(coin)}" for coin, n in sorted(c.items(), reverse=True)) or "none"


def main() -> None:
    vm = VendingMachine(
        [Slot("A1", Product("Chips", 20), 2), Slot("A2", Product("Soda", 35), 1), Slot("B1", Product("Candy", 12), 0)],
        CashBox(Counter({Coin.ONE: 5, Coin.TWO: 5, Coin.FIVE: 4, Coin.TEN: 2})),
    )

    vm.insert(Coin.FIFTY)
    product, change = vm.select("A2")
    print(f"got {product.name}, change: {fmt(change)}")             # 15 back

    try:
        vm.insert(Coin.TEN)
        vm.select("A1")
    except VendingError as e:
        print("error:", e)                                          # insert ₹10 more
    vm.insert(Coin.TEN)
    product, change = vm.select("A1")
    print(f"got {product.name}, change: {fmt(change)}")

    vm.insert(Coin.TWENTY)
    try:
        vm.select("B1")
    except VendingError as e:
        print("error:", e)                                          # sold out
    print("cancel refund:", fmt(vm.cancel()))

    try:
        vm.select("A1")
    except VendingError as e:
        print("error:", e)                                          # cannot select in Idle

    vm.set_out_of_service(True)
    try:
        vm.insert(Coin.TEN)
    except VendingError as e:
        print("error:", e)


if __name__ == "__main__":
    main()
```

Output:

```
got Soda, change: 1×₹10, 1×₹5
error: insert ₹10 more
got Chips, change: none
error: Candy is sold out
cancel refund: 1×₹20
error: cannot select in Idle
error: cannot insert money in OutOfService
```

## Design decisions
- **State pattern**: each state class only implements the actions valid in that state; everything else raises from the base class. Adding a `Maintenance` state doesn't touch other states.
- **Change-making uses bounded DP**, not greedy. Greedy fails for some coin sets (e.g. making 60 from {50, 20, 20, 20} — greedy takes 50 and gets stuck).
- Inserted coins are added to the cash box **before** computing change, so the user's own coins can be used; rolled back if change is impossible.
- Money as integers (no floats).

## Follow-up questions
- **Concurrency?** A physical machine has one user; in a networked version wrap public methods in a lock.
- **Card payments?** Add a `PaymentMethod` Strategy; the `HasMoney` state becomes `PaymentAuthorized`.
- **Telemetry?** Observer events (`sold`, `low_stock`, `low_change`) sent to a backend for restocking routes.
- **Why not a transition table?** Fine for simple machines (Chapter 17 shows one). State classes win when each state has richer behavior.
