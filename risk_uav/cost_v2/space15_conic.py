"""Continuous minimax. Recover Euclidean bounds from both methods."""

from space15_data import data, clock, np, pd, Path, sys, save, read
from space7_bound import certify, stencils, norm
from scipy import sparse as sp
import clarabel as cb
import random


def conic(y, t):
    n = len(y)
    if n == 1:
        return 0.0, 0.0, 0, "trivial"
    y = y - y[0]
    B, r = stencils(np.diff(t), 30.0, 8.0)
    if np.all(norm(B @ y) <= r):
        return 0.0, 0.0, 0, "trivial"
    m = len(r)
    M = sp.vstack([sp.eye(n), B])
    z = np.vstack([y, np.zeros((m, 2))])
    # Each cone slack is (E,x_i-y_i) or (r_j,B_j x)
    J = sp.kron(-M, sp.eye(2), format="coo")
    rows = np.r_[np.arange(n) * 3, J.row // 2 * 3 + 1 + J.row % 2]
    cols = np.r_[np.full(n, 2 * n), J.col]
    A = sp.csc_matrix(
        (np.r_[-np.ones(n), J.data], (rows, cols)), shape=((n + m) * 3, 2 * n + 1)
    )
    b = np.column_stack([np.r_[np.zeros(n), r], -z]).ravel()
    s = cb.DefaultSettings()
    s.verbose = False
    s.max_threads = 1
    s.tol_gap_abs = s.tol_gap_rel = s.tol_feas = 1e-9
    res = cb.DefaultSolver(
        sp.csc_matrix((2 * n + 1, 2 * n + 1)),
        np.r_[np.zeros(2 * n), 1.0],
        A,
        b,
        [cb.SecondOrderConeT(3)] * (n + m),
        s,
    ).solve()
    x = np.array(res.x[:-1]).reshape(n, 2)
    w = np.array(res.z).reshape(n + m, 3)[n:, 1:]
    g = B.T @ w
    den = norm(g).sum()
    lower = max(0.0, (abs((y * g).sum()) - r @ norm(w)) / den) if den else 0.0
    x0 = x.mean(0)
    scale = max(1.0, (norm(B @ x) / r).max()) * (1 + 1e-10)
    q = x0 + (x - x0) / scale
    assert (norm(B @ q) - r).max() < 1e-7
    upper = norm(q - y).max()
    assert np.isfinite(upper) and lower <= upper + 1e-7
    return float(lower), float(upper), res.iterations, str(res.status)


def cut(y, t):
    lo, hi, it, status, _ = certify(y, t, steps=13)
    return lo, hi, it, str(status)


def run(root):
    paths, _ = data(root)
    old = read(root / "space7/tight.csv").set_index("path")
    # Both warm up on a two point jump with known minimax 11.
    for f in (cut, conic):
        lo, hi, *_ = f(np.array([[0.0, 0.0], [25.0, 0.0]]), np.array([0.0, 0.1]))
        assert lo <= 11 + 1e-6 and hi >= 11 - 1e-6 and hi - lo < 1e-3
    rows = []
    for rep in range(3):
        order = list(paths)
        random.Random(rep + 1510).shuffle(order)
        for i, p in enumerate(order):
            site, y, t, h = paths[p]
            for f in [cut, conic] if (rep + i) % 2 else [conic, cut]:
                tic = clock()
                lo, hi, it, status = f(y, t)
                dt = clock() - tic
                o = old.loc[p]
                sep = max(0.0, o.lb - hi, lo - o.ub)
                rows.append(
                    dict(
                        path=p,
                        site=site,
                        n=len(t),
                        rep=rep,
                        method=f.__name__,
                        wall=dt,
                        lo=lo,
                        hi=hi,
                        gap=hi - lo,
                        it=it,
                        status=status,
                        sep=sep,
                    )
                )
        a = pd.DataFrame(rows)
        print(
            rep,
            a.groupby("method").agg(
                {"wall": "sum", "sep": "max", "lo": "max", "hi": "max", "gap": "max"}
            ),
            flush=True,
        )
    save(root / "space15/conic.csv", pd.DataFrame(rows))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
