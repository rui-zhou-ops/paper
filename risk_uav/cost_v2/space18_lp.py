"""Independent LP on a projected axis, not using the formulas as constraints."""

from space18_alternate import data, lifted, rad, F, combinations
from space16_data import np, save, guard, pd, sys, Path
from scipy.optimize import linprog
from functools import lru_cache
from threadpoolctl import threadpool_limits


@lru_cache(maxsize=128)
def model(n):
    Z = np.eye(n)
    H = np.vstack((Z, -Z))
    W = np.vstack((np.diff(H[:n], axis=0), np.diff(H[:n], n=2, axis=0)))
    c = np.r_[np.zeros(n), 1.0]
    A = np.c_[np.vstack((W, -W)), np.zeros(2 * len(W))]
    b = np.tile(np.r_[np.full(n - 1, 300.0), np.full(n - 2, 8.0)], 2)
    return c, A, b, Z


def solve(y, S):
    c, A, b, Z = model(len(y))
    G = Z[list(S)]
    d = np.asarray(y, dtype=float)[list(S)]
    H = np.c_[np.vstack((G, -G)), -np.ones(len(d) * 2)]
    ans = linprog(
        c,
        A_ub=np.vstack((A, H)),
        b_ub=np.r_[b, d, -d],
        bounds=[(None, None)] * len(y) + [(0, None)],
        method="highs-ds",
    )
    assert ans.success and np.isfinite(ans.fun)
    return ans.fun


def run(dest):
    guard(dest)
    rows = []
    with threadpool_limits(limits=1):
        for n in range(3, 13):
            m = (n - 1) // 2
            y = data(n)
            for r in range(1, n + 1):
                a = [solve(y, s) for s in combinations(range(n), r)]
                rows.append(
                    dict(
                        n=n,
                        r=r,
                        threshold_cm=0,
                        kind="max",
                        cases=len(a),
                        lp=max(a),
                        target=float(rad(m, r)),
                    )
                )
        for n in [11, 12, 25, 26, 99, 100]:
            m = (n - 1) // 2
            for t in [1000, 2000]:
                for r in [3, 4, 5, 10, 35]:
                    if m < r - 1:
                        continue
                    y = lifted(n, r, t)
                    rows.append(
                        dict(
                            n=n,
                            r=r,
                            threshold_cm=t,
                            kind="lift",
                            cases=1,
                            lp=solve(y, range(n)),
                            target=float(t + rad(m, n) - rad(m, r)),
                        )
                    )
    z = pd.DataFrame(rows)
    z["error_cm"] = (z.lp - z.target).abs()
    assert z.error_cm.max() < 1e-7
    save(dest / "scalar_lp.csv", z)
    print(z.groupby("kind").agg({"cases": "sum", "error_cm": "max"}))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
