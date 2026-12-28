"""Window and support proofs with feasibility proposals. Every negative needs a primal witness."""

from space19h_algo import (
    solve as hsolve,
    initial,
    search,
    Unclear,
    IntegerProof,
    isqrt,
    lru_cache,
    nano,
    width,
    now,
    US,
    sq,
    np,
    accumulate,
    combinations,
)
from space19h_extra import lazy
from space19g_algo import columns, sp, cb, key
from math import ceil, sqrt

METHODS = ("G4", "I0", "I1", "I2", "I3")


class Recording(IntegerProof):
    def upper(self, q):
        d = super().upper(q)
        if d is not None and not hasattr(self, "centre"):
            self.centre = q
            self.dist = d
        return d


def assemble(y, h, K):
    data, row, ptr, b, _ = columns(
        y, np.array(h, dtype=float) / US, np.asarray(K, dtype=np.int64)
    )
    # Fixed position radius. Drop the last, epigraph, column.
    end = ptr[-2]
    A = sp.csc_matrix((data[:end], row[:end], ptr[:-1]), shape=(len(b), 2 * len(y)))
    return A, b


def build(A, b):
    s = cb.DefaultSettings()
    s.max_threads = 1
    s.verbose = False
    s.presolve_enable = False
    s.tol_feas = s.tol_gap_abs = s.tol_gap_rel = 1e-6
    return cb.DefaultSolver(
        sp.csc_matrix((A.shape[1], A.shape[1])),
        np.zeros(A.shape[1]),
        A,
        b,
        [cb.SecondOrderConeT(3)] * (len(b) // 3),
        s,
    )


def result(solver):
    z = solver.solve()
    if str(z.status) not in ("Solved", "AlmostSolved"):
        return
    q = np.asarray(z.x).reshape(-1, 2)
    if np.isfinite(q).all():
        return q


def make_oracle(m, P, y, h, S, z):
    n = len(y)
    shared = None
    origin = y[0]
    seen = []
    prefix = None
    z.update(
        shared=0,
        local=0,
        compact=0,
        inherited=0,
        reuse=0,
        skip=0,
        direct=0,
        miss=0,
        free=0,
    )

    def suggest(K, cap):
        nonlocal shared, prefix
        if cap < 1000:
            return
        r = cap / 1e9 - 5e-8
        a, b = K[0], K[-1] + 1
        if m == "I1":
            # Reuse the entire coefficient matrix. A dropped observation is given
            # a finite extra radius. A failed proposal never certifies anything.
            if shared is None:
                A, v = assemble(y, h, tuple(range(n)))
                loose = (
                    1
                    + r
                    + np.max(np.linalg.norm(y - origin, axis=1))
                    + 30 * sum(h) / US
                )
                v[0::3] *= 1 - 1e-6
                shared = [v, None, loose]
            v, s, loose = shared
            v[: 3 * n : 3] = loose
            v[np.asarray(K) * 3] = r
            if s is None:
                shared[1] = s = build(A, v)
            else:
                s.update(b=v)
                z["reuse"] += 1
            z["shared"] += 1
            z["free"] += n
            x = result(s)
            return x + origin if x is not None else None
        if m == "I2":
            if not hasattr(P, "centre"):
                return
            if prefix is None:
                lim = (cap // 1000 * P.D * 10**4) ** 2
                hot = [i for i, d in enumerate(P.dist) if d > lim]
                if not hot:
                    return P.centre
                pad = max(2, ceil(sqrt(4 * (r + 0.001) / 8) * US / min(h)))
                i = max(0, hot[0] - pad)
                j = min(n, hot[-1] + pad + 1)
                prefix = i, j
            i, j = prefix
            lo, hi = max(0, i - 2), min(n, j + 2)
            kept = tuple(k - lo for k in K if i <= k < j)
            if not kept:
                return P.centre
            A, v = assemble(y[lo:hi], h[lo : hi - 1], kept)
            v[: 3 * len(kept) : 3] = r
            v[3 * len(kept) :: 3] *= 1 - 1e-6
            if lo < i or j < hi:
                fixed = P.centre[lo:hi] - y[lo]
                fixed[i - lo : j - lo] = 0
                v -= A @ fixed.ravel()
                A = A[:, 2 * (i - lo) : 2 * (j - lo)]
            z["local"] += 1
            z["free"] += j - i
            x = result(build(A, v))
            if x is None:
                return
            q = P.centre.copy()
            q[i:j] = x + y[lo]
            return q
        z["compact"] += 1
        z["free"] += b - a
        A, v = assemble(y[a:b], h[a : b - 1], tuple(k - a for k in K))
        v[: 3 * len(K) : 3] = r
        v[3 * len(K) :: 3] *= 1 - 1e-6
        x = result(build(A, v))
        if x is not None:
            return x + y[a]

    def query(K, cap):
        if m == "I3":
            for cover, u in seen:
                if u * 1000 <= cap and cover.issuperset(K):
                    z["skip"] += 1
                    return 0, u
        x = suggest(K, cap)
        if x is not None:
            if m == "I3" and (K[0] > 0 or K[-1] < n - 1):
                a = K[0]
                pp = IntegerProof(y[a : K[-1] + 1], h[a : K[-1]])
            else:
                pp, a = P, 0
            d = pp.upper(x)
            if d is not None:
                u = pp.radius(max(d[i - a] for i in K))
                if 1000 * u <= cap:
                    z["direct"] += 1
                    if m == "I3":
                        seen.append((set(K), u))
                    return 0, u
        z["miss"] += 1
        return lazy(P, y, h, K, cap, z)

    return query


def solve(m, y, h):
    if m == "G4":
        return hsolve("G4", y, h)
    if m == "I0":
        return hsolve("H2", y, h, lazy=lazy)
    assert m in METHODS
    tag, t = "H2", 1000
    start = now()
    P = Recording(y, h) if m == "I2" else IntegerProof(y, h)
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
    query = make_oracle(m, P, y, h, S, z)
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
        if lo < target or len(S) > 3:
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
        if (
            m == "I3"
            and K
            and len(K) >= len(S)
            and set(S).issubset(K)
            and U - good[S] < target
        ):
            good[K] = good[S]
            z["inherited"] += 1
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
            q = query(K, lo - target)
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
