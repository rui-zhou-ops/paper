"""After both locks. Diagnose misses without changing or rescoring either selector."""

from space19d_tables import cases, groups
from space19d_eval import (
    loadrounds,
    Path,
    guard,
    paths,
    sys,
    np,
    pd,
    precision,
    threadpool_limits,
    old,
)
from space19d_algo import attempt, sq, IntegerProof, LEVELS
from itertools import combinations


def run(root, dest, out):
    guard(dest)
    if not __debug__:
        raise ValueError("Enable assertions")
    _, m = loadrounds(dest)
    _, e = loadrounds(dest, "extra")
    a = cases(root, dest)
    oldtab = old(root)["support"]
    cols = []
    for p, s, mix, y, h in paths(root):
        r = a.loc[p]
        d = m[0][p, "D5"]
        f = e[0][p, "D7"]["events"]["1000"]
        k = int(r.k)
        for j in range(3):
            assert m[j][p, "D5"]["cap"] == d["cap"]
            for method in ("D1", "D2", "D3", "D4"):
                z = m[j][p, method]
                assert z["cap"] == m[0][p, method]["cap"]
                if z["first4"]:
                    assert z["first4"][:3] == m[0][p, method]["first4"][:3]
        P = IntegerProof(y, h)
        y = np.ascontiguousarray(y)

        def check(S):
            t = attempt(P, y, tuple(sorted(S)), dict(full=0, sub=0, bad=0, attempt=0))
            assert t
            return t

        memo = {}

        def classify(S):
            key = tuple(sorted(S))
            if key not in memo:
                z = check(S)
                l, u = precision(y, h, int(r.lo), int(r.hi), key, *z[:2])
                memo[key] = (l, u)
            l, u = memo[key]
            assert l <= u and (u < 1000 or l >= 1000)
            return u < 1000

        if d["events"]["1000"]["why"] == "reuse":
            assert not classify(d["cap"]) and r.D5gaplo >= 1000
        else:
            assert r.D5gaphi < 1000
        v = dict(
            path=p,
            over=int(f["size"] > k),
            weak=0,
            wrong=0,
            in_set=0,
            outside_set=0,
            extra=f["size"] - k,
        )
        if f["size"] > k:
            _, _, U, _, rows, _ = check(range(len(y)))
            assert rows and U == f["U"]
            rank = sorted(range(len(y)), key=lambda i: (-sq(rows[2][i]), i))
            assert sorted(rank[: f["size"]]) == f["S"]
            assert (
                P.lower(rows, f["S"]) == f["L"] and U - P.lower(rows, rank[:k]) >= 1000
            )
            ok = classify(rank[:k])
            v["weak"] = int(ok)
            v["wrong"] = int(not ok)
            inside = ok or any(classify(S) for S in combinations(f["S"], k))
            v["in_set"] = int(inside)
            v["outside_set"] = int(not inside)
        for tag in ("D1", "D2", "D3", "D4"):
            o = m[0][p, tag]
            if o["first4"] is None:
                assert o["events"]["1000"]["why"] == "analytic"
                continue
            l, u, upper, _ = o["first4"]
            val = r[tag + "gaphi"] < 1000
            if val and upper - l >= 1000:
                v[tag + "gap"] = 1
                v[tag + "upper"] = int(int(r.hi) - l < 1000)
                v[tag + "low"] = int(upper - int(r.hi) >= 1000)
        cols.append(v)
    q = pd.DataFrame(cols).set_index("path").fillna(0).astype(int)
    res = []
    for group, x in groups(a):
        g = q.loc[x.index]
        res.append(dict(group=group, count=len(g), **g.sum().to_dict()))
    pd.DataFrame(res).to_csv(out / "audit.csv", index=False, lineterminator="\n")
    print(res[0], flush=True)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run(*map(Path, sys.argv[1:]))
