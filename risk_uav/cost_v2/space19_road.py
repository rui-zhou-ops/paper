"""19C, post-hoc, frozen development caches only. Aggregate export only."""

import hashlib, sys
from pathlib import Path
from math import isqrt
from space16_data import paths, read, guard, DEV, stencils, norm, np, pd
import space16_triples as tri
from space19_cert import certificate, limits, F, U

LOCK19 = {
    "support": "d9c078baa34587ca9d4dd68c69276d1fbfb285dff51ae7d1fd20b68be39265ce",
    "transport": "1158f9753fd6274368af2aa358d0dc353a409293bd8d51cf4ac085b928de9140",
}
tri.D = U


def radius(y):
    # Ceiling of distance in whole metres + 1, or a micrometre upper bound
    # at the midpoint of the bounding box. All coordinates exact.
    z = [tuple(F(float(x)) for x in row) for row in y]
    c = [(min(u) + max(u)) / 2 for u in zip(*z)]

    def dist2(c):
        return max((x - c[0]) ** 2 + (v - c[1]) ** 2 for x, v in z)

    a = dist2(z[0])
    s = isqrt(a // 1)
    d = dist2(c) * U**2
    b = isqrt(d // 1)
    return F(1 + s + (s * s < a)), F(b + (b * b < d), U)


def measure(h, y, hi):
    if len(y) <= 4 or hi <= 2:
        return (0, 0) if len(y) <= 4 else (hi, hi)
    # Regenerate the unsaved full proposal used for the historical four atoms.
    _, _, _, w = tri.bound(y, h, range(len(y)))
    if w is None:
        return hi, hi
    B, _ = stencils(np.array(h) / U, 30, 8)
    keep = sorted(map(int, np.argsort(-norm(B.T @ w), kind="stable")[:4]))
    M = 10**24
    speed = [tuple(int(round(x * M)) for x in row) for row in w[: len(h)]]
    turn = [
        tuple(int(round(x * M / (l + r))) for x in row)
        for row, l, r in zip(w[len(h) :], h, h[1:])
    ]
    L, L2 = certificate(y, h, keep, speed, turn)
    assert 0 <= max(L, L2) <= hi
    return hi - L, hi - L2


def run(root, out):
    if not __debug__:
        raise ValueError("Assertions required")
    guard(out)
    files = [out / f for f in ("cert.csv", "field.csv")]
    if any(p.exists() for p in files):
        raise FileExistsError("Use a new output directory")
    src = []
    for f, d in LOCK19.items():
        p = root / "space17" / (f + ".csv")
        assert hashlib.sha256(p.read_bytes()).hexdigest() == d
        z = read(p)
        assert len(z) == 1141 and set(z.site) == set(DEV) and z.path.is_unique
        if f == "support":
            for name in ("dual4", "opt4"):
                lower, upper = z[name + "_lo"], z[name + "_hi"]
                assert (lower <= upper).all()
                for threshold in (1000, 10000, 100000):
                    assert ((lower < threshold) == (upper < threshold)).all()
        src.append(z.set_index("path"))
    rows = []
    for p, s, m, y, h in paths(root):
        q, old = [d.loc[p] for d in src]
        assert q.site == old.site == s and q.n == len(y) and q.mixed == old.mixed == m
        a, b = measure(h, y, int(q.hi))
        assert a == old.bridge, "old certificate mismatch"
        assert min(a, b) >= q.dual4_lo
        r1, r2 = radius(y)
        for t in (1000, 10000, 100000):
            d, e = limits(h, r1, F(t, U))
            f, g = limits(h, r2, F(t, U))
            rows.append(
                dict(
                    site=s,
                    n=len(y),
                    long=len(y) > 4 and q.lo >= 1000,
                    um=t,
                    base=a,
                    merged=b,
                    best=min(a, b),
                    dual=q.dual4_hi,
                    opt=q.opt4_hi,
                    old_first=d,
                    new_first=e,
                    old_box=f,
                    new_box=g,
                )
            )
        if len(rows) % 600 == 0:
            print(len(rows) // 3, flush=True)
    df = pd.DataFrame(rows)
    cert, field = [], []
    for t, d in df.groupby("um"):
        assert len(d) == 1141 and d.n.sum() == 58946
        for s, z in [("all", d), *d.groupby("site"), ("long", d[d.long])]:
            a, b = z.base, z.merged
            cert.append(
                dict(
                    group=s,
                    um=t,
                    n=len(z),
                    bridge=(a < t).sum(),
                    merged=(b < t).sum(),
                    gain=((b < t) & (a >= t)).sum(),
                    lost=((b >= t) & (a < t)).sum(),
                    both=(z.best < t).sum(),
                    shorter=((z.best < t) & (z.n > 4)).sum(),
                    dual=(z.dual < t).sum(),
                    optimal=(z.opt < t).sum(),
                    improved=(b < a).sum(),
                    worse=(b > a).sum(),
                    max_old=a.max(),
                    max_new=b.max(),
                )
            )
            for k in ("old_first", "new_first", "old_box", "new_box"):
                field.append(
                    dict(
                        group=s,
                        um=t,
                        method=k,
                        n=len(z),
                        shorter=(z[k] < z.n).sum(),
                        total=z[k].sum(),
                        positions=z.n.sum(),
                    )
                )
    for data, p in zip([cert, field], files):
        tab = pd.DataFrame(data)
        tab.to_csv(p, index=False, lineterminator="\n", mode="x")
        print(tab[tab.group == "all"].to_string(index=False))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
