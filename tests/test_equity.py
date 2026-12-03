import random

from pokerbot.cards import parse_cards
from pokerbot.equity import PERCENTILE, equity, hand_percentile


def eq(hole, board="", opps=1, iters=20_000):
    return equity(parse_cards(hole), parse_cards(board), opps, iters=iters, rng=random.Random(1))


def test_known_preflop_equities():
    # Published values: AA vs random 85.2%, AA vs 5 random 49.2%, 72o vs random 34.6%
    assert abs(eq("Ah As") - 0.852) < 0.01
    assert abs(eq("Ah As", opps=5, iters=8000) - 0.492) < 0.02
    assert abs(eq("7c 2d") - 0.346) < 0.01


def test_made_nuts_and_dead_hands():
    assert eq("Ah Kh", "Qh Jh Th 2c 3d", opps=3, iters=500) == 1.0
    assert eq("2c 3d", "Ah Kh Qh Jh Th", opps=2, iters=500) < 0.5  # board plays, everyone splits


def test_ranges_tighten_equity():
    wide = equity(parse_cards("Ac Qd"), [], [1.0], iters=8000, rng=random.Random(2))
    tight = equity(parse_cards("Ac Qd"), [], [0.05], iters=8000, rng=random.Random(2))
    assert tight < wide - 0.15


def test_time_limit_is_respected():
    import time
    start = time.perf_counter()
    equity(parse_cards("Ah Kd"), [], 7, iters=10**9, time_limit=0.05)
    assert time.perf_counter() - start < 0.2


def test_percentiles():
    assert len(PERCENTILE) == 169
    assert hand_percentile(parse_cards("Ah As")) < 0.01
    assert hand_percentile(parse_cards("7c 2d")) > 0.9
    assert max(PERCENTILE.values()) == 1.0
