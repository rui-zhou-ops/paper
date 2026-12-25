"""Can individual observation deletions explain the 1 mm shortfalls?"""

from space16_data import *
import space16_triples as tri
from itertools import combinations

tri.D = 10**6


def test(y, h, z):
    n = len(y)
    _, _, _, w = tri.bound(y, h, range(n))
    B, _ = stencils(np.array(h) / US, 30, 8)
    order = list(map(int, np.argsort(-norm(B.T @ w), kind="stable")))
    # A supporting subset within threshold rules out every omitted position being necessary.
    best = order
    for r in (3, 4, 5):
        if z[f"dual{r}_hi"] < 1000:
            best = order[:r]
            break
    options = []
    if len(best) > 5:
        # First try a few larger supports.
        for r in [6, 7, 8, 10]:
            if r >= n:
                break
            a, b, _, _ = tri.bound(y, h, order[:r])
            if z.hi - a < 1000:
                best = order[:r]
                break
    for i in best:
        l, u, _, _ = tri.bound(y, h, [j for j in range(n) if j != i])
        options.append((max(0, int(z.lo) - u), max(0, int(z.hi) - l)))
    a = sum(l >= 1000 for l, u in options)
    b = sum(u >= 1000 for l, u in options)
    return dict(
        candidates=len(best),
        essential_min=a,
        essential_max=b,
        fifth=sorted([l for l, u in options] + [0] * 5, reverse=True)[4],
    )


def main(root):
    b = root / "space17"
    d = read(b / "support.csv").set_index("path")
    rows = []
    for p, s, m, y, h in paths(root):
        z = d.loc[p]
        if z.opt3_hi < 1000:
            continue
        rows.append(dict(path=p, site=s, mixed=m, **test(y, h, z)))
    q = pd.DataFrame(rows)
    save(b / "essential.csv", q)
    print(
        len(q),
        q.candidates.sum(),
        q.groupby(["essential_min", "essential_max"]).size().to_dict(),
    )
    e = q.join(d[["opt4_lo", "opt5_lo"]], on="path")
    print(
        e[e.opt4_lo >= 1000]
        .groupby(["essential_min", "essential_max"])
        .size()
        .to_dict()
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
