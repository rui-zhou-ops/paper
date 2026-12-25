"""Standard-library verification of both locks, cross-map split, denominators, calibration and decision."""

from pathlib import Path
import hashlib, csv, math, json
from statistics import mean

D = Path(__file__).resolve().parent
OUT = D / "results/space2"
PRIOR = D / "results/space1"
SITES = ("08", "09", "10", "13")
BANDS = ("0-30", "30-60", "60-90", "90-120", "120+")


def read(name, root=OUT):
    with (root / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def sha(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def eq(x, y):
    assert math.isclose(float(x), float(y), rel_tol=1.0e-7, abs_tol=1.0e-7), (x, y)


def add(v, group, cols):
    for c in cols:
        eq(v[c], sum(int(t[c]) for t in group))


def verify():
    if not __debug__:
        raise RuntimeError("Use Python with assertions enabled.")
    rec = json.loads((OUT / "receipt.json").read_bytes())
    extra = json.loads((OUT / "extra.json").read_bytes())
    assert sha(OUT / "receipt.json") == extra["primary"]
    assert (
        sha(D / "SPACE2_PLAN.md") == rec["plan"]
        and sha(D / "SPACE2_EXTRA.md") == extra["plan"]
    )
    assert sha(PRIOR / "receipt.json") == rec["prior"]
    for seal in (rec, extra):
        for file, digest in seal["tables"].items():
            assert sha(OUT / file) == digest
    # Only public phase-one development rows identify the allowed sequence set.
    history = [t for t in read("partition", PRIOR) if t["split"] == "development"]
    split = read("split")
    assert len(split) == len(history) == 49
    assert {(a["site"], a["seq"], a["scans"]) for a in split} == {
        (a["site"], a["sequence"], a["frames"]) for a in history
    }
    assert sum(int(a["scans"]) for a in split) == 7480
    maps = read("map")
    assert len(maps) == 8 and {a["site"] for a in maps} == set(SITES)
    for s in SITES:
        group = sorted([t for t in split if t["site"] == s], key=lambda r: r["seq"])
        for i, r in enumerate(group):
            assert i % 2 == int(r["part"]) == 1 - int(r["map_part"])
        for p in ("0", "1"):
            grid = next(t for t in maps if t["site"] == s and t["map_part"] == p)
            seqs = [r for r in group if r["part"] == p]
            eq(len(seqs), grid["sequences"])
            add(grid, seqs, ["scans"])
            assert int(grid["scans"]) >= int(grid["planes"]) > 0
            eq(
                grid["used"],
                next(
                    t["n"]
                    for t in read("terrain")
                    if t["site"] == s and t["part"] == p and t["band"] == "all"
                ),
            )
    rows = read("position") + read("fallback")
    table = {(v["site"], v["band"], v["method"]): v for v in rows}
    methods = {t["method"] for t in rows}
    assert len(table) == len(rows) == 14 * 7 * 5 and len(methods) == 14
    for prev in read("metrics", PRIOR):
        if prev["method"] not in ("B", "H") or prev["group"] not in (
            "all",
            "site",
            "range5",
        ):
            continue
        k = prev["level"] if prev["group"] == "site" else "all"
        band = prev["level"] if prev["group"] == "range5" else "all"
        r = table[k, band, prev["method"]]
        for c in ["mean", "median", "p90", "rmse", "n", "ref"]:
            eq(prev[c], r[c])
        eq(prev["over10"], r["over"])
    for (s, b, m), t in table.items():
        base = table[s, b, "H"]
        assert base["n"] == t["n"] and base["ref"] == t["ref"]
        eq(t["full"], int(t["hit"]) / int(t["ref"]))
        eq(t["over"], int(base["over"]) + int(t["new"]) - int(t["fixed"]))
        partitions = []
        if s == "all":
            partitions.append([table[z, b, m] for z in SITES])
        if b in ("all", "90+"):
            partitions.append(
                [table[s, z, m] for z in (BANDS if b == "all" else BANDS[-2:])]
            )
        for group in partitions:
            add(t, group, ["n", "ref", "hit", "over", "new", "fixed", "improved"])
            for key, power in [("mean", 1), ("rmse", 2)]:
                eq(
                    float(t[key]) ** power,
                    sum(float(g[key]) ** power * int(g["n"]) for g in group)
                    / int(t["n"]),
                )
    for m in read("macro"):
        for c in ["mean", "median", "p90", "rmse", "full"]:
            eq(m[c], mean(float(table[s, m["band"], m["method"]][c]) for s in SITES))
    for name, info in rec["folds"].items():
        m, s = name.split("_")
        assert set(info["train"]) == set(SITES) - {s} and s in SITES
        eq(info["n"], table[s, "all", "H"]["n"])
        if m in ("H", "S"):
            z = info["calibration"]
            assert z["pooled"] <= z["worst"] + 1.0e-9 and min(z["bands"]) > 0
    assert len(rec["folds"]) == 16
    u = {
        (v["site"], v["band"], v["method"], v["radius"]): v
        for v in read("uncertainty") + read("containment")
    }
    assert len(u) == 350
    for (s, b, m, k), t in u.items():
        eq(t["coverage"], int(t["covered"]) / int(t["n"]))
        add(t, [table[s, b, m]], ["n", "over"])
        if s == "all":
            sub = [u[i, b, m, k] for i in SITES]
            add(t, sub, ["n", "covered", "over", "outside10"])
            for c in ("mean", "pinball", "shortfall"):
                eq(t[c], sum(float(g[c]) * int(g["n"]) for g in sub) / int(t["n"]))
        if m == "R":
            assert float(t["mean"]) >= float(u[s, b, "H", k]["mean"]) and int(
                t["covered"]
            ) >= int(u[s, b, "H", k]["covered"])
    for m in ["H", "S"]:
        for k in ["Q0", "Q1", "Q2", "Q3"]:
            add(
                u["all", "all", m, k],
                [v for v in read("rank") if v["method"] == m and v["radius"] == k],
                ["n", "over", "covered"],
            )
    for m in ("A", "P", "S", "H"):
        g = [v for v in read("sequences") if v["method"] == m]
        assert len(g) == 49
        add(table["all", "all", m], g, ["n", "ref", "hit", "over", "new", "fixed"])
    sub = read("support")
    for s in (*SITES, "all"):
        for b in (*BANDS, "all", "90+"):
            g = [v for v in sub if v["site"] == s and v["band"] == b]
            assert len(g) == 3
            for m in ("H", "S"):
                eq(table[s, b, m]["over"], sum(int(v[m + "_over"]) for v in g))
                add(table[s, b, m], g, ["n"])

    def macro(m, b, c):
        return mean(float(table[s, b, m][c]) for s in SITES)

    gate = [macro("S", "all", k) < macro("H", "all", k) for k in ["mean", "p90"]]
    gate.extend(
        [
            all(
                float(table[s, "all", "S"]["mean"])
                <= float(table[s, "all", "H"]["mean"])
                for s in SITES
            ),
            macro("S", "120+", "mean") < macro("H", "120+", "mean"),
            int(table["all", "all", "S"]["over"])
            < int(table["all", "all", "H"]["over"]),
        ]
    )
    print(
        "Prespecified S vs H: mean, P90, each site, 120+ mean, over 10 count",
        gate,
        "replace",
        all(gate),
    )
    for m in ("H", "S"):
        print(
            m,
            "all-site coverage >=.90",
            [
                k
                for k in ("Q0", "Q1", "Q2", "Q3")
                if all(float(u[s, "all", m, k]["coverage"]) >= 0.9 for s in SITES)
            ],
        )
    print(
        "PASS: seals, map halves, prior baseline, aggregate and split metrics, radii, containment."
    )


if __name__ == "__main__":
    verify()
