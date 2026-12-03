import random

from pokerbot.stats import estimate, paired


def test_estimate_on_known_distribution():
    rng = random.Random(0)
    values = [rng.gauss(5, 2) for _ in range(10_000)]
    est = estimate(values)
    assert abs(est.mean - 5) < 0.06
    assert abs(est.se - 2 / 100) < 0.002
    lo, hi = est.ci95
    assert lo < 5 < hi


def test_paired_cancels_shared_noise():
    rng = random.Random(1)
    noise = [rng.gauss(0, 100) for _ in range(2000)]
    a = [x for x in noise]
    b = [x + 1 for x in noise]
    assert paired(b, a).se < 1e-9
    assert estimate(b).se > 1


def test_p_value_sanity():
    rng = random.Random(2)
    null = estimate([rng.gauss(0, 1) for _ in range(5000)])
    real = estimate([rng.gauss(0.2, 1) for _ in range(5000)])
    assert null.p_value > 0.01
    assert real.p_value < 1e-6


def test_identical_samples_are_not_significant():
    assert paired([3, 1, 4], [3, 1, 4]).p_value == 1.0
