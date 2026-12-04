import random
import time
from dataclasses import dataclass, field

from .cards import cards_str, evaluate, new_deck

STREETS = ["preflop", "flop", "turn", "river"]


def position_names(n):
    if n == 2:
        return ["BTN", "BB"]
    late = ["UTG", "UTG1", "MP", "HJ", "CO"]
    return ["BTN", "SB", "BB"] + late[len(late) - (n - 3):]


@dataclass
class View:
    """Everything a bot is allowed to see when it's asked to act."""
    seat: int
    hole: tuple
    board: list
    street: str
    pot: int
    to_call: int
    my_stack: int
    my_bet: int
    current_bet: int
    min_raise_to: int
    max_raise_to: int
    big_blind: int
    button: int
    position: str
    num_players: int
    active: list
    stacks: dict
    history: list = field(default_factory=list)

    @property
    def can_check(self):
        return self.to_call == 0

    @property
    def can_raise(self):
        return self.max_raise_to > self.current_bet

    @property
    def opponents_in_hand(self):
        return [s for s in self.active if s != self.seat]

    @property
    def street_history(self):
        return [h for h in self.history if h[0] == self.street]


class Table:
    def __init__(self, bots, stack=10_000, small_blind=50, big_blind=100,
                 time_limit=1.0, seed=None, verbose=False, observers=()):
        self.bots = bots
        self.observers = list(observers)
        self.n = len(bots)
        self.start_stacks = list(stack) if isinstance(stack, (list, tuple)) else [stack] * self.n
        self.sb, self.bb = small_blind, big_blind
        self.time_limit = time_limit
        self.rng = random.Random(seed)
        self.verbose = verbose
        self.button = 0
        self.hand_no = 0
        self.net = [0] * self.n
        self.timeouts = [0] * self.n
        self.errors = [0] * self.n
        self.hand_results = []
        self.decision_times = [[] for _ in range(self.n)]

    def log(self, msg):
        if self.verbose:
            print(msg)

    def broadcast(self, event):
        for bot in self.bots + self.observers:
            observe = getattr(bot, "observe", None)
            if observe:
                try:
                    observe(event)
                except Exception:
                    pass

    def seat_after(self, seat, k=1):
        return (seat + k) % self.n

    def deal_cards(self):
        deck = new_deck(rng=self.rng)
        holes = [(deck.pop(), deck.pop()) for _ in range(self.n)]
        return holes, [deck.pop() for _ in range(5)]

    def play_hand(self, deal=None, button=None):
        """Play one hand. `deal` = (holes per seat, 5 board cards) replays a fixed deal."""
        self.hand_no += 1
        n = self.n
        if button is not None:
            self.button = button
        self.stacks = list(self.start_stacks)
        self.bets = [0] * n
        self.contrib = [0] * n
        self.folded = [False] * n
        self.history = []
        self.board = []

        self.holes, runout = deal or self.deal_cards()
        names = position_names(n)
        self.positions = {self.seat_after(self.button, i): names[i] for i in range(n)}

        if n == 2:
            sb_seat, bb_seat = self.button, self.seat_after(self.button)
        else:
            sb_seat, bb_seat = self.seat_after(self.button), self.seat_after(self.button, 2)

        self.log(f"\n=== hand {self.hand_no}, button seat {self.button} ===")
        self.broadcast(("new_hand", self.hand_no, self.button, n))
        for s in range(n):
            on_deal = getattr(self.bots[s], "deal", None)
            if on_deal:
                on_deal(s, self.holes[s])

        self._put_in(sb_seat, self.sb)
        self._put_in(bb_seat, self.bb)
        self.broadcast(("blind", sb_seat, self.sb))
        self.broadcast(("blind", bb_seat, self.bb))

        for street_i, street in enumerate(STREETS):
            if street_i:
                self.board = runout[:street_i + 2]
                self.log(f"  {street}: {cards_str(self.board)}")
                self.broadcast(("board", street, list(self.board)))

            first = self.seat_after(bb_seat) if street == "preflop" else self.seat_after(self.button)
            self._betting_round(street, first)
            if self._live_count() == 1:
                break

        deltas = self._award()
        self.button = self.seat_after(self.button)
        return deltas

    def _live_count(self):
        return sum(not f for f in self.folded)

    def _put_in(self, seat, amount):
        amount = min(amount, self.stacks[seat])
        self.stacks[seat] -= amount
        self.bets[seat] += amount
        self.contrib[seat] += amount

    def _betting_round(self, street, first):
        if street != "preflop":
            self.bets = [0] * self.n
            current_bet, raise_size = 0, self.bb
        else:
            current_bet, raise_size = max(self.bets), self.bb

        order = [self.seat_after(first, i) for i in range(self.n)]
        can_act = lambda s: not self.folded[s] and self.stacks[s] > 0
        pending = [s for s in order if can_act(s)]

        if len(pending) <= 1 and all(self.bets[s] >= current_bet for s in pending):
            return

        while pending and self._live_count() > 1:
            seat = pending.pop(0)
            if not can_act(seat):
                continue

            act, amount = self._ask(seat, street, current_bet, raise_size)

            if act == "fold":
                self.folded[seat] = True
            elif act == "call":
                self._put_in(seat, current_bet - self.bets[seat])
            elif act == "raise":
                self._put_in(seat, amount - self.bets[seat])
                raise_size = max(raise_size, amount - current_bet)
                current_bet = amount
                i = order.index(seat)
                pending = [s for s in order[i + 1:] + order[:i] if can_act(s)]

            self.history.append((street, seat, act, self.bets[seat]))
            label = {"raise": "raises to", "call": "calls", "check": "checks", "fold": "folds"}[act]
            amount = self.bets[seat] if act in ("raise", "call") else ""
            self.log(f"  seat {seat} ({self.positions[seat]}) {label} {amount}")
            self.broadcast(("action", street, seat, act, self.bets[seat]))

    def _ask(self, seat, street, current_bet, raise_size):
        to_call = current_bet - self.bets[seat]
        max_to = self.bets[seat] + self.stacks[seat]
        view = View(
            seat=seat, hole=self.holes[seat], board=list(self.board), street=street,
            pot=sum(self.contrib), to_call=min(to_call, self.stacks[seat]),
            my_stack=self.stacks[seat], my_bet=self.bets[seat], current_bet=current_bet,
            min_raise_to=min(current_bet + raise_size, max_to), max_raise_to=max_to,
            big_blind=self.bb, button=self.button, position=self.positions[seat],
            num_players=self.n, active=[s for s in range(self.n) if not self.folded[s]],
            stacks={s: self.stacks[s] for s in range(self.n)}, history=list(self.history),
        )

        start = time.perf_counter()
        try:
            decision = self.bots[seat].act(view)
        except Exception:
            self.errors[seat] += 1
            decision = None
        elapsed = time.perf_counter() - start
        self.decision_times[seat].append(elapsed)
        if elapsed > self.time_limit:
            self.timeouts[seat] += 1
            decision = None

        return self._legalize(decision, view)

    def _legalize(self, decision, v):
        passive = ("check", 0) if v.can_check else ("call", 0)
        if decision is None:
            return ("check", 0) if v.can_check else ("fold", 0)
        if isinstance(decision, str):
            decision = (decision, 0)
        act, amount = decision[0].lower(), int(decision[1] or 0)

        if act in ("check", "call"):
            return passive
        if act == "allin":
            act, amount = "raise", v.max_raise_to
        if act in ("raise", "bet"):
            if not v.can_raise or v.to_call >= v.my_stack:
                return passive
            amount = max(amount, v.min_raise_to)
            amount = min(amount, v.max_raise_to)
            return ("raise", amount)
        return ("check", 0) if v.can_check else ("fold", 0)

    def _award(self):
        live = [s for s in range(self.n) if not self.folded[s]]
        winnings = [0] * self.n

        if len(live) == 1:
            winnings[live[0]] = sum(self.contrib)
        else:
            scores = {s: evaluate(list(self.holes[s]) + self.board) for s in live}
            for s in live:
                self.broadcast(("showdown", s, self.holes[s]))
                self.log(f"  seat {s} shows {cards_str(self.holes[s])}")

            levels = sorted({self.contrib[s] for s in live})
            prev = 0
            for level in levels:
                pot = sum(min(c, level) - min(c, prev) for c in self.contrib)
                eligible = [s for s in live if self.contrib[s] >= level]
                best = max(scores[s] for s in eligible)
                winners = [s for s in eligible if scores[s] == best]
                share, extra = divmod(pot, len(winners))
                for w in winners:
                    winnings[w] += share
                winnings[winners[0]] += extra
                prev = level
            # chips folded players put in above the top live level
            leftover = sum(self.contrib) - sum(winnings)
            if leftover:
                winnings[max(live, key=lambda s: scores[s])] += leftover

        deltas = [w - c for w, c in zip(winnings, self.contrib)]
        for s in range(self.n):
            self.net[s] += deltas[s]
            if winnings[s]:
                self.log(f"  seat {s} wins {winnings[s]}")
        self.hand_results.append(deltas)
        self.broadcast(("hand_end", deltas))
        return deltas
