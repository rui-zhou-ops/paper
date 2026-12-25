"""Standalone integer tests of the short-window certificates. No road input."""

from itertools import accumulate
from fractions import Fraction as F
from space18_triangle import lower, upper
from functools import lru_cache

U = 10**6
V = 30
A = 8


def coefficients(h, weights, den):
    # Units: intervals are in microseconds, velocities in m/s, P in 1/D m.
    n = len(h) + 1
    t = [0] + list(accumulate(h))
    L = t[-1]
    assert all(u > 0 for u in h) and den > 0
    q = [sum(w * (L * (k < i) - t[i]) for i, w in weights) for k in range(n - 1)]
    offsets = list(accumulate(c * u for c, u in zip(q, h)))
    assert offsets[-1] == 0
    P = []
    C = []
    for i, x in enumerate(t):
        v = den * x
        P.append(
            A
            * sum(
                abs(den * min(x, z) * L - v * z - b) * (p + r)
                for z, b, p, r in zip(t[1:-1], offsets, h, h[1:])
            )
        )
        C.append(max(abs(den * L * (k < i) - v - c) for k, c in enumerate(q)))
    return P, C, 2 * den * L * U * U


def valid(h, den, P, C, D, e):
    # A scalar or Fraction target in metres. R in units of 1/D m.
    R = [max(0, p - D * e) for p in P]
    for i, a in enumerate(h):
        p, q = max(1, P[i]), max(1, P[i + 1])
        if R[i] * C[i] * q + R[i + 1] * C[i + 1] * p > a * den * p * q:
            return False
    for i, (a, b) in enumerate(zip(h, h[1:]), 1):
        if 2 * U * U * (
            (R[i - 1] + R[i]) * b + (R[i] + R[i + 1]) * a
        ) > D * A * a * b * (a + b):
            return False
    return True


def uniform(m):
    b = F(m * m // 4, 4)
    if m == 5:
        return F(7, 12), F(1)
    s = F(1, 2 + m % 2)
    B = b + (1 - s) / 2
    return B / (2 * b), B - 1


def check(m):
    assert m >= 5
    beta, e = uniform(m)
    den = 2 * beta.denominator
    h = [100000] * m
    P, C, D = coefficients(
        h, [(m // 2, beta.numerator), ((m + 1) // 2, beta.numerator)], den
    )
    assert valid(h, den, P, C, D, e * F(2, 25))
    assert not valid(h, den, P, C, D, e * F(2, 25) - F(1, 10**9))
    # Parabolic lower bound in this approximation class (when speed permits).
    assert 2 * e + (1 if m == 5 else 1 + F(1, 2 + m % 2)) == F(m * m // 4, 2)
    if m == 5:
        assert [F(p * 25, 2 * D) for p in P] == [
            F(7, 4),
            F(4, 5),
            F(5, 4),
            F(5, 4),
            F(4, 5),
            F(7, 4),
        ]
    return e


@lru_cache(maxsize=50000)
def six(h):
    # 10 cm. State exactly which sufficient conditions passed.
    assert len(h) == 5
    t = list(accumulate(h))
    L = t[-1]
    old = 10 * A * (L**3 - sum(x**3 for x in h)) <= 12 * U * U * L
    if min(h) == max(h):
        old = old or 10 * A * 6 * h[0] ** 2 <= 4 * U * U
    no_line = (
        V * 2 * U >= A * max(L - h[0], L - h[-1])
        and 10 * A * max(i * (L - i) for i in t) > 4 * U * U
    )

    def solve(p, q, correction):
        den = 2 * q
        P, C, D = coefficients(h, [(2, p), (3, p)], den)
        if not correction:
            return 10 * max(P) <= D
        return valid(h, den, P, C, D, F(1, 10))

    affine = old or solve(1, 2, False)
    assert not (affine and no_line)
    main = solve(7, 12, True)
    improved = (
        affine
        or main
        or any(
            solve(p, q, True) for p, q in [(1, 2), (11, 20), (3, 5), (9, 16), (5, 8)]
        )
    )
    return old, affine, no_line, main, improved


@lru_cache(maxsize=50000)
def turn(h):
    p, q, s, z = [F(a, U) for a in h]
    f = p * s / (p + q + s)
    g = (p + q) * s / (p + q + s)
    j = q * (s + z) / (q + s + z)
    k = q * z / (q + s + z)
    return F(A, 6) * (
        (p + q) * f + (q + s) * upper(g * g - g * j + j * j) + (s + z) * k
    )


def four_margin(h, t):
    # Conservative rational lower bound. Inputs here are interval lengths, not coordinates.
    if len(h) < 4:
        return None
    dt = F(min(h), U)
    phi = min(F(1, 2), V * dt / (2 * t), dt * lower(F(A, t)) / 2)
    R = t * (1 - phi**2 / 2 + (phi - phi**3 / 6) / upper(F(3)))
    return R - t - max(turn(tuple(h[i : i + 4])) for i in range(0, len(h) - 3, 4))


def test():
    if not __debug__:
        raise ValueError("Enable assertions")
    for m in range(5, 121):
        check(m)
    assert six((100000,) * 5) == (False, False, True, True, True)
    assert min(four_margin([100000] * 99, t) for t in (10, 20)) > F(1, 10)
    print("short-window constants, integer checks for 5..120 intervals")


if __name__ == "__main__":
    test()
