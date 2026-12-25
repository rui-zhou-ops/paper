"""Verify public aggregates using only the Python standard library."""

from pathlib import Path
from statistics import mean
import json, csv, math, hashlib

ROOT = Path(__file__).resolve().parent
FOLDER = ROOT / "results/space3"
SITES = ("08", "09", "10", "13")
BANDS = ("0-30", "30-60", "60-90", "90-120", "120+")
if not __debug__:
    raise RuntimeError("Do not disable assertions")


def sha(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def js(p):
    return json.loads(p.read_bytes())


def table(p, name):
    with (p / (name + ".csv")).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def same(a, b):
    assert math.isclose(float(a), float(b), rel_tol=1e-8, abs_tol=1e-8), (a, b)


def verify_hashes(folder, rec):
    for name, h in rec["tables"].items():
        assert sha(folder / (name + ".csv")) == h, name


def aggregates(folder, rec):
    verify_hashes(folder, rec)
    rows = table(folder, "position")
    methods = {r["method"] for r in rows}
    idx = {(r["method"], r["band"], r["site"]): r for r in rows}
    allb = ("all", "90+", *BANDS)
    assert len(idx) == len(rows) == len(methods) * len(allb) * 5
    base = rec["baseline"]
    for r in rows:
        m, b, s = r["method"], r["band"], r["site"]
        for col in ("n", "ref"):
            same(r[col], idx[base, b, s][col])
        same(
            float(r["over"]) - float(idx[base, b, s]["over"]),
            int(r["new"]) - int(r["fixed"]),
        )
        same(float(r["hit"]) / int(r["ref"]), r["full"])
        assert int(r["over20"]) <= int(r["over"]) <= int(r["n"]) <= int(r["ref"])
        sets = []
        if s == "all":
            sets.append([idx[m, b, site] for site in SITES])
        if b == "all":
            sets.append([idx[m, h, s] for h in BANDS])
        if b == "90+":
            sets.append([idx[m, h, s] for h in BANDS[-2:]])
        for g in sets:
            for col in (
                "n",
                "ref",
                "hit",
                "over",
                "over20",
                "new",
                "fixed",
                "better",
                "worse",
            ):
                same(r[col], sum(int(z[col]) for z in g))
            same(
                r["mean"], sum(float(z["mean"]) * int(z["n"]) for z in g) / int(r["n"])
            )
            same(r["maximum"], max(float(z["maximum"]) for z in g))
            same(
                float(r["rmse"]) ** 2,
                sum(float(z["rmse"]) ** 2 * int(z["n"]) for z in g) / int(r["n"]),
            )
    macro = {(r["method"], r["band"]): r for r in table(folder, "macro")}
    for (m, b), r in macro.items():
        for k in ("mean", "p90", "p99", "rmse", "full"):
            same(r[k], mean(float(idx[m, b, s][k]) for s in SITES))
        for k in ("n", "ref", "over", "new", "fixed", "hit", "over20", "maximum"):
            same(r[k], idx[m, b, "all"][k])
    assert len(macro) == len(methods) * 7
    assert (
        int(idx[base, "all", "all"]["n"]) == 58946
        and int(idx[base, "all", "all"]["ref"]) == 72525
    )
    assert (
        int(idx[base, "120+", "all"]["n"]) == 5419
        and int(idx[base, "120+", "all"]["ref"]) == 10215
    )
    seq = table(folder, "sequences")
    for m in {r["method"] for r in seq}:
        for b in ("all", "90+", "120+"):
            g = [r for r in seq if r["method"] == m and r["band"] == b]
            if b == "all":
                assert len(g) == len(set(r["seq"] for r in g)) == 49
            for k in ("n", "hit", "over", "fixed", "new", "over20"):
                same(idx[m, b, "all"][k], sum(int(r[k]) for r in g))
    for r in table(folder, "units"):
        if r["band"] == "ge35":
            continue
        row = idx[r["method"], r["band"], r["site"]]
        same(r["n"], row["n"])
        assert int(r["better"]) + int(r["worse"]) <= int(r["units"])

    def verdict(m, b):
        def delta(band, k, site="all"):
            return float(idx[m, band, site][k]) - float(idx[b, band, site][k])

        def mac(band, k):
            return sum(delta(band, k, s) for s in SITES)

        f = dict(
            macro=mac("all", "mean") < 0,
            tail=mac("all", "p90") < 0,
            far_macro=mac("120+", "mean") < 0,
            over=delta("all", "over") < 0,
            far=delta("120+", "mean") < 0,
            far_over=delta("120+", "over") < 0,
            sites=all(delta("all", "mean", s) <= 0 for s in SITES),
            max=delta("all", "maximum") <= 0,
        )
        return dict(**f, passed=all(f.values()))

    for b, decision in rec["decision"].items():
        assert verdict(rec["primary"], b) == decision
    return idx, macro


def verify():
    rec = js(FOLDER / "receipt.json")
    solver = js(FOLDER / "solver.json")
    assert solver["plan"] == sha(ROOT / "SPACE3_PLAN.md")
    assert solver["prior"] == sha(ROOT / "results/space2/extra.json")
    assert rec["solver"] == sha(FOLDER / "solver.json")
    assert solver["source"]["sites"] == list(SITES)
    assert solver["source"]["detections"] == 70232 and solver["source"]["paths"] == 1627
    for r in solver["solver"].values():
        assert r["converged"] and r["initial"] >= r["final"]
        if r["robust"]:
            assert r["delta"] < 1e-6
    idx, macro = aggregates(FOLDER, rec)
    assert len(macro) == 112
    for name in ("position", "fallback"):
        for row in table(ROOT / "results/space2", name):
            m = row["method"]
            if m not in ["H", "R", "S", "F"]:
                continue
            same(
                (
                    macro[m, row["band"]]["n"]
                    if row["site"] == "all"
                    else idx[m, row["band"], row["site"]]["n"]
                ),
                row["n"],
            )
            z = idx[m, row["band"], row["site"]]
            for c in ("hit", "over", "ref"):
                same(z[c], row[c])
            for c in ("mean", "p90", "maximum"):
                assert abs(float(z[c]) - float(row[c])) < 1e-5
    test = js(FOLDER / "diagnosis.json")
    assert test["primary"] == sha(FOLDER / "receipt.json") and test["direction"] == sha(
        FOLDER / "direction.csv"
    )
    for row in table(FOLDER, "direction"):
        same(row["energy"], float(row["offset"]) + float(row["within"]))
        if int(row["n5"]):
            same(row["fraction"], float(row["offset"]) / float(row["energy"]))
    for b in ("H", "R"):
        assert [k for k, v in rec["decision"][b].items() if not v] == ["max", "passed"]
    print(
        "SPACE3 checks OK. T macro / pooled far / >10 / max:",
        macro["T", "all"]["mean"],
        idx["T", "120+", "all"]["mean"],
        idx["T", "all", "all"]["over"],
        idx["T", "all", "all"]["maximum"],
    )


if __name__ == "__main__":
    verify()
