"""Exact floors of analytic lower bounds and comparisons with six-point intervals."""

from space18_orders import paths, guard, save, Path, sys, pd, np, combinations
from math import isqrt
from itertools import accumulate


def formulas(y, h):
    t = [0] + list(accumulate(h))
    pairs = [[float(x).as_integer_ratio() for x in u] for u in y]
    d = max(b for row in pairs for a, b in row)
    x, z = zip(*([a * (d // b) for a, b in row] for row in pairs))
    pair = chord = 0
    for i, k in combinations(range(6), 2):
        xy = (x[i] - x[k]) ** 2 + (z[i] - z[k]) ** 2
        dist = isqrt(xy * 10**18) // d
        pair = max(pair, (dist - 30000 * (t[k] - t[i])) // 2)
        for j in range(i + 1, k):
            a = t[j] - t[i]
            b = t[k] - t[j]
            xy = sum((b * v[i] + a * v[k] - (a + b) * v[j]) ** 2 for v in (x, z))
            pm = isqrt(xy * 10**24) // (d * (a + b))
            chord = max(chord, (pm - 4 * a * b) // 2000)
    return pair, chord


def run(root, dest, refine=True):
    guard(dest)
    raw = pd.read_csv(dest / "private_six.csv", dtype={"site": str})
    data = []
    updates = []
    for _, s, _, y, h in paths(root):
        for i in range(len(y) - 5):
            assert s == raw.site.iat[len(data)]
            Y = y[i : i + 6]
            H = h[i : i + 5]
            data.append(formulas(Y, H))
            idx = len(data) - 1
            if refine:
                for b in (data[-1][0], max(data[-1])):
                    if any(
                        raw.L.iat[idx] * 1000 - b - 1 <= T <= raw.U.iat[idx] * 1000 - b
                        for T in [10**6, 10**7, 10**8]
                    ):
                        from space18_refine import solve

                        updates.append((idx, *solve(Y, H, ())))
                        break
    assert len(data) == len(raw) == 53732
    p, c = np.array(data, dtype="int64").T
    L = raw.L.to_numpy() * 1000
    U = raw.U.to_numpy() * 1000
    for i, l, u in updates:
        L[i] = max(L[i], l)
        U[i] = min(U[i], u)
    assert (L <= U).all()
    b = np.maximum(p, c)
    assert np.all(b <= U)
    L = np.maximum(L, b)
    assert ((L >= 5 * 10**9) | (U < 5 * 10**9)).all()
    out = []
    for site in ("08", "09", "10", "13", "all"):
        mask = np.ones(len(p), bool) if site == "all" else raw.site.to_numpy() == site
        for group, use in [
            ("all", mask),
            ("ge5", mask & (L >= 5 * 10**9)),
            ("lt5", mask & (U < 5 * 10**9)),
        ]:
            for key, arr in [("pair", p), ("both", b)]:
                l = np.maximum(0, L - arr - 1)[use]
                u = (U - arr)[use]
                row = dict(
                    site=site,
                    group=group,
                    bound=key,
                    windows=len(l),
                    max_low=l.max() if len(l) else "",
                    max_high=u.max() if len(u) else "",
                    le10um=(u <= 10000).sum(),
                )
                for T in (1000, 10000, 100000):
                    row[f"pass{T}"] = (u < T * 1000).sum()
                    row[f"fail{T}"] = (l > T * 1000).sum()
                    row[f"open{T}"] = len(u) - row[f"pass{T}"] - row[f"fail{T}"]
                out.append(row)
    z = pd.DataFrame(out)
    save(dest / ("reasons.csv" if refine else "reasons_raw.csv"), z)
    print(z.tail(6).to_string(index=False))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), "--raw" not in sys.argv)
