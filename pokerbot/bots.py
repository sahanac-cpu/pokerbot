"""Practice opponents. Each one is a caricature of a bot you'll probably meet."""
import random

from .equity import equity, hand_percentile


class Bot:
    name = "bot"

    def act(self, v):
        return "check" if v.can_check else "fold"


class CallingStation(Bot):
    name = "station"

    def act(self, v):
        if v.street == "preflop" and hand_percentile(v.hole) > 0.6 and v.to_call > v.big_blind:
            return "fold"
        return "call"


class FoldBot(Bot):
    """Only plays premiums, gives up to any pressure without a big hand."""
    name = "foldbot"

    def act(self, v):
        pct = hand_percentile(v.hole)
        if v.street == "preflop":
            if pct < 0.03:
                return ("raise", v.current_bet * 3)
            if pct < 0.08:
                return "call"
            return "check" if v.can_check else "fold"
        eq = equity(v.hole, v.board, len(v.opponents_in_hand), iters=200)
        if eq > 0.75:
            return ("raise", v.pot)
        if v.can_check:
            return "check"
        return "call" if eq > 0.6 else "fold"


class Maniac(Bot):
    name = "maniac"

    def __init__(self, aggression=0.5, seed=None):
        self.aggression = aggression
        self.rng = random.Random(seed)

    def act(self, v):
        r = self.rng.random()
        if r < self.aggression:
            size = self.rng.choice([0.5, 1.0, 2.0])
            return ("raise", v.current_bet + int(max(v.pot * size, v.big_blind)))
        if r < 0.85:
            return "call"
        return "check" if v.can_check else "fold"


class MonteBot(Bot):
    """Pure equity vs random hands. Bet size scales with how good it thinks it is."""
    name = "monte"

    def act(self, v):
        opps = len(v.opponents_in_hand)
        if v.street == "preflop":
            pct = hand_percentile(v.hole)
            if pct < 0.06:
                return ("raise", v.current_bet + 2 * v.big_blind + v.to_call)
            if pct < 0.25 and v.to_call <= 4 * v.big_blind:
                return "call"
            return "check" if v.can_check else "fold"

        eq = equity(v.hole, v.board, opps, iters=250)
        pot_odds = v.to_call / (v.pot + v.to_call) if v.to_call else 0
        if eq > 0.8:
            return ("raise", v.current_bet + v.pot)
        if eq > 0.6:
            return ("raise", v.current_bet + v.pot // 2)
        if v.can_check:
            return "check"
        return "call" if eq > pot_odds else "fold"


class RandomBot(Bot):
    name = "random"

    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def act(self, v):
        choice = self.rng.choice(["fold", "call", "call", "raise"])
        if choice == "raise":
            return ("raise", v.min_raise_to)
        if choice == "fold" and v.can_check:
            return "check"
        return choice
