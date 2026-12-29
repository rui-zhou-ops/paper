"""Exact lower enclosures of the common-taper constants, and rational examples."""

from fractions import Fraction as F
from functools import lru_cache


@lru_cache(None)
def root(k):
    assert k >= 1
    if k % 2:
        return F(1), F(1)
    a, b = F(0), F(1)
    for _ in range(48):
        m = (a + b) / 2
        if m**k * (k + 1 + k * m) <= 1:
            a = m
        else:
            b = m
    return a, b


def coeff(k):
    a, b = root(k)
    if k % 2:
        return F(2, k + 1)
    return 2 / (k + 1 - (1 + a ** (k + 1)) / (1 + b))


def taper(k, q):
    assert 0 <= q <= 1
    vals = [1 - (-q) ** j for j in range(k, 0, -1)]
    return [v / sum(vals) for v in vals]


def excess(rows, theta):
    # data = (center, signed multiplier, row)
    k = len(theta)
    n = len(rows[0][2])
    g = [sum(t * r[i] for d, t, r in rows) for i in range(n)]
    delta = -sum(map(abs, g))
    for j in range(-k, n):
        for i in range(n):
            delta += abs(
                sum(t * r[i] * theta[d - j - 1] for d, t, r in rows if 1 <= d - j <= k)
            )
    return g, delta


def sharp(k, q):
    u = q / (1 + q)
    rows = [
        (0, (u - 1) / 2, (-1, 1, 0, 0)),
        (1, (2 * u - 1) / 2, (0, -1, 1, 0)),
        (2, u / 2, (0, 1, -2, 1)),
    ]
    theta = taper(k, q)
    g, d = excess(rows, theta)
    assert g == [(1 - u) / 2, 0, -F(1, 2), u / 2]
    x = [0, -3000, -6000, -8920]
    y = [10, -3000, -6010, -8910]
    assert (
        sum(a * b for a, b in zip(y, g))
        - sum(abs(v) * (3000 if j < 2 else 80) for j, v, _ in rows)
        == 10
    )
    assert all(
        abs(sum(a * b for a, b in zip(x, r))) == (3000 if j < 2 else 80)
        for j, _, r in rows
    )
    assert d == 1 / (k + 1 - sum((-q) ** j for j in range(k + 1)))
    return 2 * d
