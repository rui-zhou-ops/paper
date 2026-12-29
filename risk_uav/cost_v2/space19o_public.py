"""19O synthetic falsification checks. CPython, assertions on, no solver or road inputs."""

from fractions import Fraction as F
from itertools import combinations, product
from math import isqrt
from statistics import median
from pathlib import Path
import subprocess, sys
from space19j_dynamic import worst
from space19m_test import ordered
from space19n_public import table
from space19o_search import refine


def thresholds(c):
    # Independent run test. For each list, compute infimum of 2V as a
    # maximum subarray sum with either orientation. Equality is excluded.
    m = len(c)
    by_size = {}
    for t in range((m + 1) // 2 + 1):
        for A in combinations(range(m), t):
            if any(v == u + 1 for u, v in zip(A, A[1:])):
                continue
            j = {a: (-1) ** i for i, a in enumerate(A)}
            q = 0
            for sign in (1, -1):
                s = 0
                for i, v in enumerate(c):
                    s = max(0, s + (sign * j[i] if i in j else -1) * v)
                    q = max(q, s)
            by_size[t] = min(q, by_size.get(t, q))
    return by_size


def scalar():
    grids = checks = 0
    for m in range(9):
        for c in product((1, 3, 9) if m <= 6 else (1, 10**12 + 1), repeat=m):
            grids += 1
            h = thresholds(c)
            for r in set(h.values()):
                if r == 0:
                    continue
                for a in (-1, 0, 1):
                    # Compare at the breakpoint and exactly 1/1000 to either side (2V).
                    w = 1000 * r + a
                    assert worst(w, [2000 * b for b in c]) == 2 + max(
                        j for j, q in h.items() if 1000 * q < w
                    )
                    checks += 1
    print("grids and strict breakpoint checks", grids, checks, flush=True)


def primitive(rows, k):
    # Homogeneous equations of codimension k-1. Return a nonnegative ray.
    v = list(rows)
    pivots = []
    for j in range(k):
        n = len(pivots)
        r = next((i for i in range(n, k - 1) if v[i][j]), None)
        if r is None:
            continue
        v[n], v[r] = v[r], v[n]
        for i in range(n + 1, k - 1):
            if v[i][j]:
                v[i] = [v[n][j] * u - v[i][j] * w for u, w in zip(v[i], v[n])]
        pivots.append(j)
    if len(pivots) != k - 1:
        return
    x = [0] * k
    x[next(i for i in range(k) if i not in pivots)] = 1
    for j, row in reversed(list(zip(pivots, v))):
        s = sum(t * a for t, a in zip(x, row))
        x = [z * row[j] for z in x]
        x[j] = -s
    if max(x) <= 0:
        x = [-z for z in x]
    if min(x) >= 0:
        return x


def tv():
    # Enumerate all vertices of all cells of the absolute-value objective.
    # Avoid relying on the root/flat-top formula to build the candidates.
    vertices = problems = 0
    for k in range(1, 7):
        for u in (-4, 0, 1, 2, 3, 4, 5, 6, 7, 8, 12):
            coords = [[int(i == j) for i in range(k)] for j in range(k)]
            walls = [
                [
                    u * int(i == s)
                    + (8 - 2 * u) * int(i == s - 1)
                    - (8 - u) * int(i == s - 2)
                    for i in range(k)
                ]
                for s in range(k + 2)
            ]
            best = None
            for C in combinations(coords + walls[1:-1], k - 1):
                x = primitive(C, k)
                if x is None:
                    continue
                vertices += 1
                val = F(
                    sum(abs(sum(a * z for a, z in zip(r, x))) for r in walls),
                    8 * sum(x),
                )
                if best is None or val < best:
                    best = val
            if 0 <= u <= 8:
                q = F(min(u, 8 - u), max(u, 8 - u))
                assert best == 2 / (k + 1 - sum((-q) ** j for j in range(k + 1)))
            else:
                assert best >= F(2, k)
            problems += 1
    print("fixed projection problems and vertex visits", problems, vertices, flush=True)


def tilted():
    # Vectors with integral norms allow exact unit tests even when split
    # vectors have irrational lengths. Verify the supporting linear forms.
    tested = 0
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    V = [(1, 0), (-1, 0), (0, -1), (0, 1), (3, 4), (-3, 4), (-4, -3)]
    add = lambda u, v: tuple(x + y for x, y in zip(u, v))
    mul = lambda c, u: tuple(c * x for x in u)
    for k in (1, 2, 3, 5, 12, 31):
        for g, D, L in product(V, V, [(0, 0), (-10, 1), (2, -5)]):
            U = add(D, L)
            a = isqrt(dot(g, g))
            d = isqrt(dot(D, D))
            C = F(k * a, d)
            lam = 2 * C + 1
            t = 1 + 2 * lam / k
            sig = -1 if dot(g, D) > 0 else 1
            p = mul(F(1, a), g)
            w = mul(F(sig, d), D)
            diff = add(w, mul(-1, p))
            # l1 dominates the sum of Euclidean incoming norms in this test
            M = sum(map(abs, L + U))
            for x in (
                [1] * k,
                [1] + [0] * (k - 1),
                [0] * (k - 1) + [1],
                [i % 3 + 1 for i in range(k)],
            ):
                seq = [0, 0] + [F(v, sum(x)) for v in x] + [0, 0]
                value = W = 0
                for s in range(k + 2):
                    phi = t ** (-s if sig == 1 else s - k - 1)
                    W += phi * seq[s + 1]
                    z = add(
                        mul(seq[s + 1], g),
                        add(
                            mul(seq[s] - seq[s + 1], L), mul(seq[s + 2] - seq[s + 1], U)
                        ),
                    )
                    value += phi * dot(diff, z)
                P = (t - 1 / t) / 2
                Q = (t + 1 / t - 2) / 2
                assert value == W * dot(
                    diff, add(g, add(mul(sig * P, D), mul(Q, add(L, U))))
                )
                assert k * value >= t ** (-k - 1) * d - 4 * lam**2 * M / k
                tested += 1
    print("exact geometric tests", tested, flush=True)


def rotate():
    # Integer coordinates for 12 Z, tested in fixed Cartesian axes.
    count = outside = 0
    E = [(1, 0), (0, 1), (-1, 0), (0, -1)]
    norm = lambda a: sum(t * t for t in a)
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    for n in (14, 15, 30, 31, 127, 128, 1023, 4096):
        e = [E[i % 4] for i in range(n)]
        b = [(0, 0)] + e[1:-1] + [(0, 0)]
        g = (
            [b[1]]
            + [
                tuple(a - 2 * d + f for a, d, f in zip(b[i - 1], b[i], b[i + 1]))
                for i in range(1, n - 1)
            ]
            + [b[-2]]
        )
        for l in sorted({0, 1, 2, n // 2, n - 3, n - 2, n - 1}):
            for keep in (
                {l - 1, l - 3, l - 5} if l >= 6 else {6, 7, 8, 9},
                set(range(n)),
                set(range(0, n, 2)),
                {0, 1, 2, n - 3, n - 2, n - 1},
                set(range(n // 2, n)),
                {0, n // 2, n - 1, l + 1 if l + 1 < n else 1},
            ):
                keep.discard(l)
                s = len(keep)
                assert s >= 3
                r = [6 if i in keep else -int(i not in (0, n - 1)) for i in range(n)]
                r[l] -= sum(r) + n - 2
                v = [r[0], 0]
                for j in range(1, n - 2):
                    v.append(v[-2] + r[j] + 1)
                v.append(-r[-1])
                u = [0] + [-a for a in r[1:-1]] + [0]
                u[-2] -= v[-2]
                z = [
                    tuple(u[i] * x + 2 * v[i] * y for x, y in zip(e[i], E[(i + 1) % 4]))
                    for i in range(n)
                ]
                outside += int(any(norm(p) > 245 * s * s for p in z))
                for i in range(n):
                    assert dot(g[i], z[i]) == 2 * r[i]
                    assert norm(z[i]) <= (245 if i in keep else 576) * s * s
                for j in range(1, n - 1):
                    d = tuple(
                        a - 2 * b + c for a, b, c in zip(z[j - 1], z[j], z[j + 1])
                    )
                    assert dot(d, e[j]) == -2 and norm(d) * 5 < 64 * 144 * s * s
                count += 1
    print(
        "rotating stress cases and failures of stronger all-index claim",
        count,
        outside,
        flush=True,
    )


def intervals():
    count = 0
    for n in range(2, 9):
        for seq in ordered(n):
            j = min(v - u for u, v in seq)

            def test(a, b, branch):
                if branch and (a + b) % 3:
                    return None, "split"
                return any(a <= u and v <= b for u, v in seq), "test"

            (l, w), neg, ok = refine(n, 0, n, test)
            assert w == j and ok and test(l, l + w, False)[0]
            count += 1
    print("interval antichains", count, flush=True)


def tables():
    R = {(r["group"], r["method"]): r for r in table("o/window")}
    for (group, method), z in R.items():
        assert int(z["proved"]) == int(z["n"]) and not int(z["unknown"])
        assert int(z["checked"]) == sum(
            int(z[x])
            for x in (
                "path",
                "shift",
                "analytic",
                "triple",
                "line",
                "drift",
                "split",
                "cones",
            )
        )
        assert int(z["median_ns"]) == median(int(z["ns" + str(j)]) for j in (1, 2, 3))
        for field in ("width", "shorter", "n"):
            assert z[field] == R[group, "N2"][field]
        if group == "all":
            assert z["width"] == "4394" and z["n"] == "1141"
            for f in z:
                if f not in ("group", "method", "median_ns"):
                    for names in (("short", "long"), ("08", "09", "10", "13")):
                        assert int(z[f]) == sum(int(R[g, method][f]) for g in names)
    for g, m in (("short", "N2"), ("long", "N4")):
        for f in R[g, m]:
            if f not in ("method", "ns1", "ns2", "ns3", "median_ns"):
                assert R[g, m][f] == R[g, "O2"][f]
    print("aggregate rows", len(R), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    scalar()
    tv()
    tilted()
    rotate()
    intervals()
    tables()
    subprocess.run(
        [
            sys.executable,
            "-B",
            "-S",
            str(Path(__file__).with_name("space19n_public.py")),
        ],
        check=True,
    )
    print("PASS 19O")
