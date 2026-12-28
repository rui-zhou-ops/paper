"""Sharp uniform bridging, free endpoints and geometry-only span budgets."""

from space19f_bridge import F, add, scale, sub, dot, sq, valid, accumulate
from bisect import bisect_left, bisect_right
from math import isqrt


def exact(h, e, f, U, W, V=30, A=8):
    # None cap means there is no given velocity at that endpoint.
    h = tuple(map(F, h))
    e, f, V, A = map(F, (e, f, V, A))
    U = None if U is None else F(U)
    W = None if W is None else F(W)
    assert h and min(h) > 0 and min(e, f) >= 0 and min(V, A) > 0
    assert all(c is None or 0 <= c <= V for c in (U, W))
    T = sum(h)
    both = U is not None and W is not None
    H = T + e + f
    if both and A * H < U + W:
        return None
    M = min(F(V), (A * H - U - W) / 2) if both else F(V)
    m = [x - r / 2 for x, r in zip(accumulate(h), h)]

    def weight(d, u):
        if u is None or M + u == 0:
            return F(0)
        return max(F(0), 1 - A * d / (M + u))

    a = [weight(x + e, U) for x in m]
    b = [weight(T + f - x, W) for x in m]
    P, Q = dot(h, a), dot(h, b)
    C = T - P - Q
    assert C > 0
    R = C * M - P * (U or 0) - Q * (W or 0)
    assert R == sum(
        dt
        * min(
            V,
            A * (x + e) - U if U is not None else V,
            A * (T + f - x) - W if W is not None else V,
        )
        for dt, x in zip(h, m)
    )

    def path(u, w, d):
        u, w, d = (tuple(map(F, z)) for z in (u, w, d))
        assert len(u) == len(w) == len(d) > 0
        assert (U is None or sq(u) <= U**2) and (W is None or sq(w) <= W**2)
        assert R >= 0 and sq(d) <= R**2
        c = scale(1 / C, sub(sub(d, scale(P, u)), scale(Q, w)))
        v = [
            add(add(scale(l, u), scale(r, w)), scale(1 - l - r, c))
            for l, r in zip(a, b)
        ]
        assert valid(
            h,
            e,
            f,
            u if U is not None else v[0],
            w if W is not None else v[-1],
            d,
            v,
            V,
            A,
        )
        return v

    return R, path


US = 10**6


def envelope(t, h):
    # Midpoint times doubled, all times in us. Return metres times 1e12.
    mid = [a + b for a, b in zip(t, t[1:])]

    def radius(i, j, left, right, old=False):
        # A singleton side in the split audit uses a virtual endpoint at offset zero.
        a = 2 * t[i] - (h[i - 1] if left and i > 0 else 0)
        b = 2 * t[j] + (h[j] if right and j < len(h) else 0)
        if left and right and b - a < 15 * US:
            return -1
        m = bisect_right(mid, (a + b) // 2, i, j) if left and right and not old else j
        k = bisect_left(mid, a + 15 * US, i, m) if left else i
        m = m if left and right and not old else i
        z = bisect_right(mid, b - 15 * US, m, j) if right else j
        # Integral of each linear ramp equals its midpoint sum.
        x = (t[k] - t[i]) * (15 * US + a - t[k] - t[i])
        y = (t[j] - t[z]) * (15 * US - b + t[j] + t[z])
        return 30 * US * (t[j] - t[i]) - 4 * (x + y)

    return radius


def budgets(h, D, Y, k, lo, hi, blocks):
    t = list(accumulate(h, initial=0))
    n = len(t)
    if k == 0:
        return dict(old=0, new=0, graph=0, possible=0)
    q = max(0, hi - 1000)
    qlo = max(0, lo - 1000)
    R = envelope(t, h)
    possible = sum(
        R(a - 1, b + 1, True, True) >= 0
        and R(a - 1, b + 1, True, True, True) < R(a - 1, b + 1, True, True)
        for cell in blocks
        for a, b in cell
        if a > 0 and b < n - 1
    )

    def ds(i, j):
        a, b = Y[i]
        c, d = Y[j]
        return (a - c) ** 2 + (b - d) ** 2

    diam2 = max(ds(i, j) for i in range(n) for j in range(i + 1, n))
    diam = isqrt(diam2 * US**2) // D
    diam += int((diam * D) ** 2 < diam2 * US**2)
    # Compare 30 times elapsed us to each strict upper bound in micrometres.
    old = (k - 1) * (450 * US + diam + 2 * q)
    new = (
        max(0, diam - 2 * qlo)
        if k == 2
        else (k - 1) * diam + 450 * US * (k - 2) + 2 * (k - 3) * q
    )

    def bound(r):
        return min(n, (r + 30 * min(h) - 1) // (30 * min(h)))

    assert 0 < bound(new) <= bound(old)
    best = list(range(n))
    for step in range(1, k):
        cur = [n] * n
        left = step > 1
        right = step < k - 1
        extra = 2 * q if left and right else (-2 * qlo if k == 2 else 0)
        order = sorted(range(step - 1, n), key=best.__getitem__)
        for j in range(step, n - k + step + 1):
            for i in order:
                if best[i] == n:
                    break
                if i >= j:
                    continue
                cap = R(i, j, left, right) - extra * US
                if cap < 0 or (cap * D) ** 2 < ds(i, j) * US**4:
                    cur[j] = best[i]
                    break
        best = cur
    g = max(j - i + 1 for j, i in enumerate(best) if i < n)
    return dict(
        old=bound(old), new=bound(new), graph=min(g, bound(new)), possible=possible
    )


def main(root, dest, out):
    from space19f_eval import verify, paths, groups, publish, pd
    from space19f_local import intervals
    from space18_force import coords

    d, runs = verify(root, dest)
    rows = {}
    for p, site, mix, y, h in paths(root):
        S = tuple(runs[0][p, "F2"]["events"]["1000"]["S"])
        a = d.loc[p]
        rows[p] = budgets(
            h, *coords(y), int(a.k), int(a.lo), int(a.hi), intervals(S, len(y))
        )
    z = pd.DataFrame.from_dict(rows, orient="index")
    z.to_csv(dest / "private_geometry.csv", index_label="p", mode="x")
    results = []
    for g, x in groups(d):
        r = z.loc[x.index]
        results.append(
            dict(
                group=g,
                count=len(x),
                positive=(x.k > 0).sum(),
                positions=x.n.sum(),
                old=r.old.sum(),
                new=r.new.sum(),
                graph=r.graph.sum(),
                possible=r.possible.sum(),
                old_shrink=((x.k > 0) & (r.old < x.n)).sum(),
                new_shrink=((x.k > 0) & (r.new < x.n)).sum(),
                graph_shrink=((x.k > 0) & (r.graph < x.n)).sum(),
            )
        )
    publish(results, out, "geometry")


if __name__ == "__main__":
    import sys
    from pathlib import Path

    if not __debug__:
        raise ValueError("Enable assertions")
    main(*map(Path, sys.argv[1:]))
