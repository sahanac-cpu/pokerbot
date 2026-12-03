import random
from collections import Counter
from itertools import combinations

from pokerbot.cards import (FLUSH, FULL_HOUSE, PAIR, STRAIGHT, STRAIGHT_FLUSH, TWO_PAIR,
                            category, evaluate, parse_cards)
from tests.reference_eval import reference_evaluate


def score(text):
    return evaluate(parse_cards(text))


def test_categories():
    assert category(score("Ah Kh Qh Jh Th 2c 3d")) == STRAIGHT_FLUSH
    assert category(score("Ah 2d 3c 4s 5h 9c Kd")) == STRAIGHT
    assert category(score("Kh Kd Kc 2s 2h 9c 9d")) == FULL_HOUSE
    assert category(score("2h 7h 9h Jh Kh Ad As")) == FLUSH
    assert category(score("Ah Ad Kc Ks Qh Qd 2c")) == TWO_PAIR
    assert category(score("9h 9d 5c 4s 2h")) == PAIR


def test_tricky_comparisons():
    assert score("Ah Ad 9c 8s 2h") > score("Kh Kd Ac Qs Jh")
    assert score("Ah Ad Kc 8s 2h") > score("As Ac Qc 8d 2d")         # kicker
    assert score("6h 5d 4c 3s 2h") > score("Ah 5d 4c 3s 2h")         # 6-high beats wheel
    assert score("Kh Kd Kc 9s 9h 9c 2d") == score("Kh Kd Kc 9s 9h 2c 2d")  # second trips plays as pair
    assert score("Ah Ad Kc Ks Qh Qd Jc") == score("Ah Ad Kc Ks Qh 2d Jc")  # third pair is just a kicker
    assert score("Ah Kd Qc Js Th") == score("As Kc Qd Jh Td")


def test_unicode_cards():
    assert parse_cards("K♦︎ Q♥︎ 10♠") == parse_cards("Kd Qh Ts")


def test_all_5_card_hands():
    """Every one of the 2,598,960 hands lands in the textbook category counts."""
    expected = {8: 40, 7: 624, 6: 3744, 5: 5108, 4: 10200,
                3: 54912, 2: 123552, 1: 1098240, 0: 1302540}
    counts = Counter()
    distinct = set()
    for hand in combinations(range(52), 5):
        s = evaluate(hand)
        counts[category(s)] += 1
        distinct.add(s)
    assert dict(counts) == expected
    assert len(distinct) == 7462  # known number of distinct 5-card hand values


def test_matches_reference_on_random_7_card_hands():
    rng = random.Random(0)
    for _ in range(20_000):
        cards = rng.sample(range(52), 14)
        a, b = cards[:7], cards[7:]
        fast = (evaluate(a) > evaluate(b)) - (evaluate(a) < evaluate(b))
        slow = (reference_evaluate(a) > reference_evaluate(b)) - (reference_evaluate(a) < reference_evaluate(b))
        assert fast == slow, (a, b)
