"""Bound the transition from a positive four-point cut gap to no gap, for all t>=5 m."""

from space17_envelope import *
from functools import lru_cache
import os


def critical(y, h):
    n = len(y)

    @lru_cache(None)
    def radii(i, j):
        g = h[i : j - 1]
        x = y[i:j]
        l, u, _, w = tri.bound(x, g, range(j - i))
        if u <= L:
            return l, u, 0, u
        B, _ = stencils(np.array(g) / US, 30, 8)
        S = np.argsort(-norm(B.T @ w), kind="stable")[:4]
        a = tri.bound(x, g, S)[0]
        if u - a < 10:
            return l, u, a, u
        e, f, v, b, _ = split3(x, g, 4)
        return max(l, e), min(u, f), max(a, v), b

    def profile(t, idx):
        # Greedy certificates. Passing upper predicates gives an achievable cut count,
        # while rejected lower predicates produce disjoint bad intervals.
        i = cost = 0
        while i < n:
            if radii(i, n)[idx] <= t:
                break
            a, b = i + 1, n
            while b - a > 1:
                j = (a + b) // 2
                if radii(i, j)[idx] <= t:
                    a = j
                else:
                    b = j
            cost += 1
            i = a
        return cost

    result = []
    assert profile(L, 1) == profile(L, 2) == 10
    for k in range(10):

        def pin(idx):
            l, u = L, radii(0, n)[1]
            assert profile(l, idx) > k and profile(u, idx) <= k
            while u - l > 1:
                m = (u + l) // 2
                if profile(m, idx) <= k:
                    u = m
                else:
                    l = m
            # The final lower endpoint fails with k cuts, upper endpoint succeeds.
            return u

        a, b, c, d = map(pin, range(4))
        assert a <= b and c <= d
        result.append(
            dict(
                k=k,
                all_lo=a - 1,
                all_hi=b,
                four_lo=c - 1,
                four_hi=d,
                gap_upper=b - c + 1,
            )
        )
    return result


def main(root):
    b = root / "space17"
    d = read(b / "sweep.csv").set_index("path")
    assert (d.mm_windows > 0).sum() == 1
    z = []
    res = None
    for p, s, m, y, h in paths(root):
        if p not in d.index:
            continue
        if d.loc[p].mm_windows > 0:
            assert s == "09"
            res = critical(y, h)
            print(res, flush=True)
        z.append(
            dict(
                path=p,
                site=s,
                local4=cuts(y, h, 9226878, True),
                wide=cuts(y, h, 9229582, False),
            )
        )
    q = pd.DataFrame(z)
    save(b / "transition.csv", q)
    save(b / "knots.csv", pd.DataFrame(res))
    print(q.groupby("site")[["local4", "wide"]].sum(), flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
