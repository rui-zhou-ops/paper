"""Exact arithmetic, synthetic only. Assertions cover knots and inequalities in SPACE19E_SPAN."""

from fractions import Fraction as F
from itertools import accumulate, combinations


def dot(x, y):
    return sum(a * b for a, b in zip(x, y))


def sq(v):
    return dot(v, v)


def sub(x, y):
    return tuple(a - b for a, b in zip(x, y))


def mul(c, v):
    return tuple(c * a for a in v)


def bends(k):
    c, s = F(25599, 25601), F(320, 25601)
    B, D = F(11, 10000), F(1, 10000)
    u = [(c, (-1) ** j * s) for j in range(k - 1)]
    dirs = [mul(-1, u[0])] + [(0, (-1) ** (i - 1)) for i in range(1, k - 1)] + [u[-1]]
    assert all(sq(z) == 1 for z in dirs + u)
    assert all(sub(u[i - 1], u[i]) == mul(2 * s, dirs[i]) for i in range(1, k - 1))
    for m in range(k):
        q = []
        p = [None]
        for j in range(k - 1):
            q.append(
                -B - j * (D + 2 * s * B)
                if j < m
                else B + (k - 2 - j) * (D + 2 * s * B) + D
            )
            p.append(q[-1] - D)
        d = (
            [mul(q[0], u[0])]
            + [
                ((p[i] + q[i]) / (2 * c), (-1) ** (i - 1) * (p[i] - q[i]) / (2 * s))
                for i in range(1, k - 1)
            ]
            + [mul(p[-1], u[-1])]
        )
        for i, v in enumerate(d):
            assert sq(v) < F(14, 100) ** 2
            if i != m:
                assert dot(v, dirs[i]) == B
                assert sq(sub(v, dirs[i])) < F(999, 1000) ** 2
        for i, r in enumerate(u):
            step = sub(d[i + 1], d[i])
            assert dot(step, r) == -D and sq(step) < F(142, 1000) ** 2
        assert F(142, 1000) ** 2 < 6 * D * 64 and 6 * s + 2 * F(142, 1000) / 64 < F(
            8, 100
        )


def dense(m):
    h = F(1, 2 * m)
    n = 6 * m + 1
    t = [(i - 3 * m) * h for i in range(n)]
    x = [-4 * v * abs(v) for v in t]
    K = [0, 2 * m, 4 * m, 6 * m]
    sig = [1, -1, 1, -1]
    g = [0] * n
    for i, w in zip(K, [1, -3, 3, -1]):
        g[i] = w
    b = list(accumulate(accumulate(g)))[:-2]
    got = [0] * n
    for i, v in enumerate(b):
        got[i] += v
        got[i + 1] -= 2 * v
        got[i + 2] += v
    assert got == g
    assert dot(g, x) == 8 * h * h * sum(map(abs, b))
    ref = x[:]
    for i, w in zip(K, sig):
        ref[i] += F(w, 10)
    assert dot(g, ref) - dot(g, x) == F(8, 10)

    def feasible(z):
        v = [(b - a) / h for a, b in zip(z, z[1:])]
        return max(map(abs, v)) <= 30 and all(
            abs(a - b) <= 8 * h for a, b in zip(v, v[1:])
        )

    assert feasible(x)
    for j in range(4):

        def perturb(v):
            if j == 0:
                return (4 * (1 - v) - 40 * min(0, v) ** 2) / 1000
            if j == 1:
                return 4 * (1 - v) / 1000
            if j == 2:
                return -4 * (1 + v) / 1000
            return (-4 * (1 + v) + 40 * max(0, v) ** 2) / 1000

        z = [a + perturb(v) for a, v in zip(x, t)]
        assert feasible(z) and max(
            abs(a - b) for i, (a, b) in enumerate(zip(z, ref)) if i != K[j]
        ) <= F(98, 1000)


def span(M):
    x = [3 * i - F(4, 100) * max(0, i - M) * max(0, i - M - 1) for i in range(M + 6)]
    y = x[:]
    y[0] -= F(1, 10)
    y[M] += F(1, 10)
    y[-3] -= F(1, 10)
    y[-2] += F(1, 10)
    y[-1] -= F(1, 10)
    assert all(abs(a - b) <= 3 for a, b in zip(x, x[1:]))
    assert all(abs(a - 2 * b + c) <= F(8, 100) for a, b, c in zip(x, x[1:], x[2:]))
    assert 2 * y[-2] - y[-1] - y[-3] == F(48, 100)
    good = [
        (i, j)
        for i, j in combinations(range(len(y)), 2)
        if abs(y[j] - y[i]) - 3 * (j - i) > F(198, 1000)
    ]
    assert good == [(0, M)]
    for i in range(len(y) - 3):
        a, b, c = y[i : i + 3]
        if c - a <= 6:
            assert abs(a - 2 * b + c) / 4 <= F(55, 1000)
        else:
            offsets = [v - 3 * j for j, v in enumerate((a, b, c))]
            assert max(offsets) - min(offsets) <= F(1, 10)


def signed_and_locked():
    # Uniform time step 0.1 s. External extrapolation doubles the dual mass.
    a = (1, 1)
    g = (-1, 0, 1)
    t = (0, 1, 2)
    gg = (0, -2, 2)
    assert dot(t, g) == dot(t, gg) and sum(map(abs, gg)) == 2 * sum(map(abs, g))
    y = (0, 4, 8)
    d7 = F(dot((0, -1, 1), y) - 3, 2)
    new = (dot(gg, y) - 3 * sum(a) - F(8, 100)) / 4
    assert new == d7 - F(2, 100)
    # E(S)=a, E=a+d/2. Locked endpoints force x_1<=3+eps.
    a, d, eps = F(1, 10), F(15, 10000), F(1, 10**6)
    y = (-a, 3 + a + d, 6 + a)
    x = (0, 3, 6)
    assert (y[2] - y[0] - 6) / 2 == max(abs(y[i] - x[i]) for i in (0, 2)) == a
    assert (
        (y[1] - y[0] - 3) / 2
        == max(abs(u - v - d / 2) for u, v in zip(y, x))
        == a + d / 2
    )
    assert d / 2 < F(1, 1000) < y[1] - (3 + eps) - a


def bridges():
    # Exact Euclidean steering at the worst endpoint budget. Also test the sharp
    # discrete envelope with external velocities sampled at adjacent midpoints.
    from itertools import product

    V, A, L = 30, 8, F(15, 2)
    dirs = [(1, 0), (-1, 0), (F(3, 5), F(4, 5)), (0, -1)]
    count = 0
    for h in ([F(16)], [F(1, 10)] * 160, [F(v, 10) for v in (3, 23, 7, 36, 2, 49, 40)]):
        T = sum(h)
        assert T == 16
        mids = [v - u / 2 for v, u in zip(accumulate(h), h)]
        for e in (F(0), F(1, 20)):
            a = [max(0, 1 - (t + e) / L) for t in mids]
            b = [max(0, 1 - (T + e - t) / L) for t in mids]
            P, Q = dot(a, h), dot(b, h)
            R = V * (T - 2 * (P + Q))
            assert R >= 30 and P <= L / 2 and Q <= L / 2
            top = [min(V, -V + A * (t + e), -V + A * (T + e - t)) for t in mids]
            assert dot(top, h) == R
            if len(h) == 160 and not e:
                assert R == 30
            for l, r, d in product(dirs, repeat=3):
                u, w, z = mul(V, l), mul(V, r), mul(R, d)
                c = mul(1 / (T - P - Q), sub(sub(z, mul(P, u)), mul(Q, w)))
                assert sq(c) <= V**2
                speeds = [
                    tuple(f * x + g * y + (1 - f - g) * s for x, y, s in zip(u, w, c))
                    for f, g in zip(a, b)
                ]
                assert all(sq(v) <= V**2 for v in speeds)
                assert tuple(dot(h, k) for k in zip(*speeds)) == z
                vel = [u, *speeds, w]
                t = [-e, *mids, T + e]
                assert all(
                    sq(sub(x, y)) <= (A * (s - t0)) ** 2
                    for x, y, s, t0 in zip(vel, vel[1:], t, t[1:])
                )
                count += 1
    assert count == 384


def check():
    if not __debug__:
        raise ValueError("Enable assertions")
    signed_and_locked()
    bridges()
    for k in range(2, 7):
        bends(k)
    for m in [1, 2, 3, 5, 10, 20, 50, 100, 200, 500]:
        dense(m)
    for M in [3, 4, 7, 20, 50, 100, 200]:
        span(M)
    print(
        "Signed dual, lock, 384 bridges, 20 deleted knots, 10 refinements, 7 span separations OK"
    )


if __name__ == "__main__":
    check()
