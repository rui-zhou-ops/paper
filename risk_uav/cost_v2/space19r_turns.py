"""Independent integer bounds in 10^-15 m for the two families in the article."""

from space16_data import cone, np, Path, sys
from space19r_scale import write, F, math
from math import isqrt
from threadpoolctl import threadpool_limits

UNIT = 10**15
D = UNIT // 100


def sq(p):
    return sum(v * v for v in p)


def up(p):
    t = sq(p)
    return isqrt(t) + int(isqrt(t) ** 2 < t)


def bound(Y):
    n = len(Y)
    x, _, _, status, m = cone(
        np.array(Y, dtype=float) / UNIT, [100000] * (n - 1), 30, 8, slack=1e-10
    )
    assert m is not None
    X = [tuple(round(float(u) * UNIT) for u in p) for p in x]
    g = [[0, 0] for _ in range(n)]
    cost = 0
    for i, vec in enumerate(m):
        w = [round(float(z) * 10**24) for z in vec]
        # Twice the velocity-displacement and barycentric stencils.
        ids, row, limit = (
            (i, (-2, 2), 6 * UNIT) if i < n - 1 else (i - n + 1, (1, -2, 1), 8 * D)
        )
        assert (
            sq([sum(v * X[ids + j][a] for j, v in enumerate(row)) for a in [0, 1]])
            <= limit**2
        )
        cost += up(w) * limit
        for j, b in enumerate(row):
            for a in (0, 1):
                g[ids + j][a] += b * w[a]
    dot = sum(sum(a * b for a, b in zip(p, q)) for p, q in zip(g, Y))
    low = max(0, (abs(dot) - cost) // sum(map(up, g)))
    high = max(up([a - b for a, b in zip(p, q)]) for p, q in zip(X, Y))
    assert low <= high
    return low, high, status


def cases(r, planar):
    if not planar:
        m = 2 * r - 3
        Y = [(0, 0)] * (2 * m + 1)
        for i in range(m):
            Y[2 * i + 1] = ((-1) ** i * 5 * D, 0)
        return Y, range(2), 0
    n = 4 * r + 1
    e = [(1, 0), (0, 1), (-1, 0), (0, -1)] * (r + 1)
    b = [(0, 0)] + e[1 : n - 1] + [(0, 0)]
    Y = []
    for i in range(n):
        g = [
            sum(
                b[j][a] * (-2 if i == j else 1)
                for j in range(max(i - 1, 0), min(i + 2, n))
            )
            for a in (0, 1)
        ]
        assert sq(g) in (1, 4, 5)
        q = isqrt(D**2 // sq(g))
        Y.append(tuple(-4 * D * e[i][a] + g[a] * q for a in (0, 1)))
    return Y, range(3), 3  # Starts 0,1 and the interior, up to orthogonal reversal.


def run():
    rows = []
    for planar in [False, True]:
        last = None
        for j in range(2, 9):
            r = 2**j
            Y, starts, err = cases(r, planar)
            bb = [bound(Y[i : i + r]) for i in starts]
            QL = max(a for a, b, s in bb) - err
            QU = max(b for a, b, s in bb) + err
            if not planar:
                m = 2 * r - 3
                b = (r - 1) // 2
                E = F(m * D, m + 1)
                truth = F(b * D, b + 1)
                assert QL <= truth <= QU
                l = u = E - truth
            else:
                l, u = D - QU, D - QL
                assert u >= F(D, 18 * r * r) and l <= 3 * math.pi**2 * D / r**2
            assert 0 < l <= u
            a = float(l / D)
            b = float(u / D)
            rows.append(
                dict(
                    case="spin" if planar else "peaks",
                    n=len(Y),
                    r=r,
                    types=len(bb),
                    solved=sum(s == "Solved" for _, _, s in bb),
                    Q_lo_fm=QL,
                    Q_hi_fm=QU,
                    loss_D_low=a,
                    loss_D_high=b,
                    linear_low=r * a,
                    linear_high=r * b,
                    quadratic_low=r * r * a,
                    quadratic_high=r * r * b,
                    order_lo=math.log2(last[0] / b) if last else "",
                    order_hi=math.log2(last[1] / a) if last else "",
                )
            )
            last = a, b
    return rows


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable assertions")
    with threadpool_limits(limits=1):
        write(Path(sys.argv[1]), "series", run())
