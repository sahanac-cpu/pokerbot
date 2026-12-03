"""Throughput numbers: hand evaluator, Monte Carlo equity, and full-table simulation."""
import random
import time

from pokerbot.bots import CallingStation, Maniac
from pokerbot.cards import evaluate
from pokerbot.engine import Table
from pokerbot.equity import equity
from tests.reference_eval import reference_evaluate


def per_second(fn, items, label):
    start = time.perf_counter()
    for x in items:
        fn(x)
    rate = len(items) / (time.perf_counter() - start)
    print(f"{label:<38}{rate:>14,.0f} /s")
    return rate


def main():
    rng = random.Random(0)
    hands = [rng.sample(range(52), 7) for _ in range(100_000)]

    fast = per_second(evaluate, hands, "7-card eval (bitmask + tables)")
    slow = per_second(reference_evaluate, hands[:5000], "7-card eval (reference, 21 combos)")
    print(f"{'speedup':<38}{fast / slow:>14.1f}x\n")

    hole = [48, 49]
    for opps in (1, 3, 7):
        start = time.perf_counter()
        equity(hole, [], opps, iters=5000, rng=rng)
        rate = 5000 / (time.perf_counter() - start)
        print(f"{f'equity sims vs {opps} opp(s)':<38}{rate:>14,.0f} /s")

    table = Table([CallingStation() if i % 2 else Maniac(seed=i) for i in range(8)], seed=1)
    start = time.perf_counter()
    for _ in range(2000):
        table.play_hand()
    print(f"\n{'8-handed hands (engine only)':<38}{2000 / (time.perf_counter() - start):>14,.0f} /s")


if __name__ == "__main__":
    main()
