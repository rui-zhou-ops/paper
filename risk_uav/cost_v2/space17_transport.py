"""Exact post-hoc sparse dual bounds on the four locked sites, in micrometres."""

from space16_data import *
from math import isqrt
from itertools import accumulate, combinations
from fractions import Fraction as F
import space16_triples as tri

tri.D = 10**6


def proof(y, h, upper):
    n = len(y)
    if n <= 4 or upper <= 2:
        return [0 if n <= 4 else upper] * 3
    x, _, _, _, w = cone(y, h, 30, 8, slack=1e-8)
    if score(
        x, y, h, 30, 8, int(np.ceil(1e6 * norm(x - y).max() + 0.0001)), 10**6
    ) not in ((),):
        _, _, _, w = tri.bound(y, h, range(n))
    if w is None:
        return [upper] * 3
    B, _ = stencils(np.array(h) / US, 30, 8)
    keep = sorted(map(int, np.argsort(-norm(B.T @ w), kind="stable")[:4]))
    M = 10**24
    speed = [[int(round(u * M)) for u in row] for row in w[: n - 1]]
    acc = [
        [int(round(u * M / (l + r))) for u in row]
        for row, l, r in zip(w[n - 1 :], h, h[1:])
    ]
    g = [[0, 0] for _ in y]
    for i, row in enumerate(speed):
        for j, u in enumerate(row):
            g[i][j] -= u
            g[i + 1][j] += u
    for i, (row, l, r) in enumerate(zip(acc, h, h[1:])):
        for j, c in enumerate((r, -l - r, l)):
            for a in (0, 1):
                g[i + j][a] += c * row[a]
    assert all(sum(row[j] for row in g) == 0 for j in (0, 1))

    def up(u):
        return isqrt(sum(x * x for x in u)) + 1

    den = max(d for v in y for _, d in (float(x).as_integer_ratio() for x in v))
    Y = [[int(float(x) * den) for x in a] for a in y]

    def dot(a, b):
        return a[0] * b[0] + a[1] * b[1]

    total = sum(map(dot, g, Y))
    if total < 0:
        g = [[-x, -z] for x, z in g]
    N = sum(map(up, g))
    U = US**2
    cost = 30 * US * sum(l * up(z) for l, z in zip(h, speed)) + 4 * sum(
        l * r * (l + r) * up(z) for l, r, z in zip(h, h[1:], acc)
    )
    margin = F(abs(total), den) - F(cost, U)
    times = list(accumulate(h, initial=0))
    coarse = direct = affine = 0
    for i, z in enumerate(g):
        if i in keep:
            continue
        p = up(z)
        c = dot(z, Y[i])
        vals = [c - dot(z, Y[j]) for j in keep]
        timespan = [30 * abs(times[i] - times[j]) for j in keep]
        coarse += min(
            p * (US * up([a - b for a, b in zip(Y[i], Y[j])]) + den * v)
            for j, v in zip(keep, timespan)
        )
        v = F(min(US * a + den * p * b for a, b in zip(vals, timespan)), den * US)
        direct += v
        for a, b in combinations(range(4), 2):
            l = times[i] - times[keep[a]]
            r = times[keep[b]] - times[i]
            if min(l, r) <= 0:
                continue
            alt = F(r * vals[a] + l * vals[b], (l + r) * den) + F(4 * l * r * p, U)
            v = min(v, alt)
        affine += v

    def diff(loss):
        lower = max(0, (margin - loss) * 10**6 // N)
        assert lower <= upper
        return upper - lower

    out = [diff(v) for v in (F(coarse, den * US), direct, affine)]
    assert out[0] >= out[1] >= out[2]
    return out


def run(root):
    b = root / "space17"
    d = read(b / "support.csv").set_index("path")
    out = []
    for p, s, m, y, h in paths(root):
        v = d.loc[p]
        a, j, k = proof(y, h, int(v.hi))
        assert k >= v.dual4_lo
        out.append(dict(path=p, site=s, mixed=m, plain=a, signed=j, bridge=k))
    q = pd.DataFrame(out)
    save(b / "transport.csv", q)
    for k in ("plain", "signed", "bridge"):
        print(k, [(q[k] < i).sum() for i in (100, 1000, 10000, 100000)], q[k].max())


if __name__ == "__main__":
    run(Path(sys.argv[1]))
