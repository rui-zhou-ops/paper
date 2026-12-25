"""Frozen input and configurable minimax cones. All vehicle-level outputs stay local."""

from space15_data import (
    load,
    hashed,
    LOCK,
    np,
    pd,
    Path,
    sys,
    read,
    save,
    DEV,
    guard,
    HERE,
)
from space7_bound import stencils, norm
from space14_primal import grid, UNIT, US, inside
import clarabel as cb
from scipy import sparse as sp

PUB = HERE / "results/space16"
SETTINGS = [(30, 8)] + [
    (v, a) for v in [20, 30, 40] for a in [4, 8, 12] if (v, a) != (30, 8)
]


def radii(v, a):
    if (v, a) != (30, 8):
        return [1000, 2000]
    return sorted(
        {500, 1500}
        | {i + j for i in [1000, 2000] for j in [0, -100, -50, -10, -1, 1, 10, 50, 100]}
    )


def paths(root):
    for name in ["space2/observations.csv", "space5/positions.csv"]:
        assert hashed(root / name) == LOCK[name]
    guard(root / "space16")
    _, u = load(root / "space2", root / "space5")
    assert set(u.site) == set(DEV) and len(u) == 58946 and u.path.nunique() == 1141
    for p, g in u.groupby("path"):
        h = list(map(int, np.diff(g.stamp.to_numpy())))
        assert all(x > 0 for x in h)
        yield int(p), g.site.iloc[0], int(g.obj.nunique() > 1), g[
            ["tx", "ty"]
        ].to_numpy(), h


def cone(y, h, V, A, Z=(), slack=1e-7):
    n = len(y)
    keep = np.ones(n, bool)
    keep[list(Z)] = False
    if keep.sum() <= 1:
        x = np.tile(y[keep][0] if keep.any() else y[0], (n, 1))
        return x, 0.0, 0.0, "constant", None
    B, r = stencils(np.array(h) / US, V, A)
    if np.all(norm(B @ y) <= r * (1 - slack)):
        return y, 0.0, 0.0, "direct", None
    yc = y - y[0]
    k = int(keep.sum())
    M = sp.vstack([sp.eye(n, format="csr")[keep], B])
    J = sp.kron(-M, sp.eye(2), format="coo")
    mat = sp.csc_matrix(
        (
            np.r_[-np.ones(k), J.data],
            (
                np.r_[np.arange(k) * 3, J.row // 2 * 3 + 1 + J.row % 2],
                np.r_[np.full(k, 2 * n), J.col],
            ),
        ),
        shape=(3 * (k + len(r)), 2 * n + 1),
    )
    b = np.column_stack(
        [np.r_[np.zeros(k), r], np.vstack([-yc[keep], np.zeros((len(r), 2))])]
    ).ravel()
    s = cb.DefaultSettings()
    s.verbose = False
    s.max_threads = 1
    s.tol_gap_abs = s.tol_gap_rel = s.tol_feas = 1e-9
    z = cb.DefaultSolver(
        sp.csc_matrix((2 * n + 1, 2 * n + 1)),
        np.r_[np.zeros(2 * n), 1.0],
        mat,
        b,
        [cb.SecondOrderConeT(3)] * (k + len(r)),
        s,
    ).solve()
    x = np.array(z.x[:-1]).reshape(n, 2)
    w = np.array(z.z).reshape(-1, 3)[k:, 1:]
    g = B.T @ w
    den = norm(g[keep]).sum()
    # This numerical lower bound is used only when all observations are active.
    lo = (
        max(0.0, (abs((yc * g).sum()) - r @ norm(w)) / den)
        if not len(Z) and den
        else 0.0
    )
    mu = x.mean(0)
    q = mu + (x - mu) / (max(1.0, (norm(B @ x) / r).max()) * (1 + slack)) + y[0]
    hi = norm((q - y)[keep]).max()
    assert np.isfinite(hi) and hi >= lo - 1e-6
    return q, lo, hi, str(z.status), w


def score(x, y, h, V, A, T, units=100):
    # T in integer units (default centimetres), x on the 10^-10 m grid, binary64 targets taken exactly.
    q = grid(x)
    delta = [[v - u for u, v in zip(a, b)] for a, b in zip(q, q[1:])]
    if any(not inside([p * US for p in b], V * l * UNIT) for b, l in zip(delta, h)):
        return None
    for a, b, l, r in zip(delta, delta[1:], h, h[1:]):
        if not inside(
            [2 * (l * v - r * u) * US**2 for u, v in zip(a, b)],
            A * l * r * (l + r) * UNIT,
        ):
            return None
    bad = []
    for i, (u, ref) in enumerate(zip(q, y)):
        pairs = [float(a).as_integer_ratio() for a in ref]
        D = max(d for p, d in pairs)
        if not inside(
            [a * D - p * (D // d) * UNIT for a, (p, d) in zip(u, pairs)],
            T * (UNIT // units) * D,
        ):
            bad.append(i)
    return tuple(bad)


def run(root):
    records = list(paths(root))
    for V, A in SETTINGS:
        dst = root / "space16" / f"continuous_{V}_{A}.csv"
        if dst.exists():
            continue
        rows = []
        for p, site, mixed, y, h in records:
            q, l, u, status, _ = cone(y, h, V, A)
            # Certify the smallest successful grid threshold and reuse by monotonicity.
            T = next((t for t in radii(V, A) if u <= t / 100), None)
            if T is not None:
                assert score(q, y, h, V, A, T) == (), (p, V, A, T)
            rows.append(
                dict(
                    site=site,
                    path=p,
                    mixed=mixed,
                    n=len(y),
                    v=V,
                    a=A,
                    lo=l,
                    hi=u,
                    status=status,
                    first=T or 99999,
                )
            )
        df = pd.DataFrame(rows)
        save(dst, df)
        print(
            V,
            A,
            df.lo.max(),
            df.hi.max(),
            (df.hi - df.lo).max(),
            (df["first"] > 1000).sum(),
            flush=True,
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
