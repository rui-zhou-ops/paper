"""Exact elementary constructions, no SPD data or numerical optimizer."""

from itertools import combinations
from math import isqrt, comb
from fractions import Fraction as Q


def add(x, y):
    return tuple(a + b for a, b in zip(x, y))


def mul(x, c):
    return tuple(a * c for a in x)


def sub(x, y):
    return add(x, mul(y, -1))


def dot(x, y):
    return sum(a * b for a, b in zip(x, y))


def norm2(x):
    return dot(x, x)


def up(x):
    den = 10**10
    y = Q(isqrt(int(norm2(x) * den**2)) + 1, den)
    assert y * y > norm2(x)
    return y


def positive(tau):
    # 0.1 s grid, 4 anchors and zero reference at all other times.
    b = Q(29, 50)
    a = [(Q(1), b), (-b, Q(-1)), (-b, Q(1)), (Q(1), -b)]
    z = (Q(0), Q(0))
    d = 3 * tau // 10
    H = Q(d, 10)
    n = 3 * d + 1
    ref = [a[j // d] if j % d == 0 else z for j in range(n)]

    def line(indices):
        p = sorted(j // d for j in indices if j % d == 0)
        if len(p) == 3:
            i, j, k = p
            slope = mul(sub(a[k], a[i]), Q(1, k - i))
            c = sub(a[i], mul(slope, i))
            return add(c, mul(sub(a[j], add(c, mul(slope, j))), Q(1, 2))), slope
        if len(p) == 2:
            if p == [0, 1]:
                return (Q(30, 100), Q(-12, 100)), (-Q(18, 100), -Q(18, 100))
            if p == [2, 3]:
                return (-Q(24, 100), Q(66, 100)), (Q(18, 100), -Q(18, 100))
            return mul(add(a[p[0]], a[p[1]]), Q(1, 2)), z
        return (mul(a[p[0]], Q(1, 2)) if p else z), z

    def check(indices):
        c, v = line(indices)
        assert norm2(v) * tau * tau <= (30 * H) ** 2
        assert all(norm2(sub(add(c, mul(v, Q(i, d))), ref[i])) <= 1 for i in indices)

    for indices in combinations(range(n), 3):
        check(indices)
    check(range(d + 1))
    check(range(d + 1, n))
    # Two coarse second differences have norm at most A H^2 by averaging fine changes.
    U = (1, b)
    W = (1, -b)
    G = [U, sub(W, mul(U, 2)), sub(U, mul(W, 2)), W]
    numerator = tau * sum(dot(g, y) for g, y in zip(G, a)) - 8 * H**2 * (up(U) + up(W))
    lower = numerator / sum(map(up, G))
    assert lower > Q({10: 11297, 20: 22067}[tau], 1000)
    assert 200 - 4 * tau > 2 * (tau + 1) + 3
    print(
        "positive margin",
        tau,
        n,
        comb(n, 3),
        "triples, strict full radius >",
        float(lower),
    )
    return lower


def alternating(h):
    # Discrete scalar alternating obstruction, V=30 A=8, Ah<2V.
    delta = min(8 * h * h, 30 * h)
    assert delta > 4 * h * h
    for n in range(2, 32):
        for k in range((n - 1) // 2 + 1):
            cuts = list(range(0, 2 * k + 1, 2)) + [n]
            errors = 0
            for i, j in zip(cuts, cuts[1:]):
                x = [delta * (u % 6 in (1, 2, 3)) for u in range(j - i)]
                assert all(abs(a - b) <= 30 * h for a, b in zip(x, x[1:]))
                assert all(
                    abs(a - 2 * b + c) <= 8 * h * h for a, b, c in zip(x, x[1:], x[2:])
                )
                mismatch = [u for u, p in enumerate(x) if p != delta * (u % 2)]
                errors += len(mismatch)
            assert errors == max(0, (n - 2 * k) // 3)


def rank_check(r, h):
    # Earlier short-step construction: independent rational turns and modular full-rank witness.
    m = r - 1
    p = Q(99, 100)
    L = (1 + p * p) / (4 * p)
    x = (L - 1, Q(0))
    U = [(Q((-1) ** j), Q(0)) for j in range(m if m % 2 == 0 else m - 2)]
    if m % 2:
        u = (-2 * p / (1 + p * p), (1 - p * p) / (1 + p * p))
        U.extend([u, mul(add((L, Q(0)), u), -1 / L)])
    assert len(U) == m and norm2(x) < Q(1, 4)
    for j, (a, b) in enumerate(U):
        t = Q(j + 1, 10**9)
        c, d = (1 - t * t) / (1 + t * t), 2 * t / (1 + t * t)
        U[j] = (a * c - b * d, a * d + b * c)
        assert norm2(U[j]) == 1
        x = add(x, U[j])
        assert norm2(x) < (30 / (8 * h)) ** 2
    assert norm2(x) < Q(1, 4)
    # Nonzero rational minor follows from full rank after reduction modulo the prime.
    prime = 1000000007

    def reduce(q):
        return q.numerator * pow(q.denominator, -1, prime) % prime

    cols = 2 * (m + 2)
    rows = []
    for j, u in enumerate(U):
        a, b = map(reduce, u)
        rows.append(
            [0] * (2 * j) + [a, b, -2 * a, -2 * b, a, b] + [0] * (cols - 2 * j - 6)
        )
    g = [sum(col) % prime for col in zip(*rows)]
    for j in range(m + 2):
        rows.append([0] * (2 * j) + g[2 * j : 2 * j + 2] + [0] * (cols - 2 * j - 2))
    # The sum of acceleration rows equals the sum of position rows. Rank one
    # below row count plus this full-support relation proves independence on any deletion.
    assert not any((sum(col[:m]) - sum(col[m:])) % prime for col in zip(*rows))
    rank = 0
    for j in range(cols):
        i = next((i for i in range(rank, len(rows)) if rows[i][j] % prime), None)
        if i is None:
            continue
        rows[i], rows[rank] = rows[rank], rows[i]
        a = rows[rank]
        inverse = pow(a[j], -1, prime)
        for l in range(rank + 1, len(rows)):
            t = rows[l][j] * inverse % prime
            if t:
                rows[l] = [(x - t * y) % prime for x, y in zip(rows[l], a)]
        rank += 1
    assert rank == 2 * m + 1


def chord(m):
    # Integer kernel in units h/m, verify every discrete evaluation time.
    c = m // 2

    def kernel(i, j):
        return min(i, j) * (m - max(i, j))

    rhs = m * c * (m - c)
    for i in range(m + 1):
        assert sum(abs(2 * kernel(i, j) - kernel(c, j)) for j in range(1, m)) * 2 <= rhs
        assert 2 * sum(kernel(i, j) for j in range(1, m)) == m * i * (m - i)
    # Scalar parabola. Compare to chords, with best possible uniform vertical shift.
    assert max(i * (m - i) for i in range(m + 1)) == c * (m - c)


def test():
    for m in range(1, 102):
        chord(m)
    print("101 uniform chord grids passed")

    for t in [10, 20]:
        positive(t)
    for h in (Q(1, 100), Q(1, 10), Q(1), Q(4), Q(7499, 1000)):
        alternating(h)
        for r in range(3, 26):
            rank_check(r, h)
    print("115 independent rank tests and alternating two-point cases passed")


if __name__ == "__main__":
    test()
