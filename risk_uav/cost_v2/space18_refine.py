"""Recheck only ambiguous thresholds and candidate maxima. Units in the output are nm."""

from space18_orders import (
    paths,
    guard,
    save,
    Path,
    sys,
    pd,
    np,
    threadpool_limits,
    combinations,
)
from space18_six import cone, V, A, score, separate
from math import ceil

U = 10**9
BANDS = (1000, 10000, 100000)


def solve(y, h, Z):
    for slack in (3e-9, 1e-8, 1e-7, 1e-6):
        q, _, u, _, w = cone(y, h, V, A, Z, slack)
        hi = ceil(u * U) + 1
        bad = score(q, y, h, V, A, hi, U)
        if bad is None or not set(bad).issubset(Z):
            continue
        a = hi
        b = 0
        while a - b > 1:
            mid = (a + b) // 2
            if separate(y, h, V, A, mid, Z, w, U):
                b = mid
            else:
                a = mid
        return b, hi
    return 0, 10**18


def improve(y, h, j, r, lo, hi):
    res = [solve(y, h, S) for S in combinations(range(6), 6 - r)]
    a = max(x for x, _ in res)
    b = max(x for _, x in res)
    lo[j] = max(lo[j], a)
    hi[j] = min(hi[j], b)
    assert lo[j] <= hi[j]


def span(lo, hi, a, b):
    L = np.maximum(0, lo[b] - hi[a])
    H = hi[b] - lo[a]
    assert np.all(H >= L)
    return L, H


def run(root, dest, rmin=3):
    guard(dest)
    raw = pd.read_csv(dest / f"private_order{rmin}.csv", dtype={"site": str})
    assert len(raw) == 53732 and not ((raw.L < 5000000) & (raw.U >= 5000000)).any()
    lo = {
        r: raw[f"l{r}" if r < 6 else "L"].to_numpy(copy=True) * 1000
        for r in range(rmin, 7)
    }
    hi = {
        r: raw[f"u{r}" if r < 6 else "U"].to_numpy(copy=True) * 1000
        for r in range(rmin, 7)
    }
    todo = {r: set() for r in lo}
    for a, b in combinations(lo, 2):
        L, H = span(lo, hi, a, b)
        use = H >= L.max()
        for T in BANDS:
            use |= (L <= T * 1000) & (H >= T * 1000)
        ix = set(map(int, np.flatnonzero(use)))
        todo[a] |= ix
        todo[b] |= ix
    print("windows to polish", [(k, len(v)) for k, v in todo.items()], flush=True)
    j = 0
    with threadpool_limits(limits=1):
        for _, s, _, y, h in paths(root):
            for i in range(len(y) - 5):
                assert s == raw.site.iat[j]
                for r in lo:
                    if j in todo[r]:
                        improve(y[i : i + 6], h[i : i + 5], j, r, lo[r], hi[r])
                j += 1
    assert j == 53732
    for r in range(rmin, 6):
        lo[r + 1] = np.maximum(lo[r + 1], lo[r])
    for r in range(5, rmin - 1, -1):
        hi[r] = np.minimum(hi[r], hi[r + 1])
    assert all((lo[r] <= hi[r]).all() for r in lo)
    tab = []
    for a, b in combinations(lo, 2):
        low, high = span(lo, hi, a, b)
        for site in ["08", "09", "10", "13", "all"]:
            mask = (
                np.ones(j, dtype=bool) if site == "all" else raw.site.to_numpy() == site
            )
            for tag, ind in [
                ("all", mask),
                ("covered", mask & (raw.group.to_numpy() == "covered")),
                ("excluded", mask & (raw.group.to_numpy() == "excluded")),
                ("ge5", mask & (lo[6] >= 5 * U)),
                ("lt5", mask & (hi[6] < 5 * U)),
            ]:
                l = low[ind]
                u = high[ind]
                rec = dict(
                    start=a,
                    end=b,
                    site=site,
                    group=tag,
                    windows=len(l),
                    max_low=l.max() if len(l) else "",
                    max_high=u.max() if len(u) else "",
                    le10um=int((u <= 10000).sum()),
                )
                for T in BANDS:
                    rec[f"pass{T}"] = int((u < T * 1000).sum())
                    rec[f"fail{T}"] = int((l > T * 1000).sum())
                    rec[f"open{T}"] = len(u) - rec[f"pass{T}"] - rec[f"fail{T}"]
                tab.append(rec)
    f = pd.DataFrame(tab)
    name = "precise.csv" if rmin == 3 else "pilot4.csv"
    save(dest / name, f)
    print(f[(f.site == "all") & (f.group == "all")].to_string(index=False))


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        int(sys.argv[3]) if len(sys.argv) > 3 else 3,
    )
