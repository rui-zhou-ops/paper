"""A second window cover via a rectangle sweep and a direct greedy-cut check at one post-hoc threshold."""

from space16_data import *
import space16_triples as tri
from space16_branch import split3
from itertools import combinations

tri.D = 10**6
L = 5000000


def bound(y, h, q=4, target=1000):
    n = len(y)
    lo, hi, x, w = tri.bound(y, h, range(n))
    if hi <= L:
        return lo, hi, 0, hi, ()
    assert w is not None
    B, _ = stencils(np.array(h) / US, 30, 8)
    rank = list(map(int, np.argsort(-norm(B.T @ w), kind="stable")))
    best = 0
    chosen = ()
    for S in combinations(rank[:7], min(q, n)):
        a = tri.bound(y, h, S)[0]
        if a > best:
            best = a
            chosen = S
        if hi - best < target:
            break
    if hi - best < target:
        return lo, hi, best, hi, chosen
    l, u, a, b, _ = split3(y, h, q)
    assert a <= hi and b >= best
    # A second subset can force a LOWER bound on the joint radius for every window
    # in the same rectangle. The whole-window order-four upper bound is hereditary.
    for k in (5, 6, 8, 12):
        R = tuple(set(rank[:k]) | set(chosen))
        z = tri.bound(y, h, R)[0]
        if z - max(L, b) >= target:
            return z, min(hi, u), best, b, R
    return max(lo, l), min(hi, u), max(a, best), b, ()


def sweep(y, h):
    n = len(y)
    rect = np.zeros((n + 1, n + 1), dtype=np.int64)
    # Visit by decreasing window length. A separately checked witness makes its whole rectangle safe.
    marked = np.zeros((n + 1, n + 1), bool)
    tested = large = 0
    hard = np.zeros_like(marked)
    gap_lo = gap_hi = 0

    def cover(a, b, c, d):
        rect[a, c] += 1
        rect[b + 1, c] -= 1
        rect[a, d + 1] -= 1
        rect[b + 1, d + 1] += 1
        marked[a : b + 1, c : d + 1] = True

    for length in range(n, 0, -1):
        for i in range(n - length + 1):
            j = i + length - 1
            if marked[i, j]:
                continue
            tested += 1
            l, u, a, b, S = bound(y[i : j + 1], h[i:j])
            if u <= L:
                cover(i, j, i, j)
            else:
                if S:
                    cover(i, i + min(S), i + max(S), j)
                else:
                    cover(i, i, j, j)
                low, high = max(0, l - max(L, b)), max(0, u - max(L, a))
                gap_lo = max(gap_lo, low)
                gap_hi = max(gap_hi, high)
                assert (high < 1000 or low >= 1000) and high < 10000
                if high >= 1000:
                    aa, bb = (i + min(S), i + max(S)) if S else (i, j)
                    hard[i : aa + 1, bb : j + 1] = True
    large = int(hard.sum())
    assert rect.cumsum(0).cumsum(1)[np.triu_indices(n)].min() > 0
    return dict(probes=tested, mm_windows=large, omega_lo=gap_lo, omega_hi=gap_hi)


def cuts(y, h, t, r):
    calls = 0
    n = len(y)

    def passed(i, j):
        nonlocal calls
        calls += 1
        x, g = y[i:j], h[i : j - 1]
        a, b, q, w = tri.bound(x, g, range(j - i))
        if b <= t:
            return True
        if r:
            B, _ = stencils(np.array(g) / US, 30, 8)
            S = np.argsort(-norm(B.T @ w), kind="stable")[:4]
            if tri.bound(x, g, S)[0] > t:
                return False
            _, _, a, b, _ = split3(x, g, 4)
        assert a > t or b <= t, (r, t, a, b)
        return b <= t

    i = c = 0
    while i < n:
        if passed(i, n):
            break
        a, b = i + 1, n
        while b - a > 1:
            j = (a + b) // 2
            if passed(i, j):
                a = j
            else:
                b = j
        i = a
        c += 1
    return c


def main(root):
    b = root / "space17"
    guard(b / "sweep2")
    d = read(b / "support.csv").set_index("path")
    rows = []
    import json

    for p, s, m, y, h in paths(root):
        if d.loc[p].hi <= L:
            continue
        f = b / "sweep2" / f"{p}.json"
        if not f.exists():
            z = sweep(y, h)
            out = {
                k: cuts(y, h, t, r)
                for k, t, r in [
                    ("local4", 9227000, True),
                    ("full", 9227000, False),
                    ("wide", 9228000, False),
                ]
            }
            save(f, dict(path=p, site=s, **out, **z))
        rows.append(json.loads(f.read_bytes()))
    x = pd.DataFrame(rows)
    save(b / "sweep.csv", x)
    print(
        len(x),
        x.groupby("site")[["probes", "mm_windows", "local4", "full", "wide"]].sum(),
        x.omega_lo.max(),
        x.omega_hi.max(),
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
