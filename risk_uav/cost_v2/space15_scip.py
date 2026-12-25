"""Cold direct mixed integer convex quadratic formulations with exact same binary feasible set."""

from space15_data import (
    data,
    edges,
    clock,
    np,
    pd,
    Path,
    sys,
    parts,
    rebuild,
    check,
    grid,
    save,
    read,
)
from pyscipopt import Model, quicksum
import random, math


def solve(y0, t, h, T, k, strong, limit, unit=False):
    begin = clock()
    state = build(y0, t, T, k, strong, limit, unit)
    row = optimize(y0, t, h, T, k, state, begin, clock())
    state[0].freeProb()
    return row


def build(y0, t, T, k, strong, limit, unit, known_edges=None):
    n = len(t)
    E = (edges(y0, t, T) if strong else []) if known_edges is None else known_edges
    y = y0 - y0[0]
    m = Model()
    m.hideOutput()
    for key, v in {
        "parallel/maxnthreads": 1,
        "lp/threads": 1,
        "limits/time": float(limit),
        "limits/gap": 0.0,
        "timing/clocktype": 2,
        "randomization/randomseedshift": 0,
    }.items():
        m.setParam(key, v)
    if unit:
        m.setParam("numerics/feastol", 1e-8)
    # Within every piece at least one retained location bounds all locations using V.
    # An all-exempt piece can be replaced by a constant. Symmetric box is sufficient.
    extent = T + 30 * t[-1] + 1
    lo = y.min(0) - extent
    hi = y.max(0) + extent
    X = [[m.addVar(lb=lo[d], ub=hi[d]) for d in range(2)] for _ in range(n)]
    z = [m.addVar(vtype="B", obj=1) for _ in range(n)]
    c = [m.addVar(vtype="B", ub=1 if k else 0) for _ in range(n - 1)]
    budget = m.addCons(quicksum(c) <= k)

    def cone(v, b, u, s):
        if unit:
            w = [m.addVar(lb=-1.0, ub=1.0) for _ in range(2)]
            m.addCons(w[0] * w[0] + w[1] * w[1] <= 1.0)
            for j in range(2):
                delta = v[j] - float(b) * w[j]
                m.addCons(delta <= float(u) * s)
                m.addCons(delta >= -float(u) * s)
            return
        # For binary active flags, ||v|| <= b or relaxed to u. This is a convex MIQCP.
        m.addCons(
            v[0] * v[0] + v[1] * v[1]
            <= float(b * b) + float(max(0.0, u * u - b * b)) * s
        )

    diag = float(np.linalg.norm(hi - lo)) + 1
    for i in range(n):
        r = T + np.max(np.linalg.norm(y - y[i], axis=1) + 30 * np.abs(t - t[i])) + 1
        cone([X[i][d] - float(y[i, d]) for d in range(2)], T, r, z[i])
        if i:
            cone(
                [X[i][d] - X[i - 1][d] for d in range(2)],
                30 * (t[i] - t[i - 1]),
                diag,
                c[i - 1],
            )
        if i > 1:
            l, r = map(float, np.diff(t[i - 2 : i + 1]))
            cone(
                [
                    (r * X[i - 2][d] + l * X[i][d]) / (l + r) - X[i - 1][d]
                    for d in range(2)
                ],
                4 * l * r,
                diag,
                c[i - 2] + c[i - 1],
            )
    for e in E:
        m.addCons(quicksum(z[p] for p in e) + quicksum(c[e[0] : e[-1]]) >= 1)
    return m, X, z, c, budget


def optimize(y0, t, h, T, k, state, begin, built):
    m, X, z, c, _ = state
    n = len(t)
    m.optimize()
    done = clock()
    status = str(m.getStatus())
    dual = max(0.0, float(m.getDualbound()))
    row = dict(
        status=status,
        dual=dual,
        nodes=m.getNNodes(),
        build=built - begin,
        solve=done - built,
        wall=done - begin,
        native=m.getSolvingTime(),
        obj=None,
        raw=None,
        reconstructed=None,
        max_residual=None,
        polish=0,
    )
    if m.getNSols():
        sol = m.getBestSol()
        get = lambda var: m.getSolVal(sol, var)
        Z = [i for i, v in enumerate(z) if get(v) > 0.5]
        C = [i + 1 for i, v in enumerate(c) if get(v) > 0.5]
        assert len(C) <= k
        intervals = parts(n, C, Z)
        x = np.array([[get(v) for v in pair] for pair in X]) + y0[0]
        over = 0
        residual = 0.0
        for i, j, w in intervals:
            errors = np.linalg.norm(x[i:j] - y0[i:j], axis=1)
            residual = max(
                [residual]
                + [float(v - T) for a, v in enumerate(errors, i) if a not in w]
            )
            if j - i > 1:
                dt = np.diff(t[i:j])
                v = np.diff(x[i:j], axis=0) / dt[:, None]
                residual = max(
                    residual, float(np.max(np.linalg.norm(v, axis=1) - 30.0))
                )
                if len(v) > 1:
                    residual = max(
                        residual,
                        float(
                            np.max(
                                np.linalg.norm(np.diff(v, axis=0), axis=1)
                                * 2
                                / (dt[1:] + dt[:-1])
                                - 8.0
                            )
                        ),
                    )
            bad = check(grid(x[i:j]), y0[i:j], h[i : j - 1], T)
            if bad is None or not set(p + i for p in bad) <= set(w):
                over = None
            elif over is not None:
                over += len(bad)
        start = clock()
        repaired = rebuild(y0, t, h, T, intervals)
        row.update(
            obj=len(Z),
            raw=over,
            reconstructed=repaired,
            polish=clock() - start,
            max_residual=residual,
        )
    return row


def run(root, mode):
    assert mode in ("main", "extend", "unit")
    paths, tasks = data(root)
    out = root / "space15"
    todo = [(p, T, k, s) for (p, T), ks in tasks.items() for k in ks for s in (0, 1)]
    random.Random(1501).shuffle(todo)
    limit = 2.0
    if mode == "extend":
        test = read(out / "scip.csv")
        picked = set()
        for T in (10, 20):
            n, p = max((len(v), p) for (p, t), v in tasks.items() if t == T)
            picked.add((p, T, n // 2))
            for s in (0, 1):
                w = test[
                    (test.threshold == T)
                    & (test.strong == s)
                    & (test.status != "optimal")
                ].sort_values(["n", "path", "k"], ascending=[False, True, True])
                if len(w):
                    r = w.iloc[0]
                    picked.add((int(r.path), T, int(r.k)))
        todo = [z for z in todo if z[:3] in picked]
        limit = 15.0
    dest = out / ("scip" if mode == "main" else mode)
    dest.mkdir(exist_ok=True)
    # Warm-up uses an unrelated constructed path.
    solve(
        np.array([[0.0, 0.0], [24.0, 1.0], [0.0, 0.0]]),
        np.array([0.0, 0.1, 0.2]),
        [100000, 100000],
        10,
        1,
        1,
        1,
        mode == "unit",
    )
    rows = []
    for i, (p, T, k, s) in enumerate(todo):
        site, y, t, h = paths[p]
        file = dest / f"{p}_{T}_{k}_{s}.json"
        if not file.exists():
            res = solve(y, t, h, T, k, s, limit, mode == "unit")
            save(
                file,
                dict(
                    site=site,
                    path=p,
                    n=len(y),
                    threshold=T,
                    k=k,
                    strong=s,
                    seconds=limit,
                    **res,
                ),
            )
        import json

        rows.append(json.loads(file.read_bytes()))
        if (i + 1) % 10 == 0 or i + 1 == len(todo):
            print(
                "SCIP",
                i + 1,
                len(todo),
                pd.Series([r["status"] for r in rows]).value_counts().to_dict(),
                flush=True,
            )
    save(dest.with_suffix(".csv"), pd.DataFrame(rows))


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2])
