"""All prescribed scalar contact sets, including nonterminal ones.
Eliminate unobserved positions directly. No call to the 19J face routines.
Integer velocities suffice to test the rank of a face on these integral instances.
"""

from itertools import product, combinations, accumulate
from math import gcd
from csv import writer
from pathlib import Path
import sys


def norm(r):
    f = gcd(*r)
    return tuple(a // (f or 1) for a in r)


def rank(rows):
    pivots = {}
    for a in rows:
        for j in range(len(a)):
            x = a[j]
            if x:
                if j not in pivots:
                    pivots[j] = a
                    break
                b = pivots[j]
                a = norm([b[j] * y - x * z for y, z in zip(a, b)])
    return len(pivots)


def inequalities(V, h, c):
    n = len(h) + 1
    d = [tuple((j == i + 1) - (j == i) for j in range(n)) for i in range(n - 1)]
    rows = [a + (t * V,) for a, t in zip(d, h)]
    for i in range(1, n - 1):
        rows.append(
            tuple(x * h[i - 1] - y * h[i] for x, y in zip(d[i], d[i - 1]))
            + (h[i - 1] * h[i] * c[i - 1],)
        )
    # A row (a,b) represents |a.x| <= b. Store both signs.
    return {norm([s * x for x in r[:-1]] + [r[-1]]) for r in rows for s in (-1, 1)}


def eliminate(rows, i):
    pos = [a for a in rows if a[i] > 0]
    neg = [a for a in rows if a[i] < 0]
    out = {r for r in rows if not r[i]}
    for a in pos:
        for b in neg:
            r = norm([a[i] * y - b[i] * x for x, y in zip(a, b)])
            if any(r[:-1]):
                out.add(r)
            else:
                assert r[-1] >= 0
    # Same left normal retained with the tightest right hand side.
    best = {}
    for r in out:
        g = gcd(*r[:-1])
        a = tuple(x // g for x in r[:-1])
        if a not in best or r[-1] * best[a][1] < best[a][0][-1] * g:
            best[a] = r, g
    return {r for r, g in best.values()}


def exists(rows, pts, S):
    dim = len(S) - 2
    for a in rows:
        if a[S[0]] <= 0 or not all(a[i] for i in S):
            continue
        eq = [p for p in pts if sum(a[i] * p[i] for i in S) == a[-1]]
        if len(eq) <= dim:
            continue
        # Translation removed by subtracting the first retained position.
        v = [tuple(p[i] - p[S[0]] for i in S[1:]) for p in eq]
        if rank(tuple(x - y for x, y in zip(p, v[0])) for p in v[1:]) == dim:
            return True
    return False


def rule(V, c, S, closed=False):
    J = S[1:-1]
    if any(i + 1 == j for i, j in zip(J, J[1:])):
        return False
    sel = {i: (-1) ** j for j, i in enumerate(J)}
    for a in range(len(c)):
        total = free = 0
        for b in range(a, len(c)):
            if b + 1 in sel:
                total += sel[b + 1] * c[b]
            else:
                free += c[b]
            gap = 2 * V + free - abs(total)
            if gap < 0 or (not gap and not closed):
                return False
    return True


def patterns(V, h, c):
    n = len(h) + 1
    pts = [
        tuple(accumulate((a * b for a, b in zip(v, h)), initial=0))
        for v in product(range(-V, V + 1), repeat=n - 1)
        if all(abs(y - x) <= t for x, y, t in zip(v, v[1:], c))
    ]
    base = inequalities(V, h, c)
    cache = {(): base}
    for size in range(2, n + 1):
        for S in combinations(range(n), size):
            J = ()
            for i in range(n):
                if i not in S:
                    K = J + (i,)
                    if K not in cache:
                        cache[K] = eliminate(cache[J], i)
                    J = K
            f = cache[J]
            actual = exists(f, pts, S)
            assert actual == rule(V, c, S), (V, h, c, S, actual)
            yield size, int(actual), int(actual and S[0] > 0 and S[-1] < n - 1), int(
                not actual and rule(V, c, S, True)
            )


def cases():
    for n in range(2, 7):
        for t, c in enumerate(product((1, 3, 4, 5), repeat=n - 2)):
            yield 2, tuple(1 + (i * i + t * i + 3 * t) % 7 for i in range(n - 1)), c
    # Strict-versus-closed stress with a speed range of four.
    for t in (2, 3):
        yield 2, (3, 1, 2, 4, 2, 1), (t, 1, 1, 1, 3)


def run():
    rows = []
    for V, h, c in cases():
        data = list(patterns(V, h, c))
        rows.append(
            [
                V,
                " ".join(map(str, h)),
                " ".join(map(str, c)),
                len(data),
                *[sum(d[i] for d in data) for i in (1, 2, 3)],
                max(d[0] for d in data if d[1]),
            ]
        )
    print(
        "grids, sets, attainable, internal, false closed:",
        len(rows),
        *[sum(d[i] for d in rows) for i in (3, 4, 5, 6)]
    )
    return rows


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    data = run()
    if len(sys.argv) > 1:
        with Path(sys.argv[1]).open("w", newline="", encoding="utf8") as f:
            w = writer(f, lineterminator="\n")
            w.writerow("V h c sets attainable internal false_closed worst".split())
            w.writerows(data)
