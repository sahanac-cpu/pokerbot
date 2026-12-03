import argparse
import random
import time

from bots import CallingStation, FoldBot, Maniac, MonteBot, RandomBot
from engine import Table
from mybot import MyBot


def lineup(heads_up, opponent, seed):
    if heads_up:
        opponents = {
            "station": CallingStation(), "foldbot": FoldBot(), "maniac": Maniac(seed=seed),
            "monte": MonteBot(), "random": RandomBot(seed=seed),
        }
        return [MyBot(seed=seed), opponents[opponent]]
    return [
        MyBot(seed=seed), CallingStation(), FoldBot(), Maniac(seed=seed),
        MonteBot(), RandomBot(seed=seed), CallingStation(), MonteBot(),
    ]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--hands", type=int, default=500)
    p.add_argument("--heads-up", action="store_true")
    p.add_argument("--vs", default="monte", help="heads-up opponent: station, foldbot, maniac, monte, random")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--verbose", action="store_true")
    args = p.parse_args()

    random.seed(args.seed)
    bots = lineup(args.heads_up, args.vs, args.seed)
    table = Table(bots, seed=args.seed, verbose=args.verbose)

    start = time.time()
    for i in range(args.hands):
        table.play_hand()
        if not args.verbose and (i + 1) % 100 == 0:
            print(f"  {i + 1} hands, {time.time() - start:.0f}s", flush=True)

    assert sum(table.net) == 0, f"chips leaked: {sum(table.net)}"

    print(f"\n{args.hands} hands in {time.time() - start:.1f}s\n")
    print(f"{'seat':<5}{'bot':<10}{'net':>10}{'bb/100':>10}{'errors':>8}{'timeouts':>10}")
    for seat, bot in enumerate(bots):
        bb100 = table.net[seat] / table.bb / args.hands * 100
        print(f"{seat:<5}{bot.name:<10}{table.net[seat]:>10}{bb100:>10.1f}"
              f"{table.errors[seat]:>8}{table.timeouts[seat]:>10}")


if __name__ == "__main__":
    main()
