"""Only frozen matched development paths. No label or sensor source reads."""

import os

for key in [
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "OMP_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "RAYON_NUM_THREADS",
]:
    os.environ[key] = "1"
from space7_opt import load, Path, read, save, hashed, np, pd, HERE, DEV, guard, sys
from space7_count import incidence
from space14_primal import check, grid, candidates
from time import perf_counter as clock
from fractions import Fraction as F
from space14_audit import verify

PUB = HERE / "results/space15"
LOCK = {
    "space2/observations.csv": "cf4f80c23505108c037c97447a64f920230b41b209ca0c45817195f629bfa9f8",
    "space5/positions.csv": "1a8fd897cba50a20aefca1cd788140ef2c0c30bf09c43c567b8389b970767175",
    "space7/tight.csv": "e7bc26cd884a9aac232b149f9b19f0c70db3dca6e4458c01057b8096dfbecedb",
    "space14/full.csv": "c425d9fc52b1ae20d6ff0c5678343e3282b8ea82d9b644b1212a07433b4e1dc5",
}


def data(root):
    for f, d in LOCK.items():
        assert hashed(root / f) == d, f
    guard(root / "space15")
    _, u = load(root / "space2", root / "space5")
    curves = read(root / "space14/full.csv")
    assert set(u.site) == set(DEV) and len(curves) == 121
    paths = {}
    for p, g in u.groupby("path"):
        stamp = g.stamp.to_numpy()
        assert stamp.dtype.kind in "iu"
        h = list(map(int, np.diff(stamp)))
        paths[int(p)] = (
            g.site.iloc[0],
            g[["tx", "ty"]].to_numpy(),
            (stamp - stamp[0]) / 1e6,
            h,
        )
    # A list of tasks only. Neither labels nor objectives are passed to the optimizers.
    tasks = {
        (int(p), int(T)): list(map(int, a.k))
        for (p, T), a in curves.groupby(["path", "threshold"])
    }
    assert all(v == list(range(len(v))) for v in tasks.values()) and len(tasks) == 33
    return paths, tasks


def edges(y, t, T):
    M = incidence(y, t, T)
    return [tuple(map(int, M.indices[i:j])) for i, j in zip(M.indptr, M.indptr[1:])]


def exact_edges(y, h, T, E):
    from itertools import accumulate

    centers = [tuple(map(F, xy)) for xy in y]
    time = [F(v, 10**6) for v in accumulate(h, initial=0)]
    for e in E:
        verify(centers, time, e, int(T))


def rebuild(y, t, h, T, parts):
    # Given binary decisions only, no previous coordinates or archived solution.
    total = 0
    for i, j, z in parts:
        sub = y[i:j]
        skip = set(p - i for p in z)
        for q in candidates(sub, t[i:j] - t[i], T, sorted(skip), sub):
            w = check(q, sub, h[i : j - 1], T)
            if w is not None and set(w) <= skip:
                total += len(w)
                break
        else:
            return None
    return total


def parts(n, cuts, Z):
    a = [0] + sorted(cuts) + [n]
    return [(i, j, tuple(p for p in Z if i <= p < j)) for i, j in zip(a, a[1:])]
