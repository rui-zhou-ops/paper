"""Best-case target disks, retaining motion at every original paired time."""

from functools import lru_cache
from space13_cuts import (
    DEV,
    HERE,
    PUBLIC,
    partition,
    Path,
    sys,
    read,
    save,
    guard,
    np,
    pd,
)
from space7_bound import (
    norm,
    stencils,
    eye,
    vstack,
    kron,
    csr_matrix,
    hstack,
    linprog,
    warnings,
    OptimizeWarning,
)


def bracket(y, t, rho, tol=1e-4):
    y = y - y[0]
    n = len(y)
    if n == 1:
        return 0.0, 0.0
    B, b = stencils(np.diff(t), 30.0, 8.0)
    if np.all(norm(B @ y) <= b):
        return 0.0, 0.0
    # Individual inscribed polygons. Only checked Euclidean primal and
    # dual values are used as bounds, never the polygon objective.
    M = vstack([eye(n), B], format="csr")
    C = kron(M, eye(2), format="csr")
    z = np.vstack([y, np.zeros((len(b), 2))])
    radii = np.r_[rho, b]
    angles = np.tile(np.pi * np.arange(12) / 6, (len(M.indptr) - 1, 1))
    lo = 0.0
    hi = max(0.0, np.max(norm(y - y.mean(0)) - rho))
    if hi == 0:
        return 0.0, 0.0
    for _ in range(12):
        left = np.sort(angles, axis=1)
        right = np.c_[left[:, 1:], left[:, 0] + 2 * np.pi]
        keep = right - left > 1e-10
        k = np.nonzero(keep)[0]
        a = (left[keep] + right[keep]) / 2
        c = np.cos((right[keep] - left[keep]) / 2)
        normal = np.c_[np.cos(a), np.sin(a)]
        D = csr_matrix(
            (
                normal.ravel(),
                (np.arange(len(k)).repeat(2), np.c_[2 * k, 2 * k + 1].ravel()),
            ),
            shape=(len(k), 2 * len(z)),
        )
        lhs = hstack([D @ C, csr_matrix((-c * (k < n))[:, None])], format="csr")
        rhs = (normal * z[k]).sum(1) + radii[k] * c
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", OptimizeWarning)
            sol = linprog(
                np.r_[np.zeros(2 * n), 1.0],
                lhs,
                rhs,
                bounds=[(None, None)] * (2 * n) + [(0, None)],
                method="highs",
                options={"threads": 1, "primal_feasibility_tolerance": 1e-8},
            )
        if not sol.success:
            break
        x = sol.x[:-1].reshape(n, 2)
        xc = x.mean(0)
        xf = xc + (x - xc) / (max(1.0, np.max(norm(B @ x) / b)) * (1 + 1e-9))
        assert (norm(B @ xf) <= b + 1e-8).all()
        hi = min(hi, max(0.0, np.max(norm(xf - y) - rho)))
        u = np.zeros_like(z)
        np.add.at(u, k, normal * (-sol.ineqlin.marginals[:, None]))
        w = u[n:]
        g = B.T @ w
        den = norm(g).sum()
        if den > 1e-10:
            lo = max(lo, (abs((g * y).sum()) - b @ norm(w) - rho @ norm(g)) / den)
        assert hi >= lo - 1e-7
        if hi - lo <= tol:
            break
        angles = np.c_[angles, np.arctan2(u[:, 1], u[:, 0]) % (2 * np.pi)]
    return max(0.0, lo - 1e-7), hi + 1e-7


def run(seven, out):
    guard(out)
    for angle in (0.0, 0.35, 1.2):
        y = np.array([0, 31])[:, None] * np.array([[np.cos(angle), np.sin(angle)]])
        a, b = bracket(y, np.array([0.0, 0.2]), np.array([1.0, 4.0]))
        assert a <= 10 <= b and b - a < 0.001
    d = read(out / "support.csv")
    assert len(d) == 58946 and set(d.site) == set(DEV)
    old = read(seven / "tight.csv").set_index("path")
    rows = []
    for path, p in d.groupby("path"):
        n = len(p)
        y = p[["tx", "ty"]].to_numpy()
        t = (p.stamp.to_numpy() - p.stamp.iloc[0]) / 1e6
        dist = norm(p[["lx", "ly"]].to_numpy() - y)
        assert np.max(abs(dist - p.lidar.to_numpy())) < 1e-6
        for extra in (0, 2):
            rho = dist + extra

            @lru_cache(None)
            def get(i, j):
                if i == 0 and j == n and old.loc[path].ub <= 10:
                    return 0.0, max(0.0, old.loc[path].ub - extra)
                lo, hi = bracket(y[i:j], t[i:j], rho[i:j])
                if any(lo <= x < hi for x in [10, 20]):
                    lo, hi = bracket(y[i:j], t[i:j], rho[i:j], 1e-7)
                return lo, hi

            a, b = get(0, n)
            for level in (10, 20):

                def ok(i, j):
                    l, u = get(i, j)
                    if l <= level < u:
                        raise ArithmeticError((path, i, j, l, u))
                    return u <= level

                pieces, blocks = partition(n, np.arange(n + 1), ok)
                lo = min((get(i, j)[0] for i, j in blocks), default=np.nan)
                hi = max(get(i, j)[1] for i, j in pieces)
                assert hi <= level and (not blocks or lo > level)
                forced = (
                    norm(np.diff(y, axis=0)) - 30 * np.diff(t) - rho[1:] - rho[:-1]
                    > 2 * level + 1e-7
                ).sum()
                assert forced <= len(blocks)
                rows.append(
                    dict(
                        site=p.site.iat[0],
                        path=path,
                        n=n,
                        extra=extra,
                        threshold=level,
                        lb=a,
                        ub=b,
                        cuts=len(blocks),
                        mandatory=forced,
                        max_feasible=hi,
                        min_infeasible=lo,
                    )
                )
    allrows = pd.DataFrame(rows)
    save(out / "radius.csv", allrows)
    tbl = (
        allrows.groupby(["extra", "threshold", "site"])
        .agg(
            n=("n", "sum"),
            paths=("path", "size"),
            lower=("lb", "max"),
            upper=("ub", "max"),
            affected=("cuts", lambda q: (q > 0).sum()),
            mandatory=("mandatory", "sum"),
            cuts=("cuts", "sum"),
            high=("max_feasible", "max"),
            low=("min_infeasible", "min"),
        )
        .reset_index()
    )
    print(tbl.to_string(index=False))
    save(PUBLIC / "radius.csv", tbl)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
