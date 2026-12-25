"""Rebuild achievable paths on a rational grid, independently recheck integer inequalities."""

from functools import lru_cache
import warnings
from space7_opt import load, Path, np, pd, sys, save, guard, read
from space7_count import incidence
from space7_bound import stencils, kron, eye, vstack, linprog, OptimizeWarning
from space14_prefix import reach
from space14_bounds import P

UNIT = 10**10
US = 10**6


def inside(q, r):
    return sum(a * a for a in q) <= r * r


def check(q, y, h, T):
    # q is a list of Python integer pairs. Positions q/UNIT, h in microseconds.
    assert len(q) == len(y) == len(h) + 1 and all(d > 0 for d in h)
    bad = []
    for i, (x, ref) in enumerate(zip(q, y)):
        pairs = [float(r).as_integer_ratio() for r in ref]
        d = max(p[1] for p in pairs)
        assert all(d % v == 0 for _, v in pairs)
        if not inside(
            [a * d - u * (d // v) * UNIT for a, (u, v) in zip(x, pairs)], T * UNIT * d
        ):
            bad.append(i)
    delta = [[v - u for u, v in zip(x, z)] for x, z in zip(q, q[1:])]
    for b, l in zip(delta, h):
        if not inside([v * US for v in b], 30 * l * UNIT):
            return None
    for a, b, l, r in zip(delta, delta[1:], h, h[1:]):
        if not inside(
            [(l * v - r * u) * US**2 for u, v in zip(a, b)], 4 * l * r * (l + r) * UNIT
        ):
            return None
    return tuple(bad)


def grid(x):
    return [tuple(int(round(float(p) * UNIT)) for p in row) for row in x]


def candidates(y, t, T, z, baseline):
    n = len(y)
    yield grid(baseline)
    keep = np.ones(n, bool)
    keep[list(z)] = False
    if not keep.any():
        keep[0] = True
    yield grid(np.tile(y[keep].mean(0), (n, 1)))
    if keep.sum() <= 1:
        return
    X = np.column_stack([np.ones(n), t])
    yield grid(X @ np.linalg.lstsq(X[keep], y[keep], rcond=None)[0])
    origin = y[0]
    B, r = stencils(np.diff(t), 30.0, 8.0)
    H = vstack([eye(n, format="csr")[keep], B], format="csr")
    C = np.vstack(((y - origin)[keep], np.zeros((len(r), 2))))
    for k in [8, 16, 32, 64, 128, 256, 512]:
        theta = 2 * np.pi * np.arange(k) / k
        d = np.column_stack([np.cos(theta), np.sin(theta)])
        rad = np.r_[np.full(keep.sum(), T - 1e-5), r * (1 - 1e-6)] * np.cos(np.pi / k)
        mat = kron(H, d, format="csr")
        rhs = (C @ d.T + rad[:, None]).ravel()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", OptimizeWarning)
            a = linprog(
                np.zeros(2 * n),
                mat,
                rhs,
                bounds=(None, None),
                method="highs",
                options={"threads": 1},
            )
        if a.x is not None:
            yield grid(a.x.reshape(n, 2) + origin)


def run(prior, risk, out):
    guard(out)
    _, u = load(prior, risk)
    table = read(out / "full.csv")
    target = {
        (int(p), int(T)): list(map(int, a.lower))
        for (p, T), a in table.groupby(["path", "threshold"])
    }
    certs = {}
    fails = []
    rows = []
    for p, g in u.groupby("path"):
        y = g[["tx", "ty"]].to_numpy()
        v = g[["K_x", "K_y"]].to_numpy()
        h = list(map(int, np.diff(g.stamp.to_numpy())))
        t = (g.stamp.to_numpy() - g.stamp.iloc[0]) / 1e6
        n = len(y)

        @lru_cache(None)
        def build(i, j, z, T):
            for q in candidates(
                y[i:j], t[i:j] - t[i], T, tuple(p - i for p in z), v[i:j]
            ):
                bad = check(q, y[i:j], h[i : j - 1], T)
                if bad is not None and len(bad) <= len(z):
                    return q, len(bad)
            return None

        for T in (10, 20):
            key = (int(p), T)
            profile = target.get(key, [0])
            if len(profile) > 1:
                M = incidence(y, t, T)
                E = [tuple(map(int, M[r].indices)) for r in range(M.shape[0])]
                plans = reach(n, E, len(profile) - 1, profile[0])
            else:
                plans = [(0, ((0, n, ()),))]
            for k, wanted in enumerate(profile):
                score, parts = plans[k]
                assert (
                    score == wanted
                    and len(parts) <= k + 1
                    and parts[0][0] == 0
                    and parts[-1][1] == n
                )
                assert all(a[1] == b[0] for a, b in zip(parts, parts[1:]))
                chunks = []
                count = 0
                for i, j, z in parts:
                    piece = build(i, j, z, T)
                    if piece is None:
                        print("unresolved", p, T, k, i, j, z, flush=True)
                        fails.append([int(p), T, k, i, j, list(z)])
                        break
                    q, bad = piece
                    chunks.append(q)
                    count += bad
                ok = len(chunks) == len(parts)
                if ok:
                    assert count == wanted
                    certs[f"{p}/{T}/{k}"] = chunks
                rows.append(
                    dict(
                        threshold=T, verified=int(ok), total=1, positions=n if ok else 0
                    )
                )
        build.cache_clear()
    save(out / "solutions.json", dict(unit=UNIT, solutions=certs, unresolved=fails))
    d = pd.DataFrame(rows).groupby("threshold").sum().reset_index()
    print(d)
    if not fails:
        save(P / "primal.csv", d)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
