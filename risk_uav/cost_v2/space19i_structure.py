"""Post-lock comparison with ALL historical optima, never used to propose a support."""

from space19i_eval import (
    Path,
    sys,
    json,
    sha,
    history,
    historical,
    groups,
    paths,
    width,
    publish,
    pd,
    guard,
    Counter,
)
from space19i_verify import check, T, row, F
from math import isqrt


def weights(y, h, c):
    k = check(y, h, c)
    i, j = c["S"][0], c["S"][-1] + 1
    n = j - i
    z = c["Z"]
    R = c["radius"]
    E0 = isqrt((z[2 * n] - R) * T)
    E1 = isqrt((z[2 * n] + R) * T) + 1
    assert E0 > 0
    a = [F(0)] * n
    m = [F(0)] * n
    v = b = 0
    for l, q in enumerate(c["act"], 2 * n + 1):
        if q < n:
            a[q] = F(z[l] - R, T)
        else:
            coeff, _, cap = row(y[i:j], h[i : j - 1], q)
            mid = coeff[0 if len(coeff) == 2 else 1][0]
            v += int(len(coeff) == 2)
            b += int(len(coeff) == 3)
            for p, t in coeff:
                if p != mid:
                    m[p] += abs(t) * cap * F(z[l] + R, E0)
    zeros = sum(x > 0 and w == 0 for x, w in zip(m, a))

    def ok(r):
        d = r - 1
        if d <= 1:
            return False
        sin2 = min(F(1), F(10, d * d))
        loss = sum(
            min(4 * x / d, sin2 * (9 * x * x / w + 4 * x / d)) if w else 4 * x / d
            for x, w in zip(m, a)
        )
        loss = min(loss, 2 * sum(m) / (d - 1))
        return loss * E1 * 1000 < T

    return dict(
        finite=int(not zeros),
        speed=int(v > 0),
        turn=int(b > 0),
        outside=zeros,
        positive=1,
        can_shorten=int(ok(n - 1)),
        suffices_at_exact_count=int(ok(k)),
    )


def main(root, dest, out):
    guard(dest)
    f = dest / "exact/private_exact.jsonl"
    assert sha(f) == (f.parent / "exact.lock").read_text()
    truth = history(root / "space19f/extra")[0]
    a = []
    d, _ = historical(root, root / "space19f")
    for (p, _, _, y, h), r in zip(
        paths(root), map(json.loads, f.read_bytes().splitlines()), strict=True
    ):
        assert p == r["path"]
        c = r["cert"]
        X = set(c["S"])
        b = truth[p, "F3"]
        sol = b["sols"]
        assert b["complete"] and sol and len(sol[0]) == d.loc[p, "k"]
        opt = [s for s in sol if width(s) == b["W"]]
        sizes = [len(set(s) - X) for s in sol]
        ans = [len(set(s) - X) for s in opt]
        extra = weights(y, h, c) if X else {}
        a.append(
            dict(
                path=p,
                all_inside=int(max(sizes) == 0),
                some_inside=int(min(sizes) == 0),
                both_inside=int(min(ans) == 0),
                mandatory_new=min(sizes),
                for_both=min(ans),
                equal_size=int(len(X) == len(sol[0])),
                changes=int(len(X) == len(sol[0]) and min(sizes) > 0),
                **extra
            )
        )
    z = pd.DataFrame(a).fillna(0).set_index("path").astype(int)
    z.to_csv(dest / "private_structure.csv")
    data = []
    for name, x in groups(d):
        t = z.loc[x.index]
        data.append(dict(group=name, n=len(x), **t.sum().to_dict()))
    publish(data, out, "structure")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(*map(Path, sys.argv[1:]))
