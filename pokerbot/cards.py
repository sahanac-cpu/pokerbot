"""Cards are ints 0..51: rank = c // 4 + 2 (2..14), suit = c % 4."""
import random

RANKS = "23456789TJQKA"
SUITS = "shdc"
SUIT_SYMBOLS = {"♠": "s", "♥": "h", "♦": "d", "♣": "c"}
DECK = list(range(52))

HIGH_CARD, PAIR, TWO_PAIR, TRIPS, STRAIGHT, FLUSH, FULL_HOUSE, QUADS, STRAIGHT_FLUSH = range(9)
CATEGORY_NAMES = ["high card", "pair", "two pair", "trips", "straight",
                  "flush", "full house", "quads", "straight flush"]


def rank(c):
    return (c >> 2) + 2


def suit(c):
    return c & 3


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
    dead = set(exclude)
    deck = [c for c in DECK if c not in dead]
    rng.shuffle(deck)
    return deck


# A hand score is one int: category in bits 20+, then up to five ranks, 4 bits each.
# Ints compare much faster than tuples, which matters inside the Monte Carlo loop.

def _pack(category, ranks):
    score = category
    for i in range(5):
        score = (score << 4) | (ranks[i] if i < len(ranks) else 0)
    return score


def _build_tables():
    straight_top = [0] * (1 << 15)
    top5 = [()] * (1 << 15)
    for mask in range(1 << 15):
        if mask & 0b11:
            continue
        ranks = [r for r in range(14, 1, -1) if mask >> r & 1]
        top5[mask] = tuple(ranks[:5])
        wheel = mask | (2 if mask >> 14 & 1 else 0)
        for top in range(14, 4, -1):
            run = ((1 << 5) - 1) << (top - 4)
            if wheel & run == run:
                straight_top[mask] = top
                break
    return straight_top, top5


STRAIGHT_TOP, TOP5 = _build_tables()


def evaluate(cards):
    """Score the best 5-card hand from 5-7 cards. Higher wins, equal is a split."""
    suit_masks = [0, 0, 0, 0]
    counts = [0] * 15
    for c in cards:
        r = (c >> 2) + 2
        suit_masks[c & 3] |= 1 << r
        counts[r] += 1

    flush_mask = 0
    for m in suit_masks:
        if m.bit_count() >= 5:
            top = STRAIGHT_TOP[m]
            if top:
                return _pack(STRAIGHT_FLUSH, (top,))
            flush_mask = m

    quad = trip = 0
    pairs = []
    for r in range(14, 1, -1):
        n = counts[r]
        if n == 4:
            quad = r
        elif n == 3:
            if trip:
                pairs.append(r)
            else:
                trip = r
        elif n == 2:
            pairs.append(r)

    all_mask = suit_masks[0] | suit_masks[1] | suit_masks[2] | suit_masks[3]

    if quad:
        return _pack(QUADS, (quad, TOP5[all_mask & ~(1 << quad)][0]))
    if trip and pairs:
        return _pack(FULL_HOUSE, (trip, pairs[0]))
    if flush_mask:
        return _pack(FLUSH, TOP5[flush_mask])
    top = STRAIGHT_TOP[all_mask]
    if top:
        return _pack(STRAIGHT, (top,))
    if trip:
        return _pack(TRIPS, (trip,) + TOP5[all_mask & ~(1 << trip)][:2])
    if len(pairs) >= 2:
        p1, p2 = pairs[0], pairs[1]
        return _pack(TWO_PAIR, (p1, p2, TOP5[all_mask & ~(1 << p1) & ~(1 << p2)][0]))
    if pairs:
        p = pairs[0]
        return _pack(PAIR, (p,) + TOP5[all_mask & ~(1 << p)][:3])
    return _pack(HIGH_CARD, TOP5[all_mask])


def category(score):
    return score >> 20


def describe(score):
    return CATEGORY_NAMES[category(score)]
