"""Small adversarial geometries, no road input. Requires the research environment."""

from space19d_algo import METHODS, LEVELS, solve, np, IntegerProof, ceil_radius
from space19d_bench import warm, threadpool_limits
from space19d_once import once
from space19d_structure import shortest, compare, single
from space19d_single import acceleration_lower, speed_pair
from itertools import combinations
from space16_triples import bound
from space16_data import score
from random import Random
from math import isqrt


def run():
    assert warm()[1] == 90
    assert [compare(x, x) for x in (999, 1000, 1001)] == [0, 1, 1]
    h = [4100]
    y = np.array([[0.0, 0.0], [0.125, 0.0]])
    P = IntegerProof(y, h)
    assert speed_pair(y, h) == P.lower(P.rows(np.array([[1.0, 0.0]])), (0, 1)) == 1000
    assert solve("D4", y, h)["events"][1000]["size"] == 2
    assert once(y, h)["events"][1000]["size"] == 2
    rng = Random(1904)
    for _ in range(400):
        d = rng.randrange(10**76)
        b = rng.randrange(1, 10**26)
        k = ceil_radius(d, b)
        assert (k - 1) ** 2 * b * b < d * 10**12 <= k * k * b * b
    tests = 0
    windows = 0
    subsets = 0
    for y, h in [
        ([[0, 0], [1, 0], [0, 0], [0.9, 0]], [100000] * 3),
        ([[0, 0], [0, 0], [0, 0], [0, 0]], [70001, 89005, 130107]),
        ([[i, (-1) ** i] for i in range(7)], [100000] * 6),
        (
            [[0, 0], [0.3, 0], [4, 3], [1, 1], [3, 2], [4, 2]],
            [100003, 71009, 131101, 170001, 190003],
        ),
        ([[0, 0], [0, 1], [3, 6], [18, 0], [5, 3]], [80000, 93171, 160003, 99997]),
        (
            [[1, 0], [1, 2], [6, 0], [18, 2], [12, 1], [14, 0]],
            [70001, 89005, 130107, 111113, 111119],
        ),
    ]:
        y = np.array(y, dtype=float)
        N = len(y)
        full = tuple(range(N))
        L, U, _, _ = bound(y, h, full)
        W = shortest(y, h, L, U)[0]
        expected = 0 if U < 1000 else N
        for i, j in combinations(range(N + 1), 2):
            l, u, *_ = bound(y, h, tuple(range(i, j)))
            assert U - l < 1000 or L - u >= 1000
            if U - l < 1000:
                expected = min(expected, j - i)
            windows += 1
        assert W == expected
        for m in METHODS + ("D7",):
            r = once(y, h) if m == "D7" else solve(m, y, h)
            for t, e in r["events"].items():
                assert e["why"] != "unresolved" and e["U"] - e["L"] < t
                assert e["U"] >= L and e["L"] <= U
                if e["S"]:
                    assert e["L"] <= bound(y, h, e["S"])[1]
                else:
                    assert e["L"] == 0
                tests += 1
        for mode in ("speed", "turn"):
            a, b = single(y, h, mode)
            assert a <= b and a <= U
            if mode == "speed":
                assert speed_pair(y, h) <= b
        for k in range(3, N + 1):
            for S in combinations(full, k):
                if k == N or (max(S) - min(S) + 1) > k:
                    l = acceleration_lower(y, h, S)
                    assert l <= bound(y, h, S)[1]
                    if k == N:
                        assert l <= b and l >= a - 3
                    subsets += 1
        P = IntegerProof(y, h)
        for x in (y, y * 0, y * 0.01, y + 0.125):
            d = P.upper(x)
            assert (d is None) == (score(x, y, h, 30, 8, 100000000, 10**6) is None)
            if d is not None:
                assert score(x, y, h, 30, 8, P.radius(max(d)), 10**6) == ()
    print(
        "Strict boundary and 400 large square roots OK. Additional events, windows, acceleration subsets:",
        tests,
        windows,
        subsets,
    )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        run()
