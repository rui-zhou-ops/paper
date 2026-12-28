"""19J: check every choice of the omitted pivot, including both end cases.
Integer arithmetic. Coordinates are twice the paper's Z in fixed Cartesian axes.
"""

import csv, sys
from pathlib import Path
from itertools import product


def sq(z):
    return z[0] ** 2 + z[1] ** 2


def rotated(n):
    e = [(1, 0), (0, 1), (-1, 0), (0, -1)] * (n // 4 + 1)
    b = [(0, 0), *e[1 : n - 1], (0, 0)]
    g = [
        tuple(b[i - 1][a] - 2 * b[i][a] + b[(i + 1) % n][a] for a in (0, 1))
        for i in range(n)
    ]
    assert [sq(t) for t in g] == [1, 5] + [4] * (n - 4) + [5, 1]
    counts = [0] * n
    for omit in range(n):
        for others in product((0, 1), repeat=n - 1):
            mask = others[:omit] + (0,) + others[omit:]
            s = sum(mask)
            if not s:
                continue
            counts[s] += 1
            # All prescribed inner products except the pivot; get it by summation.
            r = [1 if b else -int(0 < i < n - 1) for i, b in enumerate(mask)]
            r[omit] = 0
            r[omit] = 2 - n - sum(r)
            # Parity-prefix formula, instead of forward solving for c.
            c = [r[0], 0]
            for i in range(2, n - 1):
                c.append(
                    (0 if i % 2 else r[0]) + sum(1 + r[j] for j in range(i - 1, 0, -2))
                )
            c.append(-r[-1])
            u = [-v for v in r]
            u[0] = u[-1] = 0
            u[-2] -= c[-2]
            assert max(map(abs, u)) <= 2 * s + 1 and max(map(abs, c)) <= 2 * s
            z = [
                tuple(u[i] * e[i][a] + 2 * c[i] * e[i + 1][a] for a in (0, 1))
                for i in range(n)
            ]
            for i in range(n):
                assert sq(z[i]) <= 25 * s * s
                assert sum(x * y for x, y in zip(z[i], g[i])) == 2 * r[i]
            for j in range(1, n - 1):
                row = tuple(z[j - 1][a] - 2 * z[j][a] + z[j + 1][a] for a in (0, 1))
                assert sum(x * y for x, y in zip(e[j], row)) == -2
                assert sq(row) <= 16 * 25 * s * s
    assert sum(counts) == n * (2 ** (n - 1) - 1)
    return counts


def main():
    records = []
    for n in range(4, 13):
        records.extend((n, i, s) for i, s in enumerate(rotated(n)) if i)
    print("OK", sum(c for n, i, c in records), "subset/pivot combinations")
    if len(sys.argv) > 1:
        with Path(sys.argv[1]).open("w", newline="", encoding="utf8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["n", "kept", "combinations"])
            w.writerows(records)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    main()
