from dataclasses import dataclass

from .engine import Table
from .stats import estimate, percentile


@dataclass
class MatchResult:
    names: list
    units: list          # one row of chip deltas per seat for each hand (or duplicate group)
    hands_per_unit: int
    big_blind: int
    errors: list
    timeouts: list
    decision_times: list

    @property
    def hands(self):
        return len(self.units) * self.hands_per_unit

    def chips(self, seat):
        return [u[seat] for u in self.units]

    def bb100(self, seat):
        return estimate(self.chips(seat), scale=100 / self.big_blind / self.hands_per_unit)

    def latency_ms(self, seat, q):
        return 1000 * percentile(self.decision_times[seat], q)


def play_match(bots, hands, seed=None, duplicate=False, **table_kwargs):
    """
    Plain mode: `hands` independent deals.
    Duplicate mode: every deal is replayed once per seat with the cards and button
    rotated, so each bot plays every seat's cards. Card luck mostly cancels out.
    """
    table = Table(bots, seed=seed, **table_kwargs)
    n = len(bots)
    units = []

    if not duplicate:
        for _ in range(hands):
            units.append(table.play_hand())
    else:
        for d in range(max(1, hands // n)):
            holes, board = table.deal_cards()
            group = [0] * n
            for k in range(n):
                rotated = [holes[(s - k) % n] for s in range(n)]
                deltas = table.play_hand(deal=(rotated, board), button=(d + k) % n)
                group = [g + x for g, x in zip(group, deltas)]
            units.append(group)

    return MatchResult(
        names=[getattr(b, "name", type(b).__name__) for b in bots],
        units=units,
        hands_per_unit=n if duplicate else 1,
        big_blind=table.bb,
        errors=table.errors,
        timeouts=table.timeouts,
        decision_times=table.decision_times,
    )
