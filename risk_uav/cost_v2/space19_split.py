"""Post-hoc separation of radius, algebra and overlap. Reads no fitted support lists."""

from space19_road import (
    F,
    U,
    isqrt,
    radius,
    pd,
    guard,
    paths,
    Path,
    sys,
    read,
    LOCK19,
    hashlib,
)
from itertools import accumulate


def ceil_norm(z):
    d = sum(x * x for x in z) * U**2
    a = isqrt(d // 1)
    return F(a + (a * a < d), U)


def line(y, h):
    if not h:
        return None
    t = list(accumulate(h, initial=0))
    v = [(b - a) * U / t[-1] for a, b in zip(y[0], y[-1])]
    speed = ceil_norm(v)
    if speed >= 30:
        return None
    res = [[x - t[i] * b / U for x, b in zip(z, v)] for i, z in enumerate(y)]
    c = [(min(xs) + max(xs)) / 2 for xs in zip(*res)]
    R = max(ceil_norm([a - b for a, b in zip(z, c)]) for z in res)
    return R, speed


def bounds(n, h, R, s, eta):
    if R < eta:
        return (0,) * 3
    if n < 3:
        return (n,) * 3
    ell = F(min(h), U)
    speed = (30 - s) * ell
    old = 16 / min(4 * speed, 8 * ell**2)
    new = max(2 / speed, 4 / (8 * ell**2))
    raw = 1 + old * R**2 // (4 * eta)
    implicit = 1 + old * (R - eta) ** 2 // (4 * eta)
    overlap = 3 + new * (R - eta) ** 2 // (4 * eta)
    return tuple(min(n, max(3, z)) for z in (raw, implicit, overlap))


def run(root, out):
    if not __debug__:
        raise ValueError("Assertions required")
    guard(out)
    file = root / "space17/support.csv"
    assert hashlib.sha256(file.read_bytes()).hexdigest() == LOCK19["support"]
    old = read(file).set_index("path")
    rec = []
    for p, site, _, y, h in paths(root):
        z = [tuple(F(float(x)) for x in row) for row in y]
        n = len(h) + 1
        assert old.loc[p].site == site and old.loc[p].n == n
        _, R = radius(y)
        a = line(z, h)
        for t in (1000, 10000, 100000):
            eta = F(t, U)
            x = bounds(n, h, R, F(0), eta)
            x2 = bounds(n, h, *a, eta) if a else x
            for kind, row in (("box", x), ("either", tuple(map(min, zip(x, x2))))):
                rec.append(
                    dict(
                        site=site,
                        um=t,
                        kind=kind,
                        n=n,
                        available=int(a is not None),
                        long=n > 4 and old.loc[p].lo >= 1000,
                        raw=row[0],
                        implicit=row[1],
                        overlap=row[2],
                    )
                )
    tab = pd.DataFrame(rec)
    result = []
    for (t, k), d in tab.groupby(["um", "kind"]):
        assert len(d) == 1141 and d.n.sum() == 58946
        for s, g in [("all", d), *d.groupby("site"), ("long", d[d.long])]:
            X, Y, Z = g.raw, g.implicit, g.overlap
            b = g.n
            assert (X >= Y).all()
            assert ((Z == 0) == (X == 0)).all()
            result.append(
                dict(
                    um=t,
                    kind=k,
                    group=s,
                    n=len(b),
                    single=(b == 1).sum(),
                    line_ok=g.available.sum(),
                    trivial=(X == 0).sum(),
                    raw=(X < b).sum(),
                    implicit=(Y < b).sum(),
                    overlap=(Z < b).sum(),
                    nonempty=((Z > 0) & (Z < b)).sum(),
                    gain=((Z < b) & (Y == b)).sum(),
                    lost=((Z == b) & (Y < b)).sum(),
                    tighter=(Z < Y).sum(),
                    looser=(Z > Y).sum(),
                    positions=b.sum(),
                    sum_raw=X.sum(),
                    sum_implicit=Y.sum(),
                    sum_overlap=Z.sum(),
                    sum_best=pd.concat([Y, Z], axis=1).min(axis=1).sum(),
                )
            )
    q = pd.DataFrame(result)
    q.to_csv(out / "split.csv", index=False, lineterminator="\n", mode="x")
    print(q[q.group == "all"].to_string(index=False))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
