# LLD 04 — ATM

*Matches HLD guide: `Part 3/10. Design ATM.pdf`*

## Requirements
- Insert card → enter PIN (3 wrong attempts blocks the card) → choose transaction → eject card.
- Transactions: **balance inquiry**, **withdraw**, **deposit**, **transfer**.
- Withdrawals: respect account balance and a daily limit; dispense using available notes (₹2000, ₹500, ₹200, ₹100) with the fewest notes.
- The ATM talks to the **bank** to authenticate and post transactions (here an in-memory bank service).
- Each transaction is recorded; failures must not leave money debited without cash dispensed.

## Entities
| Entity | Responsibility |
|---|---|
| `Card`, `Account` | card number → account; balance, daily withdrawn |
| `BankService` | authenticate PIN, debit/credit atomically (has a lock) |
| `CashDispenser` | note inventory; **Chain of Responsibility** of note handlers |
| `ATMState` subclasses | `Idle`, `CardInserted`, `Authenticated` |
| `ATM` | context; delegates to state |
| `Transaction` | record with type, amount, status |

Patterns: **State** (ATM session), **Chain of Responsibility** (each note handler dispenses what it can and passes the remainder on), **Facade** (`ATM`).

## Code

```python
from __future__ import annotations

import itertools
import threading
from abc import ABC
from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class ATMError(Exception): ...


# ---------- bank side ----------

@dataclass
class Account:
    number: str
    balance: int
    daily_limit: int = 20_000
    withdrawn_today: int = 0
    last_withdraw_day: date = field(default_factory=date.today)


@dataclass
class Card:
    number: str
    account_number: str
    pin: str
    blocked: bool = False
    failed_attempts: int = 0


class BankService:
    def __init__(self):
        self.accounts: dict[str, Account] = {}
        self.cards: dict[str, Card] = {}
        self._lock = threading.Lock()

    def verify_pin(self, card_number: str, pin: str) -> bool:
        with self._lock:
            card = self.cards[card_number]
            if card.blocked:
                raise ATMError("card is blocked")
            if card.pin == pin:
                card.failed_attempts = 0
                return True
            card.failed_attempts += 1
            if card.failed_attempts >= 3:
                card.blocked = True
                raise ATMError("too many wrong PINs: card blocked")
            return False

    def account_for(self, card_number: str) -> Account:
        return self.accounts[self.cards[card_number].account_number]

    def debit(self, account: Account, amount: int) -> None:
        with self._lock:
            today = date.today()
            if account.last_withdraw_day != today:
                account.withdrawn_today, account.last_withdraw_day = 0, today
            if amount > account.balance:
                raise ATMError("insufficient balance")
            if account.withdrawn_today + amount > account.daily_limit:
                raise ATMError("daily limit exceeded")
            account.balance -= amount
            account.withdrawn_today += amount

    def credit(self, account: Account, amount: int) -> None:
        with self._lock:
            account.balance += amount

    def transfer(self, src: Account, dst_number: str, amount: int) -> None:
        with self._lock:
            dst = self.accounts.get(dst_number)
            if dst is None:
                raise ATMError("destination account not found")
            if amount > src.balance:
                raise ATMError("insufficient balance")
            src.balance -= amount
            dst.balance += amount


# ---------- cash dispenser: chain of responsibility ----------

class NoteHandler:
    def __init__(self, denomination: int, count: int, nxt: "NoteHandler | None" = None):
        self.denomination, self.count, self.next = denomination, count, nxt

    def plan(self, amount: int, plan: dict[int, int]) -> int:
        use = min(amount // self.denomination, self.count)
        if use:
            plan[self.denomination] = use
        remaining = amount - use * self.denomination
        return self.next.plan(remaining, plan) if self.next and remaining else remaining


class CashDispenser:
    def __init__(self, notes: dict[int, int]):
        handler = None
        for denom in sorted(notes):                       # build chain: largest first
            handler = NoteHandler(denom, notes[denom], handler)
        self.head = handler

    def total(self) -> int:
        h, t = self.head, 0
        while h:
            t += h.denomination * h.count
            h = h.next
        return t

    def can_dispense(self, amount: int) -> dict[int, int] | None:
        plan: dict[int, int] = {}
        return plan if self.head and self.head.plan(amount, plan) == 0 else None

    def dispense(self, plan: dict[int, int]) -> None:
        h = self.head
        while h:
            h.count -= plan.get(h.denomination, 0)
            h = h.next


# ---------- ATM states ----------

class TxType(Enum):
    BALANCE = "balance"
    WITHDRAW = "withdraw"
    DEPOSIT = "deposit"
    TRANSFER = "transfer"


@dataclass
class Transaction:
    id: int
    type: TxType
    amount: int
    status: str
    detail: str = ""


class ATMState(ABC):
    def __init__(self, atm: "ATM"):
        self.atm = atm

    def insert_card(self, card_number: str) -> None:
        raise ATMError(f"cannot insert card in {type(self).__name__}")

    def enter_pin(self, pin: str) -> bool:
        raise ATMError(f"cannot enter PIN in {type(self).__name__}")

    def transact(self, tx: TxType, amount: int = 0, to: str | None = None):
        raise ATMError(f"cannot transact in {type(self).__name__}")

    def eject(self) -> None:
        self.atm.card_number = None
        self.atm.state = Idle(self.atm)


class Idle(ATMState):
    def insert_card(self, card_number):
        if card_number not in self.atm.bank.cards:
            raise ATMError("unknown card")
        self.atm.card_number = card_number
        self.atm.state = CardInserted(self.atm)

    def eject(self):
        raise ATMError("no card")


class CardInserted(ATMState):
    def enter_pin(self, pin):
        try:
            ok = self.atm.bank.verify_pin(self.atm.card_number, pin)
        except ATMError:
            self.eject()                       # blocked: retain/eject card
            raise
        if ok:
            self.atm.state = Authenticated(self.atm)
        return ok


class Authenticated(ATMState):
    def transact(self, tx, amount=0, to=None):
        atm = self.atm
        account = atm.bank.account_for(atm.card_number)
        record = Transaction(next(atm.ids), tx, amount, "failed")
        atm.history.append(record)
        if tx is not TxType.BALANCE and amount <= 0:
            raise ATMError("amount must be positive")

        if tx is TxType.BALANCE:
            record.status = "ok"
            return account.balance
        if tx is TxType.DEPOSIT:
            atm.bank.credit(account, amount)
            record.status = "ok"
            return account.balance
        if tx is TxType.TRANSFER:
            atm.bank.transfer(account, to or "", amount)
            record.status = "ok"
            return account.balance
        if tx is TxType.WITHDRAW:
            if amount % 100:
                raise ATMError("amount must be a multiple of 100")
            plan = atm.dispenser.can_dispense(amount)
            if plan is None:
                raise ATMError("ATM cannot dispense this amount")
            atm.bank.debit(account, amount)                # may raise: nothing dispensed yet
            try:
                atm.dispenser.dispense(plan)
            except Exception:
                atm.bank.credit(account, amount)           # compensate if hardware fails
                raise
            record.status, record.detail = "ok", str(plan)
            return plan


class ATM:
    def __init__(self, bank: BankService, dispenser: CashDispenser):
        self.bank, self.dispenser = bank, dispenser
        self.state: ATMState = Idle(self)
        self.card_number: str | None = None
        self.history: list[Transaction] = []
        self.ids = itertools.count(1)

    def insert_card(self, n: str) -> None: self.state.insert_card(n)
    def enter_pin(self, pin: str) -> bool: return self.state.enter_pin(pin)
    def transact(self, tx: TxType, amount: int = 0, to: str | None = None): return self.state.transact(tx, amount, to)
    def eject(self) -> None: self.state.eject()


def main() -> None:
    bank = BankService()
    bank.accounts["ACC1"] = Account("ACC1", 50_000)
    bank.accounts["ACC2"] = Account("ACC2", 1_000)
    bank.cards["4111"] = Card("4111", "ACC1", "1234")
    bank.cards["4222"] = Card("4222", "ACC2", "0000")

    atm = ATM(bank, CashDispenser({2000: 5, 500: 10, 200: 10, 100: 10}))

    atm.insert_card("4111")
    print("wrong pin ok?", atm.enter_pin("9999"))
    print("right pin ok?", atm.enter_pin("1234"))
    print("balance:", atm.transact(TxType.BALANCE))
    print("withdraw 6800 ->", atm.transact(TxType.WITHDRAW, 6800))
    print("deposit 1000 -> balance", atm.transact(TxType.DEPOSIT, 1000))
    print("transfer 500 to ACC2 -> balance", atm.transact(TxType.TRANSFER, 500, to="ACC2"))
    for amount in (150, 25_000):
        try:
            atm.transact(TxType.WITHDRAW, amount)
        except ATMError as e:
            print(f"withdraw {amount}: {e}")
    atm.eject()
    print("cash left in ATM:", atm.dispenser.total())

    atm.insert_card("4222")
    for pin in ("1", "2", "3"):
        try:
            atm.enter_pin(pin)
        except ATMError as e:
            print("pin error:", e)
    print("state after block:", type(atm.state).__name__)
    print("ACC2 balance:", bank.accounts["ACC2"].balance)


if __name__ == "__main__":
    main()
```

Output:

```
wrong pin ok? False
right pin ok? True
balance: 50000
withdraw 6800 -> {2000: 3, 500: 1, 200: 1, 100: 1}
deposit 1000 -> balance 44200
transfer 500 to ACC2 -> balance 43700
withdraw 150: amount must be a multiple of 100
withdraw 25000: ATM cannot dispense this amount
cash left in ATM: 11200
pin error: too many wrong PINs: card blocked
state after block: Idle
ACC2 balance: 1500
```

## Design decisions
- **Check the dispenser before debiting**, then debit, then dispense, and **compensate** (credit back) if dispensing fails. Real ATMs log a reversal for reconciliation; this is a mini *saga*.
- **Chain of Responsibility** for notes: each handler takes what it can and passes the rest; adding a ₹50 cassette is one more link. Greedy works for these Indian denominations; for arbitrary ones use DP (see the vending machine).
- **Bank operations under one lock** so two ATMs withdrawing from the same account can't overdraw it. In a real bank this is a DB transaction with `SELECT ... FOR UPDATE`.
- **State pattern** prevents actions out of order (no withdrawal before PIN).

## Follow-up questions
- **Network failure between debit and dispense?** Idempotent transaction IDs, a reversal queue, and end-of-day reconciliation between ATM journal and bank ledger.
- **Card retention, session timeout?** Add a timer that ejects/retains the card after N seconds idle.
- **Multiple languages, receipts?** Strategy for presentation; Observer for printing receipts.
- **Minimum notes for arbitrary denominations?** Bounded coin-change DP limited by cassette counts.
