"""Public, standard-library checks. No road records or solver needed."""

import csv
from statistics import median
from pathlib import Path
from space19f_verify import grids, refine
from math import isclose

base = Path(__file__).parent / "results"
p = base / "space19f"


def table(name):
    with (p / (name + ".csv")).open(encoding="utf8") as f:
        a = list(csv.DictReader(f))
    assert not {"path", "S", "seq", "tid", "frame", "obj", "stamp"} & a[0].keys()
    return [
        {
            k: float(v) if k not in ("group", "method", "parent") and v else v
            for k, v in r.items()
        }
        for r in a
    ]


def check():
    assert grids() == (336, 2880, 177, 248) and refine() == 1024
    names = [
        "global",
        "geometry",
        "blocks",
        "window",
        "local",
        "global_time",
        "method",
        "timing",
        "compare",
    ]
    data = {n: table(n) for n in names}
    assert [len(data[k]) for k in names] == [14, 14, 14, 14, 56, 42, 210, 210, 210]

    def indexed(n):
        return {(r["group"], r.get("method"), r.get("tol_um")): r for r in data[n]}

    rep = {n: {r["group"]: r for r in data[n]} for n in names[:4]}
    assert all(len(x) == 14 for x in rep.values())
    for g, a in rep["global"].items():
        b = rep["geometry"][g]
        c = rep["blocks"][g]
        w = rep["window"][g]
        n = a["count"]
        assert (
            n
            == a["complete"]
            == a["minimal"]
            == a["same_objectives"]
            == w["count"]
            == c["count"]
            == b["count"]
        )
        assert n == w["fixed"] + w["by_size"] + w["tested"]
        assert (
            n - a["F2both"]
            == w["one"] + w["two"] + w["three_or_more"]
            == w["miss_k"] + w["miss_span_only"]
        )
        assert (
            a["mandatory"]
            <= a["pack"]
            <= a["size_sum"]
            <= a["W"]
            == a["J"]
            <= a["Jmax"]
            <= b["graph"]
            <= b["new"]
            <= b["old"]
            <= b["positions"]
        )
        assert c["calls"] == sum(
            c[k] for k in ("open", "uniform", "actual", "no_side", "miss")
        )
        assert (
            0 <= a["loss_max_lo_um"] <= a["loss_max_hi_um"] <= a["cert_max_um"] < 1000
        )
        assert a["singleton"] <= a["unique"] <= a["same_span"] <= n <= a["solutions"]
        for m in ("joint", "uniform", "actual", "union"):
            r = indexed("local")[g, m, None]
            assert (
                r["Wlo"]
                <= a["W"]
                <= r["Whi"]
                <= r["Jhi"]
                <= r["all_hi"]
                <= r["positions"]
            )
            assert r["hits"] <= a["pack"] and r["all_hi"] >= a["Jmax"]
            if m == "joint":
                assert r["all_hi"] - a["Jmax"] == a["all_margin"]
        for t in (1000, 10000, 100000):
            for m in ("D0", "F1", "A1", "F2", "A2"):
                r = indexed("method")[g, m, t]
                assert (
                    n == r["certified"] == r["count"]
                    and r["size_sum"] <= r["span_sum"] <= r["positions"]
                )
                assert (
                    0 <= r["mean_L"] <= r["mean_U"] <= r["max_U"] <= r["cert_max"] < t
                )
                assert r["swaps"] == r["lowered"] + r["tighter"]
                if t == 1000:
                    assert r["size_sum"] >= a["size_sum"] and r["span_sum"] >= a["W"]
                    if m != "D0":
                        assert r["minimal"] >= a[m + "both"] == a[m + "J"]
        for source in ("timing", "global_time"):
            v = indexed(source)
            for (group, m, t), r in v.items():
                if g != group:
                    continue
                assert isclose(median(r[k] for k in ("s1", "s2", "s3")), r["median_s"])
                assert r["rounds_faster"] == sum(
                    r[k] < v[g, "D0", t][k] for k in ("s1", "s2", "s3")
                )
    a = rep["global"]["all"]
    for subset in [
        ("08", "09", "10", "13"),
        ("hard", "near", "equal"),
        ("fixed", "pack", "rest"),
        ("hard4", "hard56", "rest"),
    ]:
        for k in (
            "count",
            "size_sum",
            "W",
            "J",
            "Jmax",
            "mandatory",
            "pack",
            "solutions",
            "F2both",
            "unique",
            "same_span",
            "calls",
        ):
            assert a[k] == sum(rep["global"][g][k] for g in subset)
    assert [
        a[k]
        for k in ("count", "size_sum", "W", "Jmax", "solutions", "unique", "F2both")
    ] == [1141, 3174, 4394, 4447, 1193, 1094, 1136]
    assert rep["window"]["all"]["windows"] == 1880

    def read(name):
        with (base / (name + ".tsv")).open(encoding="utf8") as f:
            return list(csv.DictReader(f, delimiter="\t"))

    old = {
        r["DOI"].strip().lower().removeprefix("https://doi.org/")
        for file in ("space18/literature", "space19/discovery", "space19e/discovery")
        for r in read(file)
    }
    z = read("space19f/discovery")
    ids = {r["DOI"] for r in z}
    assert (len(z), len(ids), len(ids - old)) == (240, 234, 194)
    assert all((r["DOI"] in old) == bool(int(r["in_prior"])) for r in z)
    print(
        "19F public checks passed",
        sum(map(len, data.values())),
        "aggregate rows",
        len(ids),
        "DOIs",
    )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    check()
