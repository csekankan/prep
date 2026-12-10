# LLD 16 — Online Stock Brokerage (with Order Matching Engine)

*Matches HLD guide: `Part 3/26. Online stock brokerage System.pdf` (matching engine: `Part 3/37. Stock Exchange System.pdf`)*

## Requirements
- Users have an **account** with cash balance and **holdings** (symbol → quantity).
- Place **market** and **limit** orders, **buy** or **sell**; **cancel** open orders.
- Before accepting: buyers must have enough cash (funds are **blocked**), sellers enough shares (shares blocked).
- An **order book** per symbol matches orders by **price-time priority**; partial fills allowed.
- Each trade settles: cash and shares move between accounts; unused blocked funds are released.
- Users can watch prices (**observer**) and see order status (OPEN, PARTIAL, FILLED, CANCELLED, REJECTED).

## Entities
| Entity | Responsibility |
|---|---|
| `Side`, `OrderType`, `OrderStatus` | enums |
| `Account` | cash, blocked cash, holdings, blocked shares |
| `Order` | id, account, symbol, side, type, price, qty, filled, status, timestamp |
| `Trade` | buy order, sell order, price, qty |
| `OrderBook` | two heaps: bids (max price first) and asks (min price first) |
| `Exchange` | routes to order books, validates, settles, notifies |

Patterns: **Strategy-ish** order types, **Observer** (trade/price feed), priority queues (heaps) for the book,
**Facade** (`Exchange`).

## Code

```python
from __future__ import annotations

import heapq
import itertools
import threading
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable


class OrderRejected(Exception): ...


class Side(Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(Enum):
    MARKET = "market"
    LIMIT = "limit"


class OrderStatus(Enum):
    OPEN = "open"
    PARTIAL = "partial"
    FILLED = "filled"
    CANCELLED = "cancelled"


@dataclass
class Account:
    id: str
    cash: int                                   # paise/cents: integers, never floats for money
    holdings: dict[str, int] = field(default_factory=dict)
    blocked_cash: int = 0
    blocked_shares: dict[str, int] = field(default_factory=dict)

    def free_cash(self) -> int:
        return self.cash - self.blocked_cash

    def free_shares(self, sym: str) -> int:
        return self.holdings.get(sym, 0) - self.blocked_shares.get(sym, 0)


@dataclass
class Order:
    id: int
    account: Account
    symbol: str
    side: Side
    type: OrderType
    qty: int
    price: int | None                          # None for market orders
    seq: int
    filled: int = 0
    status: OrderStatus = OrderStatus.OPEN
    blocked: int = 0                           # cash or shares still blocked for this order

    @property
    def remaining(self) -> int:
        return self.qty - self.filled


@dataclass(frozen=True)
class Trade:
    symbol: str
    price: int
    qty: int
    buyer: str
    seller: str


class OrderBook:
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.bids: list[tuple[int, int, Order]] = []     # (-price, seq, order)
        self.asks: list[tuple[int, int, Order]] = []     # (price, seq, order)
        self.last_price: int | None = None

    def _clean(self, heap: list) -> None:
        while heap and heap[0][2].status in (OrderStatus.FILLED, OrderStatus.CANCELLED):
            heapq.heappop(heap)                           # lazy deletion of cancelled orders

    def best_bid(self) -> Order | None:
        self._clean(self.bids)
        return self.bids[0][2] if self.bids else None

    def best_ask(self) -> Order | None:
        self._clean(self.asks)
        return self.asks[0][2] if self.asks else None

    def match(self, o: Order) -> list[tuple[Order, Order, int, int]]:
        """Returns (buy, sell, price, qty) fills. Trade price = resting order's price."""
        fills = []
        while o.remaining:
            best = self.best_ask() if o.side is Side.BUY else self.best_bid()
            if best is None:
                break
            crosses = (o.type is OrderType.MARKET
                       or (o.side is Side.BUY and best.price <= o.price)
                       or (o.side is Side.SELL and best.price >= o.price))
            if not crosses:
                break
            qty = min(o.remaining, best.remaining)
            buy, sell = (o, best) if o.side is Side.BUY else (best, o)
            fills.append((buy, sell, best.price, qty))
            for x in (o, best):
                x.filled += qty
                x.status = OrderStatus.FILLED if x.remaining == 0 else OrderStatus.PARTIAL
            self.last_price = best.price
        if o.remaining and o.type is OrderType.LIMIT:
            entry = (-o.price, o.seq, o) if o.side is Side.BUY else (o.price, o.seq, o)
            heapq.heappush(self.bids if o.side is Side.BUY else self.asks, entry)
        return fills

    def depth(self, levels: int = 3) -> str:
        def agg(heap, sign):
            book: dict[int, int] = {}
            for p, _, od in heap:
                if od.status in (OrderStatus.OPEN, OrderStatus.PARTIAL):
                    book[sign * p] = book.get(sign * p, 0) + od.remaining
            return sorted(book.items(), reverse=(sign == -1))[:levels]
        bids = ", ".join(f"{q}@{p}" for p, q in agg(self.bids, -1)) or "-"
        asks = ", ".join(f"{q}@{p}" for p, q in agg(self.asks, 1)) or "-"
        return f"{self.symbol} bids [{bids}] | asks [{asks}]"


class Exchange:
    def __init__(self, symbols: list[str]):
        self.books = {s: OrderBook(s) for s in symbols}
        self.orders: dict[int, Order] = {}
        self.trades: list[Trade] = []
        self.listeners: list[Callable[[Trade], None]] = []
        self._ids = itertools.count(1)
        self._seq = itertools.count()
        self._lock = threading.Lock()

    def place(self, acct: Account, symbol: str, side: Side, qty: int,
              price: int | None = None) -> Order:
        if symbol not in self.books:
            raise OrderRejected(f"unknown symbol {symbol}")
        if qty <= 0:
            raise OrderRejected("qty must be positive")
        otype = OrderType.MARKET if price is None else OrderType.LIMIT
        with self._lock:
            book = self.books[symbol]
            o = Order(next(self._ids), acct, symbol, side, otype, qty, price, next(self._seq))
            if side is Side.BUY:
                ref = price if price is not None else (book.best_ask().price if book.best_ask() else None)
                if ref is None:
                    raise OrderRejected("no sellers for market buy")
                need = ref * qty if price is not None else self._market_buy_cost(book, qty)
                if acct.free_cash() < need:
                    raise OrderRejected(f"insufficient funds: need {need}, free {acct.free_cash()}")
                acct.blocked_cash += need
            else:
                if acct.free_shares(symbol) < qty:
                    raise OrderRejected(f"insufficient {symbol}: have {acct.free_shares(symbol)}")
                acct.blocked_shares[symbol] = acct.blocked_shares.get(symbol, 0) + qty
                need = qty
            o.blocked = need
            self.orders[o.id] = o
            fills = book.match(o)
            new_trades = [self._settle(b, s, p, q) for b, s, p, q in fills]
            if o.type is OrderType.MARKET and o.remaining:
                o.status = OrderStatus.CANCELLED if o.filled == 0 else OrderStatus.PARTIAL
                self._unblock(o)                          # market remainder never rests
        for t in new_trades:
            for fn in self.listeners:
                fn(t)
        return o

    def _market_buy_cost(self, book: OrderBook, qty: int) -> int:
        cost, left = 0, qty
        for p, _, od in sorted(book.asks):
            if od.status in (OrderStatus.FILLED, OrderStatus.CANCELLED):
                continue
            take = min(left, od.remaining)
            cost += take * p
            left -= take
            if not left:
                break
        return cost

    def _settle(self, buy: Order, sell: Order, price: int, qty: int) -> Trade:
        b, s, sym = buy.account, sell.account, buy.symbol
        per_unit_blocked = buy.price if buy.price is not None else price
        release = per_unit_blocked * qty
        buy.blocked -= release
        b.blocked_cash -= release
        b.cash -= price * qty
        b.holdings[sym] = b.holdings.get(sym, 0) + qty
        if buy.remaining == 0 and buy.blocked:            # price improvement / leftover
            b.blocked_cash -= buy.blocked
            buy.blocked = 0
        sell.blocked -= qty
        s.blocked_shares[sym] -= qty
        s.holdings[sym] -= qty
        s.cash += price * qty
        t = Trade(sym, price, qty, b.id, s.id)
        self.trades.append(t)
        return t

    def _unblock(self, o: Order) -> None:
        if o.side is Side.BUY:
            o.account.blocked_cash -= o.blocked
        else:
            o.account.blocked_shares[o.symbol] -= o.blocked
        o.blocked = 0

    def cancel(self, order_id: int) -> None:
        with self._lock:
            o = self.orders[order_id]
            if o.status in (OrderStatus.FILLED, OrderStatus.CANCELLED):
                raise OrderRejected(f"order {order_id} is {o.status.value}")
            o.status = OrderStatus.CANCELLED
            self._unblock(o)


def main() -> None:
    ex = Exchange(["INFY"])
    feed: list[str] = []
    ex.listeners.append(lambda t: feed.append(f"{t.qty}@{t.price} {t.seller}->{t.buyer}"))

    asha = Account("asha", cash=1_000_000)
    ravi = Account("ravi", cash=0, holdings={"INFY": 100})
    meera = Account("meera", cash=0, holdings={"INFY": 50})
    li = Account("li", cash=300_000)

    ex.place(ravi, "INFY", Side.SELL, 40, price=1500)
    ex.place(ravi, "INFY", Side.SELL, 30, price=1510)
    ex.place(meera, "INFY", Side.SELL, 20, price=1500)      # same price, later -> behind ravi
    ex.place(li, "INFY", Side.BUY, 10, price=1490)
    print(ex.books["INFY"].depth())

    o = ex.place(asha, "INFY", Side.BUY, 50, price=1505)
    print(f"asha limit buy 50@1505 -> {o.status.value}, filled {o.filled}")
    print("trades:", feed)
    print(f"asha cash {asha.cash}, blocked {asha.blocked_cash}, INFY {asha.holdings['INFY']}")
    print(ex.books["INFY"].depth())

    m = ex.place(asha, "INFY", Side.BUY, 100)                # market: takes 10@1500 + 30@1510, rest cancelled
    print(f"asha market buy 100 -> {m.status.value}, filled {m.filled}, blocked now {asha.blocked_cash}")

    try:
        ex.place(li, "INFY", Side.BUY, 500, price=1500)
    except OrderRejected as e:
        print("li rejected:", e)
    try:
        ex.place(meera, "INFY", Side.SELL, 40, price=1520)
    except OrderRejected as e:
        print("meera rejected:", e)

    s = ex.place(meera, "INFY", Side.SELL, 5, price=1480)    # crosses li's bid at 1490 -> trades at 1490
    print(f"meera sells 5@1480 -> filled at {ex.trades[-1].price}, li now has {li.holdings['INFY']}")
    ex.cancel(4)
    print(f"li cancelled rest, blocked cash back to {li.blocked_cash}, free cash {li.free_cash()}")
    print(ex.books["INFY"].depth())
    total_cash = sum(a.cash for a in (asha, ravi, meera, li))
    total_shares = sum(a.holdings.get("INFY", 0) for a in (asha, ravi, meera, li))
    print("conservation: cash", total_cash, "shares", total_shares)


if __name__ == "__main__":
    main()
```

Output:

```
INFY bids [10@1490] | asks [60@1500, 30@1510]
asha limit buy 50@1505 -> filled, filled 50
trades: ['40@1500 ravi->asha', '10@1500 meera->asha']
asha cash 925000, blocked 0, INFY 50
INFY bids [10@1490] | asks [10@1500, 30@1510]
asha market buy 100 -> partial, filled 40, blocked now 0
li rejected: insufficient funds: need 750000, free 285100
meera rejected: insufficient INFY: have 30
meera sells 5@1480 -> filled at 1490, li now has 5
li cancelled rest, blocked cash back to 0, free cash 292550
INFY bids [-] | asks [-]
conservation: cash 1300000 shares 150
```

## Design decisions
- **Price-time priority** with two heaps: best price first, ties broken by arrival sequence. Trades execute at the **resting** order's price (the aggressor gets price improvement).
- **Block funds/shares at order entry** so a user can't place orders worth more than they own; release on fill, cancel, or leftover after price improvement.
- **Lazy deletion**: cancelled orders stay in the heap and are skipped when they reach the top — O(1) cancel.
- **Integers for money** (paise). Floats lose cents.
- **Conservation check** (total cash and total shares unchanged) is a great property test for any settlement code.

## Follow-up questions
- **Stop-loss orders**? Keep them in a separate trigger list keyed by price; when `last_price` crosses, convert to market orders.
- **Throughput**: real engines are single-threaded per symbol (no locks, in-memory, event-sourced input log) and shard by symbol.
- **Settlement T+1** and broker vs exchange separation? Exchange emits trades; broker's ledger settles later.
- **Order book persistence/recovery**: replay the input order log (deterministic matching makes this exact).
