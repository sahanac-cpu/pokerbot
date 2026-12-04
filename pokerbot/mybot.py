import random
from collections import defaultdict
from dataclasses import dataclass, fields

from .equity import equity, hand_percentile, load_ranking

OPEN_RANGE = {"UTG": 0.10, "UTG1": 0.11, "MP": 0.15, "HJ": 0.18,
              "CO": 0.27, "BTN": 0.40, "SB": 0.30, "BB": 0.35}


@dataclass
class Config:
    iters: int = 3000             # Monte Carlo samples per postflop decision
    think_time: float = 0.25      # hard cap in seconds, whichever comes first
    call_margin: float = 0.03     # equity needed above pot odds to call
    big_bet_margin: float = 0.07  # extra margin vs bets over 3/4 pot (not vs maniacs)
    maniac_margin: float = 0.08   # margin we give up vs maniacs
    raise_equity: float = 0.75
    value_equity: float = 0.58
    multiway_step: float = 0.05   # added to thresholds per extra opponent
    value_size: float = 0.6
    station_size: float = 0.9
    bluff_size: float = 0.45
    bluff_freq: float = 0.5
    bluff_fold_edge: float = 0.10  # bluff players who fold this much more than the prior
    maniac_3bet: float = 0.08
    maniac_call: float = 0.30
    steal_vs_nits: bool = True
    ranking: str = "chen"         # or "pros": built from real hands, see realdata.py
    prior_vpip: float = 0.30
    prior_pfr: float = 0.15
    prior_fold_to_bet: float = 0.40

    @classmethod
    def parse(cls, pairs):
        """Config.parse(["call_margin=0.05", "iters=1000"])"""
        types = {f.name: f.type for f in fields(cls)}
        kwargs = {}
        for pair in pairs:
            key, value = pair.split("=", 1)
            if key not in types:
                raise ValueError(f"unknown setting {key!r}; options: {', '.join(types)}")
            t = types[key]
            kwargs[key] = value.lower() in ("1", "true", "yes") if t is bool else t(value)
        return cls(**kwargs)


class SeatStats:
    def __init__(self, cfg):
        self.cfg = cfg
        self.hands = 0
        self.vpip = 0
        self.pfr = 0
        self.raises = 0
        self.calls = 0
        self.faced_bet = 0
        self.folded_to_bet = 0

    def rate(self, num, den, prior, weight=20):
        return (num + prior * weight) / (den + weight)

    @property
    def vpip_rate(self):
        return self.rate(self.vpip, self.hands, self.cfg.prior_vpip)

    @property
    def pfr_rate(self):
        return self.rate(self.pfr, self.hands, self.cfg.prior_pfr)

    @property
    def aggression(self):
        return (self.raises + 2) / (self.calls + 2)

    @property
    def fold_to_bet(self):
        return self.rate(self.folded_to_bet, self.faced_bet, self.cfg.prior_fold_to_bet)

    def is_station(self):
        return self.hands > 30 and self.vpip_rate > 0.45 and self.aggression < 0.8

    def is_maniac(self):
        return self.hands > 30 and self.aggression > 2.0


class MyBot:
    name = "mybot"

    def __init__(self, config=None, seed=None, name=None):
        self.cfg = config or Config()
        if name:
            self.name = name
        self.rng = random.Random(seed)
        self.stats = defaultdict(lambda: SeatStats(self.cfg))
        self.ranking = load_ranking(self.cfg.ranking)
        self._new_hand()

    def _new_hand(self):
        self.vpip_seats, self.pfr_seats = set(), set()
        self.street_bets = defaultdict(int)
        self.street_max = 0
        self.preflop_action = {}

    def observe(self, event):
        kind = event[0]
        if kind == "new_hand":
            self._new_hand()
            for s in range(event[3]):
                self.stats[s].hands += 1
        elif kind == "blind":
            _, seat, amount = event
            self.street_bets[seat] = amount
            self.street_max = max(self.street_max, amount)
        elif kind == "board":
            self.street_bets.clear()
            self.street_max = 0
        elif kind == "action":
            self._record(*event[1:])

    def _record(self, street, seat, act, bet):
        st = self.stats[seat]
        facing = self.street_max > self.street_bets[seat]

        if street == "preflop":
            if act in ("call", "raise") and seat not in self.vpip_seats:
                self.vpip_seats.add(seat)
                st.vpip += 1
            if act == "raise" and seat not in self.pfr_seats:
                self.pfr_seats.add(seat)
                st.pfr += 1
            if act == "raise" or (act == "call" and seat not in self.preflop_action):
                self.preflop_action[seat] = act
        else:
            if act == "raise":
                st.raises += 1
            elif act == "call":
                st.calls += 1
            if facing:
                st.faced_bet += 1
                if act == "fold":
                    st.folded_to_bet += 1

        self.street_bets[seat] = bet
        self.street_max = max(self.street_max, bet)

    def act(self, v):
        try:
            if v.street == "preflop":
                return self.preflop(v)
            return self.postflop(v)
        except Exception:
            return "check" if v.can_check else "fold"

    def preflop(self, v):
        pct = hand_percentile(v.hole, self.ranking)
        bb = v.big_blind
        raises = [h for h in v.history if h[0] == "preflop" and h[2] == "raise"]
        limpers = sum(1 for h in v.history if h[0] == "preflop" and h[2] == "call")

        if not raises:
            open_th = OPEN_RANGE.get(v.position, 0.15)
            acted = {h[1] for h in v.history}
            behind = [s for s in v.opponents_in_hand if s not in acted]
            if self.cfg.steal_vs_nits and behind and all(self.stats[s].hands > 30 and self.stats[s].vpip_rate < 0.15 for s in behind):
                open_th = 1.0
            if pct <= open_th:
                return ("raise", 3 * bb + limpers * bb)
            return "check" if v.can_check else "fold"

        raiser = self.stats[raises[-1][1]]
        stack_share = v.to_call / max(v.my_stack, 1)

        if len(raises) == 1:
            width = raiser.pfr_rate
            threebet = max(0.025, width * 0.25)
            call = min(0.25, max(0.06, width * 0.6))
            if raiser.is_maniac():
                threebet, call = self.cfg.maniac_3bet, self.cfg.maniac_call
            if v.position == "BB" and v.to_call <= 3 * bb:
                call *= 1.5
            if stack_share > 0.25:
                threebet, call = 0.02, 0.03
            if pct <= threebet:
                return ("raise", v.current_bet * 3)
            if pct <= call:
                return "call"
            return "fold"

        if pct <= 0.015:
            return ("raise", v.max_raise_to)
        if pct <= 0.035 and stack_share < 0.35:
            return "call"
        return "fold"

    def opponent_range(self, seat):
        st = self.stats[seat]
        action = self.preflop_action.get(seat)
        if action == "raise":
            return max(0.05, st.pfr_rate)
        if action == "call":
            return max(0.10, st.vpip_rate)
        return 1.0

    def postflop(self, v):
        opps = v.opponents_in_hand
        ranges = [self.opponent_range(s) for s in opps]
        c = self.cfg
        eq = equity(v.hole, v.board, ranges, iters=c.iters, time_limit=c.think_time,
                    rng=self.rng, ranking=self.ranking)

        stations = all(self.stats[s].is_station() for s in opps)
        maniacs = any(self.stats[s].is_maniac() for s in opps)
        fold_rate = sum(self.stats[s].fold_to_bet for s in opps) / len(opps)
        extra = c.multiway_step * (len(opps) - 1)
        spr = v.my_stack / max(v.pot, 1)

        if spr < 1.5 and eq > 0.55 + extra:
            return ("raise", v.max_raise_to)

        if v.to_call:
            pot_odds = v.to_call / (v.pot + v.to_call)
            margin = c.call_margin
            if v.to_call > v.pot * 0.75 and not maniacs:
                margin += c.big_bet_margin
            if maniacs:
                margin -= c.maniac_margin

            if eq > c.raise_equity + extra:
                return ("raise", v.current_bet + int(2.5 * v.to_call) + v.pot // 4)
            if eq > pot_odds + margin:
                return "call"
            return "fold"

        if eq > c.value_equity + extra:
            size = c.station_size if stations or eq > 0.85 else c.value_size
            return ("raise", int(v.pot * size))

        heads_up = len(opps) == 1
        folds_a_lot = fold_rate > c.prior_fold_to_bet + c.bluff_fold_edge
        if heads_up and not stations and folds_a_lot and self.rng.random() < c.bluff_freq:
            return ("raise", int(v.pot * c.bluff_size))
        return "check"
