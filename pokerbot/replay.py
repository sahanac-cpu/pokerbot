from .cards import DECK
from .engine import Table


class Mismatch(Exception):
    pass


class Recorded:
    """Plays back one player's recorded actions. `watch` sees every decision before it's made."""

    def __init__(self, seat, actions, watch=None):
        self.seat = seat
        self.queue = [a for a in actions if a[1] == seat]
        self.watch = watch

    def act(self, v):
        if not self.queue:
            raise Mismatch(f"seat {self.seat} asked to act with nothing recorded")
        street, _, act, amount = self.queue.pop(0)
        if street != v.street:
            raise Mismatch(f"seat {self.seat} recorded on {street}, asked on {v.street}")
        if self.watch:
            self.watch(v, act, amount)
        if act == "call":
            return "check" if v.can_check else "call"
        return (act, amount)


def full_board(hand):
    used = set(hand.board).union(*map(set, hand.holes))
    filler = [c for c in DECK if c not in used]
    return hand.board + filler[:5 - len(hand.board)]


def replay(hand, watch=None, observers=()):
    """
    Run a recorded hand through our engine. Returns (our chip results, bot errors, unplayed actions).
    PHH lists players from the small blind, so the button is the last seat.
    """
    bots = [Recorded(s, hand.actions, watch) for s in range(hand.n)]
    table = Table(bots, stack=hand.starting_stacks, small_blind=hand.blinds[0],
                  big_blind=hand.blinds[1], time_limit=float("inf"), observers=observers)

    deltas = table.play_hand(deal=(hand.holes, full_board(hand)), button=hand.n - 1)
    leftover = [b.queue for b in bots if b.queue]
    return deltas, sum(table.errors), leftover
