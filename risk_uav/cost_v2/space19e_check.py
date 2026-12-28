"""Offline consistency checks. No development cache or research dependencies needed."""

import csv
from pathlib import Path
from statistics import median
from space19e_examples import check

BASE = Path(__file__).with_name("results") / "space19e"


def table(name):
    with (BASE / (name + ".csv")).open(encoding="utf8") as f:
        return [
            {
                k: (v if k in ("group", "method") or not v else float(v))
                for k, v in row.items()
            }
            for row in csv.DictReader(f)
        ]


def index(name):
    rows = table(name)
    key = {(r["group"], r["tol_um"], r["method"]): r for r in rows}
    assert len(rows) == len(key)
    return key


def costs(name):
    t = index(name)
    for (g, u, m), r in t.items():
        base = t[g, u, "D0"]
        assert r["median_s"] == median(r[k] for k in ("s1", "s2", "s3"))
        assert r["rounds_faster"] == sum(r[k] < base[k] for k in ("s1", "s2", "s3"))
        if g == "all":
            assert r["rounds_faster"] == 0
        assert 0 < r["path_median_ms"] <= r["path_p90_ms"] <= r["path_p99_ms"]
    return t


def verify():
    z = index("method")
    t = costs("timing")
    assert len(z) == 336 and t.keys() == z.keys()
    partitions = [
        ("08", "09", "10", "13"),
        ("hard", "rest"),
        ("hard", "near", "equal"),
        ("fixed", "pack", "near", "equal"),
        ("hard4", "hard56", "near", "equal"),
    ]
    for (g, u, m), r in z.items():
        assert r["count"] == r["certified"] == t[g, u, m]["count"]
        assert 0 <= r["gap_max_L"] <= r["gap_max_U"] <= r["width_max"] < u
        assert 0 <= r["gap_med_L"] <= r["gap_med_U"] <= r["gap_max_U"]
        assert 0 <= r["size_sum"] <= r["positions"]
        if g == "all":
            assert (r["count"], r["positions"]) == (1141, 58946)
            for groups in partitions:
                for col in [
                    "count",
                    "positions",
                    "size_sum",
                    "shorter",
                    "le4",
                    "certified",
                    "second",
                    "fallback",
                ] + (["minimal"] if u == 1000 else []):
                    assert sum(z[s, u, m][col] for s in groups) == r[col]
    for r in table("compare"):
        g, u = r["group"], r["tol_um"]
        assert (
            r["d2_initial"] + r["new_proofs"] + r["bridge"]
            == r["d2_true"]
            <= r["ideal4"]
        )
        assert r["d2_true"] + r["true_fail"] == r["count"]
        assert r["bridge_without"] == r["new_proofs"] + r["bridge"]
        assert z[g, u, "B1"]["size_sum"] == z[g, u, "B2"]["size_sum"]
        for m in ("A1", "A2"):
            assert z[g, u, m]["size_sum"] <= z[g, u, "D7"]["size_sum"]
    for r in table("trials"):
        g = r["group"]
        assert r["moment_pass"] == z[g, 1000, "A1"]["moment"]
        assert r["formula_pass"] == z[g, 1000, "A1"]["formula"]
        assert r["rejected"] == z[g, 1000, "B1"]["reject"]
    for name, n in [("extra", 126), ("margin", 168)]:
        c = costs(name)
        assert len(c) == n
        for (g, u, m), r in c.items():
            assert r["width_max"] < u
            if m == "D0":
                continue
            assert r["size_sum"] == z[g, u, "B1"]["size_sum"]
            assert (
                sum(
                    r[k]
                    for k in ("first", "secondary", "unlocked", "bridge", "fallback")
                )
                == r["count"]
            )
    for r in table("conditional"):
        g = r["group"]
        assert (
            r["tried"]
            == r["proved"] + r["impossible"] + r["unknown"]
            == r["over"] + r["locked"]
        )
        assert (
            r["proved"] + r["midpoint_proved"] + r["margin_last"]
            == r["margin_pass"]
            == r["good"] - r["blocked_on_good"]
        )
        assert r["final_unknown"] == r["unlocked_blocked"] == 0
        assert r["impossible"] == r["tried"] - r["margin_pass"]
        assert r["margin_pass"] == c[g, 1000, "B4"]["secondary"]
    for r in table("prefix"):
        assert (
            r["A1_over"]
            == r["bad_order"] + r["A1_missed"]
            == r["count"] - z[r["group"], 1000, "A1"]["minimal"]
        )
        assert (
            r["A2_over"]
            == r["bad_order"]
            == r["count"] - z[r["group"], 1000, "A2"]["minimal"]
        )
        assert not r["unresolved"]
    for r in table("span"):
        assert r["count"] == r["closed"] == r["below_time_bound"]
        assert r["k_sum"] <= r["W"] == r["Jupper"]
        for m in ("A1", "A2", "D7", "B1"):
            assert r[m + "both"] <= min(r[m + "W"], z[r["group"], 1000, m]["minimal"])
    with (BASE / "discovery.tsv").open(encoding="utf8") as f:
        papers = list(csv.DictReader(f, delimiter="\t"))
    assert (
        len(papers),
        len({p["DOI"] for p in papers}),
        len({p["DOI"] for p in papers if p["in_18_or_19B"] == "0"}),
    ) == (240, 229, 210)
    print(
        "336 primary cells, 294 diagnostic cells, partitions, intervals, counts and DOI checks OK"
    )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    check()
    verify()
