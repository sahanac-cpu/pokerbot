"""Two real hands from the Pluribus games (PHH dataset, MIT license) used as fixtures."""
from pokerbot.analysis import agreement, player_stats
from pokerbot.cards import parse_cards
from pokerbot.mybot import Config, MyBot
from pokerbot.phh import parse
from pokerbot.replay import replay

CHECKED_DOWN = """
variant = 'NT'
ante_trimming_status = true
antes = [0, 0, 0, 0, 0, 0]
blinds_or_straddles = [50, 100, 0, 0, 0, 0]
min_bet = 100
starting_stacks = [10000, 10000, 10000, 10000, 10000, 10000]
actions = ['d dh p1 6s8h', 'd dh p2 Ah8s', 'd dh p3 4h3d', 'd dh p4 2s5c', 'd dh p5 6cQd', 'd dh p6 8c5h', 'p3 f', 'p4 f', 'p5 f', 'p6 f', 'p1 cc', 'p2 cc', 'd db JcQh3s', 'p1 cc', 'p2 cc', 'd db 2d', 'p1 cc', 'p2 cc', 'd db Qs', 'p1 cc', 'p2 cc', 'p1 sm 6s8h', 'p2 sm Ah8s']
hand = 63
players = ['Bill', 'MrBlue', 'Pluribus', 'MrWhite', 'Budd', 'MrOrange']
finishing_stacks = [9900, 10100, 10000, 10000, 10000, 10000]
"""

ALL_IN_ON_TURN = """
variant = 'NT'
ante_trimming_status = true
antes = [0, 0, 0, 0, 0, 0]
blinds_or_straddles = [50, 100, 0, 0, 0, 0]
min_bet = 100
starting_stacks = [10000, 10000, 10000, 10000, 10000, 10000]
actions = ['d dh p1 3h5h', 'd dh p2 7dAd', 'd dh p3 4s7s', 'd dh p4 Th3s', 'd dh p5 Ks3d', 'd dh p6 9dAc', 'p3 f', 'p4 f', 'p5 f', 'p6 cbr 225', 'p1 f', 'p2 cc', 'd db As9c7c', 'p2 cc', 'p6 cbr 350', 'p2 cc', 'd db 2h', 'p2 cc', 'p6 cbr 2000', 'p2 cbr 9425', 'p6 cc', 'p2 sm 7dAd', 'p6 sm 9dAc', 'd db 2s']
hand = 7
players = ['Budd', 'MrOrange', 'Bill', 'MrBlue', 'Pluribus', 'MrWhite']
finishing_stacks = [9950, 0, 10000, 10000, 10000, 20050]
"""


def test_parse():
    hand = parse(ALL_IN_ON_TURN)
    assert hand.players[4] == "Pluribus"
    assert hand.holes[1] == tuple(parse_cards("7d Ad"))
    assert hand.board == parse_cards("As 9c 7c 2h 2s")
    assert ("turn", 1, "raise", 9425) in hand.actions
    assert hand.results == [-50, -10000, 0, 0, 0, 10050]


def test_engine_reproduces_real_hands():
    for text in (CHECKED_DOWN, ALL_IN_ON_TURN):
        hand = parse(text)
        deltas, errors, leftover = replay(hand)
        assert (deltas, errors, leftover) == (hand.results, 0, [])


def test_tampered_history_is_caught():
    hand = parse(ALL_IN_ON_TURN)
    hand.actions = [a for a in hand.actions if a != ("turn", 5, "call", 0)]
    deltas, errors, leftover = replay(hand)
    assert deltas != hand.results


def test_player_stats():
    stats = player_stats([parse(CHECKED_DOWN), parse(ALL_IN_ON_TURN)])
    assert stats["MrWhite"]["vpip"] == 0.5     # raised in one of his two hands
    assert stats["MrWhite"]["pfr"] == 0.5
    assert stats["MrOrange"]["hands"] == 2


def test_agreement_runs_on_real_spots():
    hands = [parse(CHECKED_DOWN), parse(ALL_IN_ON_TURN)]
    records = agreement(hands, lambda: MyBot(Config(iters=100, think_time=None), seed=1))
    assert records == [("preflop", "fold", "fold"), ("preflop", "fold", "fold")]
