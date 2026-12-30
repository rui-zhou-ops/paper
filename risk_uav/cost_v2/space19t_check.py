"""Rational boundary checks and public totals. Standard library only."""

from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path
import csv


def mix(v, op):
    a, b, p = op
    return p * v[a] + (1 - p) * v[b]


def actions(t, r):
    n = len(t)
    assert 3 <= r <= n and all(u < v for u, v in zip(t, t[1:]))
    return {
        j: [
            (a, b, F(t[b] - t[j], t[b] - t[a]))
            for a in range(j - 1, max(-1, j - r + 1), -1)
            for b in range(j + 1, min(n, a + r))
        ]
        for j in range(1, n - 1)
    }


def value(policy):
    # Rational elimination with both absorbing endpoints fixed.
    n = len(policy) + 2
    mat = [[F(i == j) for j in range(n)] + [F(i in policy)] for i in range(n)]
    for i, (a, b, p) in policy.items():
        mat[i][a] -= p
        mat[i][b] -= 1 - p
    for j, line in enumerate(mat):
        assert line[j] > 0
        mat[j] = [x / line[j] for x in line]
        for i, row in enumerate(mat):
            if i != j and row[j]:
                mat[i] = [x - row[j] * y for x, y in zip(row, mat[j])]
    return [row[-1] for row in mat]


def bellman(t, r):
    acts = actions(t, r)
    pi = {i: A[0] for i, A in acts.items()}
    prev = None
    while True:
        v = value(pi)
        if prev is not None:
            assert sum(v) < sum(prev) and all(x <= y for x, y in zip(v, prev))
        prev = v
        for i, A in acts.items():
            best = min(A, key=lambda op: mix(v, op))
            if 1 + mix(v, best) < v[i]:
                pi[i] = best
        if all(1 + mix(v, pi[i]) == v[i] for i in acts):
            return v


def score(t, z, r):
    return max(
        [F(0)]
        + [
            ((t[b] - t[j]) * z[a] + (t[j] - t[a]) * z[b] - (t[b] - t[a]) * z[j])
            / (2 * (t[b] - t[a]))
            for a, j, b in combinations(range(len(t)), 3)
            if b - a < r
        ]
    )


def grid():
    cases = policies = 0
    for n in range(3, 17):
        N = n - 1
        for t in (list(range(n)), [j * j for j in range(n)]):
            for r in range(3, n + 1):
                v = bellman(t, r)
                K = max(v)
                z = [1 - 2 * u / K for u in v]
                assert max(z) == z[0] == z[N] == 1 and min(z) == -1
                assert score(t, z, n) == 1 and score(t, z, r) * K == 1
                A = actions(t, r)
                for i, ops in A.items():
                    assert v[i] == 1 + min(mix(v, o) for o in ops)
                if n <= 6:
                    for pi in product(*A.values()):
                        U = value(dict(zip(A, pi)))
                        assert all(x <= y for x, y in zip(v, U))
                        policies += 1
                if t[2] == 2:
                    J = F(N * N // 4, (r - 1) ** 2 // 4)
                    assert J <= K <= J + 1
                    if r == 3 or r == n:
                        assert K == J
                cases += 1
    print("Bellman grids and widths", cases, "enumerated policies", policies)
    print("N=6, L=4", *[str(x) for x in bellman(range(7), 5)])


def split(t, b):
    v = [F(0)] + [(y - x) / (s - r) for r, s, x, y in zip(t, t[1:], b, b[1:])] + [F(0)]
    return [y - x for x, y in zip(v, v[1:])]


def uniform():
    cases = 0
    for n in range(5, 26):
        m = n - 4
        k = n - 3
        for u in [F(1, n), F(1, n * n), F(1, 2 * n**3)]:
            p = 2 + u
            t = [F(0), F(1), 1 + u] + [p + F(j, m) for j in range(m + 1)]
            b = [min(v, p * (1 + p - v)) for v in t]
            g = split(t, b)
            M = sum(map(abs, g))
            assert M == 2 * (1 + p) and list(filter(bool, g)) == [1, -1 - p, p]
            I = sum((b[i] + b[i + 1]) / (t[i + 1] - t[i]) for i in range(n - 1))
            assert I == 5 + 2 * u + 2 / u + p * m * m
            total = 0
            for s in range(2 - k, n - 1):
                w = [v if s <= j < s + k else F(0) for j, v in enumerate(b)]
                total += sum(map(abs, split(t, w)))
            assert total - k * M == 2 * (I - 1 - p)
            assert (1 + 2 / u - p) <= I - 1 - p < I
            cases += 1
    print("exact uniform excess", cases)


def cusp():
    H, D = F(1, 10), F(1, 100)
    cases = 0
    for m in [4, 8, 12, 16, 24]:
        t = list(range(4 * m + 1))
        z = []
        for i in t:
            u = F(i, m)
            z.append(
                D
                * (
                    2 * (u - 1) ** 2 - 1
                    if i <= m
                    else (
                        (u - 1) ** 2 - 1
                        if i <= 2 * m
                        else F(5, 4) * (u - 2) ** 2 - 2 * (u - 2)
                    )
                )
            )
        assert [i for i in t if abs(z[i]) >= D] == [0, m, 4 * m] and z[m] == -D
        y = [4 * (H * i / m) ** 2 + v for i, v in enumerate(z)]
        assert all(abs(a - b) < 30 * H / m for a, b in zip(y, y[1:]))
        for r in sorted({3, 4, 5, 1 + m // 2, 1 + m}):
            s = (r - 1) // 2
            C = score(t, z, r)
            assert C == D * ((r - 1) ** 2 // 4) / m**2
            u = F(s, m)
            lower = (2 * y[2 * m] - y[2 * m - s] - y[2 * m + s] - 8 * (H * u) ** 2) / 4
            assert lower == D * u - (4 * H**2 + 9 * D / 16) * u * u
            if m >= 8 and r == 3:
                assert lower > C
            cases += 1
    print("opposite sign checks", cases)
    for e in [1, 2]:
        z = [-10, -10 + e, 0, 10 - e, 10]
        C = max(F(y - x, 2) for x, y in zip(z, z[2:]))
        Q = max(F(y - x, 2) for x, y in zip(z, z[3:]))
        assert C == 10 - e and Q == 10 - F(e, 2) and (10 - Q < 1) == (e == 1)
    print("regular speed checks", 2)


def aggregates():
    base = Path(__file__).resolve().parent / "results" / "space19t"

    def table(name):
        with (base / (name + ".csv")).open() as f:
            return [
                dict(zip(row, map(int, row.values())))
                for row in (
                    {
                        k: v
                        for k, v in line.items()
                        if k not in ("group", "method", "metric")
                    }
                    for line in csv.DictReader(f)
                )
            ]

    G = table("groups")
    allrows = G[0]
    for k, x in allrows.items():
        assert x == sum(r[k] for r in G[1:5]) == G[6][k] + G[7][k]
    for r in G:
        assert r["hit"] + r["excluded"] + r["unresolved"] == r["n"]
        assert r["hit"] <= r["inside"] <= r["gain"]
    assert [
        allrows[k] for k in ("n", "blocks", "gain", "hit", "excluded", "positive")
    ] == [568, 1136, 87, 65, 503, 521]
    assert G[8]["n"] == 22 and G[8]["inside"] == 18 and G[5]["hit"] == 13
    for k, row in zip(
        "inside summed sine multi clip xin xout".split(), table("paired"), strict=True
    ):
        assert sum(row.values()) == 568 and row["both"] + row["single_only"] == 65
        assert row["both"] + row["comparator_only"] == allrows[k]
    for row in table("bounds"):
        assert 0 <= row["median_lower_nm"] <= row["median_upper_nm"]
    assert table("diagnostic")[0]["Solved"] == 1136
    print("aggregate consistency only")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    uniform()
    grid()
    cusp()
    aggregates()
    print("PASS 19T")
