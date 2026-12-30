"""Portable 19R release checks. No private data, dependencies or solver."""

import sys
import csv
from math import isclose, pi
from pathlib import Path
from fractions import Fraction as F

if not __debug__:
    sys.exit("Assertions required")

src = Path(__file__).parent / "results/space19r"


def read(name):
    with (src / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def check_sums(name, index):
    table = read(name)
    main = [d for d in table if d["group"] == "all"]
    for row in main:
        sites = [
            d
            for d in table
            if d["group"] in {"08", "09", "10", "13"}
            and all(row[k] == d[k] for k in index)
        ]
        assert len(sites) == 4
        for key in set(row) - set(index) - {"group"}:
            assert sum(int(d[key]) for d in sites) == int(row[key])
    return main


def verify():
    bands = check_sums("bands", ["um"])
    rates = check_sums("rates", ["um"])
    noise = check_sums("noise", ["um", "mode"])
    assert len(bands) == 10 and len(rates) == len(noise) == 9
    assert [int(v["um"]) for v in bands] == [
        0,
        100,
        500,
        1000,
        2000,
        5000,
        10000,
        20000,
        50000,
        100000,
    ]
    for key in ("W", "k", "hard"):
        x = [int(v[key]) for v in bands]
        assert x == sorted(x, reverse=True)
    assert all(
        int(v["n"]) == 1141 and int(v["k"]) <= int(v["W"]) <= int(v["J"]) for v in bands
    )
    assert [int(v["conflict"]) for v in bands] == [0, 0, 0, 0, 0, 2, 2, 2, 0, 0]
    for v in read("conflict"):
        assert int(v["left_open_um"]) < int(v["um"]) <= int(v["right_closed_um"])
        assert int(v["k"]) <= int(v["W"]) < int(v["J"])
    for v in read("rates"):
        a, b, c = map(int, (v["accept"], v["exclude"], v["unresolved"]))
        assert (
            c == 0
            and a + b == int(v["n"])
            and a + int(v["missed"]) == int(v["shorter"])
        )
    for v in noise:
        assert (
            int(v["accept"]) + int(v["reject"]) == int(v["n"]) == 1141
            and int(v["unresolved"]) == 0
        )
    for x, y in zip(bands[1:], rates):
        assert x["um"] == y["um"] and int(x["shorter"]) >= int(y["shorter"])
    assert [int(v["accept"]) for v in rates] == [0, 1, 1, 2, 7, 14, 38, 86, 208]
    assert [int(v["shorter"]) for v in rates] == [
        30,
        67,
        87,
        116,
        199,
        275,
        368,
        468,
        523,
    ]
    for d in read("follow"):
        assert int(d["passing_later"]) + int(d["excluded_later"]) == 86
        assert int(d["gap_ge"]) + int(d["gap_lt"]) == 86
    loss = read("loss")
    for d in loss:
        prev = -1
        for p in (25, 50, 75, 90, 95, 100):
            a, b = [int(d[f"q{p}_{z}_nm"]) for z in ["lo", "hi"]]
            assert 0 <= a <= b and prev <= a and b - a <= int(d["max_width_nm"])
            prev = a
    v = {d["loss"]: int(d["q50_lo_nm"]) for d in loss if d["group"] == "miss1"}
    assert v == dict(actual=181904, score=63394735, gap=63287316)
    for z in read("dp"):
        assert (
            int(z["median_ns"])
            == sorted(int(z[key]) for key in ["ns1", "ns2", "ns3"])[1]
        )
        if z["grid"] == "uniform":
            assert int(z["k"]) == (int(z["n"]) + 3) // 2
            assert int(z["iterations"]) == int(z["n"]) ** 2 // 4 - 1
    for z in read("dense"):
        k = int(z["k"])
        assert isclose(
            float(z["lower"]), 4 * k * (k - 2) * (k - 3) / ((k + 1) * (k - 1) ** 2)
        )
        assert isclose(float(z["tri"]), 4 * (k - 1) / (k + 2))
        assert float(z["lower"]) <= float(z["tri"]) < 4
    assert len(read("series")) == 14
    D = 10**13
    for z in read("series"):
        r = int(z["r"])
        l = int(z["Q_lo_fm"])
        u = int(z["Q_hi_fm"])
        if z["case"] == "peaks":
            assert l <= F(D * (r - 2), r) <= u
        else:
            assert D / (18 * r * r) <= D - u <= D - l <= 3 * pi * pi * D / (r * r)
            assert isclose(float(z["loss_D_low"]), (D - u) / D)
    for z in read("lines"):
        assert isclose(float(z["E_m"]) - float(z["Q_m"]), float(z["loss_m"]))
    print(
        "19R release checks passed: tables, endpoints, profiles, finite bounds and DP counts."
    )


if __name__ == "__main__":
    verify()
