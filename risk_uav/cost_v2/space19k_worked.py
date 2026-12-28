"""Exact rational examples and checks against the archived search.
Run with python -B -S space19k_worked.py. No solver or road data. Zero-based indices.
"""

from fractions import Fraction as F
from itertools import combinations
from space19j_order import search, key, width

if not __debug__:
    raise RuntimeError("Enable assertions")


def subsets(n):
    return [s for k in range(n + 1) for s in combinations(range(n), k)]


def test(tag, radii, eta, expected, deletion):
    N = max(radii, key=len)
    E = radii[N]
    exact = [s for s, v in radii.items() if v == E]
    minimal = [s for s in exact if len(s) == min(map(len, exact))]

    def ok(s):
        return E - radii[s] < eta

    valid = [s for s in radii if ok(s)]
    k = min(map(len, valid))
    W = min(map(width, valid))
    best = [s for s in valid if len(s) == k]
    J = min(map(width, best))
    drop = min(len(s) for s in valid if any(set(s) <= set(t) for t in minimal))
    assert (k, W, J) == (expected,) * 3 and drop == deletion
    for seed in valid:
        for mode in ("H1", "H2"):
            s, w, route, options = search(
                mode, N, seed, ok, lambda: False, lambda _: None
            )
            assert s in best and (len(s), w, width(s)) == (k, W, J)
            if mode == "H1" and seed == N:
                assert set(options) == set(best)
    print(
        tag,
        "E",
        E,
        "minimum exact",
        minimal,
        "eta",
        eta,
        "k,W,J",
        (k, W, J),
        "representative",
        min(best, key=key),
        "deletion k",
        drop,
    )
    return len(valid) * 2


def planar(m):
    # Lengths in mm. t in seconds. x-coordinates increase at 1 m/s.
    t = (0, F(1, 10), F(3, 10))
    y = [(0, 0), (100, m), (300, 0)]
    V, A = 30000, 8000
    h, g = t[1] - t[0], t[2] - t[1]
    # Distance to the time-weighted chord is bounded by A*h*g/2.
    cap = A * h * g / 2
    assert cap == 80

    def sq(p):
        return sum(v * v for v in p)

    def velocity(x, i, j):
        return tuple((b - a) / (t[j] - t[i]) for a, b in zip(x[i], x[j]))

    # All proper subsets have constant-velocity extensions.
    assert all(sq(velocity(y, i, j)) <= V * V for i, j in combinations(range(3), 2))
    # Project on second coordinate. Correcting the three points by r
    # changes the signed departure from the chord by at most 2r.
    r = (m - cap) / 2
    x = [(0, r), (100, m - r), (300, r)]
    v, w = velocity(x, 0, 1), velocity(x, 1, 2)
    assert (
        max(sq(v), sq(w)) <= V * V
        and sq([a - b for a, b in zip(v, w)]) == (A * (h + g) / 2) ** 2
    )
    assert max(sq([u - v for u, v in zip(a, b)]) for a, b in zip(x, y)) == r * r
    return {s: r if len(s) == 3 else F(0) for s in subsets(3)}


def replacement():
    # Integer lengths in units of 0.01 mm. Displacement and second-difference
    # limits are 3000 and 80 mm. These paths certify upper bounds only.
    y = (-200, 298200, 587800, 885320, 1185660)
    paths = [
        (0, 298000, 588000, 885500, 1185480),
        (-30, 298030, 588090, 885490, 1185490),
        (-30, 289800, 587630, 885490, 1185490),
        (16300, 298030, 587760, 885490, 1185490),
        (405, 298135, 587865, 885595, 1185595),
        (-200, 298200, 588600, 885320, 1174040),
        (-200, 298200, 588600, 885660, 1185660),
        (-200, 289800, 587800, 885320, 1174840),
        (-200, 289800, 587800, 885660, 1185660),
        (600, 298200, 587800, 885320, 1174840),
    ]
    for x in paths:
        d = [v - u for u, v in zip(x, x[1:])]
        assert (
            max(map(abs, d)) <= 300000
            and max(abs(v - u) for u, v in zip(d, d[1:])) <= 8000
        )
    out = {}
    for s in subsets(5):
        # Three necessary linear inequalities: first turn, final step,
        # and the sum of the second turn and final step.
        lb = [F(0)]
        if {0, 1, 2} <= set(s):
            lb.append(F(2 * y[1] - y[0] - y[2] - 8000, 4))
        if {3, 4} <= set(s):
            lb.append(F(y[4] - y[3] - 300000, 2))
        if {1, 2, 4} <= set(s):
            lb.append(F(y[4] - 2 * y[2] + y[1] - 308000, 4))
        ub = min(max((abs(x[j] - y[j]) for j in s), default=0) for x in paths)
        assert max(lb) == ub, s
        out[s] = max(lb) / 100
    assert set(out.values()) == {0, F(13, 20), F(17, 10), 2}
    return out


def tied():
    # Metres. Unit grid, V=1, A=2. The turn constraint is redundant.
    # A Lipschitz envelope gives a complete attaining path for every subset.
    y = (0, 3, 2, 5)
    out = {(): F(0)}
    for s in subsets(4)[1:]:
        r = max(F(abs(y[i] - y[j]) - abs(i - j), 2) for i in s for j in s)
        x = [max(y[i] - r - abs(i - j) for i in s) for j in range(4)]
        assert max(abs(x[i] - x[i - 1]) for i in range(1, 4)) <= 1
        assert max(abs(x[i] - y[i]) for i in s) == r
        out[s] = r
    assert sum(len(s) == 2 and v == 1 for s, v in out.items()) == 3
    return out


if __name__ == "__main__":
    calls = 0
    for m in (81, 82, 83):
        k = 0 if m == 81 else 3
        calls += test("planar-" + str(m), planar(m), F(1), k, k)
    R = replacement()
    for tol in ("0.299", "0.300", "0.301", "1", "1.350", "1.351", "2", "2.001"):
        eta = F(tol)
        k = 3 if eta <= F(3, 10) else 2 if eta <= 2 else 0
        calls += test("replacement", R, eta, k, 3 if eta <= 2 else 0)
    calls += test("ties", tied(), F(1, 2), 2, 2)
    print(
        "PASS 72 subset radii across 5 inputs, 12 tolerance cases,",
        calls,
        "search calls",
    )
