"""Certificate for the best maximum error on a path at its matched timestamps.
Only diagnostics use reference observations. This is not a trajectory predictor.
"""

import warnings
import numpy as np
from scipy.sparse import eye, kron, hstack, vstack, csr_matrix, diags
from scipy.optimize import linprog, OptimizeWarning


def norm(y):
    return np.linalg.norm(y, axis=-1)


def stencils(h, v, a):
    n = len(h) + 1
    rows = diags(
        [-np.ones(n - 1), np.ones(n - 1)], [0, 1], shape=(n - 1, n), format="csr"
    )
    b = v * h
    if n >= 3:
        l, r = h[:-1], h[1:]
        bary = diags(
            [r / (l + r), -np.ones(n - 2), l / (l + r)],
            [0, 1, 2],
            shape=(n - 2, n),
            format="csr",
        )
        rows = vstack([rows, bary], format="csr")
        b = np.r_[b, 0.5 * a * l * r]
    return rows, b


def certify(y, t, v=30.0, a=8.0, steps=4):
    # B p contains displacements and deviations from linear interpolation.
    y = np.asarray(y, float) - y[0]
    n = len(y)
    assert len(t) == n and np.all(np.diff(t) > 0)
    if n == 1:
        return 0.0, 0.0, 0, 0, 0.0
    B, r = stencils(np.diff(t), v, a)
    if np.all(norm(B @ y) <= r):
        return 0.0, 0.0, 0, 0, 0.0
    M = vstack((eye(n, format="csr"), B), format="csr")
    z = np.vstack([y, np.zeros((len(r), 2))])
    idx = np.repeat(np.arange(M.shape[0]), 8)
    theta = np.arange(8) * np.pi / 4
    ray = np.tile(np.column_stack([np.cos(theta), np.sin(theta)]), (M.shape[0], 1))
    # Include empirical directions for collinear motions and large jumps.
    vectors = np.vstack((y - y.mean(0), B @ y))
    extra = np.flatnonzero(norm(vectors) > 1e-9)
    unit = vectors[extra] / norm(vectors[extra])[:, None]
    ray = np.vstack((ray, unit, -unit))
    idx = np.r_[idx, extra, extra]
    objective = np.zeros(n * 2 + 1)
    objective[-1] = 1.0
    lo = 0.0
    hi = norm(y - y.mean(0)).max()
    maxviol = 0.0
    code = 0
    for it in range(1, steps + 1):
        coords = kron(M, eye(2), format="csr")
        J = csr_matrix(
            (
                ray.ravel(),
                (
                    np.repeat(np.arange(len(idx)), 2),
                    np.column_stack([2 * idx, 2 * idx + 1]).ravel(),
                ),
            ),
            shape=(len(idx), 2 * M.shape[0]),
        )
        mat = hstack(
            [J @ coords, csr_matrix(-(idx < n).astype(float)[:, None])], format="csr"
        )
        rhs = np.sum(z[idx] * ray, axis=1) + np.r_[np.zeros(n), r][idx]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", OptimizeWarning)
            ans = linprog(
                objective,
                mat,
                rhs,
                bounds=(None, None),
                method="highs",
                options={"threads": 1, "time_limit": 25.0},
            )
        if not ans.success:
            code = ans.status
            break
        x = ans.x[:-1].reshape(n, 2)
        # Any vector of multipliers yields an analytical lower bound. No dual
        # feasibility or polygon approximation is needed for this recheck.
        mult = np.zeros_like(z)
        np.add.at(mult, idx, (-ans.ineqlin.marginals)[:, None] * ray)
        w = mult[n:]
        h = B.T @ w
        den = norm(h).sum()
        if den > 1e-10:
            lb = (abs(np.sum(y * h)) - r @ norm(w)) / den
            lo = max(lo, lb)
        # Shrinking about a common centre enforces the true Euclidean limits.
        center = x.mean(0)
        k = max(1.0, np.max(norm(B @ x) / r)) * (1 + 1e-10)
        xf = center + (x - center) / k
        viol = np.max(norm(B @ xf) - r)
        maxviol = max(maxviol, viol)
        assert viol < 1e-7
        hi = min(hi, norm(xf - y).max())
        assert lo <= hi + 1e-6
        if hi - lo < 1e-5:
            break
        # Refine the polygon for violated Euclidean inequalities.
        diff = M @ x - z
        sizes = norm(diff)
        lim = np.r_[np.full(n, ans.fun), r]
        new = np.flatnonzero((sizes > lim + 1e-8) & (sizes > 1e-10))
        if not len(new):
            break
        idx = np.r_[idx, new]
        ray = np.vstack([ray, diff[new] / sizes[new, None]])
    return max(0.0, lo - 1e-7), hi + 1e-7, it, code, maxviol


def check():
    for angle in (0, 0.38, 1.24):
        d = np.array([np.cos(angle), np.sin(angle)])
        t = np.array([0.0, 0.1])
        y = np.array([0.0, 25.0])[:, None] * d + [2000.0, 3000.0]
        l, r, *_ = certify(y, t)
        assert l <= 11 + 1e-7 and l > 10.999 and r >= 11 - 1e-7, (l, r)
        t = np.array([0.0, 0.1, 0.2])
        y = np.array([0.0, 12.0, 0.0])[:, None] * d + [2000.0, 3000.0]
        l, r, *_ = certify(y, t)
        assert l <= 5.98 + 1e-7 and l > 5.979 and r >= 5.98 - 1e-7, (l, r)
    print("Pair and triple certificates enclose the analytical optima.")


if __name__ == "__main__":
    check()
