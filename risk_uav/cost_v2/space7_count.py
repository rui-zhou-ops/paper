"""Post hoc tail-count bracket. Count thresholds are strict; all solutions rechecked."""

from space7_opt import (
    load,
    inputs,
    read,
    save,
    hashed,
    guard,
    PUBLIC,
    PLAN,
    ProcessPoolExecutor,
    np,
    pd,
    sys,
    json,
)
from space7_bound import (
    stencils,
    norm,
    linprog,
    eye,
    kron,
    vstack,
    hstack,
    csr_matrix,
    OptimizeWarning,
    warnings,
)
from scipy.optimize import milp, LinearConstraint, Bounds
from pathlib import Path


def incidence(y, t, tol):
    n = len(y)
    i, k = np.triu_indices(n, 1)
    sel = norm(y[k] - y[i]) - 30 * (t[k] - t[i]) > 2 * tol + 1e-6
    ii, kk = i[sel], k[sel]
    edges = np.zeros((n, n), bool)
    edges[ii, kk] = True
    pairs = np.column_stack([ii, kk])
    triple = []
    for i in range(n - 2):
        j, k = np.triu_indices(n - 1 - i, 1)
        j += i + 1
        k += i + 1
        use = ~(edges[i, j] | edges[j, k] | edges[i, k])
        j, k = j[use], k[use]
        h = t[j] - t[i]
        l = t[k] - t[j]
        delta = norm(y[j] - y[i] - (h / (h + l))[:, None] * (y[k] - y[i])) - 4 * h * l
        keep = delta > 2 * tol + 1e-6
        if keep.any():
            triple.append(np.column_stack([np.full(keep.sum(), i), j[keep], k[keep]]))
    c = np.vstack(triple) if triple else np.zeros((0, 3), int)
    cols = np.r_[pairs.ravel(), c.ravel()]
    rows = np.r_[
        np.repeat(np.arange(len(pairs)), 2),
        len(pairs) + np.repeat(np.arange(len(c)), 3),
    ]
    return csr_matrix(
        (np.ones(len(rows)), (rows, cols)), shape=(len(pairs) + len(c), n)
    )


def lower_count(M):
    if not M.shape[0]:
        return 0, 0, 0
    q = linprog(
        -np.ones(M.shape[0]),
        M.T,
        np.ones(M.shape[1]),
        method="highs",
        options={"threads": 1},
    )
    if not q.success:
        return 0, 0, q.status
    # Rebuild a rational feasible packing with denominator equal to maximum
    # observed integer load. This also works if the LP happens to be suboptimal.
    count = np.rint(1.0e6 * np.maximum(q.x, 0)).astype(np.int64)
    den = int((M.astype(np.int64).T @ count).max(initial=1))
    assert np.all(M.T @ count <= den)
    return int(count.sum()), den, 0


def inner(y, t, tol, M, facets=8):
    # A discrete movement-feasible curve gives an upper bound on the minimum count,
    # regardless of whether mixed-integer optimization terminates optimally.
    n = len(t)
    B, r = stencils(np.diff(t), 30.0, 8.0)
    theta = np.arange(facets) * (2 * np.pi / facets)
    dirs = np.column_stack((np.cos(theta), np.sin(theta)))
    beta = np.cos(np.pi / facets)
    big = norm(y - y.mean(0)).max() * 2 + 30 * (t[-1] - t[0]) + tol + 2
    Az = kron(eye(n), dirs)
    binary = kron(eye(n), -big * np.ones((facets, 1)))
    hits = hstack([Az, binary])
    restricted = hstack([kron(B, dirs), csr_matrix((len(r) * facets, n))])
    # Conflict cuts improve speed but are never required for a valid upper bound.
    blocks = [hits, restricted]
    rhs = [
        (Az @ y.ravel()) + (tol - 1e-4) * beta,
        np.repeat((1 - 1e-5) * r * beta, facets),
    ]
    if M.shape[0] and M.shape[0] < 100000:
        blocks.append(hstack((csr_matrix((M.shape[0], 2 * n)), -M)))
        rhs.append(-np.ones(M.shape[0]))
    mat = vstack(blocks, format="csc")
    options = dict(time_limit=30.0, threads=1, mip_rel_gap=0.0)
    ans = milp(
        np.r_[np.zeros(2 * n), np.ones(n)],
        integrality=np.r_[np.zeros(2 * n), np.ones(n)],
        bounds=Bounds(
            np.r_[np.full(2 * n, -np.inf), np.zeros(n)],
            np.r_[np.full(2 * n, np.inf), np.ones(n)],
        ),
        constraints=LinearConstraint(mat, -np.inf, np.concatenate(rhs)),
        options=options,
    )
    p = y.copy() * 0 + y[np.argmin(norm(y - y.mean(0)))]
    if ans.x is not None:
        x = ans.x[: 2 * n].reshape(n, 2)
        mu = x.mean(0)
        k = max(1.0, np.max(norm(B @ x) / r)) * (1 + 1e-10)
        x = mu + (x - mu) / k
        if (norm(x - y) > tol - 1e-7).sum() < (norm(p - y) > tol - 1e-7).sum():
            p = x
    assert np.all(norm(B @ p) <= r + 1e-8)
    return int((norm(p - y) > tol - 1e-7).sum()), int(ans.status)


def solve(args):
    task, threshold, packing = args
    site, path, nobj, y, t = task
    y = y - y[0]
    M = incidence(y, t, threshold)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", OptimizeWarning)
        warnings.simplefilter("ignore", RuntimeWarning)
        num, den, lp = lower_count(M)
        low = max(1, packing, (num + den - 1) // den if den else 0)
        up, code = inner(y, t, threshold, M)
        attempts = 1
        if up > low and code == 0:
            up2, code2 = inner(y, t, threshold, M, 16)
            up = min(up, up2)
            code = max(code, code2)
            attempts += 1
    assert low <= up
    return dict(
        site=site,
        path=path,
        n=len(t),
        threshold=threshold,
        mixed=nobj > 1,
        packed=packing,
        edges=M.shape[0],
        mass=num,
        denom=den,
        lb=low,
        ub=up,
        lp_status=lp,
        mip_status=code,
        attempts=attempts,
    )


def run(prior, risk, out, jobs):
    guard(out)
    _, u = load(prior, risk)
    t = read(out / "tight.csv").set_index("path")
    w = read(out / "witness.csv")
    w = w[(w.group == "fixed") & (w.scenario == "main") & (w.band == "all")].set_index(
        "path"
    )
    todo = []
    for g in inputs(u):
        for k in [10, 20]:
            path = g[1]
            if t.loc[path, "ub"] > k:
                assert t.loc[path, "lb"] > k
                todo.append((g, k, int(w.loc[path, "count" + str(k)])))
    rows = []
    with ProcessPoolExecutor(jobs) as pool:
        for obj in pool.map(solve, sorted(todo, key=lambda v: -len(v[0][3]))):
            rows.append(obj)
            print(
                len(rows),
                obj["threshold"],
                obj["lb"],
                obj["ub"],
                obj["mip_status"],
                flush=True,
            )
    c = pd.DataFrame(rows)
    save(out / "counts.csv", c)
    save(
        PUBLIC / "extra.json",
        dict(
            plan=hashed(PLAN.with_name("SPACE7_EXTRA.md")),
            inner=hashed(PUBLIC / "inner.json"),
            analytic=hashed(PUBLIC / "analytic.json"),
            counts=hashed(out / "counts.csv"),
        ),
    )
    print(c.groupby("threshold")[["packed", "lb", "ub"]].sum())


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), int(sys.argv[4]))
