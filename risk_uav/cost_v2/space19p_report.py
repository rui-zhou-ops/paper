"""Aggregate sealed tests only. Do not call from proposal generation."""

from space19m_report import opened, joined, Path, sys, save, median, read
from space19p_bounds import UNIT


def compute(root, src, out):
    sealed, lock = opened(src)
    base = {r["path"]: r for r in opened(root / "space19n/private/run1")[0]}
    old = {r["path"]: r for r in opened(root / "space19n/private/mass2")[0]}
    X, _ = joined(root, root / "space19m/private/run1")
    legacy, _ = read(root, root / "space19l/private/run1")
    match = {r["path"]: r for r in sealed}
    assert len(match) == len(sealed) == len(old) == 568 and len(X) == 1141
    for r in X:
        p = r["path"]
        assert r["site"] == base[p]["site"]
        if r["w"] < 4:
            assert p not in match
            continue
        z = match[p]
        assert r["w"] == z["w"] and r["site"] == z["site"]
        assert all(z[key] == old[p][key] for key in ("old", "sharp"))
        assert z["old"] <= z["sharp"] <= z["positive"] <= z["tilt"]
        assert z["f_hi"] >= z["f_lo"] >= 0
        if z["result"] == "accept":
            assert r["W"] < r["w"]
        r.update(z)
    proved = {v["path"] for v in sealed if v["result"] == "accept"}
    prior = {v["path"] for v in legacy if v["w"] >= 4 and v["Cmass"][0] < v["w"]}
    assert len(proved) == 1 and proved == prior
    groups = [("all", X), ("hard", [r for r in X if r["k"] > 3])] + [
        (s, [r for r in X if r["site"] == s]) for s in ("08", "09", "10", "13")
    ]
    groups += [
        (tag, [r for r in X if pred(r)])
        for tag, pred in (
            ("singleton", lambda r: r["w"] == 4),
            ("choice", lambda r: r["w"] > 4),
        )
    ]
    scores = []
    for label, G in groups:
        for gain in (False, True):
            V = [r for r in G if not gain or r["W"] < r["w"]]
            L = [r for r in V if r["w"] >= 4]
            if not L:
                continue
            a = {
                key: sum(r[key] for r in L)
                for key in ("old", "sharp", "positive", "tilt")
            }
            for key in ("exclude", "accept", "open"):
                a[key] = sum(r["result"] == key for r in L)

            def nearest(field, j):
                return sorted(v[field] for v in L)[(len(L) * j - 1) // 4]

            scores.append(
                dict(
                    group=label,
                    reduced=int(gain),
                    denominator=len(V),
                    eligible=len(L),
                    **a,
                    joint_excluded=sum(
                        r["result"] == "exclude" or r["tilt"] for r in L
                    ),
                    prior_pass=sum(r["path"] in prior for r in L),
                    q25_lower_units=nearest("f_lo", 1),
                    q25_upper_units=nearest("f_hi", 1),
                    q75_lower_units=nearest("f_lo", 3),
                    q75_upper_units=nearest("f_hi", 3),
                    f_median_lo=median([r["f_lo"] for r in L]) / UNIT,
                    f_median_hi=median([r["f_hi"] for r in L]) / UNIT
                )
            )
    totals = [sum(r["times"][i] for r in sealed) for i in range(4)]
    cost = dict(
        zip(("assembly_ns", "local_ns", "solver_ns", "verification_ns"), totals)
    )
    cost.update(
        solved=sum(r["status"] == "Solved" for r in sealed),
        n=len(sealed),
        norm_gap_upper=(max(r["rel_gap"] for r in sealed) + 1) / UNIT,
    )
    out.mkdir(parents=True, exist_ok=True)
    save(out / "test.csv", scores)
    save(out / "cost.csv", [cost])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    compute(*map(Path, sys.argv[1:]))
