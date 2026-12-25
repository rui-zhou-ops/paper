"""Rational, fast-sampling construction. Acceleration is active, not the speed limit."""

from space15_fold import Q, add, sub, scale, dot, sq, motion
from math import isqrt
from itertools import combinations


def solve(rows):
    # RREF of an independent rational system with remaining coordinates set to 0.
    k = len(rows[0]) - 1
    used = []
    for i in range(len(rows)):
        col = next(j for j in range(k) if rows[i][j])
        x = rows[i] = [Q(v) / rows[i][col] for v in rows[i]]
        for j in range(len(rows)):
            if i != j:
                rows[j] = list(sub(rows[j], scale(x, rows[j][col])))
        used.append(col)
    a = [Q(0)] * k
    for j, w in zip(used, rows):
        a[j] = w[-1]
    return list(zip(a[::2], a[1::2]))


def check(tau=10):
    h = Q(1, 10)
    t = 8 * h * h
    a, b = Q(24, 25), Q(7, 25)
    v = [(-b, 0), (0, a), (b, 0)]
    X = [(0, 0)]
    for w in v:
        X.append(add(X[-1], scale(w, t)))
    u = [sub(w, z) for z, w in zip(v, v[1:])]
    G = [u[0], sub(u[1], scale(u[0], 2)), sub(u[0], scale(u[1], 2)), u[1]]
    assert motion(X, h) and all(sq(w) == 1 for w in u)
    assert sum(dot(g, x) for g, x in zip(G, X)) == 2 * t

    def upper(norm2):
        d = 10**18
        return Q(isqrt(int(norm2 * d * d)) + 1, d)

    B = [upper(sq(g)) for g in G]
    assert all(d * d >= sq(g) for g, d in zip(G, B))
    # Use unnormalized g so that all direction equations have rational coefficients.
    D = []
    for q in range(4):
        rows = []
        for i, w in enumerate(u):
            rows.append(
                [0] * (2 * i) + [*w, *scale(w, -2), *w] + [0] * (2 - 2 * i) + [-1]
            )
        for i, g in enumerate(G):
            if i != q:
                rows.append([0] * (2 * i) + list(g) + [0] * (6 - 2 * i) + [1])
        d = solve(rows)
        assert all(dot(g, p) == 1 for i, (g, p) in enumerate(zip(G, d)) if i != q)
        assert all(
            dot(w, add(sub(d[i], scale(d[i + 1], 2)), d[i + 2])) == -1
            for i, w in enumerate(u)
        )
        D.append(d)
    fold = [0, 1, 2, 3, 2, 1] * 2 + [0, 1, 2, 3]
    for j in range(1, 65):
        eps = Q(1, 2**j)
        Y = [add(x, scale(g, (tau + eps) / d)) for x, g, d in zip(X, G, B)]
        W = [[add(x, scale(p, 8 * eps)) for x, p in zip(X, d)] for d in D]
        if all(
            motion([w[i] for i in fold], h)
            and all(sq(sub(w[i], Y[i])) < tau * tau for i in range(4) if i != q)
            for q, w in enumerate(W)
        ):
            break
    else:
        raise ValueError("no witness")
    # The same full obstruction holds if even half the outward increment is forgiven.
    assert sum(dot(g, y) for g, y in zip(G, Y)) > 2 * t + (tau + eps / 2) * sum(B)
    masks = []
    for q, w in enumerate(W):
        m = {i for i in range(16) if sq(sub(w[fold[i]], Y[fold[i]])) <= tau * tau}
        assert m == {i for i in range(16) if fold[i] != q}
        masks.append(m)
    for S in combinations(range(16), 3):
        assert any(set(S) <= m for m in masks)
    for k, z in enumerate([3, 2, 2, 1, 1, 0]):
        ends = list(range(0, 3 * k + 1, 3)) + [16]
        count = 0
        for i, l in zip(ends, ends[1:]):
            w = W[3 - fold[i]]
            assert motion([w[m] for m in fold[i:l]], h)
            count += sum(sq(sub(w[m], Y[m])) > tau * tau for m in fold[i:l])
        assert count == z
        for cuts in combinations(range(1, 16), k):
            live = [
                set(range(i, i + 4))
                for i in range(0, 15, 3)
                if not set(cuts) & {i + 1, i + 2, i + 3}
            ]
            for b0 in range(z):
                assert all(
                    any(not set(S) & e for e in live)
                    for S in combinations(range(16), b0)
                )
    print(
        "h=0.1s, r=3, n=16, tau=",
        tau,
        "strict excess above",
        eps / 2,
        "m; all triples, folded witnesses and lower bound checked",
    )
    return eps / 2


if __name__ == "__main__":
    check()
    check(20)
