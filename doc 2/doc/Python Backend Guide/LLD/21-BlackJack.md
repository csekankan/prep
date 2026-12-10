# LLD 21 — BlackJack

*Matches HLD guide: `Part 3/3. BlackJack.pdf`*

## Requirements
- A **shoe** of one or more 52-card decks, shuffled; reshuffle when it runs low.
- Players place a **bet** within table limits; dealer deals two cards each (one dealer card face down).
- Card values: 2–10 face value, J/Q/K = 10, Ace = 1 or 11 (soft hand).
- Players **hit**, **stand**, or **double down** (double bet, exactly one more card).
- **Bust** over 21 loses immediately. Dealer then draws to 17 (stands on soft 17).
- Payouts: win 1:1, **blackjack** (ace + ten-value on first two cards) 3:2, push returns bet.
- Player strategy pluggable (human input or bot).

## Entities
| Entity | Responsibility |
|---|---|
| `Suit`, `Rank` | enums |
| `Card` | rank, suit |
| `Shoe` | decks, deal, reshuffle at penetration |
| `Hand` | cards, `value()` with soft-ace logic, bet, doubled |
| `Player` | name, bankroll, strategy |
| `Strategy` | decides HIT/STAND/DOUBLE (`BasicStrategy`, `DealerRule`) |
| `Game` | round flow and settlement |

Patterns: **Strategy** (player decisions), **Template method** (round flow), **Iterator-like** shoe.

## Code

```python
from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


class Suit(Enum):
    SPADES = "♠"
    HEARTS = "♥"
    DIAMONDS = "♦"
    CLUBS = "♣"


RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]


@dataclass(frozen=True)
class Card:
    rank: str
    suit: Suit

    @property
    def points(self) -> int:
        if self.rank == "A":
            return 1
        return 10 if self.rank in ("J", "Q", "K") else int(self.rank)

    def __str__(self) -> str:
        return f"{self.rank}{self.suit.value}"


class Shoe:
    def __init__(self, decks: int = 6, penetration: float = 0.75, rng: random.Random | None = None):
        self.decks, self.penetration = decks, penetration
        self.rng = rng or random.Random()
        self.cards: list[Card] = []
        self.shuffle()

    def shuffle(self) -> None:
        self.cards = [Card(r, s) for _ in range(self.decks) for s in Suit for r in RANKS]
        self.rng.shuffle(self.cards)
        self._cut = int(len(self.cards) * (1 - self.penetration))

    def needs_shuffle(self) -> bool:
        return len(self.cards) <= self._cut

    def deal(self) -> Card:
        return self.cards.pop()


@dataclass
class Hand:
    bet: int = 0
    cards: list[Card] = field(default_factory=list)
    doubled: bool = False

    def add(self, c: Card) -> None:
        self.cards.append(c)

    def value(self) -> int:
        total = sum(c.points for c in self.cards)
        if any(c.rank == "A" for c in self.cards) and total + 10 <= 21:
            return total + 10                       # one ace counted as 11
        return total

    def is_soft(self) -> bool:
        total = sum(c.points for c in self.cards)
        return any(c.rank == "A" for c in self.cards) and total + 10 <= 21

    def is_blackjack(self) -> bool:
        return len(self.cards) == 2 and self.value() == 21

    def is_bust(self) -> bool:
        return self.value() > 21

    def __str__(self) -> str:
        return f"{' '.join(map(str, self.cards))} ({self.value()})"


class Action(Enum):
    HIT = "hit"
    STAND = "stand"
    DOUBLE = "double"


class Strategy(Protocol):
    def decide(self, hand: Hand, dealer_up: Card) -> Action: ...


class BasicStrategy:
    """Simplified textbook basic strategy (no splits)."""
    def decide(self, hand, dealer_up):
        v, up = hand.value(), (11 if dealer_up.rank == "A" else dealer_up.points)
        first_move = len(hand.cards) == 2
        if hand.is_soft():
            if first_move and v in (17, 18) and 3 <= up <= 6:
                return Action.DOUBLE
            return Action.STAND if v >= 19 or (v == 18 and up <= 8) else Action.HIT
        if first_move and (v == 11 or (v == 10 and up <= 9) or (v == 9 and 3 <= up <= 6)):
            return Action.DOUBLE
        if v >= 17:
            return Action.STAND
        if 13 <= v <= 16:
            return Action.STAND if up <= 6 else Action.HIT
        if v == 12:
            return Action.STAND if 4 <= up <= 6 else Action.HIT
        return Action.HIT


class AlwaysStandOn15:
    def decide(self, hand, dealer_up):
        return Action.STAND if hand.value() >= 15 else Action.HIT


@dataclass
class Player:
    name: str
    bankroll: int
    strategy: Strategy
    unit_bet: int = 100


class Game:
    MIN_BET, MAX_BET = 10, 1000

    def __init__(self, players: list[Player], shoe: Shoe, verbose: bool = True):
        self.players, self.shoe, self.verbose = players, shoe, verbose

    def log(self, *a) -> None:
        if self.verbose:
            print(*a)

    def play_round(self) -> dict[str, int]:
        if self.shoe.needs_shuffle():
            self.shoe.shuffle()
        hands: dict[str, Hand] = {}
        for p in self.players:
            bet = min(max(p.unit_bet, self.MIN_BET), self.MAX_BET, p.bankroll)
            if bet >= self.MIN_BET:
                p.bankroll -= bet
                hands[p.name] = Hand(bet)
        dealer = Hand()
        for _ in range(2):
            for h in hands.values():
                h.add(self.shoe.deal())
            dealer.add(self.shoe.deal())
        up = dealer.cards[0]
        self.log(f"dealer shows {up}")

        by_name = {p.name: p for p in self.players}
        for name, h in hands.items():
            p = by_name[name]
            while not h.is_blackjack() and not h.is_bust() and h.value() < 21:
                act = p.strategy.decide(h, up)
                if act is Action.DOUBLE and len(h.cards) == 2 and p.bankroll >= h.bet:
                    p.bankroll -= h.bet
                    h.bet *= 2
                    h.doubled = True
                    h.add(self.shoe.deal())
                    break
                if act is Action.STAND:
                    break
                h.add(self.shoe.deal())                  # HIT (or DOUBLE not allowed -> hit)
            self.log(f"  {name}: {h}{' doubled' if h.doubled else ''}{' BUST' if h.is_bust() else ''}")

        live = [h for h in hands.values() if not h.is_bust() and not h.is_blackjack()]
        if live and not dealer.is_blackjack():
            while dealer.value() < 17:                   # stands on soft 17
                dealer.add(self.shoe.deal())
        self.log(f"  dealer: {dealer}{' BUST' if dealer.is_bust() else ''}")

        results = {}
        for name, h in hands.items():
            p = by_name[name]
            if h.is_bust():
                payout, res = 0, "lose"
            elif h.is_blackjack() and not dealer.is_blackjack():
                payout, res = h.bet + h.bet * 3 // 2, "blackjack"
            elif dealer.is_blackjack() and not h.is_blackjack():
                payout, res = 0, "lose"
            elif dealer.is_bust() or h.value() > dealer.value():
                payout, res = 2 * h.bet, "win"
            elif h.value() == dealer.value():
                payout, res = h.bet, "push"
            else:
                payout, res = 0, "lose"
            p.bankroll += payout
            results[name] = payout - h.bet
            self.log(f"  {name} {res} {payout - h.bet:+d} -> bankroll {p.bankroll}")
        return results


def main() -> None:
    h = Hand(cards=[Card("A", Suit.SPADES), Card("6", Suit.HEARTS)])
    print("A+6:", h.value(), "soft" if h.is_soft() else "hard")
    h.add(Card("9", Suit.CLUBS))
    print("A+6+9:", h.value(), "soft" if h.is_soft() else "hard")
    h2 = Hand(cards=[Card("A", Suit.SPADES), Card("A", Suit.HEARTS), Card("9", Suit.CLUBS)])
    print("A+A+9:", h2.value(), "| blackjack A+K:",
          Hand(cards=[Card("A", Suit.SPADES), Card("K", Suit.HEARTS)]).is_blackjack())

    shoe = Shoe(decks=6, rng=random.Random(11))
    players = [Player("asha", 1000, BasicStrategy()), Player("ravi", 1000, AlwaysStandOn15())]
    game = Game(players, shoe)
    for rnd in range(1, 4):
        print(f"--- round {rnd}")
        game.play_round()

    sim_shoe = Shoe(decks=6, rng=random.Random(2026))
    bots = [Player("basic", 10**9, BasicStrategy()), Player("stand15", 10**9, AlwaysStandOn15())]
    sim = Game(bots, sim_shoe, verbose=False)
    totals = {"basic": 0, "stand15": 0}
    rounds = 20_000
    for _ in range(rounds):
        for k, v in sim.play_round().items():
            totals[k] += v
    for k, v in totals.items():
        print(f"{k:<8} edge over {rounds} rounds: {v / (rounds * 100):+.2%} per unit bet")


if __name__ == "__main__":
    main()
```

Output:

```
A+6: 17 soft
A+6+9: 16 hard
A+A+9: 21 | blackjack A+K: True
--- round 1
dealer shows 5♦
  asha: J♥ K♣ (20)
  ravi: A♦ A♠ 7♣ (19)
  dealer: 5♦ 2♣ 4♣ 3♠ 10♦ (24) BUST
  asha win +100 -> bankroll 1100
  ravi win +100 -> bankroll 1100
--- round 2
dealer shows 8♥
  asha: 5♣ K♣ 3♥ (18)
  ravi: 10♣ 8♥ (18)
  dealer: 8♥ 8♣ 9♥ (25) BUST
  asha win +100 -> bankroll 1200
  ravi win +100 -> bankroll 1200
--- round 3
dealer shows 3♦
  asha: 8♣ 8♠ (16)
  ravi: 10♣ J♠ (20)
  dealer: 3♦ 7♦ 5♦ 6♥ (21)
  asha lose -100 -> bankroll 1100
  ravi lose -100 -> bankroll 1100
basic    edge over 20000 rounds: -0.12% per unit bet
stand15  edge over 20000 rounds: -6.03% per unit bet
```

The shuffle is seeded, so the output is reproducible. The simulation shows why strategy matters. Basic strategy loses
about 0.1% per bet in this run; the textbook house edge is about 0.5%, and 20,000 rounds is a noisy sample. The naive
"stand on 15" rule loses about 6%. In round 1, ravi's `A A 7` is 19 because one ace counts as 11 and the other as 1.

## Design decisions
- **Soft-ace rule in one place** (`Hand.value`): count all aces as 1, then add 10 once if it doesn't bust. At most one ace can ever be 11.
- **Strategy objects for decisions**: the same `Game` runs human input, basic strategy, or a dealer rule.
- **Shoe with penetration**: reshuffle at 75% dealt like real casinos (counting cards would otherwise get easier).
- **Integer chips**, blackjack pays `bet * 3 // 2`.
- **Simulation** proves the strategy matters: basic strategy loses far less than a naive rule.

## Follow-up questions
- **Splits** (pairs) → a player has a list of hands; each hand is played separately.
- **Insurance** when the dealer shows an ace; **surrender**.
- **Multiplayer online**: game state machine per table, server-authoritative shuffle, timers per decision (see Chapter 23 WebSockets).
- **Card counting detection** for casino ops: track bet size variance vs true count.
