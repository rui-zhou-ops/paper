"""Verify the frozen split and public results using only the standard library."""

import math, json, csv, hashlib
from pathlib import Path
from statistics import mean

BASE = Path(__file__).resolve().parent
D = BASE / "results/space1"


def load(name):
    with (D / (name + ".csv")).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def eq(a, b):
    assert math.isclose(float(a), float(b), rel_tol=1e-7, abs_tol=1e-7), (a, b)


def check():
    if not __debug__:
        raise ValueError("Do not run with -O")
    seal = json.loads((D / "receipt.json").read_bytes())
    assert digest(BASE / "SPACE1_PLAN.md") == seal["design"]
    assert digest(BASE / "SPACE1_SPLIT.md") == seal["split"]
    assert digest(D / "partition.csv") == seal["partition"]
    p = load("partition")
    sites = {"08", "09", "10", "13"}
    assert len({z["sequence"] for z in p}) == len(p) == 67
    d = [z for z in p if z["split"] == "development"]
    h = [z for z in p if z["split"] == "reserved"]
    assert {z["site"] for z in d} == sites and {z["site"] for z in h} == {"06", "16"}
    assert len(d) == 49 and len(h) == 18
    assert sum(int(z["frames"]) for z in h) == 3795
    sec = load("sections")
    assert len(sec) == 57 and {z["site"] for z in sec} == sites
    for z in d:
        groups = [
            t for t in sec if t["seq"] == z["sequence"] and z["site"] == t["site"]
        ]
        assert sum(int(t["frames"]) for t in groups) == int(z["frames"])
        assert len(groups) == int(z["valid_sections"])
    totals = {
        k: sum(int(t[k]) for t in sec)
        for k in ("frames", "reference", "predictions", "matched")
    }
    assert totals == dict(
        frames=7480, reference=72525, predictions=70232, matched=58946
    )
    assert seal["valid"] == seal["diag"] == seal["paired"] == totals["matched"]
    m = {(z["group"], z["level"], z["method"]): z for z in load("metrics")}

    def rows(group, method):
        return [z for (g, k, b), z in m.items() if g == group and b == method]

    for site, F in seal["development"]["folds"].items():
        assert set(F["training"]) == sites - {site} and F["ntest"] == int(
            m["site", site, "H"]["n"]
        )
        assert F["ntest"] + F["ntrain"] == seal["valid"] and F["inner_n"] == F["ntrain"]
    for method in ("G", "Z0", "B", "C", "S", "H"):
        base = m["all", "all", method]
        assert (
            int(base["n"]) == totals["matched"]
            and int(base["ref"]) == totals["reference"]
        )
        for key in (
            "seq",
            "site",
            "distance",
            "range5",
            "site_band",
            "kind",
            "occ",
            "trunc",
            "subset",
        ):
            part = rows(key, method)
            for name in ("n", "pairs", "ref", "within2", "over10"):
                assert sum(int(z[name]) for z in part) == int(base[name])
            for col, power in (("mean", 1), ("rmse", 2)):
                eq(
                    sum(float(z[col]) ** power * int(z["n"]) for z in part)
                    / int(base["n"]),
                    float(base[col]) ** power,
                )
            for z in part:
                ref = m[key, z["level"], "B"]
                assert z["n"] == ref["n"] and z["ref"] == ref["ref"]
                eq(float(z["total_hit"]), int(z["within2"]) / int(z["ref"]))
                eq(float(z["hit_rate"]), int(z["within2"]) / int(z["n"]))
    for z in load("equal_weight"):
        a = rows(z["unit"], z["method"])
        for col in ("mean", "p90", "rmse", "median", "total_hit", "hit_rate"):
            eq(z[col], mean(float(t[col]) for t in a))
    for z in load("components"):
        eq(sum(float(z[k + "_share"]) for k in ["det", "anchor", "surface"]), 1)
        eq(
            sum(float(z[k + "_share"]) for k in ["height", "axis", "road"]),
            z["surface_share"],
        )
        eq(
            z["total_sq"],
            int(z["n"]) * float(m[z["group"], z["level"], "B"]["rmse"]) ** 2,
        )
    for z in load("radii"):
        eq(z["coverage90"], int(z["covered"]) / int(z["n"]))
    assert set(seal["development"]["folds"]) == sites
    tiles = load("surface_check")
    assert len(tiles) == 25 and {v["site"] for v in tiles} == sites | {"all"}
    for g in load("geometry"):
        b = g["band"]
        assert g["n"] == m["range5", b, "H"]["n"]
        assert int(g["min_over10"]) <= int(m["range5", b, "H"]["over10"])
        part = [v for v in tiles if v["band"] == b]
        total = next(v for v in part if v["site"] == "all")
        assert total["n"] == g["n"]
        for col in ("n", "any_point", "supported", "tiles", "sequences"):
            eq(sum(int(v[col]) for v in part if v["site"] != "all"), total[col])
        for v in part:
            assert 0 <= int(v["supported"]) <= int(v["any_point"]) <= int(v["n"])
    for s in sites:
        assert sum(int(z["n"]) for z in load("grid") if z["site"] == s) == int(
            m["site", s, "H"]["n"]
        )
    for summary in load("stress"):
        site = summary["level"]
        group = "all" if site == "all" else "site"
        parts = [v for v in load("displacement") if v["site"] == site]
        assert {z["displacement"] for z in parts} == {"ge35", "lt35"}
        eq(sum(int(v["refs"]) for v in parts), m[group, site, "H"]["ref"])
        eq(sum(int(v["n"]) for v in parts), m[group, site, "H"]["n"])
        eq(sum(int(v["paired_tracks"]) for v in parts), summary["tracks"])
        eq(sum(int(v["improved"]) for v in parts), summary["tracks_improved"])
        for method in ("B", "H"):
            for suffix, weight, target in [
                ("_track", "paired_tracks", summary["track" + method]),
                ("_pair", "n", m[group, site, method]["mean"]),
            ]:
                eq(
                    sum(int(v[weight]) * float(v[method + suffix]) for v in parts)
                    / sum(int(v[weight]) for v in parts),
                    target,
                )
    assert sum(int(z["over10"]) for z in load("radius_rank")) == int(
        m["all", "all", "H"]["over10"]
    )
    assert sum(int(z["n"]) for z in load("without0058")) == seal["valid"] - 3200
    assert all(float(z["refit"]) < float(z["B"]) for z in load("without0058"))
    for group in ("site", "seq"):
        print(
            group,
            "number of lower means",
            sum(
                float(z["mean"]) < float(m[group, z["level"], "B"]["mean"])
                for z in rows(group, "H")
            ),
        )
    print(
        "Checked development-only partitions, aggregation, denominators, vector decomposition and folds."
    )


if __name__ == "__main__":
    check()
