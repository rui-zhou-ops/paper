"""Search for consecutive obstructions. Only exact witness replay establishes a lower bound."""

from space16_data import *
from itertools import combinations
import json, time
from functools import lru_cache


def operator(r):
    e = np.eye(r + 1)
    return np.vstack((np.diff(e, axis=0), np.diff(e, n=2, axis=0)))


class Chain:
    def __init__(self, r, k, t, mode="linear", sets=None, alpha=0.08, v=3.0):
        n = k * r + 1
        self.r, self.t, self.k, self.n, self.mode = r, t, k, n, mode
        self.B = operator(r)
        self.alpha, self.v = alpha, v
        rows = []
        cols = []
        vals = []
        radii = []

        def add(R, points):
            for i, c in points:
                rows.append(len(radii))
                cols.append(i)
                vals.append(c)
            radii.append(R)

        add(1e-8, [(0, 1.0)])
        self.sets = list(sets if sets is not None else combinations(range(n), r))
        self.blocks = []
        m = n
        for S in self.sets:
            L = S[-1] - S[0] + 1
            self.blocks.append((m, L))
            if mode == "linear":
                add(v, [(m + 1, 1)])
                for j in S:
                    add(t, [(m, 1), (m + 1, j - S[0]), (j, -1)])
                m += 2
            elif mode == "grid":
                for j in S:
                    add(t, [(m + j - S[0], 1), (j, -1)])
                for j in range(m, m + L - 1):
                    add(v, [(j, -1), (j + 1, 1)])
                for j in range(m, m + L - 2):
                    add(alpha, [(j, 1), (j + 1, -2), (j + 2, 1)])
                m += L
            else:
                raise ValueError(mode)
        M = sp.coo_matrix((vals, (rows, cols)), shape=(len(radii), m))
        A = sp.kron(M, np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]]))
        B = sp.hstack((A, sp.coo_matrix((A.shape[0], 1))))
        self.base = np.c_[radii, np.zeros((len(radii), 2))].ravel()
        self.rowidx = np.tile(np.arange(k), (r + 1) * 2).reshape(-1, k).T.ravel()
        self.colidx = (
            np.arange((r + 1) * 2)[None, :] + np.arange(k)[:, None] * 2 * r
        ).ravel()
        extra = sp.coo_matrix(
            (
                np.ones(len(self.rowidx) + k),
                (np.r_[self.rowidx, np.arange(k)], np.r_[self.colidx, [2 * m] * k]),
            ),
            shape=(k, 2 * m + 1),
        )
        self.mat = sp.vstack((B, extra), format="csc")
        self.mat.sort_indices()
        self.ix = np.flatnonzero(self.mat.indices >= len(self.base))
        self.pieces = []
        self.yidx = np.arange(r + 1) + np.arange(k)[:, None] * r
        self.solver = None
        self.m = m
        self.cones = [cb.SecondOrderConeT(3)] * len(radii) + [cb.NonnegativeConeT(k)]
        self.q = np.r_[np.zeros(m * 2), -1.0]
        self.settings = cb.DefaultSettings()
        self.settings.verbose = False
        self.settings.max_threads = 1
        self.settings.presolve_enable = False
        for attr in ("tol_gap_rel", "tol_gap_abs", "tol_feas"):
            setattr(self.settings, attr, 1e-9)

    def solve(self, w):
        g = self.B.T @ w
        N = norm(g).sum(axis=1)
        g = g / N[:, None, None]
        penalty = (
            self.v * norm(w[:, : self.r]).sum(axis=1)
            + self.alpha * norm(w[:, self.r :]).sum(axis=1)
        ) / N
        j = self.ix
        col = np.repeat(np.arange(2 * self.m + 1), np.diff(self.mat.indptr))[
            j[: -self.k]
        ]
        row = self.mat.indices[j[: -self.k]] - len(self.base)
        self.mat.data[j[: -self.k]] = -g.reshape(self.k, -1)[
            row, col - 2 * self.r * row
        ]
        b = np.r_[self.base, -penalty - self.t]
        if self.solver is None:
            self.solver = cb.DefaultSolver(
                sp.csc_matrix((len(self.q), len(self.q))),
                self.q,
                self.mat,
                b,
                self.cones,
                self.settings,
            )
        else:
            self.solver.update(A=self.mat, b=b)
        z = self.solver.solve()
        if "Solved" not in str(z.status):
            return None
        x = np.array(z.x[:-1]).reshape(-1, 2)
        y = x[: self.n]
        vals = (g * y[self.yidx]).sum(axis=(1, 2)) - self.t - penalty
        assert abs(vals.min() - z.x[-1]) < 1e-4
        return vals.min(), x, vals, np.array(z.z[-self.k :])

    def paths(self, x):
        out = []
        for S, (m, L) in zip(self.sets, self.blocks):
            if self.mode == "linear":
                z = x[m] + np.arange(L)[:, None] * x[m + 1]
            else:
                z = x[m : m + L]
            out.append(z)
        return out

    def step(self, y):
        W = []
        for a in y[self.yidx]:
            q, lo, hi, status, w = cone(
                a, [100000] * self.r, self.v * 10, self.alpha * 100
            )
            if w is None:
                return None
            w[self.r :] *= 0.5
            g = self.B.T @ w
            W.append(w * np.sign((g * a).sum()) / norm(g).sum())
        return np.array(W)

    def iterate(self, w, steps=20):
        best = None
        for it in range(steps):
            z = self.solve(w)
            if z is None:
                break
            val, x, vs, weights = z
            if best is not None and val < best["val"] + 2e-7:
                break
            best = dict(
                r=self.r,
                t=self.t,
                k=self.k,
                mode=self.mode,
                alpha=self.alpha,
                v=self.v,
                it=it,
                val=val,
                w=w.tolist(),
                y=x[: self.n].tolist(),
                weights=weights.tolist(),
            )
            w = self.step(x[: self.n])
            if w is None:
                break
        return best


def initial(r, k, t, trial):
    rng = np.random.default_rng(72681 + trial)
    vec = []
    old = json.loads((HERE / "results/space17/witnesses.json").read_bytes())
    templates = [
        np.array(z["w"]) / 1e16
        for z in old
        if z["r"] == r and z["n"] == r + 1 and z["t"] == t
    ]
    for i in range(k):
        if trial % 8 == 7:
            w = np.vstack((np.zeros((r, 2)), rng.standard_normal((r - 1, 2))))
        else:
            w = templates[int(trial % 8 == 6) if r == 5 else int(trial % 8 != 6)].copy()
            if (trial % 8 in (0, 1, 4, 6) and i % 2) or (
                trial % 8 in (5,) and rng.random() < 0.5
            ):
                w[:r] = -w[:r][::-1]
                w[r:] = w[r:][::-1]
            if trial % 8 in (1, 2, 4) and i % 2:
                w[:, 0] *= -1
            if trial > 7 or trial % 8 in (1, 2, 3, 4, 5):
                p = rng.random() * np.pi * 2
                w = w @ np.array([[np.cos(p), np.sin(p)], [-np.sin(p), np.cos(p)]])
            if trial > 15:
                w[r:] += rng.standard_normal((r - 1, 2)) * rng.uniform(0, 0.12)
        vec.append(w)
    return np.array(vec)


def run(base, r, k, t, mode, trials, steps, start):
    guard(base)
    solver = Chain(r, k, t, mode)
    print("problem", r, k, t, mode, solver.mat.shape, flush=True)
    best = -999
    tic = time.perf_counter()
    for i in range(start, start + trials):
        ans = solver.iterate(initial(r, k, t, i), steps)
        if ans is None:
            print(i, "solver failure", flush=True)
            continue
        if ans["val"] > best:
            best = ans["val"]
            print(
                "best",
                i,
                best,
                ans["it"],
                round(time.perf_counter() - tic, 2),
                flush=True,
            )
        ans["trial"] = i
        save(base / f"chain_{r}_{k}_{t}_{mode}_{i}.json", ans)
    print("done", round(time.perf_counter() - tic, 2), flush=True)


if __name__ == "__main__":
    a = sys.argv
    run(Path(a[1]), int(a[2]), int(a[3]), int(a[4]), a[5], *map(int, a[6:]))
