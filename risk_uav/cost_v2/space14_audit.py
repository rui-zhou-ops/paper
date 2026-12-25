"""Cross-check with all subintervals, independent of longest-prefix optimization."""

from functools import lru_cache
from fractions import Fraction as F
from space7_count import load, incidence, save, guard, Path, sys, read, pd, np
from space14_bounds import P


def verify(y, t, e, T):
    # Evaluate strict inequalities exactly for binary64 centers and integer timestamps.
    i, k = e[0], e[-1]
    if len(e) == 2:
        r = 2 * T + 30 * (t[k] - t[i])
        a = [y[k][d] - y[i][d] for d in range(2)]
    else:
        j = e[1]
        l, r = t[j] - t[i], t[k] - t[j]
        a = [y[j][d] - (r * y[i][d] + l * y[k][d]) / (l + r) for d in range(2)]
        r = 2 * T + 4 * l * r
    assert a[0] ** 2 + a[1] ** 2 > r * r


def brute_dp(n, E, c, m):
    # Enumerate all nonempty subintervals. Their costs are capped at m+1.
    E = sorted(E, key=lambda p: (p[-1] - p[0], p))
    covers = [0] * n
    for r, e in enumerate(E):
        for j in e:
            covers[j] |= 1 << r

    @lru_cache(None)
    def cost(mask, b):
        if not mask:
            return 0
        if b == 0:
            return 1
        edge = E[(mask & -mask).bit_length() - 1]
        return min([b + 1] + [1 + cost(mask & ~covers[p], b - 1) for p in edge])

    H = np.full((n + 1, n + 1), m + 1, dtype=int)
    for i in range(n):
        ends = [0] * (n + 1)
        for r, e in enumerate(E):
            if e[0] >= i:
                ends[e[-1] + 1] |= 1 << r
        mask = 0
        for j in range(i + 1, n + 1):
            mask |= ends[j]
            H[i, j] = cost(mask, m)
    cost.cache_clear()
    d = H[0].copy()
    z = [int(d[n])]
    for k in range(c):
        d = np.minimum(d, (d[:, None] + H).min(axis=0))
        z.append(int(d[n]))
    return z


def run(prior, risk, out):
    guard(out)
    _, u = load(prior, risk)
    x = read(out / "full.csv")
    stats = []
    for (p, T), a in x.groupby(["path", "threshold"]):
        g = u[u.path == p]
        n = len(g)
        h = g.stamp.to_numpy() - g.stamp.iloc[0]
        y = g[["tx", "ty"]].to_numpy()
        M = incidence(y, h / 1e6, T)
        E = [tuple(map(int, M[r].indices)) for r in range(M.shape[0])]
        times = [F(int(v), 10**6) for v in h]
        centers = [tuple(map(F, xy)) for xy in y]
        for e in E:
            verify(centers, times, e, int(T))
        z = brute_dp(n, E, len(a) - 1, int(a.lower.iloc[0]))
        assert list(a.k) == list(range(len(z)))
        assert all(l <= s for l, s in zip(z, a.simple))
        stats.append(
            dict(
                threshold=T,
                intervals=n * (n + 1) // 2,
                verified=len(E),
                compared=len(z),
                equal=sum(i == j for i, j in zip(z, a.lower)),
            )
        )
        print(p, T, z, list(a.lower), flush=True)
    table = pd.DataFrame(stats).groupby("threshold").sum().reset_index()
    save(P / "audit.csv", table)
    print(table)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
