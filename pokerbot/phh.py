"""
Reader for the PHH hand history format (https://phh.readthedocs.io).
Only what no-limit hold'em needs: deals, folds, check/calls, bets/raises, showdowns.
"""
import ast
import os
from dataclasses import dataclass, field

from .cards import parse_cards


@dataclass
class Hand:
    name: str
    players: list
    blinds: list
    starting_stacks: list
    finishing_stacks: list
    holes: list                      # per player, in seat order (p1 = small blind)
    board: list
    actions: list = field(default_factory=list)   # (street, player_index, act, amount)

    @property
    def n(self):
        return len(self.players)

    @property
    def results(self):
        return [f - s for f, s in zip(self.finishing_stacks, self.starting_stacks)]


def _value(text):
    text = text.strip()
    if text in ("true", "false"):
        return text == "true"
    return ast.literal_eval(text)  # literals only, never runs code


def parse(text, name=""):
    fields_ = {}
    for line in text.splitlines():
        if " = " in line:
            key, value = line.split(" = ", 1)
            fields_[key.strip()] = _value(value)

    n = len(fields_["players"])
    holes = [None] * n
    board = []
    actions = []
    street = 0
    streets = ["preflop", "flop", "turn", "river"]

    for raw in fields_["actions"]:
        parts = raw.split()
        if parts[0] == "d":
            if parts[1] == "dh":
                seat = int(parts[2][1:]) - 1
                holes[seat] = tuple(parse_cards(_split_cards(parts[3])))
            elif parts[1] == "db":
                board += parse_cards(_split_cards(parts[2]))
                street += 1
            continue

        seat = int(parts[0][1:]) - 1
        verb = parts[1]
        if verb == "f":
            actions.append((streets[street], seat, "fold", 0))
        elif verb == "cc":
            actions.append((streets[street], seat, "call", 0))
        elif verb == "cbr":
            actions.append((streets[street], seat, "raise", int(parts[2])))
        elif verb == "sm":
            pass
        else:
            raise ValueError(f"{name}: unsupported action {raw!r}")

    return Hand(
        name=name,
        players=fields_["players"],
        blinds=fields_["blinds_or_straddles"],
        starting_stacks=fields_["starting_stacks"],
        finishing_stacks=fields_["finishing_stacks"],
        holes=holes,
        board=board,
        actions=actions,
    )


def _split_cards(s):
    return " ".join(s[i:i + 2] for i in range(0, len(s), 2))


def load_dir(path):
    hands = []
    for d, _, files in os.walk(path):
        for f in files:
            if f.endswith(".phh"):
                full = os.path.join(d, f)
                with open(full, encoding="utf-8") as fh:
                    hands.append(parse(fh.read(), os.path.relpath(full, path)))
    hands.sort(key=lambda h: h.name)
    return hands
