"""Audit all public rows for motion, domain and matched control comparisons."""

from space3_check import ROOT, SITES, js, sha, table, same, aggregates

OUT = ROOT / "results/space5"
LAST = ROOT / "results/space4"


def verify():
    s = js(OUT / "solver.json")
    r = js(OUT / "receipt.json")
    assert s["plan"] == sha(ROOT / "SPACE5_PLAN.md") and s["previous"] == sha(
        LAST / "solver.json"
    )
    assert s["input"] == js(LAST / "solver.json")["positions"]
    assert (
        r["solver"] == sha(OUT / "solver.json")
        and r["references"] == js(LAST / "receipt.json")["references"]
    )
    assert len(s["methods"]) == len(set(s["methods"])) == 24
    assert all(
        z["converged"] and z["initial"] >= z["final"] for z in s["solver"].values()
    )
    idx, macro = aggregates(OUT, r)
    aggregates(OUT, dict(r, primary="KB", decision=r["secondary"]))
    for row in table(LAST, "position"):
        m = row["method"]
        if m in s["methods"]:
            for col in ("n", "ref", "hit", "over", "over20", "mean", "p90", "maximum"):
                same(row[col], idx[m, row["band"], row["site"]][col])
    for held, d in s["domain"].items():
        assert set(d["training"]) == set(SITES) - {held}
        same(d["n"], 72525 - int(idx["T", "all", held]["ref"]))
    data = table(OUT, "constraints")
    for a in data:
        z = a["site"]
        same(
            a["limit"], s["domain"][z]["limit"] * (1.1 if a["method"] == "K110" else 1)
        )
        for before, method in [("before", a["source"]), ("after", a["method"])]:
            row = idx[method, "all", z]
            same(row["n"], a["n_pair"])
            same(row["over"], a[before])
        same(int(a["before"]) - int(a["fixed"]) + int(a["fresh"]), a["after"])
        assert float(a["sq_reduction"]) >= float(a["sq_moved"]) - 1e-5
        assert (
            int(a["trigger"]) >= int(a["paired"]) >= int(a["better"]) + int(a["worse"])
        )
        assert (
            int(a["outside_ref"]) >= int(a["outside_pairs"]) >= int(a["active_outside"])
        )
    k = [row for row in data if row["method"] == "KB"]
    for key, total in [
        ("n_pred", 70232),
        ("n_ref", 72525),
        ("n_pair", 58946),
        ("outside_ref", 2),
        ("trigger", 2076),
        ("paired", 38),
        ("better", 38),
        ("outside_pairs", 0),
        ("fixed", 15),
    ]:
        same(sum(int(a[key]) for a in k), total)
    for b in ("H", "R", "T"):
        assert (
            not r["decision"][b]["passed"]
            and r["secondary"][b]["passed"]
            and r["secondary"][b + "B"]["passed"]
        )
    for m in ("K", "KB"):
        print(
            m,
            "macro / pooled far / >10 / max:",
            macro[m, "all"]["mean"],
            idx[m, "120+", "all"]["mean"],
            idx[m, "all", "all"]["over"],
            idx[m, "all", "all"]["maximum"],
        )


if __name__ == "__main__":
    verify()
