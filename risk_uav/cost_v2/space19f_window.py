"""Post hoc, no interval pruning. Refute every candidate of width J-1 if needed."""

from space19f_audit import (
    verify,
    extra,
    paths,
    groups,
    publish,
    threadpool_limits,
    pd,
    Path,
    sys,
    width,
)
from space19f_algo import IntegerProof, stats, attempt
from space18_refine import solve as nano


def independent(root, dest, out):
    d, main = verify(root, dest)
    locked = extra(dest / "extra")[0]
    rows = {}
    for p, _, _, y, h in paths(root):
        r = locked[p, "F3"]
        k = len(r["S"])
        J = width(r["S"])
        assert r["complete"] and J == r["W"]
        S = main[0][p, "F2"]["events"]["1000"]["S"]
        need = min(len(set(v) - set(S)) for v in r["sols"] if width(v) == J)
        assert (need == 0) == (width(S) == J and len(S) == k)
        checks = fine = 0
        if k > r["m"] and J > k:
            for i in range(len(y) - J + 2):
                j = i + J - 1
                Y = y[i:j]
                H = h[i : j - 1]
                z = attempt(IntegerProof(Y, H), Y, tuple(range(len(Y))), stats())
                if z is None or d.loc[p, "lo"] - z[1] < 1000:
                    fine += 1
                    assert nano(y, h, ())[0] - nano(Y, H, ())[1] >= 10**6
                checks += 1
        rows[p] = dict(
            fixed=int(k == r["m"]),
            by_size=int(k > r["m"] and J == k),
            tested=int(checks > 0),
            windows=checks,
            fine=fine,
            miss_k=int(len(S) > k),
            miss_span_only=int(len(S) == k and width(S) > J),
            one=int(need == 1),
            two=int(need == 2),
            three_or_more=int(need >= 3),
            max_add=need,
        )
    z = pd.DataFrame.from_dict(rows, orient="index")
    public = []
    for g, x in groups(d):
        q = z.loc[x.index]
        public.append(
            dict(
                group=g,
                count=len(x),
                **{k: int(q[k].sum()) for k in q.columns if k != "max_add"},
                max_add=q.max_add.max()
            )
        )
    publish(public, out, "window")


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        independent(*map(Path, sys.argv[1:]))
