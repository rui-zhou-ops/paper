"""19D. Input to solve is (method, coordinates, microsecond intervals) only."""

from time import perf_counter_ns as now
from math import isqrt, sqrt
from itertools import accumulate
from numba import njit
from space16_data import cone, stencils, norm, grid, UNIT, US, np
from space17_support import simple
import space18_force as force
from space18_extend import solve as extend, exact as extension_valid

V, A = 30, 8
LEVELS = (100000, 10000, 1000)
METHODS = ("D0", "D1", "D2", "D3", "D4", "D5")


def sq(v):
    return v[0] * v[0] + v[1] * v[1]


def ceil_radius(d2, den):
    a = isqrt(d2 * US**2) // den
    return a + (a * a * den * den < d2 * US**2)


def times(h):
    return np.array(list(accumulate(h, initial=0)), dtype=float) / US


@njit(cache=False)
def worst(y, t):
    # Proposal only. Never makes a pass/fail decision.
    best = 0.0
    first = middle = last = -1
    for i in range(len(y)):
        for k in range(i + 1, len(y)):
            H = t[k] - t[i]
            dx = y[k, 0] - y[i, 0]
            dy = y[k, 1] - y[i, 1]
            z = sqrt(dx * dx + dy * dy) - 30 * H
            if z > best:
                best = z
                first = i
                middle = -1
                last = k
            for j in range(i + 1, k):
                p = t[j] - t[i]
                u = y[j, 0] - y[i, 0] - p / H * dx
                v = y[j, 1] - y[i, 1] - p / H * dy
                z = sqrt(u * u + v * v) - 4 * p * (H - p)
                if z > best:
                    best = z
                    first = i
                    middle = j
                    last = k
    return first, middle, last


def proposal(y, h):
    return tuple(i for i in worst(y, times(h)) if i >= 0)


def transpose(a, b, h):
    g = [[0, 0] for i in range(len(h) + 1)]
    for i, (x, y) in enumerate(a):
        g[i][0] -= x
        g[i][1] -= y
        g[i + 1][0] += x
        g[i + 1][1] += y
    for i, ((x, y), l, r) in enumerate(zip(b, h, h[1:])):
        for j, c in ((i, r), (i + 1, -l - r), (i + 2, l)):
            g[j][0] += x * c
            g[j][1] += y * c
    return g


class IntegerProof:
    def __init__(self, y, h, mode="both"):
        self.h = h
        self.mode = mode
        self.D, self.y = force.coords(y)
        self.n = len(y)
        self.v = [(30 * p * UNIT) ** 2 for p in h]
        self.a = [(4 * p * q * (p + q) * UNIT) ** 2 for p, q in zip(h, h[1:])]

    def upper(self, x):
        # Re-evaluate every motion row and distance, even at omitted points.
        X = grid(x)
        h = self.h
        dx = [(u - x, v - y) for (x, y), (u, v) in zip(X, X[1:])]
        if self.mode != "turn" and any(sq(v) * US**2 > c for v, c in zip(dx, self.v)):
            return None
        if self.mode != "speed":
            for (x, y), (u, v), l, r, c in zip(dx, dx[1:], h, h[1:], self.a):
                if ((l * u - r * x) ** 2 + (l * v - r * y) ** 2) * US**4 > c:
                    return None
        D = self.D
        return [
            ((u * D - x * UNIT) ** 2 + (v * D - y * UNIT) ** 2)
            for (u, v), (x, y) in zip(X, self.y)
        ]

    def radius(self, d2):
        return ceil_radius(d2, self.D * UNIT)

    def rows(self, w):
        if w is None:
            return None
        h = self.h
        n = self.n
        scale = 10**24
        a = [(int(round(x * scale)), int(round(y * scale))) for x, y in w[: n - 1]]
        b = [
            (int(round(x * scale / (l + r))), int(round(y * scale / (l + r))))
            for (x, y), l, r in zip(w[n - 1 :], h, h[1:])
        ]
        assert len(a) == n - 1 and len(b) == max(0, n - 2)
        if self.mode == "turn":
            assert not any(map(sq, a))
        if self.mode == "speed":
            assert not any(map(sq, b))
        return a, b, transpose(a, b, h)

    def lower(self, rows, S):
        if rows is None or len(S) <= 1:
            return 0
        a, b, g = rows
        h = self.h
        if len(S) != self.n:
            assert self.mode == "both"
            # Shift all omitted atoms to the first selected atom using one prefix scan.
            mass = set(S)
            anchor = min(mass)
            gg = [[x, y] if i in mass else [0, 0] for i, (x, y) in enumerate(g)]
            gg[anchor][0] -= sum(x for x, y in gg)
            gg[anchor][1] -= sum(y for x, y in gg)
            u = v = 0
            aa = []
            for (x, y), (c, d), (r, s) in zip(a, g, gg):
                u += c - r
                v += d - s
                aa.append((x + u, y + v))
            a = aa
            g = transpose(a, b, h)
            assert g == gg and all(i in mass or z == [0, 0] for i, z in enumerate(g))

        def up(z):
            t = sq(z)
            r = isqrt(t)
            return r + int(r * r != t)

        M = sum(map(up, g))
        if not M:
            return 0
        dot = abs(sum(x * u + y * v for (x, y), (u, v) in zip(g, self.y)))
        cost = 30 * US * sum(t * up(z) for t, z in zip(h, a)) + 4 * sum(
            l * r * (l + r) * up(z) for z, l, r in zip(b, h, h[1:])
        )
        return max(0, (dot * US**2 - cost * self.D) // (M * self.D * US))


def analytic(y, h, S, stats):
    def completion(y, h, nm, i, k, z, W, D, Y, c, dx, dz):
        d = sqrt(dx * dx + dz * dz)
        anchors = np.array(
            [
                [(x + b * (dx / d)) / (2 * W), (v + b * (dz / d)) / (2 * W)]
                for x, v, b in z[i : k + 1]
            ]
        )
        for slack in (1e-6, 1e-8):
            stats["ext"] += 1
            free = extend(y, h, i, k, anchors, slack)
            zz = z[:]
            for idx, (x, v) in free:
                zz[idx] = (round(float(x) * (2 * W)), round(float(v) * (2 * W)), 0)
            if extension_valid(h, zz, W, D, Y, c, dx, dz):
                return "extended"
        return "outside"

    return force.verify(y, h, S, completion)


def top(y, h, w):
    if w is None:
        return tuple(range(min(4, len(y))))
    B, _ = stencils(np.array(h) / US, 30, 8)
    return tuple(sorted(map(int, np.argsort(-norm(B.T @ w), kind="stable")[:4])))


def attempt(proof, y, S, stats):
    n = len(y)
    gone = tuple(sorted(set(range(n)) - set(S)))
    for slack in (1e-8, 1e-7, 1e-6, 1e-5):
        stats["attempt"] += 1
        x, _, _, _, w = cone(y, proof.h, 30, 8, gone, slack=slack)
        if w is not None:
            stats["full" if not gone else "sub"] += 1
        d2 = proof.upper(x)
        if d2 is None:
            stats["bad"] += 1
            continue
        rows = proof.rows(w)
        l = proof.lower(rows, S)
        u = proof.radius(max(d2[i] for i in S))
        U = proof.radius(max(d2))
        assert 0 <= l <= u <= U
        return l, u, U, d2, rows, w
    return None


def solve(tag, y, h):
    start = now()
    n = len(y)
    assert tag in METHODS and n and n == len(h) + 1
    full = tuple(range(n))
    stats = dict(full=0, sub=0, ext=0, bad=0, attempt=0)
    events = {}
    route = "-"
    cap = None
    best = 10**100
    first4 = None

    def record(S, L, U, used, reason, rows=None):
        # The lower bound is for the output support, the upper for the entire grid.
        assert L <= U
        eligible = [k for k in LEVELS if k not in events and U - L < k]
        if not eligible:
            return
        options = [(len(S), tuple(sorted(S)), L)]
        if (
            tag in ("D3", "D4")
            and reason == "active"
            and rows is not None
            and len(S) < n
        ):
            ranked = sorted(S, key=lambda i: (-sq(rows[2][i]), i))
            for j in range(2, len(S)):
                q = tuple(sorted(ranked[:j]))
                l = proof.lower(rows, q)
                assert l <= U
                options.append((j, q, l))
        if reason in ("active", "analytic") and tag in ("D3", "D4"):
            options.append((0, (), 0))
        for k in eligible:
            size, q, l = min((z for z in options if U - z[2] < k), key=lambda a: a[0])
            events[k] = dict(
                S=q,
                L=l,
                U=U,
                size=size,
                used=used,
                why=reason,
                **stats,
                ns=now() - start
            )

    def finish():
        end = now() - start
        for k in LEVELS:
            if k not in events:
                events[k] = dict(
                    S=[], L=-1, U=-1, size=n, used=n, why="unresolved", **stats, ns=end
                )
        events[1000]["ns"] = end
        return dict(route=route, cap=cap, first4=first4, events=events)

    if tag == "D4":
        D, Y = force.coords(y)
        S = () if force.raw(Y, h, D) else proposal(y, h)
        route, nm = analytic(y, h, S, stats)
        if route in ("pair", "triple", "extended", "zero"):
            if route == "zero":
                S = ()
            cap = tuple(sorted(S))
            record(
                S, nm // 1000, (nm + 1 + 999) // 1000 if S else 0, len(S), "analytic"
            )
            return finish()
        if not S:
            S = (0, n - 1)
    proof = IntegerProof(y, h)
    if tag == "D0" or tag == "D5":
        z = attempt(proof, y, full, stats)
        if z is None:
            return finish()
        l, u, U, d2, rows, w = z
        if tag == "D0":
            record(full, l, U, n, "direct")
            return finish()
        S = top(y, h, w)
        cap = S
        if S == full:
            record(full, l, U, n, "four")
        else:
            q = attempt(proof, y, S, stats)
            if q is not None:
                record(S, q[0], min(U, q[2]), len(S), "four")
        record(full, l, U, n, "reuse")
        return finish()
    if tag == "D1":
        S = tuple(map(int, np.linspace(0, n - 1, min(n, 4)).round()))
    elif tag == "D2":
        S = simple(y, h) if n > 4 else full
    elif tag == "D3":
        S = (0, n - 1) if n > 1 else (0,)
    adaptive = tag in ("D3", "D4")
    budget = min(n, max(4, isqrt(n - 1) + 1))
    while True:
        if len(S) <= 4:
            cap = S
        z = attempt(proof, y, S, stats)
        if z is None:
            break
        l, u, U, d2, rows, w = z
        best = min(best, U)
        record(S, l, best, len(S), "active" if adaptive else "four", rows)
        if len(S) <= 4:
            first4 = (l, u, best, now() - start)
        if 1000 in events:
            return finish()
        if not adaptive or len(S) >= budget:
            break
        p = max((i for i in full if i not in S), key=d2.__getitem__)
        S = tuple(sorted((*S, p)))
    z = attempt(proof, y, full, stats)
    if z is not None:
        record(full, z[0], min(best, z[2]), n, "fallback")
    return finish()
