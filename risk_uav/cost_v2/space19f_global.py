"""Exploratory 19F. Full enumeration via ordered intervals. Internal radii in nm."""

from functools import lru_cache
from space19f_algo import baseline, now, attempt, IntegerProof, stats, width
from space18_refine import solve as nano
from space19d_bench import (
    guard,
    sha,
    Path,
    sys,
    threadpool_limits,
    paths,
    frozen,
    random,
    json,
    perf_counter,
)
from itertools import combinations
import numpy as np

T = 10**6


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


def global_fit(y, h):
    start = now()
    z = baseline("A2", y, h)["events"][1000]
    n = len(y)
    seed = tuple(z["S"])
    full = tuple(range(n))
    assert z["why"] != "unresolved"
    lower = {seed: z["L"] * 1000}
    U = z["U"] * 1000
    result = dict(calls=0, fine=0, setup_ns=0, p=-1, m=-1, complete=0, W=-1, sols=[])

    def finish():
        S = min(
            (s for s in lower if U - lower[s] < T), key=lambda a: (len(a), width(a), a)
        )
        result.update(S=S, L=lower[S], U=U, ns=now() - start)
        assert U - T < lower[S] <= U
        return result

    if not seed:
        result.update(p=0, m=0, W=0, sols=[()], complete=1)
        return finish()
    start2 = now()
    f = attempt(IntegerProof(y, h), y, full, stats())
    assert f is not None and f[2] * 1000 == U
    L0 = f[0] * 1000
    result["setup_ns"] = now() - start2

    @lru_cache(None)
    def fine_full():
        return nano(y, h, ())

    @lru_cache(None)
    def ok(S):
        nonlocal L0, U
        if S == seed or S == full:
            return True
        if result["calls"] >= 10000:
            raise Unclear
        result["calls"] += 1
        if len(S) < 2:
            l = u = 0
        else:
            i, j = S[0], S[-1] + 1
            Y, H = y[i:j], h[i : j - 1]
            v = attempt(IntegerProof(Y, H), Y, tuple(a - i for a in S), stats())
            l, u = (v[0] * 1000, v[1] * 1000) if v else (0, 10**30)
        if U - l >= T and L0 - u < T:
            result["fine"] += 1
            a, b = fine_full()
            L0 = max(a, L0)
            U = min(b, U)
            if len(S) > 1:
                x, z1 = nano(y, h, tuple(sorted(set(full) - set(S))))
                l, u = max(x, l), min(z1, u)
        assert l <= u and l <= U and L0 <= U
        if U - l < T:
            lower[S] = l
            return True
        if L0 - u >= T:
            return False
        raise Unclear

    try:
        if ok(()):
            result.update(p=0, m=0, W=0, sols=[()], complete=1)
            return finish()
        M = {i for i in seed if not ok(full[:i] + full[i + 1 :])}
        result["m"] = len(M)
        L, R = pack(n, seed, M, ok)
        p = len(L)
        assert p >= 1
        result["p"] = p
        for k in range(max(2, p), len(seed) + 1):
            opts = list(enumerate_pass(n, k, L, R, ok))
            if opts:
                break
        assert opts and len(opts) == len(set(opts)) and all(M.issubset(s) for s in opts)
        J = min(map(width, opts))
        W = window(n, k, L, R, J, ok)
        assert k <= W <= J <= n
        result.update(W=W, sols=opts, complete=1)
    except Unclear:
        pass
    return finish()


def test():
    # Exhaust all nonempty antichain generators by redundancy for n<=4.
    c = 0
    for n in (2, 3, 4):
        full = tuple(range(n))
        subsets = [s for k in range(2, n + 1) for s in combinations(full, k)]
        for mask in range(1, 1 << len(subsets)):
            sets = [set(s) for j, s in enumerate(subsets) if (mask >> j) & 1]

            def ok(s):
                return any(t.issubset(s) for t in sets)

            seed = full
            M = set.intersection(*sets)
            L, R = pack(n, seed, M, ok)
            p = len(L)
            k = min(map(len, sets))
            assert p <= k
            for i in range(max(p, 2), k + 1):
                opt = list(enumerate_pass(n, i, L, R, ok))
                assert sorted(opt) == [s for s in subsets if len(s) == i and ok(s)]
            J = min(map(width, opt))
            assert window(n, k, L, R, J, ok) == min(width(s) for s in subsets if ok(s))
            c += 1
    for M in (4, 8):
        y = np.zeros((M + 6, 2))
        for i in range(len(y)):
            y[i, 0] = 3 * i - 0.04 * max(0, i - M) * max(0, i - M - 1)
        y[[0, M, -3, -2, -1], 0] += [-0.1, 0.1, -0.1, 0.1, -0.1]
        r = global_fit(y, [100000] * (M + 5))
        assert r["complete"] and r["sols"] == [(0, M)] and r["W"] == 3
    return c


def main(root, dest):
    folder = dest / "extra"
    guard(folder)
    if list(folder.iterdir()):
        raise ValueError("Fresh folder required")
    lock = dict(tests=test(), rounds={})
    data = frozen(paths(root))
    random.Random(191907).shuffle(data)
    hist = {}
    methods = ("D0", "F3", "A2")
    for r in range(3):
        t = perf_counter()
        file = folder / f"private_round{r}.jsonl"
        with file.open("x", encoding="utf8") as out:
            for i, (p, y, h) in enumerate(data):
                j = (i + r) % 3
                for m in methods[j:] + methods[:j]:
                    z = (
                        global_fit(y, h)
                        if m == "F3"
                        else baseline(m, y, h)["events"][1000]
                    )
                    sig = {a: b for a, b in z.items() if a not in ("ns", "setup_ns")}
                    if r:
                        assert hist[p, m] == sig
                    else:
                        hist[p, m] = sig
                    out.write(json.dumps(dict(path=p, method=m, **z)) + "\n")
                if (i + 1) % 300 == 0:
                    print(r, i + 1, round(perf_counter() - t, 3), flush=True)
        assert i == 1140
        lock["rounds"][r] = sha(file)
        print(r, round(perf_counter() - t, 3), flush=True)
    f = folder / "lock.json"
    f.write_text(json.dumps(lock, indent=2))
    print(sha(f))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        if len(sys.argv) == 1:
            print(test())
        else:
            main(*map(Path, sys.argv[1:]))
