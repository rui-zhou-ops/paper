"""Optional numerical search for positive-margin examples. Only rational verification decides."""

from space16_data import *
from itertools import combinations
import json


def build(n, r, t, fold, anchors=None):
    # simultaneous coordinate table for all deletions
    sets = (
        list(combinations(range(n), r))
        if anchors is None
        else [sorted(set(range(n)) - {a}) for a in anchors]
    )
    mat = []
    b = []
    d = n * 2 * (1 + len(sets))

    def add(coef, radius):
        a = sp.lil_matrix((3, d))
        for j, c in coef.items():
            a[1, 2 * j] = a[2, 2 * j + 1] = c
        mat.append(a)
        b.extend([radius, 0, 0])

    for j, S in enumerate(sets):
        l = (j + 1) * n
        for i in S:
            add({i: 1, l + i: -1}, t)
        for i in range(n - 1):
            add({l + i: -1, l + i + 1: 1}, 0.04 if fold and i in (0, n - 2) else 3.0)
        for i in range(n - 2):
            add({l + i: 1, l + i + 1: -2, l + i + 2: 1}, 0.08)
    add({0: 1}, 1e-7)
    pr = cb.DefaultSettings()
    pr.verbose = False
    pr.max_threads = 1
    pr.tol_gap_rel = pr.tol_gap_abs = pr.tol_feas = 1e-9
    solver = cb.DefaultSolver(
        sp.csc_matrix((d, d)),
        np.zeros(d),
        sp.vstack(mat, format="csc"),
        np.array(b),
        [cb.SecondOrderConeT(3)] * len(mat),
        pr,
    )
    return solver, d


def search(r, t, fold, count=20, steps=10, n=None):
    n = n or r + 1
    M = np.diff(np.eye(n), n=2, axis=0)
    B = np.vstack([np.diff(np.eye(n), axis=0), M])
    sol, d = build(n, r, t, fold)
    rng = np.random.default_rng(917)
    best = -1e5
    ans = None
    for trial in range(count):
        w = np.vstack([np.zeros((n - 1, 2)), rng.standard_normal((n - 2, 2))])
        if trial == 0 and n == 4:
            w[-2:] = [[1, 0.58], [1, -0.58]]
        prev = -1e5
        for _ in range(steps):
            g = B.T @ w
            direction = g / norm(g).sum()
            sol.update(q=np.r_[-direction.ravel(), np.zeros(d - n * 2)])
            z = sol.solve()
            assert "Solved" in str(z.status)
            X = np.array(z.x).reshape(-1, n, 2)
            y = X[0]
            obj = (
                np.sum(g * y)
                - 3 * norm(w[: n - 1]).sum()
                - 0.08 * norm(w[n - 1 :]).sum()
            ) / norm(g).sum() - t
            if obj > best:
                best = obj
                ans = dict(
                    n=n, r=r, t=t, fold=fold, x=X.tolist(), w=w.tolist(), obj=best
                )
            if obj - prev < 2e-7:
                break
            prev = obj
            _, _, _, _, W = cone(y, [100000] * (n - 1), 30, 8)
            W[n - 1 :] *= 0.5
            w = W * np.sign(np.sum((B.T @ W) * y))
    return ans


if __name__ == "__main__":
    base = Path(sys.argv[1])
    guard(base)
    for r in (3, 4, 5):
        for f in (True, False):
            for t in (10, 20):
                a = search(r, t, f)
                print(r, f, t, a["obj"], flush=True)
                save(base / f"candidate_{r}_{t}_{int(f)}.json", a)


def polish(n, r, t, fold, init):
    from scipy.optimize import minimize

    M = np.diff(np.eye(n), n=2, axis=0)
    sol, d = build(n, r, t, fold)
    best = -1e4
    ans = None

    def fn(z):
        nonlocal best, ans
        w = z.reshape(n - 2, 2)
        g = M.T @ w
        den = norm(g).sum()
        sol.update(q=np.r_[-g.ravel() / den, np.zeros(d - 2 * n)])
        a = sol.solve()
        assert "Solved" in str(a.status)
        X = np.array(a.x).reshape(-1, n, 2)
        val = (np.sum(g * X[0]) - 0.08 * norm(w).sum()) / den
        if val - t > best:
            best = val - t
            ans = dict(
                n=n,
                r=r,
                t=t,
                fold=fold,
                x=X.tolist(),
                w=np.vstack([np.zeros((n - 1, 2)), w]).tolist(),
                obj=best,
            )
        jac = M @ (
            X[0] - val * g / np.maximum(norm(g)[:, None], 1e-15)
        ) - 0.08 * w / np.maximum(norm(w)[:, None], 1e-15)
        return -val, -jac.ravel() / den

    minimize(
        fn,
        np.array(init).ravel(),
        method="BFGS",
        jac=True,
        options=dict(maxiter=48, gtol=2e-6),
    )
    return ans


def cyclic(r, t):
    # One witness for each choice of at most r phases in a 2r-periodic sequence.
    # Use time reversal to identify symmetric constraints.
    period = 2 * r
    S = [
        z
        for z in combinations(range(period), r)
        if z <= tuple(sorted((-i) % period for i in z))
    ]
    basis = np.eye(period)
    D = np.roll(basis, -1, axis=0) - basis
    B = sp.kron(sp.eye(len(S)), sp.csr_matrix(np.vstack([D, D @ D])))
    m = len(S) * period
    ii = [i for j, z in enumerate(S) for i in z]
    jj = [j * period + i + r + 1 for j, z in enumerate(S) for i in z]
    k = len(ii)
    mat = sp.coo_matrix(
        (
            np.r_[np.ones(k), -np.ones(k)],
            (np.tile(np.arange(k), 2), [min(i, period - i) for i in ii] + jj),
        ),
        shape=(k, m + r + 1),
    )
    M = sp.vstack(
        [
            sp.eye(m + r + 1, format="csr")[:1],
            mat,
            sp.hstack([sp.csc_matrix((2 * m, r + 1)), B]),
        ]
    )
    R = np.r_[1e-7, np.full(k, t), np.tile(np.repeat([3.0, 0.08], period), len(S))]
    A = sp.kron(M, np.array([[0, 0], [1, 0], [0, 1]]), format="csc")
    b = np.c_[R, np.zeros((len(R), 2))].ravel()
    d = A.shape[1]
    pr = cb.DefaultSettings()
    pr.verbose = False
    pr.max_threads = 1
    pr.tol_gap_rel = pr.tol_gap_abs = pr.tol_feas = 1e-9
    return (
        cb.DefaultSolver(
            sp.csc_matrix((d, d)),
            np.zeros(d),
            A,
            b,
            [cb.SecondOrderConeT(3)] * len(R),
            pr,
        ),
        d,
    )


def periodic(r, t, init, steps=4):
    sol, d = cyclic(r, t)
    B = np.diff(np.eye(r + 1), n=2, axis=0)
    w = np.array(init)
    best = -100
    for _ in range(steps):
        g = B.T @ w
        sol.update(q=np.r_[-g.ravel() / norm(g).sum(), np.zeros(d - 2 * r - 2)])
        z = sol.solve()
        assert "Solved" in str(z.status)
        X = np.array(z.x).reshape(-1, 2)
        y = X[: r + 1]
        val = (np.sum(g * y) - 0.08 * norm(w).sum()) / norm(g).sum() - t
        if val > best:
            best = val
            ans = dict(
                n=r + 1,
                r=r,
                t=t,
                cyclic=True,
                x=X.tolist(),
                w=np.vstack([np.zeros((r, 2)), w]).tolist(),
                obj=best,
            )
        if val > 0.01001:
            break
        _, _, _, _, W = cone(y, [100000] * r, 30, 8)
        w = W[r:] * np.sign(np.sum((B.T @ W[r:]) * y))
    return ans


def expand(old, t, m, iterations=9, idx=None):
    r = old["r"]
    n = m + 1
    anchors = (
        np.round(np.linspace(0, m, r + 1)).astype(int).tolist() if idx is None else idx
    )
    sol, d = build(n, r, t, False, anchors)
    W = np.array([[0.0, 0.0]] + old["w"][r:] + [[0.0, 0.0]])
    acc = np.array([np.interp(np.arange(1, m), anchors, v) for v in W.T]).T
    w = np.vstack([np.zeros((m, 2)), acc])
    B = np.vstack([np.diff(np.eye(n), axis=0), np.diff(np.eye(n), n=2, axis=0)])
    best = -1e4
    for _ in range(iterations):
        g = B.T @ w
        sol.update(q=np.r_[-g.ravel() / norm(g).sum(), np.zeros(d - 2 * n)])
        z = sol.solve()
        if "Solved" not in str(z.status):
            break
        X = np.array(z.x).reshape(-1, n, 2)
        y = X[0]
        obj = (np.sum(g * y) - 3 * norm(w[:m]).sum() - 0.08 * norm(w[m:]).sum()) / norm(
            g
        ).sum() - t
        if obj > best:
            best = obj
            ans = dict(
                n=n, r=r, t=t, anchors=anchors, x=X.tolist(), w=w.tolist(), obj=best
            )
        _, _, _, _, W = cone(y, [100000] * m, 30, 8)
        W[m:] *= 0.5
        w = W * np.sign(np.sum((B.T @ W) * y))
    return ans


def vary(b, r, t, m, num):
    best = -10
    rng = np.random.default_rng(100 * m + t)
    d = json.loads((b / f"candidate_{r}_{t}_0.json").read_bytes())
    for i in range(num):
        a = [0] + sorted(rng.choice(range(1, m), r - 1, replace=False).tolist()) + [m]
        try:
            v = expand(d, t, m, 4, a)
        except Exception:
            continue
        if v["obj"] > best:
            best = v["obj"]
            q = v
    save(b / f"vary_{r}_{t}_{m}.json", q)
    print(r, t, m, best, q["anchors"], flush=True)
