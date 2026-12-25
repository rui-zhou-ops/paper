"""Exact covering relaxation for ordered conflicts. No numerical dependencies."""

from functools import lru_cache


def reach(n, edges, cuts, bad):
    # An edge must either contain an exempt point or span a reset.
    edges = sorted(set(tuple(sorted(e)) for e in edges), key=lambda e: (len(e), e))
    assert all(len(e) >= 2 and 0 <= e[0] < e[-1] < n for e in edges)
    at = [0] * n
    left, right = [0] * (n + 1), [0] * (n + 1)
    for r, e in enumerate(edges):
        b = 1 << r
        for i in e:
            at[i] |= b
        left[e[0]] |= b
        right[e[-1] + 1] |= b
    for i in reversed(range(n)):
        left[i] |= left[i + 1]
    for i in range(1, n + 1):
        right[i] |= right[i - 1]

    @lru_cache(None)
    def hit(mask, b):
        if not mask:
            return ()
        if not b:
            return None
        e = edges[(mask & -mask).bit_length() - 1]
        for p in sorted(e, key=lambda p: -(mask & at[p]).bit_count()):
            z = hit(mask & ~at[p], b - 1)
            if z is not None:
                return (p,) + z
        return None

    @lru_cache(None)
    def tail(i, b):
        l, r = i, n + 1
        while r - l > 1:
            j = (l + r) // 2
            if hit(left[i] & right[j], b) is None:
                r = j
            else:
                l = j
        return l, tuple(sorted(hit(left[i] & right[l], b)))

    # layer s, column b: a farthest covered prefix for <=s pieces and <=b exemptions.
    old = [(0, ())] * (bad + 1)
    plans = []
    for s in range(1, cuts + 2):
        new = []
        for b in range(bad + 1):
            best = (0, ())
            for a in range(b + 1):
                i, parts = old[b - a]
                if i == n:
                    best = (i, parts)
                    break
                j, z = tail(i, a)
                if j > best[0]:
                    best = (j, parts + ((i, j, z),))
            new.append(best)
        plans.append(
            next(((b, parts) for b, (j, parts) in enumerate(new) if j == n), None)
        )
        old = new
    hit.cache_clear()
    tail.cache_clear()
    return plans
