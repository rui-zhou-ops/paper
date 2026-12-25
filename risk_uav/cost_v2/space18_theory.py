"""Check finite identities from the general proofs, without a numerical optimizer."""

from fractions import Fraction as F
from math import isqrt, sqrt
from itertools import accumulate
from space18_triangle import upper
from space18_alternate import replay


def simplex(d):
    # Formal vectors in d+1 coordinates reduced modulo a vector of ones.
    def norm2(x):
        return F((d + 1) * sum(v * v for v in x) - sum(x) ** 2, d)

    m = 2 * d
    c = [min(i + 1, m + 1 - i) for i in range(m + 1)]
    g = [[v * int(i % (d + 1) == k) for k in range(d + 1)] for i, v in enumerate(c)]
    weights = [sum(q) for q in zip(*g)]
    times = [sum(i * v for i, v in enumerate(q)) for q in zip(*g)]
    assert weights == [d + 1] * (d + 1) and times == [d * (d + 1)] * (d + 1)
    total = F(0)
    ws = [list(accumulate(accumulate(a)))[:-2] for a in zip(*g)]
    w = list(zip(*ws))
    u = [(0,) * (d + 1)] * 2 + w + [(0,) * (d + 1)] * 2
    for a, b, c, q in zip(u, u[1:], u[2:], g):
        assert norm2([x - 2 * y + z - t for x, y, z, t in zip(a, b, c, q)]) == 0
    for a in w:
        total += upper(norm2(a)) / (d + 1) ** 2
    if d == 2:
        assert abs(total - F(4, 9)) < F(1, 10**12)
    alpha = F(d - 1, 2 * d)
    beta = 1 - alpha
    gamma = F(2, d * (d - 1))
    q = F(d - 1, d + 1)
    assert beta == q * alpha * (1 + F(2, d - 1)) ** 2 and gamma * q / (1 + q) == F(
        1, d * d
    )
    return total


def small_circle(N, D=20, J=1):
    # Check the sufficient bounds via rational enclosures. This is not a simulated drive.
    # 3.14159 < pi < 3.14160.
    v = F(3)
    xi = F(2, 25)
    lo = F(314159, 100000) * J / N
    hi = F(314160, 100000) * J / N
    sl = 2 * (lo - lo**3 / 6)
    su = 2 * hi
    b = isqrt(1 + 10 * D * N // (3 * J)) + 1
    assert b * b >= 1 + F(10 * D * N, 3 * J)
    assert 2 * b * J <= N and 2 * b * su * (v + D * su) <= xi
    E = N * D * sl / (2 + (N - 1) * su)
    r = 1 + int(20 / ((b - 1) * D * su))
    assert E > 15 and (r - 1) * (b - 1) * D * su <= 20
    return r, E


def identities():
    # Quadratic-prefix bin bound; actual proof works at arbitrary indices.
    for j in range(1, 1001):
        assert (2 * j + 1) ** 2 <= 9 * j * j
    for a in range(1, 200):
        B = sum(sorted(min(i, a - i) for i in range(1, a)))
        assert B * 4 >= (a - 1) ** 2
        for i in range(1, a):
            assert 1 - sqrt(i / a) + 1e-15 >= (a - i) / (2 * a)
    for t in (0, 1, 10, 20, 100):
        for k in (1, 10, 1000):
            e = F(1, k)
            alpha = e / (64 * (t + e))
            assert (8 * t + 2 * e) * alpha / (1 - 4 * alpha) < e / 2


def test():
    if not __debug__:
        raise ValueError("Enable assertions")
    identities()
    for d in range(2, 41):
        simplex(d)
    out = [(n, *small_circle(n)) for n in (2 * 10**7, 10**8, 10**9, 10**10)]
    print(
        "simplex identities d=2..40; circle (interval count, subset size, full lower m)",
        [(a, b, round(float(c), 4)) for a, b, c in out],
    )
    replay()


if __name__ == "__main__":
    test()
