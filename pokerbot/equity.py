import json
import os
import random
import time

from .cards import DECK, RANKS, evaluate, rank, suit


def _chen(hi, lo, suited):
    points = {14: 10, 13: 8, 12: 7, 11: 6}
    score = points.get(hi, hi / 2)
    if hi == lo:
        return max(score * 2, 5)
    if suited:
        score += 2
    gap = hi - lo - 1
    score -= [0, 1, 2, 4][gap] if gap < 4 else 5
    if gap <= 1 and hi < 12:
        score += 1
    return score


def hand_key(hole):
    a, b = sorted(hole, key=rank, reverse=True)
    hi, lo = rank(a), rank(b)
    if hi == lo:
        return RANKS[hi - 2] * 2
    return RANKS[hi - 2] + RANKS[lo - 2] + ("s" if suit(a) == suit(b) else "o")


def _build_percentiles():
    hands = []
    for hi in range(2, 15):
        for lo in range(2, hi + 1):
            if hi == lo:
                hands.append((RANKS[hi - 2] * 2, _chen(hi, lo, False), 6))
            else:
                name = RANKS[hi - 2] + RANKS[lo - 2]
                hands.append((name + "s", _chen(hi, lo, True), 4))
                hands.append((name + "o", _chen(hi, lo, False), 12))
    hands.sort(key=lambda h: h[1], reverse=True)

    table, seen = {}, 0
    for name, _, combos in hands:
        seen += combos
        table[name] = seen / 1326
    return table


PERCENTILE = _build_percentiles()


def hand_percentile(hole, table=None):
    """0.005 for AA, 1.0 for the worst hand. Lower is better."""
    return (table or PERCENTILE)[hand_key(hole)]


def load_ranking(name):
    """'chen' (formula) or 'pros' (how often the human pros in the Pluribus games played each hand)."""
    if name == "chen":
        return PERCENTILE
    path = os.path.join(os.path.dirname(__file__), "data", f"ranking_{name}.json")
    with open(path) as f:
        return json.load(f)


def _deal_from_range(deck, top, rng, ranking, tries=30):
    for _ in range(tries):
        i, j = rng.sample(range(len(deck)), 2)
        hole = (deck[i], deck[j])
        if top >= 1.0 or ranking[hand_key(hole)] <= top:
            break
    for idx in sorted((i, j), reverse=True):
        deck.pop(idx)
    return hole


def equity(hole, board, opponents, iters=2000, time_limit=None, rng=random, ranking=None):
    """
    Monte Carlo equity of `hole` against opponents.
    `opponents` is either a count or a list of range widths (1.0 = any two cards).
    """
    if isinstance(opponents, int):
        opponents = [1.0] * opponents
    if not opponents:
        return 1.0

    dead = set(hole) | set(board)
    base = [c for c in DECK if c not in dead]
    need = 5 - len(board)
    deadline = time.perf_counter() + time_limit if time_limit else None

    won = 0.0
    n = 0
    while n < iters:
        if deadline and n % 50 == 0 and time.perf_counter() > deadline:
            break
        deck = base[:]
        opp_holes = [_deal_from_range(deck, top, rng, ranking or PERCENTILE) for top in opponents]
        runout = board + rng.sample(deck, need)

        mine = evaluate(list(hole) + runout)
        best = max(evaluate(list(h) + runout) for h in opp_holes)
        if mine > best:
            won += 1
        elif mine == best:
            ties = 1 + sum(evaluate(list(h) + runout) == mine for h in opp_holes)
            won += 1 / ties
        n += 1

    return won / n if n else 0.5
