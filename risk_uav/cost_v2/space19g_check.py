"""Standard library. Public tables and independent finite and exact arithmetic checks."""

from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path
from statistics import median
from csv import DictReader
from math import isclose


def span(S):
    return max(S) - min(S) + 1 if S else 0


def norm2(x):
    return sum(a * a for a in x)


def diff(a, b):
    return tuple(x - y for x, y in zip(a, b))


def check_family(n):
    # Exact coordinates in micrometres, time step in milliseconds.
    h = [8, 8] + [1000] * (n - 3)
    t = [0]
    for v in h:
        t.append(t[-1] + v)
    x = [(30000 * s, 0) for s in t]
    y = [(-3300, 0), (x[1][0], 3300), (x[2][0], -3300)] + [
        (u + 1100, 0) for u, _ in x[3:]
    ]
    y[-1] = (x[-1][0] + 3300, 0)
    suffix = [(x[1][0] + 1170, 1400), (x[2][0] + 1150, -1400)] + [
        (u + 1100, 0) for u, _ in x[3:]
    ]
    assert max(norm2(diff(a, b)) for a, b in zip(x, y)) == 3300**2
    assert max(norm2(diff(a, b)) for a, b in zip(suffix, y[1:])) <= 2300**2
    v = [
        tuple(F(d, l) for d in diff(b, a)) for a, b, l in zip(suffix, suffix[1:], h[1:])
    ]
    assert all(norm2(s) <= 30000**2 for s in v)
    assert all(
        norm2(diff(a, b)) <= (4 * (l + r)) ** 2
        for a, b, l, r in zip(v, v[1:], h[1:], h[2:])
    )
    pairs = [
        (i, j)
        for i, j in combinations(range(n), 2)
        if norm2(diff(y[j], y[i])) > (30000 * (t[j] - t[i]) + 4600) ** 2
    ]
    assert pairs == [(0, n - 1)] and y[-1][0] - y[0][0] == 30000 * t[-1] + 6600
    assert norm2(diff(diff(y[2], y[1]), diff(y[1], y[0]))) > (4 * 2300 + 8 * 8**2) ** 2


def spectrum(n):
    N = range(n)
    sets = [frozenset(K) for j in range(n + 1) for K in combinations(N, j)]
    r = range(n + 1)
    # Monotone values initialized by all ternary weights on generators of size >=2.
    gen = [S for S in sets if len(S) >= 2]
    supports = [[j for j, X in enumerate(gen) if X <= S] for S in sets]
    ncase = 0
    for weights in product(range(3), repeat=len(gen)):
        E = max(weights)
        if E == 0:
            continue
        f = [max([0] + [weights[j] for j in idx]) for idx in supports]
        B = [[0] * (n + 1) for _ in r]
        for S, z in zip(sets, f):
            B[len(S)][span(S)] = max(B[len(S)][span(S)], z)
        for a in range(1, n + 1):
            for b in range(1, n + 1):
                B[a][b] = max(B[a][b], B[a - 1][b], B[a][b - 1])
        ranges = {(E - min(B[a][n], B[n][b]), E - B[a][b]) for a in r for b in r}
        gamma = max(v - u for u, v in ranges)
        need = 0
        for j in range(1, 2 * E + 2):
            ok = [S for S, z in zip(sets, f) if 2 * (E - z) < j]
            k = min(map(len, ok))
            w = min(map(span, ok))
            joint = any(len(S) == k and span(S) == w for S in ok)
            assert (not joint) == any(2 * u < j <= 2 * v for u, v in ranges)
            assert 2 * (E - B[k][w]) < j + 2 * gamma
            need = max(need, (2 * (E - B[k][w]) - j) // 2 + 1)
        assert gamma == need
        ncase += 1
    return ncase


def hit(n):
    N = frozenset(range(n))
    sets = [frozenset(K) for j in range(n + 1) for K in combinations(sorted(N), j)]
    gen = [S for S in sets if len(S) >= 2]
    ncase = 0
    for mask in range(1, 1 << len(gen)):
        ok = [
            S
            for S in sets
            if any((mask >> i) & 1 and T <= S for i, T in enumerate(gen))
        ]
        k = min(map(len, ok))
        W = min(map(span, ok))
        J = min(span(S) for S in ok if len(S) == k)
        bad = [D for D in sets if N - D not in ok]
        for r in range(1, n + 2):
            R = [D for D in bad if sum(i - 1 not in D for i in D) <= r]
            H = [S for S in sets if all(S & D for D in R)]
            p = min(map(len, H))
            w = min(map(span, H))
            if r == 1:
                assert w == max(1, max(min(D) for D in R) - min(max(D) for D in R) + 1)
            else:
                assert w == W
            assert min(k, r) <= p <= k
            if r >= k:
                assert k == p
            if r >= k + 1:
                assert min(span(S) for S in H if len(S) == k) == J
            ncase += 1
    return ncase


def cuts():
    from math import isqrt

    count = 0
    for m in range(1, 129):
        u = [F(0)] + [F((j + 7) ** 2, 2 * (m + 7) ** 2) for j in range(1, m + 1)]
        boundaries = u + [1 - x for x in reversed(u[:-1])]
        assert len(set(boundaries)) == 2 * m + 1 and all(
            x + y == 1 for x, y in zip(boundaries, reversed(boundaries))
        )
        assert u[1] * (m + 7) ** 2 / 2 == 16
        for x, y in zip(u[1:], u[2:]):
            assert (y - x) ** 2 * (m + 7) ** 2 / (4 * x) <= F(289, 512)
        for j in (-1, 0, 1):
            X = F(128 * (m + 7) ** 2 + j, 289)

            def ceilroot(v):
                b = isqrt(v.numerator // v.denominator)
                return b + int(b * b < v)

            n = max(1, ceilroot(F(289, 128) * X) - 7)
            assert n == (m + int(j > 0)) and n <= ceilroot(F(9, 2) * X)
            assert F(289, 256) * X / (n + 7) ** 2 <= F(1, 2)
            count += 1
    return count


def separators():
    # h=1, A=6, V=6, a=3, D=1. Check r=k constructions exactly.
    for k in range(3, 41):
        m = (k + 1) * (k - 2) + k
        lo = F(k - 3, k - 2)
        hi = F(k - 2, k - 1)
        q = (lo + 3 * hi) / 4
        assert lo <= q < hi < F(m, m + 1)
        idx = set(range(k - 2, m, k - 1))
        assert len(idx) == k
        z = k * (1 - q)
        x = [z]
        for j in range(m):
            e = 1 - q if j in idx else 0
            z -= 2 * e
            x.extend([(-1) ** j * (3 + e), (-1) ** (j + 1) * z])
        assert all(abs(x[2 * j + 1] - (-1) ** j * 4) == q for j in idx)
        assert all(abs(a - b) <= 6 for a, b in zip(x, x[1:]))
        assert all(abs(a - 2 * b + c) <= 6 for a, b, c in zip(x, x[1:], x[2:]))
    return 38


def positive():
    count = 0
    for times in [(0, 1, 2, 3, 4, 5, 6, 7), (0, 1, 3, 7, 8, 12, 16, 20)]:
        t = [F(a, 10) for a in times]
        for law in ("speed", "turn"):
            y = [30 * s + s * s if law == "speed" else 5 * s * s for s in t]
            for n in range(2, len(t) + 1):
                for S in combinations(range(len(t)), n):
                    i, j = S[0], S[-1]
                    if law == "speed":
                        e = (y[j] - y[i] - 30 * (t[j] - t[i])) / 2
                        x = [30 * s + (t[i] ** 2 + t[j] ** 2) / 2 for s in t]
                    else:
                        e = max((t[k] - t[i]) * (t[j] - t[k]) for k in S) / 2
                        x = [4 * s * s + (t[i] + t[j]) * s - t[i] * t[j] - e for s in t]
                    assert max(abs(x[k] - y[k]) for k in S) == e
                    v = [(x[k + 1] - x[k]) / (t[k + 1] - t[k]) for k in range(i, j)]
                    assert max(map(abs, v)) <= 30
                    assert all(
                        abs(b - a) <= 4 * (t[k + 2] - t[k])
                        for k, (a, b) in enumerate(zip(v, v[1:]), i)
                    )
                    count += 1
    return count


def tables():
    out = Path(__file__).parent / "results" / "space19g"

    def table(name):
        with (out / (name + ".csv")).open(encoding="utf8", newline="") as f:
            return list(DictReader(f))

    d, t, c, p, l, u = [
        table(n) for n in ["method", "timing", "compare", "proof", "layers", "pairs"]
    ]
    sizes = list(map(len, (d, t, c, p, l, u)))
    assert sizes == [406, 882, 1344, 14, 8, 5]

    def key(a):
        return a["batch"], a["group"], int(a["tol_um"]), a["method"]

    D = {key(a): a for a in d}
    assert len(D) == len(d)
    for a in d:
        z, g, tol, m = key(a)
        count = int(a["count"])
        assert count == int(a["certified"]) and int(a["size_sum"]) <= int(
            a["span_sum"]
        ) <= int(a["positions"])
        assert (
            0
            <= float(a["mean_lo"])
            <= float(a["mean_hi"])
            <= int(a["max_hi"])
            <= int(a["cert_max"])
            < tol
        )
        if tol == 1000:
            assert int(a["both"]) <= min(int(a["at_k"]), int(a["at_W"])) <= count
        else:
            assert not a["both"]
        if g == "all":
            assert count == 1141 and int(a["positions"]) == 58946
            for col in [
                "count",
                "positions",
                "certified",
                "size_sum",
                "span_sum",
                "crops",
                "skip",
                "queries",
            ] + (["both", "at_k", "at_W"] if tol == 1000 else []):
                for groups in [
                    ("08", "09", "10", "13"),
                    ("hard", "rest"),
                    ("equal", "near", "fixed", "pack"),
                ]:
                    assert sum(int(D[z, k, tol, m][col]) for k in groups) == int(a[col])
        if z == "extra":
            b = D["main", g, tol, {"G8": "G6", "G9": "G7"}.get(m, m)]
            for k in [
                "size_sum",
                "duration_s",
                "span_sum",
                "at_k",
                "both",
                "mean_lo",
                "mean_hi",
                "cert_max",
            ]:
                assert b[k] == a[k]
    for a in c:
        assert key(a) in D
        n = int(a["count"])
        for i, j in [
            ("fewer", "more"),
            ("narrower", "wider"),
            ("shorter", "longer"),
            ("loss_up", "loss_down"),
        ]:
            assert int(a[i]) + int(a[j]) <= n
        if (a["method"], a["control"]) in [
            ("G4", "D0"),
            ("G5", "A2"),
            ("G8", "G6"),
            ("G9", "G7"),
        ]:
            assert int(a["same"]) == int(a["same_U"]) == int(a["same_L"]) == n
    clocks = {(*key(a), a["control"]): a for a in t}
    assert len(clocks) == len(t)
    for a in t:
        b = clocks[*key(a)[:3], a["control"], a["control"]]
        assert median(float(a[s]) for s in ("s1", "s2", "s3")) == float(a["median_s"])
        assert sum(float(a[s]) < float(b[s]) for s in ("s1", "s2", "s3")) == int(
            a["rounds_faster"]
        )
        assert int(a["wins"]) + int(a["ties"]) <= int(a["count"])
    for m, v in {
        "G8": (3176, 4402, 1139, 1135),
        "G9": (3175, 4396, 1140, 1138),
    }.items():
        a = D["extra", "all", 1000, m]
        assert tuple(int(a[k]) for k in ["size_sum", "span_sum", "at_k", "both"]) == v
        assert clocks["extra", "all", 1000, m, "G4"]["rounds_faster"] == "3"
        assert clocks["extra", "hard", 1000, m, "G4"]["rounds_faster"] == "0"
    for a in p:
        assert (
            int(a["p1_cum_calls"])
            <= int(a["p2_cum_calls"])
            <= int(a["p3_cum_calls"])
            <= int(a["calls"])
        )
        assert (
            int(a["p1_equal"])
            <= int(a["p2_equal"])
            == int(a["p3_equal"])
            == int(a["verified"])
            == int(a["count"])
        )
        assert (
            int(a["p1_sum"]) <= int(a["p2_sum"]) == int(a["p3_sum"]) == int(a["k_sum"])
        )
        counts = [int(a[f"pm{i}um"]) for i in (1, 2, 10, 20, 100, 200, 500)]
        assert counts == sorted(counts, reverse=True) and counts[1] == int(a["count"])
    assert p[0]["group"] == "all"
    for k in ("k", "p1", "p2", "p3"):
        assert sum(int(a[k]) * int(a["count"]) for a in l) == int(p[0][k + "_sum"])
    assert sum(int(a["W_sum"]) for a in l) == 4394
    assert (
        int(u[0]["examined"]) == int(u[0]["tight"]) == 16
        and int(u[0]["pairs"]) == 94961
    )
    for k in ("examined", "pairs", "all_excluded", "tight", "extra_s"):
        assert isclose(sum(float(a[k]) for a in u[1:]), float(u[0][k]))
    return sum(sizes)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    for n in range(4, 101):
        check_family(n)
    print(
        "rational counterexamples",
        97,
        "hitting tests",
        sum(map(hit, range(2, 5))),
        flush=True,
    )
    print("profile tests", sum(map(spectrum, range(2, 5))), flush=True)
    print(
        "grid tests",
        cuts(),
        "separator tests",
        separators(),
        "positive tests",
        positive(),
        "CSV rows",
        tables(),
    )
