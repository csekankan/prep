# LLD 15 — Inventory Management System

*Matches HLD guide: `Part 3/17. Inventory Management System.pdf`*

## Requirements
- **Products** (SKU, name, unit cost) stocked in multiple **warehouses**.
- Operations: **receive** stock (purchase), **reserve** for an order, **commit** (ship) or **release** a reservation, **transfer** between warehouses, **adjust** (damage / audit).
- Never oversell: `available = on_hand − reserved` must stay ≥ 0, even with concurrent orders.
- Every change is recorded in an append-only **ledger** (audit trail; stock can be rebuilt from it).
- **Low-stock alerts** when available drops below a reorder point; suggest reorder quantity.
- Allocate an order to the best warehouse (strategy: nearest / most stock).

## Entities
| Entity | Responsibility |
|---|---|
| `Product` | SKU, name, cost, reorder point/qty |
| `StockLevel` | on_hand, reserved for (SKU, warehouse) |
| `Movement` | ledger entry: type, sku, warehouse, qty, ref, time |
| `Reservation` | order id → list of (sku, warehouse, qty) |
| `AllocationStrategy` | picks a warehouse for each line |
| `Inventory` | the service; owns lock, ledger, observers |

Patterns: **Strategy** (allocation), **Observer** (low stock), **Event-sourcing-lite** (ledger),
**Command**-like movements, all-or-nothing reservation.

## Code

```python
from __future__ import annotations

import threading
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Protocol


class InventoryError(Exception): ...


class MoveType(Enum):
    RECEIVE = "receive"
    RESERVE = "reserve"
    RELEASE = "release"
    SHIP = "ship"
    TRANSFER_OUT = "transfer_out"
    TRANSFER_IN = "transfer_in"
    ADJUST = "adjust"


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    unit_cost: int
    reorder_point: int
    reorder_qty: int


@dataclass
class StockLevel:
    on_hand: int = 0
    reserved: int = 0

    @property
    def available(self) -> int:
        return self.on_hand - self.reserved


@dataclass(frozen=True)
class Movement:
    seq: int
    type: MoveType
    sku: str
    warehouse: str
    qty: int
    ref: str


@dataclass
class Reservation:
    order_id: str
    lines: list[tuple[str, str, int]] = field(default_factory=list)   # (sku, warehouse, qty)


class AllocationStrategy(Protocol):
    def choose(self, sku: str, qty: int, levels: dict[str, StockLevel], customer_zone: str) -> str | None: ...


class NearestFirst:
    def __init__(self, distance: dict[tuple[str, str], int]):
        self.distance = distance           # (zone, warehouse) -> km

    def choose(self, sku, qty, levels, customer_zone):
        ok = [w for w, s in levels.items() if s.available >= qty]
        return min(ok, key=lambda w: self.distance.get((customer_zone, w), 10**9), default=None)


class MostStock:
    def choose(self, sku, qty, levels, customer_zone):
        ok = [w for w, s in levels.items() if s.available >= qty]
        return max(ok, key=lambda w: levels[w].available, default=None)


class Inventory:
    def __init__(self, products: list[Product], warehouses: list[str], strategy: AllocationStrategy):
        self.products = {p.sku: p for p in products}
        self.stock: dict[str, dict[str, StockLevel]] = {
            p.sku: {w: StockLevel() for w in warehouses} for p in products}
        self.strategy = strategy
        self.ledger: list[Movement] = []
        self.reservations: dict[str, Reservation] = {}
        self.low_stock_listeners: list[Callable[[Product, int, int], None]] = []
        self._lock = threading.RLock()

    # ---- internals ----
    def _record(self, t: MoveType, sku: str, wh: str, qty: int, ref: str) -> None:
        self.ledger.append(Movement(len(self.ledger) + 1, t, sku, wh, qty, ref))

    def _check_low(self, sku: str) -> None:
        p = self.products[sku]
        total = self.available(sku)
        if total <= p.reorder_point:
            for fn in self.low_stock_listeners:
                fn(p, total, p.reorder_qty)

    def _level(self, sku: str, wh: str) -> StockLevel:
        try:
            return self.stock[sku][wh]
        except KeyError:
            raise InventoryError(f"unknown sku/warehouse {sku}/{wh}") from None

    # ---- queries ----
    def available(self, sku: str, wh: str | None = None) -> int:
        levels = self.stock[sku]
        return levels[wh].available if wh else sum(s.available for s in levels.values())

    def valuation(self) -> int:
        return sum(self.products[sku].unit_cost * s.on_hand
                   for sku, levels in self.stock.items() for s in levels.values())

    # ---- commands ----
    def receive(self, sku: str, wh: str, qty: int, ref: str) -> None:
        if qty <= 0:
            raise InventoryError("qty must be positive")
        with self._lock:
            self._level(sku, wh).on_hand += qty
            self._record(MoveType.RECEIVE, sku, wh, qty, ref)

    def reserve(self, order_id: str, items: dict[str, int], customer_zone: str) -> Reservation:
        with self._lock:
            if order_id in self.reservations:
                return self.reservations[order_id]                 # idempotent retry
            plan: list[tuple[str, str, int]] = []
            for sku, qty in items.items():
                wh = self.strategy.choose(sku, qty, self.stock[sku], customer_zone)
                if wh is None:
                    raise InventoryError(f"insufficient stock for {sku} (want {qty}, have {self.available(sku)})")
                plan.append((sku, wh, qty))
            for sku, wh, qty in plan:                              # only now mutate: all-or-nothing
                self.stock[sku][wh].reserved += qty
                self._record(MoveType.RESERVE, sku, wh, qty, order_id)
            r = Reservation(order_id, plan)
            self.reservations[order_id] = r
            for sku, _, _ in plan:
                self._check_low(sku)
            return r

    def release(self, order_id: str) -> None:
        with self._lock:
            r = self.reservations.pop(order_id)
            for sku, wh, qty in r.lines:
                self.stock[sku][wh].reserved -= qty
                self._record(MoveType.RELEASE, sku, wh, qty, order_id)

    def ship(self, order_id: str) -> None:
        with self._lock:
            r = self.reservations.pop(order_id)
            for sku, wh, qty in r.lines:
                lvl = self.stock[sku][wh]
                lvl.reserved -= qty
                lvl.on_hand -= qty
                self._record(MoveType.SHIP, sku, wh, qty, order_id)

    def transfer(self, sku: str, src: str, dst: str, qty: int, ref: str) -> None:
        with self._lock:
            s, d = self._level(sku, src), self._level(sku, dst)
            if s.available < qty:
                raise InventoryError(f"{src} has only {s.available} {sku} available")
            s.on_hand -= qty
            d.on_hand += qty
            self._record(MoveType.TRANSFER_OUT, sku, src, qty, ref)
            self._record(MoveType.TRANSFER_IN, sku, dst, qty, ref)

    def adjust(self, sku: str, wh: str, delta: int, reason: str) -> None:
        with self._lock:
            lvl = self._level(sku, wh)
            if lvl.on_hand + delta < lvl.reserved:
                raise InventoryError("adjustment would make reserved stock unavailable")
            lvl.on_hand += delta
            self._record(MoveType.ADJUST, sku, wh, delta, reason)
            self._check_low(sku)

    def rebuild_from_ledger(self) -> dict[tuple[str, str], tuple[int, int]]:
        """Replay the ledger; must equal current stock (audit check)."""
        on_hand: dict[tuple[str, str], int] = defaultdict(int)
        reserved: dict[tuple[str, str], int] = defaultdict(int)
        for m in self.ledger:
            k = (m.sku, m.warehouse)
            match m.type:
                case MoveType.RECEIVE | MoveType.TRANSFER_IN | MoveType.ADJUST: on_hand[k] += m.qty
                case MoveType.TRANSFER_OUT: on_hand[k] -= m.qty
                case MoveType.RESERVE: reserved[k] += m.qty
                case MoveType.RELEASE: reserved[k] -= m.qty
                case MoveType.SHIP:
                    reserved[k] -= m.qty
                    on_hand[k] -= m.qty
        return {(sku, w): (on_hand[(sku, w)], reserved[(sku, w)])
                for sku, levels in self.stock.items() for w in levels}


def main() -> None:
    products = [Product("PHONE", "Phone X", 20_000, reorder_point=5, reorder_qty=50),
                Product("CASE", "Phone case", 300, reorder_point=20, reorder_qty=200)]
    dist = {("north", "DEL"): 10, ("north", "BLR"): 2100, ("south", "DEL"): 2100, ("south", "BLR"): 15}
    inv = Inventory(products, ["DEL", "BLR"], NearestFirst(dist))
    alerts: list[str] = []
    inv.low_stock_listeners.append(lambda p, avail, q: alerts.append(f"LOW {p.sku}: {avail} left, reorder {q}"))

    inv.receive("PHONE", "DEL", 10, "PO-1")
    inv.receive("PHONE", "BLR", 4, "PO-1")
    inv.receive("CASE", "DEL", 100, "PO-2")
    print("phones available:", inv.available("PHONE"), "| stock value ₹", f"{inv.valuation():,}")

    r = inv.reserve("ORD-1", {"PHONE": 3, "CASE": 3}, customer_zone="south")
    print("ORD-1 allocated:", r.lines)
    print("same order retried returns same reservation:", inv.reserve("ORD-1", {"PHONE": 3}, "south") is r)

    try:
        inv.reserve("ORD-2", {"PHONE": 2, "CASE": 500}, customer_zone="north")
    except InventoryError as e:
        print("ORD-2 rejected:", e, "| phones still", inv.available("PHONE"))

    inv.ship("ORD-1")
    inv.reserve("ORD-3", {"PHONE": 8}, customer_zone="north")
    print("alerts:", alerts)
    inv.release("ORD-3")

    inv.transfer("PHONE", "DEL", "BLR", 5, "TR-1")
    inv.adjust("PHONE", "BLR", -1, "dropped in warehouse")
    print("DEL/BLR phones:", inv.available("PHONE", "DEL"), inv.available("PHONE", "BLR"))

    # 100 threads each try to reserve 1 phone; only as many as in stock can succeed
    ok = []
    def buy(i: int) -> None:
        try:
            inv.reserve(f"T{i}", {"PHONE": 1}, "south")
            ok.append(i)
        except InventoryError:
            pass
    ths = [threading.Thread(target=buy, args=(i,)) for i in range(100)]
    for t in ths: t.start()
    for t in ths: t.join()
    print("concurrent reservations that succeeded:", len(ok), "| available now:", inv.available("PHONE"))

    current = {(sku, w): (s.on_hand, s.reserved) for sku, lv in inv.stock.items() for w, s in lv.items()}
    print("ledger entries:", len(inv.ledger), "| replay matches stock:", inv.rebuild_from_ledger() == current)


if __name__ == "__main__":
    main()
```

Output:

```
phones available: 14 | stock value ₹ 310,000
ORD-1 allocated: [('PHONE', 'BLR', 3), ('CASE', 'DEL', 3)]
same order retried returns same reservation: True
ORD-2 rejected: insufficient stock for CASE (want 500, have 97) | phones still 11
alerts: ['LOW PHONE: 3 left, reorder 50']
DEL/BLR phones: 5 5
concurrent reservations that succeeded: 10 | available now: 0
ledger entries: 22 | replay matches stock: True
```

## Design decisions
- **on_hand vs reserved**: reservation happens at checkout, deduction of on_hand at shipping — the standard way to avoid overselling while orders are being paid/packed.
- **Plan, then mutate**: a multi-line order either reserves every line or none.
- **Idempotent reserve by order id**: client retries (timeouts) don't double-reserve.
- **Ledger** is the audit trail; `rebuild_from_ledger` proves current stock is derivable from history (event sourcing).
- **Allocation strategy** is swappable: nearest warehouse, most stock, cheapest shipping, or split shipments.

## Follow-up questions
- **Split an order across warehouses** when no single one has enough? Strategy returns several (warehouse, qty) pairs.
- **Reservation expiry** for abandoned carts? Add `expires_at`; a sweeper calls `release`.
- **Distributed**: stock rows in Postgres with `UPDATE stock SET reserved = reserved + :q WHERE sku=:s AND wh=:w AND on_hand - reserved >= :q` (check rowcount) — atomic without app locks.
- **Hot SKU during a flash sale**? Pre-split stock into buckets/tokens in Redis (`DECR`) to spread contention.
