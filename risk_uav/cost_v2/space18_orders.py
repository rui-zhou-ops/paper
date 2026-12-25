"""Same six-position windows, smaller support. Integer verification at every early exit."""

from itertools import combinations
from space18_six import solve, Template, score, separate, US, A, V, aggregate
from space18_transfer import paths, guard, save, Path, sys, pd, np, threadpool_limits
import time


def local(model, y, H, U, r):
    if U <= 10:
        return 0, U, 0
    _, _, w = model.solve(y, H)
    a = np.asarray(H, dtype=float)
    g = np.zeros_like(y)
    g[:5] -= w[:5]
    g[1:] += w[:5]
    g[:-2] += w[5:] * (a[1:] / (a[:-1] + a[1:]))[:, None]
    g[1:-1] -= w[5:]
    g[2:] += w[5:] * (a[:-1] / (a[:-1] + a[1:]))[:, None]
    norm = np.linalg.norm(g, axis=1)
    cells = sorted(combinations(range(6), 6 - r), key=lambda S: sum(norm[k] for k in S))
    if separate(y, H, V, A, U - 10, cells[0], w, US):
        return U - 10, U, 0
    lo = 0
    hi = 0
    for k, S in enumerate(cells, 1):
        l, u = solve(y, H, S)
        lo = max(l, lo)
        hi = max(hi, u)
        if U - lo <= 10:
            return lo, U, k
    return lo, min(U, hi), k


def delta(raw):
    rows = []
    for site in ("08", "09", "10", "13", "all"):
        g = raw if site == "all" else raw[raw.site == site]
        for a, b in ((3, 4), (4, 5), (3, 5)):
            low = (g[f"l{b}"] - g[f"u{a}"]).clip(lower=0)
            high = g[f"u{b}"] - g[f"l{a}"]
            assert (high >= low).all()
            row = dict(
                site=site,
                start=a,
                end=b,
                windows=len(g),
                max_low=low.max(),
                max_high=high.max(),
            )
            for T in (1000, 10000, 100000):
                row[f"gain{T}"] = (low > T).sum()
                row[f"open{T}"] = ((low <= T) & (high >= T)).sum()
            rows.append(row)
    return pd.DataFrame(rows)


def run(root, dest):
    guard(dest)
    tic = time.perf_counter()
    raw = pd.read_csv(dest / "private_six.csv", dtype={"site": str})
    assert len(raw) == 53732
    model = Template(6)
    with threadpool_limits(limits=1):
        for r in (4, 3):
            rows = []
            for p, s, _, y, h in paths(root):
                for i in range(len(y) - 5):
                    idx = len(rows)
                    assert s == raw.site.iat[idx]
                    Y = y[i : i + 6]
                    H = h[i : i + 5]
                    U = int(raw.U.iat[idx])
                    l, u, k = local(model, Y, H, U, r)
                    u = min(u, int(raw[f"u{r+1}"].iat[idx]))
                    assert 0 <= l <= u <= U
                    rows.append((l, u, k))
                    if len(rows) % 5000 == 0:
                        print(r, len(rows), time.perf_counter() - tic, flush=True)
            raw[[f"l{r}", f"u{r}", f"k{r}"]] = pd.DataFrame(rows)
            raw["low"] = (raw.L - raw[f"u{r}"]).clip(lower=0)
            raw["high"] = raw.U - raw[f"l{r}"]
            raw["extra"] = raw[f"k{r}"]
            save(dest / f"private_order{r}.csv", raw)
            z = aggregate(raw)
            save(dest / f"actual{r}.csv", z)
            print(z.tail(3).to_string(index=False), flush=True)
    save(dest / "gain.csv", delta(raw))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
