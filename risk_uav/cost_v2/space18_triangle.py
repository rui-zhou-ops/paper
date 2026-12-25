"""Integer checks for the two three-point and two four-point analytical bounds."""

from fractions import Fraction as F
from math import isqrt, comb
from pathlib import Path
from itertools import combinations
import json

P = Path(__file__).resolve().parent / "results/space18"
U = 10**6
FOLD = ((0, 0), (500, 3950), (3200, 2150), (-200, 135))  # cm
PATT = (0, 1, 2, 3, 2, 1)


def tag(i):
    return PATT[i % 6]


def triples():
    for i in range(6):
        for m in range(2, 14):
            for l in range(1, m):
                s = (i, i + l, i + m)
                if len(set(map(tag, s))) == 3:
                    yield s


def sq(x):
    return sum(v * v for v in x)


def diff(a, b):
    return [x - y for x, y in zip(a, b)]


def lower(x):
    Q = 10**14
    return F(isqrt((x * Q * Q).numerator // (x * Q * Q).denominator), Q)


def upper(x):
    return lower(x) + F(1, 10**14)


def check_three(lines):
    # 10 metres: regular triangle, side below 20; straight line for any triple.
    v = 3
    R = F(1147, 100)
    T = 10
    xi = F(2, 25)
    assert 3 * R**2 <= 4 * T**2
    assert (F(3, 2) * R - T) ** 2 + F(3, 4) * R**2 + v * v - v * R * lower(F(3)) < T * T
    b = F(41, 100)
    z = ((3 + 3 * b * lower(F(3))) * R - 2 * xi * upper(1 + b * b)) / (
        2 * (upper(1 + b * b) + upper(1 + 9 * b * b))
    )
    assert z > 11
    # 20 metres: folded four labels, complete short-span affine witnesses.
    assert max(sq(diff(a, b)) for a, b in combinations(FOLD, 2)) <= 4000**2
    assert 14 * v >= 40
    assert len(lines) == len(list(triples()))
    for s, record in zip(triples(), lines):
        assert list(s) == record[:3] and len(record) == 7
        assert all(type(x) == int for x in record)
        a = record[3:5]
        u = record[5:]
        assert sq(u) <= (v * U) ** 2
        for i in s:
            x = [p + (i - s[0]) * q for p, q in zip(a, u)]
            assert sq(diff(x, [k * (U // 100) for k in FOLD[tag(i)]])) <= (20 * U) ** 2
    B = [[-1, 1, 0, 0], [0, -1, 1, 0], [0, 0, -1, 1], [1, -2, 1, 0], [0, 1, -2, 1]]
    w = [[0, 0], [-2, 1], [0, 0], [6, 21], [16, 14]]
    g = [[sum(b[i] * d[k] for b, d in zip(B, w)) for k in range(2)] for i in range(4)]
    obj = F(abs(sum(a * c for d, p in zip(g, FOLD) for a, c in zip(d, p))), 100)
    cost = sum((v if i < 3 else xi) * upper(F(sq(a))) for i, a in enumerate(w))
    x = (obj - cost) / sum(upper(F(sq(k))) for k in g)
    assert x > 21
    print("three-point lower radii", float(z), float(x), "short lines", len(lines))
    return z, x


def check_four():
    # 0.1 s spacing, test the circle construction conservatively with rational endpoints.
    xi = F(2, 25)
    ans = []
    for T in (10, 20):
        u2 = xi / (4 * T)
        assert u2 <= F(1, 4)
        assert 4 * T * T * u2 <= 9
        R = T * (lower(1 - u2) + lower(u2 / 3))
        assert 3 * R**2 <= 4 * T**2
        val = R - T - F(4, 9) * xi
        assert val > F(1, 10)
        ans.append(val)
    # Triangular weights, equilateral basis with e_C= -e_A-e_B.
    a = [1, 2, 3, 2, 1]
    w = [(1, 0), (2, 2), (0, 1)]
    g = [
        (a[i] * x, a[i] * y)
        for i, (x, y) in enumerate([(1, 0), (0, 1), (-1, -1), (1, 0), (0, 1)])
    ]
    for i in range(5):
        for j in range(2):
            assert g[i][j] == sum(
                c * w[i - h][j] for h, c in enumerate([1, -2, 1]) if 0 <= i - h < 3
            )
    assert [x * x - x * y + y * y for x, y in w] == [1, 4, 1]
    print("four-point strict margin thresholds", *[float(z) for z in ans])
    return ans


def check():
    if not __debug__:
        raise ValueError("Use assertions")
    check_three(json.loads((P / "fold.json").read_bytes()))
    check_four()


if __name__ == "__main__":
    check()
