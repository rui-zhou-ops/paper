"""Compare only after both seals."""

from space19m_report import opened, groups, save, Path, sys, median, covers, joined


def score(root, src, new, out):
    X, lock = joined(root, src)
    Y, _ = opened(new)
    for x, y in zip(X, Y, strict=True):
        assert x["path"] == y["path"] and x["B1"] == y["B1"]
        y["k"] = x["k"]
        for m in ("B1", "B3", "B4"):
            s = y[m]
            assert (
                s["W"] == x["W"]
                and s["full"]
                and covers(y["n"], s["W"] - 1, s.get("proof", []))
            )
    rows = []
    for name, L in groups(Y):
        for m in ("B1", "B3", "B4"):
            t = [sum(x["times"][m][i] for x in L) for i in range(3)]
            stats = {
                k: sum(x[m].get(k, 0) for x in L)
                for k in [
                    "checked",
                    "path",
                    "shift",
                    "barrier",
                    "analytic",
                    "cones",
                    "fine",
                    "unknown",
                    "full",
                    "W",
                ]
            }
            rows.append(
                dict(
                    group=name,
                    method=m,
                    **stats,
                    ns1=t[0],
                    ns2=t[1],
                    ns3=t[2],
                    median_ns=median(t)
                )
            )
    save(out / "post.csv", rows)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    score(*map(Path, sys.argv[1:]))
