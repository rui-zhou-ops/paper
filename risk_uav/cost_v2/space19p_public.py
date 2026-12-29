"""Portable rational stress tests and public aggregates. Run with python -B -S."""

from fractions import Fraction as F
from itertools import product
from pathlib import Path
from csv import DictReader
import sys, subprocess
from space19p_bounds import SCALE, UNIT, upper, lower, local_scores, classify


def dense(k, m, t, theta):
    # m consecutive acceleration constraints at their positive bounds.
    assert 2 <= m <= k and len(theta) == k
    h = F(1, k + 1)
    x = [4 * (i * h) ** 2 for i in range(m + 2)]
    x.extend(x[-1] + (x[-1] - x[-2]) for i in range(k - m))
    assert all(abs(b - a) < 30 * h for a, b in zip(x, x[1:]))
    assert [c - 2 * b + a for a, b, c in zip(x, x[1:], x[2:])] == [8 * h * h] * m + [
        0
    ] * (k - m)
    b = [F(0)] + [t + (F(1, 2) - 2 * t) * j / (m - 1) for j in range(m)] + [F(0)] * 3
    assert min(b) >= 0
    mu = F(sum((i + 1) * a for i, a in enumerate(theta)), sum(theta))
    M = (k + 1) ** 2 // 4
    u = [0, 0] + theta + [0, 0]
    total = err = d = G = F(0)
    for i in range(m + 2):
        L, C, U = b[i - 1], -2 * b[i], b[i + 1]
        g = L + C + U
        assert g >= 0 if i in (0, m + 1) else g <= 0 if i in (1, m) else g == 0
        f = [
            (L * u[s] + C * u[s + 1] + U * u[s + 2]) / sum(theta) for s in range(k + 2)
        ]
        assert sum(f) == g
        delta = sum(map(abs, f)) - abs(g)
        assert delta >= 0
        if 2 <= i < m:
            assert sum((j - mu) ** 2 * v for j, v in enumerate(f)) == L + U
            assert delta * k * k >= 2 * (L + U)
            if theta == theta[::-1]:
                assert delta * M >= 2 * (L + U)
        total += abs(g)
        d += abs(U - L)
        G += L + U
        err += delta
    assert total == 1 and d <= 2 and G == F(m, 2)
    assert err * k * k >= m - 2
    if theta == theta[::-1]:
        assert err * M >= m - 2
    if t == F(1, 4) and theta == [min(j, k + 1 - j) for j in range(1, k + 1)]:
        assert err * M == m - 1


def stress():
    n = 0
    for k in range(4, 39):
        for m in set([k, int(k**0.5)]):
            for t in (F(1, 6), F(1, 4), F(1, 3)):
                for theta in (
                    [1] * k,
                    [min(j, k + 1 - j) for j in range(1, k + 1)],
                    list(range(k)),
                    [1] + [0] * (k - 1),
                ):
                    dense(k, m, t, theta)
                    n += 1
    print("dense and shortened blocks", n, flush=True)


def compare():
    n = 0
    # Abstract scalar blocks with normalized g. Include g=0 and exact cancellation.
    for k in range(1, 6):
        for L, U in product((-3, -1, 0, 1, 3), repeat=2):
            for g in (0, 1):
                row = [L, g - L - U, U]
                E = SCALE // 4
                A = [
                    [[a * E, 0, 0] for a in r]
                    for r in (row, [0, 1 - g, 0]) + tuple([[0] * 3] * (k + 1))
                ]
                stats = local_scores(
                    A, set(range(2, k + 3)) | ({0} if not g else set()), E, E
                )
                d = abs(U - L)
                exact = F(d * d, d + k) * UNIT if g else 0
                assert stats["f_lo"] <= exact <= stats["f_hi"]
                for theta in product(range(2), repeat=k):
                    if not sum(theta):
                        continue
                    u = (0, 0) + theta + (0, 0)
                    output = [
                        sum(x * y for x, y in zip(row, u[s : s + 3]))
                        for s in range(k + 2)
                    ]
                    val = F(sum(map(abs, output)), sum(theta)) + 1 - g
                    directions = (
                        [((int(x > 0) - int(x < 0)) * UNIT, 0) for x in output]
                        + [(UNIT, 0)] * (k + 2)
                        + [(0, 0)] * ((k + 2) * (k + 1))
                    )
                    hi = upper(A, theta)
                    lo = lower(A, k, directions)
                    assert lo <= val * E <= hi <= val * E + (k + 2) * (k + 3) + 1
                    if stats["tilt"]:
                        assert 249 * val >= 250
                    if classify(lo, hi, E, E) == "accept":
                        assert 249 * val < 250
                    n += 1
    # Exactly at 1 mm is excluded. An overlapping enclosure stays open.
    e = SCALE // 500
    assert classify(2 * e, 2 * e, e, e) == "exclude"
    assert classify(2 * e - 1, 2 * e, e, e) == "open"
    assert classify(2 * e - 1, 2 * e - 1, e, e) == "accept"
    print("finite mixtures", n, flush=True)


def tables():
    folder = Path(__file__).parent / "results" / "space19p"
    with (folder / "test.csv").open(encoding="utf8") as f:
        X = {(v["group"], v["reduced"]): v for v in DictReader(f)}
    assert len(X) == 16
    keys = "denominator eligible old sharp positive tilt exclude accept open joint_excluded".split()
    for (name, flag), r in X.items():
        den, e, a, b, c, d, x, y, h, j = [int(r[t]) for t in keys]
        assert den >= e == x + y + h and 0 <= a <= b <= c <= d <= j <= e - y and x <= j
        assert F(0) <= F(r["f_median_lo"]) <= F(r["f_median_hi"])
        assert int(r["prior_pass"]) == y
        assert int(r["q25_lower_units"]) <= int(r["q25_upper_units"]) and int(
            r["q75_lower_units"]
        ) <= int(r["q75_upper_units"])
        if name == "choice":
            assert x == e
        if name == "all":
            for key in keys[1:]:
                assert int(r[key]) == sum(
                    int(X[s, flag][key]) for s in ("singleton", "choice")
                )
            for key in keys:
                assert int(r[key]) == sum(
                    int(X[s, flag][key]) for s in ("08", "09", "10", "13")
                )
            assert (den, e, a, b, c, d, x, y, h) == (
                (1141, 568, 527, 528, 544, 560, 567, 1, 0)
                if flag == "0"
                else (88, 87, 66, 67, 73, 79, 86, 1, 0)
            )
        if name == "hard":
            assert x == e == (113 if flag == "0" else 17)
    with (folder / "cost.csv").open(encoding="utf8") as f:
        (r,) = DictReader(f)
        assert r["solved"] == r["n"] == "568" and F(r["norm_gap_upper"]) < F(2, 10**9)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    stress()
    compare()
    tables()
    subprocess.run(
        [
            sys.executable,
            "-B",
            "-S",
            str(Path(__file__).with_name("space19o_public.py")),
        ],
        check=True,
    )
    print("PASS 19P")
