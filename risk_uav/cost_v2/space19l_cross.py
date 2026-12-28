"""Independent Green-kernel audit of endpoint certificates, including every gain."""

from fractions import Fraction as Q
from itertools import accumulate
from math import isqrt
import json, hashlib


def kernel(t, g, a, b):
    D = t[b] - t[a]
    u = {}
    for j in range(a + 1, b):
        u[j] = tuple(
            -sum(
                (t[min(i, j)] - t[a]) * (t[b] - t[max(i, j)]) * g[i][q]
                for i in range(a + 1, b)
            )
            / D
            for q in [0, 1]
        )
    z = [[Q(0), Q(0)] for i in t]
    for j, p in u.items():
        for i, d in [(j - 1, t[j] - t[j - 1]), (j + 1, t[j + 1] - t[j])]:
            for q in [0, 1]:
                z[i][q] += p[q] / d
                z[j][q] -= p[q] / d
    assert all(tuple(z[i]) == tuple(g[i]) for i in range(a + 1, b))
    return u, z


def high(p):
    scale = 10**40
    v = sum(x * x for x in p) * scale**2
    return Q(isqrt(v.numerator // v.denominator) + 1, scale) if v else Q(0)


def verify(y, h, c, r):
    l = c["S"][0]
    w = c["S"][-1] - l + 1
    t = list(accumulate([Q(v, 10**6) for v in h[l : l + w - 1]], initial=Q(0)))
    T = 10**36
    Z = c["Z"]
    E = Q(isqrt((Z[2 * w] + c["radius"]) * T) + 1, T)
    Y = [tuple(Q(x) for x in p) for p in y[l : l + w]]
    g = [(0, 0)] * w
    for i in c["S"]:
        j = i - l
        m = c["act"].index(j) + 2 * w + 1
        g[j] = tuple(
            Q(Z[m], T) * (Y[j][q] - Y[0][q] - Q(Z[2 * j + q], T)) for q in [0, 1]
        )
    best = 0
    for a in range(w - r + 1):
        v, z = kernel(t, g, a, a + r - 1)
        cost = sum(4 * (t[j + 1] - t[j - 1]) * high(p) for j, p in v.items())
        m = sum(high(p) for p in z)
        if m:
            gain = sum(x * d for p, f in zip(Y, z) for x, d in zip(p, f)) - cost
            best = max(best, gain / m)
    gap = 1000 * (E - best)
    assert 0 <= gap < 1
    return gap


def main(root, src, out):
    from space19l_dev import feed
    from space19l_report import save, read
    from statistics import median

    X = json.loads((src / "extra.json").read_bytes())
    R, _ = read(root, src)
    records = []
    for x, (p, site, y, h, c) in zip(R, feed(root), strict=True):
        assert p == x["path"]
        w = x["w"]
        r = X[str(p)]
        cl = x["Cclip"][0]
        assert x["W"] <= r <= w
        if 0 < r < w:
            gap = verify(y, h, c, r)
            records.append((site, r, cl, w, x["W"], gap, x["k"] > 3))
    tab = []
    for s in ("all", "08", "09", "10", "13", "hard"):
        rows = [z for z in records if s == "all" or s == z[0] or s == "hard" and z[-1]]
        v = [z[5] for z in rows]
        tab.append(
            dict(
                group=s,
                x_checked=len(v),
                median_bound_mm=round(float(median(v)), 12),
                max_bound_mm=round(float(max(v)), 12),
                new=sum(z[2] == z[3] for z in rows),
                improved=sum(z[1] < z[2] for z in rows),
                shortest=sum(z[1] == z[4] for z in rows),
            )
        )
    save(out / "cross.csv", tab)
    print(hashlib.sha256((src / "extra.json").read_bytes()).hexdigest())


if __name__ == "__main__":
    from pathlib import Path
    import sys

    if not __debug__:
        raise ValueError("Enable assertions")
    main(*map(Path, sys.argv[1:]))
