"""19G-A/B after benchmark lock. Only fresh receipts; no earlier answers."""

from space19g_algo import (
    METHODS,
    now,
    combinations,
    accumulate,
    width,
    key,
    sq,
    US,
    local,
    IntegerProof,
)
from space19g_bench import sha, json, sys, Path, guard, paths, threadpool_limits
from space19f_global import pack, Unclear, nano
from math import isqrt
from functools import lru_cache


def receipts(dest, j):
    folder = dest / "timed"
    file = folder / f"private_round{j}.jsonl"
    assert (
        sha(file) == json.loads((folder / "lock.json").read_bytes())["rounds"][str(j)]
    )
    tab = {}
    for v in map(json.loads, file.read_bytes().splitlines()):
        k = v["path"], v["method"]
        assert k not in tab
        tab[k] = v["events"]
    assert len(tab) == 1141 * len(METHODS)
    return tab


def transversal(n, s, L, R, r, ok):
    # H hits every r-run repair iff each union of r complementary gaps can
    # be deleted while retaining a passing set. Test shared sub-gaps at nodes.
    p = len(R)
    gaps = tuple(combinations(range(s + 1), min(r, s + 1)))

    def branch(dom):
        a = []
        b = []
        for i, j in dom:
            a.append(max(i, a[-1] + 1 if a else 0))
        for i, j in reversed(dom):
            b.append(min(j, b[-1] - 1 if b else n - 1))
        b.reverse()
        if any(i > j for i, j in zip(a, b)):
            return None
        common = [set(range(i + 1, j)) for i, j in zip([-1] + b, a + [n])]
        todo = {frozenset().union(*(common[i] for i in g)) for g in gaps}
        for rem in sorted(todo, key=lambda q: (-len(q), tuple(sorted(q)))):
            if rem and not ok(tuple(i for i in range(n) if i not in rem)):
                return None
        length, j = max((v - u, j) for j, (u, v) in enumerate(zip(a, b)))
        if length == 0:
            return tuple(a)
        cells = list(zip(a, b))
        mid = (a[j] + b[j]) // 2
        for x in [(a[j], mid), (mid + 1, b[j])]:
            result = branch(cells[:j] + [x] + cells[j + 1 :])
            if result is not None:
                return result
        return None

    return branch(
        [
            (L[i + p - s] if i >= s - p else 0, R[i] if i < p else n - 1)
            for i in range(s)
        ]
    )


def dimension(n, L, R, r, prev, seed, ok, pairupper=None):
    # A set with fewer than r points leaves at most r runs.
    for s in range(max(2, prev), len(seed)):
        if s == 2 and r >= 3 and pairupper and not pairupper():
            continue
        z = transversal(n, s, L, R, r, ok)
        if z is not None:
            return s
    return len(seed)


def solve(y, h, events):
    start = now()
    n = len(y)
    full = tuple(range(n))
    seeds = {tuple(e["S"]): e["L"] for e in events if e["why"] != "unresolved"}
    assert seeds
    S = min(seeds, key=key)
    d0 = events[0]
    assert tuple(d0["S"]) == full and d0["why"] != "unresolved"
    lo, hi = d0["L"] * 1000, d0["U"] * 1000
    P = IntegerProof(y, h)
    T = list(accumulate(h, initial=0))
    # Signed proof slack for stability. Include even incidental queries conservatively.
    slack = 10**30
    z = dict(
        seed=len(S),
        wseed=width(S),
        calls=0,
        fine=0,
        p1=-1,
        p2=-1,
        p3=-1,
        core=-1,
        m=-1,
        k=-1,
        W=-1,
        J=-1,
        bandlo=-1,
        bandhi=-1,
        stopped=0,
        proven=0,
        pairs=0,
    )

    @lru_cache(None)
    def full_fine():
        return nano(y, h, ())

    def pair(i, j):
        dist = sq(tuple(a - b for a, b in zip(P.y[i], P.y[j])))
        root = isqrt(dist * US**2 * 10**6)
        v = max(0, (root - 30000 * (T[j] - T[i]) * P.D) // (2 * P.D))
        return v, v + 1

    def anypair():
        nonlocal slack
        best = max(pair(i, j)[1] for i, j in combinations(full, 2))
        z["pairs"] += 1
        if lo - best >= 10**6:
            slack = min(slack, lo - best)
            return False
        return True

    @lru_cache(None)
    def test(K):
        nonlocal lo, hi, slack
        if K in seeds and hi - seeds[K] * 1000 < 10**6:
            return True, seeds[K] * 1000
        if z["calls"] >= 20000:
            raise Unclear
        z["calls"] += 1
        if len(K) < 2:
            l = u = 0
        elif len(K) == 2:
            l, u = pair(*K)
        else:
            a = local(y, h, K)
            l, u = (1000 * a[0], 1000 * a[1]) if a else (0, 10**18)
        if hi - l >= 10**6 and lo - u < 10**6:
            z["fine"] += 1
            a, b = full_fine()
            lo = max(a, lo)
            hi = min(b, hi)
            if len(K) >= 2:
                a, b = nano(y, h, tuple(sorted(set(full) - set(K))))
                l, u = max(l, a), min(u, b)
        assert lo <= hi and l <= u and l <= hi
        if hi - l < 10**6:
            return True, l
        if lo - u >= 10**6:
            slack = min(slack, lo - u)
            return False, 0
        raise Unclear

    def ok(K):
        return test(K)[0]

    def finish():
        z["ns"] = now() - start
        return z

    try:
        if ok(()):
            z.update(p1=0, p2=0, p3=0, core=0, k=0, m=0, W=0, J=0, bandlo=hi, proven=1)
            return finish()
        assert ok(S)
        M = {i for i in S if not ok(full[:i] + full[i + 1 :])}
        L, R = pack(n, S, M, ok)
        assert 1 <= len(L) <= len(S)
        z.update(p1=len(L), m=len(M), core=max(1, L[-1] - R[0] + 1))
        z["ns1"] = now() - start
        z["c1"] = z["calls"]
        for r in (2, 3):
            z["p" + str(r)] = dimension(n, L, R, r, z["p" + str(r - 1)], S, ok, anypair)
            z["ns" + str(r)] = now() - start
            z["c" + str(r)] = z["calls"]
        lb = z["p3"]
        # The sample may not already contain the optimal cardinality.
        if lb == len(S):
            z["k"] = lb
        z["fast"] = int(lb == len(S) and max(lb, z["core"]) == width(S))

        def starts(w):
            return range(max(0, L[-1] - w + 1), min(R[0], n - w) + 1)

        a, b = max(lb, z["core"]), width(S)
        while a < b:
            mid = (a + b) // 2
            if any(ok(tuple(range(i, i + mid))) for i in starts(mid)):
                b = mid
            else:
                a = mid + 1
        W = z["W"] = a
        assert lb <= W <= width(S)

        def hits():
            if (len(S), width(S)) == (lb, W):
                return S
            for i in starts(W):
                if not ok(tuple(range(i, i + W))):
                    continue
                for inner in combinations(range(i + 1, i + W - 1), lb - 2):
                    K = (i, *inner, i + W - 1)
                    if ok(K):
                        return K
            return None

        K = hits()
        if K is not None:
            z.update(k=lb, J=W, proven=1, bandlo=hi - test(K)[1], bandhi=slack)
            assert z["bandlo"] < 10**6 <= z["bandhi"]
    except Unclear:
        z["stopped"] = 1
    return finish()


def synthetic():
    count = 0
    for n in range(2, 5):
        N = tuple(range(n))
        gen = [set(K) for j in range(2, n + 1) for K in combinations(N, j)]
        allsets = [set(K) for j in range(n + 1) for K in combinations(N, j)]
        for t in range(1, 1 << len(gen)):
            clauses = [s for j, s in enumerate(gen) if (t >> j) & 1]

            def ok(K):
                return any(a.issubset(K) for a in clauses)

            L, R = pack(n, N, set.intersection(*clauses), ok)
            p = len(L)
            for r in (1, 2, 3):
                if r > 1:
                    p = dimension(n, L, R, r, p, N, ok)
                repair = [
                    D
                    for D in allsets
                    if not ok(set(N) - D) and sum(i - 1 not in D for i in D) <= r
                ]
                actual = min(len(K) for K in allsets if all(D & K for D in repair))
                assert p == actual
                count += 1
    return count


def main(root, dest):
    tab = receipts(dest, 0)
    folder = dest / "proof"
    guard(folder)
    file = folder / "private.jsonl"
    with file.open("x", encoding="utf8") as f:
        for j, (p, _, _, y, h) in enumerate(paths(root)):
            events = [tab[p, m]["1000"] for m in METHODS]
            z = solve(y, h, events)
            f.write(json.dumps(dict(path=p, **z)) + "\n")
            if j % 250 == 249:
                print(j + 1, flush=True)
    assert j == 1140
    lock = folder / "lock.json"
    lock.write_text(json.dumps(dict(rows=sha(file))))
    print(sha(lock))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        if len(sys.argv) == 1:
            print(synthetic())
        else:
            main(*map(Path, sys.argv[1:]))
