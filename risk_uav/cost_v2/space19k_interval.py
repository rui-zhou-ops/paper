"""Independent open endpoint checks via integer difference-bound matrices."""

from itertools import product
from collections import defaultdict
from csv import writer
from pathlib import Path
import sys
from space19j_dynamic import step


def lists(n):
    yield ()
    for j in range(n):
        for tail in lists(n - j - 2):
            yield (j,) + tuple(x + j + 2 for x in tail)


def project(V, c, J):
    # Vertex 0 is a fixed origin. Scale all bounds by N+1, subtract
    # one on strict edges. A simple cycle/path uses at most N edges.
    N = len(c) + 2
    scale = N + 1
    a = V * scale - 1
    M = 2 * a + 1
    D = [[0 if i == j else M for j in range(N)] for i in range(N)]
    for i in range(1, N):
        D[i][0] = D[0][i] = a
    signs = {j: (-1) ** p for p, j in enumerate(reversed(J))}
    for j, x in enumerate(c):
        t = x * scale
        if j in signs:
            d = t * signs[j]
            D[j + 1][j + 2], D[j + 2][j + 1] = d, -d
        else:
            D[j + 1][j + 2] = D[j + 2][j + 1] = t - 1
    for k in range(N):
        for i in range(N):
            x = D[i][k]
            for j in range(N):
                z = x + D[k][j]
                if z < D[i][j]:
                    D[i][j] = z
            if D[i][i] < 0:
                return None
    assert D[0][-1] % scale and D[-1][0] % scale
    return (int(-D[-1][0] // scale), int(-(-D[0][-1] // scale)))


def union(entries):
    if not entries:
        return None
    (lo, hi), *others = sorted(entries)
    for x, y in others:
        assert x < hi
        hi = max(hi, y)
    return lo, hi


def run():
    for V, alphabet, m in [
        (2, (1, 3, 4, 5), 5),
        (10, (1, 9, 19), 6),
        (1000000, (1, 1999999), 8),
    ]:
        for n in range(1, m + 1):
            cases = count = valid = states = 0
            for c in product(alphabet, repeat=n):
                cases += 1
                d = defaultdict(list)
                for J in lists(n):
                    count += 1
                    pair = project(V, c, J)
                    if pair:
                        valid += 1
                        d[0, len(J)].append(pair)
                        if n - 1 not in J:
                            d[1, len(J)].append(pair)
                t = u = [(-V, V)]
                for b in c:
                    t, u = step(V, b, t, u)
                for k in range((n + 1) // 2 + 1):
                    for j, L in enumerate((t, u)):
                        states += 1
                        assert union(d[j, k]) == (L[k] if k < len(L) else None), (
                            c,
                            k,
                            j,
                        )
            yield V, n, cases, count, valid, states


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    rows = list(run())
    print("grids, lists, feasible, state slots:", *map(sum, list(zip(*rows))[2:]))
    if len(sys.argv) > 1:
        with Path(sys.argv[1]).open("w", newline="", encoding="utf8") as f:
            w = writer(f, lineterminator="\n")
            w.writerow("V steps grids lists feasible slots".split())
            w.writerows(rows)
