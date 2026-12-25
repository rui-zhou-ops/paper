"""Independent exact replay of optimal approximation constants on short time grids."""

from fractions import Fraction as F
from itertools import product, accumulate
from space18_triangle import P
import json


def bounds(h, unit=F(1, 10)):
    b = [v * unit for v in h]
    t = [F(0)] + list(accumulate(b))
    L = t[-1]
    B = [4 * (p + q) for p, q in zip(b, b[1:])]
    assert 4 * max(L - b[0], L - b[-1]) <= 30
    return t, L, b, B


def lower(h, U):
    # Evaluate a nonnegative combination of acceleration budgets and all parabolic triples.
    t, L, b, B = bounds(h)
    w = list(map(F, U))
    assert len(w) == 8 and min(w) >= 0 and sum(w[4:]) > 0
    c = [F(0)] * 6
    for i, v in enumerate(w[:4]):
        c[i] += v / b[i]
        c[i + 1] += v / b[i] + v / b[i + 1]
        c[i + 2] += v / b[i + 1]
    g = F(0)
    for i, v in enumerate(w[4:], 1):
        c[0] -= v * (1 - t[i] / L)
        c[-1] -= v * t[i] / L
        c[i] -= v
        g += v * 4 * t[i] * (L - t[i])
    assert min(c) >= 0
    return (g - sum(x * y for x, y in zip(w, B))) / (2 * sum(w[4:]))


def upper(h, X):
    t, L, b, B = bounds(h)
    lam, p, W = X
    lam = list(map(F, lam))
    p = list(map(F, p))
    W = [list(map(F, u)) for u in W]
    assert min(lam) >= 0 and sum(lam) == 1 and len(lam) == 5 and len(p) == 4
    assert len(W) == 6 and all(len(u) == 4 for u in W)
    rho = [sum(map(abs, w)) for w in W]
    for j, q in enumerate(B):
        assert (rho[j] + rho[j + 1]) / b[j] + (rho[j + 1] + rho[j + 2]) / b[j + 1] <= q
    e = F(0)
    for i, w in enumerate(W):
        # Expand the coefficients of actual increments instead of using hinge functions.
        r = [F(0)] * 5
        s = [F(0)] * 5
        for j, q in enumerate(B):
            s[j] -= w[j] / q
            s[j + 1] += w[j] / q
            r[j] -= (p[j] + w[j]) / q
            r[j + 1] += (p[j] + w[j]) / q
        z = [
            v + u * t[i] - (l if j < i else 0)
            for j, (u, v, l) in enumerate(zip(lam, r, b))
        ]
        assert sum(z) == sum(s) == 0
        e = max(e, sum(abs(a) * q for a, q in zip(accumulate(z), B)))
        if i > 0:
            lo = F(0)
            hi = b[i - 1]
            for a, u, v in zip(lam, prev, s):
                if a > 0:
                    lo = max(lo, -v / a)
                    hi = min(hi, b[i - 1] - u / a)
                else:
                    assert v >= 0 and u <= 0
            assert lo <= hi
        prev = s
    return e


def verify(z):
    h = z["steps"]
    l = lower(h, z["dual"])
    u = upper(h, z["projection"])
    assert 0 < l <= u
    return l, u


def check():
    if not __debug__:
        raise ValueError("enable assertions")
    table = json.loads((P / "skips.json").read_bytes())
    expected = list(product([1, 2], repeat=5))
    assert [tuple(z["steps"]) for z in table] == expected
    for z in table:
        a, b = verify(z)
        assert a == b == F(z["radius"])
        if z["steps"].count(2) == 1:
            assert (
                a
                == [F(1, 10), F(23, 200), F(3, 25), F(23, 200), F(1, 10)][
                    z["steps"].index(2)
                ]
            )
    assert sum(F(z["radius"]) <= F(1, 10) for z in table) == 3
    print("exact constants on all 32 two-spacing grids")
    return table


if __name__ == "__main__":
    check()
