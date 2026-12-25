"""Exact rational witnesses for arbitrarily large minimal planar conflicts.
No licensing requirements for inputs. These examples are not vehicle observations.
"""

from fractions import Fraction as Q
from itertools import combinations


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def scale(v, a):
    return tuple(x * a for x in v)


def sub(a, b):
    return add(a, scale(b, -1))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def sq(a):
    return dot(a, a)


def motion(x, h):
    v = [scale(sub(b, a), 1 / h) for a, b in zip(x, x[1:])]
    return all(sq(w) <= 900 for w in v) and all(
        sq(sub(a, b)) <= (8 * h) ** 2 for a, b in zip(v, v[1:])
    )


def base(r, h, p, tau=10):
    # p rational unit-circle parameter. u_j is the displacement direction in gap j.
    assert r >= 2 and isinstance(h, Q) and isinstance(p, Q) and h > 0 and 0 < p < 1
    a, b = (1 - p**2) / (1 + p**2), 2 * p / (1 + p**2)
    assert 60 * b < 8 * h
    u = [(a, b * (-1) ** j) for j in range(r)]
    x = [(Q(0), Q(0))]
    for v in u:
        x.append(add(x[-1], scale(v, 30 * h)))
    g = [scale(u[0], -1)] + [sub(u[i - 1], u[i]) for i in range(1, r)] + [u[-1]]
    w = [Q(1)] + [2 * b] * (r - 1) + [Q(1)]
    normals = [scale(v, 1 / z) for v, z in zip(g, w)]
    assert all(sq(v) == 1 for v in normals)
    D = []
    for j in range(r + 1):
        left, right = {}, {}
        if j > 0:
            right[0] = Q(-1)
            for i in range(1, j + 1):
                left[i] = right[i - 1] - 1
                if i < j:
                    right[i] = left[i] - 2 * b
        if j < r:
            left[r] = Q(1)
            for i in reversed(range(j, r)):
                right[i] = left[i + 1] + 1
                if i > j:
                    left[i] = right[i] + 2 * b
        d = [scale(u[0], right[0])]
        for i in range(1, r):
            d.append(
                (
                    (left[i] + right[i]) / (2 * a),
                    (left[i] - right[i]) / (2 * u[i - 1][1]),
                )
            )
        d.append(scale(u[-1], left[r]))
        assert all(dot(normals[i], d[i]) == 1 for i in range(r + 1) if i != j)
        assert all(dot(u[i], sub(d[i + 1], d[i])) == -1 for i in range(r))
        D.append(d)
    eta = Q(1)
    for _ in range(200):
        Y = [add(v, scale(z, tau + eta / 2)) for v, z in zip(x, normals)]
        W = [[add(v, scale(q, eta)) for v, q in zip(x, d)] for d in D]
        if all(
            motion(c, h)
            and all(sq(sub(c[i], Y[i])) < tau**2 for i in range(r + 1) if i != j)
            for j, c in enumerate(W)
        ):
            break
        eta /= 2
    else:
        raise ArithmeticError
    # For any admissible x, <g,x> <= 30*h*r. The witness violates it by a strict margin.
    assert (
        sum(dot(v, y) for v, y in zip(g, Y)) - tau * sum(w) - 30 * h * r
        == eta / 2 * sum(w)
        > 0
    )
    assert (
        motion(x, h)
        and max(sq(sub(v, y)) for v, y in zip(x, Y)) == (tau + eta / 2) ** 2
    )
    return Y, W, eta / 2


def folded(r, n, tau=10, exhaustive=False):
    h = Q(8)
    Y, W, margin = base(r, h, Q(1, 2), tau)
    f = [r - abs((i % (2 * r)) - r) for i in range(n)]
    y = [Y[i] for i in f]
    q = (n - 1) // r
    # One witness per omitted folded index handles every subset of <=r constraints.
    masks = []
    for w in W:
        v = [w[i] for i in f]
        assert motion(v, h)
        masks.append(set(i for i in range(n) if sq(sub(v[i], y[i])) <= tau**2))
    for i, L in enumerate(masks):
        assert L == {j for j, z in enumerate(f) if z != i}
    if exhaustive:
        for j in range(1, r + 1):
            for S in combinations(range(n), j):
                assert any(set(S) <= m for m in masks)
    scores = []
    for k in range(q + 1):
        ends = list(range(0, k * r + 1, r)) + [n]
        err = 0
        for a, b in zip(ends, ends[1:]):
            w = W[r - f[a]]
            v = [w[i] for i in f[a:b]]
            assert motion(v, h)
            err += sum(sq(sub(s, g)) > tau**2 for s, g in zip(v, y[a:b]))
        assert err == (q - k + 1) // 2
        scores.append(err)
    if exhaustive:
        # All full forward/backward blocks must be hit. Brute force all smaller budgets.
        for k, m in enumerate(scores):
            for gaps in combinations(range(1, n), k):
                active = [
                    set(range(i * r, i * r + r + 1))
                    for i in range(q)
                    if not any(i * r < g <= (i + 1) * r for g in gaps)
                ]
                for j in range(m):
                    assert not any(
                        all(set(z) & e for e in active)
                        for z in combinations(range(n), j)
                    )
    return scores, margin


def test():
    cases = 0
    for T in (10, 20):
        for r in (2, 3, 4, 5, 8, 12, 20):
            base(r, Q(1, 10), Q(1, 240), T)
            for n in (r + 1, 3 * r + 1, 5 * r + r // 2 + 1):
                folded(r, n, T, exhaustive=(n <= 13))
                cases += 1
    print("rational examples:", cases, "folded and 14 fast-sampling blocks")


if __name__ == "__main__":
    test()
