"""Exact signed transfer of a dual certificate. Durations in microseconds.
Speed rows have coefficients (-1,1), turn rows (right,-left-right,left).
Coordinates in metres. No solver or road data required.
"""

from fractions import Fraction as F
from itertools import accumulate, combinations
from math import isqrt

U = 10**6


def add(a, b, scale=1):
    return (a[0] + scale * b[0], a[1] + scale * b[1])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def up(a):
    # Absolute error <= 1 in the (very large) dual integer units.
    return 1 + isqrt(dot(a, a) // 1)


def transpose(speed, turn, h):
    g = [(0, 0)] * (len(h) + 1)
    assert len(speed) == len(h) and len(turn) == max(0, len(h) - 1)
    for i, z in enumerate(speed):
        g[i] = add(g[i], z, -1)
        g[i + 1] = add(g[i + 1], z)
    for i, (z, l, r) in enumerate(zip(turn, h, h[1:])):
        for j, c in enumerate((r, -l - r, l)):
            g[i + j] = add(g[i + j], z, c)
    return g


def cost(speed, turn, h):
    return F(
        30 * U * sum(l * up(z) for z, l in zip(speed, h))
        + 4 * sum(l * r * (l + r) * up(z) for z, l, r in zip(turn, h, h[1:])),
        U**2,
    )


def push(i, z, rule, t, g, speed, turn):
    # Replace the ith atom by its copies at the chosen anchor(s).
    g[i] = add(g[i], z, -1)
    a = rule[0]
    if len(rule) == 1:
        g[a] = add(g[a], z)
        for j in range(min(i, a), max(i, a)):
            speed[j] = add(speed[j], z, 1 if a > i else -1)
    else:
        b = rule[1]
        assert a < i < b
        H = t[b] - t[a]
        g[a] = add(g[a], z, F(t[b] - t[i], H))
        g[b] = add(g[b], z, F(t[i] - t[a], H))
        for j in range(a + 1, b):
            l, r = t[j] - t[j - 1], t[j + 1] - t[j]
            w = F((t[min(i, j)] - t[a]) * (t[b] - t[max(i, j)]), H * l * r)
            turn[j - 1] = add(turn[j - 1], z, w)


def certificate(y, h, keep, speed, turn):
    # y binary64 pairs are converted to exact rationals.
    assert len(y) == len(h) + 1 and all(k > 0 for k in h)
    assert (
        keep and list(keep) == sorted(set(keep)) and 0 <= keep[0] <= keep[-1] < len(y)
    )
    speed = list(speed)
    turn = list(turn)
    y = [tuple(F(float(z)) for z in row) for row in y]
    t = list(accumulate(h, initial=0))
    g = transpose(speed, turn, h)
    total = sum(map(dot, g, y))
    if total < 0:
        speed = [(-u, -v) for u, v in speed]
        turn = [(-u, -v) for u, v in turn]
        g = transpose(speed, turn, h)
    margin = abs(total) - cost(speed, turn, h)
    mass = sum(map(up, g))
    new = g.copy()
    for i, z in enumerate(g):
        if i in keep:
            continue
        p = up(z)
        val = {k: dot(z, add(y[i], y[k], -1)) for k in keep}
        options = [(val[k] + F(30 * abs(t[i] - t[k]) * p, U), (k,)) for k in keep]
        for a, b in combinations(keep, 2):
            l, r = t[i] - t[a], t[b] - t[i]
            if min(l, r) > 0:
                options.append(
                    (
                        (r * val[a] + l * val[b]) / (l + r) + F(4 * l * r * p, U**2),
                        (a, b),
                    )
                )
        loss, rule = min(options, key=lambda z: z[0])
        margin -= loss
        push(i, z, rule, t, new, speed, turn)
    assert new == transpose(speed, turn, h)
    assert all(z == (0, 0) for i, z in enumerate(new) if i not in keep)
    numerator = sum(map(dot, new, y)) - cost(speed, turn, h)
    denom = sum(up(new[i]) for i in keep)
    # The two integer bounds can differ by rounding of square roots.
    return max(0, margin * U // mass), max(0, numerator * U // denom)


def limits(h, R, eta):
    # Sufficient support sizes, capped at the trivial n.
    n = len(h) + 1
    if R < eta:
        return 0, 0
    if n <= 2:
        return n, n
    ell = F(min(h), U)
    old = 16 / min(120 * ell, 8 * ell**2)
    new = max(2 / (30 * ell), 4 / (8 * ell**2))
    r0 = max(3, 1 + old * R**2 // (4 * eta))
    r1 = 3 + new * (R - eta) ** 2 // (4 * eta)
    return min(n, r0), min(n, r1)
