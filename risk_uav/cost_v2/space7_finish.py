"""Exhaust the last count gap. Enforce motion on *all* paired timestamps."""

from space7_close import (
    enumerate_sets,
    incidence,
    load,
    inputs,
    Path,
    sys,
    np,
    read,
    hashed,
    save,
    PUBLIC,
    guard,
    pd,
)
from space7_bound import (
    stencils,
    norm,
    linprog,
    kron,
    eye,
    vstack,
    OptimizeWarning,
    warnings,
)


def feasible(y, t, T, sel, k):
    # Explicit Euclidean recheck, never infer impossibility from the inner LP.
    y = y - y[0]
    n = len(t)
    B, r = stencils(np.diff(t), 30.0, 8.0)
    inc = np.ones(n, bool)
    inc[list(sel)] = False
    H = vstack([eye(n, format="csr")[inc], B], format="csr")
    centers = np.vstack((y[inc], np.zeros((len(r), 2))))
    rad = np.r_[np.full(inc.sum(), T - 1e-5), r * (1 - 1e-6)] * np.cos(np.pi / k)
    theta = 2 * np.pi * np.arange(k) / k
    rays = np.column_stack([np.cos(theta), np.sin(theta)])
    A = kron(H, rays, format="csr")
    b = (centers @ rays.T + rad[:, None]).ravel()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", OptimizeWarning)
        ans = linprog(
            np.zeros(2 * n),
            A,
            b,
            bounds=(None, None),
            method="highs",
            options={"threads": 1},
        )
    if ans.success:
        x = ans.x.reshape(n, 2)
        ratio = np.max(norm(B @ x) / r)
        error = norm(x - y)
        if ratio <= 1.0 and (error[inc] <= T).all():
            return dict(
                facets=k,
                ratio=ratio,
                kept_error=error[inc].max(),
                over=int((error > T).sum()),
            )
    return None


def run(prior, risk, out):
    guard(out)
    _, u = load(prior, risk)
    c = read(out / "closed.csv")
    vals = {g[1]: g[3:] for g in inputs(u)}
    audit = []
    for row in c[c.lb < c.ub].itertuples():
        y, t = vals[row.path]
        M = incidence(y, t, row.threshold)
        for budget in range(row.lb, row.ub):
            sets = enumerate_sets(M, budget)
            info = dict(budget=budget, possible=len(sets), tried=0)
            audit.append(info)
            if not sets:
                c.loc[row.Index, "lb"] = budget + 1
                continue
            for sel in sets:
                info["tried"] += 1
                sol = feasible(y, t, row.threshold, sel, 64)
                if sol:
                    c.loc[row.Index, "ub"] = sol["over"]
                    info["feasible"] = sol
                    break
            if "feasible" in info:
                break
    assert (c.lb <= c.ub).all()
    save(out / "final.csv", c)
    save(
        PUBLIC / "finish.json",
        dict(
            close=hashed(PUBLIC / "close.json"),
            final=hashed(out / "final.csv"),
            audit=audit,
        ),
    )
    print(audit)
    print(c.groupby("threshold")[["packed", "lb", "ub"]].sum())


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]))
