"""Independent radius checks on ambiguous thresholds plus grid-level repeat of the new separations."""

import space16_triples as triples
from space16_branch import split3
from space16_front import *
from math import comb


def refined(root):
    base = root / "space16"
    x = read(base / "tree.csv")
    others = read(base / "all3.csv")
    m = x.merge(others, on="path", suffixes=["", "2"])
    assert len(x) == 1141 and x.path.is_unique and len(m) == 104 and m.mixed.eq(1).all()
    for obj in ("triple", "all"):
        assert (m[obj + "_hi"] >= m[obj + "_lo2"]).all() and (
            m[obj + "_lo"] <= m[obj + "_hi2"]
        ).all()
    data = {p: (s, y, h) for p, s, mixed, y, h in paths(root)}
    rows = pd.concat([read(p) for p in base.glob("curves*.csv")])
    for z in rows[rows.added > 0].itertuples():
        s, y, h = data[z.path]
        checked = profile(y, h, z.v, z.a, z.t)
        assert all(str(getattr(z, k)) == str(v) for k, v in checked.items())
    # Refine borderline counts and the largest gap with a finer grid.
    low = x.all_lo - x.triple_hi
    high = x.all_hi - x.triple_lo
    flag = low == low.max()
    for gap in (100, 1000, 5000, 10000):
        flag |= (low < gap) & (high >= gap)
    triples.D = 10**6
    codes = ["all_lo", "all_hi", "triple_lo", "triple_hi"]
    x[codes] = x[codes] * 100
    for idx in x.index[flag]:
        s, y, h = data[x.loc[idx, "path"]]
        left = split3(y, h)
        right = triples.all3(y, h, range(len(y)))
        print(s, len(y), left, right, flush=True)
        for i in (0, 2):
            assert max(left[i], right[i]) <= min(left[i + 1], right[i + 1])
        x.loc[idx, codes] = [
            max(left[0], right[0]),
            min(left[1], right[1]),
            max(left[2], right[2]),
            min(left[3], right[3]),
        ]
    save(base / "fine.csv", x)


if __name__ == "__main__":
    refined(Path(sys.argv[1]))
