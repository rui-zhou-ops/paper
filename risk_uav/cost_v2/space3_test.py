"""Deterministic numerical checks, no SPD data or additional study samples."""

import numpy as np
import pandas as pd
from space3_motion import PathSystem, norm


def verify():
    rng = np.random.default_rng(251)
    paths = np.repeat(np.arange(6), [1, 2, 3, 6, 22, 67])
    dt = rng.choice([20001, 80000, 100000, 119999, 200000], size=len(paths))
    t = dt.cumsum()
    tab = pd.DataFrame({"path": paths, "stamp": t})
    op = PathSystem(tab)
    x = rng.normal(size=(len(paths), 2))
    scale = rng.uniform(0.5, 4, len(x))
    s = t / 1e6
    linear = s[:, None] * [1.0, -2.0]
    quad = 0.5 * linear * s[:, None]
    assert np.allclose(op.diff(linear, op.D1), [1.0, -2.0])
    assert np.allclose(op.diff(quad, op.D2), [1.0, -2.0])
    assert np.max(abs(op.diff(linear, op.D2))) < 1e-9
    # Independent dense finite differences
    i = np.flatnonzero(np.diff(paths) == 0)
    j = np.flatnonzero((np.diff(paths)[1:] == 0) & (np.diff(paths)[:-1] == 0))
    mat = np.eye(len(x))
    V = np.diff(mat, axis=0) / np.diff(s)[:, None]
    A = 2 * np.diff(V, axis=0) / (s[2:] - s[:-2])[:, None]
    D = V[i].T @ V[i] / 400 + A[j].T @ A[j] / 9
    z, _ = op.fit(x, scale)
    w = 1 / scale**2
    dense = np.linalg.solve(D + np.diag(w), w[:, None] * x)
    assert norm(z - dense).max() < 1e-7
    z, state = op.fit(x, scale, robust=True, tol=1e-9)
    assert state["converged"]
    w = w / np.sqrt(1 + (norm(z - x) / scale / 1.5) ** 2)
    assert np.max(abs(D @ z + w[:, None] * (z - x))) < 1e-6
    assert np.allclose(x[0], z[0])
    delta = rng.normal(size=(6, 2)) * 500
    other = op.fit(x + delta[paths], scale, robust=True, tol=1e-9)[0]
    assert norm(other - delta[paths] - z).max() < 1e-7
    for k in np.unique(paths):
        g = paths == k
        local = PathSystem(tab[g]).fit(x[g], scale[g], robust=True, tol=1e-9)[0]
        assert norm(local - z[g]).max() < 1e-6
        assert norm(np.sum((w[:, None] * (z - x))[g], axis=0)) < 1e-6
    print(
        "Dense solve, irregular derivatives, paths, stationarity and translation verified"
    )


if __name__ == "__main__":
    verify()
