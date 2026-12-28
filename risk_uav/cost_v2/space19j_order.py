"""Portable audit snapshot of the order search at ba7cc5d.
The original bodies are compared with their sources by space19j_stress.py.
No optimizer, logging or private files.
"""


def width(S):
    return S[-1] - S[0] + 1 if S else 0


def key(S):
    return len(S), width(S), S


class Unclear(Exception):
    pass


def pack(n, seed, M, ok):
    def scan(order):
        r = []
        a = 0
        # Ignore intervals containing a known singleton, process gaps independently.
        for b in [i for i, x in enumerate(order) if x in M] + [n]:
            while a < b and any(i in seed for i in order[a:b]):

                def hit(j):
                    if not any(i in seed for i in order[a:j]):
                        return False
                    return not ok(tuple(sorted(order[:a] + order[j:])))

                if not hit(b):
                    break
                l, u = a, b
                while l + 1 < u:
                    q = (l + u) // 2
                    if hit(q):
                        u = q
                    else:
                        l = q
                r.append(order[u - 1])
                a = u
            if b < n:
                r.append(order[b])
            a = b + 1
        return tuple(r)

    order = tuple(range(n))
    R = scan(order)
    L = scan(order[::-1])[::-1]
    assert len(R) == len(L) <= len(seed) and all(x <= y for x, y in zip(L, R))
    return L, R


def enumerate_pass(n, k, L, R, ok):
    p = len(R)

    def branch(dom):
        left = []
        right = []
        for i, (a, b) in enumerate(dom):
            left.append(max(a, left[-1] + 1 if left else 0))
        for a, b in reversed(dom):
            right.append(min(b, right[-1] - 1 if right else n - 1))
        right.reverse()
        if any(a > b for a, b in zip(left, right)):
            return
        cells = list(zip(left, right))
        cover = tuple(sorted(set(i for a, b in cells for i in range(a, b + 1))))
        if not ok(cover):
            return
        length, j = max((b - a, j) for j, (a, b) in enumerate(cells))
        if not length:
            assert len(cover) == k
            yield cover
            return
        a, b = cells[j]
        for I in [(a, (a + b) // 2), ((a + b) // 2 + 1, b)]:
            yield from branch(cells[:j] + [I] + cells[j + 1 :])

    yield from branch(
        [
            (L[i + p - k] if i >= k - p else 0, R[i] if i < p else n - 1)
            for i in range(k)
        ]
    )


def window(n, k, L, R, J, ok):
    lo = max(k, L[-1] - R[0] + 1)
    hi = J
    while lo < hi:
        mid = (lo + hi) // 2
        if any(
            ok(tuple(range(i, i + mid)))
            for i in range(max(0, L[-1] + 1 - mid), min(R[0], n - mid) + 1)
        ):
            hi = mid
        else:
            lo = mid + 1
    assert lo <= J
    return lo


def bounded(n, k, L, R, w, ok):
    # Find one ordered witness; no loss of feasible tuples when trimming by span.
    p = len(L)

    def split(box):
        a = []
        b = []
        for u, v in box:
            a.append(max(u, a[-1] + 1 if a else 0))
        for u, v in reversed(box):
            b.append(min(v, b[-1] - 1 if b else n - 1))
        b.reverse()
        a[0] = max(a[0], a[-1] - w + 1)
        b[-1] = min(b[-1], b[0] + w - 1)
        for i in range(1, k):
            a[i] = max(a[i], a[i - 1] + 1)
        for i in range(k - 2, -1, -1):
            b[i] = min(b[i], b[i + 1] - 1)
        if any(u > v for u, v in zip(a, b)):
            return None
        c = list(zip(a, b))
        cover = tuple(sorted({j for u, v in c for j in range(u, v + 1)}))
        if not ok(cover):
            return None
        d, i = max((v - u, i) for i, (u, v) in enumerate(c))
        if d == 0:
            assert width(a) <= w and len(cover) == k
            return cover
        m = (a[i] + b[i]) // 2
        for item in ((a[i], m), (m + 1, b[i])):
            sol = split(c[:i] + [item] + c[i + 1 :])
            if sol is not None:
                return sol
        return None

    return split(
        [
            (L[i + p - k] if i >= k - p else 0, R[i] if i < p else n - 1)
            for i in range(k)
        ]
    )


def search(tag, N, S, ok, nopairs, step):
    n = len(N)
    if ok(()):
        return (), 0, "empty", [()] if tag == "H1" else []
    if not S:
        raise Unclear
    a, b = S[0], S[-1]
    lb = 2
    if tag != "H1":
        if len(S) > 2 and nopairs():
            lb = 3
        if len(S) == lb:
            if width(S) == lb:
                return S, lb, "consecutive", []
            if not ok(N[:b]) and not ok(N[a + 1 :]):
                return S, width(S), "ends", []
    step("essential")
    M = {i for i in S if not ok(N[:i] + N[i + 1 :])}
    if tag != "H1" and len(M) == len(S):
        return S, width(S), "mandatory", []
    step("pack")
    L, R = pack(n, S, M, ok)
    lb = max(lb, len(L))
    floor = max(lb, L[-1] - R[0] + 1)
    step("search")
    if tag == "H1":
        for k in range(lb, len(S) + 1):
            opts = list(enumerate_pass(n, k, L, R, ok))
            if opts:
                break
        assert opts
        best = min(opts, key=key)
    else:
        opts = []
        best = S
        for k in range(lb, len(S)):
            sol = bounded(n, k, L, R, n, ok)
            if sol is not None:
                best = sol
                break
        low = max(len(best), floor)
        while low < width(best):
            mid = (low + width(best)) // 2
            sol = bounded(n, len(best), L, R, mid, ok)
            if sol is None:
                low = mid + 1
            else:
                best = sol
    step("window")
    W = window(n, len(best), L, R, width(best), ok)
    return best, W, "ordered", opts
