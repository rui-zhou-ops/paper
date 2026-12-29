"""Score only after all 19O predictions have been sealed."""

from collections import Counter
from space19m_report import joined, opened, save, median, groups, Path, sys
from space19m_search import covers
from space19o_search import METHODS


def compute(root, src, out):
    data, lock = opened(src)
    REF, _ = joined(root, root / "space19m/private/run1")
    base, _ = opened(root / "space19n/private/run1")
    assert len(data) == 1141
    for x, r, z in zip(data, REF, base, strict=True):
        for key in ("path", "site", "w", "n", "left", "k0"):
            assert x[key] == r[key] == z[key]
        x.update(k=r["k"], W=r["W"])
        for m in METHODS:
            u = x[m]
            if m in ("N2", "N4"):
                assert u == z[m]
            if m == "O2":
                assert u == x["N2" if x["w"] <= 4 else "N4"]
            assert 0 <= u["A"] <= x["n"] - u["W"]
            assert x["W"] <= u["W"] <= x["w"]
            if u["full"]:
                assert u["W"] == x["W"] and covers(
                    x["n"], u["W"] - 1, u.get("proof", [])
                )
                assert (u["A"], u["W"]) in [
                    (z[b]["A"], z[b]["W"]) for b in ("N2", "N4")
                ]
    lines = []
    for group, L in groups(data) + [
        ("short", [x for x in data if x["w"] <= 4]),
        ("long", [x for x in data if x["w"] > 4]),
    ]:
        for m in METHODS:
            f = Counter()
            for x in L:
                f.update({k: v for k, v in x[m].items() if k != "proof"})
            t = [sum(x["times"][m][j] for x in L) for j in range(3)]
            fields = (
                "path",
                "shift",
                "analytic",
                "triple",
                "line",
                "drift",
                "split",
                "cones",
            )
            assert sum(f[k] for k in fields) == f["checked"]
            lines.append(
                dict(
                    group=group,
                    method=m,
                    n=len(L),
                    proved=f["full"],
                    width=f["W"],
                    shorter=sum(x[m]["W"] < x["w"] for x in L),
                    **{k: f[k] for k in ("checked",) + fields + ("fine", "unknown")},
                    ns1=t[0],
                    ns2=t[1],
                    ns3=t[2],
                    median_ns=median(t)
                )
            )
    out.mkdir(parents=True, exist_ok=True)
    save(out / "window.csv", lines)
    save(out / "setup.csv", [lock["ns"]])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    compute(*map(Path, sys.argv[1:]))
