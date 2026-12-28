"""Post-lock only. Single-cap counterfactuals and shortest contiguous support."""

from functools import lru_cache
from space19d_algo import np, norm, stencils, IntegerProof, US, attempt
from space16_data import sp, cb
from space18_refine import solve as nano


def single(y, h, mode):
    assert mode in ("speed", "turn")
    n = len(y)
    P = IntegerProof(y, h, mode)
    if P.upper(y) is not None:
        d = P.radius(max(P.upper(y)))
        if d <= 1:
            return 0, d
    B, r = stencils(np.array(h) / US, 30, 8)
    J = slice(0, n - 1) if mode == "speed" else slice(n - 1, None)
    B = B[J]
    r = r[J]
    if len(r) == 0:
        return 0, 0
    x, w = fit(y, B, r, J, tuple(range(n)))
    mu = x.mean(0)
    f = max(1.0, (norm(B @ x) / r).max())
    lo = P.lower(P.rows(w), tuple(range(n)))
    for slack in [3e-9, 1e-8, 1e-7, 1e-6, 1e-5]:
        q = mu + (x - mu) / (f * (1 + slack)) + y[0]
        d2 = P.upper(q)
        if d2 is not None:
            hi = P.radius(max(d2))
            assert 0 <= lo <= hi
            return lo, hi
    return lo, 10**15


def fit(y, B, r, J, S):
    n = len(y)
    m = len(S)
    M = sp.vstack([sp.eye(n, format="csr")[list(S)], B])
    K = sp.kron(-M, sp.eye(2), format="coo")
    mat = sp.csc_matrix(
        (
            np.r_[-np.ones(m), K.data],
            (
                np.r_[np.arange(m) * 3, K.row // 2 * 3 + 1 + K.row % 2],
                np.r_[np.full(m, 2 * n), K.col],
            ),
        ),
        shape=(3 * (m + len(r)), 2 * n + 1),
    )
    rhs = np.column_stack(
        [np.r_[np.zeros(m), r], np.vstack([y[0] - y[list(S)], np.zeros((len(r), 2))])]
    ).ravel()
    opt = cb.DefaultSettings()
    opt.verbose = False
    opt.max_threads = 1
    opt.tol_feas = opt.tol_gap_abs = opt.tol_gap_rel = 1e-10
    res = cb.DefaultSolver(
        sp.csc_matrix((2 * n + 1, 2 * n + 1)),
        np.r_[np.zeros(2 * n), 1.0],
        mat,
        rhs,
        [cb.SecondOrderConeT(3)] * (m + len(r)),
        opt,
    ).solve()
    x = np.array(res.x[:-1]).reshape(n, 2)
    w = np.zeros((2 * n - 3, 2))
    w[J] = np.array(res.z).reshape(-1, 3)[m:, 1:]
    return x, w


def compare(lo, hi, t=1000):
    assert lo <= hi
    return 1 if lo >= t else 0 if hi < t else -1


class Ambiguous(Exception):
    pass


def shortest(y, h, L, U):
    n = len(y)

    @lru_cache(None)
    def fine(i, j):
        return nano(y[i:j], h[i : j - 1], ())

    @lru_cache(None)
    def ok(i, j):
        # Nonempty [i,j). Constant-velocity extension preserves feasibility.
        if i == 0 and j == n:
            return True
        if i == j:
            return U < 1000
        K = h[i : j - 1]
        Z = attempt(
            IntegerProof(y[i:j], K),
            y[i:j],
            tuple(range(j - i)),
            dict(full=0, sub=0, attempt=0, bad=0),
        )
        if Z:
            l, u = Z[:2]
            if U - l < 1000:
                return True
            if L - u >= 1000:
                return False
        ll, uu = fine(0, n)
        l, u = fine(i, j)
        if uu - l < 10**6:
            return True
        if ll - u >= 10**6:
            return False
        raise Ambiguous()

    def first(a, b, fn):
        # b is known good; values below a are known bad.
        while a < b:
            m = (a + b) // 2
            if fn(m):
                b = m
            else:
                a = m + 1
        return a

    if U < 1000:
        return 0, 0, 0, 0
    if L < 1000:
        l, u = fine(0, n)
        if u < 10**6:
            return 0, 0, 0, 0
        if l < 10**6:
            return -1, -1, 0, 1
    try:
        right = first(1, n, lambda j: ok(0, j))
        left = n - first(1, n, lambda k: ok(n - k, n))
        lower = max(1, right - left)
        best = min(n - left, right)
        for i in range(left, -1, -1):
            a = max(i + 1, right)
            if a - i >= best:
                break
            b = min(n, i + best - 1)
            if ok(i, b):
                j = first(a, b, lambda j: ok(i, j))
                best = min(best, j - i)
        assert 1 <= lower <= best <= n
        return best, lower, ok.cache_info().misses, fine.cache_info().misses
    except Ambiguous:
        return -1, -1, ok.cache_info().misses, fine.cache_info().misses


def detail(y, h, z, lo, hi, k):
    # E3 upper from the recorded signed lower bound on the gap.
    zlo, zhi = int(z.lo), int(z.hi)
    tlo = max(0, zhi - int(z.opt3_hi))
    thi = min(hi, zlo - int(z.opt3_lo)) if z.opt3_lo > 0 else hi
    assert 0 <= tlo <= thi
    d = {}
    for mode in ("speed", "turn"):
        a, b = single(y, h, mode)
        b = min(b, hi)
        assert a <= b
        d[mode + "_alone"] = compare(a - thi, b - tlo)
        d[mode + "_loss"] = compare(lo - b, hi - a)
        d[mode + "_width"] = b - a
        d[mode + "_lo"] = a
        d[mode + "_hi"] = b
    width, outer, calls, nanoCalls = shortest(y, h, lo, hi)
    assert width < 0 or width >= k
    d.update(window=width, outer=outer, checks=calls, fine=nanoCalls)
    return d
