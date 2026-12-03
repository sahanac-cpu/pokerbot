# pokerbot

No-limit hold'em bot and a local table to test it against. Plain Python 3, no dependencies.

```
python3 run.py                          # 8-handed, 500 hands
python3 run.py --hands 2000 --seed 3
python3 run.py --heads-up --vs maniac   # station, foldbot, maniac, monte, random
python3 run.py --hands 3 --verbose      # watch hands play out
python3 test_cards.py
```

## Files

| file | what |
|---|---|
| `cards.py` | card parsing (`Ah`, `A♥`, `10s`), 7-card hand evaluator |
| `equity.py` | preflop hand rankings, Monte Carlo equity with a time cap |
| `engine.py` | the dealer: blinds, betting rounds, min-raises, side pots, timeouts |
| `bots.py` | practice opponents |
| `mybot.py` | the bot |
| `run.py` | runs a match, prints bb/100 per seat |

## Writing a bot

A bot is any object with `act(view)`. It can also have `observe(event)` and `deal(seat, hole)`.

`act` returns `"fold"`, `"check"`, `"call"`, `("raise", amount)` or `"allin"`.
Raises are **raise to**, not raise by. The engine clamps anything illegal, and turns
exceptions or timeouts into check/fold, the way a real dealer would.

Events passed to `observe`: `new_hand`, `blind`, `board`, `action`, `showdown`, `hand_end`.

## How mybot plays

- **Preflop:** opens a range that depends on position (10% UTG up to 40% on the button). How
  often it calls or 3-bets a raise depends on how loose that raiser has been. Against players
  who fold nearly every hand, it steals with any two cards.
- **Postflop:** Monte Carlo equity against each opponent's estimated range (from their
  preflop raise/call rates), then compares it with the pot odds. Value-bets bigger against
  calling stations, never bluffs them, and bluffs heads-up players who fold a lot.
- **Stats per seat:** VPIP, PFR, aggression and fold-to-bet. Rates start from a prior so a
  few hands don't swing them.

## On the day

The real dealer's protocol is unknown until the event. Write a small adapter that parses
its messages into a `View` and turns `act()`'s return value into its reply format. The rest
stays the same.
