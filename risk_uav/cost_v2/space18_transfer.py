"""Sufficient and necessary tests of an approximation TOOL, not of the true radius gap."""

from space18_helly import *
from space16_data import np, pd, save, sys, paths, guard, Path
from space18_grids import packing
from collections import Counter
from scipy.optimize import linprog
from threadpoolctl import threadpool_limits

delta = F(1, 10)
SCALE = 10**11


def rnd(x):
    return F(round(float(x) * SCALE), SCALE)


def build(h):
    H = [F(a, U) for a in h]
    t = [0] + list(accumulate(H))
    B = [A * (a + b) / 2 for a, b in zip(H, H[1:])]
    P = [[F(0) for _ in range(6)] for _ in range(4)]
    for j, (a, b) in enumerate(zip(H, H[1:])):
        P[j][j : j + 3] = [1 / a, 1 / a + 1 / b, 1 / b]
    return H, t, B, P


def dot(x, y):
    return sum(a * b for a, b in zip(x, y))


def necessary(h, return_dual=False):
    # With rho >= 0 the inequalities -G rho <= 2*error - f are necessary
    # by comparing the same line with the two endpoints.
    H, t, B, P = build(h)
    L = t[-1]
    accel = min(A, 2 * V / max(L - H[0], L - H[-1]))
    functions = [accel * i * (L - i) / 2 for i in t[1:-1]]
    G = [[1 - i / L] + [int(i == j) for j in t[1:-1]] + [i / L] for i in t[1:-1]]
    A0 = np.array(
        [row + [F(0)] for row in P] + [[-v for v in row] + [-2] for row in G], float
    )
    b = np.array(B + [-v for v in functions], float)
    z = linprog([0] * 6 + [1], A_ub=A0, b_ub=b, method="highs-ds")
    if return_dual:
        assert z.success
        return [F(max(0, -v)).limit_denominator(10**7) for v in z.ineqlin.marginals]
    if not z.success or z.fun <= 0.1:
        return False
    # A proposed nonnegative combination only. Account for every rounding residual.
    w = [max(F(0), rnd(-x)) for x in z.ineqlin.marginals]
    u, y = w[:4], w[4:]
    if not sum(y):
        return False
    loss = F(0)
    for i in range(6):
        bound = min(b / row[i] for row, b in zip(P, B) if row[i])
        r = dot(y, [row[i] for row in G]) - dot(u, [row[i] for row in P])
        loss += max(0, r) * bound
    return dot(y, functions) - dot(u, B) - loss > 2 * delta * sum(y)


def test_upper(h, lam, p, w):
    # Linear maps are specified on differences of velocities, pre-scaled by B.
    H, t, B, P = build(h)
    if min(lam) < 0 or sum(lam) != 1:
        return False
    rho = []
    arr = []
    dep = []
    for i, x in enumerate(t):
        r = [
            (max(x - z, 0) - x * sum(lam[j + 1 :])) * B[j] - p[j] - w[i][j]
            for j, z in enumerate(t[1:-1])
        ]
        if sum(map(abs, r)) > delta:
            return False
        rho.append(sum(map(abs, w[i])))
        c = [0] + [v / b for v, b in zip(w[i], B)] + [0]
        # Velocity coefficients on U are c[k]-c[k+1].
        if any(
            u == 0 and ((a < b and i > 0) or (a > b and i < 5))
            for a, b, u in zip(c, c[1:], lam)
        ):
            return False
        v = [(a - b) / u for a, b, u in zip(c, c[1:], lam) if u]
        arr.append(max(0, -min(v)))
        dep.append(max(0, max(v)))
    return all(dot(row, rho) <= b for row, b in zip(P, B)) and all(
        dep[i] + arr[i + 1] <= a for i, a in enumerate(H)
    )


def rational_vertex(M, b, slack, n):
    # Keep independent nearly tight rows. This is a proposal, then test the original constraints.
    B = {}
    for ix in np.argsort(abs(slack), kind="stable"):
        if len(B) >= n:
            break
        row = {j: F(x) for j, x in enumerate(M[ix]) if x}
        r = F(b[ix])
        while row:
            j = min(row)
            a = row.pop(j)
            if j not in B:
                B[j] = ({k: x / a for k, x in row.items()}, r / a)
                break
            v, p = B[j]
            r -= a * p
            for k, x in v.items():
                y = row.get(k, 0) - a * x
                if not y:
                    row.pop(k, None)
                else:
                    row[k] = y
    assert len(B) == n
    values = [0] * n
    for j in reversed(range(n)):
        v, p = B[j]
        values[j] = p - sum(x * values[k] for k, x in v.items())
    return values


def LP(h, share, polish=False, vertex=False):
    H, t, B, P = build(h)
    # 5 lambda, 4 offset, 24 w, 24 |w|, 24 |residual|, e
    n = 82
    if polish:
        I = np.array([[F(int(i == j)) for j in range(n)] for i in range(n)], object)
        num = F
        share = list(map(lambda x: F(str(x)), share))
        dtype = object
    else:
        I = np.eye(n)
        num = dtype = float
    lam = I[:5]
    p = I[5:9]
    w = I[9:33].reshape(6, 4, n)
    W = I[33:57].reshape(6, 4, n)
    R = I[57:81].reshape(6, 4, n)
    D = []
    d = []

    def block(M, b=0):
        M = M.reshape(-1, n)
        D.append(M)
        d.append(np.full(len(M), num(b), dtype=dtype))

    for row, b in zip(P, B):
        block(np.array(row, dtype) @ W.sum(axis=1), b)
    block(w - W)
    block(-w - W)
    for i, x in enumerate(t):
        block(R[i].sum(axis=0) - I[-1])
        for j, y in enumerate(t[1:-1]):
            l = lam[j + 1 :].sum(axis=0) * num(x * B[j]) + p[j] + w[i, j]
            block(l - R[i, j], max(x - y, 0) * B[j])
            block(-l - R[i, j], -max(x - y, 0) * B[j])
        C = np.vstack(
            [
                np.zeros(n, dtype=dtype),
                w[i] / np.array(B, dtype)[:, None],
                np.zeros(n, dtype=dtype),
            ]
        )
        k = C[:-1] - C[1:]
        if i > 0:
            block(-k - num(share[i - 1] * H[i - 1]) * lam)
        if i < 5:
            block(k - num((1 - share[i]) * H[i]) * lam)
    M = np.vstack(D)
    b = np.hstack(d)
    z = linprog(
        np.array(I[-1], float),
        A_ub=np.array(M, float),
        b_ub=np.array(b, float),
        A_eq=[np.array(lam.sum(axis=0), float)],
        b_eq=[1],
        bounds=[(0, None)] * 5 + [(None, None)] * (n - 5),
        method="highs-ds",
        options=(
            {"primal_feasibility_tolerance": 1e-10, "dual_feasibility_tolerance": 1e-10}
            if polish
            else None
        ),
    )
    if polish:
        if not z.success:
            return False
        Z = rational_vertex(
            np.vstack((lam.sum(axis=0), lam, M)),
            [1] + [0] * 5 + list(b),
            np.r_[0, z.x[:5], z.slack],
            n,
        )
        point = (Z[:5], Z[5:9], [Z[i : i + 4] for i in range(9, 33, 4)])
        return point if vertex else test_upper(h, *point)
    if not z.success or z.fun >= 0.1:
        return False
    # Convex mix with the raw chord to move away from rounding errors.
    lam = [max(0, rnd(x)) for x in z.x[:5]]
    lam = [x / sum(lam) for x in lam]
    for tau in [F(1, 1000000), F(1, 10000)]:
        a = [x * (1 - tau) + tau * g / t[-1] for x, g in zip(lam, H)]
        p = [rnd(x) * (1 - tau) for x in z.x[5:9]]
        w = [[rnd(x) * (1 - tau) for x in row] for row in z.x[9:33].reshape(6, 4)]
        if test_upper(h, a, p, w):
            return True
    return False


@lru_cache(maxsize=10000)
def classify(h):
    if six(h)[-1]:
        return "given"
    if necessary(h):
        return "excluded"
    for share in [
        (0.2, 0.8, 0.5, 0.2, 0.8),
        (0.1, 0.9, 0.5, 0.1, 0.9),
        (0.5, 0.5, 0.5, 0.5, 0.5),
        (0.1, 0.9, 0.4, 0.1, 0.9),
        (0.1, 0.9, 0.6, 0.1, 0.9),
        (0.25, 0.6, 0.5, 0.4, 0.75),
    ]:
        if LP(h, share):
            return "covered"
    for share in [
        (0.2, 0.8, 0.5, 0.2, 0.8),
        (0.1, 0.9, 0.5, 0.1, 0.9),
        (0.5, 0.5, 0.5, 0.5, 0.5),
        (0.25, 0.6, 0.5, 0.4, 0.75),
    ]:
        if LP(h, share, True):
            return "rational"
    return "open"


def run(root, folder):
    guard(folder)
    groups = {}
    with threadpool_limits(limits=1):
        for _, s, _, y, h in paths(root):
            n = len(y)
            row = groups.setdefault(s, Counter())
            flags = [classify(tuple(h[i : i + 5])) for i in range(n - 5)]
            row.update(flags)
            row["cuts_known"] += packing(n, [x == "given" for x in flags])
            row["cuts_new"] += packing(
                n, [x in ("given", "covered", "rational") for x in flags]
            )
            row["cuts_optimistic"] += packing(n, [x != "excluded" for x in flags])
    groups["all"] = sum(groups.values(), Counter())
    z = pd.DataFrame(
        [
            dict(
                site=s,
                **{
                    a: v[a]
                    for a in [
                        "given",
                        "covered",
                        "rational",
                        "excluded",
                        "open",
                        "cuts_known",
                        "cuts_new",
                        "cuts_optimistic",
                    ]
                }
            )
            for s, v in sorted(groups.items())
        ]
    )
    assert z.given.iloc[-1] == 51011 and z.cuts_known.iloc[-1] == 9280
    save(folder / "time_lp.csv", z)
    print(z.to_string(index=False))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
