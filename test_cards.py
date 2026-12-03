from cards import evaluate, parse_cards, PAIR, STRAIGHT, FLUSH, FULL_HOUSE, STRAIGHT_FLUSH, TWO_PAIR
from equity import equity, hand_percentile


def score(text):
    return evaluate(parse_cards(text))


def test_categories():
    assert score("Ah Kh Qh Jh Th 2c 3d")[0] == STRAIGHT_FLUSH
    assert score("Ah 2d 3c 4s 5h 9c Kd") == (STRAIGHT, 5)
    assert score("Kh Kd Kc 2s 2h 9c 9d") == (FULL_HOUSE, 13, 9)
    assert score("2h 7h 9h Jh Kh Ad As")[0] == FLUSH
    assert score("Ah Ad Kc Ks Qh Qd 2c") == (TWO_PAIR, 14, 13, 12)


def test_comparisons():
    assert score("Ah Ad 9c 8s 2h") > score("Kh Kd Ac Qs Jh")
    assert score("Ah Ad Kc 8s 2h") > score("As Ac Qc 8d 2d")
    assert score("2h 3h 4h 5h 6h") > score("Ah Ad Ac As Kh")
    assert score("Ah Kd Qc Js Th") == score("As Kc Qd Jh Td")
    assert score("9h 9d 5c 4s 2h")[0] == PAIR


def test_unicode_cards():
    assert parse_cards("K♦︎ Q♥︎ 10♠") == parse_cards("Kd Qh Ts")


def test_percentiles():
    assert hand_percentile(parse_cards("Ah As")) < 0.01
    assert hand_percentile(parse_cards("7c 2d")) > 0.9


def test_equity():
    aa_vs_random = equity(parse_cards("Ah As"), [], 1, iters=3000)
    assert 0.78 < aa_vs_random < 0.92  # vs random hand, ~0.85
    nuts = equity(parse_cards("Ah Kh"), parse_cards("Qh Jh Th 2c 3d"), 3, iters=200)
    assert nuts == 1.0


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
