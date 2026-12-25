"""Public checks for the new terrain variants and the primary J comparison."""

from space3_check import (
    ROOT,
    FOLDER,
    SITES,
    sha,
    js,
    table,
    same,
    aggregates,
    verify_hashes,
)
import csv

OUT = ROOT / "results/space4"


def verify():
    t = js(OUT / "terrain.json")
    assert t["plan"] == sha(ROOT / "SPACE4_PLAN.md")
    assert t["prior"] == sha(FOLDER / "diagnosis.json")
    verify_hashes(OUT, t)
    sol = js(OUT / "solver.json")
    assert sol["terrain"] == sha(OUT / "terrain.json")
    assert sol["source"] == js(FOLDER / "solver.json")["positions"]
    assert sol["prior"] == sha(FOLDER / "solver.json")
    assert len(sol["folds"]) == 12
    for role in ("L", "L25", "L50"):
        f = [r for r in sol["folds"] if r["role"] == role]
        assert len(f) == len(SITES) and {r["held"] for r in f} == set(SITES)
        assert sum(r["fit"] for r in f) == 58946 * 3
        assert sum(r["predict"] for r in f) == 70232
        for r in f:
            assert set(r["training"]) == set(SITES) - {r["held"]}
        g = [
            r
            for r in table(OUT, "projection")
            if r["method"] == role and r["band"] == "all"
        ]
        assert len(g) == 8 and sum(int(r["n"]) for r in g) == 70232
        for r in g:
            assert int(r["map_part"]) + int(r["part"]) == 1
        mp = [
            r for r in table(OUT, "maps") if r["method"] == role and r["band"] == "all"
        ]
        assert len(mp) == 8 and sum(int(r["sequences"]) for r in mp) == 49
        for row in mp:
            assert int(row["total"]) >= int(row["repeated"]) >= int(row["used"])
    for state in sol["solver"].values():
        assert state["converged"] and state["final"] <= state["initial"]
    rec = js(OUT / "receipt.json")
    assert rec["solver"] == sha(OUT / "solver.json")
    assert rec["references"] == js(FOLDER / "receipt.json")["references"]
    idx, macro = aggregates(OUT, rec)
    for r in table(FOLDER, "position"):
        if r["method"] in ("H", "R", "S", "T", "TA"):
            new = idx[r["method"], r["band"], r["site"]]
            for c in (
                "mean",
                "ref",
                "hit",
                "n",
                "p90",
                "p99",
                "over",
                "over20",
                "maximum",
            ):
                same(new[c], r[c])
    for r in table(OUT, "change"):
        a = idx[r["source"], r["band"], r["site"]]
        b = idx[r["result"], r["band"], r["site"]]
        same(r["n"], a["n"])
        same(int(r["both"]) + int(r["fixed"]), r["before"])
        same(int(r["both"]) + int(r["new"]), r["after"])
        same(int(r["hit"]) - int(r["lost"]), int(b["hit"]) - int(a["hit"]))
        if r["threshold"] != "40":
            col = "over" if r["threshold"] == "10" else "over20"
            same(r["before"], a[col])
            same(r["after"], b[col])
    assert not any(r["passed"] for r in rec["decision"].values())
    print(
        "SPACE4 checks OK. J macro / pooled far / >10 / max:",
        macro["J", "all"]["mean"],
        idx["J", "120+", "all"]["mean"],
        idx["J", "all", "all"]["over"],
        idx["J", "all", "all"]["maximum"],
    )


if __name__ == "__main__":
    verify()
