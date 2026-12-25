"""Reuse original unit-circle model and preceding candidate solution across budgets."""

from space15_scip import solve, build, optimize
from space15_data import data, edges, exact_edges, clock, np, pd, sys, Path, save
import random


def run(root):
    paths, tasks = data(root)
    solve(
        np.array([[0.0, 0.0], [24.0, 1.0], [0.0, 0.0]]),
        np.array([0.0, 0.1, 0.2]),
        [100000] * 2,
        10,
        1,
        1,
        1,
        True,
    )
    rows = []
    for rep in range(3):
        order = list(tasks)
        random.Random(1517 + rep).shuffle(order)
        for p, T in order:
            site, y, t, h = paths[p]
            ks = tasks[p, T]
            begin = clock()
            E = edges(y, t, T)
            exact_edges(y, h, T, E)
            state = build(y, t, T, max(ks), 1, 15.0, True, E)
            m, _, _, _, budget = state
            vars0 = list(m.getVars(transformed=False))
            prev = None
            for k in ks:
                if k:
                    m.freeTransform()
                m.chgRhs(budget, float(k))
                if prev is not None and m.getNSols() == 0:
                    x = m.createOrigSol()
                    for q, v in zip(vars0, prev):
                        m.setSolVal(x, q, v)
                    m.addSol(x)
                stored = m.getNSols()
                row = optimize(y, t, h, T, k, state, begin, clock())
                prev = (
                    None
                    if not m.getNSols()
                    else [m.getSolVal(m.getBestSol(), q) for q in vars0]
                )
                if k == ks[-1]:
                    m.freeProb()
                elapsed = clock() - begin
                rows.append(
                    dict(
                        rep=rep,
                        site=site,
                        path=p,
                        threshold=T,
                        k=k,
                        elapsed=elapsed,
                        stored=stored,
                        **row
                    )
                )
                begin = clock()
        print(rep, len(rows), sum(r["elapsed"] for r in rows), flush=True)
    save(root / "space15/reuse.csv", pd.DataFrame(rows))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
