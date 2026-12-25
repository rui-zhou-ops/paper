"""Threshold counts via nesting. Higher orders run only on cases unresolved by triples."""

from space16_data import *
from space16_branch import split3
import space16_triples as triples
import os


def main(root):
    b = root / "space16"
    df = read(b / "fine.csv")
    df["gl"] = np.maximum(0, df.all_lo - df.triple_hi)
    df["gu"] = np.maximum(0, df.all_hi - df.triple_lo)
    pick = df[df.gu >= 10000]
    assert len(pick) == 22 and (pick.gl >= 10000).all()
    triples.D = 10**6
    raw = {p: (y, h) for p, s, m, y, h in paths(root) if p in set(pick.path)}
    rows = []
    for z in pick.itertuples():
        y, h = raw[z.path]
        a, b = z.gl, z.gu
        for order in [4, 5]:
            l, u, x, yu, calls = split3(y, h, order)
            assert x <= u and l <= z.all_hi and u >= z.all_lo and l - yu <= b
            a, b = max(0, l - yu), min(b, u - x)
            assert a <= b
            rows.append(
                dict(path=z.path, site=z.site, order=order, lo=a, hi=b, calls=calls)
            )
    q = pd.DataFrame(rows)
    save(root / "space16/orders.csv", q)
    r = []
    for o, d in q.groupby("order"):
        for label, z in [("all", d)] + list(d.groupby("site")):
            row = dict(
                order=o,
                group=label,
                rechecked=len(z),
                max_lo_checked=z.lo.max() / 1e6,
                max_hi_checked=z.hi.max() / 1e6,
            )
            for cm in [1, 10, 50, 100]:
                row[f"ge_{cm}cm"] = (z.lo >= cm * 10000).sum()
                assert (z.lo >= cm * 10000).sum() == (z.hi >= cm * 10000).sum()
            r.append(row)
    out = pd.DataFrame(r)
    save(Path(os.environ.get("SPACE16_EXPORT", PUB)) / "orders.csv", out)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
