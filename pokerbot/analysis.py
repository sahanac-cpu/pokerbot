from collections import defaultdict

from .equity import PERCENTILE, hand_key
from .replay import replay
from .stats import estimate

HAND_COMBOS = {k: 6 if len(k) == 2 else 4 if k.endswith("s") else 12 for k in PERCENTILE}


class PlayerStats:
    def __init__(self):
        self.results = []
        self.vpip = self.pfr = 0
        self.post_raises = self.post_calls = 0
        self.faced_bet = self.folded_to_bet = 0

    def summary(self, bb):
        n = len(self.results)
        return {
            "hands": n,
            "vpip": self.vpip / n,
            "pfr": self.pfr / n,
            "aggression": self.post_raises / max(self.post_calls, 1),
            "fold_to_bet": self.folded_to_bet / max(self.faced_bet, 1),
            "bb100": estimate(self.results, scale=100 / bb),
        }


def check_engine(hands):
    """How many recorded hands our dealer reproduces chip for chip (odd-chip splits allowed)."""
    exact = odd_chip = broken = 0
    for hand in hands:
        deltas, errors, leftover = replay(hand)
        if errors or leftover:
            broken += 1
        elif deltas == hand.results:
            exact += 1
        elif all(abs(a - b) <= 0.5 for a, b in zip(deltas, hand.results)):
            odd_chip += 1
        else:
            broken += 1
    return exact, odd_chip, broken


def player_stats(hands):
    stats = defaultdict(PlayerStats)

    for hand in hands:
        played_pre, raised_pre = set(), set()

        def watch(v, act, amount):
            st = stats[hand.players[v.seat]]
            if v.street == "preflop":
                if act == "raise" or (act == "call" and v.to_call > 0):
                    played_pre.add(v.seat)
                if act == "raise":
                    raised_pre.add(v.seat)
            else:
                if act == "raise":
                    st.post_raises += 1
                elif act == "call" and v.to_call > 0:
                    st.post_calls += 1
                if v.to_call > 0:
                    st.faced_bet += 1
                    st.folded_to_bet += act == "fold"

        replay(hand, watch)
        for seat, name in enumerate(hand.players):
            st = stats[name]
            st.results.append(hand.results[seat])
            st.vpip += seat in played_pre
            st.pfr += seat in raised_pre

    return {name: st.summary(hands[0].blinds[1]) for name, st in stats.items()}


def play_frequency(hands, players=None):
    """For each of the 169 starting hands: how often it was played voluntarily preflop."""
    dealt = defaultdict(int)
    played = defaultdict(int)

    for hand in hands:
        voluntary = set()

        def watch(v, act, amount):
            if v.street == "preflop" and (act == "raise" or (act == "call" and v.to_call > 0)):
                voluntary.add(v.seat)

        replay(hand, watch)
        for seat, hole in enumerate(hand.holes):
            if players and hand.players[seat] not in players:
                continue
            key = hand_key(hole)
            dealt[key] += 1
            played[key] += seat in voluntary

    return {k: played[k] / dealt[k] for k in dealt}, dict(dealt)


def ranking_from_frequency(freq):
    """Turn play frequencies into the same 0..1 percentile scale the bot uses."""
    order = sorted(freq, key=lambda k: freq[k], reverse=True)
    table, seen = {}, 0
    for key in order:
        seen += HAND_COMBOS[key]
        table[key] = seen / 1326
    return table


def spearman(a, b):
    keys = list(a)
    rank = lambda d: {k: i for i, k in enumerate(sorted(keys, key=d.get))}
    ra, rb = rank(a), rank(b)
    n = len(keys)
    d2 = sum((ra[k] - rb[k]) ** 2 for k in keys)
    return 1 - 6 * d2 / (n * (n * n - 1))


def _kind(decision, can_check):
    if isinstance(decision, tuple):
        decision = decision[0]
    if decision in ("raise", "bet", "allin"):
        return "raise"
    if decision == "fold" and not can_check:
        return "fold"
    return "call"


def agreement(hands, make_bot, who="Pluribus"):
    """
    At every decision `who` made, ask our bot what it would do in the same spot.
    Returns one record per decision: (street, real action, bot action).
    Moves are bucketed into fold / check-call / bet-raise; sizes are ignored.
    """
    records = []
    for hand in hands:
        if who not in hand.players:
            continue
        seat = hand.players.index(who)
        bot = make_bot()

        def watch(v, act, amount):
            if v.seat != seat:
                return
            try:
                mine = bot.act(v)
            except Exception:
                mine = "fold"
            street = "preflop" if v.street == "preflop" else "postflop"
            records.append((street, _kind(act, v.can_check), _kind(mine, v.can_check)))

        replay(hand, watch, observers=[bot])
    return records
