import math
from dataclasses import dataclass


@dataclass
class Estimate:
    mean: float
    se: float
    n: int

    @property
    def ci95(self):
        return self.mean - 1.96 * self.se, self.mean + 1.96 * self.se

    @property
    def z(self):
        if self.se == 0:
            return 0.0 if self.mean == 0 else math.copysign(math.inf, self.mean)
        return self.mean / self.se

    @property
    def p_value(self):
        """Two-sided, normal approximation. Fine for the sample sizes used here."""
        return math.erfc(abs(self.z) / math.sqrt(2))

    def __str__(self):
        return f"{self.mean:+.1f} ± {1.96 * self.se:.1f}"


def estimate(values, scale=1.0):
    n = len(values)
    if n < 2:
        return Estimate(values[0] * scale if values else 0.0, math.inf, n)
    mean = sum(values) / n
    var = sum((v - mean) ** 2 for v in values) / (n - 1)
    return Estimate(mean * scale, math.sqrt(var / n) * scale, n)


def paired(a, b, scale=1.0):
    """Estimate of mean(a - b) when a[i] and b[i] were played on the same cards."""
    return estimate([x - y for x, y in zip(a, b)], scale)


def percentile(values, q):
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, int(q * len(s)))]
