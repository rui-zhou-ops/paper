"""Integer covering, complete interval DP and prefix DP on the same edges."""

from space15_data import (
    data,
    edges,
    exact_edges,
    clock,
    np,
    pd,
    Path,
    sys,
    save,
    read,
    parts,
    rebuild,
)
from space15_kernel import schedule
from space14_audit import brute_dp
from space14_prefix import reach
import tracemalloc, warnings, random, gc
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import csr_matrix


def integer(n, E, ks):
    # index n+i means cut after point i
    rows = [list(e) + list(range(n + e[0], n + e[-1])) for e in E] + [
        list(range(n, 2 * n - 1))
    ]
    A = csr_matrix(
        (
            np.ones(sum(map(len, rows))),
            np.concatenate(rows),
            np.cumsum([0] + list(map(len, rows))),
        ),
        shape=(len(rows), 2 * n - 1),
    )
    objective = np.r_[np.ones(n), np.zeros(n - 1)]
    lb = np.r_[np.ones(len(E)), -np.inf]
    result = []
    for k in ks:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            ans = milp(
                objective,
                integrality=1,
                bounds=Bounds(0, 1),
                constraints=LinearConstraint(A, lb, np.r_[np.full(len(E), np.inf), k]),
                options=dict(threads=1, mip_rel_gap=0, time_limit=10.0),
            )
        if not ans.success:
            raise ValueError(ans.message)
        Z = np.flatnonzero(ans.x[:n] > 0.5)
        C = np.flatnonzero(ans.x[n:] > 0.5) + 1
        assert abs(ans.fun - len(Z)) < 1e-6
        result.append((len(Z), parts(n, C, Z)))
    return result


def audit(n, E, k, p):
    b, seq = p
    assert seq[0][0] == 0 and seq[-1][1] == n and len(seq) <= k + 1
    assert all(a[1] == v[0] for a, v in zip(seq, seq[1:]))
    assert b == sum(len(z) for _, _, z in seq)
    for i, j, z in seq:
        assert i < j and all(i <= a < j for a in z)
        assert all(any(v in z for v in e) for e in E if e[0] >= i and e[-1] < j)


def peak(fn):
    gc.collect()
    tracemalloc.start()
    fn()
    v = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return v


def measure(paths, tasks):
    rows = []
    for rep in range(5):
        order = list(tasks)
        random.Random(1515 + rep).shuffle(order)
        for a, (p, T) in enumerate(order):
            site, y, t, h = paths[p]
            n = len(t)
            ks = tasks[p, T]
            c = ks[-1]
            mid = c // 2
            s = clock()
            E = edges(y, t, T)
            edge_time = clock() - s
            s = clock()
            exact_edges(y, h, T, E)
            exact = clock() - s
            methods = ["prefix", "interval", "milp"]
            rot = (a + rep) % 3
            for method in methods[rot:] + methods[:rot]:
                for scope in ["all", "single"]:
                    stats = {}
                    budgets = ks if scope == "all" else [mid]
                    s = clock()
                    if method == "milp":
                        plans = integer(n, E, budgets)
                    else:
                        allplans = schedule(n, E, budgets[-1], method, stats)
                        plans = [allplans[k] for k in budgets]
                    core = clock() - s
                    costs = []
                    for k, plan in zip(budgets, plans):
                        s = clock()
                        audit(n, E, k, plan)
                        w = rebuild(y, t, h, T, plan[1])
                        dt = clock() - s
                        costs.append((k, plan[0], w, dt))
                    for k, b, w, dt in costs:
                        rows.append(
                            dict(
                                rep=rep,
                                method=method,
                                scope=scope,
                                path=p,
                                site=site,
                                threshold=T,
                                k=k,
                                n=n,
                                ne=len(E),
                                density=len(E) / n,
                                edge=edge_time,
                                rational=exact,
                                core=core,
                                verify=dt,
                                lower=b,
                                upper=w,
                                **stats
                            )
                        )
        print("complete", rep + 1, len(rows), flush=True)
    return pd.DataFrame(rows)


def run(root):
    paths, tasks = data(root)
    out = root / "space15"
    for method in ["prefix", "interval", "milp"]:
        if method == "milp":
            integer(3, [(0, 1), (1, 2)], [0, 1, 2])
        else:
            schedule(3, [(0, 1), (1, 2)], 2, method)
    df = measure(paths, tasks)
    save(out / "combo.csv", df)
    print(
        df.groupby(["method", "scope"]).agg(
            {"upper": "count", "lower": "size", "verify": "sum"}
        )
    )
    extra = []
    for (p, T), ks in tasks.items():
        site, y, t, h = paths[p]
        E = edges(y, t, T)
        n = len(y)
        c = ks[-1]
        ref = schedule(n, E, c, "prefix")
        m = ref[0][0]
        r = [v[0] for v in ref]
        assert r == brute_dp(n, E, c, m) == [v[0] for v in reach(n, E, c, m)]
        for name in ["prefix", "interval", "milp"]:
            fn = lambda: (
                schedule(n, E, c, name) if name != "milp" else integer(n, E, ks)
            )
            extra.append(
                dict(path=p, threshold=T, method=name, n=n, python_bytes=peak(fn))
            )
    save(out / "memory.csv", pd.DataFrame(extra))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
