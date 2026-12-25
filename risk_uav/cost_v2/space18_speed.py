"""Checked segment feasibility with optional one-sided filters.
Floating computations propose witnesses only. No prior answers used by any classifier.
"""

from space16_front import cone, score, separate, np, US, F
import clarabel as cb
from scipy import sparse as sp
from collections import Counter
from math import isqrt

V = 30
A = 8
MODES = ("direct", "reuse", "line", "screen", "four")


class Template:
    """Full minimax cone. Cache symbolic pattern by length within one method and pass."""

    def __init__(self, n):
        m = 3 * n - 3
        # Sparse linear map of positions, first difference and barycentric residual.
        j = np.arange(n)
        x = n + j[:-1]
        y = 2 * n - 1 + j[:-2]
        rows = np.concatenate((j, x, x, y, y, y))
        cols = np.concatenate((j, j[:-1], j[1:], j[:-2], j[1:-1], j[2:]))
        val = np.concatenate(
            (
                -np.ones(n),
                np.ones(n - 1),
                -np.ones(n - 1),
                -0.5 * np.ones(n - 2),
                np.ones(n - 2),
                -0.5 * np.ones(n - 2),
            )
        )
        self.mat = sp.csc_matrix(
            (
                np.r_[val, val, -np.ones(n)],
                (
                    np.r_[3 * rows + 1, 3 * rows + 2, 3 * j],
                    np.r_[2 * cols, 2 * cols + 1, [2 * n] * n],
                ),
            ),
            shape=(3 * m, 2 * n + 1),
        )
        self.mat.sort_indices()
        i = self.mat.indices // 3
        c = np.repeat(np.arange(2 * n + 1), np.diff(self.mat.indptr)) // 2
        self.left = np.flatnonzero((i >= 2 * n - 1) & (c == i - (2 * n - 1)))
        self.right = np.flatnonzero((i >= 2 * n - 1) & (c == i - (2 * n - 1) + 2))
        self.b = np.zeros((m, 3))
        self.cones = [cb.SecondOrderConeT(3)] * m
        self.s = None
        self.n = n

    def solve(self, y, h):
        n = self.n
        b = self.b
        b[:n, 1:] = y[0] - y
        dt = np.array(h) / US
        b[n : 2 * n - 1, 0] = V * dt
        l, r = dt[:-1], dt[1:]
        b[2 * n - 1 :, 0] = A * 0.5 * l * r
        lm = r / (l + r)
        rm = l / (l + r)
        self.mat.data[self.left] = -lm.repeat(2)
        self.mat.data[self.right] = -rm.repeat(2)
        if self.s is None:
            s = cb.DefaultSettings()
            s.verbose = False
            s.max_threads = 1
            s.presolve_enable = False
            s.tol_gap_abs = s.tol_gap_rel = s.tol_feas = 1e-9
            self.s = cb.DefaultSolver(
                sp.csc_matrix((2 * n + 1, 2 * n + 1)),
                np.r_[np.zeros(2 * n), 1.0],
                self.mat,
                b.ravel(),
                self.cones,
                s,
            )
        else:
            self.s.update(A=self.mat, b=b.ravel())
        a = self.s.solve()
        z = np.array(a.x[:-1]).reshape(n, 2)
        w = np.array(a.z).reshape(-1, 3)[n:, 1:]
        # For upper witnesses, scale the output into the motion constraints.
        q = lm[:, None] * z[:-2] - z[1:-1] + rm[:, None] * z[2:]
        vals = np.vstack((np.diff(z, axis=0), q))
        ratio = max(1.0, np.max(np.linalg.norm(vals, axis=1) / b[n:, 0]))
        mu = z.mean(0)
        return mu + (z - mu) / (ratio * (1 + 1e-8)) + y[0], float(a.x[-1]), w


def full(y, h, T, cache, stats, old=False):
    if len(y) == 1:
        stats["single"] += 1
        return True
    stats["whole"] += 1
    if not old:
        n = len(y)
        if n not in cache:
            cache[n] = Template(n)
        stats["solves"] += 1
        q, v, w = cache[n].solve(y, h)
        if v <= T / US and score(q, y, h, V, A, T, US) == ():
            return True
        if separate(y, h, V, A, T, (), w, US):
            return False
        stats["retry"] += 1
    for slack in (1e-8, 1e-7, 1e-6, 1e-5):
        q, lo, u, status, w = cone(y, h, V, A, slack=slack)
        if status != "direct":
            stats["solves"] += 1
        if u <= T / US + 1e-6 and score(q, y, h, V, A, T, US) == ():
            return True
        if separate(y, h, V, A, T, (), w, US):
            return False
    raise RuntimeError(("unresolved", len(y), T, lo, u))


def small(y, h, T, S, stats):
    # A local problem can reject the full problem. Local success is inconclusive.
    a, b = min(S), max(S)
    if b - a + 1 <= len(S):
        return False
    gone = tuple(i - a for i in range(a, b + 1) if i not in S)
    y, h = y[a : b + 1], h[a:b]
    _, _, u, status, w = cone(y, h, V, A, gone, slack=1e-8)
    stats["local"] += 1
    if status != "direct":
        stats["solves"] += 1
    return u > T / US and separate(y, h, V, A, T, gone, w, US)


def exact_curve(y, tt, T, c, b, a):
    # t in integer microseconds. Coefficients are proposed on a 10^(-8) SI grid.
    G = 10**8
    c, b, a = ([int(round(float(v) * G)) for v in z] for z in (c, b, a))
    if sum(k * k for k in a) > (G * A) ** 2:
        return False
    for u in (tt[0], tt[-1]):
        if sum((v * US + k * u) ** 2 for v, k in zip(b, a)) > (G * V * US) ** 2:
            return False
    u0 = 2 * G * US * US
    m = 2 * US * US
    ux, uy = m * c[0], m * c[1]
    vx, vy = 2 * US * b[0], 2 * US * b[1]
    r = 2 * G * US * T
    for u, (px, py) in zip(tt, y):
        qx = ux + u * (vx + u * a[0])
        qy = uy + u * (vy + u * a[1])
        x, dx = float(px).as_integer_ratio()
        z, dz = float(py).as_integer_ratio()
        D = max(dx, dz)
        if (qx * D - x * (D // dx) * u0) ** 2 + (qy * D - z * (D // dz) * u0) ** 2 > (
            r * D
        ) ** 2:
            return False
    return True


def fit(y, tt, T, degree):
    # Deterministic one-shot fit, no optimisation across failed cases.
    t = np.asarray(tt, dtype=float) / US
    if degree == 1:
        u = t - t.mean()
        b = (u @ y) / (u @ u)
        b = b / max(1.0, np.linalg.norm(b) / (V - 1e-6))
        c = y.mean(0) - b * t.mean()
        a = np.zeros(2)
        pred = c + t[:, None] * b
    else:
        dm = np.column_stack((np.ones(len(y)), t, t * t * 0.5))
        c, b, a = np.linalg.lstsq(dm, y, rcond=None)[0]
        a = a / max(1.0, np.linalg.norm(a) / (A - 1e-6))
        k = max(
            1.0,
            np.linalg.norm(b + a * t[0]) / (V - 1e-6),
            np.linalg.norm(b + a * t[-1]) / (V - 1e-6),
        )
        b, a = b / k, a / k
        motion = t[:, None] * (b + 0.5 * t[:, None] * a)
        c = (y - motion).mean(0)
        pred = c + motion
    if np.max(np.sum((pred - y) ** 2, axis=1)) > (T / US) ** 2 + 1e-9:
        return False
    return exact_curve(y, tt, T, c, b, a)


def exact_lower(y, tt, T, S):
    i, k = S[0], S[-1]
    a = [F(float(v)) for v in y[i]]
    b = [F(float(v)) for v in y[k]]
    dt = tt[k] - tt[i]
    if len(S) == 2:
        diff = [u - v for u, v in zip(a, b)]
        rad = F(2 * T + V * dt, US)
    else:
        j = S[1]
        p, q = tt[j] - tt[i], tt[k] - tt[j]
        diff = [(q * u + p * v) / dt - F(float(z)) for u, v, z in zip(a, b, y[j])]
        rad = F(2 * T, US) + F(A * p * q, 2 * US**2)
    return sum(a * a for a in diff) > rad * rad


def screen(y, tt, T, quad):
    # All pairs, and sparse triples. Missing a conflict only triggers a full solve.
    n = len(y)
    t = np.asarray(tt, dtype=float) / US
    i, k = np.triu_indices(n, 1)
    Vio = np.linalg.norm(y[k] - y[i], axis=1) - V * (t[k] - t[i])
    best = int(Vio.argmax())
    e = (int(i[best]), int(k[best]))
    if Vio[best] > 2 * T / US and exact_lower(y, tt, T, e):
        return "pair", ()
    if n == 2:
        return None, ()
    # Triples with equal observation lag or spanning the full interval.
    u = np.arange(1, n - 1)
    left = [np.zeros_like(u)]
    mid = [u]
    right = [np.full_like(u, n - 1)]
    d = 1
    while 2 * d < n:
        a = np.arange(n - 2 * d)
        left.append(a)
        mid.append(a + d)
        right.append(a + 2 * d)
        d *= 2
    m, l, r = map(np.concatenate, [mid, left, right])
    p, q = t[m] - t[l], t[r] - t[m]
    dist = (
        np.linalg.norm(
            y[m] - (q[:, None] * y[l] + p[:, None] * y[r]) / (p + q)[:, None], axis=1
        )
        - 0.5 * A * p * q
    )
    j = int(dist.argmax())
    S = (int(l[j]), int(m[j]), int(r[j]))
    if dist[j] > 2 * T / US and exact_lower(y, tt, T, S):
        return "triple", ()
    if not quad or n <= 4:
        return None, ()
    chosen = list(S if dist[j] >= Vio[best] else e)
    for a in e if len(chosen) == 3 else S:
        if a not in chosen and len(chosen) < 4:
            chosen.append(a)
    for a in np.argsort(-dist, kind="stable"):
        if len(chosen) == 4:
            break
        for b in (l[a], m[a], r[a]):
            if int(b) not in chosen and len(chosen) < 4:
                chosen.append(int(b))
    assert len(chosen) == 4
    return None, tuple(sorted(chosen))


class Engine:
    def __init__(self, mode):
        assert mode in MODES
        self.mode = mode
        self.templates = {}
        self.stats = Counter()

    def decide(self, y, h, T):
        stats = self.stats
        stats["calls"] += 1
        mode = self.mode
        if mode in ("direct", "reuse") or len(y) < 2:
            return full(y, h, T, self.templates, stats, mode == "direct")
        tt = [0] + np.cumsum(h, dtype=np.int64).tolist()
        center = tt[-1] // 2
        tt = [v - center for v in tt]
        if fit(y, tt, T, 1):
            stats["affine"] += 1
            return True
        if mode != "line":
            tag, S = screen(y, tt, T, mode == "four")
            if tag:
                stats[tag] += 1
                return False
            if len(y) >= 3 and fit(y, tt, T, 2):
                stats["quadratic"] += 1
                return True
            if S and small(y, h, T, S, stats):
                stats["witness"] += 1
                return False
        return full(y, h, T, self.templates, stats)

    def cuts(self, y, h, T):
        n = len(y)
        i = 0
        cuts = []
        while i < n:
            if self.decide(y[i:], h[i:], T):
                break
            a, b = i + 1, n
            while b - a > 1:
                m = (a + b) // 2
                if self.decide(y[i:m], h[i : m - 1], T):
                    a = m
                else:
                    b = m
            cuts.append(a)
            i = a
        return tuple(cuts)
