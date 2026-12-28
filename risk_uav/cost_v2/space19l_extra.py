"""Post-hoc endpoint balancing and a second checker for clipped windows."""

from space19l_core import F, ETA, T, length, prepare, clip, score_data
from math import isqrt
from itertools import accumulate
from statistics import median
from time import perf_counter_ns as now


def balance(t, Y, g, a, b):
    """First moments determine the endpoint loads. Cost from velocity differences."""
    D = t[b] - t[a]
    I = [i for i in range(a + 1, b) if any(g[i])]
    if not I:
        return F(0)
    left, right = [
        tuple(-sum(g[i][k] * abs(t[i] - t[j]) for i in I) / D for k in range(2))
        for j in (b, a)
    ]
    f = {a: left, b: right, **{i: g[i] for i in I}}
    m = sum(map(length, f.values()))
    v = sum(x * y for i, z in f.items() for x, y in zip(z, Y[i]))
    # Integrate left loads twice. u_j multiplies v_j-v_{j-1}.
    s = list(left)
    u = [F(0), F(0)]
    for j in range(a + 1, b + 1):
        for k in range(2):
            u[k] += s[k] * (t[j] - t[j - 1])
            if j in f:
                s[k] += f[j][k]
        if j < b:
            v -= 4 * (t[j + 1] - t[j - 1]) * length(u)
    assert not any(u + s)
    return max(0, v / m)


def extra(h, c, case):
    if case is None:
        return 0
    E, Y, _, _, _ = case
    if E < ETA:
        return 0
    n = len(Y)
    a = c["S"][0]
    z = c["Z"]
    t = list(accumulate((F(v, 10**6) for v in h[a : a + n - 1]), initial=F(0)))
    g = [(0, 0)] * n
    for p, i in enumerate(c["act"], 2 * n + 1):
        if i < n:
            g[i] = tuple((Y[i][k] - F(z[2 * i + k], T)) * F(z[p], T) for k in range(2))
    w = n
    for r in range(3, n):
        for j in range(n - r + 1):
            q = balance(t, Y, g, j, j + r - 1)
            assert q <= E
            if E - q < ETA:
                w = min(w, r)
    return w


def direct(y, h, c, a, b):
    """Independently form unscaled constraints and higher precision bounds."""
    from space19i_cross import rows

    def upper(vec):
        den = 10**45
        sq = sum(x * x for x in vec) * den**2
        return F(1 + isqrt(sq.numerator // sq.denominator), den) if sq else F(0)

    Z = c["Z"]
    l = c["S"][0]
    n = c["S"][-1] - l + 1
    ix = dict(zip(c["act"], Z[2 * n + 1 :], strict=True))
    g = [[F(0), F(0)] for i in range(n)]
    penalty = F(0)
    for j, (coeff, cap, scale) in enumerate(rows(n, h[l : l + n - 1])):
        if not cap or j not in ix or min(coeff) < a or max(coeff) > b:
            continue
        u = [
            sum(v * Z[2 * i + k] for i, v in coeff.items()) * ix[j] * scale**2 / T**2
            for k in [0, 1]
        ]
        penalty += upper(u) * cap
        for i, v in coeff.items():
            for k in range(2):
                g[i][k] += v * u[k]
    M = sum(map(upper, g))
    N = sum(F(y[l + i, k]) * v[k] for i, v in enumerate(g) for k in (0, 1)) - penalty
    assert M > 0
    return N / M


def main(root, src, out):
    from space19l_dev import feed, json, sha256

    rb = list(feed(root))
    data = [(p, h, c, prepare(y, h, c) if c["S"] else None) for p, site, y, h, c in rb]
    times = []
    for i in range(3):
        start = now()
        X = {p: extra(h, c, case) for p, h, c, case in data}
        times.append(now() - start)
        if i == 0:
            first = X
        assert first == X
    lock = src / "extra.json"
    lock.open("x").write(json.dumps(X))
    print("sealed", sha256(lock.read_bytes()).hexdigest(), times, flush=True)
    from space19l_report import read, save
    from space19e_eval import sub

    R, _ = read(root, src)
    for x, (p, site, y, h, c), (_, _, _, case) in zip(R, rb, data, strict=True):
        assert p == x["path"]
        w = x["w"]
        C = x["Cclip"][0]
        x.update(X=X[p], combo=min(C, X[p]), inside=0, outside=0, unknown=0, gap=None)
        assert x["W"] <= x["combo"] <= w
        if 0 < C < w:
            E, Y, _, _, rows = case
            r, a = clip(w, score_data(Y, rows, E - ETA))
            assert r == C
            gap = E - direct(y, h, c, a, a + r - 1)
            assert 0 <= gap < ETA
            x["gap"] = gap / ETA
        if x["W"] < w == C:
            lo = F(isqrt((c["Z"][2 * w] - c["radius"]) * T), T)
            start = c["S"][0]
            tests = [sub(y, h, tuple(range(j, j + w - 1))) for j in [start, start + 1]]
            if case[0] - F(max(a for a, b in tests), 10**6) < ETA:
                x["inside"] = 1
            elif lo - F(max(b for a, b in tests), 10**6) >= ETA:
                x["outside"] = 1
            else:
                x["unknown"] = 1
    table = []
    for group, L in [
        ("all", R),
        ("eligible", [x for x in R if x["w"] >= 4]),
        ("hard", [x for x in R if x["k"] > 3]),
        ("finite", [x for x in R if x["finite"]]),
        ("infinite", [x for x in R if x["w"] and not x["finite"]]),
    ]:
        v = [x["gap"] for x in L if x["gap"] is not None]
        for m in ["X", "combo"]:
            table.append(
                dict(
                    group=group,
                    method=m,
                    count=len(L),
                    shorter=sum(x[m] < x["w"] for x in L),
                    at_min=sum(x[m] == x["W"] < x["w"] for x in L),
                    total=sum(x[m] for x in L),
                    additional=sum(x[m] < x["w"] == x["Cclip"][0] for x in L),
                    clip_checked=len(v),
                    clip_median_mm=round(float(median(v)), 12),
                    clip_max_mm=round(float(max(v)), 12),
                    clip_miss_inside=sum(x["inside"] for x in L),
                    clip_miss_outside=sum(x["outside"] for x in L),
                    clip_miss_unknown=sum(x["unknown"] for x in L),
                )
            )
    save(out / "extra.csv", table)
    save(
        out / "extra_time.csv",
        [
            dict(
                method="X",
                round1_ns=times[0],
                round2_ns=times[1],
                round3_ns=times[2],
                median_ns=median(times),
            )
        ],
    )


if __name__ == "__main__":
    from space19l_dev import Path, sys, threadpool_limits

    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        main(*map(Path, sys.argv[1:]))
