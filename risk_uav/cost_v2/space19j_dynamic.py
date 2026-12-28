"""Maximum minimum exact scalar support on a fixed grid (n >= 2).
Use exact inputs, e.g. integers or fractions.Fraction. Each interval is open.
The computation of worst() takes quadratic arithmetic operations and linear space.
"""

import csv
import sys
from itertools import product
from pathlib import Path
from random import Random
from space19j_grid import samples, reachable, facets


def clip(V, a, b):
    a, b = max(-V, a), min(V, b)
    if a < b:
        return (a, b)


def step(V, bound, old, skipped):
    """End with last selected jump positive. Zero jumps have either sign."""
    new, off = [(-V, V)], [(-V, V)]
    for k in range(1, len(old) + 1):
        x = old[k] if k < len(old) else None
        y = skipped[k - 1]
        skip = clip(V, x[0] - bound, x[1] + bound) if x else None
        take = clip(V, bound - y[1], bound - y[0]) if y else None
        if skip and take:
            assert max(skip[0], take[0]) < min(skip[1], take[1])
            both = (min(skip[0], take[0]), max(skip[1], take[1]))
        else:
            both = skip or take
        if not both:
            assert k == len(old)
            break
        new.append(both)
        off.append(skip)
    return new, off


def worst(V, c):
    if V <= 0:
        raise ValueError("The speed limit must be positive")
    old = off = [(-V, V)]
    for b in c:
        if b <= 0:
            raise ValueError("All difference limits must be positive")
        old, off = step(V, b, old, off)
    return 1 + len(old)


def brute(V, c):
    # Enumerate every realizable signed list. Do not fill any gap in its union.
    parts = [{}, {}]

    def add(i, lo, hi, last, k, blocked):
        if i == len(c):
            if last < 0:
                return
            for d in parts[: 1 if blocked else 2]:
                d.setdefault(k, []).append((lo, hi))
            return
        b = c[i]
        add(i + 1, max(lo - b, -V), min(hi + b, V), last, k, False)
        if blocked:
            return
        for s in (-1, 1):
            if s != last:
                x, y = max(lo + s * b, -V), min(hi + s * b, V)
                if x < y:
                    add(i + 1, x, y, s, k + 1, True)

    add(0, -V, V, 0, 0, False)

    def union(intervals):
        if not intervals:
            return None
        (lo, hi), *rest = sorted(intervals)
        for x, y in rest:
            assert x < hi, (V, c, intervals)
            hi = max(hi, y)
        return lo, hi

    return [[union(d.get(k)) for k in range(1 + max(parts[0]))] for d in parts]


def greedy(V, c):
    J = []
    for i in range(len(c)):
        if J and i == J[-1] + 1:
            continue
        if reachable(V, c[: i + 1], J + [i]):
            J.append(i)
    return 2 + len(J)


def groups():
    yield "prior", [(V, c) for _, _, V, c in samples()]
    for d in range(7):
        yield "all" + str(d), [(3, c) for c in product((1, 2, 5, 6, 7), repeat=d)]
    rng = Random(191017)
    for d in range(7, 15):
        yield "additional" + str(d), [
            (10, tuple(rng.randint(1, 21) for j in range(d))) for _ in range(32)
        ]

    # Post hoc: first counterexample from an edge-biased exploratory stream,
    # its smaller physical realization, then a separate small product grid.
    rng = Random(71009)
    for d in range(5, 7):
        for _ in range(7000):
            alphabet = (1, 2, 5, 10, 20, 100, 120, 160, 190, 195, 198, 199)
            c = tuple(rng.choice(alphabet) for _ in range(d))
            if greedy(100, c) < worst(100, c):
                break
        else:
            continue
        break
    assert c == (198, 10, 1, 1, 100, 199)
    w = (19, 2, 1, 1, 10, 19)
    assert facets((35, 3, 1, 1, 1, 19, 19), 10, w) == (5, 546, 8795)
    yield "posthoc", [(100, c), (10, w)]
    yield "edge6", [(10, c) for c in product((1, 2, 10, 19), repeat=6)]


def run():
    for name, grids in groups():
        count = fail = 0
        first = None
        for V, c in grids:
            old = off = [(-V, V)]
            for b in c:
                old, off = step(V, b, old, off)
            full, skip = brute(V, c)
            k = worst(V, c)
            assert (old, off) == (full, skip) and k == 1 + len(full), (
                V,
                c,
                old,
                off,
                full,
                skip,
            )
            count += 2 * len(full)
            g = greedy(V, c)
            assert g <= k
            if g < k:
                fail += 1
                if first is None:
                    first = (V, " ".join(map(str, c)), g, k)
        yield (name, len(grids), count, fail, *(first or ("", "", "", "")))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    rows = list(run())
    print(
        "OK",
        tuple(sum(r[i] for r in rows) for i in (1, 2, 3)),
        "cases, states and greedy failures",
    )
    if len(sys.argv) > 1:
        with Path(sys.argv[1]).open("w", newline="", encoding="utf8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(
                "group cases states greedy_misses first_V first_c first_greedy first_optimal".split()
            )
            w.writerows(rows)
