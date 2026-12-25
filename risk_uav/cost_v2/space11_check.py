"""No user data or external dependencies needed."""

from space3_check import ROOT, SITES, js, sha, same, table, verify_hashes

P = ROOT / "results/space11"


def verify():
    rec = js(P / "receipt.json")
    sol = js(P / "solver.json")
    assert sol["plan"] == sha(ROOT / "SPACE11_PLAN.md") and rec["solver"] == sha(
        P / "solver.json"
    )
    assert sol["radius"] == sha(ROOT / "results/space6/radius.json")
    assert sol["features"] == js(ROOT / "results/space8/solver.json")["features"]
    assert sum(f["predict"] for f in sol["folds"].values()) == 70232
    for site, f in sol["folds"].items():
        assert set(f["train"]) == set(SITES) - {site} and f["fit"] > f["positive"] > 0
        for s, t in f["source"].items():
            assert set(t.split("-")) == set(f["train"]) - {s}
    verify_hashes(P, rec)
    flags = {(r["method"], r["pct"], r["site"]): r for r in table(P, "flags")}
    idx = {(r["method"], r["pct"], r["site"], r["band"]): r for r in table(P, "events")}
    assert len(flags) == 200 and len(idx) == 400
    for (m, b, s), r in flags.items():
        same(r["flags"], int(r["paired"]) + int(r["unknown"]))
        same(r["flags"], flags["E3", b, s]["flags"])
        same(r["paired"], idx[m, b, s, "all"]["checked"])
        if s == "all":
            for k in ["flags", "pred", "unknown", "paired"]:
                same(r[k], sum(int(flags[m, b, j][k]) for j in SITES))
    for (m, b, s, band), r in idx.items():
        for suffix in ["", "20"]:
            same(
                r["over" + suffix], int(r["miss" + suffix]) + int(r["caught" + suffix])
            )
        if s == "all":
            for k in [
                "n",
                "over",
                "caught",
                "miss",
                "over20",
                "caught20",
                "miss20",
                "paths",
                "any_path",
                "missed_paths",
                "checked",
                "max_all",
                "max_unflagged",
            ]:
                func = max if k.startswith("max") else sum
                same(r[k], func(float(idx[m, b, j, band][k]) for j in SITES))
            same(r["over"], 302 if band == "all" else 246)
            same(r["over20"], 99 if band == "all" else 87)
        for higher in sol["levels"]:
            if int(b) < higher:
                other = idx[m, str(higher), s, band]
                assert int(r["caught"]) <= int(other["caught"]) and int(
                    r["caught20"]
                ) <= int(other["caught20"])
                assert float(r["max_unflagged"]) >= float(other["max_unflagged"])
    for m in ["E3", "distance"]:

        def value(role, s="all", k="caught"):
            return int(idx[role, "10", s, "all"][k])

        v = dict(
            over=value("C") > value(m),
            sites=all(value("C", s) >= value(m, s) for s in SITES),
            over20=value("C", k="caught20") >= value(m, k="caught20"),
        )
        assert rec["decision"][m] == dict(**v, passed=all(v.values()))
    print(
        "SPACE11 checks OK. Flagged / caught C, E3, coarse range:",
        flags["C", "10", "all"]["flags"],
        value("C"),
        value("E3"),
        value("distance"),
    )


if __name__ == "__main__":
    verify()
