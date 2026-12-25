"""Two- and three-point equality cases. All decisions over the input integers."""

from itertools import accumulate, combinations
from math import isqrt

US = 10**6


def le(q, a, b):
    """Exact test for a*sqrt(q)+b <= 0."""
    assert q > 0
    if a == 0:
        return b <= 0
    if a > 0:
        return b <= 0 and a * a * q <= b * b
    return b <= 0 or b * b <= a * a * q


def norm(x, y):
    return x * x + y * y


def coords(y):
    pairs = [[float(x).as_integer_ratio() for x in row] for row in y]
    D = max(b for row in pairs for _, b in row) * US**2
    return D, [[a * (D // b) for a, b in row] for row in pairs]


def raw(data, h, D):
    intervals = []
    for l, (x, y), (a, b) in zip(h, data, data[1:]):
        u, v = a - x, b - y
        if norm(u, v) * US**2 > (30 * l * D) ** 2:
            return False
        intervals.append((u, v))
    for (x, y), (u, v), l, r in zip(intervals, intervals[1:], h, h[1:]):
        if norm(l * u - r * x, l * v - r * y) * US**4 > (4 * l * r * (l + r) * D) ** 2:
            return False
    return True


def verify(y, h, S, complete=None):
    n = len(y)
    assert len(h) == n - 1 and all(type(d) == int and d > 0 for d in h)
    D, Y = coords(y)
    if not S:
        return ("zero", 0) if raw(Y, h, D) else ("unresolved", 0)
    assert len(S) in (2, 3) and list(S) == sorted(set(S))
    i, k = S[0], S[-1]
    t = [0] + list(accumulate(h))
    H = t[k] - t[i]
    x, z = Y[i]
    u, v = Y[k][0] - x, Y[k][1] - z
    if len(S) == 2:
        dx, dz = u, v
        W = D
        c = 30 * H * (W // US)

        def pos(s):
            return 2 * x + u, 2 * z + v, 30 * (2 * s - H) * (W // US)

    else:
        j = S[1]
        p = t[j] - t[i]
        dx, dz = (Y[j][0] - x) * H - p * u, (Y[j][1] - z) * H - p * v
        W = D * H
        c = 4 * p * (H - p) * (W // US**2)

        def pos(s):
            if s < 0:
                f = s * (H - h[i])
            elif s > H:
                f = (s - H) * (h[k - 1] - H)
            else:
                f = s * (H - s)
            return (
                2 * (x * H + s * u) + dx,
                2 * (z * H + s * v) + dz,
                8 * f * (W // US**2) - c,
            )

    q = norm(dx, dz)
    if q <= c * c:
        return ("zero", 0) if raw(Y, h, D) else ("unresolved", 0)
    nm = (isqrt(q * 10**18) - c * 10**9) // (2 * W)
    # Positions below are 2*W*x as a + b*d/sqrt(q).
    xx = [pos(s - t[i]) for s in t]
    if len(S) == 3:
        for a in (i, k - 1):
            l, r = xx[a], xx[a + 1]
            f, g, b = [b - a for a, b in zip(l, r)]
            if not le(
                q,
                norm(f, g) + b * b - (60 * h[a] * (W // US)) ** 2,
                2 * b * (f * dx + g * dz),
            ):
                return "speed", nm
    for a in [*range(i, k + 1), *range(i), *range(k + 1, n)]:
        l, r, b = xx[a]
        f, g = l - 2 * Y[a][0] * (W // D), r - 2 * Y[a][1] * (W // D)
        A = norm(f, g) + b * b - q - c * c
        B = 2 * b * (f * dx + g * dz) + 2 * c * q
        if a in S:
            assert le(q, A, B) and le(q, -A, -B)
        if not le(q, A, B):
            if i < a < k:
                return "inside", nm
            if complete is None:
                return "outside", nm
            return complete(y, h, nm, i, k, xx, W, D, Y, c, dx, dz), nm
    return ("pair" if len(S) == 2 else "triple"), nm


def allbounds(y, h):
    D, Y = coords(y)
    t = [0] + list(accumulate(h))
    G = D // US**2
    n = len(y)
    for i, k in combinations(range(n), 2):
        x, z = Y[i]
        u, v = Y[k][0] - x, Y[k][1] - z
        H = t[k] - t[i]
        yield (i, k), norm(u, v), 30 * H * G * US, D
        for j in range(i + 1, k):
            p = t[j] - t[i]
            a, b = Y[j]
            yield (i, j, k), norm((a - x) * H - p * u, (b - z) * H - p * v), 4 * p * (
                H - p
            ) * H * G, D * H


def no_larger(a, b):
    # (sqrt(q)-c)/W <= (sqrt(Q)-C)/w
    q, c, W = a
    Q, C, w = b
    d = c * w - C * W
    # w sqrt(q) <= W sqrt(Q) + d
    if d < 0 and W * W * Q < d * d:
        return False
    if not Q:
        return q * w * w <= d * d
    return le(Q, -2 * d * W, q * w * w - W * W * Q - d * d)


def maximum(y, h, S):
    # Seed with the proposal, still check every candidate with exact integers.
    best = next((v for s, *v in allbounds(y, h) if s == S), [0, 0, 1])
    if best[0] <= best[1] ** 2:
        best = [0, 0, 1]
        S = ()
    for key, *b in allbounds(y, h):
        if not no_larger(b, best):
            S, best = key, b
    q, c, W = best
    return S, (isqrt(q * 10**18) - c * 10**9) // (2 * W)


def test():
    # Rational radii (including negative candidates), ties, and irrational radii.
    from fractions import Fraction
    from itertools import product

    values = [(i * i, j, k) for i, j, k in product(range(6), range(5), range(1, 4))]
    for a, b in product(values, repeat=2):
        u, v, w = a
        x, y, z = b
        assert no_larger(a, b) == (
            Fraction(isqrt(u) - v, w) <= Fraction(isqrt(x) - y, z)
        )
    for q in (2, 3, 5, 7, 10, 11, 19):
        for den in (3, 17, 10**7):
            low = isqrt(q * den**2)
            z = q, 0, 1
            assert not no_larger(z, (low**2, 0, den))
            assert no_larger(z, ((low + 1) ** 2, 0, den))
            assert no_larger(z, (q * den**2, 0, den)) and no_larger(
                (q * den**2, 0, den), z
            )
    assert maximum([[0, 0], [1, 0], [0, 0]], [100000] * 2, (0, 1)) == (
        (0, 1, 2),
        480000000,
    )
    assert maximum([[0, 0], [4, 0]], [100000], ()) == ((0, 1), 500000000)
    assert maximum([[0, 0], [1, 0], [2, 0]], [100000] * 2, ()) == ((), 0)
    assert verify([[0, 0], [4, 0]], [100000], (0, 1)) == ("pair", 500000000)
    assert verify([[0, 0], [1, 0], [0, 0]], [100000] * 2, (0, 1, 2)) == (
        "triple",
        480000000,
    )
    assert verify([[0, 0], [3, 1], [6, 0]], [100000] * 2, (0, 1, 2))[0] == "speed"
    assert verify([[0, 0], [0, 6], [8, 0]], [100000] * 2, (0, 2))[0] == "inside"
    assert (
        verify([[0, 0], [1, 0], [0, 0], [6, 2]], [100000] * 3, (0, 1, 2))[0]
        == "outside"
    )
    assert verify([[0, 0], [0, 0], [0, 0]], [100000] * 2, ())[0] == "zero"
    assert le(2, 2, -3) and not le(2, 3, -4) and not le(2, -2, 3) and le(2, -3, 4)
    print("forced paths, squared signs and speed limits checked")


if __name__ == "__main__":
    test()
