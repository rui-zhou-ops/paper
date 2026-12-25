"""End-to-end discrete profile recovery. No advance list of active paths or budgets."""

from space15_data import (
    clock,
    np,
    pd,
    Path,
    sys,
    save,
    read,
    load,
    hashed,
    guard,
    LOCK,
    edges,
    exact_edges,
    check,
    grid,
    rebuild,
)
from space7_bound import norm, stencils
from space15_kernel import peaks, zero, schedule
from space15_combo import audit
from scipy import sparse as sp
import clarabel as cb
import random


def free(y, t, z=()):
    n = len(y)
    take = np.ones(n, bool)
    take[list(z)] = False
    if take.sum() < 2:
        return np.tile(y[take][0] if take.any() else y[0], (n, 1))
    B, r = stencils(np.diff(t), 30.0, 8.0)
    center = y[0]
    k = int(take.sum())
    M = sp.vstack([sp.eye(n, format="csr")[take], B])
    J = sp.kron(-M, sp.eye(2), format="coo")
    rows = np.r_[np.arange(k) * 3, J.row // 2 * 3 + 1 + J.row % 2]
    cols = np.r_[np.full(k, 2 * n), J.col]
    A = sp.csc_matrix(
        (np.r_[-np.ones(k), J.data], (rows, cols)), shape=(3 * (k + len(r)), 2 * n + 1)
    )
    b = np.column_stack(
        [np.r_[np.zeros(k), r], np.vstack([center - y[take], np.zeros((len(r), 2))])]
    ).ravel()
    s = cb.DefaultSettings()
    s.verbose = False
    s.max_threads = 1
    s.tol_gap_abs = s.tol_gap_rel = s.tol_feas = 1e-9
    x = cb.DefaultSolver(
        sp.csc_matrix((2 * n + 1, 2 * n + 1)),
        np.r_[np.zeros(2 * n), 1.0],
        A,
        b,
        [cb.SecondOrderConeT(3)] * (k + len(r)),
        s,
    ).solve()
    x = np.array(x.x[:-1]).reshape(n, 2)
    mu = x.mean(0)
    return center + mu + (x - mu) / (max(1.0, (norm(B @ x) / r).max()) * (1 + 1e-6))


def assess(y, t, h, T, p, cache):
    count = 0
    for i, j, Z in p:
        key = (i, j, tuple(sorted(Z)))
        if key not in cache:
            z = [v - i for v in Z]
            q = free(y[i:j], t[i:j], z)
            w = check(grid(q), y[i:j], h[i : j - 1], T)
            if w is not None and set(w) <= set(z):
                cache[key] = len(w)
            else:
                cache[key] = rebuild(y, t, h, T, [(i, j, Z)])
        if cache[key] is None:
            return None
        count += cache[key]
    return count


def one(y, t, h):
    n = len(t)
    s = clock()
    candidate = grid(free(y, t))
    # Keep zero certification independent of the whitelist of challenged paths.
    bad = {T: check(candidate, y, h, T) for T in (10, 20)}
    shared = clock() - s
    data = []
    for T in (10, 20):
        if bad[T] == ():
            continue
        start = clock()
        E = edges(y, t, T)
        exact_edges(y, h, T, E)
        c = zero(E)
        d = clock() - start
        data.append((T, E, c, d))
    return shared, data


def run(root):
    for f in ("space2/observations.csv", "space5/positions.csv"):
        assert hashed(root / f) == LOCK[f]
    _, u = load(root / "space2", root / "space5")
    paths = {}
    for p, g in u.groupby("path"):
        h = g.stamp.to_numpy()
        paths[p] = (
            g.site.iloc[0],
            g[["tx", "ty"]].to_numpy(),
            (h - h[0]) / 1e6,
            list(map(int, np.diff(h))),
        )
    out = root / "space15"
    guard(out)
    one(
        np.array([[0.0, 0.0], [25.0, 1.0], [0.0, 0.0]]),
        np.array([0.0, 0.1, 0.2]),
        [100000] * 2,
    )
    info = []
    profiles = []
    for rep in range(5):
        order = list(paths)
        random.Random(1504 + rep).shuffle(order)
        for i, p in enumerate(order):
            site, y, t, h = paths[p]
            n = len(y)
            shared, todo = one(y, t, h)
            info.append(
                dict(rep=rep, site=site, path=p, n=n, screen=shared, active=len(todo))
            )
            for T, E, c, d in todo:
                algs = ["prefix", "interval", "prefix_reduced", "interval_reduced"]
                r = (rep + i) % 4
                for name in algs[r:] + algs[:r]:
                    start = clock()
                    ends = peaks(n, E) if name.endswith("_reduced") else None
                    stats = {}
                    w = schedule(n, E, c, name.split("_")[0], stats, ends)
                    core = clock() - start
                    cache = {}
                    for k, (b, z) in enumerate(w):
                        start = clock()
                        audit(n, E, k, (b, z))
                        upper = assess(y, t, h, T, z, cache)
                        verify = clock() - start
                        profiles.append(
                            dict(
                                path=p,
                                site=site,
                                rep=rep,
                                n=n,
                                threshold=T,
                                method=name,
                                k=k,
                                edge=d,
                                core=core,
                                verify=verify,
                                lower=b,
                                upper=upper,
                                gaps=n - 1 if ends is None else len(ends) - 2,
                                **stats
                            )
                        )
        print(rep, "total profiles", len(profiles), flush=True)
    save(out / "auto.csv", pd.DataFrame(profiles))
    save(out / "screen.csv", pd.DataFrame(info))
    print(
        pd.DataFrame(profiles)
        .groupby("method")
        .agg({"lower": "size", "upper": "count", "verify": "sum"})
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
