"""New loss constants. Integer tests for the path, numerical for the taper."""

from math import sin, cos, pi, fsum, hypot
from pathlib import Path
import sys
from csv import writer


def sq(v):
    return sum(x * x for x in v)


def dot(v, w):
    return sum(x * y for x, y in zip(v, w))


def spin(n):
    # Work in units of D, multiply Z by 12. Index n-1 is the last endpoint.
    e = [(1, 0), (0, 1), (-1, 0), (0, -1)] * (n // 4 + 2)
    g = [[0, 0] for _ in range(n)]
    for j in range(1, n - 1):
        for i, k in [(j - 1, 1), (j, -2), (j + 1, 1)]:
            for b in range(2):
                g[i][b] += k * e[j][b]
    counts = [0] * n
    too_strong = [0] * n
    for bits in range(1, 2**n - 1):
        keep = [(bits >> i) & 1 for i in range(n)]
        s = sum(keep)
        den = 288 * s * s
        for pivot in range(n):
            if keep[pivot]:
                continue
            counts[s] += 1
            r = [6 if flag else -int(0 < i < n - 1) for i, flag in enumerate(keep)]
            r[pivot] -= sum(r) + n - 2
            c = [r[0], 0]
            for j in range(1, n - 2):
                c.append(c[j - 1] + r[j] + 1)
            c.append(-r[-1])
            u = [0] + [-x for x in r[1:-1]] + [0]
            u[-2] -= c[-2]
            z = [
                tuple(u[i] * x + 2 * c[i] * y for x, y in zip(e[i], e[i + 1]))
                for i in range(n)
            ]
            too_strong[s] += int(any(sq(t) > 245 * s * s for t in z))
            path = []
            for i, t in enumerate(z):
                assert dot(g[i], t) == 2 * r[i]
                assert abs(c[i]) <= 7 * s and abs(u[i]) <= 7 * s + 1
                path.append(tuple(-4 * den * x + 5 * y for x, y in zip(e[i], t)))
                if keep[i]:
                    assert sq(t) <= 245 * s * s
                    # Compare residual with 1-1/(18s^2), clearing sqrt(g.g).
                    assert (32 * den + 25 * sq(t) - 256) ** 2 * sq(g[i]) <= (
                        120 * den
                    ) ** 2
            for x, y in zip(path, path[1:]):
                assert sq([a - b for a, b in zip(x, y)]) < (300 * den) ** 2
            for j in range(1, n - 1):
                row = [a - 2 * b + d for a, b, d in zip(*z[j - 1 : j + 2])]
                assert dot(row, e[j]) == -2
                if s >= 3:
                    assert 5 * sq(row) <= 64 * 144 * s * s
                acc = [a - 2 * b + d for a, b, d in zip(*path[j - 1 : j + 2])]
                assert sq(acc) <= (8 * den) ** 2
    assert sum(counts) == n * (2 ** (n - 1) - 1)
    return [(n, s, counts[s], too_strong[s]) for s in range(1, n)]


def limits():
    # Distinct inclusion-minimal sets at one optimum. Integer millimetres.
    x = (0, 3000, 5960, 8860, 11840)
    y = [v + e for v, e in zip(x, (-10, 10, 10, -10, 10))]
    assert max(abs(a - b) for a, b in zip(x, y)) == 10
    assert max(abs(a - b) for a, b in zip(x, x[1:])) == 3000
    second = lambda z: [a - 2 * b + c for a, b, c in zip(z, z[1:], z[2:])]
    assert max(map(abs, second(x))) == 80
    assert y[1] - y[0] - 3000 == 2 * 10
    assert second(y)[-1] - 80 == 4 * 10
    assert all(abs(y[i] - y[j]) <= 3000 * (j - i) for j in (3, 4) for i in range(2, j))
    # Plug-in bounds for E=10 mm, B1 and H at most one, r=18.
    from fractions import Fraction as F

    assert 10 * F(10, 17**2) * (2 + F(4, 17)) < F(78, 100)
    assert 10 * F(2, 16) > 1 and 10 * F(10, 17**2) * (9 + F(4, 17)) > 1
    print("PASS simultaneous pair and triple, 18-position bound")


def weights():
    checked = failures = 0
    for k in [*range(1, 513), 1023, 2047, 4095]:
        a = pi / (k + 1)
        t = (
            [0.0, 0.0]
            + [2 * sin(s * a) ** 2 / (k + 1) for s in range(1, k + 1)]
            + [0.0, 0.0]
        )
        z = sin(a) ** 2
        coeff = (2 * (k - 1) * cos(a) ** 2 + (k * k - 4 * k + 6) * z / 3) / (k + 1)
        for side in (-1, 1):
            value = (
                fsum((t[j + side] - t[j]) ** 2 / (2 * t[j]) for j in range(2, k + 2))
                / z
            )
            assert abs(value - coeff) < 1.0e-10 and 0 < value < 2
        for net, left, right in [
            (1.0, (-1.0e-6, 0.0), (0.0, 0.0)),
            (1.0, (0.0, 1.0), (0.0, -1.0)),
            (0.0, (1.0, 2.0), (-2.0, 1.0)),
            (1.0e-8, (-1.0, -3.0), (0.6, 1.1)),
            (1.0, (0.2, 0.3), (-0.4, 0.7)),
            (1.0, (0.0, 0.0), (0.0, 0.0)),
        ]:
            m = hypot(*left) + hypot(*right)

            def term(i):
                x, y = [
                    (t[i - 1] - t[i]) * l + (t[i + 1] - t[i]) * r
                    for l, r in zip(left, right)
                ]
                x += t[i] * net
                return hypot(x, y) - x

            excess = fsum(term(j) for j in range(1, k + 3))
            assert excess <= 4 * m / (k + 1) + 1.0e-14
            if net:
                quad = z * coeff * m * m / net
                assert excess <= quad + 4 * m * z / (k + 1) + 1.0e-14
                failures += excess > quad + 1.0e-14
            checked += 1
    print("numerical taper checks, failures without exterior:", checked, failures)
    assert failures


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    limits()
    weights()
    data = [row for n in range(4, 14) for row in spin(n)]
    print(
        "spin pairs, false all-index extension:",
        sum(r[2] for r in data),
        sum(r[3] for r in data),
    )
    if len(sys.argv) > 1:
        with Path(sys.argv[1]).open("w", newline="", encoding="utf8") as f:
            w = writer(f, lineterminator="\n")
            w.writerow("n size tested false_extension".split())
            w.writerows(data)
