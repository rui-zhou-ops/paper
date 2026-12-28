"""Portable deterministic checks. No solver and no private data."""

from fractions import Fraction as F
from itertools import product
from pathlib import Path
from csv import DictReader
import random


def dot(x, y):
    return sum(a * b for a, b in zip(x, y))


def sq(x):
    return dot(x, x)


def comb(*terms):
    return tuple(sum(a * x[i] for a, x in terms) for i in range(2))


def second(z, i):
    return comb((1, z[i - 1]), (-2, z[i]), (1, z[i + 1]))


def e(i):
    return [(1, 0), (0, 1), (-1, 0), (0, -1)][i % 4]


def spin(n):
    m = n - 2
    b = [(0, 0)] + [e(i) for i in range(1, n - 1)] + [(0, 0)]
    g = [b[1]] + [second(b, i) for i in range(1, m + 1)] + [b[m]]
    assert all(1 <= sq(v) <= 16 for v in g)
    w = [0] + [(i - 1) ** 2 for i in range(1, m + 1)] + [0]
    f = [comb((s, v)) for s, v in zip(w, b)]
    q = [f[1]] + [second(f, i) for i in range(1, m + 1)] + [f[m]]
    assert q[0] == (0, 0) and q[-1] == comb((w[m], g[-1]))
    assert sq(q[1]) == 1
    for i in range(2, m + 1):
        assert sq(comb((1, q[i]), (-w[i], g[i]))) <= 16 * w[i]
        assert sq(q[i]) >= 4 * w[i] ** 2 and sq(g[i]) >= 4
    assert 6 * sum(w) == m * (m - 1) * (2 * m - 1)
    for omit in range(n):
        r = [1] * n
        r[omit] = -(2 * n - 3)
        c = [r[0], 0] + [0] * (n - 3) + [-r[-1]]
        for i in range(1, m):
            c[i + 1] = c[i - 1] + r[i] + 1
        Z = []
        for i in range(n):
            a = (int(i == 1) - int(i == m)) * c[i] - r[i] if 1 <= i <= m else 0
            Z.append(comb((a, e(i)), (2 * c[i], e(i + 1))))
            assert abs(c[i]) <= 2 * n and sq(Z[i]) <= (8 * n) ** 2
            assert dot(g[i], Z[i]) == 2 * r[i]
        for j in range(1, m + 1):
            assert second([e(j - 1), e(j), e(j + 1)], 1) == comb((-2, e(j)))
            assert dot(e(j), second(Z, j)) == -2
    return n


def grid():
    rng = random.Random(191912)
    total = 0
    for n in range(3, 20):
        T = [0]
        for i in range(n - 1):
            T.append(T[-1] + rng.randrange(1, 100))
        h = [b - a for a, b in zip(T, T[1:])]
        X = [rng.randrange(-1000, 1000) for _ in T]
        v = [F(b - a, l) for a, b, l in zip(X, X[1:], h)]
        for i in range(n - 1):
            for j in range(i + 1):
                for k in range(i + 1, n):
                    z = sum(
                        h[l] * abs(T[i] + T[i + 1] - T[l] - T[l + 1])
                        for l in range(j, k)
                    )
                    assert z == (T[i] - T[j]) * (T[i + 1] - T[j]) + (
                        T[k] - T[i + 1]
                    ) * (T[k] - T[i])
        for i in range(1, n - 1):
            a, b = T[i], T[-1] - T[i]
            G = [min(a, T[j]) * min(b, T[-1] - T[j]) for j in range(1, n - 1)]
            assert b * X[0] + a * X[-1] - T[-1] * X[i] == sum(
                u * (r - l) for u, l, r in zip(G, v, v[1:])
            )
            assert sum(u * (l + r) for u, l, r in zip(G, h, h[1:])) == a * b * T[-1]
            total += 1
    return total


def small():
    # Speed-active triple in cm, .1 s spacing, versus the pair and chord bounds.
    assert 300**2 + 8**2 < 304**2 and 300**2 + 4**2 > 300**2
    # Gap vs chord length, unit normal (1,0), integer ball.
    pts = [v for v in product(range(-5, 6), repeat=2) if sq(v) <= 25]
    for x, y in product(pts, repeat=2):
        assert sq(comb((1, x), (-1, y))) <= 20 * ((5 - x[0]) + (5 - y[0]))
    return len(pts) ** 2


def tables():
    root = Path(__file__).parent / "results/space19h"

    def table(name):
        with (root / (name + ".csv")).open(encoding="utf8") as f:
            return list(DictReader(f))

    M = table("method")
    assert len(M) == 140
    for z in M:
        assert float(z["max_bound_um"]) < int(z["tol_um"])
        if z["method"][0] == "H":
            assert z["complete"] == z["n"]
            if z["tol_um"] == "1000":
                assert z["both"] == z["n"] and z["span"] == z["W"]
    for z in table("exact"):
        k = z["group"]
        r = [a for a in table("ranges") if a["group"] == k]
        assert sum(int(a["n"]) for a in r if a["lower"] == a["upper_or_11plus"]) == int(
            z["closed"]
        )
        assert int(z["at3"]) + int(z["over3"]) == int(z["n"])
    for r in table("extra"):
        assert r["same"] == r["same_bounds"] == r["complete"] == r["n"]
    for z in table("margin"):
        g = z["group"]
        a = next(t for t in table("exact") if t["group"] == g)
        assert z["was"] == a["closed"] and int(z["closed"]) >= int(z["was"])
        assert int(z["lower"]) >= int(a["lower_total"]) and int(z["upper"]) <= int(
            a["upper_total"]
        )
        hist = [t for t in table("margin_ranges") if t["group"] == g]
        assert sum(int(t["n"]) for t in hist) == int(z["n"])
        assert sum(
            int(t["n"]) for t in hist if t["lower"] == t["upper_or_11plus"]
        ) == int(z["closed"])
        assert sum(int(t["lower"]) * int(t["n"]) for t in hist) == int(z["lower"])
        methods = {
            t["method"]: t for t in M if t["group"] == g and t["tol_um"] == "1000"
        }
        for t in table("timing"):
            if t["group"] == g:
                x, y = methods[t["method"]], methods[t["ref"]]
                assert x["median_s"] == t["median_s"] and y["median_s"] == t["ref_s"]
                assert sum(
                    float(x[f"s{j}"]) < float(y[f"s{j}"]) for j in range(1, 4)
                ) == int(t["rounds_faster"])
        for m in ("H1", "H2", "H3"):
            row = methods[m]
            routes = [
                t for t in table("routes") if t["group"] == g and t["method"] == m
            ]
            for key in ("n", "calls", "cones"):
                assert sum(int(t[key]) for t in routes) == int(row[key])
            assert sum(
                int(t["queries"])
                for t in table("steps")
                if t["group"] == g and t["method"] == m
            ) == int(row["calls"])
    c = table("conflict")[0]
    assert int(c["left_um"]) < 10000 <= int(c["right_um"])
    with (root / "discovery.tsv").open(encoding="utf8") as f:
        items = list(DictReader(f, delimiter="\t"))
        assert len(items) == 240 and len({z["DOI"] for z in items}) == 239
        assert len({z["DOI"] for z in items if z["prior"] == "0"}) == 189


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    print(sum(spin(n) for n in [*range(4, 65), 100, 257]), grid(), small())
    tables()
    print("OK")
