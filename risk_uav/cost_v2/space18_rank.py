"""Numerical fault checks only. Universal statements rely on the analytic proofs."""

from space16_data import np, pd, sys, Path, guard, save
from threadpoolctl import threadpool_limits


def mag(x):
    return np.linalg.norm(x, axis=-1)


def audit(r):
    k = r - 1
    a = 2 * np.pi * np.arange(k) / k
    u = np.c_[np.cos(a), np.sin(a)]
    X = np.cumsum(np.vstack((np.zeros((2, 2)), np.cumsum(u, axis=0))), axis=0)
    g = np.diff(np.vstack((np.zeros((2, 2)), u, np.zeros((2, 2)))), 2, axis=0)
    N = g / mag(g)[:, None]
    eye = np.eye(r + 1)
    Q = np.einsum("ij,ik->ijk", np.diff(eye, 2, axis=0), u).reshape(k, -1)
    R = np.einsum("ij,ik->ijk", eye, N).reshape(r + 1, -1)
    z = []
    mine = 1
    err = 0
    for p in range(r + 1):
        A = np.vstack((Q, np.delete(R, p, axis=0)))
        b = np.r_[-np.ones(k), np.ones(r)]
        x, _, rank, s = np.linalg.lstsq(A, b, rcond=None)
        assert rank == 2 * r - 1
        err = max(err, np.max(abs(A @ x - b)))
        mine = min(mine, s[-1])
        z.append(x.reshape(-1, 2))
    z = np.array(z)
    B = mag(z).max()
    e = 1 / (16 * (1 + B) ** 2)
    y = X + N * (1 + e / 2)
    Y = X + e * z
    dist = mag(Y - y)
    assert err < 1e-7
    off = dist[~np.eye(len(Y), dtype=bool)]
    jump = mag(np.diff(Y, axis=1))
    acc = mag(np.diff(Y, n=2, axis=1))
    assert (
        off.max() <= 1 + 1e-11
        and jump.max() < r
        and jump[:, [0, -1]].max() < 0.5
        and acc.max() <= 1 + 1e-11
    )
    return dict(
        r=r,
        systems=r + 1,
        rank=rank,
        sigma_min=mine,
        residual=err,
        B=B,
        lam=e,
        observed=off.max(),
        accel=acc.max(),
        turn=jump[:, [0, -1]].max(),
    )


def run(dest):
    guard(dest)
    with threadpool_limits(limits=1):
        z = pd.DataFrame([audit(r) for r in range(5, 41)])
    print(z.systems.sum(), z.residual.max(), z.lam.min())
    save(dest / "rank.csv", z)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
