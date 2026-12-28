"""19G timed algorithms. No stored templates, past solutions or path metadata."""

from space19f_algo import run as previous, width, key
from space19e_algo import closed, now, np, sp, cb, IntegerProof, sq, US
from space19d_algo import njit
from itertools import combinations, accumulate
from math import sqrt

METHODS = ("D0", "G6", "F1", "G4", "A2", "G7", "F2", "G5")


@njit(cache=False)
def first(y, t, cut):
    n = len(y)
    for l in range(1, n):
        for i in range(n - l):
            k = i + l
            x, z = y[k, 0] - y[i, 0], y[k, 1] - y[i, 1]
            if x * x + z * z >= (30 * (t[k] - t[i]) + cut) ** 2:
                return i, -1, k
    for l in range(2, n):
        for i in range(n - l):
            k = i + l
            H = t[k] - t[i]
            x, z = (y[k, 0] - y[i, 0]) / H, (y[k, 1] - y[i, 1]) / H
            for j in range(i + 1, k):
                p = t[j] - t[i]
                c = y[j, 0] - y[i, 0] - p * x
                d = y[j, 1] - y[i, 1] - p * z
                if c * c + d * d >= (4 * p * (t[k] - t[j]) + cut) ** 2:
                    return i, j, k
    return -1, -1, -1


@njit(cache=False)
def columns(y, h, keep):
    n = len(y)
    k = len(keep)
    s = 2 * n + 1
    m = k + 2 * n - 3
    idx = np.full(n, -1, np.int32)
    b = np.zeros(3 * m)
    for j in range(k):
        i = keep[j]
        idx[i] = j
        for a in range(2):
            b[3 * j + a + 1] = y[0, a] - y[i, a]
    for i in range(n - 1):
        b[3 * (k + i)] = 30 * h[i]
    for i in range(n - 2):
        b[3 * (k + n - 1 + i)] = 4 * h[i] * h[i + 1]
    count = 3 * k + 4 * (n - 1) + 6 * (n - 2)
    data = np.empty(count)
    row = np.empty(count, np.int32)
    ptr = np.empty(s + 1, np.int32)
    p = 0
    for i in range(n):
        for a in range(2):
            ptr[2 * i + a] = p
            if idx[i] >= 0:
                data[p] = -1
                row[p] = 3 * idx[i] + 1 + a
                p += 1
            if i > 0:
                data[p] = -1
                row[p] = 3 * (k + i - 1) + 1 + a
                p += 1
            if i < n - 1:
                data[p] = 1
                row[p] = 3 * (k + i) + 1 + a
                p += 1
            for j in range(max(0, i - 2), min(i + 1, n - 2)):
                data[p] = (
                    1.0
                    if j == i - 1
                    else -(h[j + 1] if j == i else h[j]) / (h[j] + h[j + 1])
                )
                row[p] = 3 * (k + n - 1 + j) + 1 + a
                p += 1
    ptr[2 * n] = p
    for i in range(k):
        data[p] = -1
        row[p] = 3 * i
        p += 1
    assert p == count
    ptr[s] = p
    cost = np.zeros(s)
    cost[-1] = 1
    return data, row, ptr, b, cost


@njit(cache=False)
def ratio(x, h):
    c = 0.0
    for i in range(len(h)):
        a = x[i + 1, 0] - x[i, 0]
        b = x[i + 1, 1] - x[i, 1]
        c = max(c, sqrt(a * a + b * b) / (30 * h[i]))
        if i:
            l, r = h[i - 1], h[i]
            u, v = r / (l + r), l / (l + r)
            a = u * x[i - 1, 0] - x[i, 0] + v * x[i + 1, 0]
            b = u * x[i - 1, 1] - x[i, 1] + v * x[i + 1, 1]
            c = max(c, sqrt(a * a + b * b) / (4 * l * r))
    return c


def fitted(P, y, S, defer=False):
    # Same rows, ordering and conic solver as space16_data.cone.
    n = len(y)
    h = np.array(P.h, dtype=float) / US
    if n == 1 or ratio(y, h) <= 1 - 1e-8:
        d = P.upper(y)
        if d is not None:
            return (0, P.radius(max(d[i] for i in S)), P.radius(max(d)), None)
    data, row, ptr, b, c = columns(y, h, np.asarray(S, dtype=np.int64))
    mat = sp.csc_matrix((data, row, ptr), shape=(len(b), len(c)))
    settings = cb.DefaultSettings()
    settings.verbose = False
    settings.max_threads = 1
    settings.tol_gap_abs = settings.tol_gap_rel = settings.tol_feas = 1e-9
    z = cb.DefaultSolver(
        sp.csc_matrix((len(c), len(c))),
        c,
        mat,
        b,
        [cb.SecondOrderConeT(3)] * (len(b) // 3),
        settings,
    ).solve()
    x = np.array(z.x[:-1]).reshape(n, 2)
    w = np.array(z.z).reshape(-1, 3)[len(S) :, 1:]
    if not np.isfinite(x).all() or not np.isfinite(w).all():
        return None
    center = x.mean(0)
    m = max(1.0, ratio(x, h))
    for slack in (1e-8, 1e-7, 1e-6, 1e-5):
        q = center + (x - center) / (m * (1 + slack)) + y[0]
        d = P.upper(q)
        if d is None:
            continue
        if defer:
            U = P.radius(max(d))
            return None, U, U, w
        rows = P.rows(w)
        L = P.lower(rows, S)
        u = P.radius(max(d[i] for i in S))
        U = P.radius(max(d))
        assert L <= u <= U
        return L, u, U, rows
    return None


def local(y, h, S):
    i, j = S[0], S[-1] + 1
    Y, H = y[i:j], h[i : j - 1]
    return fitted(IntegerProof(Y, H), Y, tuple(v - i for v in S))


def options(S):
    # Lazy search: proper subsets and simultaneous replacements from the hull.
    s = len(S)
    for k in range(2, s):
        yield from sorted(combinations(S, k), key=key)
    for k in range(3, s + 1):
        for span in range(k, width(S) + (k < s)):
            for a in range(S[0], S[-1] - span + 2):
                b = a + span - 1
                for inner in combinations(range(a + 1, b), k - 2):
                    K = (a, *inner, b)
                    if not set(K).issubset(S):
                        yield K


def run(tag, y, h):
    if tag not in METHODS:
        raise ValueError(tag)
    if not tag.startswith("G"):
        return previous(tag, y, h)
    start = now()
    full = tuple(range(len(y)))
    P = IntegerProof(y, h)
    z = fitted(P, y, full)
    if z is None:
        ctrl = previous("D0", y, h)
        for v in ctrl["events"].values():
            v["ns"] = now() - start
            v["retry"] = 1
        return ctrl
    lo, _, U, rows = z
    initial = now() - start
    events = {}
    for t in (1000, 10000, 100000):
        tick = now()
        diag = dict(crops=0, queries=0, improved=0, introduced=0, reject=0, retry=0)

        def select():
            if tag == "G4":
                return full, lo, "full"
            if U < t:
                return (), 0, "empty"
            if tag != "G5":
                tt = np.array(list(accumulate(h, initial=0)), dtype=float) / US
                seed = tuple(
                    int(i) for i in first(y, tt, 2 * (U - t + 1) / US - 1e-12) if i >= 0
                )
                if seed:
                    l = closed(P, seed)
                    if U - l < t:
                        return seed, l, "pair" if len(seed) == 2 else "triple"
                    diag["reject"] += 1
            order = sorted(full, key=lambda i: (-sq(rows[2][i]), i)) if rows else full
            S, L, why = full, lo, "full"
            for k in range(2, len(y)):
                K = tuple(sorted(order[:k]))
                l = P.lower(rows, K)
                if U - l < t:
                    S, L, why = K, l, "dual"
                    break
                diag["crops"] += 1
                q = local(y, h, K)
                if q and U - q[0] < t:
                    S, L, why = K, q[0], "crop"
                    break
            if tag == "G7" and 2 <= len(S) <= 10:
                for K in options(S):
                    if diag["queries"] >= 64:
                        break
                    diag["queries"] += 1
                    l = closed(P, K) if len(K) <= 3 else 0
                    if U - l >= t and len(K) > 2:
                        diag["crops"] += 1
                        q = local(y, h, K)
                        if q:
                            l = max(l, q[0])
                    if U - l < t:
                        diag["improved"] = 1
                        diag["introduced"] = len(set(K) - set(S))
                        return K, l, "polish"
            return S, L, why

        S, L, why = select()
        assert 0 <= L <= U
        if U - L >= t:
            why = "unresolved"
        events[t] = dict(S=S, L=L, U=U, why=why, size=len(S), **diag)
        events[t]["ns"] = now() - start if t == 1000 else initial + now() - tick
    return dict(events=events)
