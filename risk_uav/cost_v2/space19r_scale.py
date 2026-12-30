"""19R-A/D. Original-grid series and exact integer DP, synthetic inputs only."""

import csv
import math
import sys
from pathlib import Path
from time import perf_counter_ns
from fractions import Fraction as F
from space19j_dynamic import step, worst


def write(out, name, rows):
    with (out / (name + ".csv")).open("x", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def dynamic():
    rows = []
    for n in (10, 20, 50, 100, 200, 500, 1000, 2000):
        grids = {
            "uniform": [100] * (n - 1),
            "periodic": [(100, 200, 8000, 100, 100)[i % 5] for i in range(n - 1)],
        }
        for trial in range(3):
            for name in list(grids)[:: 1 if trial % 2 == 0 else -1]:
                h = grids[name]
                c = [4 * (x + y) for x, y in zip(h, h[1:])]
                tic = perf_counter_ns()
                k = worst(30000, c)
                elapsed = perf_counter_ns() - tic
                if trial == 0:
                    old = off = [(-30000, 30000)]
                    states = 0
                    for d in c:
                        states += len(old)
                        old, off = step(30000, d, old, off)
                    assert k == 1 + len(old)
                    if name == "uniform":
                        assert k == (n + 3) // 2
                    rows.append(
                        dict(
                            n=n,
                            grid=name,
                            k=k,
                            iterations=states,
                            peak=len(old),
                            ns1=elapsed,
                            ns2=0,
                            ns3=0,
                        )
                    )
                else:
                    row = next(z for z in rows[-2:] if z["grid"] == name)
                    assert k == row["k"]
                    row["ns" + str(trial + 1)] = elapsed
    for row in rows:
        row["median_ns"] = sorted(row["ns" + str(i)] for i in [1, 2, 3])[1]
    return rows


def excess(t, m):
    # Constant b=1/4. Two end atoms cost zero; keep both exterior shifts.
    u = [0, 0] + t + [0, 0]
    triples = list(zip(u, u[1:], u[2:]))
    interior = sum(abs(a - 2 * b + c) for a, b, c in triples)
    edge = sum(abs(c - 2 * b) + abs(a - 2 * b) for a, b, c in triples) - 2 * sum(t)
    return ((m - 2) * interior + edge) / (4 * sum(t))


def dense():
    rows = []
    for j in range(6, 13):
        k = 2**j
        m = math.isqrt(k)
        low = F(4 * k * (k - 2), (k + 1) ** 2) * (1 - F(4, (k - 1) ** 2))
        M = (k + 1) ** 2 // 4
        tri = [F(min(i, k + 1 - i)) for i in range(1, k + 1)]
        sine = [math.sin(i * math.pi / (k + 1)) ** 2 for i in range(1, k + 1)]
        up = k * excess(tri, k)
        short = k * excess(tri, m)
        assert low <= up == F(k * (k - 1), M) and short == F(k * (m - 1), M)
        rows.append(
            dict(
                k=k,
                m=m,
                lower=float(low),
                tri=float(up),
                sine=k * excess(sine, k),
                short_tri=float(short),
                short_sine=k * excess(sine, m),
            )
        )
    return rows


def line():
    rows = []
    for j in range(2, 9):
        r = 2**j
        n = 4 * r + 1
        for tag, h in [
            ("dense", [F(1, 600 * (n - 1))] * (n - 1)),
            ("unequal", [F(i % 3 + 1, 20) for i in range(n - 1)]),
        ]:
            # x(t)=60t, motion cap 30. Excess endpoint displacement divided by two.
            E = 15 * sum(h)
            Q = 15 * max(sum(h[i : i + r - 1]) for i in range(n - r + 1))
            assert E > Q
            if tag == "dense":
                assert E == F(1, 40) and Q / E == F(r - 1, n - 1)
            rows.append(
                dict(
                    grid=tag, r=r, n=n, E_m=float(E), Q_m=float(Q), loss_m=float(E - Q)
                )
            )
    return rows


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable assertions")
    out = Path(sys.argv[1])
    write(out, "dp", dynamic())
    write(out, "dense", dense())
    write(out, "lines", line())
