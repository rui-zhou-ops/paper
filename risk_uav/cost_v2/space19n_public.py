"""Portable tests, using no road coordinates or solver libraries."""

from itertools import product
from math import sin, pi
from space19n_math import root, coeff, sharp, F
from space19n_search import local, drift, T
from space19m_public import main as previous
from pathlib import Path
import csv


def table(name):
    with (
        Path(__file__).resolve().parent / "results" / ("space19" + name + ".csv")
    ).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def rational():
    count = 0
    for k in range(1, 9):
        C = coeff(k)
        assert F(2, k + 1) <= C <= F(1, (k + 1) // 2)
        if k % 2 == 0:
            assert C > F(2, k + 1)
        for w in product(range(3), repeat=k):
            if not sum(w):
                continue
            t = (0, 0) + w + (0, 0)
            for L, U in ((-5, -1), (-3, 0), (-2, 1), (-1, 3), (-1, 1), (2, 3), (0, 1)):
                v = sum(
                    abs((a - b) * L + (c - b) * U) for a, b, c in zip(t, t[1:], t[2:])
                )
                assert v >= C * abs(U - L) * sum(w)
                if w == w[::-1]:
                    assert v * ((k + 1) // 2) >= abs(U - L) * sum(w)
                count += 1
    for k in range(1, 33):
        a, b = root(k)
        assert 0 <= sharp(k, a) - coeff(k) <= F(1, 10**12)
        if k % 2 == 0:
            assert a**k * (k + 1 + a * k) <= 1 <= b**k * (k + 1 + b * k)
        else:
            assert sharp(k, a) == F(2, k + 1)
    print("exact stencil tests, sharp trajectories", count, 32)


def smooth():
    count = 0
    for k in range(1, 31):
        for m in range(1, k + 1):
            L = k + 1 - m
            z = [2 * sin(pi * s / (m + 1)) ** 2 / (m + 1) for s in range(1, m + 1)]
            t = (
                [0, 0]
                + [sum(z[max(0, j - L + 1) : j + 1]) / L for j in range(k)]
                + [0, 0]
            )
            assert abs(sum(t) - 1) < 1e-12
            for A, B in ((1 + 2j, 4 - 1j), (1 + 0j, -1 + 0j), (1j, 1j), (-1, 2j)):
                for g in (0, 1j, 1 - 2j, 0.001):
                    d = sum(
                        abs(b * g + (a - b) * A + (c - b) * B)
                        for a, b, c in zip(t, t[1:], t[2:])
                    ) - abs(g)
                    h = abs(A) + abs(B)
                    D = abs(B - A)
                    u = (
                        2 * D / L + 8 * h / (L * (m + 1))
                        if not g
                        else 2 * sin(pi / (m + 1)) ** 2 * (D**2 / abs(g) + h)
                    )
                    assert (
                        d + 1e-10 >= max(0, float(coeff(k)) * D - 2 * abs(g))
                        and d <= u + 1e-10
                    )
                    count += 1
    print("floating point convolution checks", count)


def tests():
    # Uniform triple radius .98 and uneven triple 1.46. Equality fails strict qualification.
    for p, q in ((100000, 100000), (100000, 200000)):
        H = p + q
        Y = [(0, 0), (H // 100000, 0), (0, 0)]
        h = [p, q]
        t = (Y[1][0] * T - 4 * p * q * (T // 10**12)) // 2
        assert local(Y, h, 1, t - 1, t - 1) == (True, "triple")
        assert local(Y, h, 1, t, t)[0] is not True
        e = [(u * T, v * T, 0) for u, v in Y]
        assert drift(Y, h, 1, e, Y[1][0] * T // 2)
        assert not drift(Y, h, 1, e, Y[1][0] * T // 2 - 1)
    for end in (5, 6, 7):
        Y = [(0, 0), (end, 0), (2 * end, 0)]
        E = [(x * T, 0, 0) for x, _ in Y]
        assert drift(Y, [200000] * 2, 1, E, 0) == (end <= 6)
        assert (local(Y, [200000] * 2, 1, 0, 0)[0] is False) == (end <= 6)


def results():
    W = table("n/window")
    G = table("n/mass")
    for R, keys in ((W, ["method"]), (G, ["gains"])):
        for v in R:
            if v["group"] == "all":
                others = [
                    r
                    for r in R
                    if r["group"] in ("08", "09", "10", "13")
                    and all(r[k] == v[k] for k in keys)
                ]
                assert len(others) == 4
                for k in set(v) - set(keys) - {"group", "median_ns"}:
                    assert int(v[k]) == sum(int(r[k]) for r in others)
    for z in W:
        assert z["n"] == z["proved"] and int(z["unknown"]) == 0
        assert sum(
            int(z[k])
            for k in ("path", "shift", "analytic", "drift", "line", "triple", "cones")
        ) == int(z["checked"])
        assert sorted(int(z[k]) for k in ("ns1", "ns2", "ns3"))[1] == int(
            z["median_ns"]
        )
        r = next(
            r
            for r in table("m/width")
            if r["group"] == z["group"] and r["method"] == "B1"
        )
        assert z["width"] == r["optimal"] and z["shorter"] == r["shorter"]
    for z in G:
        assert int(z["old"]) <= int(z["sharp"]) <= int(z["symmetric"]) <= int(z["n"])
    c = table("n/cross")[0]
    for key in ("triple", "line", "drift"):
        assert sum(int(x[key]) for x in W if x["group"] == "all") == int(c[key])
    assert int(c["maximum_nm_ceiling"]) < 10**6
    print("19N aggregate checks passed")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    rational()
    smooth()
    tests()
    results()
    previous()
    print("PASS 19N")
