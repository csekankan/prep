# LLD 23 — Food Delivery (Swiggy / Zomato LLD)

*Common interview question; no dedicated PDF. Related HLD ideas: `Part 3/25. Notification System.pdf`, `Part 3/9. Design a Location System.pdf`.*

## Requirements
- **Restaurants** have menus (items with price, availability) and open/closed status.
- Customers build a **cart from one restaurant**, apply a **coupon**, and **place an order**. Bill = items + packaging + delivery fee + tax − discount.
- **Order lifecycle**: PLACED → ACCEPTED (by restaurant) → PREPARING → READY → PICKED_UP → DELIVERED. Also REJECTED or CANCELLED (customer can cancel only before PREPARING).
- **Delivery assignment**: choose a free delivery partner near the restaurant, scored by distance and current load.
- **Notifications** to customer, restaurant, and partner on every status change.
- Partner earnings per delivery; customer can rate food and delivery.

## Entities
| Entity | Responsibility |
|---|---|
| `MenuItem`, `Restaurant` | catalogue and availability |
| `Cart` | items from a single restaurant |
| `Order` | snapshot of items and prices, bill breakdown, status, partner |
| `OrderState` (table) | allowed transitions + who may trigger them |
| `DeliveryPartner` | location, active orders, earnings |
| `AssignmentStrategy` | picks a partner |
| `PricingEngine` | fees, tax, coupon |
| `EventBus` | Observer: notification subscribers |
| `FoodDeliveryService` | facade |

Patterns: **State** (transition table with actor checks), **Strategy** (assignment, coupon), **Observer** (event bus),
**Snapshot** (order copies item prices at placement).

## Code

```python
from __future__ import annotations

import itertools
import math
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Protocol


class OrderError(Exception): ...


class Status(Enum):
    PLACED = "placed"
    ACCEPTED = "accepted"
    PREPARING = "preparing"
    READY = "ready"
    PICKED_UP = "picked_up"
    DELIVERED = "delivered"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


# (from, to) -> who may do it
TRANSITIONS: dict[tuple[Status, Status], str] = {
    (Status.PLACED, Status.ACCEPTED): "restaurant",
    (Status.PLACED, Status.REJECTED): "restaurant",
    (Status.PLACED, Status.CANCELLED): "customer",
    (Status.ACCEPTED, Status.CANCELLED): "customer",
    (Status.ACCEPTED, Status.PREPARING): "restaurant",
    (Status.PREPARING, Status.READY): "restaurant",
    (Status.READY, Status.PICKED_UP): "partner",
    (Status.PICKED_UP, Status.DELIVERED): "partner",
}


@dataclass(frozen=True)
class Point:
    x: float                                       # km on a city grid, keeps the demo simple
    y: float

    def dist(self, o: Point) -> float:
        return math.hypot(self.x - o.x, self.y - o.y)


@dataclass
class MenuItem:
    id: str
    name: str
    price: int
    available: bool = True


@dataclass
class Restaurant:
    id: str
    name: str
    location: Point
    menu: dict[str, MenuItem]
    open: bool = True
    packaging_fee: int = 20


@dataclass
class Cart:
    customer: str
    restaurant: Restaurant | None = None
    items: dict[str, int] = field(default_factory=dict)      # item id -> qty

    def add(self, r: Restaurant, item_id: str, qty: int = 1) -> None:
        if self.restaurant and self.restaurant.id != r.id:
            raise OrderError("cart has items from another restaurant; clear it first")
        item = r.menu.get(item_id)
        if not item or not item.available:
            raise OrderError(f"{item_id} is not available")
        self.restaurant = r
        self.items[item_id] = self.items.get(item_id, 0) + qty


@dataclass
class Bill:
    items: int
    packaging: int
    delivery: int
    tax: int
    discount: int

    @property
    def total(self) -> int:
        return self.items + self.packaging + self.delivery + self.tax - self.discount


@dataclass
class Order:
    id: int
    customer: str
    customer_loc: Point
    restaurant: Restaurant
    lines: list[tuple[str, int, int]]            # (name, qty, unit price) snapshot
    bill: Bill
    status: Status = Status.PLACED
    partner: DeliveryPartner | None = None
    history: list[str] = field(default_factory=list)


@dataclass
class DeliveryPartner:
    id: str
    name: str
    location: Point
    online: bool = True
    active: list[int] = field(default_factory=list)
    earnings: int = 0
    MAX_ACTIVE = 2


class Coupon(Protocol):
    code: str
    def discount(self, items_total: int) -> int: ...


@dataclass
class PercentCoupon:
    code: str
    pct: int
    cap: int
    min_order: int
    def discount(self, items_total):
        return min(items_total * self.pct // 100, self.cap) if items_total >= self.min_order else 0


class PricingEngine:
    TAX_PCT = 5
    FREE_DELIVERY_ABOVE = 499

    def bill(self, items_total: int, r: Restaurant, distance_km: float, coupon: Coupon | None) -> Bill:
        delivery = 0 if items_total >= self.FREE_DELIVERY_ABOVE else 25 + round(8 * distance_km)
        tax = round(items_total * self.TAX_PCT / 100)
        return Bill(items_total, r.packaging_fee, delivery, tax, coupon.discount(items_total) if coupon else 0)


class AssignmentStrategy(Protocol):
    def pick(self, order: Order, partners: list[DeliveryPartner]) -> DeliveryPartner | None: ...


class NearestLeastLoaded:
    """Score = distance to restaurant + 2 km penalty per active order; batch at most MAX_ACTIVE."""
    def pick(self, order, partners):
        ok = [p for p in partners if p.online and len(p.active) < p.MAX_ACTIVE
              and p.location.dist(order.restaurant.location) <= 5]
        return min(ok, key=lambda p: p.location.dist(order.restaurant.location) + 2 * len(p.active), default=None)


class EventBus:
    def __init__(self) -> None:
        self.subs: dict[str, list[Callable[[Order], None]]] = defaultdict(list)

    def on(self, status: Status | str, fn: Callable[[Order], None]) -> None:
        self.subs[status if isinstance(status, str) else status.value].append(fn)

    def emit(self, order: Order) -> None:
        for fn in self.subs[order.status.value] + self.subs["*"]:
            fn(order)


class FoodDeliveryService:
    def __init__(self, partners: list[DeliveryPartner], coupons: list[Coupon]):
        self.partners = partners
        self.coupons = {c.code: c for c in coupons}
        self.orders: dict[int, Order] = {}
        self.pricing = PricingEngine()
        self.assigner: AssignmentStrategy = NearestLeastLoaded()
        self.bus = EventBus()
        self._ids = itertools.count(101)
        self.bus.on(Status.READY, self._assign)          # assign when food is nearly ready

    def place(self, cart: Cart, customer_loc: Point, coupon: str | None = None) -> Order:
        r = cart.restaurant
        if not r or not cart.items:
            raise OrderError("cart is empty")
        if not r.open:
            raise OrderError(f"{r.name} is closed")
        c = self.coupons.get(coupon) if coupon else None
        if coupon and not c:
            raise OrderError(f"invalid coupon {coupon}")
        lines = [(r.menu[i].name, q, r.menu[i].price) for i, q in cart.items.items()]
        items_total = sum(q * p for _, q, p in lines)
        bill = self.pricing.bill(items_total, r, r.location.dist(customer_loc), c)
        o = Order(next(self._ids), cart.customer, customer_loc, r, lines, bill)
        self.orders[o.id] = o
        cart.items.clear()
        cart.restaurant = None
        self._record(o)
        return o

    def advance(self, order_id: int, to: Status, actor: str) -> Order:
        o = self.orders[order_id]
        allowed = TRANSITIONS.get((o.status, to))
        if allowed is None:
            raise OrderError(f"order {o.id}: cannot go {o.status.value} -> {to.value}")
        if allowed != actor:
            raise OrderError(f"order {o.id}: only the {allowed} can mark it {to.value}")
        o.status = to
        if to is Status.DELIVERED and o.partner:
            o.partner.active.remove(o.id)
            o.partner.location = o.customer_loc
            o.partner.earnings += 30 + round(6 * o.restaurant.location.dist(o.customer_loc))
        self._record(o)
        return o

    def _record(self, o: Order) -> None:
        o.history.append(o.status.value)
        self.bus.emit(o)

    def _assign(self, o: Order) -> None:
        p = self.assigner.pick(o, self.partners)
        if p is None:
            o.history.append("no partner yet")
            return
        o.partner = p
        p.active.append(o.id)


def main() -> None:
    biryani = Restaurant("r1", "Meghana Biryani", Point(0, 0), {
        "b1": MenuItem("b1", "Chicken Biryani", 320), "b2": MenuItem("b2", "Paneer Biryani", 280),
        "d1": MenuItem("d1", "Gulab Jamun", 90), "x1": MenuItem("x1", "Mutton Biryani", 420, available=False)})
    dosa = Restaurant("r2", "CTR", Point(3, 4), {"m1": MenuItem("m1", "Masala Dosa", 110)})
    partners = [DeliveryPartner("p1", "Vikram", Point(1, 0)), DeliveryPartner("p2", "Sunil", Point(0.5, 0.5)),
                DeliveryPartner("p3", "Far", Point(20, 20))]
    svc = FoodDeliveryService(partners, [PercentCoupon("WELCOME50", 50, cap=100, min_order=300)])

    notes: list[str] = []
    svc.bus.on("*", lambda o: notes.append(f"#{o.id} {o.status.value}"))
    svc.bus.on(Status.PICKED_UP, lambda o: notes.append(f"SMS to {o.customer}: {o.partner.name} picked up your order"))

    cart = Cart("asha")
    cart.add(biryani, "b1", 2)
    cart.add(biryani, "d1")
    for bad in (lambda: cart.add(dosa, "m1"), lambda: cart.add(biryani, "x1")):
        try:
            bad()
        except OrderError as e:
            print("cart:", e)

    o1 = svc.place(cart, Point(3, 4), coupon="WELCOME50")
    b = o1.bill
    print(f"order {o1.id}: items {b.items} + pack {b.packaging} + delivery {b.delivery} + tax {b.tax} "
          f"- discount {b.discount} = ₹{b.total}")

    try:
        svc.advance(o1.id, Status.ACCEPTED, actor="customer")
    except OrderError as e:
        print("error:", e)
    svc.advance(o1.id, Status.ACCEPTED, "restaurant")
    svc.advance(o1.id, Status.PREPARING, "restaurant")
    try:
        svc.advance(o1.id, Status.CANCELLED, "customer")
    except OrderError as e:
        print("error:", e)
    svc.advance(o1.id, Status.READY, "restaurant")
    print("assigned partner:", o1.partner.name, "(nearest)")

    c2 = Cart("ravi")
    c2.add(biryani, "b2")
    o2 = svc.place(c2, Point(1, 1))
    print(f"order {o2.id} total ₹{o2.bill.total} (small order pays delivery {o2.bill.delivery})")
    for st in (Status.ACCEPTED, Status.PREPARING, Status.READY):
        svc.advance(o2.id, st, "restaurant")
    print("order", o2.id, "partner:", o2.partner.name, "(Sunil is busy, load penalty)")

    for oid in (o1.id, o2.id):
        svc.advance(oid, Status.PICKED_UP, "partner")
        svc.advance(oid, Status.DELIVERED, "partner")
    print("history", o1.id, ":", " -> ".join(o1.history))
    print("earnings:", {p.name: p.earnings for p in partners})
    print("notifications:", len(notes), "| e.g.", notes[-4])

    c3 = Cart("li")
    c3.add(dosa, "m1", 3)
    o3 = svc.place(c3, Point(3, 5))
    svc.advance(o3.id, Status.CANCELLED, "customer")
    print(f"order {o3.id}:", o3.status.value)


if __name__ == "__main__":
    main()
```

Output:

```
cart: cart has items from another restaurant; clear it first
cart: x1 is not available
order 101: items 730 + pack 20 + delivery 0 + tax 36 - discount 100 = ₹686
error: order 101: only the restaurant can mark it accepted
error: order 101: cannot go preparing -> cancelled
assigned partner: Sunil (nearest)
order 102 total ₹350 (small order pays delivery 36)
order 102 partner: Vikram (Sunil is busy, load penalty)
history 101 : placed -> accepted -> preparing -> ready -> picked_up -> delivered
earnings: {'Vikram': 38, 'Sunil': 60, 'Far': 0}
notifications: 14 | e.g. #101 delivered
order 103: cancelled
```

Bill for order 101: 2 × 320 + 90 = 730 in items. Delivery is free because the order is above ₹499. Tax is 5% (36.5,
rounded to 36). WELCOME50 is 50% capped at ₹100. Sunil (0.7 km away) is nearer than Vikram (1 km), so he takes
order 101. For order 102, Sunil's 2 km load penalty makes Vikram the better choice.

## Design decisions
- **Transition table with actor**: one dictionary answers both "is this move legal?" and "who may make it?" Restaurants can't mark orders delivered; customers can't cancel food that's already cooking.
- **Order snapshots prices**: later menu price changes don't alter past orders or refunds.
- **Assignment triggered by an event** (READY) rather than at placement. This avoids partners waiting at the restaurant. Many apps assign at ACCEPTED plus the predicted prep time.
- **Event bus** decouples notifications, analytics, and assignment from the order code.
- **Assignment score** combines distance and load, so one partner can batch two nearby orders.

## Follow-up questions
- **No partner available**? Retry with a widening radius on a timer; raise the delivery fee (surge) if it persists.
- **Live tracking**: partner app streams GPS → location service → WebSocket to the customer (Chapter 13 and the Location System PDF).
- **ETA prediction**: prep time per restaurant (historical) + travel time.
- **Payments and refunds**: pay at placement (authorise), capture on delivery, refund on rejection. Use idempotency keys.
