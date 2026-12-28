"""19E. No prior results, identifiers, or thresholds inferred from data."""

from itertools import accumulate, combinations
from math import isqrt
from space19d_algo import (
    IntegerProof,
    attempt,
    sq,
    transpose,
    US,
    LEVELS,
    solve,
    now,
    simple,
    stencils,
    norm,
    np,
)
from space19d_once import once
from space16_data import sp, cb

METHODS = ("D0", "A1", "D2", "B1", "D7", "A2", "D4", "B2")


def nearest(x, y):
    return (2 * x + y) // (2 * y)


def moment(P, rows, S):
    # Interpolate the cumulative first moment between retained nodes.
    # For outside masses extrapolate to the first/last two retained nodes.
    a, b, g = rows
    t = list(accumulate(P.h, initial=0))
    q = [[0, 0] for _ in g]
    j = 0
    for i, z in enumerate(g):
        if i in S:
            continue
        while j + 2 < len(S) and i > S[j + 1]:
            j += 1
        l, r = S[j : j + 2]
        for d, v in enumerate(z):
            c = nearest((t[r] - t[i]) * v, t[r] - t[l])
            q[l][d] += c
            q[r][d] += v - c
            q[i][d] -= v
    corrected = [list(x) for x in b]
    for d in (0, 1):
        s = w = 0
        for i, (u, v) in enumerate(zip(P.h, P.h[1:])):
            s += q[i][d]
            w += u * s
            corrected[i][d] += nearest(w, u * v)
    # Integer rounding can leave both a moment defect and omitted atoms.
    # Use speed rows only in this joint model to remove every remaining defect.
    return P.lower((a, corrected, transpose(a, corrected, P.h)), S)


def closed(P, S):
    T = list(accumulate(P.h, initial=0))
    y = P.y
    D = P.D
    best = 0
    for i, j in combinations(S, 2):
        x, z = y[i]
        u, v = y[j]
        dist = isqrt(sq((u - x, v - z)) * US**2)
        best = max(best, (dist - 30 * (T[j] - T[i]) * D) // (2 * D))
    for i, j, k in combinations(S, 3):
        l = T[j] - T[i]
        r = T[k] - T[j]
        v = [(l + r) * mid - r * a - l * b for a, mid, b in zip(y[i], y[j], y[k])]
        d = isqrt(sq(v) * US**4)
        best = max(best, (d - 4 * l * r * (l + r) * D) // (2 * (l + r) * D * US))
    return best


def secondary(P, y, S, cap):
    # Fixed selected radii. Minimize the maximum distance at the complement.
    n = len(y)
    B, r = stencils(np.array(P.h) / US, 30, 8)
    missing = np.array(sorted(set(range(n)) - set(S)), dtype=int)
    assert len(missing)
    K = sp.kron(-sp.vstack([sp.eye(n), B]), sp.eye(2), format="coo")
    mat = sp.csc_matrix(
        (
            np.r_[-np.ones(len(missing)), K.data],
            (
                np.r_[missing * 3, K.row // 2 * 3 + 1 + K.row % 2],
                np.r_[np.full(len(missing), 2 * n), K.col],
            ),
        ),
        shape=(3 * (n + len(r)), 2 * n + 1),
    )
    radii = np.zeros(n)
    radii[list(S)] = cap / US
    rhs = np.column_stack(
        [np.r_[radii, r], np.vstack([y[0] - y, np.zeros((len(r), 2))])]
    ).ravel()
    opt = cb.DefaultSettings()
    opt.verbose = False
    opt.max_threads = 1
    opt.tol_feas = opt.tol_gap_abs = opt.tol_gap_rel = 1e-10
    z = cb.DefaultSolver(
        sp.csc_matrix((2 * n + 1, 2 * n + 1)),
        np.r_[np.zeros(2 * n), 1.0],
        mat,
        rhs,
        [cb.SecondOrderConeT(3)] * (n + len(r)),
        opt,
    ).solve()
    x = np.asarray(z.x[:-1]).reshape(n, 2)
    if not np.isfinite(x).all():
        return None
    mu = x.mean(0)
    factor = max(1.0, (norm(B @ x) / r).max())
    for slack in (0.0, 1e-10, 1e-9, 1e-8, 1e-7):
        q = mu + (x - mu) / (factor * (1 + slack)) + y[0]
        d = P.upper(q)
        if d is not None and P.radius(max(d[i] for i in S)) <= cap:
            return P.radius(max(d))
    return None


def run(tag, y, h):
    if tag == "D7":
        return once(y, h)
    if tag[0] == "D":
        return solve(tag, y, h)
    start = now()
    assert (
        tag in METHODS
        and len(y) == len(h) + 1
        and all(type(t) is int and t > 0 for t in h)
    )
    n = len(y)
    full = tuple(range(n))
    P = IntegerProof(y, h)
    stats = dict(
        attempt=0,
        bad=0,
        sub=0,
        full=0,
        ext=0,
        second=0,
        reject=0,
        cropped=0,
        span=0,
        mom=0,
        formula=0,
    )
    events = {}
    trials = []

    def record(S, L, U, why, used):
        assert 0 <= L <= U
        for t in LEVELS:
            if t not in events and U - L < t:
                events[t] = dict(
                    S=S,
                    L=L,
                    U=U,
                    why=why,
                    size=len(S),
                    used=used,
                    **stats,
                    ns=now() - start
                )

    def finish():
        end = now() - start
        for t in LEVELS:
            if t not in events:
                events[t] = dict(
                    S=(), L=-1, U=-1, why="unresolved", size=n, used=n, **stats, ns=end
                )
        events[1000]["ns"] = end
        return dict(events=events, trials=trials)

    if tag[0] == "A":
        z = attempt(P, y, full, stats)
        if z is None:
            return finish()
        lo, _, U, _, rows, _ = z
        record((), 0, U, "empty", n)
        if 1000 in events:
            return finish()
        order = sorted(full, key=lambda i: (-sq(rows[2][i]), i)) if rows else full
        for k in range(2, n + 1):
            S = tuple(sorted(order[:k]))
            L = lo if k == n else P.lower(rows, S)
            record(S, L, U, "anchor", n)
            if 1000 in events or k == n:
                break
            if tag == "A1":
                stats["mom"] += 1
                bound = moment(P, rows, S)
                L1 = max(L, bound)
                record(S, L1, U, "moment", n)
                L2 = L1
                if 1000 not in events:
                    stats["formula"] += 1
                    L2 = max(L1, closed(P, S))
                    record(S, L2, U, "formula", n)
                trials.append((k, L, L1, L2, U))
            else:
                i, j = S[0], S[-1] + 1
                Y = y[i:j]
                H = h[i : j - 1]
                stats["cropped"] += 1
                stats["span"] += j - i
                local = dict(full=0, sub=0, bad=0, attempt=0)
                a = attempt(IntegerProof(Y, H), Y, tuple(x - i for x in S), local)
                for name in ("bad", "attempt"):
                    stats[name] += local[name]
                stats["sub"] += local["full"] + local["sub"]
                if a:
                    L1 = max(L, a[0])
                    assert L1 <= a[1]
                    record(S, L1, U, "crop", n)
                    trials.append((k, L, L1, a[1], U))
            if 1000 in events:
                break
        return finish()
    S = simple(y, h) if n > 4 else full
    z = attempt(P, y, S, stats)
    best = 10**100
    if z:
        l, u, best = z[:3]
        record(S, l, best, "first", len(S))
        if 1000 in events:
            return finish()
        if tag == "B1" and len(S) < n:
            stats["second"] += 1
            sec = secondary(P, y, S, u + 1)
            trials.append((l, u, best, sec))
            if sec is not None:
                best = min(best, sec)
                record(S, l, best, "secondary", len(S))
            else:
                stats["reject"] += 1
            if 1000 in events:
                return finish()
    a = attempt(P, y, full, stats)
    if a:
        best = min(best, a[2])
        if z:
            record(S, z[0], best, "bridge", len(S))
        record(full, a[0], best, "fallback", n)
    return finish()
