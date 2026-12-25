"""Independent constructive bound via inscribed polygons refined in dual directions."""

from space7_bound import (
    norm,
    stencils,
    linprog,
    OptimizeWarning,
    warnings,
    csr_matrix,
    hstack,
    vstack,
    eye,
    kron,
)
from space7_opt import (
    PUBLIC,
    np,
    pd,
    save,
    hashed,
    load,
    inputs,
    ProcessPoolExecutor,
    guard,
    Path,
    sys,
    read,
    json,
)


def inscribe(args):
    site, path, mixed, y, t = args
    y = y - y[0]
    n = len(y)
    B, r = stencils(np.diff(t), 30, 8)
    M = vstack((eye(n, format="csr"), B), format="csr")
    z = np.vstack([y, np.zeros((len(r), 2))])
    N = M.shape[0]
    coords = kron(M, eye(2), format="csr")
    q = np.zeros(n * 2 + 1)
    q[-1] = 1.0
    theta = np.tile(np.arange(12) * np.pi / 6, (N, 1))
    lo = 0.0
    hi = norm(y - y.mean(0)).max()
    code = 0
    count = 0
    for iteration in range(10):
        # Each row of theta is an individual inscribed convex polygon.
        left = np.sort(theta, axis=1)
        right = np.column_stack([left[:, 1:], left[:, 0] + 2 * np.pi])
        keep = (right - left) > 1e-10
        idx, j = np.nonzero(keep)
        middle = 0.5 * (left[keep] + right[keep])
        normals = np.column_stack([np.cos(middle), np.sin(middle)])
        ratio = np.cos(0.5 * (right[keep] - left[keep]))
        J = csr_matrix(
            (
                normals.ravel(),
                (
                    np.repeat(np.arange(len(idx)), 2),
                    np.column_stack([2 * idx, 2 * idx + 1]).ravel(),
                ),
            ),
            shape=(len(idx), 2 * N),
        )
        mat = hstack(
            [J @ coords, csr_matrix((-ratio * (idx < n))[:, None])], format="csr"
        )
        rhs = np.sum(z[idx] * normals, axis=1) + np.r_[np.zeros(n), r][idx] * ratio
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", OptimizeWarning)
            ans = linprog(
                q,
                mat,
                rhs,
                bounds=(None, None),
                method="highs",
                options={
                    "threads": 1,
                    "time_limit": 25.0,
                    "primal_feasibility_tolerance": 1e-8,
                },
            )
        count += 1
        if not ans.success:
            code = ans.status
            break
        x = ans.x[:-1].reshape(n, 2)
        center = x.mean(0)
        scale = max(1.0, np.max(norm(B @ x) / r)) * (1 + 1e-10)
        xf = center + (x - center) / scale
        assert (norm(B @ xf) <= r + 1e-8).all()
        hi = min(hi, norm(xf - y).max())
        mult = np.zeros_like(z)
        np.add.at(mult, idx, (-ans.ineqlin.marginals)[:, None] * normals)
        w = mult[n:]
        h = B.T @ w
        den = norm(h).sum()
        if den > 1e-10:
            lo = max(lo, (abs(np.sum(y * h)) - r @ norm(w)) / den)
        assert lo <= hi + 1e-6
        if hi - lo < 1e-5:
            break
        theta = np.column_stack(
            [theta, np.mod(np.arctan2(mult[:, 1], mult[:, 0]), 2 * np.pi)]
        )
    return dict(
        path=path,
        lower_in=max(0.0, lo - 1e-7),
        upper_in=hi + 1e-7,
        solves=count,
        code_in=code,
    )


def run(prior, risk, out, jobs):
    guard(out)
    _, u = load(prior, risk)
    old = read(out / "bounds.csv")
    paths = set(old.loc[old.upper - old.lower > 1e-5, "path"])
    tasks = sorted([a for a in inputs(u) if a[1] in paths], key=lambda a: -len(a[3]))
    checks = []
    with ProcessPoolExecutor(jobs) as pool:
        for i, row in enumerate(pool.map(inscribe, tasks), 1):
            checks.append(row)
            if i % 100 == 0:
                print(i, "of", len(tasks), flush=True)
    c = old.merge(pd.DataFrame(checks), on="path", how="left", validate="one_to_one")
    c["lb"] = c[["lower", "lower_in"]].max(axis=1)
    c["ub"] = c[["upper", "upper_in"]].min(axis=1)
    assert (c.lb <= c.ub + 1e-6).all()
    save(out / "tight.csv", c)
    save(
        PUBLIC / "inner.json",
        dict(
            first=hashed(PUBLIC / "numerical.json"),
            tight=hashed(out / "tight.csv"),
            paths=len(paths),
            failed=int((c.code_in > 0).sum()),
            optimizations=int(c.solves.sum()),
        ),
    )
    print(c[["lb", "ub"]].describe())
    for k in (2, 10, 20):
        print(k, (c.lb > k).sum(), (c.ub > k).sum())


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), int(sys.argv[4]))
