"""Independent 19L challenge cases. Standard library, exact arithmetic except where noted."""

from fractions import Fraction as F
from itertools import product, accumulate, combinations
from random import Random
from math import pi, sin, cos, hypot, fsum
from space19j_dynamic import worst
from space19l_core import clip, score_data, ETA, length, prepare, run, METHODS, sine2
from space19l_extra import balance
from space19l_cross import kernel
from pathlib import Path
import json


def strips():
    # Maximum violation can only have selected boundary rows of like sign.
    count = words = 0
    for n in range(1, 10):
        sets = [
            s
            for k in range(1, n + 1)
            for s in combinations(range(n), k)
            if all(y > x + 1 for x, y in zip(s, s[1:]))
        ]
        for v in [F(1), F(23, 17)]:
            for a, b in product(
                [F(1, 37), v * 2 - F(1, 37), v * 2, v * 2 + F(1, 37)], repeat=2
            ):
                c = tuple(a if (i + 1) % 3 else b for i in range(n))
                win = 0
                for s in sets:
                    z = [c[i] * (1 if j % 2 == 0 else -1) for j, i in enumerate(s)]
                    ok = True
                    for sign in [-1, 1]:
                        # Unroll strict feasibility at every consecutive subinterval
                        d = [-x for x in c]
                        for j, i in enumerate(s):
                            d[i] = sign * z[j]
                        best = 0
                        for x in d:
                            best = max(best + x, 0)
                            if best >= 2 * v:
                                ok = False
                    if ok:
                        win = max(win, len(s))
                    count += 1
                assert win + 2 == worst(v, c)
                words += 1
    return words, count


def periodic():
    for blocks in range(1, 201):
        b = [0] + [(-1) ** (i // 3) for i in range(3 * blocks)] + [0]
        v = list(accumulate([2 * j for j in b[1:-1]], initial=-3))
        # units 0.4 m/s, x in 0.04 m
        x = list(accumulate(v, initial=0))
        assert max(map(abs, v)) == 3 and max(map(abs, x)) <= 4
        R = b + [0]
        L = [0] + b
        g = [L[i] + R[i + 1] - 2 * z for i, z in enumerate(b)]
        M = sum(map(abs, g))
        J = [i for i, z in enumerate(g) if z == 0]
        assert J == list(range(2, len(g) - 1, 3))
        assert all(L[i] == R[i + 1] != 0 for i in J)
        assert {j for i in J for j in (i - 1, i, i + 1)} == set(range(1, len(b) - 1))
        assert (
            sum(F((L[i] - R[i + 1]) ** 2, abs(z)) for i, z in enumerate(g) if z)
            <= 4 * M
        )
        assert 2 * sum(map(abs, b)) <= 3 * M
        assert sum(a * t for a, t in zip(x, g)) == 6 * blocks
    return blocks


def small():
    # Units mm. Four-turn contact radius 5.5. Each three-point row is tilted.
    D = F(11, 2)
    rootlo, roothi = F(223606, 100000), F(223607, 100000)
    assert rootlo**2 < 5 < roothi**2
    assert D * (1 + roothi) < 4 * (D - 1)
    assert (80 + D * (1 + rootlo)) ** 2 + 16 * D**2 / 5 > (80 + 4 * (D - 1)) ** 2
    # A row exactly at threshold cannot certify; no >= in the deque either.
    for n in range(2, 11):
        assert clip(n, lambda *args: F(0), True) is None
    assert (
        clip(
            2,
            score_data(
                [(0, 0), (5, 0)], [(0, [(0, -1), (1, 1)], (F(1), F(0)), 3)], F(1)
            ),
            True,
        )
        is None
    )


def randomized():
    rng = Random(120519)
    intervals = 0
    for n in range(3, 15):
        for _ in range(6):
            t = list(
                accumulate(
                    (F(rng.randrange(1, 41), 101) for j in range(n - 1)), initial=F(0)
                )
            )

            def vector():
                return [F(rng.randrange(-31, 32), 7) for k in (0, 1)]

            Y = [vector() for i in t]
            g = [vector() if rng.randrange(3) else (0, 0) for i in t]
            rows = []
            for l in (2, 3):
                for i in range(n - l + 1):
                    v = vector()
                    rows.append(
                        (
                            i + l - 2,
                            [(j, F(rng.randrange(-4, 5))) for j in range(i, i + l)],
                            v,
                            length(v),
                        )
                    )
            clip(n, score_data(Y, rows, F(1, 7)), True)
            for a in range(n):
                for b in range(a + 2, n):
                    u, z = kernel(t, g, a, b)
                    r = sum(map(length, z))
                    N = sum(x * y for f, p in zip(z, Y) for x, y in zip(f, p))
                    N -= sum(
                        4 * (t[j + 1] - t[j - 1]) * length(v) for j, v in u.items()
                    )
                    assert balance(t, Y, g, a, b) == (max(0, N / r) if r else 0)
                    intervals += 1
    return intervals


def numerical():
    tests = 0
    for k in [*range(1, 65), 97, 193, 513, 4096]:
        alpha = pi / (k + 1)
        C = 2 / (k + 1)
        th = [0] + [C * sin(i * alpha) ** 2 for i in range(1, k + 1)] + [0]
        low, high = sine2(1, k + 1)
        assert float(low) - 1e-15 <= sin(alpha) ** 2 <= float(high) + 1e-15
        for a, x, y in [
            (1, 3, -1),
            (0, 2, 2),
            (0.001, -0.4, 0.3),
            (2, 3, 1),
            (1, 0, 0),
        ]:
            for angle in [0, pi / 3, pi]:
                v = (y * cos(angle), y * sin(angle)) if a else (y, 0)
                d = hypot(v[0] - x, v[1])
                M = abs(x) + abs(y)
                odd = 2 * (k - 1) * cos(alpha) ** 2 / (k + 1)
                total = (
                    fsum(
                        hypot(
                            th[j] * a
                            + (th[j + 1] - th[j]) * v[0]
                            + (th[j - 1] - th[j]) * x,
                            (th[j + 1] - th[j]) * v[1],
                        )
                        for j in range(1, k + 1)
                    )
                    + M * th[1]
                )
                assert (
                    total - a
                    <= sin(alpha) ** 2 * ((odd * d * d / a if a else 0) + 2 * M) + 1e-13
                )
                tests += 1
    return tests


def main():
    assert __debug__
    print("strip grids and lists", strips())
    print("periodic families", periodic())
    small()
    print("Green checks", randomized())
    print("direction checks (floating point)", numerical())
    f = Path(__file__).parent / "results/space19i/examples.json"
    for x in json.loads(f.read_bytes()):
        d = prepare(x["y"], x["h"], x["cert"])
        for m in METHODS:
            assert 0 <= run(m, d)[0] <= len(d[1])
    print("PASS 19L synthetic tests")


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    main()
