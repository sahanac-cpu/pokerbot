# pokerbot

A no-limit hold'em bot plus everything needed to measure it honestly: a dealer that
handles the ugly rules (side pots, min-raises, heads-up blind order), practice opponents,
duplicate matches to cancel card luck, and paired A/B tests with confidence intervals.

Pure Python 3.10+, no dependencies outside the standard library (pytest for tests).

## Results

All numbers from `run.py --seed 2 --duplicate` (heads-up, 6,000 hands each) and
`run.py --seed 1 --duplicate` (8-handed, 8,000 hands). bb/100 = big blinds won per 100 hands.

| Matchup | mybot bb/100 | 95% CI |
|---|---|---|
| Heads-up vs MonteBot (equity-based) | +69 | [39, 100] |
| Heads-up vs FoldBot (nit) | +50 | [33, 67] |
| Heads-up vs RandomBot | +197 | [162, 232] |
| Heads-up vs Maniac | +412 | [346, 478] |
| Heads-up vs CallingStation | +433 | [387, 478] |
| 8-handed ring (duplicate) | +478 | [384, 572] |

In the 8-handed game mybot is profitable but finishes third: the two MonteBots take a
bigger share of the maniac's and random bot's chips. That's the main thing left to improve.

**Variance reduction, measured:**

- Paired A/B tests (`compare.py`) give **4-7x narrower confidence intervals** on the
  difference between two configs than running them independently (standard error 37.8 vs
  9.1 and 41.5 vs 5.9 bb/100 over 3,000 hands), which is roughly 18-50x fewer hands
  for the same certainty.
- Duplicate mode only helps when the two sides play alike. Two identical MonteBots:
  ±96 to ±18 bb/100. mybot against the very different practice bots: almost no change,
  because the swapped hands get played too differently to cancel.

**Speed** (`bench.py`, one core): 370k 7-card evaluations/s, 3.8x the first version and
29x a brute-force evaluator; about 100k equity simulations/s heads-up. p99 decision time
for mybot is around 150 ms 8-handed.

## Quick start

```
python run.py                                   # 8-handed, 500 hands
python run.py --hands 8000 --duplicate --seed 1 # long 8-handed run
python run.py --heads-up --vs maniac --duplicate
python run.py --hands 3 --verbose               # watch it play
python compare.py --b call_margin=0.06 --duplicate --seeds 1 2 3
python bench.py
python -m pytest -q tests
```

On Windows use `python`, on Mac/Linux `python3` if `python` isn't found.

## Layout

```
pokerbot/
  cards.py    card parsing and the hand evaluator
  equity.py   preflop hand rankings, Monte Carlo equity
  engine.py   the dealer
  match.py    plain and duplicate matches
  stats.py    means, standard errors, CIs, paired tests
  bots.py     practice opponents
  mybot.py    the bot
run.py        play a match
compare.py    A/B two configs of mybot
bench.py      speed numbers
tests/        evaluator, equity, engine rules, stats
```

## How it works

**Hand evaluator.** Each 7-card hand is turned into four suit bitmasks and a rank count.
Flushes and straights are lookups into tables precomputed over all 2^15 rank masks, and
the result is packed into one int (category in the top bits, kickers below) so comparing
two hands is a single integer compare. It's checked against all 2,598,960 five-card hands
(textbook category counts, 7,462 distinct values) and against a slow brute-force evaluator
on 20,000 random 7-card matchups.

**Equity.** Monte Carlo: deal the opponents cards from their estimated ranges, deal out the
board, count wins and splits. Error is about sqrt(p(1-p)/N), so 3,000 samples gives roughly
±1 point. A time cap stops it early on slow machines.

**The bot.** Preflop it opens a position-dependent share of hands and adjusts to how loose
each raiser has been. Postflop it estimates each opponent's range from their preflop
action and running stats (VPIP, PFR, aggression, fold-to-bet, all with priors so a few
hands don't swing them), runs equity against those ranges, and compares to pot odds.
Exploits: bigger value bets and no bluffs against calling stations, wider calls against
maniacs, steals against players who fold everything.

**Duplicate matches.** Poker results are mostly noise: one hand's result has a standard
deviation of tens of big blinds. In duplicate mode each deal is replayed once per seat with
the cards and button rotated, so every bot plays every seat's cards. That cancels card
luck when the strategies are similar, and does little when they aren't (see Results).

**A/B tests.** `compare.py` runs two configs on identical deals and opponent random
streams, then tests the per-deal difference. Shared noise drops out of the difference, so
real changes show up with far fewer hands.

## Adapting to a real dealer

The bot only sees a `View` (hole cards, board, pot, amount to call, legal raise range,
action history) and returns `"fold"`, `"check"`, `"call"`, `("raise", amount_to)` or
`"allin"`. To plug into a tournament server, write a small adapter that parses its messages
into a `View` and formats the reply.
