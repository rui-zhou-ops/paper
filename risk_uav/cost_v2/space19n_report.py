"""Compare sealed predictions with the prior global widths only after generation."""

from space19m_report import opened, joined, groups, save, median, Path, sys
from space19n_search import METHODS, T
from collections import Counter
from space19m_search import covers


def compute(root, src, mass, out):
    X, lock = opened(src)
    M = {r["path"]: r for r in opened(mass)[0]}
    ref, _ = joined(root, root / "space19m/private/run1")
    assert len(X) == 1141 and len(M) == 568
    for r, x in zip(ref, X, strict=True):
        for key in ("path", "site", "n", "w", "k0", "left"):
            assert x[key] == r[key]
        x.update(k=r["k"], W=r["W"])
        if x["w"] >= 4:
            v = M[x["path"]]
            assert v["site"] == x["site"] and v["old"] <= v["sharp"] <= v["symmetric"]
            x["mass"] = v
        for m, label in zip(METHODS, ("B1", "B2", "B1", "B1", "B2"), strict=True):
            z = x[m]
            if m in ("N0", "N1"):
                assert z == r[label]
            if z["full"]:
                assert z["W"] == x["W"] and covers(
                    x["n"], z["W"] - 1, z.get("proof", [])
                )
            assert x["W"] <= z["W"] <= x["w"] and 0 <= z["A"] <= x["n"] - z["W"]
            if r[label]["full"] and z["full"] and not z.get("unknown"):
                assert z["A"] == r[label]["A"]
                assert [v[:2] for v in z.get("proof", [])] == [
                    v[:2] for v in r[label].get("proof", [])
                ]
    sums = []
    stats = []
    for name, L in groups(X):
        for m in METHODS:
            times = [sum(x["times"][m][i] for x in L) for i in range(3)]
            rows = [x[m] for x in L]
            freq = Counter()
            for z in rows:
                freq.update({k: v for k, v in z.items() if k != "proof"})
            fields = (
                "checked",
                "path",
                "shift",
                "analytic",
                "drift",
                "line",
                "triple",
                "cones",
                "fine",
                "unknown",
            )
            assert freq["checked"] == sum(freq[k] for k in fields[1:-2])
            sums.append(
                dict(
                    group=name,
                    method=m,
                    n=len(L),
                    proved=freq["full"],
                    width=freq["W"],
                    shorter=sum(x[m]["W"] < x["w"] for x in L),
                    **{k: freq[k] for k in fields},
                    ns1=times[0],
                    ns2=times[1],
                    ns3=times[2],
                    median_ns=median(times)
                )
            )
        for restrict in [False, True]:
            Q = [
                x["mass"]
                for x in L
                if x["w"] >= 4 and (not restrict or x["w"] > x["W"])
            ]
            stats.append(
                dict(
                    group=name,
                    gains=int(restrict),
                    n=len(Q),
                    **{
                        k: sum(v[k] for v in Q)
                        for k in ("even", "old", "sharp", "symmetric")
                    }
                )
            )
    out.mkdir(exist_ok=True, parents=True)
    save(out / "window.csv", sums)
    save(out / "mass.csv", stats)
    save(out / "setup.csv", [lock["ns"]])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    compute(*map(Path, sys.argv[1:]))
