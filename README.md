# pokerbot

A no-limit hold'em bot plus everything needed to measure it honestly: a dealer that
handles the ugly rules (side pots, min-raises, heads-up blind order), practice opponents,
duplicate matches to cancel card luck, and paired A/B tests with confidence intervals.

Pure Python 3.10+, no dependencies outside the standard library (pytest for tests).

## Results

RESULTS_TABLE

## Quick start

```
python run.py                                   # 8-handed, 500 hands
python run.py --hands 8000 --duplicate --seed 1 # the number worth quoting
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
the cards and button rotated, so every bot plays every seat's cards and card luck mostly
cancels.

**A/B tests.** `compare.py` runs two configs on identical deals and opponent random
streams, then tests the per-deal difference. Shared noise drops out of the difference, so
real changes show up with far fewer hands.

## Adapting to a real dealer

The bot only sees a `View` (hole cards, board, pot, amount to call, legal raise range,
action history) and returns `"fold"`, `"check"`, `"call"`, `("raise", amount_to)` or
`"allin"`. To plug into a tournament server, write a small adapter that parses its messages
into a `View` and formats the reply.
