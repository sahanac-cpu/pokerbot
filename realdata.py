"""
Real-data checks against the 10,000 hands Pluribus played against pros (Brown & Sandholm, 2019),
from the PHH dataset: https://github.com/uoftcprg/phh-dataset (MIT license).

    git clone --depth 1 https://github.com/uoftcprg/phh-dataset
    python realdata.py phh-dataset/data/pluribus

Steps: replay every hand through our dealer, profile the players, build a starting-hand
ranking from how the human pros actually played (Pluribus excluded, so it can be the test
set), then measure how often mybot picks the same action Pluribus did.
"""
import argparse
import collections
import json
import os
import time

from pokerbot.analysis import (agreement, check_engine, play_frequency, player_stats,
                               ranking_from_frequency, spearman)
from pokerbot.equity import PERCENTILE
from pokerbot.mybot import Config, MyBot
from pokerbot.phh import load_dir
from pokerbot.stats import estimate, paired

TEST_PLAYER = "Pluribus"
DATA_DIR = os.path.join(os.path.dirname(__file__), "pokerbot", "data")


def section(title):
    print(f"\n{title}\n{'-' * len(title)}")


def show_players(stats):
    print(f"{'player':<10}{'hands':>7}{'VPIP':>7}{'PFR':>7}{'AF':>6}{'fold/bet':>10}{'bb/100':>9}{'95% CI':>18}")
    for name, s in sorted(stats.items(), key=lambda kv: -kv[1]["hands"]):
        lo, hi = s["bb100"].ci95
        print(f"{name:<10}{s['hands']:>7}{s['vpip']:>7.1%}{s['pfr']:>7.1%}{s['aggression']:>6.2f}"
              f"{s['fold_to_bet']:>10.1%}{s['bb100'].mean:>+9.1f}{f'[{lo:.0f}, {hi:.0f}]':>18}")


def pooled_priors(stats):
    pros = {n: s for n, s in stats.items() if n != TEST_PLAYER}
    total = sum(s["hands"] for s in pros.values())
    avg = lambda key: sum(s[key] * s["hands"] for s in pros.values()) / total
    return {"prior_vpip": round(avg("vpip"), 3), "prior_pfr": round(avg("pfr"), 3),
            "prior_fold_to_bet": round(avg("fold_to_bet"), 3)}


def score(records):
    out = {}
    for street in ("preflop", "postflop"):
        rows = [r for r in records if r[0] == street]
        hits = [float(real == mine) for _, real, mine in rows]
        mix = collections.Counter(real for _, real, _ in rows)
        out[street] = (estimate(hits), max(mix.values()) / len(rows), hits)
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("path", help="folder of .phh files, e.g. phh-dataset/data/pluribus")
    p.add_argument("--hands", type=int, default=None, help="only use the first N hands")
    p.add_argument("--iters", type=int, default=400, help="Monte Carlo samples per bot decision")
    args = p.parse_args()

    start = time.time()
    hands = load_dir(args.path)[:args.hands]
    print(f"loaded {len(hands)} hands in {time.time() - start:.1f}s")

    section("1. Does our dealer reproduce the real hands?")
    exact, odd_chip, broken = check_engine(hands)
    print(f"{exact} exact, {odd_chip} differ only by an odd chip in a split pot, {broken} wrong")

    section("2. Players")
    stats = player_stats(hands)
    show_players(stats)
    priors = pooled_priors(stats)
    print(f"\npooled human priors: {priors}")

    section("3. Starting-hand ranking from real play (humans only)")
    humans = set(stats) - {TEST_PLAYER}
    freq, dealt = play_frequency(hands, players=humans)
    pros_rank = ranking_from_frequency(freq)
    print(f"Spearman correlation with the Chen formula: {spearman(PERCENTILE, pros_rank):.3f}")
    print(f"each hand type was dealt to humans {min(dealt.values())}-{max(dealt.values())} times")
    gap = sorted(PERCENTILE, key=lambda k: pros_rank[k] - PERCENTILE[k])
    print("pros play more than Chen says:", ", ".join(gap[:8]))
    print("pros play less than Chen says:", ", ".join(gap[-8:]))
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(os.path.join(DATA_DIR, "ranking_pros.json"), "w") as f:
        json.dump({k: round(v, 4) for k, v in pros_rank.items()}, f, indent=0, sort_keys=True)

    section(f"4. How often does mybot choose what {TEST_PLAYER} chose?")
    variants = {
        "default": {},
        "pros ranking": {"ranking": "pros"},
        "real priors": priors,
        "both": {"ranking": "pros", **priors},
    }
    results = {}
    for label, overrides in variants.items():
        cfg = Config(iters=args.iters, think_time=None, **overrides)
        results[label] = score(agreement(hands, lambda: MyBot(cfg, seed=1), who=TEST_PLAYER))
        pre, post = results[label]["preflop"], results[label]["postflop"]
        print(f"{label:<14} preflop {pre[0].mean:.1%} (n={pre[0].n})   postflop {post[0].mean:.1%} (n={post[0].n})")

    base = results["default"]
    print(f"\nnaive baseline (always the most common action): "
          f"preflop {base['preflop'][1]:.1%}, postflop {base['postflop'][1]:.1%}")
    for label in list(variants)[1:]:
        for street in ("preflop", "postflop"):
            d = paired(results[label][street][2], base[street][2], scale=100)
            lo, hi = d.ci95
            print(f"{label:<14} vs default, {street:<8}: {d.mean:+.1f} pts [{lo:+.1f}, {hi:+.1f}], p = {d.p_value:.3f}")

    print(f"\ndone in {time.time() - start:.0f}s")


if __name__ == "__main__":
    main()
