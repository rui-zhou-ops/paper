"""Standard-library review of split lineage, path counts and empirical coverage."""

from space3_check import ROOT, js, SITES, table, sha, same, verify_hashes, BANDS

OUT = ROOT / "results/space6"
LAST = ROOT / "results/space5"


def verify():
    n = js(OUT / "nested.json")
    r = js(OUT / "radius.json")
    u = js(OUT / "receipt.json")
    assert n["plan"] == sha(ROOT / "SPACE6_PLAN.md") and n["lock"] == sha(
        LAST / "solver.json"
    )
    assert r["nested"] == sha(OUT / "nested.json") and u["lock"] == sha(
        OUT / "radius.json"
    )
    assert u["references"] == js(LAST / "receipt.json")["references"]
    verify_hashes(OUT, u)
    counts = {x["site"]: x for x in table(OUT, "paths")}
    assert len(n["folds"]) == 14 and len(r["inner"]) == 10 and len(r["outer"]) == 4
    for k, v in n["folds"].items():
        assert sorted(v["train"]) == k.split("-")
        assert set(v["predict"]) == set(SITES) - set(v["train"])
        same(v["fit"], sum(int(counts[s]["observations"]) for s in v["train"]))
        same(v["paths"], sum(int(counts[s]["paths"]) for s in v["predict"]))
        assert v["reused"] == (len(v["train"]) == 3)
    for k, v in r["inner"].items():
        for col in ("predict", "train", "fit", "rows"):
            assert v[col] == n["folds"][k][col]
        for s, m in v["residual_source"].items():
            assert set(n["folds"][m]["train"]) == set(v["train"]) - {s}
    for s, v in r["outer"].items():
        assert set(SITES) - {s} == set(v["train"]) == set(v["ratio_sources"])
        for h, k in v["ratio_sources"].items():
            assert set(r["inner"][k]["train"]) == set(SITES) - {s, h}
            same(v["calibration"]["pair_counts"][h], counts[h]["observations"])
            same(v["calibration"]["path_counts"][h], counts[h]["paired"])
    cov = table(OUT, "coverage")
    idx = {(x["method"], x["site"], x["band"]): x for x in cov}
    assert len(cov) == len(idx) == len(u["methods"]) * 5 * 7
    for (m, s, b), x in idx.items():
        same(x["coverage"], int(x["covered"]) / int(x["n"]))
        same(x["path_rate"], int(x["path_hits"]) / int(x["paths"]))
        if b == "all":
            same(x["paths"], counts[s]["paired"])
        if m.startswith("K") and "_E" in m:
            assert int(x["covered"]) >= int(
                idx["G_" + m.split("_")[1], s, b]["covered"]
            )
        groups = []
        if s == "all":
            g = [idx[m, z, b] for z in SITES]
            for k in ("paths", "path_hits"):
                same(x[k], sum(int(a[k]) for a in g))
            groups.append(g)
        if b == "all":
            groups.append([idx[m, s, v] for v in BANDS])
        for g in groups:
            for k in ("n", "covered", "over", "outside10"):
                same(x[k], sum(int(a[k]) for a in g))
            for k in ("pinball", "radius", "excess"):
                same(x[k], sum(int(a["n"]) * float(a[k]) for a in g) / int(x["n"]))
    for m, a in u["decision"].items():
        for k, band, col in [
            ("all_sites", "all", "coverage"),
            ("far_sites", "120+", "coverage"),
            ("whole_paths", "all", "path_rate"),
        ]:
            assert a[k] == all(float(idx[m, s, band][col]) >= 0.90 for s in SITES)
    tri = table(OUT, "triage")
    for x in tri:
        same(x["flagged"], int(x["no_pair"]) + int(x["flagged_paired"]))
        same(x["over"], int(x["missed"]) + int(x["caught"]))
        same(x["over"], idx[x["method"], x["site"], "all"]["over"])
        if x["rule"] == "top05" and x["site"] != "all":
            same(x["flagged"], int(x["predictions"]) // 20)
        if x["site"] == "all":
            z = [
                a
                for a in tri
                if a["method"] == x["method"]
                and a["rule"] == x["rule"]
                and a["site"] in SITES
            ]
            for k in (
                "flagged",
                "no_pair",
                "caught",
                "missed",
                "far_caught",
                "caught20",
                "predictions",
            ):
                same(x[k], sum(int(a[k]) for a in z))
    assert int(idx["K_E3", "10", "120+"]["covered"]) == 2199
    print(
        "SPACE6 nested exclusions verified. K E3 coverage / whole path / site 10 far:",
        idx["K_E3", "all", "all"]["coverage"],
        idx["K_E3", "all", "all"]["path_rate"],
        idx["K_E3", "10", "120+"]["coverage"],
    )


if __name__ == "__main__":
    verify()
