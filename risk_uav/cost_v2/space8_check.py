"""Public consistency audits for the signed-bias experiment."""

from space3_check import ROOT, SITES, js, sha, same, table, aggregates

P = ROOT / "results/space8"


def verify():
    rec = js(P / "receipt.json")
    solver = js(P / "solver.json")
    assert solver["plan"] == sha(ROOT / "SPACE8_PLAN.md")
    assert solver["base"] == sha(ROOT / "results/space5/solver.json")
    assert solver["folds"] == sha(ROOT / "results/space6/nested.json")
    assert rec["solver"] == sha(P / "solver.json")
    assert len(solver["features"]) == len(set(solver["features"])) == 32
    assert not set(solver["features"]).intersection(
        "site seq section frame tid obj matched kind stamp tx ty path X".split()
    )
    assert sum(f["predict"] for f in solver["train"].values()) == 70232
    for s, f in solver["train"].items():
        assert set(f["train"]) == set(SITES) - {s}
        for held, tr in f["source"].items():
            assert set(tr.split("-")) == set(f["train"]) - {held}
    assert all(r["converged"] and r["delta"] < 1e-6 for r in solver["solver"].values())
    idx, macro = aggregates(P, rec)
    for s, f in solver["train"].items():
        assert f["fit"] + int(idx["D", "all", s]["n"]) == 58946
    assert not any(r["passed"] for r in rec["decision"].values())
    assert not rec["bounded"]["passed"]
    for r in table(ROOT / "results/space5", "position"):
        key = r["method"], r["band"], r["site"]
        if key not in idx:
            continue
        for col in ["n", "ref", "mean", "maximum", "over", "hit", "over20", "p90"]:
            same(idx[key][col], r[col])
    for r in table(P, "direction"):
        same(float(r["alignment"]) - float(r["penalty"]), r["sq_gain"])
    for s in ("K", "G"):
        assert rec["far_sites"][s] == all(
            float(idx["D", "120+", x]["mean"]) <= float(idx[s, "120+", x]["mean"])
            for x in SITES
        )
    print(
        "SPACE8 checks OK. D mean / far mean / >10 / max:",
        macro["D", "all"]["mean"],
        macro["D", "120+"]["mean"],
        macro["D", "all"]["over"],
        macro["D", "all"]["maximum"],
    )


if __name__ == "__main__":
    verify()
