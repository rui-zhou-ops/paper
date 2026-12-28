"""B4: maximize common signed slack of all position and motion rows (metres)."""

from space19e_relax import np, cb, sp, stencils, US, threadpool_limits, Path, sys, bench


def build(P, y, S, cap, limit):
    n = len(y)
    B, r = stencils(np.array(P.h) / US, 30, 8)
    K = sp.kron(-sp.vstack([sp.eye(n), B]), sp.eye(2), format="coo")
    m = n + len(r)
    M = sp.csc_matrix(
        (
            np.r_[np.ones(m), K.data],
            (
                np.r_[3 * np.arange(m), 3 * (K.row // 2) + K.row % 2 + 1],
                np.r_[np.full(m, 2 * n), K.col],
            ),
        ),
        shape=(3 * m, 2 * n + 1),
    )
    R = np.full(n, limit / US)
    R[list(S)] = min(cap, limit) / US
    rhs = np.column_stack(
        [np.r_[R, r], np.vstack([y[0] - y, np.zeros((len(r), 2))])]
    ).ravel()
    opt = cb.DefaultSettings()
    opt.verbose = False
    opt.max_threads = 1
    opt.tol_feas = opt.tol_gap_abs = opt.tol_gap_rel = 1e-10
    z = cb.DefaultSolver(
        sp.csc_matrix((2 * n + 1, 2 * n + 1)),
        np.r_[np.zeros(2 * n), -1.0],
        M,
        rhs,
        [cb.SecondOrderConeT(3)] * m,
        opt,
    ).solve()
    x = np.array(z.x[:-1]).reshape(n, 2) + y[0]
    if not np.isfinite(x).all():
        return None, "nonfinite"
    d = P.upper(x)
    if d is None:
        return None, "motion"
    if P.radius(max(d[i] for i in S)) > cap:
        return None, "over"
    U = P.radius(max(d))
    return (U, "locked") if U <= limit else (None, "limit")


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        bench(*map(Path, sys.argv[1:]), builder=build)
