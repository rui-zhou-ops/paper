"""No generation. Verify sealed output, compare to locked reference, emit aggregates only."""

from space19l_report import read, save, json, hashlib, sys, Path, median
from space19m_search import METHODS, covers


def opened(src):
    b = (src / "private.json").read_bytes()
    lock = json.loads((src / "lock.json").read_bytes())
    assert hashlib.sha256(b).hexdigest() == lock["sha256"]
    return json.loads(b), lock


def joined(root, src):
    X, lock = opened(src)
    ref, _ = read(root, root / "space19l/private/run1")
    assert len(X) == len(ref) == 1141
    for x, r in zip(X, ref, strict=True):
        for a in ["path", "w", "site", "n", "k0"]:
            assert x[a] == r[a]
        x["k"] = r["k"]
        x["W"] = r["W"]
        x["clip"] = r["Cclip"][0]
        w = x["w"]
        for m in METHODS:
            u = x[m]
            assert x["W"] <= u["W"] <= w and 0 <= u["A"] <= x["n"] - u["W"]
            if u["full"]:
                n = w if m == "Inside" else x["n"]
                assert covers(n, u["W"] - 1, u.get("proof", []))
                if m != "Inside":
                    assert u["W"] == x["W"]
        assert x["Xin"]["W"] >= x["Xout"]["W"]
        if x["Inside"]["full"]:
            assert x["Inside"]["W"] <= min(x["Xin"]["W"], x["clip"])
    return X, lock


def groups(X):
    return [
        ("all", X),
        ("eligible", [x for x in X if x["w"] >= 4]),
        ("hard", [x for x in X if x["k"] > 3]),
    ] + [
        (site, [x for x in X if x["site"] == site]) for site in ["08", "09", "10", "13"]
    ]


def compute(root, src, out):
    X, lock = joined(root, src)
    out.mkdir(parents=True, exist_ok=True)
    summary = []
    times = []
    cost = []
    for name, L in groups(X):
        H = [x for x in L if x["w"] > x["W"] and x["Inside"]["full"]]

        def width(x, m):
            if m == "clip":
                return x["clip"]
            if m.startswith("mix"):
                return min(x["clip"], x["X" + m[3:]]["W"])
            return x[m]["W"]

        for m in METHODS + ("clip", "mixin", "mixout"):
            summary.append(
                dict(
                    group=name,
                    method=m,
                    count=len(L),
                    original=sum(x["w"] for x in L),
                    optimal=sum(x["W"] for x in L),
                    opportunity=sum(x["w"] > x["W"] for x in L),
                    total=sum(width(x, m) for x in L),
                    shorter=sum(width(x, m) < x["w"] for x in L),
                    at_min=sum(width(x, m) == x["W"] < x["w"] for x in L),
                    need_exit_for_gain=sum(x["Inside"]["W"] == x["w"] for x in H),
                    need_exit_for_min=sum(x["Inside"]["W"] > x["W"] for x in H),
                    improved_vs_inside_X=sum(width(x, m) < width(x, "Xin") for x in L),
                )
            )
            if m not in METHODS:
                continue
            tt = [sum(x["times"][m][j] for x in L) for j in range(3)]
            times.append(
                dict(
                    group=name,
                    method=m,
                    ns1=tt[0],
                    ns2=tt[1],
                    ns3=tt[2],
                    median_ns=median(tt),
                    worst_segment_median_ns=max(median(x["times"][m]) for x in L),
                )
            )
            stats = {
                k: sum(x[m].get(k, 0) for x in L)
                for k in [
                    "checked",
                    "path",
                    "shift",
                    "analytic",
                    "cones",
                    "fine",
                    "unknown",
                    "full",
                ]
            }
            cost.append(
                dict(
                    group=name,
                    method=m,
                    **stats,
                    negative_intervals=sum(len(x[m].get("proof", [])) for x in L),
                    exit=sum(
                        x[m]["W"] > 0
                        and (
                            x[m]["A"] < x["left"]
                            or x[m]["A"] + x[m]["W"] > x["left"] + x["w"]
                        )
                        for x in L
                    ),
                    disjoint=sum(
                        x[m]["W"] > 0
                        and (
                            x[m]["A"] >= x["left"] + x["w"]
                            or x[m]["A"] + x[m]["W"] <= x["left"]
                        )
                        for x in L
                    )
                )
            )
    for name, rows in [
        ("width", summary),
        ("time", times),
        ("calls", cost),
        ("setup", [lock["ns"]]),
    ]:
        save(out / (name + ".csv"), rows)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    compute(*map(Path, sys.argv[1:]))
