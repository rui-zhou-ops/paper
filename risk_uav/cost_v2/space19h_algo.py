"""19H global certificates. Coordinates and original grid only. Radii in nm in receipts."""

from functools import lru_cache
from math import isqrt
from space19g_algo import (
    IntegerProof,
    first,
    fitted,
    local,
    closed,
    now,
    width,
    key,
    accumulate,
    sq,
    US,
    np,
)
from space19f_global import pack, enumerate_pass, window, Unclear, nano
from space19g_extra import solve as control
from itertools import combinations

METHODS = ("G4", "H1", "G8", "H2", "G9", "H3")
STEPS = ("seed", "boundary", "essential", "pack", "search", "window")


def initial(tag, P, y, h, N, t, diag):
    z = fitted(P, y, N)
    if z is None:
        diag["fallback"] = 1
        q = control("G4", y, h)
        return N, q["L"], q["L"], q["U"]
    lo, _, U, rows = z
    if U < t:
        return (), 0, lo, U
    tt = np.array(list(accumulate(h, initial=0)), dtype=float) / US
    K = tuple(int(i) for i in first(y, tt, 2 * (U - t + 1) / US - 1e-12) if i >= 0)
    if K:
        l = closed(P, K)
        if U - l < t:
            return K, l, lo, U
    order = sorted(N, key=lambda i: (-sq(rows[2][i]), i)) if rows else N
    if tag == "H3" and rows:
        # Smallest nested prefix certified by the current dual alone, then deletion.
        S, L = N, lo
        for k in range(2, len(N)):
            K = tuple(sorted(order[:k]))
            l = P.lower(rows, K)
            if U - l < t:
                S, L = K, l
                break
        if len(S) <= 10:
            for i in reversed(order[: len(S)]):
                if len(S) <= 2:
                    break
                K = tuple(j for j in S if j != i)
                l = P.lower(rows, K)
                diag["cuts"] += 1
                if U - l < t:
                    S, L = K, l
            return S, L, lo, U
        diag["fallback"] = 1
    for k in range(2, len(N)):
        K = tuple(sorted(order[:k]))
        l = P.lower(rows, K)
        if U - l < t:
            return K, l, lo, U
        z = local(y, h, K)
        diag["init_cones"] += 1
        if z and U - z[0] < t:
            return K, z[0], lo, U
    return N, lo, lo, U


def bounded(n, k, L, R, w, ok):
    # Find one ordered witness; no loss of feasible tuples when trimming by span.
    p = len(L)

    def split(box):
        a = []
        b = []
        for u, v in box:
            a.append(max(u, a[-1] + 1 if a else 0))
        for u, v in reversed(box):
            b.append(min(v, b[-1] - 1 if b else n - 1))
        b.reverse()
        a[0] = max(a[0], a[-1] - w + 1)
        b[-1] = min(b[-1], b[0] + w - 1)
        for i in range(1, k):
            a[i] = max(a[i], a[i - 1] + 1)
        for i in range(k - 2, -1, -1):
            b[i] = min(b[i], b[i + 1] - 1)
        if any(u > v for u, v in zip(a, b)):
            return None
        c = list(zip(a, b))
        cover = tuple(sorted({j for u, v in c for j in range(u, v + 1)}))
        if not ok(cover):
            return None
        d, i = max((v - u, i) for i, (u, v) in enumerate(c))
        if d == 0:
            assert width(a) <= w and len(cover) == k
            return cover
        m = (a[i] + b[i]) // 2
        for item in ((a[i], m), (m + 1, b[i])):
            sol = split(c[:i] + [item] + c[i + 1 :])
            if sol is not None:
                return sol
        return None

    return split(
        [
            (L[i + p - k] if i >= k - p else 0, R[i] if i < p else n - 1)
            for i in range(k)
        ]
    )


def search(tag, N, S, ok, nopairs, step):
    n = len(N)
    if ok(()):
        return (), 0, "empty", [()] if tag == "H1" else []
    if not S:
        raise Unclear
    a, b = S[0], S[-1]
    lb = 2
    if tag != "H1":
        if len(S) > 2 and nopairs():
            lb = 3
        if len(S) == lb:
            if width(S) == lb:
                return S, lb, "consecutive", []
            if not ok(N[:b]) and not ok(N[a + 1 :]):
                return S, width(S), "ends", []
    step("essential")
    M = {i for i in S if not ok(N[:i] + N[i + 1 :])}
    if tag != "H1" and len(M) == len(S):
        return S, width(S), "mandatory", []
    step("pack")
    L, R = pack(n, S, M, ok)
    lb = max(lb, len(L))
    floor = max(lb, L[-1] - R[0] + 1)
    step("search")
    if tag == "H1":
        for k in range(lb, len(S) + 1):
            opts = list(enumerate_pass(n, k, L, R, ok))
            if opts:
                break
        assert opts
        best = min(opts, key=key)
    else:
        opts = []
        best = S
        for k in range(lb, len(S)):
            sol = bounded(n, k, L, R, n, ok)
            if sol is not None:
                best = sol
                break
        low = max(len(best), floor)
        while low < width(best):
            mid = (low + width(best)) // 2
            sol = bounded(n, len(best), L, R, mid, ok)
            if sol is None:
                low = mid + 1
            else:
                best = sol
    step("window")
    W = window(n, len(best), L, R, width(best), ok)
    return best, W, "ordered", opts


def solve(tag, y, h, t=1000, *, lazy=None):
    if tag.startswith("G"):
        assert t == 1000
        e = control(tag, y, h)
        return dict(
            S=e["S"],
            L=e["L"] * 1000,
            U=e["U"] * 1000,
            ns=e["ns"],
            route=e["why"],
            complete=0,
            W=-1,
        )
    assert tag in METHODS and len(y) == len(h) + 1
    start = now()
    P = IntegerProof(y, h)
    N = tuple(range(len(y)))
    z = dict(
        calls=0,
        cones=0,
        fine=0,
        pairs=0,
        init_cones=0,
        cuts=0,
        fallback=0,
        complete=0,
        W=-1,
        route="unclear",
        sols=[],
    )
    S, l, lo, U = initial(tag, P, y, h, N, t, z)
    T = list(accumulate(h, initial=0))
    target = t * 1000
    lo, U = 1000 * max(lo, l), 1000 * U
    good = {S: 1000 * l, N: lo}
    if S == N:
        good[N] = lo
    z["init_size"] = len(S)
    z["init_width"] = width(S)
    stamp = start
    phase = "seed"
    prev = 0

    def step(name):
        nonlocal stamp, phase, prev
        end = now()
        z[phase + "_ns"] = end - stamp
        z[phase + "_queries"] = z["calls"] - prev
        prev = z["calls"]
        stamp = end
        phase = name

    def nopairs():
        if lo < target or (lazy is not None and len(S) > 3):
            return False

        def check(i, j, margin):
            z["pairs"] += 1
            v = sq(tuple(a - b for a, b in zip(P.y[i], P.y[j])))
            return v * 10**18 <= ((30000 * (T[j] - T[i]) + 2 * margin) * P.D) ** 2

        if all(check(i, i + 1, 0) for i in N[:-1]):
            return True
        return all(check(i, j, lo - target) for i, j in combinations(N, 2))

    @lru_cache(None)
    def precise():
        return nano(y, h, ())

    @lru_cache(None)
    def ok(K):
        nonlocal lo, U
        if K in good and U - good[K] < target:
            return True
        if z["calls"] >= 20000:
            raise Unclear
        z["calls"] += 1
        if len(K) < 2:
            a = b = 0
        elif len(K) == 2:
            i, j = K
            D = P.D
            dist = isqrt(sq(tuple(x - y0 for x, y0 in zip(P.y[i], P.y[j]))) * 10**18)
            a = max(0, (dist - 30000 * (T[j] - T[i]) * D) // (2 * D))
            b = a + 1
        else:
            z["cones"] += 1
            q = local(y, h, K) if lazy is None else lazy(P, y, h, K, lo - target, z)
            a, b = (1000 * q[0], 1000 * q[1]) if q else (0, 10**18)
        if U - a >= target and lo - b < target:
            z["fine"] += 1
            x, v = precise()
            lo = max(lo, x)
            U = min(U, v)
            if len(K) >= 2:
                x, v = nano(y, h, tuple(i for i in N if i not in setK(K)))
                a, b = max(a, x), min(b, v)
        assert a <= b and a <= U and lo <= U
        lo = max(lo, a)
        if U - a < target:
            good[K] = a
            return True
        if lo - b >= target:
            return False
        raise Unclear

    @lru_cache(None)
    def setK(K):
        return set(K)

    step("boundary")
    try:
        if not ok(S):
            raise Unclear
        best, W, route, opts = search(tag, N, S, ok, nopairs, step)
        assert ok(best) and len(best) <= W <= width(best)
        z.update(complete=1, W=W, route=route, sols=opts)
    except Unclear:
        valid = [K for K, a in good.items() if U - a < target]
        best = min(valid, key=key) if valid else N
    step("finish")
    z.update(S=best, L=good[best], U=U)
    z["ns"] = now() - start
    return z
