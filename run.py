import argparse
import random
import time

from pokerbot.bots import CallingStation, FoldBot, Maniac, MonteBot, RandomBot
from pokerbot.match import play_match
from pokerbot.mybot import Config, MyBot

OPPONENTS = {
    "station": lambda seed: CallingStation(),
    "foldbot": lambda seed: FoldBot(),
    "maniac": lambda seed: Maniac(seed=seed),
    "monte": lambda seed: MonteBot(),
    "random": lambda seed: RandomBot(seed=seed),
}
RING = ["station", "foldbot", "maniac", "monte", "random", "station", "monte"]


def lineup(hero, heads_up=False, vs="monte", seed=None):
    names = [vs] if heads_up else RING
    return [hero] + [OPPONENTS[n](seed) for n in names]


def print_result(result, elapsed):
    print(f"\n{result.hands} hands in {elapsed:.1f}s"
          f"{f' (duplicate, {len(result.units)} deals x {result.hands_per_unit} seats)' if result.hands_per_unit > 1 else ''}\n")
    print(f"{'seat':<5}{'bot':<10}{'bb/100':>10}{'95% CI':>20}{'p50 ms':>9}{'p99 ms':>9}{'err':>5}{'t/o':>5}")
    for seat, name in enumerate(result.names):
        est = result.bb100(seat)
        lo, hi = est.ci95
        print(f"{seat:<5}{name:<10}{est.mean:>10.1f}{f'[{lo:.0f}, {hi:.0f}]':>20}"
              f"{result.latency_ms(seat, 0.5):>9.1f}{result.latency_ms(seat, 0.99):>9.1f}"
              f"{result.errors[seat]:>5}{result.timeouts[seat]:>5}")


def main():
    p = argparse.ArgumentParser(description="Play mybot against practice opponents.")
    p.add_argument("--hands", type=int, default=500)
    p.add_argument("--heads-up", action="store_true")
    p.add_argument("--vs", default="monte", choices=OPPONENTS)
    p.add_argument("--duplicate", action="store_true", help="replay each deal from every seat to cancel card luck")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--verbose", action="store_true")
    p.add_argument("--set", nargs="*", default=[], metavar="KEY=VALUE", help="override mybot settings")
    args = p.parse_args()

    random.seed(args.seed)
    hero = MyBot(Config.parse(args.set), seed=args.seed)
    bots = lineup(hero, args.heads_up, args.vs, args.seed)

    start = time.time()
    result = play_match(bots, args.hands, seed=args.seed, duplicate=args.duplicate, verbose=args.verbose)
    assert sum(sum(u) for u in result.units) == 0, "chips leaked"
    print_result(result, time.time() - start)


if __name__ == "__main__":
    main()
