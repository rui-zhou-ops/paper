"""Robust motion estimation with rotating observation axes. Two position unknowns per time."""

from space3_motion import PathSystem, solveh_banded, norm, np, pd


def axes(u):
    assert np.abs(norm(u) - 1).max() < 1.0e-7
    u = u / norm(u)[:, None]
    return np.stack([u, np.column_stack((-u[:, 1], u[:, 0]))], axis=1)


def projected(errors, ray):
    return np.einsum("nij,nj->ni", ray, errors)


def constraint_matrix(op, n, wt, speed, acc):
    idx = op.j
    reg = op.normal(n, idx, [f * np.sqrt(wt) / acc for f in op.D2[1]])
    if speed:
        reg += op.V / speed**2
    b = np.zeros((5, 2 * n))
    b[::2] = np.repeat(reg, 2, axis=1)
    return b


def solve(
    op,
    y,
    u,
    long,
    short,
    weight=1.0,
    speed=0.0,
    acc=3.0,
    independent=False,
    limit=240,
    tol=1e-6,
    check=False,
):
    ray = axes(u)
    origin = y[op.start]
    obs = y - origin
    precision = np.column_stack((1 / long**2, 1 / short**2))
    assert np.isfinite(precision).all() and (precision > 0).all()
    mat = constraint_matrix(op, len(y), weight, speed, acc)

    def score(x):
        z = projected(x - obs, ray) ** 2 * precision
        if not independent:
            z = z.sum(axis=1, keepdims=True)
        a = np.sqrt(1 + z / 2.25)
        cost = (z / (a + 1)).sum()
        cost += 0.5 * np.sum(weight * norm(op.diff(x, op.D2)) ** 2) / acc**2
        if speed:
            cost += 0.5 * np.sum(op.diff(x, op.D1) ** 2) / speed**2
        return cost, precision / a

    x = obs.copy()
    init, w = score(x)
    last = init
    for it in range(1, limit + 1):
        b = mat.copy()
        wx, wy = ray[:, :, 0], ray[:, :, 1]
        xx = (w * wx * wx).sum(axis=1)
        xy = (w * wx * wy).sum(axis=1)
        yy = (w * wy * wy).sum(axis=1)
        b[0, 0::2] += xx
        b[0, 1::2] += yy
        b[1, 0::2] += xy
        f = np.empty_like(obs)
        f[:, 0] = xx * obs[:, 0] + xy * obs[:, 1]
        f[:, 1] = xy * obs[:, 0] + yy * obs[:, 1]
        z = solveh_banded(b, f.ravel(), lower=True).reshape(-1, 2)
        if check:
            # Form the actual Cartesian design, independent of band indexing.
            n = len(y)
            dense = np.zeros((2 * n, 2 * n))
            for i in range(n):
                dense[2 * i : 2 * i + 2, 2 * i : 2 * i + 2] = (
                    ray[i].T @ np.diag(w[i]) @ ray[i]
                )
            rhs = dense @ obs.ravel()
            for (idx, coefs), value, fac in [(op.D1, speed, 1.0), (op.D2, acc, weight)]:
                if not value:
                    continue
                rows = np.zeros((len(idx), n))
                for k, c in enumerate(coefs):
                    rows[np.arange(len(idx)), idx + k] = c
                rows *= np.sqrt(np.broadcast_to(fac, len(idx)))[:, None] / value
                dense += np.kron(rows.T @ rows, np.eye(2))
            ref = np.linalg.solve(dense, rhs)
            assert np.max(abs(z.ravel() - ref)) < 1e-6
        step = norm(x - z).max()
        x = z
        val, w = score(x)
        assert val <= last + 1e-9 * max(1, last)
        last = val
        if step < tol:
            break
    return x + origin, dict(
        converged=bool(step < tol),
        iterations=it,
        initial=init,
        final=last,
        delta=step,
        acc=acc,
        speed=speed,
        independent=independent,
    )


def check():
    rng = np.random.default_rng(9)
    t = pd.DataFrame(
        dict(
            path=np.repeat([1, 2, 3, 4], [1, 4, 2, 6]),
            stamp=np.cumsum(rng.integers(60000, 190000, 13)),
        )
    )
    y = rng.normal(size=(13, 2)) * 1.5
    s = rng.uniform(0.8, 2, 13)
    q = rng.uniform(0.2, 0.7, 13)
    u = rng.normal(size=y.shape)
    u /= norm(u)[:, None]
    op = PathSystem(t)
    rotation = np.array([[0.6, 0.8], [-0.8, 0.6]])
    trans = np.array([3600.0, -8400.0])
    for independent in [True, False]:
        for speed in [0, 20]:
            kw = dict(
                independent=independent,
                speed=speed,
                weight=rng.uniform(0.8, 1.2, len(op.j)),
                tol=1e-8,
            )
            z, st = solve(op, y, u, s, q, **kw, check=True)
            r, sr = solve(op, y @ rotation + trans, u @ rotation, s, q, **kw)
            assert (
                st["converged"]
                and sr["converged"]
                and norm(r - (z @ rotation + trans)).max() < 1.0e-6
            )
            assert norm(z[0] - y[0]) < 1.0e-8
    print("Dense systems, rotations, translation, singleton and separated paths OK.")


if __name__ == "__main__":
    check()
