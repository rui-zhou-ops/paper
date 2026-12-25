"""No private data or external dependencies required."""

from space3_check import ROOT, SITES, js, sha, same, table, aggregates

P = ROOT / "results/space9"


def verify():
    rec = js(P / "receipt.json")
    solver = js(P / "solver.json")
    assert solver["plan"] == sha(ROOT / "SPACE9_PLAN.md")
    assert solver["base"] == sha(ROOT / "results/space5/solver.json")
    assert rec["solver"] == sha(P / "solver.json")
    assert solver["paths"] == 1627 and solver["predictions"] == 70232
    assert solver["solver"]["repeat"]["equivalent"] < 1e-5
    assert all(
        r["converged"] and r["initial"] >= r["final"] and r["delta"] < 1e-6
        for r in solver["solver"].values()
    )
    idx, macro = aggregates(P, rec)
    for r in table(ROOT / "results/space5", "position"):
        key = r["method"], r["band"], r["site"]
        if key not in idx:
            continue
        for col in ["n", "ref", "mean", "maximum", "over", "hit", "over20", "p90"]:
            same(idx[key][col], r[col])
    z = table(P, "directions")
    for r in z:
        same(float(r["sq_radial"]) + float(r["sq_transverse"]), r["mse"])
        if r["span"] == "all":
            key = r["method"], r["band"], r["site"]
            same(float(idx[key]["rmse"]) ** 2, r["mse"])
            g = [
                v
                for v in z
                if (v["method"], v["band"], v["site"]) == key and v["span"] != "all"
            ]
            for field in ("n", "over", "paths", "hit"):
                same(sum(int(v[field]) for v in g), r[field])
    assert rec["far_sites"] == all(
        float(idx["A", "120+", x]["mean"]) <= float(idx["K", "120+", x]["mean"])
        for x in SITES
    )
    assert not rec["decision"]["K"]["passed"]
    print(
        "SPACE9 checks OK. A mean / far mean / >10 / max:",
        macro["A", "all"]["mean"],
        macro["A", "120+"]["mean"],
        macro["A", "all"]["over"],
        macro["A", "all"]["maximum"],
    )


if __name__ == "__main__":
    verify()
