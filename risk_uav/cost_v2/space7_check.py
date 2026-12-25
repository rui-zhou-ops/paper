"""Public aggregates and lock chain. No scipy, data or videos needed."""

from space3_check import ROOT, SITES, js, sha, same, table, verify_hashes

P = ROOT / "results/space7"


def verify():
    for f, prev, field in [
        ("receipt", "finish", "chain"),
        ("finish", "close", "close"),
        ("close", "extra", "extra"),
        ("extra", "inner", "inner"),
        ("extra", "analytic", "analytic"),
        ("inner", "numerical", "first"),
    ]:
        assert js(P / (f + ".json"))[field] == sha(P / (prev + ".json"))
    for f in ("analytic", "numerical"):
        j = js(P / (f + ".json"))
        assert j["plan"] == sha(ROOT / "SPACE7_PLAN.md") and j["prior"] == sha(
            ROOT / "results/space5/solver.json"
        )
    assert js(P / "extra.json")["plan"] == sha(ROOT / "SPACE7_EXTRA.md")
    rec = js(P / "receipt.json")
    verify_hashes(P, rec)
    assert rec["cases"] == 33 and rec["mip_failures"] == rec["lp_failures"] == 0
    assert js(P / "inner.json")["failed"] == js(P / "numerical.json")["failed"] == 0
    log = js(P / "finish.json")["audit"]
    assert log[0]["possible"] == 0 and log[1]["feasible"]["ratio"] <= 1
    assert log[1]["feasible"]["over"] == 7 and log[1]["feasible"]["kept_error"] <= 10
    for f, keys, maxs in [
        ("witness", ["group", "scenario", "band"], ["pair", "triple", "lower"]),
        ("motion", ["group", "method"], ["max_speed", "max_accel"]),
        ("certificates", ["kind"], ["lower", "upper", "maxgap"]),
    ]:
        rows = table(P, f)
        index = {tuple([z[k] for k in keys] + [z["site"]]): z for z in rows}
        assert (
            len(index) == len(rows)
            and len(rows) == dict(witness=120, motion=75, certificates=15)[f]
        )

        def check(row, g):
            for k in set(row) - set(keys) - {"site"}:
                same(row[k], (max if k in maxs else sum)(float(z[k]) for z in g))

        for idx, row in index.items():
            if idx[-1] == "all":
                check(row, [index[idx[:-1] + (s,)] for s in SITES])
            if f == "witness":
                same(row["lower"], max(float(row["triple"]), float(row["pair"])))
                if idx[-1] == "all":
                    same(
                        row["n"],
                        ((72525, 10215) if idx[0] == "reference" else (58946, 5419))[
                            idx[2] == "120+"
                        ],
                    )
            if f == "certificates":
                assert (
                    float(row["lower"]) <= float(row["upper"])
                    and float(row["maxgap"]) < 0.001
                )
                if idx[0] == "all":
                    check(row, [index[g, idx[1]] for g in ("single", "multiple")])
                for k in ("2", "10", "20"):
                    same(row["forced" + k], row["possible" + k])
                    if k != "2":
                        assert int(row["min_valid" + k]) <= int(row["k_valid" + k])
        if f == "certificates":
            a = index["all", "all"]
            assert tuple(
                int(a[k])
                for k in (
                    "paths",
                    "n",
                    "k_valid",
                    "forced2",
                    "forced10",
                    "forced20",
                    "min10",
                    "min20",
                )
            ) == (1141, 58946, 1139, 75, 27, 6, 59, 11)
            assert 29.9799 < float(a["lower"]) <= float(a["upper"]) < 29.9801
            assert int(index["single", "all"]["min10"]) == 0
    print(
        "SPACE7 summary checks OK. Fixed pairs, V=30, A=8.",
        a["lower"],
        a["upper"],
        a["min10"],
        a["min20"],
    )


if __name__ == "__main__":
    verify()
