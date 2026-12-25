"""Same hitting-set oracle, different recurrences. No numerical or solver dependency."""

from functools import lru_cache


def schedule(n, E, cap, method, stats=None, ends=None):
    # Every edge is a necessary conflict. A cut in its span or an exempt vertex hits it.
    E = sorted(set(E), key=lambda a: (len(a), a))
    inc = [0] * n
    left = [0] * (n + 1)
    right = [0] * (n + 1)
    for j, e in enumerate(E):
        bit = 1 << j
        for v in e:
            inc[v] |= bit
        left[e[0]] |= bit
        right[e[-1] + 1] |= bit
    for i in reversed(range(n)):
        left[i] |= left[i + 1]
    for i in range(n):
        right[i + 1] |= right[i]

    if ends is not None:
        assert (
            ends[0] == 0
            and ends[-1] == n
            and all(a < b for a, b in zip(ends, ends[1:]))
        )
        left = [left[j] for j in ends]
        right = [right[j] for j in ends]
        n = len(ends) - 1

    @lru_cache(None)
    def hit(mask, b):
        if not mask:
            return ()
        if b == 0:
            return None
        e = E[(mask & -mask).bit_length() - 1]
        for p in sorted(e, key=lambda p: -(inc[p] & mask).bit_count()):
            a = hit(mask & ~inc[p], b - 1)
            if a is not None:
                return (p,) + a
        return None

    @lru_cache(None)
    def least(mask):
        for b in range(len(inc) + 1):
            z = hit(mask, b)
            if z is not None:
                return tuple(sorted(z))
        raise ArithmeticError

    m = len(least(left[0]))
    tests = 0

    @lru_cache(None)
    def tail(i, b):
        nonlocal tests
        a, r = i, n + 1
        while r - a > 1:
            j = (a + r) // 2
            tests += 1
            if hit(left[i] & right[j], b) is None:
                r = j
            else:
                a = j
        return a, tuple(sorted(hit(left[i] & right[a], b)))

    plans = []
    transitions = 0
    if method == "prefix":
        old = [(0, ())] * (m + 1)
        for _ in range(cap + 1):
            new = []
            for b in range(m + 1):
                best = (0, ())
                for a in range(b + 1):
                    transitions += 1
                    i, w = old[b - a]
                    if i == n:
                        best = (i, w)
                        break
                    j, z = tail(i, a)
                    if j > best[0]:
                        best = (j, w + ((i, j, z),))
                new.append(best)
            old = new
            plans.append(next((b, w) for b, (j, w) in enumerate(old) if j == n))
    elif method == "interval":
        # Standard Bellman recurrence for all possible endpoints. Reuse equal masks.
        H = [[least(left[i] & right[j]) for i in range(j)] for j in range(n + 1)]
        tests = n * (n + 1) // 2
        old = [(0, ())] + [(len(H[j][0]), ((0, j, H[j][0]),)) for j in range(1, n + 1)]
        plans.append(old[n])
        for _ in range(cap):
            new = old.copy()
            for j in range(1, n + 1):
                best = old[j][0]
                index = -1
                for i, z in enumerate(H[j]):
                    transitions += 1
                    value = old[i][0] + len(z)
                    if value < best:
                        best, index = value, i
                if index >= 0:
                    new[j] = (best, old[index][1] + ((index, j, H[j][index]),))
            old = new
            plans.append(old[n])
    else:
        raise KeyError(method)
    if stats is not None:
        stats.update(
            m=m, tests=tests, states=hit.cache_info().currsize, transitions=transitions
        )
    tail.cache_clear()
    least.cache_clear()
    hit.cache_clear()
    if ends is not None:
        plans = [(b, tuple((ends[i], ends[j], z) for i, j, z in w)) for b, w in plans]
    return plans


def peaks(n, E):
    # For edge e, j is an effective cut if e[0]<j<=e[-1].
    start = [False] * (n + 1)
    finish = [False] * (n + 1)
    for e in E:
        start[e[0] + 1] = True
        finish[e[-1]] = True
    a = [0]
    last = None
    for j in range(1, n):
        if start[j]:
            last = j
        if finish[j] and last is not None:
            a.append(last)
            last = None
    return a + [n]


def zero(E):
    # Minimum cuts for the covering relaxation only; not a primal motion certificate.
    last = -1
    z = 0
    for e in sorted(E, key=lambda e: e[-1]):
        if e[0] >= last:
            last = e[-1]
            z += 1
    return z
