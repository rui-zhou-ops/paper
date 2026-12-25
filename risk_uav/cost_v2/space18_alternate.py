"""Exact scalar witnesses for every support of a short alternating example."""

from fractions import Fraction as F
from itertools import combinations


# Unit of distance here is one centimetre. D=1, a=4, v=300.
def rad(m, r):
    k = min(m, max(0, r - 2))
    return F(k, k + 1)


def sign(j):
    return 1 - 2 * (j % 2)


def data(n):
    m = (n - 1) // 2
    y = [0] * n
    for j in range(m):
        y[2 * j + 1] = 5 * sign(j)
    return y


def lifted(n, r, t):
    m = (n - 1) // 2
    assert m >= r - 1
    s = t - rad(m, r)
    y = data(n)
    y[0] = -s
    y[2 * m] = s * sign(m)
    for j in range(m):
        y[2 * j + 1] += s * sign(j)
    return y


def make(n, S):
    m = (n - 1) // 2
    r = len(S)
    if r < 2:
        return [data(n)[next(iter(S), 0)]] * n
    p = [i for i in range(m) if 2 * i + 1 in S]
    j = [i for i in range(m + 1) if 2 * i in S]
    q = rad(m, r)
    d = 1 - q
    z = (
        q
        if len(j) >= 2 or r > m + 2
        else 2 * d * sum(i < j[0] for i in p) if j else len(p) * d
    )
    x = [0] * n
    for i in range(m):
        x[2 * i] = sign(i) * z
        e = d if i in p else 0
        x[2 * i + 1] = sign(i) * (4 + e)
        z -= 2 * e
    x[2 * m] = sign(m) * z
    return x


def feasible(x):
    u = [a - b for a, b in zip(x, x[1:])]
    return max(map(abs, u)) <= 300 and max(abs(a - b) for a, b in zip(u, u[1:])) <= 8


def replay():
    if not __debug__:
        raise ValueError("Enable assertions")
    count = 0
    for n in range(3, 14):
        m = (n - 1) // 2
        y = data(n)
        for r in range(n + 1):
            q = rad(m, r)
            for S in combinations(range(n), r):
                x = make(n, S)
                assert feasible(x)
                assert all(abs(x[i] - y[i]) <= q for i in S)
                count += 1
                if 3 <= r <= m + 1:
                    for t in (1000, 2000):
                        z = lifted(n, r, t)
                        assert all(abs(x[i] - z[i]) <= t for i in S)
            # Direct dual sum over k peak stencils, ignoring unused spacers.
            if r >= 3:
                k = min(m, r - 2)
                g = [0] * n
                for j in range(k):
                    for c, l in enumerate((-1, 2, -1)):
                        g[2 * j + c] += l * sign(j)
                assert sum(bool(a) for a in g) == k + 2 <= r
                assert (sum(a * b for a, b in zip(g, y)) - k * 8) == q * sum(
                    map(abs, g)
                )
    for n in (99, 100):
        m = (n - 1) // 2
        for r in (3, 4, 5, 10, 35):
            for t in (1000, 2000):
                y = lifted(n, r, t)
                x = make(n, range(n))
                assert feasible(x)
                assert max(abs(a - b) for a, b in zip(x, y)) == t + F(1, r - 1) - F(
                    1, m + 1
                )
        assert [
            min(r for r in range(n + 1) if rad(m, n) - rad(m, r) < eps)
            for eps in (F(1, 10), F(1, 100))
        ] == [10, 35]
    print("scalar integer/rational subset checks", count)
    return count


if __name__ == "__main__":
    replay()
