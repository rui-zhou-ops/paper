"""Public checks. No road records or third-party packages."""

from pathlib import Path
import csv, subprocess, sys
from statistics import median


def main():
    root = Path(__file__).resolve().parent
    for f in ["space19k_public.py", "space19l_tests.py"]:
        subprocess.run([sys.executable, "-B", "-S", str(root / f)], check=True)

    def table(name):
        with (root / "results" / name).open(encoding="utf8") as f:
            return list(csv.DictReader(f))

    win = {(z["group"], z["method"]): z for z in table("space19l/windows.csv")}
    ex = {(z["group"], z["method"]): z for z in table("space19l/extra.csv")}
    for (g, m), z in win.items():
        for name in [
            "count",
            "positive",
            "eligible",
            "opportunity",
            "shorter",
            "eligible_opportunity",
            "at_w_minus_1",
            "missed",
            "shortest_among_gains",
            "original",
            "total",
            "direct",
        ]:
            if g == "all" and z[name] != "":
                assert int(z[name]) == sum(
                    int(win[s, m][name]) for s in ("08", "09", "10", "13")
                )
        assert int(z["missed"]) + int(z["shorter"]) == int(z["opportunity"])
        assert int(z["direct"]) <= int(z["total"]) <= int(z["original"])
    for z in table("space19i/exact.csv"):
        key = (z["group"], "ref")
        if key in win:
            assert z["total_span"] == win[key]["original"]
    for z in table("space19i/quality.csv"):
        if z["method"] == "I2" and (z["group"], "ref") in win:
            assert z["W"] == win[z["group"], "ref"]["direct"]
    for z in table("space19l/time.csv") + table("space19l/extra_time.csv"):
        if z["median_ns"]:
            assert int(z["median_ns"]) == median(
                int(z["round" + str(j) + "_ns"]) for j in range(1, 4)
            )
    for z in table("space19l/overlap.csv"):
        b, k, w, n = [
            int(z[q]) for q in ("both", "size_only", "window_only", "neither")
        ]
        assert b + k + w + n == int(z["count"])
        assert b + w == int(win[z["group"], "ref"]["shorter"])
        if z["group"] == "all":
            assert (b, k, w, n) == (69, 18, 19, 1035)
    for z in table("space19l/odd.csv"):
        assert sum(int(z[key]) for key in ("finite", "infinite", "unknown")) == int(
            z["positive"]
        )
    for z in table("space19l/cross.csv"):
        if z["group"] == "all":
            assert int(z["x_checked"]) == int(ex["eligible", "X"]["shorter"]) == 76
            assert float(z["max_bound_mm"]) < 1
    for (g, m), z in ex.items():
        c = win[g, "Cclip"]
        assert sum(
            int(z[key])
            for key in ("clip_miss_inside", "clip_miss_outside", "clip_miss_unknown")
        ) == int(c["missed"])
        if m == "combo":
            assert int(z["shorter"]) == int(c["shorter"]) + int(z["additional"])
        assert int(c["direct"]) <= int(z["total"]) <= int(c["original"])
    for m in ("B0", "B1", "B2", "B3", "B3s", "C0"):
        assert win["all", m]["at_w_minus_1"] == "0"
    assert win["eligible", "ref"]["shorter"] == "87"
    assert ex["eligible", "combo"]["shorter"] == "77"
    assert ex["eligible", "combo"]["at_min"] == "75"
    print("PASS portable checks through 19L")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 1:
        raise ValueError("Enable assertions and omit arguments")
    main()
