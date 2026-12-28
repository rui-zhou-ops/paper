"""19J. Two exact methods on synthetic grids. No input files, floats or solver.
Velocity cap V. Unscaled adjacent velocity differences bounded by c[0],...,c[d-2].
In the physical family A=2, c[i]=h[i]+h[i+1]. Coordinates are arbitrary.
"""

from functools import lru_cache
from itertools import combinations, product
from math import gcd
from collections import Counter
from random import Random
from pathlib import Path
import csv, sys


def reachable(V, c, chosen, weak=False):
    # Interval propagation. Strict outside the selected equalities.
    lo, hi = -V, V
    s = 1
    for i, b in enumerate(c):
        if i in chosen:
            lo, hi = lo + s * b, hi + s * b
            s = -s
        else:
            lo, hi = lo - b, hi + b
        lo, hi = max(-V, lo), min(V, hi)
        if lo > hi or (lo == hi and not weak):
            return False
    return True


def chain(V, c, weak=False):
    for k in range((len(c) + 1) // 2, 0, -1):
        for J in combinations(range(len(c)), k):
            if all(b > a + 1 for a, b in zip(J, J[1:])) and reachable(V, c, J, weak):
                return 2 + k
    return 2


def vertices(V, c):
    # Each component of the tight difference edges must have a pinned speed.
    # Enumerate all possible partitions and signed edge increments in each.
    @lru_cache(None)
    def suffix(i):
        if i == len(c) + 1:
            return [()]
        out = set()
        for j in range(i, len(c) + 1):
            for signed in product((-1, 1), repeat=j - i):
                part = [0]
                for l, s in enumerate(signed):
                    part.append(part[-1] + s * c[i + l])
                if max(part) - min(part) > 2 * V:
                    continue
                for z in {-V - min(part), V - max(part)}:
                    p = tuple(z + a for a in part)
                    for tail in suffix(j + 1):
                        if not tail or abs(p[-1] - tail[0]) <= c[j]:
                            out.add(p + tail)
        return sorted(out)

    return suffix(0)


def sub(x, y):
    return tuple(a - b for a, b in zip(x, y))


def reduce_rows(rows):
    # Fraction-free elimination. The matrices are small.
    echelon = {}
    for x in rows:
        x = list(x)
        for j, b in echelon.items():
            if x[j]:
                x = [b[j] * t - x[j] * u for t, u in zip(x, b)]
        d = gcd(*x)
        if d:
            j = next(j for j, t in enumerate(x) if t)
            echelon[j] = tuple(t // d for t in x)
    return echelon


@lru_cache(None)
def normal(rows, d):
    piv = reduce_rows(rows)
    if len(piv) != d - 1:
        return ()
    q = [int(i not in piv) for i in range(d)]
    for i, b in reversed(piv.items()):
        value = -sum(t * u for t, u in zip(q, b))
        q = [x * b[i] for x in q]
        q[i] = value
    g = gcd(*q)
    return tuple(x // g for x in q)


def facets(h, V, c):
    # Facets of diag(h) P + Delta[-1,1]^n; no hypothesis on the pattern
    # of rows or jumps. Work in displacement coordinates modulo translation.
    d = len(h)
    v = vertices(V, c)
    w = [tuple(x * t for x, t in zip(row, h)) for row in v]
    eq = [(a + (tuple(y - x for x, y in zip(a, a[1:])))) for a in v]
    faces = {tuple(range(len(v)))}
    for i, b in enumerate([V] * d + list(c)):
        for u in (-b, b):
            I = {j for j, r in enumerate(eq) if r[i] == u}
            faces.update(tuple(j for j in f if j in I) for f in list(faces))
        faces.discard(())
    axes = [
        tuple(int(i == j + 1) - int(i == j) for j in range(d)) for i in range(d + 1)
    ]
    best = 0
    for f in faces:
        pivot = w[f[0]]
        span = tuple(reduce_rows(sub(w[j], pivot) for j in f[1:]).values())
        if len(span) == d or len(span) + 2 <= best:
            continue
        for extra in combinations(axes, d - 1 - len(span)):
            q = normal(span + extra, d)
            if not q:
                continue
            nz = sum(a != b for a, b in zip((0,) + q, q + (0,)))
            if nz <= best:
                continue
            values = {sum(a * b for a, b in zip(q, u)) for u in w}
            z = sum(a * b for a, b in zip(q, pivot))
            if z == min(values) or z == max(values):
                best = nz
    assert best >= 2
    return best, len(v), len(faces)


def samples():
    for d in range(1, 5):
        for h in product([1, 2, 3, 5], repeat=d):
            yield "grid", h, 3, tuple(a + b for a, b in zip(h, h[1:]))
    rng = Random(190010)
    for d, count in [(5, 24), (6, 12), (7, 3)]:
        for i in range(count):
            h = tuple(rng.randint(1, 7) for _ in range(d))
            yield "grid", h, 5, tuple(a + b for a, b in zip(h, h[1:]))
    for h in [
        (18, 1, 1, 1, 1, 18),
        (16, 1, 1, 1, 1, 16),
        (12, 1, 1, 1, 1, 12),
        (11, 1, 1, 1, 1, 11),
        (2,) * 6,
        (5,) * 6,
        (10,) * 6,
        (11,) * 6,
    ]:
        yield "boundary", h, 10, tuple(a + b for a, b in zip(h, h[1:]))
    for d in range(2, 6):
        for i in range(24):
            h = tuple(rng.randint(1, 8) for _ in range(d))
            c = tuple(rng.randint(1, 9) for _ in range(d - 1))
            yield "independent", h, 4, c


def run():
    counts = Counter()
    for i, (group, h, V, c) in enumerate(samples()):
        expected = chain(V, c)
        actual, nv, nf = facets(h, V, c)
        weak = chain(V, c, True)
        assert expected == actual, (h, V, c, expected, actual)
        assert actual <= (len(h) + 4) // 2
        counts[group] += 1
        counts["weak_over"] += weak > actual
        counts["vertices"] += nv
        counts["nonempty_faces"] += nf
        yield [
            i,
            group,
            len(h) + 1,
            V,
            " ".join(map(str, h)),
            " ".join(map(str, c)),
            expected,
            actual,
            weak,
            nv,
            nf,
        ]
    print("OK", dict(counts))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    data = list(run())
    if len(sys.argv) > 1:
        with Path(sys.argv[1]).open("w", newline="", encoding="utf8") as f:
            out = csv.writer(f, lineterminator="\n")
            out.writerow(
                "case family n V h c strict facet closed vertices faces".split()
            )
            out.writerows(data)
