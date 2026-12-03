"""
A/B test two mybot configs on identical cards and opponent seeds.

    python compare.py --b call_margin=0.05 --hands 2000 --seeds 1 2 3

Both versions sit in seat 0 against the same lineup, the same deals and the same
opponent random streams, so most of the noise is shared and cancels in the difference.
"""
import argparse
import random
import time

from pokerbot.match import play_match
from pokerbot.mybot import Config, MyBot
from pokerbot.stats import paired
from run import OPPONENTS, lineup


def run_one(config, args, seed):
    random.seed(seed)
    bots = lineup(MyBot(config, seed=seed), args.heads_up, args.vs, seed)
    return play_match(bots, args.hands, seed=seed, duplicate=args.duplicate)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--a", nargs="*", default=[], metavar="KEY=VALUE")
    p.add_argument("--b", nargs="*", default=[], metavar="KEY=VALUE")
    p.add_argument("--hands", type=int, default=1000)
    p.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    p.add_argument("--heads-up", action="store_true")
    p.add_argument("--vs", default="monte", choices=OPPONENTS)
    p.add_argument("--duplicate", action="store_true")
    args = p.parse_args()

    cfg_a, cfg_b = Config.parse(args.a), Config.parse(args.b)
    a_units, b_units = [], []
    start = time.time()
    for seed in args.seeds:
        ra, rb = run_one(cfg_a, args, seed), run_one(cfg_b, args, seed)
        a_units += ra.chips(0)
        b_units += rb.chips(0)
        print(f"seed {seed}: A {ra.bb100(0)}   B {rb.bb100(0)}  bb/100", flush=True)

    scale = 100 / ra.big_blind / ra.hands_per_unit
    diff = paired(b_units, a_units, scale)
    lo, hi = diff.ci95
    print(f"\nA: {' '.join(args.a) or 'defaults'}")
    print(f"B: {' '.join(args.b) or 'defaults'}")
    print(f"B - A = {diff.mean:+.1f} bb/100, 95% CI [{lo:.1f}, {hi:.1f}], p = {diff.p_value:.3f}"
          f"  ({len(a_units)} paired samples, {time.time() - start:.0f}s)")
    if diff.p_value < 0.05:
        print("B is " + ("better." if diff.mean > 0 else "worse.") + " Significant at 5%.")
    else:
        print("No significant difference. Run more hands or seeds before trusting it.")


if __name__ == "__main__":
    main()
