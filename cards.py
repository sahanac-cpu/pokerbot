import random
from collections import Counter

RANKS = "23456789TJQKA"
SUITS = "shdc"
SUIT_SYMBOLS = {"♠": "s", "♥": "h", "♦": "d", "♣": "c"}

DECK = list(range(52))


def rank(c):
    return c // 4 + 2


def suit(c):
    return c % 4


def parse_card(text):
    text = text.strip().replace("︎", "").replace("️", "")
    r, s = text[:-1], text[-1]
    if r == "10":
        r = "T"
    s = SUIT_SYMBOLS.get(s, s.lower())
    return RANKS.index(r.upper()) * 4 + SUITS.index(s)


def parse_cards(text):
    return [parse_card(t) for t in text.replace(",", " ").split()]


def card_str(c):
    return RANKS[rank(c) - 2] + SUITS[suit(c)]


def cards_str(cards):
    return " ".join(card_str(c) for c in cards)


def new_deck(exclude=(), rng=random):
    deck = [c for c in DECK if c not in set(exclude)]
    rng.shuffle(deck)
    return deck


def _straight_top(ranks):
    rs = set(ranks)
    if 14 in rs:
        rs.add(1)
    for top in range(14, 4, -1):
        if all(r in rs for r in range(top - 4, top + 1)):
            return top
    return 0


HIGH_CARD, PAIR, TWO_PAIR, TRIPS, STRAIGHT, FLUSH, FULL_HOUSE, QUADS, STRAIGHT_FLUSH = range(9)
CATEGORY_NAMES = ["high card", "pair", "two pair", "trips", "straight",
                  "flush", "full house", "quads", "straight flush"]


def evaluate(cards):
    """Score the best 5-card hand out of 5-7 cards. Bigger tuple wins."""
    ranks = [rank(c) for c in cards]
    suit_counts = Counter(suit(c) for c in cards)
    flush_suit, n = suit_counts.most_common(1)[0]

    if n >= 5:
        flush_ranks = sorted((rank(c) for c in cards if suit(c) == flush_suit), reverse=True)
        sf = _straight_top(flush_ranks)
        if sf:
            return (STRAIGHT_FLUSH, sf)

    counts = Counter(ranks)
    groups = sorted(counts.items(), key=lambda kv: (kv[1], kv[0]), reverse=True)
    distinct = sorted(counts, reverse=True)

    if groups[0][1] == 4:
        q = groups[0][0]
        return (QUADS, q, max(r for r in distinct if r != q))

    if groups[0][1] == 3 and len(groups) > 1 and groups[1][1] >= 2:
        return (FULL_HOUSE, groups[0][0], groups[1][0])

    if n >= 5:
        return (FLUSH, *flush_ranks[:5])

    st = _straight_top(distinct)
    if st:
        return (STRAIGHT, st)

    if groups[0][1] == 3:
        t = groups[0][0]
        return (TRIPS, t, *[r for r in distinct if r != t][:2])

    if groups[0][1] == 2 and groups[1][1] == 2:
        p1, p2 = groups[0][0], groups[1][0]
        return (TWO_PAIR, p1, p2, max(r for r in distinct if r not in (p1, p2)))

    if groups[0][1] == 2:
        p = groups[0][0]
        return (PAIR, p, *[r for r in distinct if r != p][:3])

    return (HIGH_CARD, *distinct[:5])


def describe(score):
    return CATEGORY_NAMES[score[0]]
