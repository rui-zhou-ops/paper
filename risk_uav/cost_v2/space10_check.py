"""Published aggregates only, standard library."""

from space3_check import ROOT, SITES, js, sha, same, table, aggregates

P = ROOT / "results/space10"


def verify():
    rec = js(P / "receipt.json")
    solver = js(P / "solver.json")
    assert solver["plan"] == sha(ROOT / "SPACE10_PLAN.md") and rec["solver"] == sha(
        P / "solver.json"
    )
    assert solver["paths"] == 1627 and solver["predictions"] == 70232
    assert all(
        s["converged"] and s["delta"] < 1.0e-6 for s in solver["solver"].values()
    )
    assert {k: len(v) for k, v in solver["features"].items()} == {
        "box": 35,
        "move": 20,
        "main": 42,
    }
    assert not set(solver["features"]["main"]).intersection(
        "tx ty X obj matched kind target site seq section frame tid path stamp".split()
    )
    idx, macro = aggregates(P, rec)
    assert sum(a["predict"] for a in solver["folds"].values()) == 70232
    for s, f in solver["folds"].items():
        assert (
            set(f["train"]) == set(SITES) - {s}
            and f["fit"] + int(idx["K", "all", s]["n"]) == 58946
        )
    for stage, h in solver["sources"].items():
        assert h == sha(ROOT / ("results/space" + stage + "/solver.json"))
        for r in table(ROOT / ("results/space" + stage), "position"):
            key = r["method"], r["band"], r["site"]
            if key not in idx:
                continue
            for field in ("n", "mean", "hit", "over", "over20", "ref", "maximum"):
                same(idx[key][field], r[field])
    d = table(P, "durations")
    for key in {(r["method"], r["band"], r["site"]) for r in d}:
        g = [r for r in d if (r["method"], r["band"], r["site"]) == key]
        for labels in [("short", "medium", "long"), ("available", "none")]:
            for c in ("hit", "n", "fixed", "new", "over", "over20"):
                same(sum(int(v[c]) for v in g if v["group"] in labels), idx[key][c])
    assert rec["far_sites"] == all(
        float(idx["W", "120+", x]["mean"]) <= float(idx["K", "120+", x]["mean"])
        for x in SITES
    )
    print(
        "SPACE10 checks OK. W mean / far mean / >10 / max:",
        macro["W", "all"]["mean"],
        macro["W", "120+"]["mean"],
        macro["W", "all"]["over"],
        macro["W", "all"]["maximum"],
    )


if __name__ == "__main__":
    verify()
