import random
import time

from pokerbot.bots import Maniac, RandomBot
from pokerbot.cards import parse_cards
from pokerbot.engine import Table
from pokerbot.match import play_match


class Script:
    """Plays a fixed list of moves, then checks/folds."""

    def __init__(self, *moves):
        self.moves = list(moves)
        self.seen = []

    def act(self, v):
        self.seen.append(v)
        if self.moves:
            return self.moves.pop(0)
        return "check" if v.can_check else "fold"


def deal(*holes, board):
    return [tuple(parse_cards(h)) for h in holes], parse_cards(board)


def test_side_pots():
    # seat 0: best hand, shortest stack. seat 1: second best. seat 2: worst, covers everyone.
    # seat 2 acts first (left of the big blind), then calls both shoves.
    bots = [Script("allin"), Script("allin"), Script("call", "call")]
    table = Table(bots, stack=[1000, 3000, 10_000])
    cards = deal("Ah As", "Kh Ks", "7c 2d", board="2h 5d 9c Jd 3s")
    deltas = table.play_hand(deal=cards, button=2)

    # main pot 3 x 1000 goes to seat 0, side pot 2 x 2000 goes to seat 1
    assert deltas == [2000, 1000, -3000]


def test_split_pot_when_board_plays():
    bots = [Script("call"), Script("check")]
    table = Table(bots)
    cards = deal("2c 3d", "4c 5d", board="Ah Kh Qh Jh Th")
    assert table.play_hand(deal=cards, button=0) == [0, 0]


def test_heads_up_button_posts_small_blind_and_acts_first_preflop():
    a, b = Script("call"), Script()
    table = Table([a, b])
    table.play_hand(button=0)
    first = a.seen[0]
    assert first.street == "preflop" and first.to_call == 50 and first.position == "BTN"
    order = [(h[0], h[1]) for h in table.history]
    assert order[:2] == [("preflop", 0), ("preflop", 1)]
    assert order[2:4] == [("flop", 1), ("flop", 0)]  # BB acts first after the flop


def test_raise_below_minimum_is_bumped_up():
    bots = [Script(("raise", 150)), Script(), Script()]
    table = Table(bots)
    table.play_hand(button=2)  # seat 0 is the small blind here
    raises = [h for h in table.history if h[2] == "raise"]
    assert raises[0][3] == 200


def test_raise_above_stack_becomes_all_in():
    bots = [Script(("raise", 99_999)), Script("call")]
    table = Table(bots, stack=5000)
    table.play_hand(button=0)
    assert table.contrib == [5000, 5000]


def test_bad_bots_get_folded_not_crashed():
    class Crashes:
        def act(self, v):
            raise RuntimeError("boom")

    class Slow:
        def act(self, v):
            time.sleep(0.03)
            return ("raise", 10**6)

    table = Table([Crashes(), Slow(), Script()], time_limit=0.01)
    for _ in range(6):
        table.play_hand()
    assert table.errors[0] > 0 and table.timeouts[1] > 0
    assert sum(table.net) == 0


def test_check_facing_a_bet_is_treated_as_call():
    bots = [Script(("raise", 300)), Script("check")]
    table = Table(bots)
    table.play_hand(deal=deal("Ah Ad", "Kh Kd", board="2c 3c 4c 8d 9s"), button=0)
    assert table.history[1][2] == "call"


def test_chips_are_conserved_under_random_play():
    rng = random.Random(7)
    for players in range(2, 9):
        bots = [RandomBot(seed=i) if i % 2 else Maniac(seed=i) for i in range(players)]
        stacks = [rng.choice([500, 2000, 10_000]) for _ in range(players)]
        table = Table(bots, stack=stacks, seed=players)
        for _ in range(400):
            deltas = table.play_hand()
            assert sum(deltas) == 0
            assert all(s >= 0 for s in table.stacks)
            assert all(-d <= st for d, st in zip(deltas, stacks))


def test_duplicate_mode_gives_every_seat_every_hand():
    holes_seen = [set() for _ in range(3)]

    class Recorder(Script):
        def __init__(self, seat):
            super().__init__()
            self.seat = seat

        def act(self, v):
            holes_seen[self.seat].add((v.hole, v.position))
            return "call" if v.street == "preflop" else "check"

    play_match([Recorder(i) for i in range(3)], hands=3, seed=1, duplicate=True)
    assert holes_seen[0] == holes_seen[1] == holes_seen[2]
    assert len(holes_seen[0]) == 3


def test_same_seed_same_result():
    def run():
        bots = [Maniac(seed=1), RandomBot(seed=2), Maniac(seed=3)]
        return play_match(bots, hands=200, seed=5).units

    assert run() == run()
